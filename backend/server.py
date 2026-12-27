"""Scope Creep: the game server (backend).

Usage: ../.venv/bin/python server.py [--public]
Serves the game API at http://127.0.0.1:8765:
  GET /api/scenarios   the list of calls, and whether calls are recorded
  GET /health          "ok"
  WS  /call            one voice call
  WS  /say             write down what a player says
  WS  /make            a call the player described

The page is on Vercel. This server runs on a host behind an https proxy (see
Hosting in the README), or on a tester's own computer. SIGTERM, which a deploy
sends, lets calls in progress finish first. Opening this server's address sends the browser there. Only --public serves a
built copy of the page (../frontend/dist), for guests: it prints a temporary
public link (needs cloudflared) that works while this is running.

ALLOWED_ORIGINS is a comma-separated list of sites allowed to use this server
from a browser, for example https://scope-creep.vercel.app. Default: any.

It only starts when the code is committed and pushed (version.py). Players sign
in with Google on the page. Each call is logged in Supabase as it begins, with
the player's name and the commit; a call that cannot be logged is not played.
Logging it also takes one of the player's tokens (supabase/migrations).
With --public, guests need no account and calls are logged under whoever is
signed in on this machine's dashboard.

Every call is saved in private/calls as a .json (what was said, the meter and
offer after each turn, timings, tokens and cost, result, coaching note) and a
.wav of both sides, then uploaded. dashboard.py shows them. private/ is never
committed. With --public only numbers are kept, no words or audio, because
those players have not agreed to be recorded; add --save to keep everything.
"""
import io
import json
import os
import queue
import re
import secrets
import signal
import subprocess
import sys
import threading
import time
import wave
from concurrent.futures import ThreadPoolExecutor
from http import HTTPStatus
from pathlib import Path

import numpy as np
import sherpa_onnx
import soundfile
from dotenv import load_dotenv
from sarvamai import SarvamAI
from websockets.datastructures import Headers
from websockets.exceptions import ConnectionClosed
from websockets.http11 import Response
from websockets.sync.server import serve

import custom
import gender
import language
import nearby
import scenarios
from roman import roman_all
import turns
import version
from game import Game
from interpreter import Interpreter
from team import Team, TeamError
from usage import cost, key_id

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")            # before the settings below are read
os.environ["TZ"] = "IST-5:30"         # call times and daily limits follow India, wherever this runs
time.tzset()
SITE = "https://scope-creep-three.vercel.app"
DIST = ROOT.parent / "frontend" / "dist"
ALLOWED_ORIGINS = [o.strip().rstrip("/") for o in os.environ.get("ALLOWED_ORIGINS", "").split(",") if o.strip()]
FILE_TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".json": "application/json",
              ".svg": "image/svg+xml", ".png": "image/png", ".ico": "image/x-icon", ".woff2": "font/woff2"}
HOST, PORT = os.environ.get("LISTEN_HOST", "127.0.0.1"), int(os.environ.get("PORT", 8765))
MAX_LIVE = int(os.environ.get("MAX_LIVE_CALLS", 3))      # calls at the same time
MAX_CALLS = int(os.environ.get("MAX_CALLS", 150))        # a day, so a shared link cannot use up the credits
MAX_MADE = int(os.environ.get("MAX_MADE_CALLS", 30))     # calls players may make up, a day
LAST_CALLS_S = 480                                        # on SIGTERM, how long calls in progress may take to finish
KEEP_MADE = 200                                           # made-up calls remembered at once
MAX_SAID = int(os.environ.get("MAX_SAID", 90))           # situations players may say out loud, a day
EACH_MADE = int(os.environ.get("EACH_MADE_CALLS", 5))      # of those, for one player
EACH_SAID = int(os.environ.get("EACH_SAID", 25))
SAID_S = 30                                               # the longest one, in seconds
VOICE_MODEL = os.environ.get("VOICE_MODEL", "bulbul:v4-pro")      # acts out a feeling given as a tag: <angry>, <shout>, [SIGH]
PLAIN_VOICE_MODEL = "bulbul:v4-flash"                              # the fallback. It reads tags aloud, so it is never sent one
PLAIN_ONLY = set()                                                 # voices the first model does not have, found as calls are made
JUDGE_SAME = {"type": "noul", "instructions": "A learner was asked to say the TARGET line out loud. HEARD is the speech recognition of what they said, possibly in a different script (Devanagari or Roman) and with small recognition errors. Did the learner say the target line, in the same or nearly the same words?"}
MIC_RATE, VOICE_RATE = 16000, 24000
FRAME_MS = 30
FRAME_BYTES = MIC_RATE * FRAME_MS // 1000 * 2
MIN_SPEECH_MS = 250       # ignore clicks and coughs
MAX_TURN_S = 28           # the speech API accepts at most 30 seconds
IDLE_LIMIT_S = 45         # end the call if nobody speaks
VOICES = ThreadPoolExecutor(8)
PUBLIC = "--public" in sys.argv
SAVE = not PUBLIC or "--save" in sys.argv      # keep what was said, not only numbers

def wav_bytes(pcm, rate):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buffer.getvalue()


def for_page(pcm):
    """A line for the browser, as MP3: about a tenth of the size, so it does not wait on a slow connection."""
    buffer = io.BytesIO()
    soundfile.write(buffer, np.frombuffer(pcm, np.int16), VOICE_RATE, format="MP3")
    return buffer.getvalue()


def speech_detector():
    """Return a function giving 1 for frames with speech and 0 for noise."""
    config = sherpa_onnx.VadModelConfig()
    config.silero_vad.model = str(ROOT / "models" / "silero_vad.onnx")
    config.silero_vad.threshold = 0.5
    config.silero_vad.min_silence_duration = 0.1
    config.silero_vad.min_speech_duration = 0.06
    config.sample_rate = MIC_RATE
    detector = sherpa_onnx.VoiceActivityDetector(config, buffer_size_in_seconds=40)

    def speech(frame):
        detector.accept_waveform(np.frombuffer(frame, np.int16).astype(np.float32) / 32768)
        while not detector.empty():
            detector.pop()
        return int(detector.is_speech_detected())

    return speech


class Recording:
    """One call on disk. Written after every turn, so a dropped call is still kept."""

    def __init__(self, scenario, carry, code, tester, tester_id):
        folder = ROOT / "private" / "calls"
        folder.mkdir(parents=True, exist_ok=True)
        self.scenario = scenario
        self.path = folder / f"{time.strftime('%Y-%m-%d_%H-%M-%S')}_{scenario['id']}_{secrets.token_hex(4)}.json"
        self.audio = bytearray()
        self.data = {"scenario": scenario["id"], "started": time.strftime("%Y-%m-%d %H:%M:%S"), "tester": tester, "tester_id": tester_id, "code": code,
                     "key_id": key_id(), "public_link": PUBLIC, "words_kept": SAVE, "carry": list(carry) if SAVE else [],
                     "turns": [], "ended": None, "duration_s": None, "result": None, "debrief": None, "usage": None, "context": None,
                     "complete": False}

    def _at(self):
        return round(len(self.audio) / 2 / VOICE_RATE, 2)

    def add(self, game, turn, audio, heard=None, pcm=None, delay=None, stages=None):
        if not SAVE:
            return
        entry = {"turn": game.turn, "audio_at_s": self._at(), "heard": heard, "reply_delay_s": delay, "stages_s": stages,
                 "lines": turn["lines"], **{k: turn[k] for k in ("language", "said", "spoken") if k in turn}, "mood_change": turn["mood_change"], "agreed": turn["agreed"],
                 "number": turn["number"], "failed": turn["failed"], **game.state(), "over": game.over,
                 **{k: turn[k] for k in ("tone", "push", "complained", "player_asked", "player_accepts", "judge", "took", "moved", "reported", "told", "means", "corrects", "misread", "unfair", "invented", "said_yes", "would_help", "ending", "reason", "gives", "shock") if k in turn}}
        if pcm:                                   # the player's side, from 16 to 24 kHz
            mic = np.frombuffer(pcm, np.int16).astype(np.float32)
            points = np.arange(len(mic) * VOICE_RATE // MIC_RATE) * (MIC_RATE / VOICE_RATE)
            self.audio += np.interp(points, np.arange(len(mic)), mic).astype(np.int16).tobytes()
            entry["reply_at_s"] = self._at()
        for part in audio:
            self.audio += part + bytes(int(0.3 * VOICE_RATE) * 2)
        self.data["turns"].append(entry)
        self.data["usage"] = game.usage.saved()
        self.sent(game)
        self.write()

    def sent(self, game):
        """Every request made to a model so far, for the developer dashboard. The player never gets it."""
        if SAVE:
            self.data["context"] = {"seed": game.seed, "spoken_to_as": game.player, **game.trace.saved()}

    def felt(self, seconds):
        """How long the player waited, by their own clock: from their last word to the first sound of the reply."""
        if SAVE and seconds is not None and self.data["turns"]:
            self.data["turns"][-1]["felt_delay_s"] = seconds      # written with the next turn, or at the end

    def finish(self, game, ended, seconds):
        """Also reached when the player hangs up, so unfinished calls keep their length and cost."""
        self.data.update(ended=ended, duration_s=round(seconds, 1), usage=game.usage.saved())
        self.sent(game)
        self.write()

    def shown(self):
        """What the page showed the player, in English letters: all they can open again under My profile."""
        s, names = self.scenario, {c["id"]: c["name"] for c in self.scenario["cast"]}
        said = [{"heard": t.get("said", t["heard"]), "meter": t["meter"], "offer": t["offer"],
                 "lines": [] if t["reply_delay_s"] == 0 else [{"name": names[l["who"]], "text": l.get("shown", l["say"])} for l in t.get("spoken", t["lines"])]}      # 0: they cut the call before the reply
                for t in self.data["turns"]]
        return roman_all({"title": s["title"], "caller": " & ".join(names.values()), "cast": list(names), "goal": s["goal"], "kind": s["kind"],
                          "unit": s.get("unit"), "meter": s["meter"], "turns": said, "result": self.data["result"], "debrief": self.data["debrief"]},
                         s.get("lang", "hi-IN"))

    def close(self):
        """Nothing more will change, so it may be uploaded."""
        if SAVE:
            self.data["shown"] = self.shown()
        events = (self.data["usage"] or {"events": []})["events"]
        self.data.update(complete=True, totals={"cost_rs": round(sum(cost(e) for e in events), 4),
                                                "tokens": sum(e.get("input", 0) + e.get("output", 0) for e in events)})
        self.write()

    def write(self):
        self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=1))
        if self.audio:
            self.path.with_suffix(".wav").write_bytes(wav_bytes(bytes(self.audio), VOICE_RATE))


class WebMic:
    """Audio frames arriving from the browser. The text `hangup` means the player cut the call and waits for the
    result, `send` that they have finished speaking; any other text means "I finished playing", and may say how many milliseconds the player had waited for it."""

    def __init__(self, ws):
        self.ws, self.frames, self.played = ws, queue.Queue(), threading.Event()
        self.closed = self.left = False
        self.waited = None
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        try:
            for message in self.ws:
                if message == "hangup":
                    self.left = True
                    self.frames.put(None)
                    self.played.set()
                elif message == "send":
                    self.frames.put(turns.SEND)
                elif isinstance(message, str):
                    ms = message.removeprefix("played ")
                    self.waited = round(int(ms) / 1000, 2) if ms.isdecimal() and len(ms) < 7 else None
                    self.played.set()
                elif len(message) == FRAME_BYTES and self.frames.qsize() < 2000:
                    self.frames.put(message)
        except ConnectionClosed:
            pass
        self.closed = True
        self.frames.put(None)
        self.played.set()

    def drop_backlog(self):
        while not self.frames.empty():
            if self.frames.get() is None:
                self.frames.put(None)
                return


class Call:
    """One player on one call."""

    def __init__(self, client, ws, scenario, carry, recording, player="n", them=None):
        self.client, self.ws, self.mic = client, ws, WebMic(ws)
        self.game = Game(client, scenario, carry, player, them)
        self.recording = recording
        self.language = scenario.get("lang", "hi-IN")      # the game's own, for the whole call
        self.speaking = language.Speaking(self.language)      # the player's: the caller answers in it
        self.interpreter = Interpreter(self.game, self.language)
        self.sighed = -9      # the turn of the caller's last sigh

    def send(self, **message):
        """To the page. What it shows is written in English letters; the game and the saved call keep the original."""
        self.ws.send(json.dumps(roman_all(message, self.language), ensure_ascii=False))

    def transcribe(self, pcm):
        code = {} if self.language != "mr-IN" else {"language_code": self.language}      # Hinglish is heard as before
        return self.client.speech_to_text.transcribe(
            file=("turn.wav", wav_bytes(pcm, MIC_RATE), "audio/wav"), model="saaras:v4", mode="codemix", request_options={"timeout_in_seconds": 8, "max_retries": 0}, **code
        ).transcript.strip()

    def words(self, first, second):
        """What was heard, from the ear that expects Hindi and English and the one that listens for any language. The second
        counts only for a third language, and only for more than a word or two, unless they are speaking that language already."""
        code, shown = language.of(second)
        if code in (None, "hi-IN", "en-IN") or (code != self.speaking.now and shown < language.ENOUGH):
            return first
        return second

    def think(self, heard):
        """The game's reply, and the same reply in the player's language. Changes nothing: the reply may be dropped."""
        plain, shown, used = self.interpreter.hear(heard)
        turn, said = self.game.think(plain)
        speaking = self.speaking.after(heard, plain)
        if used:
            used["draft"] = turn
        lines = list(VOICES.map(lambda line: self.interpreter.line(line, speaking.now, turn), turn["lines"]))
        turn.update(speaking=speaking, language=speaking.now, said=shown, spoken=lines)
        return turn, said

    def feeling(self, turn):
        """The tag that makes the voice match the meter, or nothing. Only the tags the model acts out reliably."""
        game = self.game
        if game.s.get("gentle") or turn["agreed"] or turn["failed"]:
            return ""
        meter = game.meter + turn["mood_change"]      # voiced before the turn counts, so the meter has not moved yet
        if meter < 18:                                # the same levels at which the face turns furious, then angry
            return "<shout> "
        if meter < 38 or (turn["mood_change"] <= -12 and game.kind != "refuse"):      # a scammer loses ground at every refusal: that alone is not anger
            return "<angry> "
        if game.kind == "number" and None not in (turn["offer"], game.offer) and turn["offer"] != game.offer and game.turn - self.sighed >= 2:
            if (turn["offer"] > game.offer) == (game.s["better"] == "high"):      # giving ground, and not happy about it
                return "[SIGH] "
        return ""

    def _speak(self, text, speaker, model, code):
        audio = b"".join(self.client.text_to_speech.convert_stream(
            text=text, speaker=speaker, model=model, request_options={"timeout_in_seconds": 8, "max_retries": 0},
            language_code=code if re.search(r"[^\x00-\x7f]", text) else "en-IN",      # a line all in English letters is English
            output_audio_codec="linear16", speech_sample_rate=VOICE_RATE,
        ))
        return audio[:len(audio) // 2 * 2]

    def voice(self, line, draft):
        """One line as speech, with the caller's feeling in it when the voice model can act it."""
        speaker, text = self.game.cast[line["who"]]["voice"], line["say"]
        audio, code = None, language.of(text)[0]      # a line that could not be translated is still read as what it is
        code = draft.get("language", self.language) if code in (None, "en-IN") else code
        if speaker not in PLAIN_ONLY:
            try:
                feeling = self.feeling(draft)
                if feeling == "[SIGH] ":
                    if line is not self._aloud(draft)[0]:      # only the one who names the number sighs, and not at every step
                        feeling = ""
                    else:
                        self.sighed = self.game.turn
                audio = self._speak(feeling + text, speaker, VOICE_MODEL, code)
            except Exception as error:
                if "not recognized" in str(error):      # this voice exists only on the older model
                    PLAIN_ONLY.add(speaker)
                print(f"    {VOICE_MODEL} could not say a line as {speaker}, using {PLAIN_VOICE_MODEL}: {str(error)[-120:]}", flush=True)
        if not audio:
            audio = self._speak(text, speaker, PLAIN_VOICE_MODEL, code)
        self.game.usage.tts(len(text), draft)
        return audio

    @staticmethod
    def _aloud(turn):
        """The lines of a turn as the player hears them. The opening has no other version: nobody has spoken yet."""
        return turn.get("spoken", turn["lines"])

    def say(self, turn, _said=None):
        """Voice every line of a turn at the same time."""
        return list(VOICES.map(lambda line: turns.twice(lambda: self.voice(line, turn)), self._aloud(turn)))

    def play(self, turn, audio, save):
        """Send lines to the browser, save the turn, and wait until the page has played them. Saving comes after sending:
        it writes the whole recording again, which takes longer the longer the call has been."""
        try:
            self._send_lines(turn, audio)
        finally:
            save()
        self.mic.played.wait(sum(len(part) for part in audio) / 2 / VOICE_RATE + 6)
        self.recording.felt(self.mic.waited)
        self.mic.drop_backlog()

    def _send_lines(self, turn, audio):
        cast = self.game.cast
        self.mic.played.clear()
        self.mic.waited = None
        self.send(t="lines", game=self.game.state(),
                  lines=[{"who": l["who"], "name": cast[l["who"]]["name"], "text": l.get("shown", l["say"])} for l in self._aloud(turn)])
        for part in audio:
            self.ws.send(for_page(part))

    def on_reply(self, pcm, reply, stopped_at):
        if self.mic.left:      # they cut the call while this was being prepared: it was never heard, so it does not count
            if self.game.kind == "refuse" and self.game._failed(reply.text):      # unless the last thing they said gave the scammer what he wanted
                self.game.apply(reply.mood, reply.text, reply.mood)
                self.recording.add(self.game, reply.text, [], reply.mood, pcm, 0, {})
            return False
        turn, said = reply.text, reply.mood      # said: the player's words as the game was told them
        self.game.apply(said, turn, said)
        self.speaking = turn["speaking"]
        self.send(t="heard", text=turn["said"])
        audio, delay = reply.audio[0].result(), round(time.perf_counter() - stopped_at, 2)
        m = reply.marks
        stages = {"hear": round(m["heard"] - m["asked"], 2), "think": round(m["thought"] - m["heard"], 2),
                  "voice": round(m["voiced"] - m["thought"], 2)}
        self.play(turn, audio, lambda: self.recording.add(self.game, turn, audio, said, pcm, delay, stages))
        words = f"{reply.heard!r} -> {turn['spoken'][0]['say']!r} " if SAVE else ""
        print(f"    {words}["
              f"{delay:.1f}s, meter {self.game.meter}, offer {self.game.offer}]", flush=True)
        return self.game.over is None

    def run(self):
        game, scenario = self.game, self.game.s
        timed_out = threading.Event()
        timer = threading.Timer(scenario["limit_s"], lambda: (timed_out.set(), self.mic.frames.put(None)))
        timer.daemon = True
        first = turns.LiveTranscriber(self.transcribe, game.usage.stt, "mr-IN" if self.language == "mr-IN" else "hi-IN")      # the Hindi one hears English just as well
        second = turns.LiveTranscriber(lambda pcm: "", lambda seconds, live: live and game.usage.stt(seconds, live), "auto", sure=0.8)
        transcriber = turns.TwoEars(first, second, self.words)
        began, ended = time.monotonic(), "error"
        try:
            opening = game.opening()
            audio = self.say(opening)
            game.usage.keep(opening, 0)
            self.send(t="start", game=game.state())
            self.play(opening, audio, lambda: self.recording.add(game, opening, audio))
            began = time.monotonic()
            timer.start()
            self.send(t="listening")
            turns.converse(self.mic, 0.5, nearby.near(speech_detector(), FRAME_MS), FRAME_MS, MIN_SPEECH_MS, MAX_TURN_S, IDLE_LIMIT_S,
                           transcriber, self.think, self.say, self.on_reply, lambda: self.send(t="again"))
            ended = "hung_up" if self.mic.closed else game.over or ("hung_up" if self.mic.left else "timeout" if timed_out.is_set() else "left")
        except (ConnectionClosed, ConnectionError):
            ended = "hung_up"
            raise
        finally:
            timer.cancel()
            transcriber.close()
            self.recording.finish(game, ended, time.monotonic() - began)
        if self.mic.closed or (ended == "hung_up" and not game.turn):
            return                       # they left before saying anything, or closed the page: nothing to score
        result = game.result(ended, time.monotonic() - began)
        self.send(t="result", result=result)
        print(f"    result: {result}", flush=True)
        debrief = self.interpreter.note(game.debrief(result), self.speaking.now)
        self.recording.data.update(result=result, debrief=debrief if SAVE else None, usage=game.usage.saved())
        self.recording.sent(game)
        self.send(t="debrief", debrief=debrief)


class Daily:
    """A limit that starts again each day."""

    def __init__(self, most):
        self.most, self.day, self.used, self.lock = most, None, 0, threading.Lock()

    def full(self):
        with self.lock:
            if self.day != time.strftime("%Y-%m-%d"):
                self.day, self.used = time.strftime("%Y-%m-%d"), 0
            return self.used >= self.most

    def take(self):
        """Use one. False if none are left."""
        if self.full():
            return False
        with self.lock:
            self.used += 1
        return True


class Each:
    """A daily limit for each player."""

    def __init__(self, most):
        self.most, self.players, self.lock = most, {}, threading.Lock()

    def take(self, player):
        with self.lock:
            limit = self.players.setdefault(player, Daily(self.most))
        return limit.take()


class Server:
    def __init__(self, client, code, team):
        self.client, self.code, self.team = client, code, team
        self.live, self.calls = threading.Semaphore(MAX_LIVE), Daily(MAX_CALLS)
        self.custom, self.made, self.making = {}, Daily(MAX_MADE), threading.Lock()      # calls players made up, by id
        self.said = Daily(MAX_SAID)
        self.each_made, self.each_said = Each(EACH_MADE), Each(EACH_SAID)

    def allowed(self, origin):
        return not ALLOWED_ORIGINS or not origin or origin.rstrip("/") in ALLOWED_ORIGINS

    def page(self, connection, request):
        """Answer ordinary web requests. Returning None lets the WebSocket call through."""
        path, origin = request.path.split("?")[0], request.headers.get("Origin")
        if path in ("/call", "/say", "/make"):      # each checks the player's sign-in
            if self.allowed(origin):
                return None
            body, kind, status = b"This site may not use the game server.", "text/plain", HTTPStatus.FORBIDDEN
        elif path == "/api/scenarios":
            signin = None if PUBLIC else {"url": self.team.url, "key": self.team.key}      # both are public values
            body = json.dumps({"scenarios": scenarios.public(), "recording": SAVE, "signin": signin}).encode()
            kind, status = "application/json", HTTPStatus.OK
        elif path == "/health":
            body, kind, status = f"ok {self.code['commit']}".encode(), "text/plain", HTTPStatus.OK      # a deploy can check it took
        elif PUBLIC:
            body, kind, status = self.frontend_file(path)
        elif path == "/":
            body, kind, status = f"Play at {SITE}".encode(), "text/plain", HTTPStatus.FOUND
        else:
            body, kind, status = b"Not found", "text/plain", HTTPStatus.NOT_FOUND
        headers = Headers([("Content-Type", kind), ("Content-Length", str(len(body))),
                           ("Cache-Control", "no-store"), ("Connection", "close")])
        if status == HTTPStatus.FOUND:
            headers["Location"] = SITE
        if origin and self.allowed(origin):
            headers["Access-Control-Allow-Origin"] = origin if ALLOWED_ORIGINS else "*"
            headers["Vary"] = "Origin"
        return Response(status.value, status.phrase, headers, body)

    def account(self, token):
        """Who is asking. On a public link, guests count as the host."""
        return (self.team if PUBLIC else self.team.player(token)).account()

    def make_call(self, ws):
        """A call the player described: {"text", "food", "token"} in, {"call"} or {"error"} out."""
        try:
            asked = json.loads(ws.recv(timeout=10))
            text, food = str(asked.get("text", "")).strip()[:custom.TEXT_LIMIT], str(asked.get("food", ""))
            who = self.account(asked.get("token"))
            answer = self.written(text, food, who)
        except (ConnectionClosed, TimeoutError):
            return
        except TeamError as error:
            answer = {"error": str(error)}
        except (ValueError, AttributeError):
            answer = {"error": "Describe the situation in a few words first."}
        try:
            ws.send(json.dumps(answer))
        except ConnectionClosed:
            pass

    def written(self, text, food, who):
        if len(text) < 4:
            return {"error": "Describe the situation in a few words first."}
        if who["tokens"] == 0:
            return {"error": "You have no tokens left, so a new call could not be played."}
        if self.made.full():
            return {"error": "No more made-up calls today. Play one from the list."}
        if not who["admin"] and not self.each_made.take(who["id"]):
            return {"error": f"You have made {EACH_MADE} calls today, which is the limit. Play one from the list."}
        self.made.take()
        try:
            scenario = custom.make(self.client, text, food)
        except Exception as error:
            print(f"Made-up call failed: {str(error)[-200:]}", flush=True)
            return {"error": str(error) if isinstance(error, custom.Unusable) else "Could not write that call. Try again."}
        with self.making:
            while len(self.custom) >= KEEP_MADE:
                del self.custom[next(iter(self.custom))]
            self.custom[scenario["id"]] = scenario
        print(f"Made-up call {scenario['id']}: {scenario['title']}", flush=True)
        return {"call": roman_all(custom.public(scenario))}

    def frontend_file(self, path):
        """A file from the built frontend, for guests."""
        if not DIST.is_dir():
            return b"The page is not built. Run npm run build in frontend/.", "text/plain", HTTPStatus.NOT_FOUND
        file = (DIST / path.lstrip("/")).resolve()
        if path == "/" or not file.is_file() or DIST.resolve() not in file.parents:
            file = DIST / "index.html"
        return file.read_bytes(), FILE_TYPES.get(file.suffix, "application/octet-stream"), HTTPStatus.OK

    def end(self, ws, why):
        try:
            ws.send(json.dumps({"t": "end", "why": why}))
        except ConnectionClosed:
            pass

    def write_down(self, ws):
        """A player says something instead of typing it: the text {"token": sign-in}, microphone frames, then the text `done`.
        Answers with the words.

        {"target": "a line"} beside the token makes it a drill: the answer also carries `match`, from 0 to 1, how
        likely it is that they said that line (null when the judge did not answer). {"lang": "ta-IN"} beside it names
        the language of the line when it is not Hinglish.
        """
        def answer(**message):
            try:
                ws.send(json.dumps(roman_all(message, spoken.get("language_code", "hi-IN")), ensure_ascii=False))      # the words come back in English letters
            except ConnectionClosed:
                pass

        pcm, target, spoken, token = bytearray(), None, {}, None
        try:
            while len(pcm) < MIC_RATE * 2 * SAID_S:
                message = ws.recv(timeout=10)
                if isinstance(message, str) and message.startswith("{") and token is None and not pcm:
                    try:
                        drill = json.loads(message)
                        token = drill.get("token")
                        target = str(drill.get("target") or "").strip()[:custom.TEXT_LIMIT] or None
                        if drill.get("lang") in language.NAMES and drill["lang"] != "hi-IN":
                            spoken = {"language_code": drill["lang"]}
                    except (ValueError, KeyError, TypeError, AttributeError):
                        pass
                    continue
                if isinstance(message, str):
                    break
                pcm += message
        except ConnectionClosed:
            return
        except TimeoutError:
            pass
        if len(pcm) < MIC_RATE:      # under half a second
            return answer(error="That was too short. Hold on a little longer and say it again.")
        try:
            who = self.account(token)
        except TeamError as error:
            return answer(error=str(error))
        if self.said.full() or not (who["admin"] or self.each_said.take(who["id"])):
            return answer(error="No more listening today.")
        self.said.take()
        try:
            words = self.client.speech_to_text.transcribe(
                file=("said.wav", wav_bytes(bytes(pcm), MIC_RATE), "audio/wav"), model="saaras:v4", mode="translit" if spoken.get("language_code") in language.SCRIPTS else "codemix", **spoken).transcript.strip()      # shown in English letters
        except Exception as error:
            print(f"Could not write down what was said: {str(error)[-200:]}", flush=True)
            return answer(error="Could not hear that. Say it again, or type it.")
        if not words:
            return answer(error="Heard nothing. Say it again, a little louder.")
        if target is None:
            return answer(text=words[:custom.TEXT_LIMIT])
        try:
            judged = self.client.decisions.create(model="sarvam-prism", state=f"TARGET: {target}\nHEARD: {words}", questions={"same": JUDGE_SAME},
                                                  request_options={"timeout_in_seconds": 6})
            match = round(float(judged.answers["same"].noul), 2)
        except Exception as error:
            print(f"The judge did not answer: {str(error)[-200:]}", flush=True)
            match = None
        answer(text=words[:custom.TEXT_LIMIT], match=match)

    def handle(self, ws):
        if ws.request.path.split("?")[0] == "/say":
            return self.write_down(ws)
        if ws.request.path.split("?")[0] == "/make":
            return self.make_call(ws)
        try:
            hello = json.loads(ws.recv(timeout=10))
            scenario = scenarios.BY_ID.get(hello["scenario"]) or self.custom[hello["scenario"]]      # a call from the list, or one a player made up
            carry = [c for c in hello.get("carry", []) if isinstance(c, str)]
            player_as, them = gender.choice(hello.get("as")), hello.get("them") if hello.get("them") in ("f", "m") else None
        except ConnectionClosed:
            return
        except (TimeoutError, ValueError, KeyError, TypeError, AttributeError):
            return self.end(ws, "That call does not exist. Go back and pick another.")
        if self.calls.full():
            return self.end(ws, "The lines are closed for today. Try again tomorrow.")
        if not self.live.acquire(blocking=False):
            return self.end(ws, "All lines are busy. Try again in a minute.")
        name, why, recording, player = scenario["id"], "", None, None
        print(f"Call: {name}", flush=True)
        try:
            version.still(self.code)
            code = {**self.code, "page": version.page(self.code, hello.get("page"), ws.request.headers.get("Origin"))}
            player = self.team if PUBLIC else self.team.player(hello.get("token"))
            new = Recording(scenario, carry, code, player.account()["name"], player.session()["user"])
            player.start(new.path.stem, scenario["id"], code, PUBLIC)
            recording = new
            self.calls.take()              # only calls that really start count, not visitors who were turned away
            print(f"    {new.data['tester']}", flush=True)
            Call(self.client, ws, scenario, carry, recording, player_as, them).run()
        except (ConnectionClosed, ConnectionError):
            pass
        except (version.Blocked, TeamError) as error:
            why = f"This call was not started. {error}"
            print(f"    {why}", flush=True)
        except Exception as error:
            why = "The call dropped on our side. Call again."
            print(f"    failed: {str(error)[-300:]}", flush=True)
        finally:
            try:
                if recording:
                    recording.close()
                    threading.Thread(target=player.upload_waiting, daemon=False).start()      # the process waits for it before exiting
            finally:
                self.live.release()
        self.end(ws, why)
        print(f"Call ended: {name}", flush=True)

    def drain(self):
        """Take every line, so no new call can start, and wait for the ones in progress."""
        until = time.monotonic() + LAST_CALLS_S
        for _ in range(MAX_LIVE):
            self.live.acquire(timeout=max(0, until - time.monotonic()))


def open_tunnel():
    """Return a cloudflared process and its public address."""
    process = subprocess.Popen(
        ["cloudflared", "tunnel", "--config", "/dev/null", "--no-autoupdate", "--url", f"http://127.0.0.1:{PORT}"],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    found = queue.Queue()

    def read():
        for line in process.stderr:
            if match := re.search(r"https://(?!api\.)[a-z0-9-]+\.trycloudflare\.com", line):
                found.put(match.group())
        found.put(None)

    threading.Thread(target=read, daemon=True).start()
    try:
        address = found.get(timeout=30)
    except queue.Empty:
        address = None
    if not address:
        process.terminate()
        sys.exit("Could not make a public link. Check your internet connection and try again.")
    return process, address


def main():
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    if not os.environ.get("SARVAM_API_KEY"):
        sys.exit("Put your key in .env first: SARVAM_API_KEY=...")
    try:
        code, team = version.check(), Team()
        host = team.me() if PUBLIC else None
    except (version.Blocked, TeamError) as error:
        sys.exit(f"Not started. {error}")
    print(f"Running commit {code['commit'][:7]} ({code['branch']}): {code['message']}" + (f"\nGuests' calls are logged under {host}." if host else ""), flush=True)
    threading.Thread(target=team.upload_waiting, daemon=True).start()
    server = Server(SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"], timeout=20), code, team)
    tunnel = None
    with serve(server.handle, HOST, PORT, process_request=server.page, ping_timeout=60, max_size=100_000) as web:
        threading.Thread(target=web.serve_forever, daemon=True).start()
        try:
            print("The game server is running." if PUBLIC else f"The game server is running. Play at {SITE}", flush=True)
            print("Calls are saved here and in Supabase." if SAVE else "Public link: only numbers are kept, no words or audio. Add --save to keep them.", flush=True)
            if "--public" in sys.argv:
                tunnel, address = open_tunnel()
                print(f"Public link: {address}", flush=True)
            print(f"Pages that may use it: {', '.join(ALLOWED_ORIGINS) or 'any'}", flush=True)
            print("Press Ctrl+C to stop.", flush=True)
            stop.wait()
            print("Stopping. Calls in progress may finish first.", flush=True)
            server.drain()
        except KeyboardInterrupt:
            pass
        finally:
            if tunnel:
                tunnel.terminate()
            web.shutdown()


if __name__ == "__main__":
    main()

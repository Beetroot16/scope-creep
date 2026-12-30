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
built copy of the page (../frontend/dist). It prints a temporary
public link (needs cloudflared) that works while this is running.

ALLOWED_ORIGINS is a comma-separated list of sites allowed to use this server
from a browser, for example https://scope-creep.vercel.app. Default: any.

It only starts when the code is committed and pushed (version.py). Players sign
in with Google on the page. Each call is logged in Supabase as it begins, with
the player's name and the commit; a call that cannot be logged is not played.
Logging it also takes one of the player's tokens (supabase/migrations).
The same player login and token checks apply on a --public tunnel. The
dashboard account never pays for a visitor's call.

Every call is saved in private/calls as a .json (what was said, the meter and
offer after each turn, timings, tokens and cost, result, coaching note) and a
.wav of both sides, then uploaded. dashboard.py shows them. private/ is never
committed. With --public only numbers are kept, no words or audio. Use --save
only for a recorded test, with the participants' permission.
"""
import io
import json
import os
import queue
import re
import secrets
import signal
import sqlite3
import subprocess
import sys
import threading
import time
import wave
from concurrent.futures import CancelledError, ThreadPoolExecutor
from http import HTTPStatus
from pathlib import Path

import numpy as np
import sherpa_onnx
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
from voice import work
from voice.playback import Speech, StreamError
import version
from engine.state import Replays
from engine import learning, nudge
from game import Game
from interpreter import Interpreter
from team import Team, TeamError
from storage import Daily, Store, SavedReplays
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
ACK_S = 6                 # how long after its last sound a line may take to be acknowledged
PAUSE_LIMIT_S = 60        # how much longer a line may take because the browser paused its sound
PUBLIC = "--public" in sys.argv
SAVE = not PUBLIC or "--save" in sys.argv      # keep what was said, not only numbers

BROWSERS = (("Instagram", "Instagram"), ("FBA", "Facebook"), ("SamsungBrowser", "Samsung Internet"), ("Edg", "Edge"), ("OPR/", "Opera"),
            ("Firefox/", "Firefox"), ("FxiOS", "Firefox"), ("CriOS", "Chrome"), ("Chrome/", "Chrome"), ("Safari/", "Safari"))
SYSTEMS = (("iPhone", "iOS"), ("iPad", "iOS"), ("Android", "Android"), ("Windows", "Windows"), ("CrOS", "ChromeOS"),
           ("Macintosh", "macOS"), ("Linux", "Linux"))      # an iPad usually says it is a Macintosh


def device(agent):
    """The names of the browser and the system, and nothing else a User-Agent says."""
    return {key: next((name for mark, name in names if mark in agent), "other") for key, names in (("browser", BROWSERS), ("os", SYSTEMS))}


def wav_bytes(pcm, rate):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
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
        self.audio, self.samples = None, 0
        self.data = {"scenario": scenario["id"], "started": time.strftime("%Y-%m-%d %H:%M:%S"), "tester": tester, "tester_id": tester_id, "code": code,
                     "key_id": key_id(), "public_link": PUBLIC, "words_kept": SAVE, "carry": list(carry) if SAVE else [],
                     "turns": [], "ended": None, "duration_s": None, "result": None, "debrief": None, "usage": None, "context": None,
                     "complete": False}

    def _at(self):
        return round(self.samples / VOICE_RATE, 2)

    def _append(self, data):
        if self.audio is None:
            self.audio = wave.open(str(self.path.with_suffix(".wav")), "wb")
            self.audio.setparams((1, 2, VOICE_RATE, 0, "NONE", "not compressed"))
        self.audio.writeframesraw(data)
        self.samples += len(data) // 2

    def add(self, game, turn, audio, heard=None, pcm=None, delay=None, stages=None):
        if not SAVE:
            return
        entry = {"turn": game.turn, "audio_at_s": self._at(), "heard": heard, "reply_delay_s": delay, "stages_s": stages,
                 "lines": turn["lines"], **{k: turn[k] for k in ("language", "said", "spoken") if k in turn}, "mood_change": turn["mood_change"], "agreed": turn["agreed"],
                 "number": turn["number"], "failed": turn["failed"], **game.state(), "over": game.over,
                 **{k: turn[k] for k in ("tone", "push", "complained", "player_asked", "player_accepts", "judge", "took", "moved", "reported", "told", "means", "corrects", "misread", "unfair", "invented", "said_yes", "would_help", "ending", "reason", "gives", "shock", "fallback", "fresh", "conflict", "skills", "engaged") if k in turn}}
        if pcm:                                   # the player's side, from 16 to 24 kHz
            mic = np.frombuffer(pcm, np.int16).astype(np.float32)
            points = np.arange(len(mic) * VOICE_RATE // MIC_RATE) * (MIC_RATE / VOICE_RATE)
            self._append(np.interp(points, np.arange(len(mic)), mic).astype(np.int16).tobytes())
            entry["reply_at_s"] = self._at()
        for part in audio:
            if part:
                self._append(part)
                self._append(bytes(int(0.3 * VOICE_RATE) * 2))
        self.data["turns"].append(entry)
        self.data["usage"] = game.usage.saved()
        self.sent(game)
        self.write()

    def sent(self, game):
        """Every request made to a model so far, for the developer dashboard. The player never gets it."""
        if SAVE:
            self.data["context"] = {"seed": game.seed, "variation": game.variation, "hard": game.hard, "nudges": list(game.nudges), "spoken_to_as": game.player, **game.trace.saved()}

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
                 "lines": [{"name": names[l["who"]], "text": l.get("shown", l["say"])} for l in t.get("spoken", t["lines"])]}
                for t in self.data["turns"]]
        return roman_all({"title": s["title"], "caller": " & ".join(names.values()), "cast": list(names), "goal": s["goal"], "kind": s["kind"],
                          "unit": s.get("unit"), "meter": s["meter"], "turns": said, "practice_link": self.data.get("practice_link"), "result": self.data["result"], "debrief": self.data["debrief"]},
                         s.get("lang", "hi-IN"))

    def close(self):
        """Nothing more will change, so it may be uploaded."""
        if self.audio is not None:
            self.audio.close()
            self.audio = None
        if SAVE:
            self.data["shown"] = self.shown()
        events = (self.data["usage"] or {"events": []})["events"]
        self.data.update(complete=True, totals={"cost_rs": round(sum(cost(e) for e in events), 4),
                                                "tokens": sum(e.get("input", 0) + e.get("output", 0) for e in events)})
        self.write()

    def write(self):
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(self.data, ensure_ascii=False, indent=1))
        temp.replace(self.path)


class WebMic:
    """Receive microphone frames and explicit playback acknowledgements in wire order."""

    def __init__(self, ws):
        self.ws, self.frames = ws, queue.Queue()
        self.played, self.departure = threading.Event(), threading.Event()
        self.closed = self.left = self.speaking = self.interruptible = False
        self.acknowledged = self.interrupted = self.audio_error = False
        self.waited = None
        self.hint_turn, self.seen = None, set()
        self.pauses, self.paused_s, self.paused_at = 0, 0, None      # paused_at: since when the browser's sound has been paused
        self.audio_errors = 0
        threading.Thread(target=self._read, daemon=True).start()

    def begin_playback(self, interruptible):
        self.played.clear()
        self.hint_turn = None
        self.waited = None
        self.acknowledged = self.interrupted = self.audio_error = False
        self.interruptible, self.speaking = interruptible, True
        if self.departure.is_set():
            self.played.set()

    def sound(self, running):
        """The browser paused its sound, or it is playing again."""
        if running and self.paused_at is not None:
            self.paused_s += time.monotonic() - self.paused_at
            self.paused_at = None
        elif not running and self.paused_at is None:
            self.pauses += 1
            self.paused_at = time.monotonic()

    def wait_played(self, seconds):
        """Wait for the page to say how playback went. The full time starts again when paused sound comes back, within a limit."""
        until = time.monotonic() + seconds
        last, pauses, paused = until + PAUSE_LIMIT_S, self.pauses, False
        while not self.played.is_set():
            now, was = time.monotonic(), paused
            paused = self.paused_at is not None
            if paused or was or self.pauses != pauses:
                until, pauses = min(now + seconds, last), self.pauses
            if now >= until:
                return
            self.played.wait(min(until - now, .2))

    def _read(self):
        try:
            for message in self.ws:
                if self.left:
                    continue
                if message == "hangup":
                    self.left = True
                    self.departure.set()
                    self.frames.put(None)
                    self.played.set()
                elif message in ("audio_paused", "audio_running"):
                    self.sound(message == "audio_running")
                elif not self.speaking and self.hint_turn is not None and message == f"hint_seen {self.hint_turn}":
                    self.seen.add(self.hint_turn)
                elif message == "send" and not self.speaking:
                    self.frames.put(turns.SEND)
                elif message == "retry" and not self.speaking:
                    self.frames.put(turns.RETRY)
                elif isinstance(message, str) and self.speaking:
                    if message == "interrupt" and self.interruptible:
                        self.interrupted = True
                    elif message == "audio_error":
                        self.audio_error = True
                        self.audio_errors += 1
                    elif re.fullmatch(r"played(?: [0-9]{1,6})?", message):
                        self.acknowledged = True
                        self.waited = round(int(message[7:]) / 1000, 2) if " " in message else None
                    else:
                        continue
                    self.speaking = False
                    self.played.set()
                elif not self.speaking and isinstance(message, bytes) and len(message) == FRAME_BYTES and self.frames.qsize() < 2000:
                    self.frames.put(message)
        except ConnectionClosed:
            pass
        finally:
            self.closed = True
            self.departure.set()
            self.frames.put(None)
            self.played.set()

    def drop_backlog(self):
        # Only before a reply, never after an interruption, which may already have new speech queued.
        while True:
            try:
                frame = self.frames.get_nowait()
            except queue.Empty:
                return
            if frame is None:
                self.frames.put(None)
                return


class Call:
    """One player on one call."""
    study = None
    follow_up = False
    ended_by = None      # hangup: they pressed it. socket: their connection closed. game: anything else
    TRANSLATIONS = ThreadPoolExecutor(8, thread_name_prefix="interpret")
    HINTS = ThreadPoolExecutor(MAX_LIVE, thread_name_prefix="hint")

    def __init__(self, client, ws, scenario, carry, recording, player="n", them=None, campaign=None, hard=False, replay=None):
        self.client, self.ws, self.mic = client, ws, WebMic(ws)
        if replay and not hard:
            self.game = replay.checkpoint.resume(client)
        else:
            self.game = Game(client, scenario, carry, player, them, seed=replay.seed if replay else None,
                             campaign=campaign, hard=hard)
        self.recording = recording
        self.language = scenario.get("lang", "hi-IN")      # the game's own, for the whole call
        self.interpreter = Interpreter(self.game, self.language)
        self.sighed = False

    def send(self, **message):
        """To the page. What it shows is written in English letters; the game and the saved call keep the original."""
        self.ws.send(json.dumps(roman_all(message, self.language), ensure_ascii=False))

    def transcribe(self, pcm):
        code = {} if self.language != "mr-IN" else {"language_code": self.language}      # Hinglish is heard as before
        return self.client.speech_to_text.transcribe(
            file=("turn.wav", wav_bytes(pcm, MIC_RATE), "audio/wav"), model="saaras:v4", mode="codemix", request_options=work.options({"timeout_in_seconds": 8, "max_retries": 0}), **code
        ).transcript.strip()

    def words(self, first, second):
        """What was heard, from the ear that expects Hindi and English and the one that listens for any language. The second
        counts only for a third language, and only for more than a word or two, unless they are speaking that language already."""
        code, shown = language.of(second)
        if code in (None, "hi-IN", "en-IN") or (code != self.game.speaking.now and shown < language.ENOUGH):
            return first
        return second

    def think(self, heard):
        """The game's reply, and the same reply in the player's language. Changes nothing: the reply may be dropped."""
        plain, shown, used = self.interpreter.hear(heard)
        turn, said = self.game.think(plain)
        speaking = self.game.speaking.after(heard, plain)
        if used:
            used["draft"] = turn
        work.check()
        lines = []
        if not work.leaving() and turn["lines"]:
            if len(turn["lines"]) == 1:
                lines.append(self.interpreter.line(turn["lines"][0], speaking.now, turn))
            else:
                jobs = [self.TRANSLATIONS.submit(work.bound(self.interpreter.line, line, speaking.now, turn))
                        for line in turn["lines"]]
                lines = [job.result(timeout=work.remaining(work.TURN_SECONDS)) for job in jobs]
        work.check()
        turn.update(speaking=speaking, language=speaking.now, said=shown, spoken=lines)
        return turn, said

    def feeling(self, turn):
        """The tag that makes the voice match the meter, or nothing. Only the tags the model acts out reliably."""
        game = self.game
        if turn.get("ending") == "harm" or game.s.get("gentle") or turn["agreed"] or turn["failed"]:
            return ""
        meter = game.meter + turn["mood_change"]      # voiced before the turn counts, so the meter has not moved yet
        # Act out a change of mood. Replaying the same cue on every line at
        # low patience made even a calm answer or an apology sound hostile.
        if meter < 18 <= game.meter:
            return "<shout> "
        if meter < 38 <= game.meter or (turn["mood_change"] <= -12 and game.kind != "refuse"):
            return "<angry> "
        if (game.kind == "number" and not self.sighed and turn["mood_change"] < 0
                and None not in (turn["offer"], game.offer) and game._better(turn["offer"], game.offer)):
            return "[SIGH] "
        return ""

    def _speak(self, text, speaker, model, code):
        carry = b""
        stream = self.client.text_to_speech.convert_stream(
            text=text, speaker=speaker, model=model, request_options=work.options({"timeout_in_seconds": 8, "max_retries": 0}),
            language_code=code if re.search(r"[^\x00-\x7f]", text) else "en-IN",
            output_audio_codec="linear16", speech_sample_rate=VOICE_RATE)
        try:
            for chunk in stream:
                work.check()
                if self.mic.departure.is_set():
                    return
                block = carry + chunk
                size = len(block) // 2 * 2
                if size:
                    yield block[:size]
                carry = block[size:]
        finally:
            if hasattr(stream, "close"):
                stream.close()

    def voice(self, line, draft):
        speaker, text = self.game.cast[line["who"]]["voice"], line["say"]
        code = language.of(text)[0]
        if code in (None, "en-IN"):
            code = draft.get("language", self.language)
        feeling = self.feeling(draft)
        if line is not self._aloud(draft)[0]:
            feeling = ""
        models = [PLAIN_VOICE_MODEL] if speaker in PLAIN_ONLY or VOICE_MODEL == PLAIN_VOICE_MODEL else [VOICE_MODEL, PLAIN_VOICE_MODEL]
        for model in models:
            work.check()
            started = False
            try:
                tag = "" if model == PLAIN_VOICE_MODEL else feeling
                for part in self._speak(tag + text, speaker, model, code):
                    if not started:
                        self.game.usage.tts(len(text), draft)
                        started = True
                    yield part
                if started or self.mic.departure.is_set():
                    return
                raise ValueError("The voice returned no sound.")
            except CancelledError:
                raise
            except Exception as error:
                if started or model == PLAIN_VOICE_MODEL:
                    raise  # never replay the beginning of a partially heard sentence
                if "not recognized" in str(error):
                    PLAIN_ONLY.add(speaker)

    @staticmethod
    def _aloud(turn):
        """The lines of a turn as the player hears them. The opening has no other version: nobody has spoken yet."""
        return turn.get("spoken", turn["lines"])

    def say(self, turn, _said=None):
        return Speech(self._aloud(turn), lambda line: self.voice(line, turn))

    def play(self, turn, audio, save):
        """Forward validated PCM as it arrives. Playback, interruption and failure are distinct."""
        mic, game = self.mic, self.game
        can_interrupt = bool("decision" in turn and not game.over)
        mic.begin_playback(can_interrupt)
        mic.drop_backlog()
        last = 0
        pending = None
        try:
            if mic.departure.is_set():
                return False
            self.send(t="lines", game=game.state(), format="pcm16", rate=VOICE_RATE, interruptible=can_interrupt,
                      lines=[{"who": l["who"], "name": game.cast[l["who"]]["name"], "text": l.get("shown", l["say"])} for l in self._aloud(turn)])
            pending = self.prepare_hint() if can_interrupt else None
            began = time.monotonic()
            partial = False
            try:
                for index, block in audio.chunks(mic.played):
                    if mic.played.is_set():
                        break
                    if index != last:
                        self.send(t="next_line", index=index)
                        last = index
                    self.ws.send(block)
            except StreamError:
                # The player has already heard part of the reply. Never repeat it, or discard
                # their turn. The browser has the full validated words for every speaker.
                partial = True
                if "decision" not in turn:
                    return False
            if not mic.played.is_set():
                self.send(t="audio_end")
            seconds = sum(map(len, audio.parts)) / 2 / VOICE_RATE
            mic.wait_played(seconds + ACK_S)
            if mic.acknowledged and not partial:
                game.credit_playback(min(seconds, time.monotonic() - began))
            captions = (partial or mic.audio_error) and not mic.departure.is_set() and "decision" in turn
            if captions:
                self.send(t="captions", text=" ".join(line.get("shown", line["say"]) for line in self._aloud(turn)))
            played = mic.acknowledged or mic.interrupted or captions
            if pending and played and not mic.departure.is_set():
                self.send_hint(pending)
            return played
        except CancelledError:
            if not mic.departure.is_set():
                raise
            return False
        finally:
            if pending:
                _, budget, future = pending
                budget.cancelled.set()
                future.cancel()
            audio.cancel()
            save()
            self.recording.felt(mic.waited)

    def on_reply(self, pcm, reply, stopped_at):
        turn, said = reply.text, reply.mood
        if self.mic.departure.is_set():
            turn = self.game.unanswered(turn)
            self.game.apply(said, turn, said, reply.speech_s)
            self.recording.add(self.game, turn, [], said, pcm, 0, {})
            if not self.mic.closed:
                self.send(t="heard", text=turn.get("said", reply.heard), game=self.game.state())
            return False

        audio = reply.audio[0].result()
        if self.feeling(turn) == "[SIGH] ":
            self.sighed = True
        self.game.apply(said, turn, said, reply.speech_s)
        self.send(t="heard", text=turn.get("said", reply.heard))
        delay = round(time.perf_counter() - stopped_at, 2)
        m = reply.marks
        stages = {"hear": round(m["heard"] - m["asked"], 2), "think": round(m["thought"] - m["heard"], 2),
                  "voice": round(m["voiced"] - m["thought"], 2)}
        played = self.play(turn, audio, lambda: self.recording.add(self.game, turn, audio.parts, said, pcm, delay, stages))
        if not played and not self.mic.departure.is_set():
            raise ConnectionError("Playback failed")
        if self.game.over is None and not self.mic.departure.is_set():
            self.send(t="listening", game=self.game.state())
            return True
        return False

    def prepare_hint(self):
        """Draft only on eligible turns, in parallel with the caller's audio."""
        game = self.game
        if not nudge.due(game):
            return None
        # Keep the opt-in experiment's longer opening and single opportunity.
        if self.study and (game.idle < 3 or game.nudges):
            return None
        budget = work.Budget(9, self.mic.departure)
        return game.turn, budget, self.HINTS.submit(budget.run, nudge.draft, game)

    def send_hint(self, pending):
        """The microphone is about to open. Use a local hint if the draft isn't ready."""
        turn, _, future = pending
        try:
            suggestion = future.result(timeout=0)
        except (TimeoutError, CancelledError):
            suggestion = None
        except Exception as error:
            print(f"Using a local hint: {str(error)[-160:]}", flush=True)
            suggestion = None
        if self.mic.departure.is_set():
            return
        text = nudge.commit(self.game, turn, suggestion)
        if text and self.study != "coach":
            self.mic.hint_turn = turn
            self.send(t="nudge", text=text, turn=turn)

    def run(self, on_open=lambda: None, on_result=lambda result, note: None):
        game, scenario = self.game, self.game.s
        timed_out = threading.Event()
        timer = threading.Timer(scenario["limit_s"], lambda: (timed_out.set(), self.mic.frames.put(None)))
        timer.daemon = True
        first = turns.LiveTranscriber(self.transcribe, game.usage.stt, "mr-IN" if self.language == "mr-IN" else "hi-IN")
        second = turns.LiveTranscriber(lambda pcm: "", lambda seconds, live: live and game.usage.stt(seconds, live), "auto", sure=0.8)
        transcriber = turns.TwoEars(first, second, self.words)
        began, ended = time.monotonic(), "startup_failed"

        def unverified():
            game.over = game.over or "unverified"

        try:
            opening = game.opening()
            audio = work.Budget(departure=self.mic.departure).run(self.say, opening)
            self.send(t="start", game=game.state(), history=game.history_for_page())
            if not self.play(opening, audio, lambda: self.recording.add(game, opening, audio.parts)):
                raise ConnectionError("Opening audio did not play")
            game.usage.keep(opening, 0)
            on_open()
            began, ended = time.monotonic(), "error"
            timer.start()
            self.send(t="listening", game=game.state())
            turns.converse(self.mic, .5, nearby.near(speech_detector(), FRAME_MS), FRAME_MS, MIN_SPEECH_MS, MAX_TURN_S, IDLE_LIMIT_S,
                           transcriber, self.think, self.say, self.on_reply, lambda: self.send(t="again"),
                           on_retry=lambda: self.send(t="retry"), on_unverified=unverified)
            ended = game.over or ("hung_up" if self.mic.left or self.mic.closed else "timeout" if timed_out.is_set() else "left")
        except (ConnectionClosed, ConnectionError):
            ended = game.over or ("hung_up" if ended == "error" else ended)
            if not self.mic.closed:
                raise
        finally:
            timer.cancel()
            self.ended_by = "hangup" if self.mic.left else "socket" if self.mic.closed else "game"
            transcriber.close()
            elapsed = time.monotonic() - began
            self.recording.finish(game, ended, elapsed)
        if ended == "startup_failed" or (ended == "hung_up" and game.turn == game.initial_turn):
            return
        result = game.result(ended, elapsed)
        if SAVE and not PUBLIC and result["reason"] not in ("harm", "unverified"):
            if (self.study or self.follow_up) and (evidence := learning.events(game, self.mic.seen, self.study)):
                self.recording.data["learning"] = evidence
            if self.study:
                result["study"] = True
            if not game.practice:
                # Only a rendered hint with a subsequent answer can be reviewed.
                reviews = [{"turn": h["turn"] + 1, "hint": h["text"], "effect": game._effect(h["turn"]),
                            "forward": bool(game.impacts[h["turn"]].get("forward"))}
                           for h in game.nudges if h["turn"] in self.mic.seen and h["turn"] < game.turn]
                if reviews:
                    result["hint_review"] = reviews
        actions = on_result(result, None) or {}
        self.recording.data["result"] = result if SAVE else {
            k: v for k, v in result.items() if k in ("score", "points", "won", "reason", "elapsed", "meter",
                                                     "turns", "deal", "words", "ask", "hard", "practice", "skills")}
        if SAVE:
            actions["timings"] = [{"turn": t["turn"], "at": t["audio_at_s"]}
                                  for t in self.recording.data["turns"] if t["heard"]]
        if self.mic.closed:
            return
        self.send(t="result", result={**result, **actions}, call_id=self.recording.path.stem, started_at=self.recording.data["started_at"])
        debrief = work.Budget(20).run(lambda: self.interpreter.note(game.debrief(result), game.speaking.now))
        if debrief:
            on_result(result, debrief)
        self.recording.data.update(debrief=debrief if SAVE else None, usage=game.usage.saved())
        self.recording.sent(game)
        self.send(t="debrief", debrief=debrief)


    def explain(self):
        """Save and log why the call ended. Never what was said or by whom."""
        mic, since = self.mic, self.mic.paused_at
        paused = mic.paused_s + (time.monotonic() - since if since is not None else 0)
        about = {"by": self.ended_by, "close_code": self.ws.close_code, "pauses": mic.pauses, "paused_s": round(paused, 1),
                 "audio_error": bool(mic.audio_errors)}
        if SAVE:
            agent = " ".join(self.ws.request.headers.get_all("User-Agent"))
            about.update(close_reason=(self.ws.close_reason or "")[:120], **device(agent))
        self.recording.data["connection"] = about
        print(f"    ended: {self.recording.path.stem} {json.dumps({'ended': self.recording.data['ended'], **about})}", flush=True)


class Server:
    def __init__(self, client, code, team):
        self.client, self.code, self.team = client, code, team
        self.live = threading.Semaphore(MAX_LIVE)
        folder = ROOT / "private"
        folder.mkdir(parents=True, exist_ok=True)
        self.store = Store(folder / "game.sqlite3")
        self.replays = SavedReplays(self.store) if SAVE and not PUBLIC else Replays()
        # A temporary tunnel keeps personal scenarios and promises in memory.
        self.personal = Store() if PUBLIC else self.store
        self.calls = Daily(MAX_CALLS, self.store)
        self.made = Daily(MAX_MADE, self.store, "make")
        self.said = Daily(MAX_SAID, self.store, "say")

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
            signin = {"url": self.team.url, "key": self.team.key}      # both are public values
            body = json.dumps({"scenarios": scenarios.public(), "recording": SAVE, "signin": signin,
                               "hint_study": SAVE and not PUBLIC}).encode()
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
        """All model-backed requests belong to the signed-in visitor."""
        return self.team.player(token).account()

    def make_call(self, ws):
        """A call the player described: {"text", "food", "token"} in, {"call"} or {"error"} out."""
        try:
            asked = json.loads(ws.recv(timeout=10))
            text, food = str(asked.get("text", "")).strip()[:custom.TEXT_LIMIT], str(asked.get("food", ""))
            who = self.account(asked.get("token"))
            owner = who["id"]
            if asked.get("list") is True:
                answer = {"calls": [roman_all(custom.public(s)) for s in self.personal.scenarios(owner)]}
            else:
                answer = self.written(text, food, who, owner)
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

    def written(self, text, food, who, owner=None):
        if len(text) < 4:
            return {"error": "Describe the situation in a few words first."}
        if who["tokens"] == 0:
            return {"error": "You have no tokens left, so a new call could not be played."}
        if not self.made.take(who["id"], None if who["admin"] else EACH_MADE):
            return {"error": "No more made-up calls today. Play one from the list."}
        try:
            scenario = custom.make(self.client, text, food)
        except Exception as error:
            print(f"Made-up call failed: {str(error)[-200:]}", flush=True)
            return {"error": str(error) if isinstance(error, custom.Unusable) else "Could not write that call. Try again."}
        self.personal.save_scenario(owner or who["id"], scenario)
        return {"call": roman_all(custom.public(scenario))}

    def frontend_file(self, path):
        """A file from the built frontend on a temporary tunnel."""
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
        if not self.said.take(who["id"], None if who["admin"] else EACH_SAID):
            return answer(error="No more listening today.")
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
            name = hello["scenario"]
            if not isinstance(name, str) or len(name) > 100:
                raise ValueError()
            player_as = gender.choice(hello.get("as"))
            them = hello.get("them") if hello.get("them") in ("f", "m") else None
        except ConnectionClosed:
            return
        except (TimeoutError, ValueError, KeyError, TypeError, AttributeError):
            return self.end(ws, "That call does not exist. Go back and pick another.")
        if not self.live.acquire(blocking=False):
            return self.end(ws, "All lines are busy. Try again in a minute.")
        why, recording, player, slot, confirmed, call = "", None, None, None, False, None
        ticket = secrets.token_urlsafe(32)
        try:
            version.still(self.code)
            code = {**self.code, "page": version.page(self.code, hello.get("page"), ws.request.headers.get("Origin"))}
            player = self.team.player(hello.get("token"))
            who = player.account()
            owner = who["id"]
            scenario = scenarios.BY_ID.get(name) or self.personal.scenario(owner, name)
            if not scenario:
                return self.end(ws, "That call is unavailable. Pick another one.")
            retry, hard = hello.get("retry"), hello.get("hard") is True
            handle = hello.get("again") if hard else retry
            replay = self.replays.get(owner, name, handle) if handle is not None else None
            if handle is not None and (not replay or not hard and not replay.checkpoint):
                return self.end(ws, "That replay expired. Start a fresh call instead.")
            history, carry = {}, []
            if scenario.get("level", 1) > 1:
                synced = self.personal.campaign(owner, [] if PUBLIC else player.campaign())
                for earlier in scenarios.SCENARIOS:
                    if earlier["pack"] != scenario["pack"] or earlier.get("level", 0) >= scenario["level"]:
                        continue
                    row = synced.get(earlier["id"])
                    if not row or not row["won"]:
                        return self.end(ws, f"Win the call with {earlier['cast'][0]['name']} first.")
                    history[earlier["id"]] = row
                    if row.get("carry"):
                        carry.append(row["carry"])
            new = Recording(scenario, carry, code, who["name"], who["id"])
            if not self.calls.take(ticket=new.path.stem):
                return self.end(ws, "The lines are closed for today. Try again tomorrow.")
            slot = new.path.stem
            new.data["started_at"] = player.start(slot, name, code, PUBLIC, ticket)
            recording = new

            def confirm():
                nonlocal confirmed
                player.settle(slot, ticket, True)
                confirmed = True
                transfer = name == "guitar" and hello.get("study") == "transfer-v1"
                if SAVE and not PUBLIC and (name == "pm" or transfer) and not hard and not replay:
                    try:
                        if hello.get("study") == "mehta-v1":
                            call.study = self.store.enrol(owner)
                        if not call.study:
                            call.follow_up = self.store.study_active(owner)
                    except sqlite3.Error as error:
                        print(f"Playtest unavailable: {type(error).__name__}", flush=True)

            def remember(result, note):
                if scenario.get("level") and result["reason"] not in ("harm", "unverified") and not result.get("practice"):
                    self.personal.remember(owner, {
                        "scenario": name, "id": slot, "started_at": new.data["started_at"],
                        "score": result["score"], "won": result["won"], "deal": result.get("deal"),
                        "carry": " ".join(filter(None, [result.get("carry"), (note or {}).get("carry")])),
                        "commitments": result.get("commitments", [])})

                if note or result["reason"] in ("harm", "unverified") or result.get("practice"):
                    return {}
                index = result.get("weakest") if SAVE else None
                try:
                    handle = self.replays.save(owner, call.game, index)
                except (sqlite3.Error, TypeError, ValueError) as error:
                    # A missing practice link must never discard a completed result.
                    print(f"Practice unavailable: {type(error).__name__}", flush=True)
                    return {}
                if index is not None and not PUBLIC:
                    new.data["practice_link"] = {"handle": handle, "expires": int(time.time()) + self.replays.lifetime}
                return {"again": handle, **({"retry": handle} if index is not None else {})}

            call = Call(self.client, ws, scenario, carry, recording, player_as, them, campaign=history, hard=hard, replay=replay)
            call.run(on_open=confirm, on_result=remember)
        except (ConnectionClosed, ConnectionError):
            why = "The audio stopped. Please try again."
        except (version.Blocked, TeamError) as error:
            why = f"This call was not started. {error}"
        except Exception as error:
            why = "The call dropped on our side. Call again."
            print(f"    failed: {str(error)[-300:]}", flush=True)
        finally:
            try:
                if slot and not confirmed:
                    self.calls.release(slot)
                    # The reservation can have committed even if its HTTP response was lost.
                    try:
                        player.settle(slot, ticket, False)
                    except TeamError:
                        if recording:
                            # A disconnected hold expires and is returned by my_account.
                            why = "The call could not start. Check your token balance again in three minutes."
                    if recording:
                        recording.data["ended"] = "startup_failed"
                if recording:
                    if call:
                        try:
                            call.explain()
                        except Exception as error:      # the call must still be saved
                            print(f"    no reason logged: {type(error).__name__}", flush=True)
                    recording.close()
                    threading.Thread(target=player.upload_waiting, daemon=False).start()
            finally:
                self.live.release()
        self.end(ws, why)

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
    except (version.Blocked, TeamError) as error:
        sys.exit(f"Not started. {error}")
    print(f"Running commit {code['commit'][:7]} ({code['branch']}): {code['message']}", flush=True)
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

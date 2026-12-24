"""Scope Creep: the game server.

Usage: .venv/bin/python server.py [--public]
Opens the game at http://127.0.0.1:8765. With --public it also prints a
temporary public link (needs cloudflared) that works while this is running.
"""
import io
import json
import os
import queue
import re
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
from dotenv import load_dotenv
from sarvamai import SarvamAI
from websockets.datastructures import Headers
from websockets.exceptions import ConnectionClosed
from websockets.http11 import Response
from websockets.sync.server import serve

import scenarios
import turns
from game import Game

ROOT = Path(__file__).resolve().parent
PORT = int(os.environ.get("PORT", 8765))
MAX_LIVE = int(os.environ.get("MAX_LIVE_CALLS", 3))      # calls at the same time
MAX_CALLS = int(os.environ.get("MAX_CALLS", 150))        # per run, so a shared link cannot use up the credits
VOICE_MODEL = "bulbul:v4-flash"
MIC_RATE, VOICE_RATE = 16000, 24000
FRAME_MS = 30
FRAME_BYTES = MIC_RATE * FRAME_MS // 1000 * 2
MIN_SPEECH_MS = 250       # ignore clicks and coughs
MAX_TURN_S = 28           # the speech API accepts at most 30 seconds
IDLE_LIMIT_S = 45         # end the call if nobody speaks
VOICES = ThreadPoolExecutor(8)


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


class WebMic:
    """Audio frames arriving from the browser. Any text message means "I finished playing"."""

    def __init__(self, ws):
        self.ws, self.frames, self.played = ws, queue.Queue(), threading.Event()
        self.closed = False
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        try:
            for message in self.ws:
                if isinstance(message, str):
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

    def __init__(self, client, ws, scenario, carry):
        self.client, self.ws, self.mic = client, ws, WebMic(ws)
        self.game = Game(client, scenario, carry)

    def send(self, **message):
        self.ws.send(json.dumps(message, ensure_ascii=False))

    def transcribe(self, pcm):
        return self.client.speech_to_text.transcribe(
            file=("turn.wav", wav_bytes(pcm, MIC_RATE), "audio/wav"), model="saaras:v4", mode="codemix"
        ).transcript.strip()

    def voice(self, line):
        audio = b"".join(self.client.text_to_speech.convert_stream(
            text=line["say"], speaker=self.game.cast[line["who"]]["voice"], model=VOICE_MODEL,
            language_code="hi-IN" if re.search(r"[\u0900-\u097f]", line["say"]) else "en-IN",
            output_audio_codec="linear16", speech_sample_rate=VOICE_RATE,
        ))
        return audio[:len(audio) // 2 * 2]

    def say(self, turn, _said=None):
        """Voice every line of a turn at the same time."""
        return list(VOICES.map(lambda line: turns.twice(lambda: self.voice(line)), turn["lines"]))

    def play(self, turn, audio):
        """Send lines to the browser and wait until it has played them."""
        cast = self.game.cast
        self.mic.played.clear()
        self.send(t="lines", game=self.game.state(),
                  lines=[{"who": l["who"], "name": cast[l["who"]]["name"], "text": l["say"]} for l in turn["lines"]])
        for part in audio:
            self.ws.send(wav_bytes(part, VOICE_RATE))
        self.mic.played.wait(sum(len(part) for part in audio) / 2 / VOICE_RATE + 6)
        self.mic.drop_backlog()

    def on_reply(self, pcm, reply, stopped_at):
        turn, said = reply.text, reply.mood
        self.game.apply(reply.heard, turn, said)
        self.send(t="heard", text=reply.heard)
        self.play(turn, reply.audio[0].result())
        print(f"    {reply.heard!r} -> {turn['lines'][0]['say']!r} "
              f"[{time.perf_counter() - stopped_at:.1f}s, meter {self.game.meter}, offer {self.game.offer}]", flush=True)
        return self.game.over is None

    def run(self):
        game, scenario = self.game, self.game.s
        timed_out = threading.Event()
        timer = threading.Timer(scenario["limit_s"], lambda: (timed_out.set(), self.mic.frames.put(None)))
        timer.daemon = True
        transcriber = turns.LiveTranscriber(self.transcribe)
        began = time.monotonic()
        try:
            opening = game.opening()
            audio = self.say(opening)
            self.send(t="start", game=game.state())
            self.play(opening, audio)
            began = time.monotonic()
            timer.start()
            self.send(t="listening")
            turns.converse(self.mic, 0.5, speech_detector(), FRAME_MS, MIN_SPEECH_MS, MAX_TURN_S, IDLE_LIMIT_S,
                           transcriber, game.think, self.say, self.on_reply, lambda: self.send(t="again"))
        finally:
            timer.cancel()
            transcriber.close()
        if self.mic.closed:
            return                       # the player hung up: nothing to score
        reason = game.over or ("timeout" if timed_out.is_set() else "left")
        result = game.result(reason, time.monotonic() - began)
        self.send(t="result", result=result)
        print(f"    result: {result}", flush=True)
        self.send(t="debrief", debrief=game.debrief(result))


class Server:
    def __init__(self, client):
        self.client, self.live, self.calls = client, threading.Semaphore(MAX_LIVE), 0

    def page(self, connection, request):
        path = request.path.split("?")[0]
        if path == "/call":
            return None
        if path == "/":
            body, kind, status = (ROOT / "web" / "index.html").read_bytes(), "text/html; charset=utf-8", HTTPStatus.OK
        elif path == "/api/scenarios":
            body, kind, status = json.dumps(scenarios.public()).encode(), "application/json", HTTPStatus.OK
        else:
            body, kind, status = b"Not found", "text/plain", HTTPStatus.NOT_FOUND
        headers = Headers([("Content-Type", kind), ("Content-Length", str(len(body))),
                           ("Cache-Control", "no-store"), ("Connection", "close")])
        return Response(status.value, status.phrase, headers, body)

    def end(self, ws, why):
        try:
            ws.send(json.dumps({"t": "end", "why": why}))
        except ConnectionClosed:
            pass

    def handle(self, ws):
        try:
            hello = json.loads(ws.recv(timeout=10))
            scenario = scenarios.BY_ID[hello["scenario"]]
            carry = [c for c in hello.get("carry", []) if isinstance(c, str)]
        except ConnectionClosed:
            return
        except (TimeoutError, ValueError, KeyError, TypeError, AttributeError):
            return self.end(ws, "That call does not exist. Go back and pick another.")
        if self.calls >= MAX_CALLS:
            return self.end(ws, "The lines are closed for today. Try again tomorrow.")
        if not self.live.acquire(blocking=False):
            return self.end(ws, "All lines are busy. Try again in a minute.")
        self.calls += 1
        number, why = self.calls, ""
        print(f"Call {number}: {scenario['id']}", flush=True)
        try:
            Call(self.client, ws, scenario, carry).run()
        except (ConnectionClosed, ConnectionError):
            pass
        except Exception as error:
            why = "The call dropped on our side. Call again."
            print(f"    failed: {str(error)[-300:]}", flush=True)
        finally:
            self.live.release()
        self.end(ws, why)
        print(f"Call {number} ended", flush=True)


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
    load_dotenv(ROOT / ".env")
    if not os.environ.get("SARVAM_API_KEY"):
        sys.exit("Put your key in .env first: SARVAM_API_KEY=...")
    server = Server(SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"], timeout=20))
    tunnel = None
    with serve(server.handle, "127.0.0.1", PORT, process_request=server.page, ping_timeout=60, max_size=100_000) as web:
        threading.Thread(target=web.serve_forever, daemon=True).start()
        try:
            print(f"Scope Creep is running: http://127.0.0.1:{PORT}", flush=True)
            if "--public" in sys.argv:
                tunnel, address = open_tunnel()
                print(f"Public link: {address}", flush=True)
            print("Press Ctrl+C to stop.", flush=True)
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            pass
        finally:
            if tunnel:
                tunnel.terminate()
            web.shutdown()


if __name__ == "__main__":
    main()

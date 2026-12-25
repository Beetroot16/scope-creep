"""Turn-taking with little delay.

Speech is transcribed while it is spoken. At the first short pause a reply is
prepared in the background, and it is dropped if the speaker carries on.
"""
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import websockets.sync.client as ws_client

URL = ("wss://api.sarvam.ai/speech-to-text-realtime/ws?language_code={language}&model=saaras:v4"
       "&stream_type=fast&mode=codemix&endpointing=manual&encoding=linear16&sample_rate=16000")
PREPARE_MS = 300     # start preparing a reply after this much silence
BYTES_PER_S = 32000  # 16 kHz, 16 bit
RESUME_FRAMES = 4    # this much new speech in a row cancels a prepared reply
COMMIT_MS = 850      # treat the turn as finished after this much


class LiveTranscriber:
    """One connection for the call. Falls back to the normal API if it breaks."""

    def __init__(self, fallback, on_audio=None, language="hi-IN"):
        """on_audio(seconds, live) is told how much speech was sent, for the cost. language: the call's, as Sarvam writes it."""
        self.fallback, self.ws, self.on_audio, self.streamed = fallback, None, on_audio, 0
        self.url = URL.format(language=language)

    def _count(self):
        """Report the live audio sent since the last report."""
        streamed, self.streamed = self.streamed, 0
        if self.on_audio and streamed:
            self.on_audio(streamed / BYTES_PER_S, True)

    def _connect(self):
        self.close()
        self.ws = ws_client.connect(
            self.url, additional_headers={"api-subscription-key": os.environ["SARVAM_API_KEY"]}, open_timeout=4)

    def begin(self, frames):
        self.sent = list(frames)
        try:
            if self.ws is None:
                self._connect()
            try:
                self._start()
            except Exception:      # the server closes connections left idle for a minute
                self._connect()
                self._start()
        except Exception:
            self.close()

    def _start(self):
        self.ws.send(json.dumps({"event": "speech_start"}))
        for frame in self.sent:
            self.ws.send(frame)
            self.streamed += len(frame)

    def feed(self, frame):
        self.sent.append(frame)
        if self.ws:
            try:
                self.ws.send(frame)
                self.streamed += len(frame)
            except Exception:
                self.close()

    def finish(self):
        """Return a function that waits for the text of everything fed so far."""
        audio, ws = b"".join(self.sent), self.ws
        self._count()
        if ws:
            try:
                ws.send(json.dumps({"event": "speech_end"}))
            except Exception:
                self.close()
                ws = None

        def text():
            if ws:
                try:
                    deadline = time.monotonic() + 2.5
                    while (left := deadline - time.monotonic()) > 0:
                        message = json.loads(ws.recv(timeout=left))
                        if message.get("event") == "transcript.final":
                            return message.get("text", "").strip()
                        if message.get("event") == "error":
                            break
                except Exception:
                    pass
                self.close()
            if self.on_audio:
                self.on_audio(len(audio) / BYTES_PER_S, False)
            return twice(lambda: self.fallback(audio))
        return text

    def close(self):
        if self.ws:
            try:
                self.ws.close()
            except Exception:
                pass
        self.ws = None


def twice(job):
    """Run job, and once more if the connection blips."""
    try:
        return job()
    except Exception:
        time.sleep(0.3)
        return job()


class Reply:
    """A reply being prepared. Harmless to abandon."""
    WORKERS = ThreadPoolExecutor(8)

    def __init__(self, get_text, think, say):
        self.cancelled = threading.Event()
        self.ready = threading.Event()
        self.heard = self.text = self.mood = self.error = None
        self.audio = []
        self.marks = {"asked": time.perf_counter()}
        self.job = self.WORKERS.submit(self._run, get_text, think, say)

    def _run(self, get_text, think, say):
        try:
            self.heard = get_text()
            self.marks["heard"] = time.perf_counter()
            if self.cancelled.is_set() or not self.heard:
                return
            self.text, self.mood = twice(lambda: think(self.heard))
            self.marks["thought"] = time.perf_counter()
            if self.cancelled.is_set():
                return
            self.audio = [self.WORKERS.submit(twice, lambda: say(self.text, self.mood))]
            self.audio[0].result()
            self.marks["voiced"] = time.perf_counter()
        except Exception as error:
            self.error = error
        finally:
            self.ready.set()

    def cancel(self):
        self.cancelled.set()


def converse(mic, threshold, level, frame_ms, min_speech_ms, max_turn_s, idle_s, transcriber, think, say, on_reply, on_error=None):
    """Run the call. on_reply(pcm, reply, stopped_at) plays it and returns False to hang up."""
    before = []
    while True:
        frames, voiced, quiet, started, resumed, full = [], 0, 0, False, 0, False
        pieces, reply, stopped_at = [], None, 0.0
        waiting = time.monotonic()
        while True:
            frame = mic.frames.get()
            if frame is None:
                if reply is None or not reply.job:
                    return
                reply.ready.wait(20)
                if reply.heard and not reply.error:
                    on_reply(b"".join(frames), reply, stopped_at)
                return
            loud = level(frame) > threshold
            if not frames:
                before = (before + [frame])[-10:]
                if loud:
                    frames, voiced, quiet, before = list(before), 1, 0, []
                    stopped_at = time.perf_counter()
                elif time.monotonic() - waiting > idle_s:
                    return
                continue
            frames.append(frame)
            if reply and loud and not full:
                resumed += 1
                if resumed < RESUME_FRAMES:    # one click is not someone talking
                    quiet += 1
                    continue
            elif reply:
                resumed = 0
            if full:
                quiet += 1
            elif loud:
                voiced += 1
                quiet, stopped_at = 0, time.perf_counter()
                if reply:                      # they carried on, so the draft is stale
                    resumed = 0
                    reply.cancel()
                    if reply.heard is None:
                        reply.job.result()
                    pieces.append(reply.heard or "")
                    reply = None
                    transcriber.begin(frames[-(RESUME_FRAMES + 5):])
                    continue
            else:
                quiet += 1
            if reply is None:
                if started:
                    transcriber.feed(frame)
                elif voiced * frame_ms >= min_speech_ms:   # surely speech, not a click
                    transcriber.begin(frames)
                    started = True
                full = started and len(frames) * frame_ms >= max_turn_s * 1000
                if quiet * frame_ms >= PREPARE_MS or full:
                    if not started:
                        before, frames, voiced, quiet = frames[-10:], [], 0, 0
                        continue
                    get_text, earlier = transcriber.finish(), " ".join(p for p in pieces if p)
                    reply = Reply(lambda: f"{earlier} {get_text()}".strip(), think, say)
                    pieces = []
            elif quiet * frame_ms >= COMMIT_MS and reply.ready.is_set():
                break
        if reply.error:
            print(f"  That turn failed, try again: {str(reply.error)[-200:]}", flush=True)
            mic.drop_backlog()
            if on_error:
                on_error()
            continue
        if reply.heard and not on_reply(b"".join(frames), reply, stopped_at):
            return

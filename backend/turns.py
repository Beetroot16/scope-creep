"""Turn-taking with little delay.

Speech is transcribed while it is spoken. At the first short pause a reply is
prepared in the background, and it is dropped if the speaker carries on.
"""
import json
import os
import queue
import re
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
TRAILING_MS = 1500   # or after this much, when they stopped in the middle of a sentence
TRAILING = set("and but so because or if the a to with that then और लेकिन मगर पर क्योंकि कि अगर या मतलब तो".split())
SEND = object()      # among the microphone's frames: the player pressed send, so the turn ends here
RETRY_S = 6          # a failed request is tried again only this long after the first try


def trailing(text):
    """Whether what was heard so far stops in the middle of a sentence: "I need thirty days because"."""
    words = re.findall(r"[\w\u0900-\u097f']+", (text or "").lower())
    return bool(words) and not re.search(r"[?!\u0964]\s*$", text) and words[-1] in TRAILING


class LiveTranscriber:
    """One connection for the call. Falls back to the normal API if it breaks."""

    def __init__(self, fallback, on_audio=None, language="hi-IN", sure=0):
        """on_audio(seconds, live) is told how much speech was sent, for the cost. language: the call's, as Sarvam writes it.
        sure: with language "auto", words are left out when the service says it is less sure than this which language they are in. It does not always say."""
        self.sure = sure
        self.fallback, self.ws, self.on_audio, self.streamed = fallback, None, on_audio, 0
        self.fed = 0       # bytes sent on this connection: the service counts its times from the start of it
        self.url = URL.format(language=language)

    def _count(self):
        """Report the live audio sent since the last report."""
        streamed, self.streamed = self.streamed, 0
        if self.on_audio and streamed:
            self.on_audio(streamed / BYTES_PER_S, True)

    def _connect(self):
        self.close()
        self.ws = ws_client.connect(
            self.url, additional_headers={"api-subscription-key": os.environ["SARVAM_API_KEY"]}, open_timeout=3)
        self.fed = 0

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
        self.start_s = self.fed / BYTES_PER_S
        for frame in self.sent:
            self.ws.send(frame)
            self.streamed += len(frame)
            self.fed += len(frame)

    def feed(self, frame):
        self.sent.append(frame)
        if self.ws:
            try:
                self.ws.send(frame)
                self.streamed += len(frame)
                self.fed += len(frame)
            except Exception:
                self.close()

    def finish(self):
        """Return a function that waits for the text of everything fed so far.

        Speech longer than about 18 seconds comes back in pieces, the first while the player is still talking. Taking
        the first piece for the whole answer cut the answer short, and left the rest to be read as the next turn, so
        from then on the caller answered what had been said one turn before (25 December 2026). Each piece says where
        it ends: the last one ends where the audio does, and one that ends before this speech began is a leftover.
        """
        audio, ws = b"".join(self.sent), self.ws
        start_s, end_s = getattr(self, "start_s", 0), self.fed / BYTES_PER_S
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
                    deadline, pieces = time.monotonic() + 2.5, []
                    while (left := deadline - time.monotonic()) > 0:
                        message = json.loads(ws.recv(timeout=left))
                        if message.get("event") == "transcript.final":
                            ends = message.get("speech_end_s")
                            if ends is not None and ends <= start_s + 0.02:
                                continue
                            pieces.append(message.get("text", "").strip() if message.get("language_confidence", 1) >= self.sure else "")
                            if ends is None or ends >= end_s - 0.02:
                                return " ".join(p for p in pieces if p)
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


class TwoEars:
    """Two transcribers on the same speech: one that expects the call's language, and one that listens for any other.

    The second cannot do the job alone: it writes plain Hindi in English letters and calls it English. And the first writes
    Tamil in Hindi letters, which is noise to the game (Aravind's call, 27 December 2026). `choose(first, second)` picks the words."""
    LATE_S = 0.5      # how much longer than the first the second may take. Usually they finish together

    def __init__(self, first, second, choose):
        self.first, self.second, self.choose = first, second, choose

    def begin(self, frames):
        self.first.begin(frames)
        self.second.begin(frames)

    def feed(self, frame):
        self.first.feed(frame)
        self.second.feed(frame)

    def finish(self):
        first, second, got = self.first.finish(), self.second.finish(), []
        other = threading.Thread(target=lambda: got.append(second()), daemon=True)
        other.start()

        def text():
            words = first()
            other.join(self.LATE_S)
            return self.choose(words, got[0] if got else "")
        return text

    def close(self):
        self.first.close()
        self.second.close()


def twice(job):
    """Run job, and up to twice more if the connection blips, unless the first tries already took long."""
    until = time.monotonic() + RETRY_S
    for wait in (0.3, 0.8):
        try:
            return job()
        except Exception:
            if time.monotonic() > until:
                raise
            time.sleep(wait)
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
    """Run the call. on_reply(pcm, reply, stopped_at) plays it and returns False to hang up.

    A turn ends after a silence, or when SEND arrives: in a noisy room the silence may never come."""
    before = []
    while True:
        frames, voiced, quiet, started, resumed, full, sent = [], 0, 0, False, 0, False, False
        pieces, reply, stopped_at = [], None, 0.0
        waiting = fresh = time.monotonic()
        while True:
            try:
                frame = mic.frames.get(timeout=1)
            except queue.Empty:                # the microphone or the network stopped: do not wait for it for ever
                if reply and reply.ready.is_set():
                    break
                if time.monotonic() - fresh > idle_s:
                    return
                continue
            fresh = time.monotonic()
            if frame is None:
                if reply is None or not reply.job:
                    return
                reply.ready.wait(20)
                if reply.heard and not reply.error:
                    on_reply(b"".join(frames), reply, stopped_at)
                return
            if frame is SEND:
                sent, stopped_at = True, time.perf_counter()
                if reply is None and frames:
                    if not started:            # a word too short to be sure of: they say it was one
                        transcriber.begin(frames)
                    get_text, earlier = transcriber.finish(), " ".join(p for p in pieces if p)
                    reply = Reply(lambda: f"{earlier} {get_text()}".strip(), think, say)
                if reply:
                    reply.ready.wait(20)
                break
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
            elif reply.ready.is_set() and quiet * frame_ms >= (TRAILING_MS if trailing(reply.heard) and not full else COMMIT_MS):
                break
        if reply is None:                      # they pressed send and nothing had been said
            on_error and on_error()
            continue
        if not reply.ready.is_set():           # pressed send, and no answer in 20 seconds
            reply.cancel()
            reply.error = TimeoutError("no reply in time")
        if reply.error:
            print(f"  That turn failed, try again: {str(reply.error)[-200:]}", flush=True)
            mic.drop_backlog()
            if on_error:
                on_error()
            continue
        if not reply.heard:                    # they spoke and no words came back: say so, or they wait for an answer that is not coming
            if on_error and (sent or voiced * frame_ms >= 2 * min_speech_ms):
                on_error()
        elif not on_reply(b"".join(frames), reply, stopped_at):
            return

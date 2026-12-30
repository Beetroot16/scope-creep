"""Turn-taking with little delay.

Speech is transcribed while it is spoken. At the first short pause a reply is
prepared in the background, and it is dropped if the speaker carries on.
"""
import json
import os
import queue
import socket
import threading
import time
from concurrent.futures import CancelledError, ThreadPoolExecutor

from voice import work
from voice.endpointing import Pauses

import websockets.sync.client as ws_client
from websockets.protocol import State

URL = ("wss://api.sarvam.ai/speech-to-text-realtime/ws?language_code={language}&model=saaras:v4"
       "&stream_type=fast&mode=codemix&endpointing=manual&encoding=linear16&sample_rate=16000")
PREPARE_MS = 300     # start preparing a reply after this much silence
BYTES_PER_S = 32000  # 16 kHz, 16 bit
RESUME_FRAMES = 4    # this much new speech in a row cancels a prepared reply
RETRY = object()     # process the retained audio/text again, without asking the player to repeat it
SEND = object()      # among the microphone's frames: the player pressed send, so the turn ends here
RETRY_S = 6          # a failed request is tried again only this long after the first try
CLOSE_S = 1          # the longest that closing a live connection may hold up a call


class Connection(ws_client.ClientConnection):
    def close_socket(self):
        """Wake the reader first. On Linux, closing a socket does not wake a thread that is reading from it. One waiting for the
        rest of a TLS record would stay there, and the library waits for that thread without a limit: in close(), send() and recv()."""
        try:
            socket.socket.shutdown(self.socket, socket.SHUT_RDWR)      # the TCP socket's own: TLS may be in use by the reader
        except OSError:
            pass
        super().close_socket()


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
            self.url, additional_headers={"api-subscription-key": os.environ["SARVAM_API_KEY"]}, open_timeout=3, close_timeout=.3,
            create_connection=Connection)
        self.fed = 0

    def _send(self, message):
        """A connection that is closing is not worth waiting for: use the fallback."""
        if self.ws.state is not State.OPEN:
            raise ConnectionError("The live connection is closing")
        self.ws.send(message)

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
        self._send(json.dumps({"event": "speech_start"}))
        self.start_s = self.fed / BYTES_PER_S
        for frame in self.sent:
            self._send(frame)
            self.streamed += len(frame)
            self.fed += len(frame)

    def feed(self, frame):
        self.sent.append(frame)
        if self.ws:
            try:
                self._send(frame)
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
                self._send(json.dumps({"event": "speech_end"}))
            except Exception:
                self.close()
                ws = None

        def text():
            if ws:
                try:
                    deadline, pieces = time.monotonic() + work.remaining(2.5), []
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
                if self.ws is ws:
                    self.close()
            return self.recover(audio)
        return text

    def recover(self, audio):
        if self.on_audio:
            self.on_audio(len(audio) / BYTES_PER_S, False)
        return twice(lambda: self.fallback(audio))

    def close(self):
        ws, self.ws = self.ws, None
        if not ws:
            return

        def job():
            try:
                ws.close()
            except Exception:
                pass

        closing = threading.Thread(target=job, daemon=True)
        closing.start()
        closing.join(CLOSE_S)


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

        def listen():
            try:
                got.append(second())
            except Exception:
                pass  # The primary transcript is enough when auto-detection fails.

        def text():
            other = threading.Thread(target=work.bound(listen), daemon=True)
            other.start()
            try:
                words = first()
                other.join(work.remaining(self.LATE_S))
                return self.choose(words, got[0] if got else "")
            finally:
                if other.is_alive():
                    self.second.close()  # Never reuse a socket with a pending read.
        return text

    def recover(self, audio):
        # Only the primary transcriber has a batch fallback.
        return self.first.recover(audio)

    def close(self):
        self.first.close()
        self.second.close()


def twice(job):
    """Retry transient failures within the original time budget."""
    until = time.monotonic() + RETRY_S
    for delay in (.3, .8, None):
        work.check()
        try:
            return job()
        except CancelledError:
            raise
        except Exception:
            if delay is None or time.monotonic() + delay > until:
                raise
            work.pause(delay)


class Reply:
    """Speculation may be discarded; only the call thread can commit a reply."""
    WORKERS = ThreadPoolExecutor(8, thread_name_prefix="reply")
    SPEECH = ThreadPoolExecutor(8, thread_name_prefix="synthesis")

    def __init__(self, get_text, think, say, departure=None, prepared=None):
        self.budget = work.Budget(departure=departure)
        self.cancelled = self.budget.cancelled
        self.ready, self.transcribed = threading.Event(), threading.Event()
        self.heard = self.text = self.mood = self.error = None
        self.audio = []
        self.speech_s = 0
        self.marks = {"asked": time.perf_counter()}
        self.job = self.WORKERS.submit(self.budget.run, self._run, get_text, think, say, prepared)
        self.job.add_done_callback(self._finished)

    def _finished(self, job):
        error = CancelledError() if job.cancelled() else job.exception()
        if error or not self.audio:
            self.error = error
            self.ready.set()
        self.transcribed.set()

    def _run(self, get_text, think, say, prepared):
        self.heard = (get_text() or "").strip()
        self.marks["heard"] = time.perf_counter()
        self.transcribed.set()
        if not self.heard:
            return
        work.check()
        self.text, self.mood = prepared or twice(lambda: think(self.heard))
        self.marks["thought"] = time.perf_counter()
        work.check()
        if work.leaving():
            return

        def voice():
            def start():
                if work.leaving():
                    raise CancelledError()
                return say(self.text, self.mood)
            audio = twice(start)
            self.marks["voiced"] = time.perf_counter()
            return audio

        self.audio = [self.SPEECH.submit(self.budget.run, voice)]
        self.audio[0].add_done_callback(self._voiced)

    def _voiced(self, future):
        if future.cancelled():
            self.error = CancelledError()
        elif future.exception():
            self.error = future.exception()
        self.ready.set()

    def cancel(self):
        self.cancelled.set()
        for job in self.audio:
            job.cancel()

    def wait(self):
        while not self.ready.wait(min(.05, self.budget.remaining())):
            if self.text is not None and self.budget.departure and self.budget.departure.is_set():
                self.cancel()
                return
            if not self.budget.remaining():
                self.cancel()
                self.error = TimeoutError("No reply in time")
                self.ready.set()
                return


def converse(mic, threshold, level, frame_ms, min_speech_ms, max_turn_s, idle_s,
             transcriber, think, say, on_reply, on_error=None, on_retry=None, on_unverified=None):
    """Consume whole utterances, including the one in flight when the line ends.

    A resumed utterance reuses the first transcript. A retried utterance reuses
    its transcript and any completed decision. Neither commits a second turn.
    """
    before, pauses = [], Pauses()
    departure = getattr(mic, "departure", None)
    while True:
        frames, voiced, quiet, resumed = [], 0, 0, 0
        started = full = sent = final = recover = False
        earlier, reply, stopped_at = "", None, 0.
        waiting = fresh = time.monotonic()

        def resume():
            nonlocal reply, earlier, recover, voiced, quiet, resumed, stopped_at
            pauses.resumed(quiet * frame_ms)
            # Keep the words, discard the uncommitted decision and all of its speech.
            reply.transcribed.wait(reply.budget.remaining())
            reply.cancel()
            recover = recover or reply.heard is None
            earlier = reply.heard or ""
            reply = None
            voiced += resumed
            transcriber.begin(frames[-(resumed + 5):])
            quiet, resumed, stopped_at = 0, 0, time.perf_counter()

        def prepare():
            if not started:
                transcriber.begin(frames)
            finish, prefix = transcriber.finish(), earlier
            if recover:
                # Drain the last segment before reusing the live socket.
                def complete():
                    try:
                        finish()
                    finally:
                        transcriber.close()
                    return transcriber.recover(b"".join(frames))
            else:
                def complete():
                    return f"{prefix} {finish()}".strip()
            return Reply(complete, think, say, departure)

        while True:
            if reply and not reply.budget.remaining() and mic.frames.empty():
                reply.wait()
                break
            try:
                frame = mic.frames.get(timeout=.2 if reply else 1)
            except queue.Empty:
                if reply and reply.ready.is_set() and (time.perf_counter() - stopped_at) * 1000 >= pauses.wait(reply.heard):
                    break
                if time.monotonic() - fresh < idle_s:
                    continue
                frame = None
            fresh = time.monotonic()
            if frame is RETRY:
                continue
            if frame is None or frame is SEND:
                sent, final = frame is SEND, frame is None
                if reply and resumed:
                    resume()  # even the last 30–90 ms can complete a word or number
                if not reply and frames:
                    reply = prepare()
                if reply:
                    reply.wait()
                break
            loud = level(frame) > threshold
            if not frames:
                before = (before + [frame])[-10:]
                if loud:
                    frames, voiced, before = list(before), 1, []
                    stopped_at = time.perf_counter()
                elif time.monotonic() - waiting > idle_s:
                    return
                continue
            if not full:
                frames.append(frame)
            if reply and loud and not full:
                resumed += 1
                if resumed < RESUME_FRAMES:
                    continue
                resume()
                continue
            resumed = 0
            if loud and not full:
                voiced += 1
                quiet, stopped_at = 0, time.perf_counter()
            else:
                quiet += 1
            if reply is None:
                if started:
                    transcriber.feed(frame)
                elif voiced * frame_ms >= min_speech_ms:
                    transcriber.begin(frames)
                    started = True
                full = started and len(frames) * frame_ms >= max_turn_s * 1000
                if quiet * frame_ms >= PREPARE_MS or full:
                    if not started:
                        before, frames, voiced, quiet = frames[-10:], [], 0, 0
                        continue
                    reply = prepare()
            elif reply.ready.is_set() and (full or mic.frames.empty() and quiet * frame_ms >= pauses.wait(reply.heard)):
                break

        if not reply:
            if final:
                return
            if on_error:
                on_error()
            continue
        # Don't put model wait time into the recording or resend it to STT.
        end = len(frames) - max(0, quiet - PREPARE_MS // frame_ms)
        pcm = b"".join(frames[:min(end, max_turn_s * 1000 // frame_ms)])
        def departing():
            return bool(departure and departure.is_set())

        while reply.error and not final and not departing() and on_retry:
            reply.cancel()
            on_retry()
            until = time.monotonic() + idle_s
            while True:
                try:
                    choice = mic.frames.get(timeout=max(0, until - time.monotonic()))
                except queue.Empty:
                    choice = None
                if choice is None or choice is RETRY:
                    break
            final = choice is None
            # A hang-up still needs the final decision, even after TTS failed.
            if final and reply.text is None and not reply.heard:
                break
            words = reply.heard
            prepared = (reply.text, reply.mood) if reply.text is not None else None
            reply = Reply(lambda: words or transcriber.recover(pcm), think, say, departure, prepared)
            reply.wait()
        # TTS is irrelevant after hang-up. Keep an already completed assessment.
        if (reply.error and not (departing() and reply.text is not None)) or not reply.heard:
            if (final or departing() or getattr(mic, "left", False)) and (reply.error or voiced * frame_ms >= min_speech_ms):
                if on_unverified:
                    on_unverified()
                return
            if on_error and (reply.error or sent or voiced * frame_ms >= 2 * min_speech_ms):
                on_error()
        else:
            reply.speech_s = voiced * frame_ms / 1000
            pauses.spoke(reply.heard, reply.speech_s)
            if not on_reply(pcm, reply, stopped_at):
                return
        if final:
            return

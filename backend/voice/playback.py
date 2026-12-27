"""Ordered PCM streams from validated lines. Keep only this turn's recording in memory."""
from concurrent.futures import CancelledError, ThreadPoolExecutor
import queue
import threading
import time

from voice import work


VOICES = ThreadPoolExecutor(8, thread_name_prefix="audio")


class StreamError(Exception):
    """A validated line stopped after the player had already heard its beginning."""


class Speech:
    def __init__(self, lines, generate):
        self.stop = threading.Event()
        self.until = time.monotonic() + work.remaining(work.TURN_SECONDS)
        self.parts = [bytearray() for _ in lines]
        self.streams = [queue.Queue() for _ in lines]
        self.jobs = [VOICES.submit(work.bound(self._produce, generate, line, stream))
                     for line, stream in zip(lines, self.streams)]
        # No state is committed until the first sound has actually been synthesized.
        try:
            self.first = self._get(self.streams[0])
            if self.first is None:
                raise CancelledError() if work.leaving() else ValueError("No speech")
        except Exception:
            self.cancel()
            raise

    def _produce(self, generate, line, stream):
        try:
            work.check()
            if self.stop.is_set() or work.leaving():
                return
            for chunk in generate(line):
                work.check()
                if self.stop.is_set() or work.leaving():
                    return
                if chunk:
                    stream.put(chunk)
        except Exception as error:
            stream.put(error)
        finally:
            stream.put(None)

    def _get(self, stream, interrupted=None):
        while True:
            work.check()
            if self.stop.is_set() or work.leaving() or interrupted and interrupted.is_set():
                raise CancelledError()
            left = self.until - time.monotonic()
            if left <= 0:
                raise TimeoutError("Speech did not arrive")
            try:
                part = stream.get(timeout=min(left, .05))
            except queue.Empty:
                continue
            if isinstance(part, Exception):
                raise part
            return part

    def chunks(self, interrupted=None):
        try:
            for i, stream in enumerate(self.streams):
                part = self.first if i == 0 else self._get(stream, interrupted)
                if part is None:
                    raise ValueError("Missing speaker")
                while part is not None:
                    if interrupted and interrupted.is_set():
                        return
                    self.parts[i].extend(part)
                    yield i, part
                    part = self._get(stream, interrupted)
        except CancelledError:
            if not (interrupted and interrupted.is_set()):
                raise
        except Exception as error:
            raise StreamError() from error

    def cancel(self):
        self.stop.set()
        for job in self.jobs:
            job.cancel()

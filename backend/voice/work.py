"""One time budget for an utterance, including retries, review and speech."""
import threading
import time
from concurrent.futures import CancelledError
from contextvars import ContextVar, copy_context


TURN_SECONDS = 16
_active = ContextVar("voice_work", default=None)


class Budget:
    def __init__(self, seconds=TURN_SECONDS, departure=None):
        self.until = time.monotonic() + seconds
        self.cancelled = threading.Event()
        self.departure = departure

    def remaining(self):
        return max(0, self.until - time.monotonic())

    def run(self, fn, *args):
        token = _active.set(self)
        try:
            check()
            return fn(*args)
        finally:
            _active.reset(token)


def bound(fn, *args):
    """Pass the deadline through thread and executor boundaries."""
    ctx = copy_context()
    return lambda: ctx.run(fn, *args)


def check():
    job = _active.get()
    if job is not None:
        if job.cancelled.is_set():
            raise CancelledError()
        if not job.remaining():
            raise TimeoutError("Voice turn timed out")


def leaving():
    job = _active.get()
    return bool(job and job.departure and job.departure.is_set())


def remaining(seconds):
    check()
    job = _active.get()
    return min(seconds, job.remaining()) if job else seconds


def options(config):
    return {**config, "timeout_in_seconds": remaining(config["timeout_in_seconds"])}


def pause(seconds):
    job = _active.get()
    if job:
        job.cancelled.wait(remaining(seconds))
        check()
    else:
        time.sleep(seconds)

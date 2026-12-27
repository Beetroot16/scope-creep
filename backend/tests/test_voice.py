import queue
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import turns
from server import Daily


class Transcript:
    def __init__(self, *pieces):
        self.pieces = iter(pieces)
        self.parts = []

    def begin(self, frames):
        self.parts.append(list(frames))

    def feed(self, frame):
        self.parts[-1].append(frame)

    def finish(self):
        return lambda: next(self.pieces)

    def close(self):
        pass


def simulate(frames, *texts):
    mic = SimpleNamespace(frames=queue.Queue(), drop_backlog=lambda: None)
    for frame in frames:
        mic.frames.put(frame)
    mic.frames.put(None)
    heard = []
    turns.converse(mic, .5, lambda frame: frame == b'x', 30, 250, 28, 45, Transcript(*texts),
                   lambda text: ({"text": text}, text), lambda *_: [b'voice'],
                   lambda pcm, reply, at: heard.append(reply.heard) or True)
    return heard


class Voice(unittest.TestCase):
    def test_hangup_flushes_the_last_utterance_on_both_sides_of_a_pause(self):
        for silence in (0, 1, 9, 10, 11, 20, 30):
            with self.subTest(silence=silence):
                self.assertEqual(simulate([b'x'] * 14 + [b'-'] * silence, "My code is 123456"), ["My code is 123456"])

    def test_hangup_after_resuming_keeps_both_halves(self):
        self.assertEqual(simulate([b'x'] * 14 + [b'-'] * 12 + [b'x'] * 10, "My code", "is 123456"),
                         ["My code is 123456"])

    def test_empty_sends_and_silence_are_not_speech(self):
        self.assertEqual(simulate([b'-'] * 30 + [turns.SEND] * 3), [])


class Limits(unittest.TestCase):
    def test_last_slot_only_goes_to_one_worker(self):
        cap = Daily(1)
        # Hold all readers between checking and spending if take uses a separate check.
        gate, read = threading.Barrier(3), cap.full
        def full():
            result = read()
            gate.wait(timeout=2)
            return result
        cap.full = full
        with ThreadPoolExecutor(3) as workers:
            self.assertEqual(sum(workers.map(lambda _: cap.take(), range(3))), 1)


class Pipeline(unittest.TestCase):
    def test_thinking_does_not_wait_on_its_own_pool(self):
        from unittest.mock import patch
        barrier = threading.Barrier(2)
        def think(s):
            barrier.wait(1)
            return s, s
        with ThreadPoolExecutor(2) as pool, patch.object(turns.Reply, "WORKERS", pool):
            replies = [turns.Reply(lambda: "answer", think, lambda *_: [b"ok"]) for _ in range(2)]
            try:
                self.assertTrue(all(r.ready.wait(1) for r in replies))
            finally:
                for r in replies:
                    r.cancel()
                pool.shutdown(wait=False, cancel_futures=True)

    def test_cancellation_interrupts_backoff(self):
        attempted = threading.Event()
        def fail(_):
            attempted.set()
            raise OSError("temporary")
        reply = turns.Reply(lambda: "answer", fail, lambda *_: [b"ok"])
        self.assertTrue(attempted.wait(1))
        reply.cancel()
        self.assertTrue(reply.ready.wait(.2))

    def test_retry_reuses_completed_text(self):
        if not hasattr(turns, "RETRY"):
            self.fail("missing retry after a failed turn")
        mic = SimpleNamespace(frames=queue.Queue())
        for frame in [b'x']*15 + [turns.SEND]:
            mic.frames.put(frame)
        heard, down = [], [True]
        def retry():
            down[0] = False
            mic.frames.put(turns.RETRY)
        def think(s):
            if down[0]:
                raise OSError("service unavailable")
            return s, s
        turns.converse(mic, .5, lambda f: 1, 30, 250, 28, 10, Transcript("Keep my words"), think, lambda *_: [],
                       lambda pcm, r, at: heard.append(r.heard) or False, on_retry=retry)
        self.assertEqual(heard, ["Keep my words"])

    def test_timing_adapts_within_limits(self):
        self.assertTrue(hasattr(turns, "Pauses"))
        pause = turns.Pauses()
        usual = pause.wait("OK")
        pause.resumed(840)
        pause.spoke("I need more time", 4)
        self.assertGreater(pause.wait("OK"), usual)
        self.assertGreater(pause.wait("I want to"), pause.wait("I want it"))
        pause.resumed(9000)
        self.assertLessEqual(pause.wait("OK"), 1500)


class LastWords(unittest.TestCase):
    def test_final_short_resumption_is_included_before_hangup_or_send(self):
        for tail in (1, 2, 3):
            for end in ([], [turns.SEND]):
                frames = [b'x'] * 14 + [b'-'] * 12 + [b'x'] * tail + end
                self.assertEqual(simulate(frames, "my code is", "1234"), ["my code is 1234"])

    def test_a_complete_assessment_survives_tts_failure_on_hangup(self):
        mic = SimpleNamespace(frames=queue.Queue(), departure=threading.Event())
        for frame in [b'x'] * 12 + [None]:
            mic.frames.put(frame)
        heard = []
        def say(*_):
            mic.departure.set()
            raise OSError("speech lost")
        from unittest.mock import patch
        with patch.object(turns, "RETRY_S", 0):
            turns.converse(mic, .5, lambda f: True, 30, 250, 28, 10, Transcript("my code is 1234"),
                           lambda s: ({"failed": True}, s), say,
                           lambda pcm, r, at: heard.append(r.text), on_unverified=lambda: heard.append("unknown"))
        self.assertEqual(heard, [{"failed": True}])

    def test_prepared_answer_cannot_swallow_another_phrase_in_the_queue(self):
        # Simulate a delayed worker with an entire second phrase buffered at the endpoint.
        from unittest.mock import patch
        def ready(r, *args, **kwargs):
            initialize(r, *args, **kwargs)
            self.assertTrue(r.ready.wait(1))
        initialize = turns.Reply.__init__
        with patch.object(turns.Reply, "__init__", ready):
            self.assertEqual(simulate([b'x']*20 + [b'-']*40 + [b'x']*12, "My code is", "4567"),
                             ["My code is 4567"])

class MultilingualRetry(unittest.TestCase):
    def test_retry_recovers_whole_utterance_on_primary(self):
        primary = SimpleNamespace(recover=lambda audio: audio.decode())
        pair = turns.TwoEars(primary, None, None)
        self.assertEqual(pair.recover(b"before and after pause"), "before and after pause")

    def test_secondary_failure_keeps_primary_words(self):
        pair = turns.TwoEars(Transcript("heard it"), Transcript(), lambda a, b: b or a)
        self.assertEqual(pair.finish()(), "heard it")

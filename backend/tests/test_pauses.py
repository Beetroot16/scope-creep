"""Sound the browser pauses, and the record of why a call ended."""
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from websockets.sync.client import connect
from websockets.sync.server import serve

import insights
import server
from scenarios import BY_ID
from test_playback import Socket
from test_rules import Script
from test_voice import Transcript

IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 26_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.1 Mobile/15E148 Safari/604.1"


class Local(unittest.TestCase):
    save = True

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name, value in (("ROOT", self.root), ("SAVE", self.save), ("ACK_S", .3), ("PAUSE_LIMIT_S", 1.5)):
            self.patch(server, name, value)
        self.patch(server.turns, "LiveTranscriber", lambda *a, **k: Transcript())
        self.patch(server, "speech_detector", lambda: None)
        self.patch(server.nearby, "near", lambda *a: lambda frame: False)
        self.client = Script()
        self.client.text_to_speech = SimpleNamespace(convert_stream=lambda **kw: iter([bytes(4800)]))      # 0.1 s

    def patch(self, *args):
        patcher = patch.object(*args)
        patcher.start()
        self.addCleanup(patcher.stop)


class Pauses(Local):
    def opening(self, *script):
        """Run a call whose page answers audio_end with these messages. A number is a wait. Returns what went out, if it began, the seconds and the error."""
        socket = Socket()
        self.addCleanup(socket.inbox.put, None)
        send, opened, error = socket.send, [], None
        socket.ack = "ignored"

        def page():
            for step in script:
                time.sleep(step) if isinstance(step, (int, float)) else socket.inbox.put(step)

        def received(message):
            send(message)
            if isinstance(message, str) and json.loads(message)["t"] == "audio_end":
                threading.Thread(target=page, daemon=True).start()
            if isinstance(message, str) and json.loads(message)["t"] == "listening":
                socket.inbox.put("hangup")

        socket.send = received
        call = server.Call(self.client, socket, BY_ID["kyc"], [], server.Recording(BY_ID["kyc"], [], {}, "Local", "owner"))
        self.call, began = call, time.monotonic()
        try:
            call.run(on_open=lambda: opened.append(True))
        except ConnectionError as failure:
            error = failure
        return [m["t"] for m in socket.sent if isinstance(m, dict)], bool(opened), time.monotonic() - began, error

    def test_an_opening_that_pauses_and_resumes_starts_the_call(self):
        sent, opened, seconds, error = self.opening("audio_paused", .9, "audio_running", .25, "played")
        self.assertIsNone(error)
        self.assertTrue(opened)
        self.assertIn("listening", sent)
        self.assertGreater(seconds, 1)      # over twice the wait without a pause
        self.assertEqual(self.call.mic.pauses, 1)
        self.assertAlmostEqual(self.call.mic.paused_s, .9, delta=.2)

    def test_an_opening_that_stays_paused_ends_within_the_cap(self):
        _, opened, seconds, error = self.opening("audio_paused")
        self.assertIsNotNone(error)
        self.assertFalse(opened)
        self.assertGreater(seconds, 1.5)
        self.assertLess(seconds, 2.6)

    def test_pausing_again_and_again_does_not_pass_the_cap(self):
        _, opened, seconds, _ = self.opening(*["audio_paused", .2, "audio_running", .1] * 12)
        self.assertFalse(opened)
        self.assertLess(seconds, 2.6)

    def test_leaving_during_a_pause_ends_at_once(self):
        for last in ("hangup", None):      # pressed, or the connection closed
            with self.subTest(last=last):
                _, opened, seconds, _ = self.opening("audio_paused", .1, last)
                self.assertFalse(opened)
                self.assertLess(seconds, .7)
                self.assertEqual(self.call.ended_by, "hangup" if last else "socket")

    def test_failed_audio_still_fails_the_opening(self):
        _, opened, seconds, error = self.opening("audio_error")
        self.assertIsNotNone(error)
        self.assertFalse(opened)
        self.assertLess(seconds, .7)

    def test_a_pause_on_the_players_turn_is_counted_and_is_not_speech(self):
        socket = Socket()
        self.addCleanup(socket.inbox.put, None)
        mic = server.WebMic(socket)
        for message in ("audio_running", "audio_paused", "audio_paused", "audio_running", "hangup"):
            socket.inbox.put(message)
        self.assertTrue(mic.departure.wait(1))
        self.assertEqual((mic.pauses, mic.paused_at, mic.frames.qsize()), (1, None, 1))


class Endings(Local):
    """Through the real handler and a real socket, with only the services replaced."""

    def played(self, page):
        player = SimpleNamespace(account=lambda: {"id": "owner", "name": "Private Name", "tokens": 1, "admin": False},
                                 start=lambda *a: "2026-12-30T00:00:00Z", settle=lambda *a: None, upload_waiting=lambda: None)
        self.patch(server.version, "still", lambda code: None)
        self.patch(server.version, "page", lambda *a: "same")
        game = server.Server(self.client, {"commit": "abc"}, SimpleNamespace(player=lambda token: player))
        self.addCleanup(game.store.close)
        printed, done, handle = io.StringIO(), threading.Event(), game.handle

        def handled(ws):
            try:
                handle(ws)
            finally:
                done.set()

        with redirect_stdout(printed), serve(handled, "127.0.0.1", 0) as web:
            threading.Thread(target=web.serve_forever, daemon=True).start()
            with connect(f"ws://127.0.0.1:{web.socket.getsockname()[1]}/call", user_agent_header=IPHONE) as ws:
                ws.send(json.dumps({"scenario": "kyc", "token": "secret-token"}))
                page(ws)
                self.assertTrue(done.wait(5))
            web.shutdown()
        path, = (self.root / "private" / "calls").glob("*.json")
        line, = [l for l in printed.getvalue().splitlines() if "ended:" in l]
        return json.loads(path.read_text()), line, path.stem

    @staticmethod
    def until(ws, kind):
        while True:
            message = ws.recv(timeout=5)
            if isinstance(message, str) and json.loads(message)["t"] == kind:
                return

    def closes(self, ws):
        self.until(ws, "audio_end")
        for message in ("audio_paused", "audio_running", "played"):
            ws.send(message)
        self.until(ws, "listening")
        ws.close(1001, "going away")

    def test_a_closed_connection_is_told_from_a_hangup(self):
        data, line, id = self.played(self.closes)
        about = data["connection"]
        self.assertEqual({k: about[k] for k in ("by", "close_code", "close_reason", "pauses", "audio_error", "browser", "os")},
                         {"by": "socket", "close_code": 1001, "close_reason": "going away", "pauses": 1, "audio_error": False,
                          "browser": "Safari", "os": "iOS"})
        self.assertEqual(data["ended"], "hung_up")
        self.assertIn(id, line)
        for private in ("Private Name", "secret-token", "Mozilla", "26_1", data["turns"][0]["lines"][0]["say"]):
            self.assertNotIn(private, line)
        self.assertNotIn("Mozilla", json.dumps(data))
        self.assertEqual(insights.load(id, data)["ending"], "Player hung up")      # the dashboard takes the new field

    def test_a_hangup_is_recorded(self):
        def hangs_up(ws):
            self.until(ws, "audio_end")
            ws.send("played")
            self.until(ws, "listening")
            ws.send("hangup")

        data, _, _ = self.played(hangs_up)
        self.assertEqual((data["connection"]["by"], data["connection"]["close_code"]), ("hangup", None))

    def test_failed_audio_is_recorded(self):
        def fails(ws):
            self.until(ws, "audio_end")
            ws.send("audio_error")

        data, _, _ = self.played(fails)
        self.assertEqual((data["ended"], data["connection"]["by"], data["connection"]["audio_error"]), ("startup_failed", "game", True))


class EndingsWithoutSaving(Endings):
    save = False

    def test_a_closed_connection_is_told_from_a_hangup(self):
        data, line, _ = self.played(self.closes)
        self.assertEqual(set(data["connection"]), {"by", "close_code", "pauses", "paused_s", "audio_error"})
        self.assertNotIn("Safari", line)


class Devices(unittest.TestCase):
    def test_only_coarse_names_are_kept(self):
        for agent, browser, system in (
                (IPHONE, "Safari", "iOS"),
                (IPHONE.replace("Version/26.1", "CriOS/143.0"), "Chrome", "iOS"),
                ("Mozilla/5.0 (Linux; Android 16; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0 Mobile Safari/537.36", "Chrome", "Android"),
                ("Mozilla/5.0 (Windows NT 10.0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0 Safari/537.36 Edg/143.0", "Edge", "Windows"),
                ("", "other", "other")):
            self.assertEqual(server.device(agent), {"browser": browser, "os": system})


if __name__ == "__main__":
    unittest.main()

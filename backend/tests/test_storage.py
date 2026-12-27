from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import server
from scenarios import BY_ID


class StorageFixture(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        patcher = patch.object(server, "ROOT", Path(self.folder.name))
        patcher.start()
        self.addCleanup(patcher.stop)

    def server(self):
        instance = server.Server(None, {}, None)
        if hasattr(instance, "store"):
            self.addCleanup(instance.store.close)
        return instance


class Storage(StorageFixture):
    def test_daily_slot_survives_restart_and_resets_next_day(self):
        with patch.object(server, "MAX_CALLS", 1):
            first = self.server()
            self.assertTrue(first.calls.take())
            second = self.server()
            self.assertFalse(second.calls.take())
            with patch("time.strftime", return_value="2099-12-31"):
                self.assertTrue(second.calls.take())
                self.assertFalse(first.calls.take())

    def test_thread_and_process_safe_budget_and_atomic_player_limit(self):
        with patch.object(server, "MAX_MADE", 2):
            servers = [self.server() for _ in range(4)]
            self.assertTrue(hasattr(servers[0], "store"))
            barrier = threading.Barrier(4)
            def try_make(instance):
                barrier.wait(2)
                return instance.made.take("one", 1)
            with ThreadPoolExecutor(4) as pool:
                self.assertEqual(sum(pool.map(try_make, servers)), 1)
            self.assertTrue(servers[1].made.take("two", 1))
            self.assertFalse(servers[2].made.take("three", 1))

    def test_startup_slot_can_be_returned_only_once(self):
        with patch.object(server, "MAX_CALLS", 1):
            calls = self.server().calls
            self.assertTrue(hasattr(calls, "release"))
            self.assertTrue(calls.take(ticket="a"))
            self.assertFalse(calls.take(ticket="b"))
            calls.release("a")
            self.assertTrue(calls.take(ticket="b"))
            calls.release("a")
            self.assertFalse(calls.take(ticket="c"))

    def test_private_custom_survives_restart_and_requires_owner(self):
        s = self.server()
        custom = {**BY_ID["goa"], "id": "own-demo", "pack": "Yours"}
        with patch("custom.make", return_value=custom):
            answer = s.written("I want to travel", "laddu", {"admin": False, "tokens": 1, "id": "alice"})
        self.assertEqual(answer["call"]["id"], "own-demo")
        later = self.server()
        self.assertTrue(hasattr(later, "store"))
        self.assertEqual(later.store.scenario("alice", "own-demo")["id"], "own-demo")
        self.assertIsNone(later.store.scenario("bob", "own-demo"))
        self.assertEqual(later.store.scenarios("bob"), [])
        self.assertEqual(len(later.store.scenarios("alice")), 1)

    def test_earlier_win_survives_newer_loss_but_promises_do_not_go_backwards(self):
        s = self.server()
        self.assertTrue(hasattr(s, "store"))
        old = dict(scenario="pm", id="older", started_at="2026-12-20T10:00:00Z", won=True, score=152, carry="Friday")
        new = dict(scenario="pm", id="newer", started_at="2026-12-21T10:00:00Z", won=False, score=50, carry="Monday")
        s.store.remember("alice", new)
        s.store.remember("alice", old)
        later = self.server()
        self.assertFalse(later.store.campaign("bob", []))
        row = later.store.campaign("alice", [old])["pm"]
        self.assertEqual((row["carry"], row["id"]), ("Monday", "newer"))
        self.assertTrue(row["won"])
        self.assertEqual(row["score"], 152)


class Gates(StorageFixture):
    # Exercise the real request routing with a stand-in account and no speech service.
    def route(self, name, *, won=False, started=True, lost_response=False, retry=None):
        import json
        from types import SimpleNamespace
        from unittest.mock import Mock
        account = Mock()
        account.account.return_value = {"id": "alice", "name": "Alice", "tokens": 1, "admin": False}
        account.session.return_value = {"user": "alice"}
        account.campaign.return_value = [dict(scenario="pm", id="c1", started_at="2026-12-01T00:00:00Z",
                                                won=won, score=105, carry="30 days", deal=30, commitments=[])]
        account.start.return_value = "2026-12-12T12:00:00Z"
        if lost_response:
            account.start.side_effect = server.TeamError("Response lost after reserving")
        svc = self.server()
        svc.team = Mock()
        svc.team.player.return_value = account
        ws = Mock(request=SimpleNamespace(path="/call", headers={}))
        ws.recv.return_value = json.dumps({"scenario": name, "carry": ["player-forged"], "token": "fake", "retry": retry})
        def run(on_open=None, **kwargs):
            if not started:
                raise ConnectionError("opening failed")
            if on_open:
                on_open()
        with patch("version.still"), patch("version.page", return_value="local"), patch("server.Call") as call:
            call.return_value.run.side_effect = run
            svc.handle(ws)
        return account, svc, ws, call

    def test_direct_socket_cannot_start_a_locked_level(self):
        account, _, ws, _ = self.route("founder")
        self.assertFalse(account.start.called)
        self.assertIn("Mehta", ws.send.call_args.args[0])

    def test_new_call_uses_server_history_and_confirms_once(self):
        account, _, _, call = self.route("founder", won=True)
        self.assertEqual(call.call_args.args[3], ["30 days"])
        self.assertEqual(account.settle.call_count, 1)
        self.assertTrue(account.settle.call_args.args[-1])

    def test_opening_failure_restores_token_and_daily_slot(self):
        with patch.object(server, "MAX_CALLS", 1):
            account, svc, _, _ = self.route("pm", started=False)
        self.assertEqual(account.settle.call_count, 1)
        self.assertFalse(account.settle.call_args.args[-1])
        self.assertFalse(svc.calls.full())

    def test_lost_reservation_response_still_attempts_immediate_refund(self):
        account, _, _, _ = self.route("pm", lost_response=True)
        self.assertEqual(account.settle.call_count, 1)
        self.assertEqual(account.start.call_args.args[0], account.settle.call_args.args[0])
        self.assertEqual(account.start.call_args.args[-1], account.settle.call_args.args[1])
        self.assertFalse(account.settle.call_args.args[-1])

    def test_expired_practice_never_reserves_a_token(self):
        account, _, ws, _ = self.route("pm", retry="expired")
        self.assertFalse(account.start.called)
        self.assertIn("expired", ws.send.call_args.args[0])

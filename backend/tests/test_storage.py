from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import threading
import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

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
    def test_signed_in_retry_survives_restart_without_exposing_other_accounts(self):
        from test_rules import Game, Script, play
        g = Game(Script({"tactics": ["plan"], "push": "good", "commitment_item": "demo", "deadline": "Friday"},
                        opinions={"reason": .9}), BY_ID["pm"], seed="demo")
        g.opening()
        play(g, "I can have a demo ready by Friday.")
        play(g, "I need time.")
        first = self.server()
        with patch("time.time", return_value=100):
            handle = first.replays.save("alice", g, 1)
        with patch("time.time", return_value=86400):
            second = self.server()
            self.assertIsNone(second.replays.get("bob", "pm", handle))
            self.assertIsNone(second.replays.get("alice", "guitar", handle))
            branch = second.replays.get("alice", "pm", handle).checkpoint.resume(Script())
            before = g.checkpoint(1).resume(None)
            self.assertEqual(branch.memory, before.memory)
            self.assertEqual(branch.history_for_page(), before.history_for_page())
            self.assertEqual(branch.transcript, before.transcript)
            self.assertTrue(branch.practice)
            play(branch, "Nothing can be delivered until next month.")
            self.assertTrue(branch.impacts[-1]["conflict"])
            self.assertEqual(second.replays.get("alice", "pm", handle).checkpoint.resume(None).turn, 1)
        with patch("time.time", return_value=100 + 7 * 86400):
            self.assertIsNone(second.replays.get("alice", "pm", handle))

    def test_all_scenarios_can_roundtrip_practice_state(self):
        from engine.state import Checkpoint
        from test_rules import Game, Script, play
        for name, scenario in BY_ID.items():
            with self.subTest(name=name):
                game = Game(Script(), scenario, seed="roundtrip")
                game.opening()
                play(game, "Can you tell me why?")
                saved = Checkpoint(game)
                branch = Checkpoint.load(saved.dump()).resume(Script())
                self.assertEqual(branch.state(), game.state())
                self.assertEqual(branch.memory, game.memory)
                self.assertEqual(branch.speaking, game.speaking)
                self.assertEqual(branch.history_for_page(), game.history_for_page())
                self.assertEqual(branch.opening(), saved.resume(Script()).opening())
                if not branch.over:
                    play(branch, "Could we look at the other options?")
                    self.assertEqual(branch.turn, 2)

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
    def route(self, name, *, won=False, started=True, lost_response=False, retry=None, **options):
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
        ws.recv.return_value = json.dumps({"scenario": name, "carry": ["player-forged"], "token": "fake", "retry": retry, **options})
        def run(on_open=None, **kwargs):
            if not started:
                raise ConnectionError("opening failed")
            if on_open:
                on_open()
        with patch("version.still"), patch("version.page", return_value="local"), patch("server.Call") as call:
            call.return_value.study = None
            call.return_value.follow_up = False
            call.return_value.run.side_effect = run
            svc.handle(ws)
        return account, svc, ws, call

    def test_visitors_cannot_spend_host_tokens_even_on_a_public_link(self):
        for public in (True, False):
            with patch("server.PUBLIC", public), patch("version.still"), patch("version.page", return_value="local"):
                svc = self.server()
                if public:
                    self.addCleanup(svc.personal.close)
                svc.team = Mock(url="https://auth.example", key="test")
                svc.team.player.side_effect = lambda token: server.Team.player(svc.team, token)
                catalogue = svc.page(None, SimpleNamespace(path="/api/scenarios", headers={}))
                self.assertTrue(json.loads(catalogue.body)["signin"])
                self.assertEqual(json.loads(catalogue.body)["hint_study"], not public)
                for path in ("/call", "/make", "/say"):
                    ws = Mock(request=SimpleNamespace(path=path, headers={}))
                    ws.recv.side_effect = [json.dumps({"scenario": "pm", "study": "mehta-v1", "guest": "g" * 24,
                                                      "text": "Help with a deadline"}), bytes(server.MIC_RATE), "done"]
                    svc.handle(ws)
                    self.assertIn("Sign in with Google", ws.send.call_args.args[0])
                svc.team.account.assert_not_called()
                svc.team.start.assert_not_called()
                self.assertEqual(svc.store.db.execute("select count(*) from daily").fetchone()[0], 0)

    def test_study_confirms_the_usual_token_first_and_only_assigns_once(self):
        opt_in = {"study": "mehta-v1"}
        for options in ({}, dict(opt_in, hard=True), dict(opt_in, started=False), {"study": "wrong"}):
            _, svc, _, call = self.route("pm", **options)
            self.assertIsNone(call.return_value.study)
            self.assertFalse(svc.store.study_active("alice"))
        account, svc, _, call = self.route("pm", **opt_in)
        svc.team.player.assert_called_once_with("fake")
        account.start.assert_called_once()
        account.settle.assert_called_once()
        self.assertTrue(account.settle.call_args.args[-1])
        self.assertIn(call.return_value.study, ("hint", "coach"))
        for options in ({}, opt_in):
            _, _, _, later = self.route("pm", **options)
            self.assertIsNone(later.return_value.study)
            self.assertTrue(later.return_value.follow_up)
        self.assertFalse(svc.store.study_active("bob"))
        for option, active in (({}, False), ({"study": "transfer-v1"}, True)):
            _, _, _, guitar = self.route("guitar", **option)
            self.assertEqual(guitar.return_value.follow_up, active)
            self.assertIsNone(guitar.return_value.study)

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

"""Only verified, opted-in players contribute to the hint experiment."""
import json
import unittest
from unittest.mock import patch

from engine import learning
from storage import Store
from test_nudge import Coach, Game, BY_ID, play


def row(person, stamp, arm=None, shown=False, moved=False, skills=(), hint=True):
    steps = [{"forward": moved, "fresh": list(skills)}] * 4
    data = {"tester_id": person, "scenario": "pm", "public_link": False, "complete": True, "ended": "deal",
            "result": {"hard": False, "practice": False}, "duration_s": 12,
            "learning": {"version": 1, "arm": arm, "steps": steps,
                         "hints": [{"turn": 3, "shown": shown, "move": "plan"}] if hint else []}}
    remote = {"id": f"{person}-{stamp}", "tester": person, "started_at": f"2026-12-28T12:{stamp:02}:00Z",
              "verified": True, "public_link": False}
    return data, remote


class Learning(unittest.TestCase):
    def test_random_assignment_is_only_once_across_workers(self):
        db = Store()
        self.addCleanup(db.close)
        with patch("time.time", return_value=30):
            self.assertFalse(db.study_active("alice"))
            self.assertIn(db.enrol("alice"), ["hint", "coach"])
            self.assertTrue(db.study_active("alice"))
            self.assertIsNone(db.enrol("alice"))
        with patch("time.time", return_value=31 + learning.RETEST_SECONDS):
            self.assertFalse(db.study_active("alice"))
            self.assertIsNone(db.enrol("alice"))

    def test_display_requires_ack_and_does_not_follow_a_retry(self):
        g = Game(Coach(), BY_ID["pm"], seed="test")
        for _ in range(3):
            play(g, "Please give me more time.")
        self.assertTrue(g.nudge())
        g.client.score.update(push="good", reason="a staged demo", tactics=["plan"])
        g.client.opinions["reason"] = .95
        play(g, "First the demo and then the rest.")
        self.assertTrue(learning.events(g, set(), "hint")["steps"][3]["forward"])
        follow_up = learning.events(g, {3}, None)
        self.assertEqual(len(follow_up["steps"]), 2)
        self.assertEqual(follow_up["hints"], [])
        self.assertFalse(learning.events(g, set(), "hint")["hints"][0]["shown"])
        self.assertTrue(learning.events(g, {3}, "hint")["hints"][0]["shown"])
        self.assertFalse(learning.events(g, {3}, "coach")["hints"][0]["shown"])
        self.assertIsNone(learning.events(g.checkpoint(3).resume(None), {3}, None))

    def test_first_fresh_retest_and_missing_data_are_counted_separately(self):
        records = [row("a", 0, "hint", True, True, ["plan"]), row("a", 2, skills=["plan"], moved=True),
                   row("a", 5), row("b", 0, "coach"), row("b", 5, skills=["trade"], moved=True),
                   row("c", 1, "hint", False), row("d", 2, "hint", hint=False), row("e", 1)]
        records[5][0]["learning"]["steps"].pop()
        calls = [learning.sample(*r) for r in reversed(records)]
        result = learning.report(calls + calls)
        self.assertEqual(result["hint"]["enrolled"], 3)
        self.assertEqual(result["hint"]["eligible"], 2)
        self.assertEqual(result["hint"]["displayed"], 1)
        self.assertEqual(result["hint"]["replies"], 1)
        self.assertEqual(result["hint"]["forward"], 1)
        self.assertEqual(result["hint"]["returned"], 1)
        self.assertEqual(result["hint"]["applied"], 1)
        self.assertEqual(result["coach"]["forward"], 0)
        self.assertEqual(result["coach"]["applied"], 0)
        self.assertEqual(result["coach"]["returned"], 1)
        self.assertEqual(result["coach"]["later"], 1)
        self.assertNotIn("tester", json.dumps(result))

    def test_repeated_tactic_needs_immediate_use_and_fresh_unaided_progress(self):
        start = learning.sample(*row("a", 0, "hint", shown=True))
        start["steps"][3] = {"fresh": ["plan"], "forward": True}
        later = learning.sample(*row("a", 4))
        later["steps"][1] = {"fresh": ["plan"], "forward": True}
        counts = learning.report([start, later])["hint"]
        self.assertEqual((counts["baseline"], counts["later"], counts["improved"], counts["regressed"]), (0, 1, 1, 0))
        self.assertEqual((counts["applied"], counts["repeated"]), (1, 1))
        later["steps"][1]["forward"] = False
        self.assertEqual(learning.report([start, later])["hint"]["repeated"], 0)
        later["steps"].insert(0, {"fresh": [], "forward": False})
        self.assertEqual(learning.report([start, later])["hint"]["applied"], 0)

    def test_retest_window_excludes_overlapping_out_of_window_and_second_assignments(self):
        start = learning.sample(*row("a", 0, "coach"))
        overlapping = {**start, "id": "overlap", "arm": None, "started": start["started"] + 5}
        late = {**overlapping, "id": "late", "started": start["started"] + learning.RETEST_SECONDS + 1}
        second = learning.sample(*row("a", 1, "hint", shown=True))
        counts = learning.report([start, overlapping, late, second])
        self.assertEqual(counts["coach"]["returned"], 0)
        self.assertEqual(counts["hint"]["enrolled"], 0)

    def test_warmup_guests_safety_and_unverified_results_are_excluded(self):
        for field, value in [("public_link", True), ("complete", False), ("scenario", "kyc"), ("ended", "harm"),
                             ("result", {"hard": True}), ("result", {"practice": True}), ("learning", None)]:
            data, remote = row("alice", 1, "hint")
            data[field] = value
            self.assertIsNone(learning.sample(data, remote), field)
        data, remote = row("alice", 1, "hint")
        self.assertIsNone(learning.sample(data, None))
        self.assertIsNone(learning.sample(data, {**remote, "verified": False}))

    def test_transfer_is_independent_of_same_caller_recall(self):
        start = learning.sample(*row("a", 0, "hint", shown=True))
        start["hints"][0]["move"] = "trade"
        data, remote = row("a", 4, skills=["trade"], moved=True)
        data["scenario"] = "guitar"
        transfer = learning.sample(data, remote)
        counts = learning.report([transfer, start, transfer])["hint"]
        self.assertEqual((counts["returned"], counts["transfer"], counts["transfer_match"]), (0, 1, 1))
        start["hints"][0]["move"] = "plan"
        self.assertEqual(learning.report([start, transfer])["hint"]["transfer_tagged"], 0)
        self.assertIsNone(learning.events(Game(Coach(), BY_ID["kyc"]), set(), None))

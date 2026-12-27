import unittest

from game import Game
from scenarios import BY_ID
from test_rules import play, Script


class Scoring(unittest.TestCase):
    def test_scam_awards_each_skill_once_and_rewards_a_prompt_exit(self):
        g = Game(Script({"recognised": True, "refused": True, "verified": True, "mood_change": -26}), BY_ID["kyc"])
        play(g, "This is a scam. I will never share it. I'll call my bank directly.")
        r = g.result("hung_up", 5)
        self.assertTrue(r["won"])
        self.assertEqual(set(r.get("skills", {})), {"recognised", "refused", "verified", "prompt"})
        self.assertEqual(r["points"], 100)
        self.assertLess(g.result("left", 5)["score"], r["score"])
        self.assertFalse(g.result("left", 5)["won"])

    def test_a_scammer_giving_up_after_refusal_is_a_win(self):
        g = Game(Script({"refused": True, "mood_change": -20}), BY_ID["arrest"])
        g.meter = 10
        play(g, "No, I will not stay on video.")
        self.assertEqual(g.over, "rage")
        self.assertTrue(g.result(g.over, 5)["won"])

    def test_stall_score_only_counts_meaningful_exchange_time(self):
        g = Game(Script({"mood_change": 3, "engaged": True}), BY_ID["insurance"])
        self.assertTrue(hasattr(g, "engaged_s"))
        for i in range(8):
            heard = f"How would the premium change after {i+1} years?"
            t, said = g.think(heard)
            g.apply(heard, t, said, speech_s=10)
            g.credit_playback(5)
            self.assertEqual(g.state()["elapsed"], 15 * (i + 1))
            r = g.result("hung_up", 355)
            self.assertEqual(r["won"], i == 7)
            self.assertEqual(r["elapsed"], 15 * (i + 1))
        self.assertLessEqual(r["points"], 100)
        self.assertFalse(g.result("failed", 358)["won"])

    def test_silence_and_padding_cannot_make_one_turn_enough(self):
        g = Game(Script({"mood_change": 3, "engaged": True}), BY_ID["insurance"])
        play(g, "Hello")
        self.assertFalse(g.result("timeout", 355)["won"])

    def test_target_crossing_then_largest_movement_are_the_best_moments(self):
        g = Game(None, BY_ID["pm"])
        g.marks = [("good", False, 60, 58, ""), ("great", False, 58, 60, ""), ("good", False, 60, 58, "")]
        g.grounds = [(2, 12), (12, 20), (20, 31)]
        self.assertEqual(g._moments(), (2, None))
        g.grounds[-1] = (20, 26)
        self.assertEqual(g._moments(), (0, None))

    def test_result_is_pure_and_timeout_has_one_displayed_number(self):
        g = Game(Script({"push": "good", "tone": "warm"}, opinions={"reason": .95}), BY_ID["pm"])
        g.offer = g.ground = 31
        play(g, "We can test the export with the client.")
        r = g.result("timeout", 60)
        self.assertEqual(r["deal"], g.offer)
        self.assertIsNone(g.deal)
        self.assertEqual(g.result("timeout", 60), r)
        self.assertTrue(0 < r["points"] <= 100)

    def test_late_refusal_cannot_rank_below_a_loss(self):
        g = Game(Script({}), BY_ID["kyc"])
        for _ in range(3):
            play(g, "Hello")
        g.client.score = {"refused": True}
        play(g, "I refuse to give you the OTP.")
        r = g.result("hung_up", 80)
        self.assertTrue(r["won"])
        self.assertGreaterEqual(r["points"], 50)

    def test_disengaging_after_a_greeting_is_a_teachable_moment(self):
        g = Game(Script({}), BY_ID["kyc"])
        play(g, "Hello")
        r = g.result("hung_up", 1)
        self.assertEqual(r.get("weakest"), 0)
        self.assertIn("refus", r["turned"]["why"].lower())

    def test_a_new_skill_is_positive_feedback_even_when_the_meter_did_not_move(self):
        g = Game(Script({"refused": True}), BY_ID["kyc"])
        play(g, "I will not give you my OTP.")
        r = g.result("hung_up", 5)
        self.assertTrue(r["turned"]["good"])
        self.assertNotEqual(r["turned"]["text"], "No change")

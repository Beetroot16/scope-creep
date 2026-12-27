import unittest
from unittest.mock import patch

from game import Game
from scenarios import BY_ID
from test_rules import Script, play
import server


class Practice(unittest.TestCase):
    def test_snapshot_precedes_the_weakest_turn_and_has_original_words_and_state(self):
        g = Game(Script({"push": "good", "reason": "demo", "commitment_item": "design", "deadline": "Friday"},
                        opinions={"reason": .9}), BY_ID["pm"], seed="rehearse")
        g.opening()
        first = play(g, "I can have the design ready by Friday.")
        state, memory, transcript = g.state(), g.memory, list(g.transcript)
        g.client.score = {"push": "bad", "tone": "rude"}
        play(g, "It's your fault!")
        r = g.result("hung_up", 22)
        self.assertEqual(r["weakest"], 1)
        self.assertTrue(hasattr(g, "checkpoint"))
        restored = g.checkpoint(r["weakest"]).resume(g.client)
        self.assertEqual(restored.state(), state)
        self.assertEqual(restored.memory, memory)
        self.assertEqual(restored.opening()["lines"], first["lines"])
        self.assertEqual(restored.transcript, transcript)
        self.assertEqual(len(restored.history_for_page()), 1)
        restored.client.score = {"push": "good", "reason": "extra testing"}
        play(restored, "The integration tests need the whole team.")
        self.assertTrue(restored.result("timeout", 25)["practice"])
        self.assertEqual(g.turn, 2)
        self.assertNotEqual(restored.transcript, g.transcript)

    def test_handles_belong_to_the_player_scenario_and_time_window(self):
        self.assertTrue(hasattr(server, "Replays"))
        g = Game(Script({"push": "bad"}), BY_ID["pm"])
        g.opening()
        play(g, "Leave me alone.")
        pool = server.Replays()
        with patch("time.monotonic", return_value=1):
            handle = pool.save("alice", g, 0)
            self.assertIsNotNone(pool.get("alice", "pm", handle))
            self.assertIsNone(pool.get("bob", "pm", handle))
            self.assertIsNone(pool.get("alice", "founder", handle))
        with patch("time.monotonic", return_value=4000):
            self.assertIsNone(pool.get("alice", "pm", handle))

    def test_coach_calls_out_a_broken_promise(self):
        g = Game(Script({"push": "good", "commitment_item": "design", "deadline": "Friday"},
                        opinions={"reason": .9}), BY_ID["pm"])
        play(g, "I can deliver the design by Friday.")
        g.client.score = {"push": "chat"}
        play(g, "Nothing can be delivered until next month.")
        r = g.result("hung_up", 14)
        self.assertEqual(r["weakest"], 1)
        self.assertIn("Friday", r["turned"].get("why", ""))

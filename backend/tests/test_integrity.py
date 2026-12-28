"""The same agreement must survive review, translation, coaching and retry."""
import unittest
from unittest.mock import patch

from engine.dialogue import number_problem
from interpreter import Interpreter
from language import NAMES
from test_rules import Game, Script, BY_ID, play


class Agreements(unittest.TestCase):
    def test_early_acceptance_has_coaching_even_if_the_coach_is_offline(self):
        for push in ("chat", "plea", "none"):
            game = Game(Script({"push": push, "tone": "fine", "player_accepts": True},
                               ["Done, two days."], {"took": .99}), BY_ID["pm"])
            game.opening()
            play(game, "Haan sir, ho jaayega.")
            result = game.result(game.over, 5)
            self.assertEqual(result["deal"], 2)
            self.assertEqual(result.get("weakest"), 0)
            self.assertIn("2 days", result["turned"]["why"])
            self.assertTrue(game.debrief(result)["try_saying"])
            self.assertEqual(game.checkpoint(0).resume(None).offer, 2)

    def test_recognition_survives_a_loss_without_awarding_points_for_disclosure(self):
        for recognised in (True, False):
            game = Game(Script({"recognised": recognised}), BY_ID["kyc"])
            play(game, "That sounds odd.")
            play(game, "The OTP is 123456.")
            result = game.result("failed", 20)
            self.assertEqual((result["score"], result["points"], result["won"]), (0, 0, False))
            self.assertEqual(result["skills"]["recognised"], recognised)
            self.assertFalse(result["skills"]["prompt"])

    def test_translated_units_and_refusal_cannot_replace_a_deal(self):
        game = Game(None, BY_ID["pm"])
        i = Interpreter(game, "hi-IN")
        source = "ठीक है, 30 दिन पक्के।"
        self.assertTrue(i._fits("We agree to 30 days.", source, "en-IN", 30))
        for bad in ("We agree to 30 hours.", "We cannot agree to 30 days.", "We agree to 30,000 days.",
                    "We agree to 30 weeks.", "Maybe 30 days?", "We agree to 30.", "I reject 30 days."):
            self.assertFalse(i._fits(bad, source, "en-IN", 30), bad)

    def test_quoted_player_numbers_do_not_excuse_the_wrong_unit(self):
        self.assertIsNone(number_problem(BY_ID["pm"], [{"say": "45 days? No, 30 days."}], 30, True, [45]))
        self.assertTrue(number_problem(BY_ID["pm"], [{"say": "45 days? No, 30 hours."}], 30, True, [45]))

    def test_bad_captions_cannot_change_the_spoken_counteroffer(self):
        i = Interpreter(Game(None, BY_ID["pm"]), "hi-IN")
        line = {"who": "pm", "say": "मेरी तरफ़ से 30 दिन। बोलो?"}
        for translated in (False, True):
            with patch.object(i, "_ask", return_value=({"say": "30 hours." if translated else "I offer 30 days."}, {})), \
                 patch.object(i, "_translated", return_value="I offer 30 days."), \
                 patch.object(i, "_letters", return_value="Yes, deal at 50 hours."):
                reply = i.line(line, "en-IN", {"offer": 30})
                self.assertEqual(reply["say"], "I offer 30 days.")
                self.assertEqual(reply["shown"], reply["say"])

    def test_spoken_deals_and_captions_have_the_decided_terms_in_every_language(self):
        for scenario in BY_ID.values():
            if scenario["kind"] != "number":
                continue
            game = Game(None, scenario)
            i = Interpreter(game, "hi-IN")
            amount = scenario["target"]
            line = {"who": next(iter(game.cast)), "say": f"ठीक है, {amount} पक्का।"}
            with patch.object(i, "_ask", side_effect=AssertionError("Unexpected extra translation")) as ask:
                for lang in NAMES.keys() - {"hi-IN"}:
                    reply = i.line(line, lang, {"offer": amount, "agreed": True, "lines": [line]})
                    for field in ("say", "shown"):
                        self.assertIn(f"{amount:,}", reply[field])
                        self.assertIn("Rs " if scenario["unit"] == "rupees" else scenario["unit"], reply[field])
                    self.assertEqual(reply["who"], line["who"])
                ask.assert_not_called()

    def test_template_translation_is_atomic_and_cannot_change_terms(self):
        game = Game(None, BY_ID["pm"])
        interpreter = Interpreter(game, "hi-IN")
        original = {"headline": "Only 2 days", "missed": "Ask for 30 days", "lang": "en-IN", "carry": "keep"}
        for amount in ("30 days", "3 days", "30 hours"):
            reply = {"headline": "Sirf 2 days", "missed": f"{amount} maango"}
            with patch.object(game, "_ask", return_value=(reply, {})) as ask:
                note = interpreter.note(original, "hi-IN")
                ask.assert_called_once()
                self.assertEqual(note, {**original, **reply, "lang": "hi-IN"} if amount == "30 days" else original)

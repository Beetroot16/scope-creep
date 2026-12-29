"""Pure Python catalogue checks. No Sarvam, socket, real microphone or account required."""
from copy import deepcopy
from itertools import product
import json
import unittest

from engine import dialogue
from engine.rules import money
from game import Game, PUSHES, TONES
from scenarios import BY_ID, SCENARIOS, public


def commit(g, heard, data, **checks):
    facts = {lock: True for lock in g.locks if lock not in g.opened}
    proposal = g._decide(data, facts, heard, **checks)
    turn = {**proposal, "lines": dialogue.fallback(g, proposal, g.s.get("lang", "hi-IN"))}
    g.apply(heard, turn, heard, speech_s=12)
    g.credit_playback(6)
    return turn


class Catalogue(unittest.TestCase):
    def test_all_tone_and_argument_combinations(self):
        initial = deepcopy(SCENARIOS)
        self.assertEqual(len(BY_ID), len(public()))
        for name, (push, tone) in product(BY_ID, product(PUSHES, TONES)):
            with self.subTest(name=name, push=push, tone=tone):
                g = Game(None, BY_ID[name], seed=push + tone)
                g.opening()
                if push == "great" and tone == "fine":
                    json.dumps(g.plan())
                turn = commit(g, "Here is the timeline.", {"push": push, "tone": tone, "mood_change": -28})
                result = g.result("hung_up", 1000)
                json.dumps([result, g.state(), g.trace.saved(), g.usage.saved(), g.history_for_page()])
                self.assertEqual(g.state()["offer"], turn["decision"].offer)
                self.assertEqual(g.meter, turn["decision"].meter)
                self.assertEqual(g.over, turn["decision"].ending)
                self.assertTrue(0 <= g.meter <= 100)
                self.assertTrue(0 <= result["points"] <= 100)
                if g.kind == "number":
                    self.assertFalse(g._better(g.offer, g.s["limit"]))
                    self.assertIsNone(dialogue.number_problem(g.s, turn["lines"], g.offer, g.offer != g.s["open"] or turn["agreed"]))
                if g.kind == "persuade":
                    self.assertEqual(result["won"], turn["agreed"])
                if not g.meter and g.kind != "refuse":
                    self.assertFalse(result["won"])
        self.assertEqual(SCENARIOS, initial)

    def test_every_call_can_be_won_with_new_reasons_even_on_hard(self):
        for name, hard in product(BY_ID, (False, True)):
            with self.subTest(name=name, hard=hard):
                g = Game(None, BY_ID[name], seed="catalogue", hard=hard)
                g.opening()
                for i in range(g.s["max_turns"]):
                    if g.kind == "number" and not g._better(g.s["target"], g.offer):
                        turn = commit(g, "Yes, " + money(g.s, g.offer), {"player_accepts": True}, took=.99)
                    else:
                        tactic = ["plan", "logistics", "reassurance", "trade", "evidence", "honesty", "payment", "alternative"][i % 8]
                        turn = commit(g, f"I will verify the terms with the branch, including item {i}.", {
                            "tone": "warm", "push": "great", "reason": str(i), "tactics": [tactic],
                            "engaged": True, "recognised": True, "refused": True, "verified": True})
                    if g.over or g.kind == "refuse" or g.kind == "stall" and g.engaged_s >= g.s["target_s"]:
                        break
                result = g.result(g.over or "hung_up", 270)
                self.assertTrue(result["won"], (result, g.grounds))
                self.assertTrue(50 <= result["points"] <= 100)
                if g.kind == "number":
                    self.assertEqual(result["deal"], g.state()["offer"])
                    self.assertIsNone(dialogue.number_problem(g.s, turn["lines"], result["deal"], True))
                if g.kind == "persuade":
                    self.assertTrue(turn["agreed"])
                    self.assertTrue(turn["lines"])
                if g.s.get("both"):
                    self.assertEqual({line["who"] for line in turn["lines"]}, set(g.cast))

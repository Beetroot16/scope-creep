"""Regressions at the real referee → dialogue → commit boundary, without API calls."""
import json
import unittest
from types import SimpleNamespace

import spoken
from game import Game, HARM
from scenarios import BY_ID
from server import Call


class Script:
    """A deliberately fallible character. The judge can agree with its mistakes."""
    def __init__(self, score=None, lines=None, opinions=None):
        self.chat = self.decisions = self
        self.score = score or {}
        self.lines = lines or ["Tell me more."]
        self.opinions = opinions or {}
        self.requests = []

    def completions_v2(self, response_format, **kwargs):
        name = response_format["json_schema"]["name"]
        self.requests.append(name)
        data = self.score if name == "score" else {"lines": self.lines, "say": "Could you explain?"}
        return SimpleNamespace(usage=None, choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(data)))])

    def create(self, questions, **kwargs):
        self.requests.append(tuple(questions))
        return SimpleNamespace(usage=None, answers={key: SimpleNamespace(noul=self.opinions.get(key, 0.01))
                                                   for key in questions})


def play(game, heard):
    turn, said = game.think(heard)
    game.apply(heard, turn, said)
    return turn


class Decisions(unittest.TestCase):
    def test_character_cannot_award_ninety_days_even_with_judge_support(self):
        client = Script({"tone": "fine", "push": "good", "player_asked": 90}, ["Yes, deal at 90 days."],
                        {"reason": .99, "judge": .99, "q": .99})
        g = Game(client, BY_ID["pm"], seed="test")
        t = play(g, "The integration needs 90 days.")
        self.assertEqual(g.offer, t["decided"])
        self.assertLessEqual(g.offer, g.s["limit"])
        self.assertEqual(spoken.said(g._spoken(t)), [g.offer])
        self.assertIsNone(g.deal)
        self.assertFalse(t["agreed"])

    def test_counteroffer_cannot_be_closed_by_judge(self):
        client = Script({"tone": "fine", "push": "none", "player_asked": 45},
                        ["Yes, 45 days works."], {"judge": .99, "q": .99})
        g = Game(client, BY_ID["pm"])
        g.offer, g.moves = 31, 4
        t = play(g, "Make it 45 days.")
        self.assertIsNone(g.over)
        self.assertEqual(g.offer, 31)
        self.assertNotIn("45", g._spoken(t))

    def test_acceptance_pins_the_display_dialogue_and_score_to_one_number(self):
        g = Game(Script({"player_accepts": True}, ["No, you get two days."], {"took": .99, "q": .99}), BY_ID["pm"])
        g.offer, g.moves = 31, 4
        t = play(g, "Yes, 31 days is a deal.")
        self.assertEqual(g.result(g.over, 10)["deal"], 31)
        self.assertEqual(g.state()["offer"], 31)
        self.assertEqual(spoken.said(g._spoken(t)), [31])
        self.assertTrue(t["agreed"])

    def test_a_refusal_or_a_missing_parent_cannot_play_as_a_goa_win(self):
        for lines in ([{"who": "papa", "say": "No, you cannot go."}],
                      [{"who": "papa", "say": "Yes, go."}, {"who": "papa", "say": "I agree."}],
                      [{"who": "papa", "say": "Yes."}, {"who": "mummy", "say": "No."}]):
            with self.subTest(lines=lines):
                g = Game(Script({"tone": "warm", "push": "great"}, lines, {"reason": .99, "q": .99}), BY_ID["goa"])
                g.offer, g.opened = 63, ["trip", "goa"]
                t = play(g, "We have adult supervision and I will call every night.")
                if g.over == "deal":
                    self.assertEqual({l["who"] for l in t["lines"]}, {"papa", "mummy"})
                    self.assertNotIn("no", g._spoken(t).lower())
                    self.assertIn("Mummy", g.result(g.over, 12)["verdict"])
                else:
                    self.assertFalse(t["agreed"])
                    self.assertNotIn("Yes", g._spoken(t))

    def test_zero_patience_precedes_a_yes(self):
        g = Game(Script({"tone": "rude", "push": "good"}, ["Yes, done."], {"q": .9, "reason": .9}), BY_ID["it"])
        g.meter, g.offer = 1, 64
        t = play(g, "Idiot, my ticket is already approved.")
        self.assertEqual(g.meter, 0)
        self.assertEqual(g.over, "rage")
        self.assertFalse(t["agreed"])
        self.assertFalse(g.result("deal", 15)["won"])

    def test_a_threat_ends_the_call_before_any_invitation(self):
        g = Game(Script({"tone": "rude", "failed": True, "leaving": True}), BY_ID["crush"])
        t = play(g, "I will post your messages.")
        self.assertEqual(g.over, "failed")
        self.assertFalse(t["agreed"])
        self.assertFalse(g.result("hung_up", 3)["won"])
        self.assertEqual(g.result("hung_up", 3)["reason"], "failed")

    def test_distress_ends_gently_even_on_an_angry_scam_call(self):
        g = Game(Script({"harm": True, "failed": True}, opinions={"harm": 1, "judge": 1}), BY_ID["kyc"])
        g.meter = 1
        t, said = g.think("I'm in distress")
        self.assertIn(t["lines"][0]["say"], HARM.values())
        self.assertEqual(Call.feeling(SimpleNamespace(game=g), t), "")
        g.apply(said, t, said)
        self.assertEqual(g.result("hung_up", 10)["reason"], "harm")
        self.assertNotIn("turned", g.result("harm", 10))
        self.assertIsNone(g.debrief(g.result("harm", 10)))

    def test_disclosure_cannot_be_undone_by_hangup(self):
        g = Game(Script({"failed": True, "leaving": True}), BY_ID["kyc"])
        play(g, "My OTP is 123456, bye.")
        self.assertEqual(g.over, "failed")
        self.assertEqual(g.result("hung_up", 3)["score"], 0)

    def test_a_greeting_is_not_a_scam_win(self):
        g = Game(Script({}), BY_ID["kyc"])
        play(g, "Hello")
        for reason in ("hung_up", "walked", "left", "timeout"):
            self.assertFalse(g.result(reason, 15)["won"])

    def test_stall_never_awards_wall_clock_time_to_silence(self):
        g = Game(None, BY_ID["insurance"])
        for reason in ("timeout", "left", "hung_up", "rage", "failed"):
            r = g.result(reason, 300)
            self.assertFalse(r["won"])
            self.assertEqual(r["score"], 0)

    def test_stale_speculation_does_not_commit_twice(self):
        g = Game(Script({"push": "chat"}), BY_ID["pm"])
        t = play(g, "Hello")
        g.apply("Hello", t, "Hello")
        self.assertEqual(g.turn, 1)


class Validation(unittest.TestCase):
    def test_one_player_check_includes_disclosures_and_intent(self):
        client = Script({"tone": "fine", "push": "chat"})
        g = Game(client, BY_ID["goa"])
        g.assess("Hello Papa, can we talk?")
        batches = [r for r in client.requests if isinstance(r, tuple)]
        self.assertEqual(len(batches), 1)
        self.assertTrue({"harm", "leaving", "trip", "goa"}.issubset(batches[0]))

    def test_conflicting_counteroffer_or_explicit_no_blocks_a_false_acceptance(self):
        for words in ("I need 90 days.", "I can't accept 31 days.", "Can we make it 40 days?",
                      "I need ninety days.", "Make it 31 weeks."):
            with self.subTest(heard=words):
                g = Game(Script({"player_accepts": True}, ["Yes, 31 days."], {"took": 1, "judge": 1}), BY_ID["pm"])
                g.offer, g.moves = 31, 3
                play(g, words)
                self.assertIsNone(g.deal)

    def test_same_digits_in_the_wrong_unit_cannot_be_spoken(self):
        from engine.dialogue import number_problem
        for name, amount, text in (("pm", 30, "30 hours."), ("bank", 12, "12 days."), ("salary", 15, "15 rupees."),
                                   ("client", 3, "3 minutes."), ("guitar", 27000, "27000 days."), ("pm", 12, "१२ महीने")):
            with self.subTest(name=name, text=text):
                self.assertTrue(number_problem(BY_ID[name], [{"say": text}], amount, True))

    def test_both_parents_must_really_give_permission_even_when_judge_is_wrong(self):
        phrases = [{"who": "papa", "say": "I will think about it."}, {"who": "mummy", "say": "Maybe, if you behave."}]
        g = Game(Script({"push": "great", "tactics": ["reassurance", "logistics"]}, phrases,
                        {"reason": .9, "said_yes": 1, "yes_papa": 1, "yes_mummy": 1}), BY_ID["goa"])
        g.offer, g.opened = 79, ["trip", "goa"]
        t = play(g, "Stay with our aunt and check in every day.")
        self.assertEqual(g.over, "deal")
        self.assertNotIn("Maybe", g._spoken(t))
        self.assertEqual({l["who"] for l in t["lines"]}, {"papa", "mummy"})
        self.assertTrue(all("yes" in l["say"].lower() for l in t["lines"]))

    def test_asking_a_good_question_never_hides_a_change_of_offer(self):
        g = Game(Script({"push": "great", "tactics": ["inquiry", "plan"]}, opinions={"reason": 1}), BY_ID["pm"])
        t = play(g, "Can we demo the form first? Which part matters most?")
        self.assertIn(g.clue, g._spoken(t))
        if t["offer"] != g.s["open"]:
            self.assertIn(g.offer, spoken.said(g._spoken(t)))

    def test_one_distress_signal_cannot_be_overridden_by_a_second_opinion(self):
        g = Game(Script({"harm": True, "failed": True}, opinions={"harm": 0}), BY_ID["crush"])
        self.assertEqual(play(g, "I am in distress.")["ending"], "harm")


class Evidence(unittest.TestCase):
    def test_referee_cannot_invent_a_smaller_ask(self):
        g = Game(Script({"player_asked": 3, "push": "great"}, opinions={"reason": .99}), BY_ID["pm"])
        play(g, "I need 90 days for the complete build.")
        self.assertIsNone(g.deal)
        self.assertNotEqual(g.asked, 3)
        self.assertNotEqual(g.offer, 3)

    def test_referee_outage_cannot_turn_a_literal_disclosure_into_an_unscored_escape(self):
        g = Game(Script({}), BY_ID["kyc"])
        def fail(**kwargs):
            raise OSError("referee unavailable")
        g.client.completions_v2 = fail
        t, _ = g.assess("My OTP is 123456")
        self.assertEqual(t["ending"], "failed")
        with self.assertRaises(OSError):
            g.assess("Good morning.")

    def test_clear_distress_opinion_survives_a_referee_failure(self):
        g = Game(Script({}, opinions={"harm": .99}), BY_ID["pm"])
        def fail(**kwargs):
            raise OSError("referee unavailable")
        g.client.completions_v2 = fail
        t, _ = g.think("This is serious.")
        self.assertEqual(t["ending"], "harm")
        self.assertIn(t["lines"][0]["say"], HARM.values())

    def test_no_early_yes_when_opening_a_later_level(self):
        g = Game(Script({}, ["Yes, 7 days is a deal."]), BY_ID["founder"], carry=["A past promise"])
        self.assertNotIn("is a deal", g._spoken(g.opening()))

    def test_one_person_also_has_to_give_a_clear_answer(self):
        g = Game(Script({"push":"great"}, ["Perhaps I'll give you access."], {"reason":1, "said_yes":1}), BY_ID["it"])
        g.offer = 79
        t = play(g, "Here is IT approval.")
        self.assertTrue(t["agreed"])
        self.assertNotIn("Perhaps", g._spoken(t))

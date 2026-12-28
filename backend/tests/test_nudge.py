"""Hints on the player's screen: when they come, and that nothing which scores or speaks ever learns of them."""
import json
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from engine import nudge
from engine.dialogue import YES, fallback, mismatch, number_problem
from engine.hint_lines import backup, choices
from engine.state import Checkpoint
from game import Game
from scenarios import BY_ID
from server import Call
from test_rules import Script, play

HINT = "Try offering a small demo first"


class Coach(Script):
    """Writes the hint too, and keeps every word it was sent."""
    def __init__(self, *args, hint=HINT, done=.01, **kw):
        super().__init__(*args, **kw)
        self.hint, self.done, self.sent = hint, done, []
        self.score = {"tone": "fine", "push": "none", "would_help": "a plan", **self.score}

    def completions_v2(self, response_format, messages, **kw):
        name = response_format["json_schema"]["name"]
        self.sent.append((name, json.dumps(messages, ensure_ascii=False)))
        if name == "nudge":
            data = {"stuck_on": "", "tried": "", "nudge": self.hint}
            return SimpleNamespace(usage=None, choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(data)))])
        return super().completions_v2(response_format=response_format, messages=messages, **kw)

    def create(self, questions, state, **kw):
        self.sent.append(("judge " + " ".join(questions), state))
        self.opinions.update(done=self.done)
        return super().create(questions=questions, **kw)


def hints(game, turns, push=None):
    shown = []
    for i in range(turns):
        if push:
            game.client.score.update(push=push[i], reason=f"reason {i}" if push[i] == "good" else "")
            game.client.opinions["reason"] = .9 if push[i] == "good" else .01
        play(game, f"Please, message number {i}, I am asking you.")
        shown.append(game.nudge())
    return shown


class Nudges(unittest.TestCase):
    def test_two_flat_or_worsening_turns_trigger_help_without_a_loop_vote(self):
        for pushes in (["chat", "chat"], ["none", "bad"], ["chat", "weak"]):
            with self.subTest(pushes=pushes):
                game = Game(Coach(), BY_ID["pm"], seed="a")
                self.assertEqual(hints(game, 2, pushes), ["", HINT])
                self.assertNotIn("judge loop", [name for name, _ in game.client.sent])
                self.assertEqual(game.nudges[0]["turn"], 2)
                self.assertEqual(game.nudge(), "")

    def test_a_player_who_is_getting_somewhere_sees_none(self):
        client = Coach()
        game = Game(client, BY_ID["pm"], seed="a")
        self.assertEqual(hints(game, 3, ["none", "good", "chat"]), [""] * 3)
        self.assertLess(game.meter, game.s["meter_start"])  # conceding days can itself cost patience
        self.assertGreater(game.offer, game.s["open"])
        self.assertNotIn("nudge", [name for name, _ in client.sent])
        self.assertEqual(hints(game, 1, ["weak"]), [HINT])

    def test_recovering_patience_restarts_the_count_but_is_not_an_offer_gain(self):
        game = Game(Coach(), BY_ID["pm"])
        hints(game, 1)
        game.client.score.update(tone="warm", push="chat")
        play(game, "I appreciate your patience.")
        self.assertGreater(game.marks[-1][3], game.marks[-1][2])
        self.assertFalse(game.impacts[-1]["forward"])
        self.assertEqual(game.nudge(), "")
        game.client.score.update(tone="fine", push="none")
        self.assertEqual(hints(game, 2), ["", HINT])

    def test_a_disclosure_or_useful_question_is_not_a_stall(self):
        game = Game(Coach(), BY_ID["goa"])
        play(game, "Hi, can we talk?")
        play(game, "I'm planning a trip to Goa.")
        self.assertIn("goa", game.opened)
        self.assertEqual(game.idle, 0)
        game = Game(Coach({"push": "chat", "tactics": ["inquiry"]}), BY_ID["pm"])
        play(game, "Which part matters most to the client?")
        self.assertEqual(game.idle, 0)

    def test_a_weaker_scammer_or_an_active_conversation_is_progress(self):
        game = Game(Coach({"mood_change": -10}), BY_ID["kyc"])
        self.assertEqual(hints(game, 2), ["", ""])
        game.client.score["mood_change"] = 5
        self.assertEqual(hints(game, 2), ["", HINT])
        game = Game(Coach({"engaged": True, "mood_change": -5}), BY_ID["insurance"])
        self.assertEqual(hints(game, 3), ["", "", ""])

    def test_a_vague_answer_is_not_progress(self):
        game = Game(Coach(), BY_ID["genshin"], seed="a")
        self.assertEqual(hints(game, 2, ["weak"] * 2)[-1], HINT)
        self.assertGreater(game.offer, 0)

    def test_nobody_who_scores_or_speaks_is_told(self):
        client = Coach()
        game = Game(client, BY_ID["pm"], seed="a")
        hints(game, 3)
        before = len(client.sent)
        play(game, "First a demo, then the rest.")
        after = client.sent[before:]
        self.assertTrue({"score", "reply"} <= {name for name, _ in after})
        for name, text in after:
            self.assertNotIn(HINT, text, name)
            self.assertNotIn("hint", text.lower(), name)

    def test_a_hint_never_changes_the_score(self):
        client = Coach()
        game = Game(client, BY_ID["pm"], seed="a")
        hints(game, 1)
        plain = Checkpoint(game).resume(client)
        play(game, "Please, I am asking you again.")
        play(plain, "Please, I am asking you again.")
        self.assertEqual(game.nudge(), HINT)
        for g in (game, plain):
            client.score["push"] = "good"
            play(g, "First a demo, then the rest.")
        self.assertEqual(game.state(), plain.state())
        self.assertEqual(game.memory, plain.memory)

    def test_bad_hints_are_not_shown(self):
        for bad in ("Say you will do it in 10 days", "Try offering 30 days", 'Try saying "das din"',
                    "Try " + "offering " * 9, "Try asking whether international hospitalisation expenses require separate insurance documentation", ""):
            self.assertTrue(nudge.problem(bad), bad)
            backup = hints(Game(Coach(hint=bad), BY_ID["pm"], seed="a"), 2)[-1]
            self.assertNotEqual(backup, bad)
            self.assertFalse(nudge.problem(backup))
        self.assertNotIn(hints(Game(Coach(done=.9), BY_ID["pm"], seed="a"), 2)[-1], ("", HINT))

    def test_the_same_hint_is_not_shown_twice(self):
        game = Game(Coach(), BY_ID["pm"], seed="a")
        shown = hints(game, 9, ["weak"] * 9)
        self.assertEqual([i for i, text in enumerate(shown, 1) if text], [2, 4, 6])
        self.assertEqual(shown[1], HINT)
        self.assertEqual(len(set(filter(None, shown))), 3)

    def test_a_local_hint_skips_a_move_rejected_as_already_tried(self):
        first = backup(Game(None, BY_ID["pm"]))["text"]
        game = Game(Coach(hint=first, done=.95), BY_ID["pm"])
        self.assertNotEqual(hints(game, 2)[-1], first)
        self.assertTrue(game.nudges[0]["fallback"])

    def test_a_late_hint_is_dropped(self):
        client = Coach()
        game = Game(client, BY_ID["pm"], seed="a")
        hints(game, 1)
        play(game, "Please, I am asking you again.")
        write = game._write_nudge

        def slow(*args):
            game.turn += 1
            return write(*args)
        game._write_nudge = slow
        self.assertEqual(game.nudge(), "")
        self.assertEqual(game.nudges, [])

    def test_none_after_the_call_and_never_twice_in_a_row(self):
        game = Game(Coach(), BY_ID["pm"], seed="a")
        self.assertEqual(hints(game, 3)[-2:], [HINT, ""])
        game.over = "cut"
        game.idle = 9
        self.assertEqual(game.nudge(), "")


class OnTheLine(unittest.TestCase):
    def setUp(self):
        self.out, self.call = [], object.__new__(Call)
        self.call.mic = SimpleNamespace(departure=threading.Event())
        self.call.send = lambda **message: self.out.append(message)
        self.game = self.call.game = Game(Coach(), BY_ID["pm"])
        play(self.game, "Please give me more time.")
        self.assertIsNone(self.call.prepare_hint())
        play(self.game, "Please, I really need more time.")

    def test_it_is_sent_with_its_turn(self):
        pending = self.call.prepare_hint()
        pending[-1].result(timeout=2)
        self.assertFalse(self.game.nudges)  # the writer cannot spend a hint
        self.call.send_hint(pending)
        self.assertEqual(self.out, [{"t": "nudge", "text": HINT, "turn": 2}])
        self.assertEqual(self.call.mic.hint_turn, 2)

    def test_a_slow_draft_cannot_overwrite_the_hint_or_use_a_second_slot(self):
        started, release = threading.Event(), threading.Event()
        def slow(*args):
            started.set()
            release.wait(3)
            return {"nudge": HINT}
        with patch.object(self.game, "_write_nudge", slow):
            pending = self.call.prepare_hint()
            try:
                self.assertTrue(started.wait(2))
                self.call.send_hint(pending)
                self.assertFalse(pending[-1].done())
                self.assertTrue(self.game.nudges[0]["fallback"])
                self.assertEqual(self.out[0]["text"], self.game.nudges[0]["text"])
            finally:
                release.set()
            self.assertEqual(pending[-1].result(timeout=2)["text"], HINT)
        self.assertEqual(len(self.out), 1)
        self.assertEqual(len(self.game.nudges), 1)

    def test_a_failed_writer_still_gives_a_short_hint(self):
        with patch.object(self.game, "_write_nudge", side_effect=TimeoutError):
            self.assertFalse(nudge.problem(self.game.nudge()))
            self.assertTrue(self.game.nudges[0]["fallback"])

    def test_no_delivery_after_hangup_or_turn_change(self):
        pending = self.call.prepare_hint()
        self.call.mic.departure.set()
        self.call.send_hint(pending)
        self.call.mic.departure.clear()
        play(self.game, "Please, I need more time.")
        self.call.send_hint(pending)
        self.assertEqual(self.out, [])
        self.assertEqual(self.game.nudges, [])


class Backups(unittest.TestCase):
    def test_two_stalled_replies_reach_a_hint_in_every_builtin_call(self):
        for key, scenario in BY_ID.items():
            with self.subTest(scenario=key):
                client = Script({"push": "none", "tone": "fine", "engaged": False, "mood_change": 0})
                game = Game(client, scenario, seed="qa")
                game.opening()
                play(game, "Please, can we discuss this?")
                self.assertEqual(game.nudge(), "")
                play(game, "Please, I am asking you again.")
                self.assertFalse(nudge.problem(game.nudge()))
                self.assertTrue(game.nudges[0]["fallback"])

    def test_every_caller_has_short_distinct_options_even_without_models(self):
        for scenario in [*BY_ID.values(), {**BY_ID["it"], "id": "custom"}]:
            with self.subTest(scenario=scenario["id"]):
                game = Game(None, scenario)
                for text, _ in choices(game):
                    self.assertFalse(nudge.problem(text), text)
                for _ in range(nudge.MOST):
                    game.nudges.append(backup(game))
                self.assertEqual(len({n["text"] for n in game.nudges}), nudge.MOST)

    def test_backups_adapt_to_what_has_happened(self):
        goa = Game(None, BY_ID["goa"])
        self.assertIn("where you want to travel", backup(goa)["text"])
        goa.opened = ["trip", "goa"]
        self.assertIn("contact", backup(goa)["text"])
        scam = Game(None, BY_ID["kyc"])
        scam.scam_skills.add("refused")
        self.assertIn("hanging up", backup(scam)["text"])
        game = Game(Coach({"push": "good", "tactics": ["evidence"]}, opinions={"reason": .99}), BY_ID["pm"])
        play(game, "Here's a breakdown of the testing time.")
        self.assertEqual(backup(game)["move"], "plan")


class Canned(unittest.TestCase):
    def test_the_same_canned_line_is_not_said_twice(self):
        for id in ("genshin", "pm", "kandepohe", "emptyseat"):
            game = Game(None, BY_ID[id], seed="a")
            said = []
            for _ in range(3):
                turn = {"agreed": False, "offer": game.offer}
                text = fallback(game, turn, game.s.get("lang", "hi-IN"))[0]["say"]
                game.transcript.append(("Caller", text))
                said.append(text)
            self.assertEqual(len(set(said)), 3, id)

    def test_where_is_not_yes(self):
        for text in ("तुम लोग कहाँ रहोगे?", "वहाँ का खाना कैसा है?", "यहाँ सब चिंता में हैं।", "जहाँ जाना है जाओ।"):
            self.assertIsNone(YES.search(text), text)
        for text in ("हाँ, जाओ।", "अच्छा हाँ।", "Yes, go."):
            self.assertIsNotNone(YES.search(text), text)

    def test_the_players_number_may_be_turned_down_but_never_given(self):
        s = BY_ID["cafe"]
        said = lambda text, theirs=(45,): number_problem(s, [{"who": "x", "say": text}], 90, False, theirs)
        self.assertIsNone(said("45 minutes possible नहीं है। 90 minutes ही है।"))
        for bad in ("ठीक है, 45 minutes।", "45 minutes possible नहीं है।", "90 नहीं, 60 minutes।", "90 था, अब 45 minutes में आ जाओ।"):
            self.assertIsNotNone(said(bad), bad)
        self.assertIsNotNone(said("45 minutes possible नहीं है। 90 minutes ही है।", ()))

    def test_one_right_second_draft_is_enough(self):
        class Wavering(Script):
            drafts = 0

            def completions_v2(self, response_format, **kw):
                if response_format["json_schema"]["name"] != "score":
                    self.drafts += 1
                    self.lines = ["But what does my phone need for it?"] if self.drafts == 3 else ["Yes, I agree to play it."]
                return super().completions_v2(response_format=response_format, **kw)
        client = Wavering({"tone": "fine", "push": "weak"})
        turn = play(Game(client, BY_ID["genshin"], seed="a"), "It is fun.")
        self.assertNotIn("fallback", turn)
        self.assertEqual((client.drafts, turn["lines"][0]["say"]), (3, "But what does my phone need for it?"))

    def test_a_half_suspected_line_beats_a_canned_one(self):
        for sure, canned in ((.6, False), (.8, True)):
            client = Script({"tone": "fine", "push": "weak"}, ["Your phone has no space for this game."], {"misread": sure})
            self.assertEqual("fallback" in play(Game(client, BY_ID["genshin"], seed="a"), "It is fun."), canned)
        client = Script({"tone": "fine", "push": "weak"}, ["Yes, I agree to play it."], {"misread": .6, "said_yes": .9})
        self.assertIn("fallback", play(Game(client, BY_ID["genshin"], seed="a"), "It is fun."))

    def test_a_deal_may_come_with_a_no_to_something_else(self):
        game = Game(None, BY_ID["guitar"], seed="a")
        for text, fine in (("ठीक है, 30,000 final। Picks नहीं मिलेंगी।", True), ("30,000 नहीं होगा।", False), ("अगर आज लो तो 30,000।", False)):
            turn = {"lines": [{"who": game.s["cast"][0]["id"], "say": text}], "agreed": True, "offer": 30000, "judge": .95}
            self.assertEqual(mismatch(game, turn) is None, fine, text)

    def test_a_reused_phrase_beats_a_canned_line(self):
        client = Script({"tone": "fine", "push": "weak"}, ["Your phone has no space for this game."])
        game = Game(client, BY_ID["genshin"], seed="a")
        play(game, "It is fun.")
        client.lines = ["Well, my phone has no space left after all those match videos I keep."]
        turn = play(game, "Please try.")
        self.assertNotIn("fallback", turn)
        client.lines = ["Your phone has no space for this game."]
        self.assertIn("fallback", play(game, "Please."))


if __name__ == "__main__":
    unittest.main()

class LocalFeedback(unittest.TestCase):
    def test_pause_extends_for_unfinished_phrases_only(self):
        from voice.endpointing import Pauses
        waits = Pauses()
        for word in "because क्योंकि आणि কারণ ਕਿਉਂਕਿ પરંતુ କିନ୍ତୁ ஆனால் కానీ ಆದರೆ പക്ഷേ yenna".split():
            self.assertGreater(waits.wait(word), waits.wait(word + "."), word)

    def test_translated_hint_keeps_review_source_and_blocks_changed_amounts(self):
        from language import Speaking
        for local, expected in [("Mudhalil oru demo kaattunga", "Mudhalil oru demo kaattunga"),
                                ("30 days kelunga", HINT)]:
            game = Game(Coach(), BY_ID["pm"])
            game.speaking = Speaking("ta-IN")
            with patch.object(game, "_write_nudge", return_value={"nudge": HINT,"local": local}):
                self.assertEqual(hints(game, 2)[-1], expected)
                self.assertEqual(game.nudges[0]["source"], HINT)

    def test_coach_targets_current_language_and_keeps_campaign_separate(self):
        from language import Speaking
        game = Game(Coach(), BY_ID["pm"])
        play(game, "I need more time.")
        game.speaking = Speaking("ta-IN")
        with patch.object(game, "_ask", return_value=({"headline":"Nalla muyarchi", "carry":"A delay"}, {})) as ask:
            note = game.debrief(game.result("hung_up", 15))
        self.assertEqual(note["lang"], "ta-IN")
        self.assertIn("Tamil", str(ask.call_args))
        self.assertEqual(note["carry"], "A delay")

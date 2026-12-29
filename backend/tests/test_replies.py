"""Exercise rejected dialogue, including the wording in the player's language."""
import unittest

import spoken
from engine import dialogue
from interpreter import Interpreter
from test_rules import BY_ID, Game, Script, play


class Replies(unittest.TestCase):
    def test_rewrites_a_stock_line_instead_of_reading_the_offer_back(self):
        for phrase in ("मेरी तरफ़ से 2 दिन। बोलो?", "Woh, meri taraf se 2 days, bolo?", "2 दिन, बोलो?",
                       "My offer is 2 days. What do you think?"):
            with self.subTest(phrase=phrase):
                game = Game(Script({"push": "none"}, [phrase]), BY_ID["pm"])
                turn = play(game, "Please give me more time.")
                self.assertIn("fallback", turn)
                self.assertFalse(spoken.said(game._spoken(turn)))
                self.assertIn("Dashboard", game._spoken(turn))
                self.assertEqual(game.offer, 2)
                self.assertFalse(Interpreter(game, "hi-IN")._fits(phrase, "2 days", "en-IN", 2))

    def test_a_bare_amount_can_answer_a_question_but_not_a_counterargument(self):
        for question in ("कितने दिन मिलेंगे?", "Kitne din?", "What's the best you can do?", "Repeat your offer"):
            with self.subTest(question=question):
                game = Game(Script({"push": "none"}, ["2 दिन।"]), BY_ID["pm"])
                first = play(game, question)
                self.assertEqual(game._spoken(first), "2 दिन।")
                game.client.lines = ["2 days."]
                reply = play(game, "Your offer is too low.")
                self.assertFalse(spoken.said(game._spoken(reply)))
                self.assertEqual(game.offer, 2)

    def test_short_hindi_prompts_cannot_loop_with_different_punctuation(self):
        game = Game(Script({"push": "none"}, ["फिर?"]), BY_ID["pm"])
        play(game, "Can we talk?")
        game.client.lines = ["फिर।"]
        reply = play(game, "I need more time for QA.")
        self.assertIn("fallback", reply)
        self.assertNotEqual(game._spoken(reply), "फिर।")

    def test_fresh_plan_and_explicit_offer_question_get_different_answers(self):
        game = Game(Script({"push": "good", "tactics": ["plan"]}, ["Wrong, 95 days."], {"reason": .99}), BY_ID["pm"])
        first = play(game, "Let's split the demo from the release.")
        self.assertIn("Demo", game._spoken(first))
        game.client.score.update(push="none", tactics=[])
        game.client.opinions["reason"] = .01
        second = play(game, "How many days can you give us?")
        self.assertEqual(spoken.said(game._spoken(second)), [game.offer])
        self.assertIn("दिन", game._spoken(second))
        third = play(game, "I need longer.")
        self.assertNotIn(game._spoken(third), (game._spoken(first), game._spoken(second)))
        self.assertEqual(spoken.said(game._spoken(third)), [])

    def test_a_counteroffer_never_grants_a_deal_or_changes_an_amount(self):
        for key, scenario in BY_ID.items():
            if scenario["kind"] != "number":
                continue
            game = Game(None, scenario)
            for moves in range(3):
                game.moves = moves
                for lang in ("hi-IN", "en-IN"):
                    with self.subTest(key=key, moves=moves, lang=lang):
                        turn = {"offer": scenario["target"], "agreed": False, "fresh": ["plan", "payment", "alternative"]}
                        lines = dialogue.fallback(game, turn, lang)
                        self.assertIsNone(dialogue.number_problem(game.s, lines, turn["offer"], True))
                        self.assertIsNone(dialogue.mismatch(game, {**turn, "lines": lines, "moved": .99}))
                        self.assertFalse(dialogue.STOCK_OFFER.search(lines[0]["say"]))

    def test_no_unspoken_topic_in_a_backup(self):
        for key, scenario in BY_ID.items():
            if not (scenario.get("locks") or scenario.get("hide")):
                continue
            with self.subTest(key=key):
                game = Game(None, scenario)
                for _ in range(4):
                    turn = {"offer": game.offer, "agreed": False}
                    turn["lines"] = dialogue.fallback(game, turn, scenario.get("lang", "hi-IN"))
                    self.assertFalse(game._leak(turn, "Hey."))
                    game.transcript.append(("Caller", game._spoken(turn)))

    def test_unused_responses_first_then_the_oldest(self):
        game = Game(None, BY_ID["guitar"])
        answers = []
        for _ in range(6):
            line = dialogue.fallback(game, {"offer": game.offer, "agreed": False}, "hi-IN")[0]["say"]
            game.transcript.append(("Rohit", line))
            answers.append(line)
        self.assertEqual(len(set(answers[:5])), 5)
        self.assertEqual(answers[-1], answers[0])

    def test_even_a_two_word_prompt_cannot_loop(self):
        game = Game(Script({"push": "none"}, ["Go on."]), BY_ID["pm"])
        first = play(game, "Please can we talk?")
        second = play(game, "Please give me longer.")
        self.assertEqual(game._spoken(first), "Go on.")
        self.assertNotEqual(game._spoken(first), game._spoken(second))

    def test_a_safe_first_reply_survives_two_invalid_rewrites(self):
        class Rewriter(Script):
            def completions_v2(self, response_format, **kw):
                if response_format["json_schema"]["name"] == "reply" and "reply" in self.requests:
                    self.lines = ["Deal at 60 days."]
                return super().completions_v2(response_format=response_format, **kw)
        line = "I still need something to show the client."
        game = Game(Rewriter({"push": "none"}, [line], {"misread": .55}), BY_ID["pm"])
        turn = play(game, "I need longer for the dashboard.")
        self.assertEqual(game._spoken(turn), line)
        self.assertEqual(game.offer, 2)
        self.assertIsNone(game.over)

    def test_teacher_translation_keeps_student_as_listener(self):
        from unittest.mock import patch
        game = Game(None, BY_ID["kt"])
        interpreter = Interpreter(game, "hi-IN")
        line = {"who": "teacher", "say": "मैं तुम्हारा हल फिर से देखती हूँ।"}
        good = "I'll check your working again."
        for title in ("Madam Kulkarni", "Ma'am Kulkarni", "Kulkarni ma’am"):
            bad = f"{title}, I'll check your working again."
            with patch.object(interpreter, "_ask", side_effect=[({"say": bad}, {}), ({"say": good}, {})]) as ask, \
                    patch.object(interpreter, "_letters", return_value=bad):
                reply = interpreter.line(line, "en-IN", {"offer": 34})
                self.assertEqual(ask.call_count, 2)
                self.assertEqual(reply, {"who": "teacher", "say": good, "shown": good})

    def test_teacher_cannot_call_student_by_teacher_title(self):
        for key, text in (("kt", "मैडम, पेपर देखिए।"), ("exam", "Deshmukh sir, hear me out."),
                          ("toilet", "You're the teacher here.")):
            game = Game(Script({"push": "none"}, [text]), BY_ID[key])
            reply = play(game, "Please explain.")
            self.assertNotEqual(game._spoken(reply), text)
        self.assertFalse(dialogue.wrong_address(BY_ID["pm"], "Sir, can you explain?"))

    def test_kt_recheck_and_role_correction_keep_the_grade(self):
        game = Game(Script({"push": "none"}, ["Question 5 has 5 marks."]), BY_ID["kt"])
        first = play(game, "Please check question 5.")
        self.assertIn("देखती हूँ", game._spoken(first))
        game.client.lines = ["Don't teach me how to grade papers."]
        second = play(game, "You are the teacher here. I am not the teacher.")
        self.assertIn("माफ़ करना", game._spoken(second))
        self.assertEqual(game.offer, 34)
        self.assertIsNone(game.over)

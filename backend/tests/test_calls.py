"""Run the real microphone queue, streaming, recording and scoring with local speech doubles."""
import json
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import server
from scenarios import BY_ID
from test_nudge import Coach
from test_playback import Socket
from test_rules import Script
from test_voice import Transcript

LOUD = b"\x10\x00" * (server.FRAME_BYTES // 2)
QUIET = bytes(server.FRAME_BYTES)


class SimulatedCall(unittest.TestCase):
    def run_call(self, actions, *words, scenario="kyc", score=None, fail_after=None, save=True, ack="played", study=None):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        scenario = BY_ID[scenario]
        client = Coach(score) if study else Script(score)
        client.text = SimpleNamespace(translate=lambda **kwargs: SimpleNamespace(translated_text="Tell me more."))
        socket, transcriber = Socket(), Transcript(*words)
        client.text_to_speech = self
        socket.ack = ack
        self.lines = 0
        self.fail_after = fail_after
        events, open_calls = iter(actions), []
        send = socket.send

        def received(message):
            send(message)
            if isinstance(message, bytes):
                return
            event = json.loads(message)
            if event["t"] in ("listening", "retry"):
                if study and event.get("game", {}).get("turn") == 3:
                    self.assertEqual(len(call.game.nudges), 1)
                    client.score.update(push="good", reason="demo and rest", tactics=["plan"])
                    client.opinions["reason"] = .99
                for m in next(events, ("hangup",)):
                    socket.inbox.put(m)

        socket.send = received
        with patch.object(server, "ROOT", Path(folder.name)), patch.object(server, "SAVE", save), \
             patch.object(server.turns, "LiveTranscriber", side_effect=[transcriber, Transcript(*([""] * len(words)))]), \
             patch.object(server, "speech_detector", return_value=None), \
             patch.object(server.nearby, "near", return_value=lambda frame: frame == LOUD):
            record = server.Recording(scenario, [], {}, "Local", "owner")
            record.data["started_at"] = "2026-12-27T00:00:00Z"
            call = server.Call(client, socket, scenario, [], record)
            call.study = study
            try:
                call.run(on_open=lambda: open_calls.append(True))
            finally:
                socket.inbox.put(None)
                record.close()
        return [m for m in socket.sent if isinstance(m, dict)], open_calls, record.data

    def convert_stream(self, **kwargs):
        self.lines += 1
        yield b"\x20\x00" * 480
        if self.fail_after and self.lines >= self.fail_after:
            raise OSError("stream dropped after the first audio chunk")
        yield bytes(960)

    def test_ordinary_call_has_a_hint_before_the_mic_opens_even_without_a_writer(self):
        speak = [LOUD] * 12 + ["send"]
        for push in ("none", "chat"):
            with self.subTest(push=push):
                messages, _, data = self.run_call(
                    [speak, speak, ["hint_seen 2", *speak]], "Please give me more time.",
                    "I just need more time.", "Can we try a demo first?", scenario="pm", score={"push": push})
                hints = [m for m in messages if m["t"] == "nudge"]
                self.assertEqual([m["turn"] for m in hints], [2])
                hint = hints[0]
                self.assertTrue(hint["text"].startswith("Try "))
                self.assertEqual(messages[messages.index(hint) + 1]["t"], "listening")
                self.assertTrue(data["context"]["nudges"][0]["fallback"])
                self.assertNotIn("learning", data)
                review, = data["result"]["hint_review"]
                self.assertEqual((review["turn"], review["hint"]), (3, hint["text"]))

    def test_playtest_distinguishes_displayed_withheld_and_unseen_hints(self):
        speak = [LOUD] * 12 + ["send"]
        lines = ["Please, I need more time.", "Please, I am asking you.", "Please sir, I need time.",
                 "We could demo the design on Friday and finish testing next week."]
        for arm, ack in (("hint", 3), ("hint", 1), ("coach", 3)):
            with self.subTest(arm=arm, ack=ack):
                messages, opened, data = self.run_call(
                    [speak, speak, speak, [f"hint_seen {ack}", *speak]], *lines, scenario="pm", study=arm)
                self.assertEqual(opened, [True])
                self.assertTrue(data["result"]["study"])
                shown = arm == "hint" and ack == 3
                hints = [m for m in messages if m["t"] == "nudge"]
                self.assertEqual(len(hints), int(arm == "hint"))
                if hints:
                    third = next(m for m in messages if m["t"] == "lines" and m["game"]["turn"] == 3)
                    self.assertLess(messages.index(third), messages.index(hints[0]))
                self.assertEqual(data["learning"]["hints"][0]["shown"], shown)
                self.assertEqual(data["learning"]["steps"][3]["fresh"], ["plan"])
                self.assertTrue(data["learning"]["steps"][3]["forward"])
                result = next(m["result"] for m in messages if m["t"] == "result")
                self.assertEqual("hint_review" in result, shown)
                candidate = data["context"]["nudges"][0]["text"]
                if shown:
                    self.assertEqual(result["hint_review"][0]["hint"], candidate)
                    self.assertEqual(result["hint_review"][0]["turn"], 4)
                else:
                    self.assertNotIn(candidate, json.dumps(data["shown"]))

    def test_original_scam_timing_repro(self):
        for end in ([LOUD] * 12 + ["hangup"], [LOUD] * 12 + [QUIET] * 15 + ["hangup"],
                    [LOUD] * 12 + ["send", "hangup"], [LOUD] * 12 + ["send"]):
            with self.subTest(frames=len(end)):
                messages, opened, data = self.run_call([[LOUD] * 12 + ["send"], end], "Hello", "My OTP is 765432.")
                result = next(m["result"] for m in messages if m["t"] == "result")
                self.assertEqual((result["reason"], result["score"], result["turns"]), ("failed", 0, 2))
                self.assertEqual(len(opened), 1)
                self.assertEqual(data["turns"][-1]["heard"], "My OTP is 765432.")
                self.assertEqual(data["result"]["won"], False)
                self.assertTrue(data["complete"])

    def test_hangup_after_first_spoken_answer_gets_scored(self):
        messages, _, _ = self.run_call([[LOUD] * 12 + ["hangup"]], "No, I won't tell you.", score={"refused": True})
        result = next(m["result"] for m in messages if m["t"] == "result")
        self.assertTrue(result["won"])
        self.assertEqual(result["turns"], 1)
        self.assertEqual(self.lines, 1)

    def test_interrupted_stream_cannot_lose_a_terminal_outcome(self):
        messages, _, data = self.run_call([[LOUD] * 12 + ["send"]], "My OTP is 123456.", fail_after=2)
        self.assertEqual(data["result"]["reason"], "failed")
        self.assertTrue(any(m["t"] == "result" for m in messages))

    def test_no_save_keeps_no_coaching_or_promise_text(self):
        _, _, data = self.run_call([[LOUD] * 12 + ["send"]], "I promise the puzzle by Friday.",
                                   scenario="pm", score={"commitment_item": "puzzle", "deadline": "Friday"}, save=False)
        self.assertEqual(data["turns"], [])
        self.assertNotIn("puzzle", json.dumps(data))
        self.assertNotIn("shown", data)
        self.assertIsNone(data["context"])

    def test_silent_hangup_never_wins(self):
        messages, _, data = self.run_call([[QUIET] * 5 + ["send", "hangup"]], scenario="insurance")
        self.assertFalse(any(m["t"] == "result" for m in messages))
        self.assertIsNone(data["result"])

    def test_opening_playback_must_succeed(self):
        with self.assertRaises(ConnectionError):
            self.run_call([], ack="audio_error")

    def test_no_save_does_not_keep_character_or_scenario_text(self):
        _, _, data = self.run_call([[LOUD] * 12 + ["hangup"]], "Please reconsider.", scenario="pm", save=False)
        self.assertNotIn("Mehta", json.dumps(data))

    def test_dashboard_reads_current_and_legacy_turns_without_rescoring(self):
        import insights
        _, _, data = self.run_call([[LOUD] * 16 + ["send"]], "I need the client demo.", scenario="pm",
                                   score={"push": "good"})
        data["turns"][1]["felt_delay_s"] = 1.04
        data["turns"][1]["reply_delay_s"] = .58
        self.assertNotIn("learning", data)
        dashboard = insights.load("new", data)
        self.assertEqual(dashboard["turns"][1].get("felt"), 1.04)
        self.assertFalse(dashboard["usage"]["estimated"])
        self.assertEqual(dashboard["score"], data["result"]["score"])
        data.pop("usage")
        data.pop("context")
        data["turns"][1].pop("felt_delay_s")
        old = insights.load("old", data)
        self.assertTrue(old["usage"]["estimated"])
        self.assertEqual(old["turns"][-1]["offer"], dashboard["turns"][-1]["offer"])
        self.assertEqual(old["turns"][-1]["delay"], .58)

    def test_dashboard_distinguishes_startup_failures_and_unrated_calls(self):
        import insights
        _, _, data = self.run_call([[LOUD] * 12 + ["hangup"]], "I am in distress.", score={"harm": True})
        shown = insights.load("safety", data)
        self.assertNotEqual(shown["outcome"], "lost")
        self.assertIsNone(shown["score"])
        data.update(result=None, ended="startup_failed")
        shown = insights.load("failed", data)
        self.assertIn("start", shown["ending"].lower())

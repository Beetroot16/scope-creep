import json
from pathlib import Path
import queue
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import wave

import server
from scenarios import BY_ID
from test_rules import Game, Script


class Socket:
    def __init__(self):
        self.inbox = queue.Queue()
        self.sent = []
        self.heard = threading.Event()
        self.ack = "played"

    def __iter__(self):
        return iter(self.inbox.get, None)

    def send(self, msg):
        if isinstance(msg, bytes):
            self.heard.set()
            self.sent.append(msg)
        else:
            self.sent.append(json.loads(msg))
            if self.sent[-1]["t"] == "audio_end":
                self.inbox.put(self.ack)


class Playback(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        for k, v in (("ROOT", Path(temp.name)), ("SAVE", True)):
            patcher = patch.object(server, k, v)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.socket = Socket()
        self.addCleanup(self.socket.inbox.put, None)
        self.record = server.Recording(BY_ID["kyc"], [], {}, "Tester", "test")
        self.client = Script()
        self.client.text_to_speech = self
        self.call = server.Call(self.client, self.socket, BY_ID["kyc"], [], self.record)
        self.game = self.call.game
        self.opening = self.game.opening()
        self.streamed = []

    def convert_stream(self, **kw):
        yield b"\x10\x11" * 2400
        self.streamed.append(self.socket.heard.wait(.35))
        yield b"\x12\x13" * 2400

    def test_translated_reply_survives_practice_only_after_committing(self):
        with patch.object(self.call.interpreter, "line", side_effect=lambda line, *_: {
                **line, "say": "என்ன வேண்டும்", "shown": "Enna vendum"}):
            turn, said = self.call.think("Please speak in Tamil")
        self.assertEqual(self.game.speaking.now, "hi-IN")
        self.assertEqual(turn["language"], "ta-IN")
        self.game.apply(said, turn, said)
        self.assertEqual(self.game.speaking.now, "ta-IN")
        self.assertEqual(self.game.history_for_page()[-1]["reply"], "Enna vendum")
        self.assertEqual(self.game.unanswered(turn)["spoken"], [])
        next_turn, said = self.game.think("Hello")
        self.game.apply(said, next_turn, said)
        resumed = self.game.checkpoint(1).resume(self.client)
        self.assertEqual(resumed.opening()["spoken"], turn["spoken"])
        self.assertEqual(resumed.speaking.now, "ta-IN")

    def test_first_pcm_precedes_last_synthesized_chunk(self):
        audio = self.call.say(self.opening)
        self.assertTrue(self.call.play(self.opening, audio, lambda: None))
        self.assertEqual(self.streamed, [True])
        binary = b"".join(x for x in self.socket.sent if isinstance(x, bytes))
        self.assertEqual(binary, b"\x10\x11" * 2400 + b"\x12\x13" * 2400)
        self.assertEqual(self.socket.sent[0]["format"], "pcm16")

    def test_failed_playback_is_not_acknowledgement(self):
        self.socket.ack = "audio_error"
        self.assertFalse(self.call.play(self.opening, self.call.say(self.opening), lambda: None))

    def test_incremental_recording_survives_multiple_updates(self):
        for _ in range(4):
            self.record.add(self.game, self.opening, [b"\x01\x02" * 2400])
        self.record.close()
        with wave.open(str(self.record.path.with_suffix(".wav"))) as audio:
            self.assertEqual(audio.getnframes(), 4 * (2400 + 7200))
        self.assertFalse(isinstance(getattr(self.record, "audio", None), bytearray))

    def test_final_disclosure_is_counted_without_voice_or_completed_first_turn(self):
        self.client.score = {"failed": True}
        mic = self.call.mic
        mic.left = True
        if hasattr(mic, "departure"):
            mic.departure.set()
        heard = "My OTP is 123456."
        turn, said = self.game.think(heard)
        reply = SimpleNamespace(heard=heard, text=turn, mood=said, speech_s=1)
        self.assertFalse(self.call.on_reply(b"\x00\x01" * 30, reply, 0))
        self.assertEqual(self.game.over, "failed")
        self.assertEqual(self.game.turn, 1)
        self.assertEqual(self.record.shown()["turns"][-1]["lines"], [])
        self.assertFalse(self.streamed)
        self.record.close()

    def test_a_fast_reply_does_not_erase_a_real_caption_from_the_history(self):
        self.record.add(self.game, self.opening, [], "Hello", delay=0)
        self.assertTrue(self.record.shown()["turns"][-1]["lines"])

    def test_an_interruption_does_not_wait_for_a_blocked_stream(self):
        blocked = threading.Event()
        def chunks(*args):
            yield b"\x00\x01"*480
            blocked.wait(2)
            yield b"\x00\x01"*480
        self.addCleanup(blocked.set)
        self.call._speak = chunks
        self.game.turn = self.game.idle = 2
        turn = {**self.opening, "decision": object()}
        speech = self.call.say(turn)
        done = threading.Event()
        thread = threading.Thread(target=lambda: self.call.play(turn, speech, done.set), daemon=True)
        thread.start()
        self.assertTrue(self.socket.heard.wait(.5))
        self.socket.inbox.put("interrupt")
        self.assertTrue(done.wait(.2))
        self.assertFalse(self.call.mic.acknowledged)
        self.assertTrue(self.call.mic.interrupted)
        hints = [m for m in self.socket.sent if isinstance(m, dict) and m["t"] == "nudge"]
        self.assertEqual([m["turn"] for m in hints], [2])
        self.assertTrue(self.game.nudges[0]["fallback"])

    def test_emotion_tags_follow_changes_not_every_turn_at_low_patience(self):
        turn = {**self.opening, "mood_change": -3}
        self.game.meter = 39
        self.assertEqual(self.call.feeling(turn), "<angry> ")
        self.game.meter = 19
        self.assertEqual(self.call.feeling(turn), "<shout> ")
        self.game.meter = 15
        self.assertEqual(self.call.feeling(turn), "")
        self.assertEqual(self.call.feeling({**turn, "mood_change": 5}), "")

    def test_only_a_reluctant_concession_can_trigger_a_sigh_once(self):
        self.call.game = Game(None, BY_ID["pm"])
        turn = {**self.call.game.opening(), "offer": 10, "mood_change": -2}
        self.assertEqual(self.call.feeling({**turn, "mood_change": 4}), "")
        self.assertEqual(self.call.feeling(turn), "[SIGH] ")
        self.call.sighed = True
        self.assertEqual(self.call.feeling(turn), "")

    def test_a_group_does_not_echo_the_same_voice_cue(self):
        self.call.game = Game(None, BY_ID["goa"])
        self.call.game.meter = 39
        lines = [{"who": "papa", "say": "I'm worried."}, {"who": "mummy", "say": "Can we talk?"}]
        draft = {**self.call.game.opening(), "mood_change": -3, "spoken": lines}
        with patch.object(server, "VOICE_MODEL", "expressive"), patch.object(server, "PLAIN_ONLY", set()), \
                patch.object(self.call, "_speak", return_value=[b"audio"]) as speak:
            for line in lines:
                list(self.call.voice(line, draft))
        self.assertEqual([call.args[0] for call in speak.call_args_list], ["<angry> I'm worried.", "Can we talk?"])

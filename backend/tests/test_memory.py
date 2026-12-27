import unittest

from game import Game
from scenarios import BY_ID
from test_rules import Script, play


def game(name="pm", **options):
    return Game(Script({"push": "good", "tone": "fine"}, opinions={"reason": .97}), BY_ID[name], seed="same", **options)


class Memory(unittest.TestCase):
    def test_only_committed_promises_change_future_turns(self):
        g = game()
        self.assertTrue(hasattr(g, "memory"))
        g.client.score.update(commitment_item="dashboard design", deadline="Friday")
        t, said = g.think("I will deliver the dashboard design by Friday.")
        self.assertFalse(g.memory.commitments)
        g.apply(said, t, said)
        self.assertEqual(g.memory.commitments[0].made_on_turn, 1)
        self.assertIn("Friday", g._rules())
        old_trust, old_offer = g.memory.trust, g.offer
        g.client.score = {"tone": "fine", "push": "great"}
        t = play(g, "Nothing can be delivered until next month.")
        self.assertLess(g.memory.trust, old_trust)
        self.assertTrue(g.memory.contradictions)
        self.assertEqual(g.offer, old_offer)
        self.assertIn("Friday", g._spoken(t))
        prior, trust = g.meter, g.memory.trust
        g.client.score = {"push": "chat", "apology": True}
        play(g, "I am sorry.")
        self.assertGreater(g.meter, prior)
        self.assertEqual(g.memory.trust, trust)

    def test_open_questions_are_resolved_once(self):
        g = game()
        self.assertTrue(hasattr(g, "memory"))
        g.client.score.update(push="chat")
        g.client.lines = ["Who will test the backend?"]
        play(g, "We need to test it first.")
        self.assertEqual(g.memory.unresolved_concerns, ("Who will test the backend?",))
        g.client.score.update(answers_concern=1)
        g.client.lines = ["I'll think about it."]
        play(g, "Sana has booked the test rig.")
        self.assertFalse(g.memory.unresolved_concerns)
        self.assertEqual(g.memory.resolved_concerns, ("Who will test the backend?",))
        self.assertNotIn("trust", g.state())
        self.assertNotIn("pressure", g.state())

    def test_repeated_reason_does_not_move_the_offer(self):
        g = game()
        g.client.score.update(reason="customer demo", tactics=["plan"])
        play(g, "We can show a mock first.")
        offer = g.offer
        play(g, "We can show a mock first.")
        self.assertEqual(g.offer, offer)


class Strategies(unittest.TestCase):
    def test_relevant_trades_change_real_concessions(self):
        for name, tactic in (("pm", "plan"), ("founder", "evidence"), ("guitar", "alternative"),
                             ("guitar", "payment"), ("client", "trade")):
            with self.subTest(name=name, tactic=tactic):
                g = game(name)
                ordinary = g._decide({"push": "good"}, {}, "One argument")
                targeted = g._decide({"push": "good", "tactics": [tactic]}, {}, "A different argument")
                self.assertTrue(g._better(targeted["offer"], ordinary["offer"]))
                self.assertLessEqual(abs(targeted["offer"] - g.offer), abs(g.s["limit"] - g.offer))

    def test_pressure_is_distinct_from_patience(self):
        g = game("guitar")
        self.assertTrue(hasattr(g, "memory"))
        old = g.meter
        g.client.score.update(tactics=["alternative"])
        play(g, "The other store has this exact model in stock for 28000.")
        self.assertGreater(g.memory.pressure, 0)
        self.assertLessEqual(g.meter, old)

    def test_both_parents_have_to_be_reassured(self):
        g = game("goa")
        g.opened = ["trip", "goa"]
        g.offer = g.ground = 64
        g.client.score.update(tactics=["logistics"])
        play(g, "I have the hotel address and the names of the friends going.")
        self.assertIsNone(g.over)
        self.assertLess(g.offer, g.yes_at)
        g.client.score.update(tactics=["reassurance"])
        t = play(g, "I'll call home every night so you know I'm safe.")
        self.assertEqual(g.over, "deal")
        self.assertEqual({l["who"] for l in t["lines"]}, {"papa", "mummy"})

    def test_variations_are_seeded_discoverable_and_do_not_modify_the_catalogue(self):
        self.assertTrue(hasattr(game(), "variation"))
        variants = {Game(None, BY_ID["pm"], seed=str(i)).variation for i in range(60)}
        self.assertEqual(len(variants), 5)
        a, b = game(), game()
        self.assertEqual(a.variation, b.variation)
        self.assertEqual(a.s["opening"], b.s["opening"])
        self.assertNotIn(a.clue, a.system)
        a.client.score = {"push": "chat", "tactics": ["inquiry"]}
        line = play(a, "What absolutely needs to work for the client?")
        self.assertIn(a.clue, a._spoken(line))
        self.assertNotIn("clue", BY_ID["pm"])
        self.assertNotIn("variation", a.state())

    def test_prior_deal_changes_vikrams_opening_and_the_default_is_unchanged(self):
        self.assertTrue(hasattr(game("founder"), "memory"))
        one = game("founder", campaign={"pm": {"deal": 30}})
        two = game("founder", campaign={"pm": {"deal": 50}})
        self.assertNotEqual(one.offer, two.offer)
        self.assertIn(str(two.offer), two._spoken(two.opening()))
        self.assertEqual(BY_ID["founder"]["open"], 7)

    def test_harder_version_is_stricter_with_the_same_seed(self):
        self.assertTrue(hasattr(game(), "hard"))
        a, b = game(), game(hard=True)
        self.assertLess(b.meter, a.meter)
        self.assertLessEqual(b._decide({"push": "good"}, {}, "example")["offer"],
                             a._decide({"push": "good"}, {}, "example")["offer"])

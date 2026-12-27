"""Concessions are bounded in the scenario's own units."""
import re

import spoken
from engine.personality import leverage

REFUSAL = re.compile(r"\b(?:can(?:not|['’]t)|won['’]t|don['’]t|do not|never|not)\s+(?:take|accept|agree|settle|do|work|enough|okay)\b"
                     r"|^(?:no|nope|nahin?|नहीं)[,!।.\s]*$|मंज़ूर नहीं", re.I)

STEPS = {"plea": 0, "weak": 0, "good": 1., "great": 1.6}


def steps(game, turn):
    s = game.s
    up = 1 if s["better"] == "high" else -1
    stretch = s.get("stretch", s["target"])
    distance = abs(stretch - s["open"])
    if game._better(stretch, game.offer):
        good = distance * .3 * .8 ** game.moves * s.get("ease", 1)
    else:
        good = abs(s["limit"] - stretch) / 4
    good *= leverage(game, turn)
    unit = 500 if distance >= 5000 else 100 if distance >= 1000 else 5 if distance >= 50 else 1
    token = unit if s.get("unit") == "rupees" and distance >= 1000 and not game.moves else 0
    return {push: game._within_limit(game.offer + up * max(unit if part else token, round(good * part / unit) * unit))
            for push, part in STEPS.items()}


def rejects(game, text):
    """Explicit objections and incompatible amounts veto a classifier's alleged acceptance."""
    if REFUSAL.search(text):
        return True
    values = spoken.said(text)
    if not values:
        return False
    unit = game.s.get("unit")
    if unit == "LPA":
        values = [n / 100000 if n >= 100000 else n for n in values]
    elif unit == "rupees" and game.offer >= 1000:
        values = [n * 1000 if 1 <= n < 1000 else n for n in values]
    # “Yes to 30 days, starting at 9” names the live offer. A counter-demand
    # with a second amount is still subject to the player's explicit ask.
    return game.offer not in values

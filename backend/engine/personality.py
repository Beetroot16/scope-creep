"""Mechanical consequences of the caller, campaign and reproducible circumstances."""
import random

from engine.rules import clamp


# The opening still describes the same scenario. Discover the constraint by asking a useful question.
MEHTA = {
    "promised": ("I already gave the client my word. What can I show them?", "plan", 1.0),
    "warning": ("My manager warned me about slipping again. I need a breakdown I can defend.", "evidence", .86),
    "prototype": ("They only need to click through a prototype at the demo.", "plan", 1.08),
    "rival": ("Another team says they can ship faster. What would we cut to match them?", "trade", .92),
    "demo": ("The deal depends on the demo working. The rest can come later.", "plan", .96),
}


def configure(s, seed, history, hard):
    variant, clue, priority, weight = "", "", "", 1.
    if s["id"] == "pm":
        variant = random.Random(f"{seed} circumstances").choice(tuple(MEHTA))
        clue, priority, weight = MEHTA[variant]
    if s["id"] == "founder":
        prior = history.get("pm", {}).get("deal")
        if type(prior) is int:
            days = clamp(round(prior / 4), 4, 12)
            s["open"] = days
            s["opening"] = [{"who": "founder", "say": f"Hey, Vikram here. Mehta told me your estimate. Can we ship the whole dashboard in {days} days?"}]
            s["views"] = s["views"].replace("in one week", f"in {days} days")
            s["knows"] += f" The last deal with Mehta was {prior} days. Challenge the assumptions behind that estimate."
            weight *= .9 if prior > 40 else 1.
    if hard:
        s["meter_start"] = max(20, s["meter_start"] - 12)
        weight *= .78
        if s["kind"] == "refuse":
            s["meter_start"] = min(95, s["meter_start"] + 24)
        s["knows"] += " You are especially skeptical. Ask for specific justification and challenge vague answers."
    s["ease"] = s.get("ease", 1) * weight
    return variant, clue, priority


def leverage(game, turn):
    """Only a new tactic earns its special concession. Trust and outside pressure persist."""
    name = game.s["id"]
    fresh, memory = set(turn.get("fresh", ())), turn.get("memory", game.memory)
    factor = clamp(.48 + .008 * memory.trust, .5, 1.15) + memory.pressure / 240
    if name == "pm":
        factor *= 1.55 if game.priority in fresh else 1.35 if "plan" in fresh else .85
    elif name == "founder":
        factor *= 1.45 if fresh & {"evidence", "plan", "trade"} else .85
        if game.offer >= 14 and not memory.tactics & {"evidence", "plan", "trade"}:
            factor *= .65
    elif name == "guitar":
        factor *= 1.5 if fresh & {"payment", "alternative"} else .48 if not game.moves else .78
    elif name == "client":
        factor *= 1.75 if fresh & {"trade", "plan"} else .85
    elif name == "bank" and "alternative" in fresh:
        factor *= 1.8
    return factor

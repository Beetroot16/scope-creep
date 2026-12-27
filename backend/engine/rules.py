"""Resolve competing endings once, before a line is written or spoken."""
from dataclasses import dataclass

import context


def clamp(value, low, high):
    return max(low, min(high, value))


def money(scenario, value):
    if value is None:
        return ""
    if scenario.get("unit") == "rupees":
        return f"Rs {value:,}"
    return f"{value} {scenario.get('unit', '')}".strip()


@dataclass(frozen=True)
class Decision:
    index: int
    meter: int
    offer: int | None
    ending: str | None

    def draft(self, game, turn):
        """The character receives a view of this decision. Its output can only supply dialogue."""
        deal = self.ending == "deal"
        return {**turn, "decision": self, "mood_change": self.meter - game.meter,
                "offer": self.offer, "decided": self.offer, "agreed": deal,
                "number": self.offer if deal and game.kind == "number" else None,
                "failed": self.ending == "failed", "ending": self.ending}


def decide(game, turn, mood):
    meter = clamp(game.meter + mood, 0, 100)
    offer = turn["offer"]
    if game.kind == "number":
        offer = game._within_limit(offer)
        if game._better(game.offer, offer):
            offer = game.offer

    if turn.get("ending") == "harm":
        ending, meter = "harm", game.meter
    elif turn["failed"]:
        ending = "failed"
    elif meter == 0:
        ending = "rage"  # in a scam this is the caller losing their hold
    elif turn.get("ending") == "walked":
        ending = "walked"
    elif game._fed_up(turn, mood):
        ending = "cut"
    elif turn["agreed"]:
        ending = "deal"
        if game.kind == "persuade":
            offer = 100
    else:
        extra = game.chats + game.small + int(turn.get("waiting") or
                                                (turn.get("push") == "chat" and not turn.get("told")) or False)
        limit = game.s["max_turns"] + min(extra, context.EXTRA_TURNS)
        ending = "timeout" if game.turn + 1 >= limit else None
    if ending in ("harm", "failed", "walked", "rage", "cut"):
        offer = game.offer
    return Decision(game.turn + 1, meter, offer, ending).draft(game, turn)


def unanswered(game, turn):
    """A hang-up commits the player's action only. No unplayed concessions."""
    decision = turn["decision"]
    ending = decision.ending if decision.ending in ("failed", "harm") or turn.get("accepted") else "hung_up"
    return Decision(decision.index, game.meter, game.offer, ending).draft(game, {**turn, "lines": [], "spoken": []})

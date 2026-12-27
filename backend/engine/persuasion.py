"""Conviction and caller-specific objections. Nobody agrees to an undisclosed request."""
from engine.rules import clamp

CONVINCES = {"bad": -10, "none": 0, "chat": 0, "plea": 2, "weak": 3, "good": 18, "great": 29}


def convinced(game, turn, opened):
    push, memory = turn["push"], turn["memory"]
    gain = CONVINCES[push]
    cap = 95
    if game._closed_locks(opened):
        cap = game.yes_at - 1 if opened else 40
    if game.s["id"] == "goa":
        practical = memory.tactics & {"logistics", "evidence", "plan"}
        emotional = memory.tactics & {"reassurance", "honesty"}
        if not (practical and emotional):
            cap = min(cap, game.yes_at - 1)
            if opened and not game._closed_locks(opened):
                turn["concern"] = ("Papa still needs practical details. Ask about the arrangements." if not practical
                                   else "Mummy needs reassurance. Let her ask how you will stay in touch.")
        if set(turn["fresh"]) & {"logistics", "reassurance", "honesty"}:
            gain += 5
    if memory.trust < 35:
        cap = min(cap, game.yes_at - 1)
    if push == "plea":
        cap = min(cap, max(game.offer, game.yes_at - 1))
    if gain > 0:
        gain *= game.s.get("ease", 1) * clamp(.5 + memory.trust / 130, .5, 1.15)
    return clamp(game.offer + round(gain), 0, cap)

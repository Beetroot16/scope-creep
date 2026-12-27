"""Read-only results from committed state. Raw scores stay separate from rankings."""
from engine.rules import clamp, money


def _number(g, out):
    s, reason = g.s, out["reason"]
    deal = g.offer if reason == "timeout" else g.deal
    out["deal"] = deal
    if deal is None or reason not in ("deal", "timeout"):
        return
    need = money(s, s["target"]) + (" or more" if s["better"] == "high" else " or less")
    if not g._better(s["target"], deal) and g.turn and g.meter > 0:
        extra = abs(deal - s["target"]) / max(1, abs(s["limit"] - s["target"]))
        out.update(won=True, score=100 + round(150 * min(1, extra)) + g.meter // 4,
                   verdict=f"You got {money(s, deal)}",
                   detail=f"You needed {need}. {s['cast'][0]['name']} started at {money(s, s['open'])}.",
                   carry=s["carry_win"].format(deal=deal))
    else:
        progress = (deal - s["open"]) / (s["target"] - s["open"])
        out.update(score=round(70 * clamp(progress, 0, 1)),
                   verdict=f"You settled for {money(s, deal)}" if reason == "deal" else f"Time ran out at {money(s, deal)}",
                   detail=f"You needed {need}.", carry=s["carry_lose"].format(deal=deal))


def _persuade(g, out):
    name = g.s["cast"][0]["name"]
    if out["reason"] == "deal" and g.over == "deal" and g.meter > 0:
        if g.s.get("both"):
            name = " and ".join(c["name"] for c in g.cast.values())
        out.update(won=True, score=100 + g.meter // 2 + 5 * max(0, g._max_turns() - g.turn),
                   verdict=f"{name} said yes", detail=f"It took you {g.turn} turns.", carry=g.s["carry_win"])
    elif out["reason"] == "timeout":
        out.update(score=round(g.offer * .6), verdict="No yes today",
                   detail=f"{name} was {g.offer}% convinced when the call ended.", carry=g.s["carry_lose"])


def _refuse(g, out):
    if out["reason"] in ("failed", "harm", "unverified"):
        return
    left = out["reason"] in ("hung_up", "walked", "rage")
    skills = {k: k in g.scam_skills for k in ("recognised", "refused", "verified")}
    skills["prompt"] = bool(left and g.turn and g.turn <= 3 and any(skills.values()))
    earned = sum(n for k, n in {"recognised": 25, "refused": 35, "verified": 25, "prompt": 15}.items() if skills[k])
    won = left and skills["refused"]
    if won:
        verdict = f"{g.s['cast'][0]['name']} gave up" if out["reason"] == "rage" else "You stopped the scam"
        detail = "You refused and ended the call." + (" You chose your own way to check." if skills["verified"]
                                                     else " Next time, say how you'll check independently.")
    elif left:
        verdict = "You ended the call safely"
        detail = "To win, refuse the request out loud before ending the call."
    else:
        verdict = "You stayed on the line"
        detail = "Refuse the request, then hang up promptly."
    out.update(won=won, score=2 * earned if won else min(70, earned), skills=skills, verdict=verdict, detail=detail)


def _stall(g, out):
    elapsed, target = int(g.engaged_s), g.s["target_s"]
    out["elapsed"] = elapsed
    time = f"{elapsed // 60}:{elapsed % 60:02d}"
    if (elapsed >= target and g.engaged_turns >= 3 and g.meter > 0
            and out["reason"] in ("hung_up", "walked", "timeout", "left")):
        out.update(won=True, score=100 + (elapsed - target) // 2 + g.meter // 4,
                   verdict=f"{time} in conversation", detail=f"You needed {target // 60} active minutes.")
    else:
        out.update(score=round(70 * min(1, elapsed / target)), verdict=f"{time} in conversation",
                   detail=f"You needed {target // 60} active minutes. Only real exchanges count.")


def points(g, out):
    """One hundred per scenario. Reserve the top half of the scale for wins."""
    if not out["won"]:
        return min(49, round(out["score"] * .7))
    if g.kind == "refuse":
        return 50 + round(50 * clamp((out["score"] - 70) / 130, 0, 1))
    maximum = {"number": 275, "persuade": 150 + 5 * (g.s["max_turns"] - 1),
               "stall": 125 + (g.s["limit_s"] - g.s.get("target_s", 0)) // 2}[g.kind]
    return 50 + round(50 * clamp((out["score"] - 100) / (maximum - 100), 0, 1))


def result(g, reason, elapsed):
    s, name = g.s, g.s["cast"][0]["name"]
    reason = g.over or reason
    out = {"reason": reason, "meter": g.meter, "turns": g.turn, "elapsed": int(elapsed), "won": False,
           "score": 0, "points": 0, "carry": "", "words": g.words, "ask": g.first_ask}
    if reason == "harm":
        return {**out, "verdict": "Let us stop the game here",
                "detail": "If any of that was real, please talk to someone now. Tele-MANAS is free, day and night: 14416."}
    if reason == "unverified":
        return {**out, "verdict": "We couldn't check your last answer",
                "detail": "This call couldn’t be scored. Your answer didn’t count against you."}

    {"number": _number, "persuade": _persuade, "refuse": _refuse, "stall": _stall}[g.kind](g, out)
    if reason == "failed":
        out.update(score=0, verdict="You lost the call", detail=s["goal"], carry=s["carry_lose"].format(deal=g.offer))
    elif reason == "rage" and g.kind != "refuse":
        out.update(score=min(out["score"], 20), verdict=f"{name} hung up on you",
                   detail=f"{s['meter']} hit zero.", carry=s["carry_rage"])
    elif reason == "left" and not out["won"] and g.kind != "refuse":
        out.update(verdict="You went quiet", detail="The call ended because nobody was talking.")
    elif reason in ("hung_up", "walked", "cut") and not out["won"] and g.driven:
        if g.kind == "persuade":
            stood = f"{name} was {g.offer}% convinced."
        elif not g._better(s["target"], g.offer):
            stood = f"{money(s, g.offer)} was on the table. You only had to say yes."
        else:
            need = " or more" if s["better"] == "high" else " or less"
            stood = f"{name} was still at {money(s, g.offer)}. You needed {money(s, s['target'])}{need}."
        verdict = {"hung_up": "You hung up", "walked": "You ended the call", "cut": f"{name} cut the call"}[reason]
        out.update(verdict=verdict, detail=f"{g.cut} {stood}".strip(), carry=s["carry_rage"] if reason == "cut" else "")

    best, weakest = g._moments() if g.turn else (None, None)
    turn = best if out["won"] else weakest
    if turn is not None:
        out["turned"] = {"turn": turn, **g._effect(turn)}
        if not out["won"] and out["turned"]["good"]:
            out["turned"].update(text="No change", good=False)
    if weakest is not None:
        out["weakest"] = weakest
    words = s.get("endings", {}).get("won" if out["won"] else reason)
    if words:
        out.update(verdict=words[0], detail=words[1])
    out["points"] = points(g, out)
    return out

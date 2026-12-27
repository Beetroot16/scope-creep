"""Rank changes in the negotiated outcome ahead of tone and style."""

from engine.rules import money


def settled_short(game):
    return (game.kind == "number" and game.over == "deal" and game.deal is not None
            and game._better(game.s["target"], game.deal))


def missed_deal(game):
    """An explicit acceptance ends the negotiation even if classified as small talk."""
    if not settled_short(game):
        return None
    amount = money(game.s, game.deal)
    target = money(game.s, game.s["target"])
    return {"headline": f"You settled for {amount}.",
            "missed": f"You agreed to {amount} before reaching your goal of {target}.",
            "try_saying": ("What does the client need to see first, and what can wait?"
                           if game.s["id"] == "pm" else f"What would make {target} work for you?"),
            "worked": "", "carry": "", "lang": "en-IN"}


def moments(game):
    best, weak = [], []
    for i, (push, told, before, after, _) in enumerate(game.marks):
        start, finish = game.grounds[i]
        meter = (after - before) * (-1 if game.kind == "refuse" else 1)
        crossed, gain = False, 0
        if game.kind == "number":
            target = game.s["target"]
            crossed = game._better(target, start) and not game._better(target, finish)
            gain = (finish - start) * (1 if game.s["better"] == "high" else -1)
        elif game.kind == "persuade":
            crossed, gain = start < game.yes_at <= finish, finish - start
        elif game.kind == "refuse" and i < len(game.impacts):
            gain = len(game.impacts[i].get("skills", []))
        failed = i == len(game.marks) - 1 and game.over == "failed"
        if not failed and (gain > 0 or (not game.driven and meter > 0)):
            best.append((crossed, gain, meter, -i))
        mistake = push in ("bad", "none", "weak") or meter < 0 and gain <= 0
        conflict = i < len(game.impacts) and bool(game.impacts[i].get("conflict"))
        if game.kind == "refuse" and not gain and not failed:
            mistake = True
        if failed or conflict or (mistake and not told and push != "chat" and gain <= 0):
            weak.append((failed, conflict, -gain, -meter, push == "bad", i))
    weakest = len(game.marks) - 1 if settled_short(game) and game.marks else max(weak)[-1] if weak else None
    return (-max(best)[-1] if best else None, weakest)


def evidence(game, index):
    if index >= len(game.impacts):
        return ""
    if index == game.turn - 1 and settled_short(game):
        return missed_deal(game)["missed"]
    impact = game.impacts[index]
    if impact.get("conflict"):
        return f"You’d already promised {impact['conflict']}. The change cost you trust."
    if game.kind == "refuse" and index == game.turn - 1 and game.over == "failed":
        return "The caller got what they asked for. Refuse the request and end the call."
    if game.kind == "refuse" and not impact.get("skills") and "refused" not in game.scam_skills:
        return "A clear refusal before hanging up would have stopped the scam."
    if impact.get("skills"):
        labels = {"recognised": "spotted the scam", "refused": "refused the request", "verified": "chose an independent check"}
        return "You " + " and ".join(labels[k] for k in impact["skills"]) + "."
    effect = game._where(index).strip()
    if not game.driven or game.grounds[index][0] == game.grounds[index][1]:
        return ""
    tactics = {"plan": "You offered a plan in stages.", "trade": "You traded scope for time or budget.",
               "evidence": "You backed up your estimate.", "payment": "You offered to pay now.",
               "alternative": "You brought a competing offer.", "logistics": "You answered a practical concern.",
               "honesty": "You owned up to it.", "reassurance": "You addressed a worry."}
    cause = next((tactics[t] for t in impact.get("fresh", ()) if t in tactics), "")
    return " ".join(filter(None, [cause, effect]))

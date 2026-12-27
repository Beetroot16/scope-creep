"""Rank changes in the negotiated outcome ahead of tone and style."""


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
    return (-max(best)[-1] if best else None, max(weak)[-1] if weak else None)


def evidence(game, index):
    if index >= len(game.impacts):
        return ""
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

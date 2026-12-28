"""Measure immediate progress and later, unaided performance separately.

Scorers never receive the group, suggested move or hint text. Only the dashboard
joins verified calls. Normal gameplay doesn't wait for analysis.
"""
from collections import defaultdict
from datetime import datetime

VERSION = 1
ARMS = ("hint", "coach")
MOVES = ("plan", "trade", "evidence", "inquiry")
RETEST_SECONDS = 7 * 86400


def events(game, seen, arm):
    if game.practice or game.hard or game.s["id"] not in ("pm", "guitar"):
        return None
    # The follow-up needs only the opening. The initial comparison ends at
    # the response after the first candidate. Neither contains quotes or audio.
    hints = game.nudges[:1] if arm else []
    end = hints[0]["turn"] + 1 if hints else 2
    return {
        "version": VERSION, "arm": arm,
        "steps": [{"forward": bool(i.get("forward")), "fresh": [m for m in i.get("fresh", ()) if m in MOVES]}
                  for i in game.impacts[:end]],
        "hints": [{"turn": h["turn"], "move": h.get("move"), "shown": arm == "hint" and h["turn"] in seen}
                  for h in hints],
    }


def sample(data, row):
    """Only synced, verified accounts. Never use a display name as an identifier."""
    event, result = data.get("learning"), data.get("result")
    if (not row or not row.get("verified") or row.get("public_link") or data.get("public_link")
            or not data.get("complete") or data.get("scenario") not in ("pm", "guitar") or not row.get("tester")
            or row["tester"] != data.get("tester_id") or not result or result.get("practice") or result.get("hard")
            or data.get("ended") in ("harm", "unverified", "error", "startup_failed")
            or not event or event.get("version") != VERSION or not event.get("steps")):
        return None
    return {**event, "scenario": data["scenario"], "owner": row["tester"], "id": row["id"],
            "started": datetime.fromisoformat(row["started_at"]).timestamp(),
            "duration": data.get("duration_s") or 0}


def report(samples):
    """One first assignment per account. Include assigned players even if a hint
    never painted or they left. Show attrition instead of assuming later success."""
    by_player = defaultdict(dict)
    for sample in samples:
        if sample:
            by_player[sample["owner"]][sample["id"]] = sample
    counts = {arm: dict(enrolled=0, eligible=0, displayed=0, replies=0, forward=0,
                        returned=0, baseline=0, later=0, improved=0, regressed=0,
                        tagged=0, applied=0, repeated=0, transfer=0, transfer_gain=0, transfer_tagged=0, transfer_match=0) for arm in ARMS}
    for calls in by_player.values():
        ordered = sorted(calls.values(), key=lambda c: (c["started"], c["id"]))
        first = next((c for c in ordered if c.get("scenario", "pm") == "pm" and c.get("arm") in ARMS), None)
        if not first:
            continue
        out = counts[first["arm"]]
        out["enrolled"] += 1
        if not first["hints"]:
            continue
        hint = first["hints"][0]
        out["eligible"] += 1
        out["displayed"] += int(hint["shown"])
        # Turn numbers start at 1. The next answer is at this zero-based index.
        index = hint["turn"]
        if index < len(first["steps"]):
            out["replies"] += 1
            out["forward"] += int(first["steps"][index]["forward"])
        def follow_up(scenario):
            return next((c for c in ordered if not c.get("arm") and c.get("scenario", "pm") == scenario
                         and first["duration"] < c["started"] - first["started"] <= RETEST_SECONDS), None)

        transfer = follow_up("guitar")
        if transfer:
            opening = transfer["steps"][:2]
            out["transfer"] += 1
            out["transfer_gain"] += int(any(t["forward"] for t in opening))
            # Staged software delivery has no direct equivalent in this purchase.
            if hint.get("move") in ("trade", "evidence", "inquiry"):
                out["transfer_tagged"] += 1
                out["transfer_match"] += int(any(hint["move"] in t["fresh"] and t["forward"] for t in opening))
        later = follow_up("pm")
        if not later:
            continue
        # Hints start only after turn three. Never count assisted turns.
        out["returned"] += 1
        before = any(t["forward"] for t in first["steps"][:2])
        after = any(t["forward"] for t in later["steps"][:2])
        out["baseline"] += int(before)
        out["later"] += int(after)
        out["improved"] += int(after and not before)
        out["regressed"] += int(before and not after)
        move = hint.get("move")
        if move in MOVES:
            out["tagged"] += 1
            applied = any(move in t["fresh"] for t in later["steps"][:2])
            out["applied"] += int(applied)
            # A successful repeat must be new to the original opening, used
            # immediately, and then used again with progress before another hint.
            first_use = (index < len(first["steps"]) and move in first["steps"][index]["fresh"]
                         and not any(move in t["fresh"] for t in first["steps"][:index]))
            out["repeated"] += int(first_use and any(
                move in t["fresh"] and t["forward"] for t in later["steps"][:2]))
    return counts

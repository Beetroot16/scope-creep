"""Turn the saved calls into numbers and warnings for the dashboard. Plain rules, no model."""
import json
import re
import wave
from datetime import datetime
from statistics import mean

import context
import scenarios
from game import DEBRIEF, Game
from search import key, words
from usage import PRICES, cost

SLOW_REPLY_S = 2.0
BIG_JUMP = 0.35            # of the way from opening position to limit; the prompt asks for about a fifth
CHARS_PER_TOKEN = 3.7      # measured on one real request to sarvam-105b, for calls saved before usage was recorded
YES = [[key(w) for w in p.split()] for p in ("theek hai", "thik hai", "done", "deal", "de dijiye", "de do", "le leta hoon", "pakka", "okay", "ok")]

ISSUES = {
    "missed_yes": "Player said yes, game carried on",
    "only_fell": "Patience never went up",
    "big_jump": "Offer moved too far in one turn",
    "repeats": "Character repeated a line",
    "slow_reply": f"Reply took over {SLOW_REPLY_S:g} seconds",
    "dropped": "Many prepared replies thrown away",
    "left": "Player left before the end",
    "error": "Call failed on our side",
    "leaked": "Character knew something nobody told them",
    "invented": "Character may have made something up about the player",
    "misread": "Character may have misunderstood the player",
}
ENDINGS = {"startup_failed": "Call did not start", "unverified": "Last answer could not be scored",
           "deal": "Agreed", "rage": "Patience ran out", "timeout": "Time or turns ran out", "failed": "Broke the rule",
           "open": "Never reported back", "left": "Went quiet", "hung_up": "Player hung up", "walked": "Player said goodbye", "cut": "Caller cut the call", "harm": "Stopped: player spoke of hurting themselves", "error": "Call failed"}
# These endings describe the last action. The recorded result determines whether a refusal earned a win.
SCAM_ENDINGS = {"rage": "Scammer gave up", "failed": "Gave in to the scam", "hung_up": "Player hung up", "walked": "Player said goodbye", "left": "Gave nothing, stayed on the line"}


def tokens(text):
    return round(len(text) / CHARS_PER_TOKEN)


def estimate_usage(data, scenario):
    """Rebuild what an older call must have sent. Dropped replies and cache savings are unknown."""
    game, events = Game(None, scenario, data["carry"]), []

    def llm(purpose, prompt, reply, turn):
        events.append({"service": "llm", "purpose": purpose, "input": tokens(prompt), "cached": 0,
                       "output": tokens(reply), "turn": turn, "used": True})

    for t in data["turns"]:
        turn = {k: t[k] for k in ("lines", "mood_change", "offer", "agreed", "number", "failed")}
        if t["turn"] == 0:
            game._remember("[The call starts now. Open it.]", turn)
        else:
            said = t["heard"]
            llm("reply", game.system + "".join(m["content"] for m in game.history) + said, json.dumps(turn, ensure_ascii=False), t["turn"])
            # Recount the historical words without applying today's rules to an old recording.
            game.transcript.append(("Player", t["heard"]))
            game._remember(said, turn)
            events.append({"service": "stt", "purpose": "live", "seconds": t["reply_at_s"] - t["audio_at_s"], "used": True})
        events.append({"service": "tts", "purpose": "voice", "chars": sum(len(l["say"]) for l in t["lines"]), "turn": t["turn"], "used": True})
    if data["debrief"]:
        llm("coach", DEBRIEF + "".join(f"{who}: {text}" for who, text in game.transcript[-40:]), json.dumps(data["debrief"], ensure_ascii=False), None)
    return {"prices": PRICES, "events": events}


def sum_usage(usage, estimated):
    events, prices = usage["events"], usage["prices"]
    money = {"llm": 0.0, "stt": 0.0, "tts": 0.0}
    out = {"estimated": estimated, "input": 0, "cached": 0, "output": 0, "seconds": 0.0, "chars": 0,
           "unused_cost": 0.0, "replies": 0, "unused_replies": 0, "not_reported": 0}
    for e in events:
        price = cost(e, prices)
        money[e["service"]] += price
        if not e["used"]:
            out["unused_cost"] += price
        for field in ("input", "cached", "output", "seconds", "chars"):
            out[field] += e.get(field, 0)
        if e["service"] == "llm":
            out["not_reported"] += not e.get("reported", True)
            if e["purpose"] == "reply":
                out["replies"] += 1
                out["unused_replies"] += not e["used"]
    return {**out, "cost": money, "total_cost": sum(money.values()), "tokens": out["input"] + out["output"]}


def said_yes(text):
    keys = [key(w) for w in words(text)]
    return len(keys) <= 8 and any(keys[i:i + len(p)] == p for p in YES for i in range(len(keys)))


def find_issues(turns, scenario, usage, ending, scored=False, opened=()):
    """scored: the call has a result. On a scam call a hang-up is then how it was won, not a player walking away."""
    found, earlier, scam = [], [], scenario.get("kind") == "refuse"

    def add(kind, turn=None, note=""):
        found.append({"kind": kind, "turn": turn, "note": note})

    offer, said = turns[0]["offer"] if turns else None, ""
    for t in turns:
        said += " " + (t["heard"] or "")
        word = context.leaks(scenario, [lock["id"] for lock in scenario.get("locks", []) if lock["id"] in t["opened"]], " ".join(l["say"] for l in t["lines"]), said) if t["opened"] is not None else ""
        if word:
            add("leaked", t["turn"], word)
        if (t.get("invented") or 0) >= 0.7:
            add("invented", t["turn"], " ".join(l["say"] for l in t["lines"]))
        if max(t.get("misread") or 0, t.get("unfair") or 0) >= 0.5:
            add("misread", t["turn"], f"understood as: {t.get('means') or '-'}")
        if t["heard"] and not t["agreed"] and not t["failed"] and (scenario.get("kind") == "number" or scenario.get("fail")) and said_yes(t["heard"]):
            add("missed_yes", t["turn"], t["heard"])
        if t["delay"] and t["delay"] > SLOW_REPLY_S:
            add("slow_reply", t["turn"], f"{t['delay']:.1f} s")
        if scenario.get("kind") == "number" and None not in (offer, t["offer"]):
            if abs(t["offer"] - offer) > BIG_JUMP * abs(scenario["limit"] - scenario["open"]):
                add("big_jump", t["turn"], f"{offer:,} to {t['offer']:,} {scenario['unit']}")
        offer = t["offer"]
        for line in t["lines"]:
            now = {key(w) for w in words(line["say"])}
            if len(now) >= 5 and any(who == line["who"] and len(now & old) / len(now | old) >= 0.6 for who, old in earlier):
                add("repeats", t["turn"], line["say"])
            earlier.append((line["who"], now))
    moves = [t["mood_change"] for t in turns if t["turn"]]
    if len(moves) >= 4 and max(moves) <= 0 and scenario.get("kind") == "stall":      # elsewhere being right does not lift the mood: only a warm or generous player does
        add("only_fell", None, f"{len(moves)} turns, none of them raised it")
    if usage["unused_replies"] >= 3 and usage["unused_replies"] >= usage["replies"] / 2:
        add("dropped", None, f"{usage['unused_replies']} of {usage['replies']} replies were never played")
    if ending == "left" and not (scam and scored) or ending == "hung_up" and not scored:
        add("left")
    if ending == "error":
        add("error")
    return found


def language(scenario):
    """The language a call is in, for writing its words in English letters."""
    return scenarios.BY_ID.get(scenario, {}).get("lang", "hi-IN")


def credits_left(balance, calls):
    """Estimated Sarvam credits: the balance somebody entered, less every call made since on the same key.

    Spending that is not a logged call (scripts, other apps on the account) is not seen.
    """
    if not balance:
        return None
    since = datetime.fromisoformat(balance["entered_at"])
    spent = [c["usage"]["total_cost"] for c in calls
             if c["logged"] and datetime.fromisoformat(c["logged"]) > since and c["key_id"] in (None, balance["key_id"])]
    # A typical call: recent ones that got going, not calls dropped in the first seconds.
    usual = [c["usage"]["total_cost"] for c in calls if len(c["turns"]) > 2][:20]
    left = float(balance["credits_rs"]) - sum(spent)
    return {"left": left, "entered": float(balance["credits_rs"]), "entered_at": balance["entered_at"], "entered_by": balance["entered_by"],
            "calls_since": len(spent), "spent": sum(spent), "calls_left": max(0, int(left / mean(usual))) if usual and mean(usual) else None}


def audio_length(path):
    try:
        with wave.open(str(path)) as w:
            return w.getnframes() / w.getframerate()
    except (OSError, EOFError, wave.Error):
        return None


def load(id, data, audio=None, has_audio=False, row=None):
    """One call, ready to show. audio is a local WAV; row is the Supabase record, when there is one."""
    scenario = scenarios.BY_ID.get(data["scenario"], {})
    names = {c["id"]: c["name"] for c in scenario.get("cast", [])}
    raw, result, code = data["turns"], data["result"], data.get("code")
    recorded = data.get("usage")
    usage = sum_usage(recorded or (estimate_usage(data, scenario) if scenario else {"prices": PRICES, "events": []}), not recorded)

    # What the caller had been told by each turn. None for calls from before this was kept.
    turns, opened = [], [] if data.get("context") else None
    for t in raw:
        if opened is not None:
            opened = [*opened, *(t.get("told") or {})]
        mine = [e for e in (recorded or {}).get("events", []) if e.get("turn") == t["turn"]]
        turns.append({"turn": t["turn"], "language": t.get("language"), "fallback": t.get("fallback"), "heard": t["heard"], "mood_change": t["mood_change"], "meter": t["meter"], "offer": t["offer"],
                      "agreed": t["agreed"], "failed": t["failed"], "delay": t["reply_delay_s"], "felt": t.get("felt_delay_s"), "stages": t.get("stages_s"),
                      "at": t["audio_at_s"], "reply_at": t.get("reply_at_s"),
                      # what the model heard the player ask for or accept, and the judge's two opinions (calls from 25 December 2026 on)
                      "means": t.get("means"), "corrects": t.get("corrects"), "misread": t.get("misread"), "invented": t.get("invented"), "asked": t.get("player_asked"), "accepts": t.get("player_accepts"), "judge": t.get("judge"), "took": t.get("took"), "moved": t.get("moved"), "reported": t.get("reported"), "push": t.get("push"), "tone": t.get("tone"), "told": t.get("told"), "opened": opened,
                      "tokens": sum(e.get("input", 0) + e.get("output", 0) for e in mine),
                      "cost": sum(cost(e, recorded["prices"]) for e in mine),
                      "lines": [{"who": l["who"], "name": names.get(l["who"], l["who"]), "say": l["say"]} for l in t["lines"]]})

    # Older files do not say how an unfinished call ended or how long it was.
    ending = data.get("ended") or (result["reason"] if result else None)
    seconds = data.get("duration_s") or (result["elapsed"] if result else None)
    delays = [t["delay"] for t in turns if t["delay"]]
    rated = result and ending not in ("harm", "unverified", "startup_failed")
    outcome = "unrated" if result and not rated else "practice" if result and result.get("practice") else (
        "won" if result["won"] else "lost") if result else "unfinished"
    return {
        "id": id, "tester": row["tester_name"] if row else data.get("tester"), "code": code, "logged": row and row["started_at"],
        "key_id": data.get("key_id"), "public": data.get("public_link", False), "words_kept": data.get("words_kept", True),
        "scenario": data["scenario"], "title": scenario.get("title", data["scenario"]),
        "caller": " and ".join(names.values()), "kind": scenario.get("kind"), "unit": scenario.get("unit"),
        "goal": scenario.get("goal"), "meter_name": scenario.get("meter", "Patience"), "started": data["started"],
        "outcome": outcome,
        "verified_session": bool(row and row.get("verified") and data.get("complete") and not data.get("public_link")
                                 and not (result or {}).get("practice") and ending not in ("harm", "unverified")),
        "ending": (scenario.get("kind") == "refuse" and result and SCAM_ENDINGS.get(ending)) or ENDINGS.get(ending, "No result saved"),
        "score": result["score"] if rated else None,
        "verdict": result.get("verdict") if result else None,
        "seconds": seconds if seconds is not None else (audio_length(audio) if audio else 0) or 0, "seconds_estimated": seconds is None,
        "turns": turns, "meter_start": turns[0]["meter"] if turns else None, "meter_end": turns[-1]["meter"] if turns else None,
        "delay": mean(delays) if delays else None, "usage": usage,
        "issues": find_issues(turns, scenario, usage, ending or (None if result else "left"), bool(result)),
        "debrief": data["debrief"], "carry": data["carry"], "audio": has_audio, "context": bool(data.get("context")),
    }

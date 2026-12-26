"""What the model is told, and when.

Two models take part in every turn (game.py). The referee knows the whole level, scores the player's message and never
speaks. The character speaks, and is told as little as possible: whatever is in its request comes back out of its mouth.

  the character    who they are, who they are talking to, how to talk, what was said, and how the last score left them
  the referee      the player's goal, what moves the character and what does not, how to score, what was said
  never sent back  the referee's instructions and reasons: the character gets only patience, a number and a decision

Every part that is sent is kept (Trace), and the dashboard shows them turn by turn.
"""
import copy
import hashlib
import json
import random
import re
import threading
import time

import gender

FREE_TALK = 5             # messages before the caller wants to know why the player called. Until then small talk costs nothing
EXTRA_TURNS = 3           # small talk before the matter is raised does not use up the call, up to this many turns

def tag(scenario, c):
    """What the model calls a character. Our own ids say too much: "crush" would tell Arya why you called."""
    return c["id"] if len(scenario["cast"]) > 1 else c["name"]


def settle(scenario, player="n", them=None, seed=0):
    """This call's copy of a scenario: who the either-or characters are, which voice they have, and which opening they say."""
    s = copy.deepcopy(scenario)
    for c in s["cast"]:
        if "either" in c:
            c["gender"] = them if them in c["either"] else "f"
            c["voice"] = c["either"][c["gender"]]
    said = random.Random(f"{seed} opening").choice(s["openings"]) if s.get("openings") else s["opening"]
    of = {c["id"]: c.get("gender", "f") for c in s["cast"]}
    s["opening"] = [{"who": line["who"], "say": gender.fill(line["say"], player, of.get(line["who"], "f"))} for line in said]
    return s


def found(pattern, text):
    match = pattern and re.search(pattern, text, re.I)
    return match.group(0) if match else ""


def leaks(scenario, opened, line, said):
    """A word in the caller's line for something the player has not told them, or "". `said`: everything the player has said."""
    for pattern in [lock.get("leak") for lock in scenario.get("locks", []) if lock["id"] not in opened] + [scenario.get("hide")]:
        if pattern and not found(pattern, said) and found(pattern, line):      # once they have said it, in any words, the caller may too
            return found(pattern, line)
    return ""


def character(scenario, player):
    """The parts about the caller that hold for the whole call."""
    cast, several, english = scenario["cast"], len(scenario["cast"]) > 1, scenario.get("lang", "hi-IN") == "en-IN"
    names = " and ".join(c["name"] for c in cast)
    speak = "" if english else "\n" + " ".join(gender.SPEAKS_AS[c["gender"]].format(name=c["name"]) for c in cast if c.get("gender") in ("f", "m"))
    who = f"You are {names}, on a phone call." + (f" You speak for each of them. {scenario.get('second') or 'The one they are talking to answers. If you give a second line, it is the other one, with a thought of their own.'}" if several else "")
    return [("Who they are", f"{who}\n{scenario['knows']}{speak}"), ("Who they are talking to", f"On the phone with you: {scenario['seen']}. {gender.SPOKEN_TO[player]}")]


class Trace:
    """Every request of a call, exactly as it was sent, for the dashboard. The same text is kept once."""

    def __init__(self):
        self.texts, self.requests, self.lock = {}, [], threading.Lock()

    def _keep(self, text):
        key = hashlib.sha1(text.encode()).hexdigest()[:10]
        self.texts[key] = text
        return key

    def add(self, purpose, model, parts, why="", settings=None, turn=None):
        """parts: [(role, label, text)]. Returns the entry, which `done` completes with the answer and its usage event."""
        with self.lock:
            entry = {"purpose": purpose, "model": model, "why": why, "settings": settings or {}, "at": time.time(),
                     "parts": [[role, label, self._keep(text)] for role, label, text in parts], "turn": turn, "event": None, "reply": None, "ms": None}
            self.requests.append(entry)
        return entry

    def done(self, entry, reply, event=None, error=None):
        with self.lock:
            entry.update(reply=self._keep(reply) if reply is not None else None, ms=round((time.time() - entry["at"]) * 1000), error=error, event=event)

    def saved(self):
        with self.lock:
            out = []
            for r in self.requests:
                event = r["event"] or {}
                out.append({**{k: r[k] for k in ("purpose", "model", "why", "settings", "parts", "reply", "ms") if r[k] not in (None, "", {})},
                            **({"error": r["error"]} if r.get("error") else {}), "turn": r["turn"], "used": bool(event.get("used")),
                            "input": event.get("input"), "cached": event.get("cached"), "output": event.get("output")})
            return {"texts": dict(self.texts), "requests": out}


def messages(parts):
    """The parts as the model gets them: parts that follow each other in the same role are one message."""
    out = []
    for role, _, text in parts:
        if out and out[-1]["role"] == role and role != "assistant":
            out[-1]["content"] += "\n\n" + text
        else:
            out.append({"role": role, "content": text})
    return out


def spoken_lines(lines, tags):
    """A caller's turn as it is remembered: the words, and nothing about the score."""
    return json.dumps({"lines": [{"who": tags[l["who"]], "say": l["say"]} for l in lines]}, ensure_ascii=False)

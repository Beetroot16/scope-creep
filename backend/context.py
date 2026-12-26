"""What the model is told, and when.

The model that plays the caller only knows what is in the request. So a request is built from labelled parts, each part
is something the caller would know at that moment, and the call keeps a copy of every part that was sent (Trace). The
dashboard shows them turn by turn.

  always           who they are, their day, how they speak
  once it is said  a lock's views (scenarios.py): a trip, a coffee, the news. Until then the caller does not have them
  this turn only   the state note, the shape of the line, the language. Never kept, so old ones do not pile up
  never            the goal, the target, "you" (the player's side of the story): these stay in the game
"""
import copy
import hashlib
import json
import random
import re
import threading
import time

import gender
import people

FREE_TALK = 5             # messages before the caller wants to know why the player called. Until then small talk costs nothing
EXTRA_TURNS = 3           # small talk before the matter is raised does not use up the call, up to this many turns

FRAME = "You are one side of a phone call, played by voice. You are a person with your own day, not an assistant and not a narrator. Stay that person. Never mention a game, a role, rules, AI, or anything in square brackets."

ONLY_KNOW = """You know what is written here and what has been said on this call. Nothing else.
- If they have not said it, you do not know it. Do not guess it out loud, hint at it, or act as if it was mentioned.
- Never bring up a plan, a place, a person or a problem as if they had told you, when they have not.
- If they say "I never said that", look back at what they really said. If they are right, admit it in your own way and move on. Never insist.
- If they correct you, their version is the true one. Say you got it wrong ("अच्छा, दो महीने बाद!"), drop the old complaint for good, and go on from what they really said. Never scold them for your own mistake."""

ALIVE = """How a real person talks on the phone:
- Understand first, then answer. Take their words the ordinary way: "अभी दो महीने हैं" means it is two months away. A wrong guess about what they meant is worse than a dull line.
- Answer the thing they just said, using a detail of it. If it surprises you, be surprised. If it is funny, let it be funny. If it makes no sense, say so.
- You do not have a plan for this call. Let what they say take it somewhere. If they change the subject or ask you something, answer that first, kindly. Changing the subject is not an offence.
- Most lines are not questions. Do not run through a list of questions, and do not end a line by telling them to answer. One thing at a time.
- Remember what they told you and use it later. Never ask again for something they answered.
- Never say the same thing twice, and do not fall back on a favourite phrase. What is written about you above is what you think, not lines to say.
- If the words you heard are garbled, say so briefly and ask what they meant. Do not invent a meaning.
- One or two short sentences per line, under 25 words. This is spoken aloud. No emoji, lists, stage directions or quotation marks."""

DAY = "This only colours how you sound. Do not bring it up. If they ask how you are or what you are doing, one small piece of it is enough."

# The shape of the next line, so that lines do not all come out the same: one of these is drawn each turn.
SHAPES = {
    "react": "Just react to one exact thing they said. No question this time.",
    "ask": "Ask about one small detail of what they just said, the kind only someone really listening would notice.",
    "short": "Keep it very short, the way people do in the middle of a call. A statement, not a question.",
    "share": "Say something of your own that their words remind you of. A statement, not a question.",
    "tease": "Be playful about something they just said. End on the joke, not on a question.",
    "aloud": "Think out loud: start one way, then change your mind or correct yourself. Do not end on a question.",
    "feel": "Say how it makes you feel, plainly. A statement, not a question.",
}
WEIGHTS = {"play": {"react": 3, "ask": 2, "short": 2, "share": 2, "tease": 2, "aloud": 2, "feel": 1},
           "serious": {"react": 3, "ask": 2, "short": 2, "feel": 3, "aloud": 1},
           "business": {"react": 3, "ask": 2, "short": 2, "aloud": 2, "feel": 1}}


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


def manner(scenario):
    return "business" if scenario["kind"] in ("refuse", "stall") else "serious" if scenario.get("serious") or scenario.get("gentle") else "play"


def shape(scenario, seed, turn):
    """The shape for one turn. The same for every draft of that turn, and never the same twice running."""
    weights, last = WEIGHTS[manner(scenario)], None
    for n in range(1, turn + 1):
        pool = [k for k in weights if k != last]
        last = random.Random(f"{seed} shape {n}").choices(pool, [weights[k] for k in pool])[0]
    return last


def found(pattern, text):
    match = pattern and re.search(pattern, text, re.I)
    return match.group(0) if match else ""


def leaks(scenario, opened, line, said):
    """A word in the caller's line for something the player has not told them, or "". `said`: everything the player has said."""
    for pattern in [lock.get("leak") for lock in scenario.get("locks", []) if lock["id"] not in opened] + [scenario.get("hide")]:
        if pattern and not found(pattern, said) and found(pattern, line):      # once they have said it, in any words, the caller may too
            return found(pattern, line)
    return ""


def character(scenario, player, day):
    """The parts about the caller that hold for the whole call."""
    cast, several = scenario["cast"], len(scenario["cast"]) > 1
    who = ("You voice these people, all on the same call:\n" if several else "You are:\n") + "\n".join(f"- {tag(scenario, c)}: {c['name']}" if several else f"- {c['name']}" for c in cast)
    speak = "\n".join(gender.SPEAKS_AS[c["gender"]].format(name=c["name"]) for c in cast if c.get("gender") in ("f", "m")) if scenario.get("lang", "hi-IN") != "en-IN" else ""
    parts = [("Who the caller is", f"{who}\n{speak}".strip() + f"\n\n{scenario['knows']}"),
             ("Who they think they are talking to", f"On the phone with you: {scenario['seen']}.\n{gender.SPOKEN_TO[player]}" + (" Keep to one of तू, तुम or आप for the whole call: the one in your first line." if scenario.get("lang", "hi-IN") == "hi-IN" else ""))]
    if day:
        names = {c["id"]: c["name"] for c in cast}
        lines = [f"- {names[w]}: " + "; ".join(filter(None, [d.get("doing") and f"just now {d['doing']}", d.get("mood") and f"mood: {d['mood']}", d.get("mind") and f"on their mind: {d['mind']}"])) for w, d in day.items()]
        parts.append(("Their day, drawn for this call", "Your day so far:\n" + "\n".join(lines) + f"\n{DAY}"))
    return parts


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

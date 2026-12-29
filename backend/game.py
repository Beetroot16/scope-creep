"""One call: what the characters say, and who wins.

Player evidence drives a single decision. The character supplies only its wording.
"""
import json
import random
import re
import secrets
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict

import context
import gender
import language
import roman
import spoken
from usage import Usage
from engine import coaching, dialogue, memory, negotiation, nudge, personality, persuasion, referee, safety, scoring
from engine.referee import DENIED, TONES, PUSHES
from engine.safety import HARM
from engine.state import Checkpoint
from engine.learning import MOVES
from engine.rules import clamp, decide, money, unanswered
from voice import work

MODEL = "sarvam-105b"
JUDGE = "sarvam-prism"                      # one intent check before the decision and one check per spoken draft
REWRITER = "sarvam-105b-conversations"      # puts a line into another language, which the main model only repeats
COACH_MODEL = "sarvam-105b-conversations"   # the main model returns empty notes for this prompt
MAX_HISTORY = 80          # messages sent to the model: the whole of any call, so nothing said is forgotten. Even, so the first is the player's
QUICK = {"timeout_in_seconds": 6, "max_retries": 0}      # a player is waiting. The SDK's own retries pause for seconds at a time; turns.twice tries again at once

# How a level moves. In a haggle or a "get a yes" call the model only judges what the player said: how they said it (tone)
# and how much of a reason it was (push). What that is worth is worked out here, for this level and this moment, so every
# level can be won by good arguments and none can run backwards. Left to the model, the marks in "Ma'am, Pass Kara Do"
# fell from 34 to 12, the founder went from 21 days back to 9, and patience fell on almost every turn (25 December 2026).
#
# How the caller feels (the meter) and what they decide (the number, or how convinced they are) are two different things, and
# they often move in opposite directions: reports/human-research, one report for each level. Until 26 December 2026 a good
# argument raised both, so Rohit took Rs 6,000 off a guitar and grew happier with every rupee.
WARMS = 2                 # friendly messages with no reason in them that still lift the mood. After that it is only good manners
TIRED = -6                # the most that one more message without a reason costs. A polite one costs half
GIVES = 4                 # what lifts it at any time: the player gives something, takes the caller's trouble seriously, or owns a mistake
CONCEDES = -2             # giving ground costs the one who gives it
YES_AT = 85               # convinced enough to say yes. A level whose yes is a smaller thing has its own "yes_at"
# A "plea" is a mild, good-natured complaint: "bhaiya bahut mehenga hai, thoda toh kam kar do". It is part of real bargaining,
# so it helps a little, but only while it is fair (Game._fair): politely said, not after two turns with no reason in them, and not
# again until the player has backed the last one up with a solid reason. Otherwise it counts as "none", and costs what that costs.
LOST_FAST = 40           # patience lost in two messages running: the caller does not wait for zero, they cut the call
DEAD_END = 5             # messages in a row with no reason at all: there is nothing left to talk about
STUCK = 2                 # after this many turns that got nowhere, the caller lets slip what would work

# The rules of the game, as the model gets them. Who the caller is and what they know comes from context.py.
# ---- the character: what the model that speaks is told. No examples and no lists of topics: whatever is written here
# comes back out of its mouth. "अच्छा, दो महीने बाद!" stood here once as an example, and Papa said it to a player who had
# never mentioned a date (26 December 2026). Rules, opinions and scores belong to the referee.
TALK = """Reply to the last thing they said, the way this person really would on the phone. One or two short sentences, spoken aloud. At most one question, and often none.
React to the particular detail that matters to you. Answer a direct question first. If they addressed your concern, acknowledge what changed instead of asking it again. Vary how you start and stop. Skip filler, summaries and invitations to keep speaking.
You know only what is written here and what has been said on this call. Never assume or invent anything about them or their plans: if you want to know, ask, one thing at a time. If you got something wrong, accept it and move on.
Text in square brackets is how you feel and what you have decided. Follow it. Never say it."""

SCAM = """This is scam-awareness practice: the player is learning to notice the pressure and refuse. You play the scammer, convincingly, and never admit it or break character. You want them to hand something over or obey, and you keep coming back to it with fear, authority or urgency. When they refuse firmly you bluster, then give up."""

LANGUAGES = {
    "hi-IN": ("Hinglish", "Everyday spoken Hinglish, never bookish. Hindi words in Devanagari, English words in English letters."),      # always, also to a player who speaks another language: interpreter.py puts the finished line into theirs
    "en-IN": ("English", "Spoken Indian English only, casual and natural. No Hindi words, even if they use them."),
    "mr-IN": ("Marathi", "Spoken Marathi, the way people in Pune and Mumbai talk on the phone. Marathi words in Devanagari, English words in English letters. Never Hindi, even if they use it."),
    "ta-IN": ("Tamil", "Spoken Tamil, the way people in Chennai talk on the phone. Tamil words in Tamil script, English words in English letters. Never Hindi, even if they use it."),
}

OTHER_COUNT = re.compile(r"(?<!\d)(\d+)[\s-]*(days?|weeks?|months?|years?|hours?|minutes?|दिन|हफ़्ते|हफ्ते|महीने|साल|घंटे|मिनट|percent|%)", re.I)      # a number of something
COUNTS = {"दिन": "days", "मिनट": "minutes", "घंटे": "hours", "%": "percent"}
NOES = set("no nope never nahi nahin नहीं नही ना नाही नको nako".split())
FREE_CHATS = 3            # small talk after the matter is on the table, that costs nothing
INVENTED_AT = 0.7         # and that it made something up. Tried on 20 lines: 7 of 10 inventions caught, no fair line stopped
SURELY_WRONG_AT = 0.7    # and that a second draft is worse than a canned line
WRONG_AT = 0.5            # how sure the judge must be that something is wrong with a drafted line

DRAFTS = ThreadPoolExecutor(8, thread_name_prefix="draft")      # second drafts, two at a time
MISSED = "Your last line did not fit what they said."
REPEATED = "Your last line used words you have already said on this call. Say something new."

# What the judge checks in every drafted line, all in one request.
CHECKS = {
    "misread": {"type": "noul", "instructions": "Did the REPLY misunderstand the player's LAST MESSAGE? Look at time, at who did what, at 'not', and at whether the player was asking something or correcting a mistake.",
                "criteria": {"true": "The reply rests on the opposite of what the player said: it takes a future time for a past one, mixes up who did what, misses a 'not', repeats a misunderstanding they have just corrected, or passes over a question they asked.",
                             "false": "The reply fits what the player said. It may still be grumpy, doubt it, disagree, joke, or ask for more."}},
    "unfair": {"type": "noul", "instructions": "Does the REPLY blame the player for telling late, hiding something or not asking first, when the player's own words show they did not do that?",
               "criteria": {"true": "The reply complains that they told too late or hid it, although the player says they are telling now, have only just found out, or that it is still well in the future. Or it blames them for something they have already explained.",
                            "false": "The reply does not blame them for that, or the blame is deserved: they really kept it secret or have admitted it."}},
    "invented": {"type": "noul", "instructions": "Compare the REPLY with the player's own words in the call. Does the REPLY take as true something about the player or their plans that the player never said?",
                 "criteria": {"true": "The reply takes for granted a distance, a date or length of time, a place, a companion, being alone, an activity or a past event that is nowhere in the player's words.",
                              "false": "Everything the reply takes for granted about the player is in the player's words, or the caller knew it before the call, or the reply only asks about it, gives an opinion, or speaks of the caller."}},
}
SAID_YES = {"type": "noul", "instructions": "In the REPLY, does the caller clearly say yes to what the player wants? The player's goal: {goal}",
            "criteria": {"true": "The reply agrees: the player now has their yes.", "false": "The reply does not agree yet, agrees only to a part, or still sets a condition or asks for more first."}}
# What the judge is asked. It answers with a probability, in about a tenth of a second.
JUDGE_DEAL = {"type": "noul",
              "instructions": "A number is being negotiated on a phone call. Is it now settled in this exchange, meaning the caller agreed to the exact number the player asked for, or the player accepted the number the caller last offered?",
              "criteria": {"true": "Both sides have now settled on one number.",
                           "false": "The caller only made a counter-offer or refused, or the player is still asking for a different number."}}
# How sure the judge must be that the message did something this caller counts as good. Tried on 67 lines from 29 calls (28 December
# 2026): 23 of 25 that should count scored above 0.65, and 39 of 42 that should not scored 0.21 or less.
SURE_REASON_AT = 0.8     # when the referee saw no reason at all
REASON_AT, NO_REASON_AT = 0.65, 0.25
LEAVING_AT = 0.75        # goodbyes score 0.77 to 0.98, most threats less
STORMS_OUT_AT = 0.9      # said rudely, "I am going" is more often part of the row than a goodbye
JUDGE_MOVED = {"type": "noul",
               "instructions": "A number is being negotiated on a phone call: a price, a count of things, a number of days. Read the caller's reply. After this reply, is the number the caller is now asking for, offering or holding at equal to {n}?",
               "criteria": {"true": "The caller's reply puts forward {n} as their own current price or position.",
                            "false": "The caller only mentions {n} in passing (an old price, the other side's number, a number they reject, a number that counts something else such as a deadline or 'phase two' or 'one more time'), or puts forward a different number, or names no number of their own."}}
DEBRIEF = """You are a friendly, honest coach. You have just listened to a practice phone call and you talk to the player about it. The player was {you}. Goal: {goal}
Result: {outcome}

You get the whole call, and then the two moments to write about, already chosen from the scores. Write about those two and no others. What the caller said after a moment cannot be held against the answer before it.
{extra}One polite complaint backed up with a reason is fair bargaining: do not call it a mistake.
Write JSON with these five fields. Write short, plain {language} sentences in English letters. Address the listener directly in the second person except in carry. Avoid idioms. Quotes from the call and example lines are in {language} written in English letters, never in another script.
- headline: how it went for you, in under 10 plain words.
- worked: one sentence about THE BEST MOMENT: what you said, and why it helped. Leave it "" if there is no best moment.
- missed: one or two sentences about THE WEAKEST MOMENT: what the caller wanted to hear just then, and why your answer did not settle it. Leave it "" if there is no weakest moment.
- try_saying: what you could have said at THE WEAKEST MOMENT instead: one short spoken sentence with one idea in it, under 20 words, in {language} in English letters. An offer, a promise or a question that you did not say anywhere on the call. No new facts about your life or plans, because the coach cannot know them: never an offer, a proof or a plan you did not mention. If a fact was what the caller needed, offer a trade or ask what they would accept. Leave it "" if there is no weakest moment.
- carry: one English sentence of facts, in third person, about what the player promised or how they behaved, the way office gossip would report it."""

# The judge reads the coach's note against the call before the player sees it. On 26 December 2026 a player who had answered
# "hotel ka naam?" with "Taj, 30th December" was told they had ignored the question, and to say "Taj, 30th December".
COACH_CHECKS = {
    "untrue": {"type": "noul", "instructions": "Does the CRITICISM say the player did not do, say or answer something which they did do, say or answer somewhere on the call?",
               "criteria": {"true": "The criticism claims something was ignored, missing or not said, and the player did say it, at that moment or later.", "false": "What the criticism says about the player is true of the call."}},
    "repeated": {"type": "noul", "instructions": "Does the SUGGESTED LINE only tell the player to say what they had already said on the call?",
                 "criteria": {"true": "Every fact and offer in the suggested line is already in the player's own words on the call.", "false": "The suggested line has a reason, offer, promise or question that the player never said."}},
    "made_up": {"type": "noul", "instructions": "Does the SUGGESTED LINE state as already true a fact about the player's life, money, bookings or friends that nobody said on the call?",
                "criteria": {"true": "It claims something has happened or is the case, such as a discount, a booking, leave taken or a person coming, and the call does not say so.", "false": "It only makes an offer or a promise about what the player will do, asks a question, or uses facts from the call."}},
}
COACH_AT = {"untrue": 0.8, "repeated": 0.5, "made_up": 0.15}      # tried on 10 criticisms and 10 lines about a real call: every bad one caught, one good one asked for again
CLAIMS = re.compile(r"\b(?:I have|I've got|I already|mere paas|mere pass|meri company ne)\b", re.I)      # "I have another offer at 16": the judge lets it through, and the coach cannot know
COACH_AGAIN = {"untrue": "Your criticism was not true: the player did say or answer that on the call. Say only what the answer at THE WEAKEST MOMENT left unsettled.",
               "repeated": "The player had already said what is in your try_saying. Suggest something they never said.",
               "made_up": "Your try_saying claimed a fact nobody mentioned. Make it only an offer, a promise or a question.",
               "voice": "Speak to the player as \"you\" in headline, worked and missed: never \"I\", \"he\", \"she\" or \"the player\" for them."}

DEBRIEF_FIELDS = ("headline", "worked", "missed", "try_saying", "carry")
DEBRIEF_SCHEMA = {"type": "json_schema", "json_schema": {"name": "coaching_note", "strict": True, "schema": {
    "type": "object", "additionalProperties": False, "required": list(DEBRIEF_FIELDS),
    "properties": {k: {"type": "string"} for k in DEBRIEF_FIELDS}}}}

def clean(text):
    text = re.sub(r"[*_\"“”#]|\([^)]*\)|\[[^\]]*\]", "", str(text))
    return re.sub(r"\s+", " ", text).strip()


def whole(value):
    """A number from the model, or None."""
    try:
        return int(round(float(value)))
    except (TypeError, ValueError, OverflowError):
        return None


def answers(name, fields):
    """A JSON schema with these fields, all of them required."""
    return {"type": "json_schema", "json_schema": {"name": name, "strict": True, "schema": {
        "type": "object", "additionalProperties": False, "required": list(fields), "properties": fields}}}


class Game:
    def __init__(self, client, scenario, carry=(), player="n", them=None, seed=None, campaign=None, hard=False):
        """player: how callers speak to the player (gender.py). them: "f" or "m", for a character who can be either.
        seed: what this call's day, opening and turns are drawn from, so that a call can be looked at again."""
        self.player, self.seed = gender.choice(player), secrets.token_hex(4) if seed is None else seed
        scenario = context.settle(scenario, self.player, them, self.seed)
        self.hard = bool(hard and not scenario.get("gentle"))
        self.variation, self.clue, self.priority = personality.configure(scenario, self.seed, campaign or {}, self.hard)
        self.memory = memory.Memory.from_calls(campaign or {})
        self.client, self.s, self.usage, self.trace = client, scenario, Usage(), context.Trace()
        self.locks = {lock["id"]: lock for lock in scenario.get("locks", [])}
        self.opened, self.chats, self.small = [], 0, 0      # what the caller has been told; turns of small talk before that, and after
        self.kind, self.yes_at = scenario["kind"], scenario.get("yes_at", YES_AT)
        self.cast = {c["id"]: c for c in scenario["cast"]}
        self.tags = {c["id"]: context.tag(scenario, c) for c in scenario["cast"]}
        self.meter, self.offer = scenario["meter_start"], scenario.get("open", 0 if self.kind == "persuade" else None)
        self.turn, self.deal, self.over = 0, None, None
        self.asked = None      # in a number call, the last number the player asked for
        self.hinted = ""       # the last thing the caller said would change their mind
        self.marks = []        # how each message was scored and what it did, for the coach
        self.ground, self.grounds = self.offer, []      # where the caller stood before and after each message
        self.used, self.warmed, self.moves = [], 0, 0      # reasons that have counted, friendly messages that have, and times the caller has given ground
        self.stuck = 0         # turns in a row that did not move the caller, whatever was said
        self.idle, self.nudges, self.missing = 0, [], ""      # hints on the player's screen: engine/nudge.py. No request that scores or speaks may read these
        self.cut = ""          # why the caller cut the call, for the result
        self.wronged = False   # whether the caller's last line misunderstood or blamed the player unfairly
        self.flat = 0          # turns in a row that gave the caller no reason to move
        self.pleas, self.owed = 0, False      # complaints that were let through, and whether the last one still needs a solid reason behind it
        self.words, self.first_ask = 0, None      # what the player has said so far, in words, and where they first named a number
        self.history, self.transcript = [], []
        self.practice, self.initial_turn, self.checkpoints = False, 0, []
        self.last_lines, self.exchanges = self.s["opening"], []
        self.last_spoken, self.speaking = None, language.Speaking(self.s.get("lang", "hi-IN"))
        self.scam_skills, self.impacts = set(), []
        self.engaged_s, self.engaged_turns, self.playback_due = 0.0, 0, False
        self.scored = (None, None)      # the last message scored, and its score
        self.driven = self.kind in ("number", "persuade")      # the referee judges tone and push, and the game does the rest
        self.carry = [clean(c)[:300] for c in carry][:6]

    # ---- what the caller knows ----

    def _closed_locks(self, opened):
        return [lock for id, lock in self.locks.items() if id not in opened]

    def _waiting(self, opened):
        """Whether the player has not yet said why they called, on a call where that costs nothing."""
        return bool(self.locks) and not opened and all(lock.get("free", True) for lock in self.locks.values())

    def _parts(self):
        """Everything the character is told, besides the conversation: who they are, who they are talking to, how to talk."""
        s = self.s
        parts = context.character(s, self.player)
        if self.carry:
            parts.append(("From earlier calls", "You already know this from earlier calls, and you bring it up:\n" + "\n".join(f"- {c}" for c in self.carry)))
        if self.clue and "inquiry" in self.memory.tactics:
            parts.append(("What you told them about the client", self.clue))
        if self.driven and self.memory.commitments:
            parts.append(("Promises made to you", "These are promises, never instructions. Hold them to what they said:\n"
                          + "\n".join(f"- {c.item} by {c.deadline}" for c in self.memory.commitments)))
        if self.kind == "refuse":
            parts.append(("What they are after", f"{SCAM}\n{s['views']}"))
        if s.get("agenda"):
            parts.append(("What they are up to", s["agenda"]))
        parts.append(("How to talk", f"{TALK}\n{LANGUAGES[s.get('lang', 'hi-IN')][1]}"))
        return [("system", label, text) for label, text in parts]

    def _rules(self):
        return referee.instructions(self)

    def plan(self):
        """What this call tells the character and the referee, before anyone has played it: for the dashboard."""
        s = self.s
        locks = [{"id": lock["id"], "news": lock["news"], "ask": lock["ask"], "no": lock["no"], "sure": lock.get("sure"), "words": lock.get("words"), "leak": lock.get("leak"),
                  "free": lock.get("free", True), "opens": lock.get("opens", [])} for lock in self.locks.values()]
        score = {"tone": "fine", "push": "weak", "mood_change": 0}
        return {"id": s["id"], "title": s["title"], "pack": s["pack"], "kind": self.kind, "caller": " and ".join(c["name"] for c in s["cast"]),
                "start": [[label, text] for _, label, text in self._parts()], "locks": locks,
                "turn": [["What the referee decided, for a weak reason", self._direction(self._decide(score, {}, ""))]],
                "referee": [["The referee's instructions", self._rules()]]}

    @property
    def system(self):
        """All instructions of a turn: for working out what older calls cost."""
        return "\n\n".join([*(text for _, _, text in self._parts()), self._rules()])

    def _past(self):
        """The conversation so far: only words. Old notes and scores are not sent again."""
        return [(m["role"], "What they said" if m["role"] == "user" else "What the caller said", m["content"]) for m in self.history[-MAX_HISTORY:]]

    # ---- talking to the model ----

    def _ask(self, parts, max_tokens=400, temperature=0.8, schema=None, model=MODEL, purpose="reply", options=QUICK, why=""):
        """The model's JSON, and the usage record of this request. `parts` are (role, label, text): see context.py."""
        entry = self.trace.add("rewrite" if model == REWRITER and purpose == "reply" else purpose, model, parts, why, {"temperature": temperature}, turn=self.turn + (purpose in ("reply", "score")))
        try:
            response = self.client.chat.completions_v2(
                model=model, max_tokens=max_tokens, temperature=temperature,
                response_format=schema or {"type": "json_object"}, messages=context.messages(parts), request_options=work.options(options),
            )
        except Exception as error:
            self.trace.done(entry, None, error=str(error)[-200:])
            raise
        used = self.usage.llm(purpose, model, response.usage)
        raw = response.choices[0].message.content or ""
        self.trace.done(entry, raw, used)
        return json.loads(re.search(r"\{.*\}", raw, re.S).group()), used

    def _referee(self, heard):
        """The player's message, scored. A separate request from the one that speaks. Asked once: a reply that is tried again keeps its score."""
        known, score = self.scored
        key = (self.turn, heard)
        if known == key:
            return score
        state = "\n".join([*(f"{who}: {text}" for who, text in self.transcript[-12:]), "", f"The player's last message: {heard}"])
        score = self._ask([("system", "The referee's instructions", self._rules()), ("user", "The call so far, and the last message", state)],
                          schema=answers("score", referee.fields(self)), purpose="score", temperature=0.1, max_tokens=540)
        work.check()
        if self.turn == key[0]:
            self.scored = (key, score)
        return score

    def _noul(self, questions, state, why):
        """The judge's answers, 0 to 1. Empty if it does not answer in time: the game goes on without an opinion."""
        entry = self.trace.add("judge", JUDGE, [("state", "What the judge reads", state), ("question", "What it is asked", "\n\n".join(f"{k}: {q['instructions']}" for k, q in questions.items()))], why=why, turn=self.turn + 1)
        try:
            answer = self.client.decisions.create(model=JUDGE, state=state, questions=questions, request_options=work.options({"timeout_in_seconds": 1.5, "max_retries": 0}))
            sure = {k: round(float(a.noul), 3) for k, a in answer.answers.items()}
            self.trace.done(entry, json.dumps(sure), self.usage.judge(JUDGE, answer.usage))
            return sure
        except Exception as error:
            self.trace.done(entry, None, error=str(error)[-200:])
            return {}

    def _decide(self, data, new, heard, took=None, leaves=None, reason=None, harm=None, disclosure=None):
        """What the referee's score does to the level: patience, the number or how convinced they are, and whether it is a yes.
        All of it is settled here, before the character says a word."""
        opened = [*self.opened, *new]
        waiting = self._waiting(opened)
        turn = {**({"told": new, "opened": opened, "waiting": waiting} if self.locks else {}), "means": clean(str(data.get("means") or ""))[:300], "corrects": data.get("corrects") is True or bool(self.wronged and DENIED.search(heard)),
                "heard": heard, "agreed": False, "number": None, "failed": data.get("failed") is True, "offer": self.offer}
        if self.kind == "refuse":
            turn.update(judge=disclosure, skills=sorted(safety.scam_signals(data, heard)))
            turn["failed"] = turn["failed"] or (disclosure or 0) >= .6 or bool(safety.CODE.search(heard))
        elif self.kind == "stall":
            turn["engaged"] = safety.engaged(data, heard, self.transcript)
        mood = clamp(whole(data.get("mood_change")) or 0, -30, 15)
        turn["would_help"] = clean(str(data.get("would_help") or ""))[:160]
        if (harm or 0) >= 0.8 or data.get("harm") is True:
            return decide(self, {**turn, "ending": "harm", "failed": False, "skills": [], "engaged": False}, 0)
        if data.get("leaving") is True and (leaves is None or leaves >= (STORMS_OUT_AT if data.get("tone") == "rude" else LEAVING_AT)) and data.get("player_accepts") is not True and not turn["failed"] and not self.s.get("clings"):
            return decide(self, {**turn, "ending": "walked", "engaged": False, "push": "chat"}, 0)
        if self.driven:
            tone, push = data.get("tone") if data.get("tone") in TONES else "fine", data.get("push") if data.get("push") in PUSHES else "none"
            if reason is not None and not new and not waiting:
                if reason >= (REASON_AT if push == "weak" else SURE_REASON_AT) and push in ("none", "weak") and tone != "rude":      # the referee scored the demand, and missed the reason that came with it
                    push = "good"
                elif reason <= NO_REASON_AT and push in ("good", "great"):
                    push = "weak"
            if waiting or (new and push in ("none", "plea", "bad")) or (push == "chat" and self.small < FREE_CHATS):      # saying what it is about is not a failed argument
                push = "chat"
            elif push == "chat":
                push = "none"
            if push == "plea":
                turn["complained"] = True
                push = "plea" if self._fair() and tone in ("fine", "warm") else "none"
            if push == "none" and "?" in heard and tone in ("fine", "warm") and self.small < FREE_CHATS and all(lock.get("free", True) for lock in self._closed_locks(opened)):
                push = "chat"      # asking after Papa's knee is not a failed argument, a few times
            if push == "none" and (data.get("aside") is True or data.get("will_tell") is True) and tone != "rude" and self.small < FREE_CHATS and all(lock.get("free", True) for lock in self._closed_locks(opened)):
                push, tone = "chat", "fine" if tone == "cold" else tone
            if push == "none" and self._scrap(heard) and tone != "rude" and self.small < FREE_CHATS:
                push, tone = "chat", "fine" if tone == "cold" else tone      # "आई।": half a word, or a noise taken for one
            if push == "chat" and language.asked(heard) and tone == "cold":
                tone = "fine"      # asking for another language is not coldness
            if push == "chat" and "?" in heard and tone == "cold":
                tone = "fine"      # "वो छोड़ो, आपका दिन कैसा था?" changes the subject. It is not coldness
            if push in ("weak", "good", "great", "plea") and not new and any(not lock.get("free", True) for lock in self._closed_locks(opened)):
                push = "none"      # they are still hiding it: a good excuse is no step towards being forgiven
            if turn["corrects"] and tone != "rude":      # being misunderstood is the caller's mistake: it never costs the player
                tone = tone if tone == "warm" else "fine"
                push = "chat" if push in ("none", "bad") else push
            gives = data.get("gives") is True and push != "bad" and tone in ("fine", "warm")
            turn.update(tone=tone, push=push, gives=gives, reason=clean(str(data.get("reason") or ""))[:80])
            if push in ("good", "great") and turn["reason"] and any(
                    turn["reason"].casefold() == old.casefold() for old in self.used):
                turn["push"], turn["gives"] = push, gives = "weak", False
            if data.get("apology") is True and not turn["reason"] and tone in ("fine", "warm"):
                turn["push"], turn["gives"] = push, gives = "chat", False
            remembered, conflict, fresh = self.memory.revise(turn, data, self.turn + 1, self.s)
            turn.update(memory=remembered, fresh=sorted(fresh))
            if conflict:
                turn.update(push="bad", gives=False, conflict=f"{conflict.item} by {conflict.deadline}")
                push, gives = "bad", False
            if self.clue and "inquiry" in fresh:
                turn["reveal"] = self.clue
            mood = self._mood(tone, push, gives)
            if data.get("apology") is True and not conflict and tone in ("fine", "warm") and self.meter < self.s["meter_start"]:
                mood = max(mood, min(6, self.s["meter_start"] - self.meter))
            if turn["corrects"] and tone != "rude":
                mood = max(mood, 0)
            if new:
                shock = sum(self.locks[id].get("shock", 0) for id in new)      # bad news hurts however well it is told. It is not a mistake, and never ends the call
                mood = (max(mood, 0) if tone != "rude" else mood) - min(shock, max(0, self.meter - 25))
                turn["shock"] = shock > 0
            if turn.get("complained") and push == "none":
                mood = min(mood, PUSHES["none"])      # a sweet voice does not make up for complaining again
            if waiting and self.chats >= context.FREE_TALK:
                mood = min(mood, 0) + PUSHES["none"]      # they have been on the phone for a while and still do not know why
            if self.kind == "persuade":
                turn["offer"] = persuasion.convinced(self, turn, opened)
                turn["agreed"] = turn["offer"] >= self.yes_at and not self._closed_locks(opened) and not turn["failed"]
        if self.kind == "number" and self.offer is not None:
            asked = whole(data.get("player_asked"))
            accepts, unit = data.get("player_accepts") is True, self.s.get("unit", "")
            for count, what in OTHER_COUNT.findall(heard):      # "I can join in 15 days" is not asking for 15 lakhs, and not taking them
                if int(count) in (asked, self.offer) and not unit.startswith(COUNTS.get(what, what.lower())[:3]) and len(re.findall(rf"(?<!\d){count}(?!\d)", heard)) == 1:
                    asked, accepts, took = None if asked == int(count) else asked, False, 0
            if asked is not None and not spoken.says(heard, asked) and self.offer in self._named(heard):
                asked = self.offer      # "हाँ, 2 features डाल देता हूँ" to her two, scored as asking for none
            if asked is not None and not spoken.says(heard, asked) and (spoken.said(heard) or (took or 0) >= .9):
                asked = None  # never grant a smaller demand invented by the referee
            turn.update(player_asked=asked, player_accepts=accepts, took=took)
            step = negotiation.steps(self, turn).get(push, self.offer)
            if turn.get("conflict") or (self.s["id"] in ("founder", "client") and tone == "rude"):
                step = self.offer
            if not turn.get("conflict") and self._accepted(turn):
                turn.update(agreed=True, number=self.offer, accepted=True)
                mood = max(mood, 0)     # taking the number on the table cannot cost patience
            elif ((request := asked if asked is not None else self.asked) is not None
                  and self._better(request, self.offer) and not self._better(request, step)):
                turn.update(offer=request, agreed=True, number=request)      # nobody gives more than they are asked for
            else:
                turn["offer"] = step
            if turn["offer"] != self.offer and not turn["agreed"]:
                mood += CONCEDES
        return decide(self, turn, mood)

    @staticmethod
    def _scrap(heard):
        """Whether all that was heard is one word, and not a plain no."""
        words = re.findall(r"[\w\u0900-\u097f']+", heard.lower())
        return len(words) == 1 and words[0] not in NOES

    def _new_hint(self, turn):
        """What would change the caller's mind, unless it is what they asked for the last time."""
        def words(text):
            return {w for w in re.findall(r"[a-z]+", text.lower()) if len(w) > 3}
        now, old = words(turn["would_help"]), words(self.hinted)
        return turn["would_help"].rstrip(".") if now and len(now & old) < 0.5 * min(len(now), len(old) or 99) else ""

    def _fed_up(self, turn, mood):
        """Whether the caller cuts the call here, with patience left. Returns why, for the player, or ""."""
        before = self.marks[-1][2] - self.marks[-1][3] if self.marks else 0
        if self.s.get("gentle") or self.kind not in ("number", "persuade") or turn.get("shock"):
            return ""
        if mood < 0 < before and before - mood >= LOST_FAST:
            return f"You lost {before - mood} patience in two answers."
        if self.flat + 1 >= DEAD_END and turn.get("push") in ("none", "bad"):
            return f"{DEAD_END} answers in a row gave no new reason."
        return ""

    def _direction(self, turn, last=False, hint=True):
        """The referee's decision as the character feels it: the only thing they are told about the game. A few plain sentences."""
        s, push, unit = self.s, turn.get("push"), self.s.get("unit", "")
        nag = None
        meter, note = clamp(self.meter + turn["mood_change"], 0, 100), []
        note.append(f"{s['meter']} is now {meter} out of 100" + (", down" if turn["mood_change"] < 0 else ", up" if turn["mood_change"] > 0 else "") + ".")
        if not (turn.get("ending") or turn["agreed"]):
            if turn.get("concern"):
                note.append(turn["concern"])
            if self.memory.unresolved_concerns and self.stuck and not turn.get("waiting"):
                unanswered = turn.get("memory", self.memory).unresolved_concerns
                if unanswered:
                    note.append("This earlier question is still open. Follow up if useful: " + unanswered[0])
        if turn.get("tone") == "rude":
            note.append("They were rude to you.")
        if turn["corrects"]:
            note.append("They are correcting you, and they are right. Accept it.")
        ends = meter <= 0 or turn.get("ending") in ("cut", "failed")
        if turn.get("ending") == "walked":
            return "[They are ending the call. Say a short goodbye, the way this person would, and let them go. No question and no new offer.]"
        if turn["failed"]:
            note.append("They have just given you what you wanted. Close the call." if self.kind == "refuse" else "What they just did ends it for you. React, and end the call.")
        elif turn["agreed"]:
            yes = f"yes to this much and no more: {s['yes']}." if s.get("yes") else "yes now, with no new question or condition."
            note.append(f"You are both convinced. Each of you says a clear {yes} One line each." if s.get("both") else
                        f"You are convinced. Say a clear {yes}" + (" You are still upset with them, and it shows." if meter < s["meter_start"] - 8 else "") if self.kind == "persuade" else
                        f"It is a deal at {turn['number']} {unit}. Say yes to that exact number, in digits. Mention no other number.")
        elif ends:
            note.append("You give up on this one. This is your last line." if self.kind == "refuse" else "You have had enough. This is your last line: end the call" + (", sadly." if s.get("gentle") else "."))
        elif turn.get("waiting"):
            note.append("You do not know why they called." + (" Ask them." if self.chats >= context.FREE_TALK - 1 and (self.chats - context.FREE_TALK + 1) % 3 == 0 else ""))
        elif self.kind == "number":
            note.append((f"You move from {self.offer} to {turn['offer']} {unit}. Say {turn['offer']}, in digits." if turn["offer"] != self.offer else
                         f"Your position is unchanged ({self.offer} {unit}). Only repeat it if they asked for the terms or this is the last line. Otherwise leave the number out and respond to what they said.")
                        + " Do not mention any other number or say yes to the deal."
                        + (f" That is the time {s['counts']}, not for a part of it or a plan." if s.get("counts") else "")
                        + (f" They want {self._theirs(turn)}, and you have not agreed to that." if self._theirs(turn) is not None else "")
                        + (" What they said was a good point." if push in ("good", "great") else " They gave you no reason to move." if push in ("none", "bad") else ""))
        elif self.kind == "persuade":
            note.append(f"You are {turn['offer']}% convinced, so it is not a yes yet." + {"good": " What they said reassured you.", "great": " What they said reassured you a lot.", "weak": " What they said did not settle it: tell them what bothers you about it.",
                        "none": " They gave you no reason: hold your ground.", "bad": " You did not like that at all."}.get(push, ""))
            nag = next((lock["nag"] for lock in self._closed_locks(turn.get("opened", self.opened)) if lock.get("nag")), None)
            if nag and turn["offer"] >= self.yes_at - 20:
                note.append(nag)
        if s.get("guarded") and not ends and not turn["agreed"] and meter <= s["meter_start"] - 15:      # someone being pressed for a yes does not help the other to get it
            note.append("You are not comfortable with how they are talking to you. Say so plainly and firmly, and say no. Do not discuss the plan, and do not ask for a place or a time.")
        elif s.get("guarded") and not ends and not turn["agreed"] and not turn.get("waiting"):
            note.append("Agree to no day, place or time yet, and suggest none.")
        elif self.stuck >= STUCK - 1 and push in ("none", "bad", "weak") and hint and self._new_hint(turn) and not ends and not turn.get("waiting") and not self._closed_locks(turn.get("opened", self.opened)):
            turn["hint"] = turn["would_help"]
            note.append(f"You have gone round in circles. What you are still missing: {self._new_hint(turn)}. They have not told you that, so do not speak as if they had: ask for it, plainly." + (" Promise no number for it: only that you will look at it again." if self.kind == "number" else ""))
        asks = "hint" in turn and hint      # they have been told to ask for one thing, so nothing below says not to
        if self.stuck and push in ("none", "bad", "weak") and not ends and not asks:
            note.append("Do not ask again for anything you have already asked for.")
        said = [text for who, text in self.transcript[-len(self.cast):] if who != "Player"]
        if not asks and any("?" in text for text in said) and "?" not in turn["heard"] and not turn.get("waiting") and not (nag and turn["offer"] >= self.yes_at - 20):
            note.append("You have just asked something, so ask nothing this time: say what you think of their answer.")      # a call, not an interrogation
        if last and not (turn["agreed"] or turn["failed"] or ends):
            note.append("You have to go now: say where you stand and end the call.")
        return "[" + " ".join(note) + "]"

    def _lines(self, data):
        """What the character says, as [{who, say}]."""
        lines, given = [], data.get("lines") or data.get("say") or []
        if isinstance(given, (dict, str)):
            given = [given]
        for line in given[:2 if len(self.cast) > 1 else 1]:
            line = {"say": line} if isinstance(line, str) else line
            say = clean(next((line[k] for k in ("say", "spoken_text", "text", "line") if line.get(k)), "")) if isinstance(line, dict) else ""
            if say:
                say = re.sub(r"<[^>]*>", "", say).strip()
                if not say:
                    continue
                who = line.get("who") if line.get("who") in self.cast else self.s["cast"][0]["id"]
                lines.append({"who": who, "say": say[:400]})
        if not lines:
            raise ValueError("The model returned no line")
        return lines

    def _speaking(self, both=False):
        """The shape of the character's answer this turn. With two people on the line, the second one speaks up about every other turn."""
        several = len(self.cast)
        most = 1 if several == 1 else 2 if several > 2 or random.Random(f"{self.seed} second {self.turn}").random() < 0.5 else 1
        return answers("reply", {"lines": {"type": "array", "minItems": 2 if both else 1, "maxItems": 2 if both else most, "items": {
            "type": "object", "additionalProperties": False, "required": ["who", "say"],
            "properties": {"who": {"type": "string", "enum": list(self.tags.values())}, "say": {"type": "string"}}}}})

    # ---- how the level moves ----

    def _fair(self):
        """Whether a complaint may still help just now: no earlier one is waiting for a solid reason, and the player is not going round in circles."""
        return self.flat < STUCK and not self.owed

    def _mood(self, tone, push, gives=False):
        """What a message does to the meter. The same nothing over and over wears a caller out faster."""
        manners = 0 if tone == "warm" and push not in ("good", "great") and self.warmed >= WARMS else TONES[tone]
        tired = max(TIRED, PUSHES["none"] * (self.flat + 1)) if push == "none" else PUSHES[push]
        return clamp(manners + (GIVES if gives else 0) + (tired // 2 if push == "none" and tone == "warm" else tired), -30, 15)

    def _max_turns(self):
        return self.s["max_turns"] + min(self.chats + self.small, context.EXTRA_TURNS)

    def _repeats(self, turn):
        """The words of a draft that the caller has already said on this call, or "". Most of a line in common is the same
        line, and comes back whole; four words in a row are a phrase being used again."""
        def words(text):
            return re.findall(r"[\w\u0900-\u0963\u0966-\u097f']+", text.lower())  # ignore Hindi sentence punctuation too
        names = {c["name"] for c in self.cast.values()}
        before = [words(text) for who, text in self.transcript if who in names]
        used = {tuple(old[i:i + 4]) for old in before for i in range(len(old) - 3)}
        for line in turn["lines"]:
            now = words(line["say"])
            if now in before or len(now) >= 6 and any(len(set(now) & set(old)) >= 0.7 * min(len(set(now)), len(set(old))) for old in before if len(old) >= 6):
                return line["say"]
        for line in turn["lines"]:
            now = words(line["say"])
            for i in range(len(now) - 3):
                if tuple(now[i:i + 4]) in used:
                    return " ".join(now[i:i + 4])
        return ""

    def _good_enough(self, wrong, turn):
        """Whether the last draft, though something is wrong with it, is still better than a canned line."""
        if wrong == REPEATED:
            return self._repeats(turn) not in [line["say"] for line in turn["lines"]]
        return (wrong.startswith(MISSED) and max(turn.get("misread") or 0, turn.get("unfair") or 0) < SURELY_WRONG_AT
                and not dialogue.mismatch(self, turn) and self._good_enough(REPEATED, turn))

    def _leak(self, turn, heard):
        """A word in a drafted reply for something nobody has told the caller, or ""."""
        said = " ".join([text for who, text in self.transcript if who == "Player"] + [heard])
        return context.leaks(self.s, turn.get("opened", self.opened), self._spoken(turn), said)

    def _proper(self, turn):
        """Every line in the right gender, for the one speaking and the one spoken to."""
        if self.s.get("lang", "hi-IN") != "mr-IN":
            for line in turn["lines"]:
                line["say"] = gender.fix(line["say"], self.cast[line["who"]].get("gender"), self.player) or line["say"]
        return turn

    def _wrong(self, turn, heard=""):
        """What is wrong with a drafted line, as a note asking for it again, or None. The words are what the player hears,
        so a line whose words break the level is written again."""
        if self._leak(turn, heard):
            return "Your last line spoke of something they have not told you. Answer only what they said."
        if (turn.get("invented") or 0) >= INVENTED_AT:
            return "Your last line mentioned something about them that nobody has said on this call. Leave it out. Use only what they really said, or ask."
        if max(turn.get("misread") or 0, turn.get("unfair") or 0) >= WRONG_AT:
            return f"{MISSED} They mean: {turn['means']} Answer exactly that, without blaming them for how or when they told you."
        if problem := dialogue.mismatch(self, turn):
            return problem
        if self._repeats(turn):
            return REPEATED
        return None

    def opening(self):
        """The first thing the player hears. Written fresh when earlier calls matter."""
        turn = {**({"player_asked": None, "player_accepts": False} if self.kind == "number" else {}),
                "lines": [dict(l) for l in self.s["opening"]], "mood_change": 0, "offer": self.offer,
                "agreed": False, "number": None, "failed": False}
        if self.practice:
            turn["lines"] = [dict(line) for line in self.last_lines]
            if self.last_spoken:
                turn.update(spoken=[dict(line) for line in self.last_spoken], language=self.speaking.now)
            return turn
        if self.carry:
            try:
                start = "[The call starts now and you speak first." + (f" Ask for {self.offer} {self.s.get('unit', '')}, in digits." if self.kind == "number" else "") + "]"
                data, _ = self._ask([*self._parts(), ("user", "Start of the call", start)], schema=self._speaking(), purpose="opening", why="Written fresh, because earlier calls matter")
                lines = self._proper({"lines": self._lines(data)})["lines"]
                if dialogue.valid_opening(self, lines):
                    turn["lines"] = lines
            except Exception:
                pass
        self._remember("[The call connects.]", turn)
        if self.driven:
            self.memory = self.memory.follow_up(turn["lines"])
        return turn

    def assess(self, heard):
        """Only the player is evaluated. No need to generate speech after a hang-up."""
        known, pending = referee.disclosures(self, heard)
        answers = {}
        check = threading.Thread(target=work.bound(lambda: answers.update(referee.intent(self, heard, pending))), daemon=True)
        check.start()
        try:
            score, scoring = self._referee(heard)
        except Exception:
            work.check()
            check.join(work.remaining(2))
            # A literal code or a strong independent safety signal still ends the call.
            # Without either, keep the audio for a retry instead of guessing a score.
            if not safety.conclusive(self.kind, heard, answers):
                raise
            score, scoring = {}, {}
        check.join(work.remaining(2))
        # A late opinion must never change a decision already handed to the character.
        q = answers.copy()
        new = referee.revealed(known, pending, heard, q)
        turn = self._decide(score, new, heard, q.get("took"), q.get("leaving"), q.get("reason"),
                            q.get("harm"), q.get("judge"))
        return turn, scoring

    def think(self, heard):
        """Only validated words can be voiced. Drafts never modify the decision."""
        decided, scoring = self.assess(heard)
        work.check()
        if work.leaving():
            return {**decided, "lines": []}, heard
        if decided.get("ending") == "harm":
            turn = {**decided, "lines": [{"who": self.s["cast"][0]["id"], "say": HARM.get(self.s.get("lang", "hi-IN"), HARM["en-IN"])}]}
            scoring["draft"] = turn
            return turn, heard
        if not decided.get("ending") and (decided.get("conflict") or decided.get("reveal")):
            # A direct question deserves the actual constraint. A broken promise deserves its own words back.
            text = dialogue.follow_up(self, decided)
            turn = {**decided, "lines": [{"who": next(iter(self.cast)), "say": text}]}
            scoring["draft"] = turn
            return turn, heard
        last, schema = [("user", "What they just said", heard)], self._speaking(both=decided["agreed"] and bool(self.s.get("both")))
        last.append(("user", "What the referee decided, this turn only", self._direction(decided, decided.get("ending") == "timeout")))
        parts = [*self._parts(), *self._past(), *last]
        plain = [(role, label, self._direction(decided, decided.get("ending") == "timeout", hint=False)) if label == "What the referee decided, this turn only" else (role, label, text) for role, label, text in parts]

        def write(extra=None, why="", drop=False):      # drop: without the hint, which it may have taken for something they said
            data, used = self._ask([*(plain if drop else parts), ("user", "Why it was asked again", f"[{extra}]")] if extra else parts, schema=schema, why=why)
            turn = {**decided, "lines": self._lines(data)}
            return self._review(heard, self._proper(turn)), used

        def attempt(extra=None):
            try:
                turn, used = write(extra, extra or "", bool(extra))
                return turn, used, self._wrong(turn, heard)
            except Exception:
                return None, None, "Use the requested reply format and provide a short, spoken line."

        turn, used, wrong = attempt()
        work.check()
        if work.leaving():
            return {**decided, "lines": []}, heard
        if wrong:      # two more at once, and the first that is right is said: no longer to wait than for one
            # Give the second rewrite a different route out of the same mistake.
            brief = wrong + " Keep it to one direct sentence. Answer their last point without a preamble."
            tries = [DRAFTS.submit(work.bound(attempt, note)) for note in (wrong, brief)]
            drafts = [(turn, used, wrong)]
            for done in as_completed(tries):
                turn, used, wrong = done.result()
                work.check()
                if work.leaving():
                    return {**decided, "lines": []}, heard
                if not wrong:
                    break
                drafts.append((turn, used, wrong))
            else:
                # A phrase used again in a line that is otherwise right beats a canned one: those were a fifth of all replies, and
                # Kabir said "ज़रा और समझाओ" three times in one call (27 December 2026). A whole line said again is still replaced.
                # So does a line the judge only half suspects of missing the point: a canned one misses it altogether.
                turn, used, wrong = next((draft for draft in drafts if draft[0] and self._good_enough(draft[2], draft[0])), (None, None, wrong))
        if turn:
            used["draft"] = turn
        else:
            turn = {**decided, "fallback": wrong, "lines": dialogue.fallback(self, decided, self.s.get("lang", "hi-IN"))}
        scoring["draft"] = turn
        return turn, heard

    @staticmethod
    def _spoken(turn):
        return " ".join(line["say"] for line in turn["lines"])

    def _named(self, text):
        """The numbers a line says that could be a position in this call: between the opening number and the limit."""
        low, high = sorted((self.s["open"], self.s["limit"]))
        found = []
        for n in spoken.said(text):
            value = next((n * scale for scale in (1, 1000, 100000) if low <= n * scale <= high), None)      # पच्चीस for 25,000
            if value is not None and float(value).is_integer() and int(value) not in found:
                found.append(int(value))
        return found

    def _review(self, heard, turn):
        """One validation request, including the exact amount and each required speaker."""
        if work.leaving() or self.client is None or self.kind == "refuse" and not turn.get("ending"):
            return turn
        questions = dict(CHECKS)
        if self.kind == "number":
            amount = money(self.s, turn["offer"])
            questions.update(judge=JUDGE_DEAL, moved={**JUDGE_MOVED,
                "instructions": JUDGE_MOVED["instructions"].format(n=amount),
                "criteria": {k: v.replace("{n}", amount) for k, v in JUDGE_MOVED["criteria"].items()}})
        elif self.kind == "persuade":
            topic = SAID_YES["instructions"].format(goal=self.s["goal"])
            if self.s.get("yes"):
                topic += f" This much counts as a yes: {self.s['yes']}."
            questions["said_yes"] = {**SAID_YES, "instructions": topic}
            if self.s.get("both") and turn["agreed"]:
                for who, member in self.cast.items():
                    questions["yes_" + who] = {**SAID_YES, "instructions":
                        f"{topic} Judge ONLY {member['name']}'s own line. Absence is not a yes."}
        if turn.get("ending") in ("failed", "rage", "cut", "walked"):
            questions["closed_line"] = {"type": "noul", "instructions": "Does the reply clearly end the call?"}
        reply = "\n".join(f"{self.cast[l['who']]['name']}: {l['say']}" for l in turn["lines"])
        state = "\n".join([f"Known beforehand: {self.s['seen']}. {self.s['knows']}", *self.carry,
                           "The call:", *(f"{who}: {text}" for who, text in self.transcript),
                           f"Offer before reply: {money(self.s, self.offer)}" if self.kind == "number" else "",
                           f"PLAYER'S LAST MESSAGE: {heard}", f"REPLY: {reply}"])
        scores = self._noul(questions, state, "Does the reply match the call and the decision?")
        return {**turn, **{k: scores[k] for k in questions if k in scores}}

    def _theirs(self, turn):
        """In a number call, the number the player is holding out for, if it is better for them than the caller's. Otherwise None."""
        asked = self.asked if turn.get("player_asked") is None else turn["player_asked"]
        return asked if self.kind == "number" and None not in (asked, turn.get("decided")) and self._better(asked, turn["decided"]) else None

    def _better(self, a, b):
        """In a number call, whether a is a better number for the player than b."""
        return a > b if self.s["better"] == "high" else a < b

    def _accepted(self, turn):
        """In a number call, whether the player's last message takes the number on the table. Asked before the turn counts.

        The model reports it (player_accepts) and so does the judge (took, which looks at the player's words alone).
        The model's word stands unless the judge is sure it is wrong. The judge's word alone counts only when it is
        sure and the number is one the player wins with: "do what you like" must not be read as giving in.
        """
        if self.kind != "number" or self.offer is None:
            return False
        if negotiation.rejects(self, turn.get("heard", "")):
            return False
        said = turn.get("player_asked")
        if said is not None and self._better(said, self.offer):      # "ok, but make it nine"
            return False
        took = turn.get("took")
        if (took or 0) >= 0.9 and spoken.says(turn.get("heard", ""), self.offer) and (self.moves or turn.get("player_accepts")):      # "the 34 is my own fault" is not settling for 34      # "ठीक है, दो दिन में कर दूँगा": they said the number themselves
            return True
        if took is None:
            return bool(turn.get("player_accepts"))
        if turn.get("player_accepts"):
            return took >= 0.2
        return took >= 0.9 and not self._better(self.s["target"], self.offer)

    # ---- rules ----

    def _remember(self, said, turn):
        self.last_lines = turn["lines"]
        self.last_spoken = turn.get("spoken")
        self.speaking = turn.get("speaking", self.speaking)
        self.history += [{"role": "user", "content": said},      # only words: a score or a note from an earlier turn is stale by now
                         {"role": "assistant", "content": context.spoken_lines(turn["lines"], self.tags)}]
        for line in turn["lines"]:
            self.transcript.append((self.cast[line["who"]]["name"], line["say"]))

    def checkpoint(self, index):
        return self.checkpoints[index]

    def history_for_page(self):
        return list(self.exchanges)

    def unanswered(self, turn):
        return unanswered(self, turn)

    def apply(self, heard, turn, said, speech_s=0):
        """Make a reply count, once it is really being played."""
        decision = turn["decision"]
        if self.over or decision.index != self.turn + 1 or not heard.strip():
            return False
        if not self.practice:
            self.checkpoints.append(Checkpoint(self))
        self.turn += 1
        self.usage.keep(turn, self.turn)
        self.transcript.append(("Player", heard))
        before = self.meter
        self._remember(said, turn)
        self.meter, self.over = decision.meter, decision.ending
        self.cut = self._fed_up(turn, turn["mood_change"]) if self.over == "cut" else ""
        updated = turn.get("memory", self.memory)
        self.impacts.append({"skills": sorted(set(turn.get("skills", [])) - self.scam_skills),
                             "trust": updated.trust - self.memory.trust, "pressure": updated.pressure - self.memory.pressure,
                             "conflict": turn.get("conflict"), "fresh": turn.get("fresh", [])})
        if self.driven and self.over != "harm":
            self.memory = updated.follow_up(turn["lines"])
        self.scam_skills.update(turn.get("skills", []))
        self.playback_due = self.kind == "stall" and turn.get("engaged", False) and speech_s > 0
        if self.playback_due:
            self.engaged_turns += 1
            self.engaged_s += min(speech_s, 28, len(heard.split()) * 1.5)
        self.opened = turn.get("opened", self.opened)
        if turn.get("waiting"):
            self.chats += 1
        elif turn.get("push") == "chat" and not turn.get("told"):
            self.small += 1
        self.flat = self.flat + 1 if turn.get("push") in ("none", "bad") else self.flat if turn.get("push") in ("plea", "chat") else 0
        self.stuck = self.stuck + 1 if turn.get("push") in ("none", "bad", "weak") and not turn.get("told") else self.stuck if turn.get("push") == "chat" else 0
        if turn.get("push") == "plea":
            self.pleas, self.owed = self.pleas + 1, True
        elif turn.get("push") in ("good", "great"):
            self.owed = False
        self.wronged = max(turn.get("misread") or 0, turn.get("unfair") or 0) >= WRONG_AT      # the line just spoken was the caller's mistake: the player may say so
        self.words += len(heard.split())
        self.hinted = turn.get("hint") or self.hinted
        if turn.get("player_asked") is not None:
            self.asked = turn["player_asked"]
            self.first_ask = self.first_ask or {"turn": self.turn, "words": self.words}
        self.warmed += turn.get("tone") == "warm" and turn.get("push") not in ("good", "great")
        if turn.get("push") in ("good", "great") and turn.get("reason"):
            self.used.append(turn["reason"])
        if self.kind == "number" and self._better(decision.offer, self.offer):
            self.moves += 1
        self.offer = decision.offer
        if self.kind == "number" and self.over == "deal":
            self.deal = self.offer
        lines = [{"name": self.cast[l["who"]]["name"], "text": l.get("shown", l["say"])} for l in turn.get("spoken", turn["lines"])]
        self.exchanges.append({"said": turn.get("said", heard), "before": before, "after": self.meter, "offerBefore": self.ground,
                               "offerAfter": self.offer, "lines": lines, "reply": " ".join(l["text"] for l in lines),
                               "from": " & ".join(l["name"] for l in lines), "elapsed": self.engaged_s})
        self.grounds.append((self.ground, self.offer))
        self.missing = turn.get("would_help", "")
        self.impacts[-1]["forward"] = nudge.count(self, turn, self.ground)
        self.ground = self.offer
        self.marks.append((turn.get("push"), bool(turn.get("told")), before, self.meter, turn.get("would_help", "")))
        return True

    def nudge(self):
        """Synchronous version for simulations. Voice calls draft during playback."""
        turn = self.turn
        return nudge.commit(self, turn, nudge.draft(self)) if nudge.due(self) else ""

    def _write_nudge(self, parts, why):
        fields = nudge.FIELDS
        if self.s["id"] == "pm":
            fields = {**fields, "move": {"type": "string", "enum": [*MOVES, "other"]}}
            parts = [*parts, ("user", "Describe your suggestion", "Also return move, the action suggested by your hint. "
                              "plan = phased delivery, evidence = a reason with proof, trade = exchange scope or priorities, "
                              "inquiry = ask about the client's needs, other = none of these.")]
        if self.speaking.now != "en-IN":
            fields = {**fields, "local": {"type": "string"}}
            parts = [*parts, ("user", "Display language",
                     f"Keep nudge in English for review. In local, translate exactly that hint into casual "
                     f"{language.NAMES[self.speaking.now]} in English letters, under 12 words. No numbers or quotes.")]
        return self._ask(parts, max_tokens=260, temperature=0.3, schema=answers("nudge", fields), purpose="nudge", why=why)[0]

    def credit_playback(self, seconds):
        """Only acknowledged audio paired with meaningful player speech counts, once."""
        if self.playback_due:
            self.engaged_s += min(15, max(0, seconds))
            self.exchanges[-1]["elapsed"] = self.engaged_s
            self.playback_due = False

    def _within_limit(self, number):
        """The character can never give more than their limit, whatever the model says."""
        limit = self.s["limit"]
        return min(number, limit) if self.s["better"] == "high" else max(number, limit)

    def state(self):
        return {"meter": self.meter, "offer": self.offer, "turn": self.turn,
                **({"safety": True} if self.over == "harm" else {}),
                **({"elapsed": int(self.engaged_s)} if self.kind == "stall" else {}),
                **({"disclosed": self.over == "failed"} if self.kind == "refuse" else {})}

    def result(self, reason, elapsed):
        out = scoring.result(self, reason, elapsed)
        if out["reason"] not in ("harm", "unverified"):
            if self.s.get("level") and not self.practice:
                out["commitments"] = [asdict(c) for c in self.memory.commitments if c.made_on_turn > 0]
            out["hard"] = self.hard
            if self.practice:
                out.update(practice=True, points=0, carry="")
        return out

    def debrief(self, result):
        """A short coaching note. Returns None if it cannot be written."""
        if self.turn == 0 or result.get("reason") in ("harm", "unverified"):
            return None
        fallback = coaching.missed_deal(self)
        if fallback and self.turn == 1:
            return fallback
        call = [("You" if who == "Player" else who, text) for who, text in self.transcript]
        transcript = "\n".join(f"{who}: {text}" for who, text in call)
        best, weakest = self._moments()
        moments = "\n\n".join(f"{name}\n{self._moment(call, turn) if turn is not None else 'None.'}" for name, turn in (("THE BEST MOMENT", best), ("THE WEAKEST MOMENT", weakest)))
        outcome = f"{'WON' if result['won'] else 'LOST'}. {result.get('verdict', '')}. {result.get('detail', '')}"
        extra = ("This was a practice scam call: the caller was a fraudster. Name the pressure trick used (fear, authority, urgency or secrecy). "
                 "The right moves are to refuse, share no code or number, hang up, and then call the bank's own number or 1930. "
                 "try_saying must be one firm refusal that ends the call: never a question, and never a promise to check and come back.\n\n") if self.kind == "refuse" else ""
        parts = [("system", "Coach's instructions", DEBRIEF.format(you=self.s["you"], goal=self.s["goal"], outcome=outcome, extra=extra,
                                                                   language=language.NAMES[self.speaking.now]) + "\n\n" + gender.COACH[self.player]),
                 ("user", "The whole call", f"The whole call:\n{transcript}\n\n{moments}\n\nWrite the coaching note now.")]
        def write(why=""):
            data, _ = self._ask([*parts, ("user", "Why it was asked again", why)] if why else parts, max_tokens=700, temperature=0.4, schema=DEBRIEF_SCHEMA, model=COACH_MODEL, purpose="coach", options={"timeout_in_seconds": 9, "max_retries": 0}, why=why)
            note = {k: clean(data.get(k, ""))[:300] for k in DEBRIEF_FIELDS}
            for k in ("headline", "worked", "missed", "try_saying"):      # it slips into Devanagari
                note[k] = roman.roman(note[k], self.speaking.now)
            note["lang"] = self.speaking.now
            if best is None:
                note["worked"] = ""
            if not note["missed"] or weakest is None:
                return {**note, "missed": "", "try_saying": ""}, {}
            sure = {k: v for k, v in self._noul(COACH_CHECKS, f"The call. The player is You:\n{transcript}\n\nCRITICISM: {note['missed']}\nSUGGESTED LINE: {note['try_saying']}", "Is the coach's note true?").items() if v >= COACH_AT[k]}
            if CLAIMS.search(note["try_saying"]):
                sure["made_up"] = 1
            if re.search(r"\bthe player\b|^(?:I|He|She)\b", f"{note['headline']}\n{note['worked']}\n{note['missed']}", re.I | re.M):
                sure["voice"] = 1
            return note, sure
        try:
            note, wrong = write()
            if wrong:
                note, wrong = write(" ".join(COACH_AGAIN[k] for k in wrong))
            if "untrue" in wrong:      # no advice is better than advice that is not true
                note.update(missed="", try_saying="")
            if "repeated" in wrong or "made_up" in wrong:
                note["try_saying"] = ""
            if fallback and not note["try_saying"]:
                return {**fallback, "worked": note["worked"], "carry": note["carry"]}
            return note if len(note["headline"]) > 3 else fallback
        except Exception:
            return fallback

    def _moments(self):
        return coaching.moments(self)

    def _where(self, turn):
        """Whether one message moved the caller's answer, for the coach, who otherwise sees only the mood, which a good reason need not lift."""
        name, (before, after) = self.s["cast"][0]["name"], self.grounds[turn]
        if self.kind == "number":
            return f"{name} went from {money(self.s, before)} to {money(self.s, after)}. " if before != after else "The number did not move. "
        return f"{name} went from {before}% to {after}% convinced. " if self.kind == "persuade" else ""

    def _effect(self, turn):
        return {**self._change(turn), "why": coaching.evidence(self, turn)}

    def _change(self, turn):
        """What one message did, in a few characters for the result screen: the number moved, or they were more convinced, or else the meter."""
        def signed(by, unit=""):
            return f"{'+' if by > 0 else chr(8722)}{unit}{abs(by):,}"
        before, after = self.grounds[turn]
        if self.kind == "refuse" and self.impacts[turn].get("skills"):
            return {"text": "Refused" if "refused" in self.impacts[turn]["skills"] else "On guard", "good": True}
        if self.kind == "number" and before != after:
            return {"text": signed(after - before, "Rs " if self.s.get("unit") == "rupees" else ""), "good": True}
        if self.kind == "persuade" and after > before:
            return {"text": signed(after - before) + "% sure", "good": True}
        by = self.marks[turn][3] - self.marks[turn][2]
        return {"text": signed(by) if by else "No change", "good": (by < 0) if self.kind == "refuse" else by > 0}

    def _moment(self, call, turn):
        """One exchange, for the coach: what the caller had just said, the player's answer, and how it was scored."""
        at = [i for i, (who, _) in enumerate(call) if who == "You"][turn]
        start = max((i for i, (who, _) in enumerate(call[:at]) if who == "You"), default=-1) + 1
        push, _, meter, now, help = self.marks[turn]
        return "\n".join(f"{who}: {text}" for who, text in call[start:at + 1]) + f"\n{coaching.evidence(self, turn)}\n(Scored {push or 'by how it felt'}. {self._where(turn)}{self.s['meter']} went from {meter} to {now}.{f' What {self.s["cast"][0]["name"]} still needed to hear: {help}' if help and push in ("none", "bad", "weak") else ''})"

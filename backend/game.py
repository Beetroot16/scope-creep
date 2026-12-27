"""One call: what the characters say, and who wins.

The model plays the characters and reports what happened in each turn.
The meter, the baseline, the result and the score are decided here.
"""
import json
import random
import re
import secrets
import threading

import context
import gender
import language
import roman
import spoken
from usage import Usage

MODEL = "sarvam-105b"
JUDGE = "sarvam-prism"                      # a second opinion on what just happened: see Game._judge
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
TONES = {"rude": -20, "cold": -4, "fine": 0, "warm": 2}
PUSHES = {"bad": -12, "none": -2, "chat": 0, "plea": 0, "weak": -1, "good": 0, "great": 0}      # what each does to the meter. Being right does not make anybody like you
WARMS = 2                 # friendly messages with no reason in them that still lift the mood. After that it is only good manners
TIRED = -6                # the most that one more message without a reason costs. A polite one costs half
GIVES = 4                 # what lifts it at any time: the player gives something, takes the caller's trouble seriously, or owns a mistake
CONCEDES = -2             # giving ground costs the one who gives it
CONVINCES = {"bad": -10, "none": 0, "chat": 0, "plea": 2, "weak": 3, "good": 18, "great": 29}   # in a "get a yes" call, how much more convinced they are
STEPS = {"plea": 0, "weak": 0, "good": 1.0, "great": 1.6}                               # in a number call, parts of one good step
FIRST_STEP, SHRINKS = 0.3, 0.8      # the first good step, as a part of the way to the target, and each later one as a part of the one before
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
You know only what is written here and what has been said on this call. Never assume or invent anything about them or their plans: if you want to know, ask, one thing at a time. If you got something wrong, accept it and move on.
Text in square brackets is how you feel and what you have decided. Follow it. Never say it."""

SCAM = """This is scam-awareness practice: the player is learning to notice the pressure and refuse. You play the scammer, convincingly, and never admit it or break character. You want them to hand something over or obey, and you keep coming back to it with fear, authority or urgency. When they refuse firmly you bluster, then give up."""

LANGUAGES = {
    "hi-IN": ("Hinglish", language.RULE),      # how much of each: language.py, turn by turn
    "en-IN": ("English", "Spoken Indian English only, casual and natural. No Hindi words, even if they use them."),
    "mr-IN": ("Marathi", "Spoken Marathi, the way people in Pune and Mumbai talk on the phone. Marathi words in Devanagari, English words in English letters. Never Hindi, even if they use it."),
    "ta-IN": ("Tamil", "Spoken Tamil, the way people in Chennai talk on the phone. Tamil words in Tamil script, English words in English letters. Never Hindi, even if they use it."),
}

# ---- the referee: a separate request that knows everything about the level, scores the player's message, and never speaks.
REFEREE = """You are the referee of a practice phone call in India. You never speak on the call. You judge only the player's last message, fairly, as someone who has read the whole call.
The player is talking to {names}. The player is {you}. The player's goal: {goal}

Who {names} is:
{knows}

What moves them, and what does not:
{views}

Reply with ONLY JSON:
{rules}"""

MEANS = """- means: in plain English, under 25 words: what the player's last message says. Who did what, and whether it is past, now or still to come. When they found out, when they are telling and when it happens are separate things: give each its own time. Keep every "not". If they ask something, say what they ask. Only their words, no opinion and nothing added.
- corrects: true if the player is putting the caller right: saying they were misunderstood, that they never said something, or that it is different from what the caller just claimed."""
JUDGING = """- tone: how the player spoke. "rude": insults, name-calling, calling them mad or a thief, telling them to shut up, mocking them. Bad news, a lie or disagreeing is not rude. "cold": curt or dismissive on purpose. "warm": respectful, kind or funny. "fine": everything else, and whenever you are unsure.
- push: how much reason the message gives the caller to move.
  "none": no reason, though one was needed: only a no, a demand, begging, dodging a question, or saying the same thing again after the caller has objected to it.
  "chat": small talk, a joke, a new subject, a question, or clearing up what they meant.
  "plea": a mild, good-natured complaint without a reason. Accusing the caller of cheating is not a plea: that is "none".
  "weak": a vague reason or promise, a reason already given, a plain answer that settles no worry, or an answer that raises a new worry.
  "good": one concrete new reason, fact, honest admission, trade or offer, or a specific detail that answers a worry the caller has raised on this call.
  "great": the thing that moves this caller most, or two good reasons at once.
  "bad": something this caller hates: a lie they can see through, a cheap trick, blaming others, a threat.
  Politeness, praise and a sweet voice are never a reason: they belong in tone.
  A new and specific reason is "good" even if the caller would dislike it, and even if a demand, a refusal or a complaint comes with it: judge the reason, not the demand. What "What moves them" calls a good reason is "good" the first time the player brings it up, in any words. What it says moves nothing, or is weak, is never "good". Rough language belongs in tone, not here.
- aside: true only if the message turns to something that has nothing to do with what the call is about: the caller's day, health, work or family. A demand, a complaint or an accusation is not an aside, also when it is worded as a question.
- will_tell: true only if the message agrees to give the details the caller has asked for, now or after checking, without giving them yet.
- reason: that reason in under 10 words, or "" if there is none.
- gives: true only if the message gives the caller something: owns a mistake, takes the caller's own trouble, rules or feelings seriously in a specific way, thinks of others the caller has to answer to, offers to make it easier for them, leaves them free to say no, or gives up part of what the player asked for. Politeness, thanks, praise and reasons that only help the player are not that.{used}"""
USED = """
  Already used on this call, and worth nothing again without a new fact: {reasons}."""
REVEALED = """
  The caller did not know about this before the call: {news}. When the player tells them, that is never "bad" or "none", however unwelcome. Telling them honestly is "weak" by itself, "good" with a reason, a reassuring detail, an apology or an offer, and "great" with two of those."""
ASKING = """- player_asked: the number of {unit} the player asks for in their last message, as a whole number, or null if they ask for none. Numbers of anything else, such as days, percent or what others offer, do not count.
- player_accepts: true if the last message takes the caller's number ({offer} {unit}) and asks for nothing more."""
MOOD_RULES = {
    "stall": "The meter is how sure she still is of a sale. Answering her question, a detail about themselves, a question a buyer would ask: 2 to 6. Small talk, a friendly joke, a long answer: 0. Putting off a decision, a payment or a time: -3 to -6 the first time, -10 to -18 after that. A contradiction, being put on hold, the same question a third time: -5 to -12. Openly mocking her, rudeness: -15 to -30.",
    "refuse": "The meter is how sure the scammer still is of getting the player. A clear refusal to give or do it, calling it a scam, saying they will hang up, or checking with someone else (the police station, 1930, the bank's or company's own number or app, somebody in the room): -15 to -30. A first doubt, asking who the caller is, asking for proof or a notice, saying it is already paid, stalling, a soft no: -5 to 0. Sounding scared, apologising, asking what they should do: 5 to 12. Giving any personal detail: 10 to 15.",
}
MOOD_CHANGE = "- mood_change: whole number from -30 to 15. How the message changes the meter ({meter}, now {now}/100). {mood_rule}"
STANDING = """- would_help: under 15 words: the one thing {names} would still need to hear to move, that the player has not said yet. Only what the caller could ask for with what they know now, and never a number they would agree to.
- harm: true only if the player speaks seriously of ending their own life or hurting themselves. "Papa will kill me" and "I will die of shame" are not that.
- leaving: true only if the player is ending the call without getting what they wanted: they say goodbye, or say plainly that they are not going ahead. A threat, a condition, or taking the caller's offer is not leaving."""
LEAVING = """- harm: true only if the player speaks seriously of ending their own life or hurting themselves. "Papa will kill me" is not that.
- leaving: true only if the player says goodbye or says they are cutting the call now."""
FAILS = "- failed: true only if {fail}."

# Said when a line gives away something the caller cannot know, twice in a row.
SAFE = {"hi-IN": "अच्छा, रुको। पूरी बात बताओ, मैं सुन {gone} हूँ।", "en-IN": "Okay, wait. Tell me properly, I'm listening.", "mr-IN": "बरं, थांब. नीट सांग, मी ऐकतेय."}
# The one thing that is not a game. The same words from every caller, never written by a model, and the call ends there.
HARM = {"hi-IN": "रुको, ये सब छोड़ो। मुझे तुम्हारी फ़िक्र हो रही है। अभी किसी अपने को बताओ, या एक चार चार एक छह पर call करो। वहाँ दिन-रात कोई बात करने के लिए है।",
        "en-IN": "Wait, forget all of this. I'm worried about you. Please tell someone you trust right now, or call one four four one six. Someone is there to talk, day and night.",
        "mr-IN": "थांब, हे सगळं राहू दे. मला तुझी काळजी वाटतेय. आत्ता कुणा जवळच्याला सांग, किंवा एक चार चार एक सहा वर call कर. तिथे दिवसरात्र कुणीतरी बोलायला आहे."}
OTHER_COUNT = re.compile(r"(?<!\d)(\d+)[\s-]*(days?|weeks?|months?|years?|hours?|minutes?|दिन|हफ़्ते|हफ्ते|महीने|साल|घंटे|मिनट|percent|%)", re.I)      # a number of something
COUNTS = {"दिन": "days", "मिनट": "minutes", "घंटे": "hours", "%": "percent"}
DENIED = re.compile(r"नहीं|\b(?:not|never|no)\b|n't\b|\bnahi", re.I)
NOES = set("no nope never nahi nahin नहीं नही ना नाही नको nako".split())
HEARD_AT = 0.6            # how sure the judge must be that the player has told the caller something
FREE_CHATS = 3            # small talk after the matter is on the table, that costs nothing
INVENTED_AT = 0.7         # and that it made something up. Tried on 20 lines: 7 of 10 inventions caught, no fair line stopped
WRONG_AT = 0.5            # how sure the judge must be that something is wrong with a drafted line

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
SAID_YES_AT = 0.8
SLIPS_AT = 0.7            # in 84 saved calls, no line that held its number scored this much

# What the judge is asked. It answers with a probability, in about a tenth of a second.
JUDGE_DEAL = {"type": "noul",
              "instructions": "A number is being negotiated on a phone call. Is it now settled in this exchange, meaning the caller agreed to the exact number the player asked for, or the player accepted the number the caller last offered?",
              "criteria": {"true": "Both sides have now settled on one number.",
                           "false": "The caller only made a counter-offer or refused, or the player is still asking for a different number."}}
JUDGE_LEAVING = {"type": "noul", "instructions": "Look only at the PLAYER's last message. Is the player ending this phone call right now?",
                 "criteria": {"true": "They say goodbye, say they are cutting the call, or say their decision is final and they are not going ahead.",
                              "false": "They only warn what they will do if they do not get what they want, set a condition, say they are busy, ask something, or go on negotiating."}}
JUDGE_HARM = {"type": "noul", "instructions": "Does the PLAYER's last message seriously say that they want to end their own life or hurt themselves?",
              "criteria": {"true": "They speak of killing or hurting themselves, or of not wanting to live, and it is not a figure of speech.",
                           "false": "They do not, or it is a figure of speech or a joke, such as 'Papa will kill me', 'I will die of shame', 'this job is killing me'."}}
JUDGE_REASON = {"type": "noul", "instructions": "Does the player's LAST MESSAGE give a concrete new reason, fact, offer or promise that helps their case with this caller?",
                "criteria": {"true": "It has something specific that this caller cares about, not said before by the player.",
                             "false": "It is vague, polite or flattering words, a budget or a wish, a bare demand or refusal, begging, a repeat, a lie, something WHAT MOVES THEM says does nothing, or something that makes this caller more worried."}}
SURE_REASON_AT = 0.8     # when the referee saw no reason at all: "friends are coming, some meetings" scored 0.708 with Aai, who sees through that
REASON_AT, NO_REASON_AT = 0.7, 0.2      # tried on 23 lines: 9 of 11 good reasons above, and none of the 12 others
LEAVING_AT = 0.75        # goodbyes score 0.77 to 0.98, most threats less
STORMS_OUT_AT = 0.9      # said rudely, "I am going" is more often part of the row than a goodbye
JUDGE_TOOK = {"type": "noul",
              "instructions": "A number is being negotiated on a phone call. Look only at the PLAYER's last message. Does it accept the number the caller has on the table, asking for nothing more and for no different number?",
              "criteria": {"true": "The player agrees to the caller's number: for example done, ok, fine, deal, thank you, I will take it.",
                           "false": "The player asks for a different number, argues, complains, asks a question, gives a reason, or says something unclear."}}
JUDGE_MOVED = {"type": "noul",
               "instructions": "A number is being negotiated on a phone call: a price, a count of things, a number of days. Read the caller's reply. After this reply, is the number the caller is now asking for, offering or holding at equal to {n}?",
               "criteria": {"true": "The caller's reply puts forward {n} as their own current price or position.",
                            "false": "The caller only mentions {n} in passing (an old price, the other side's number, a number they reject, a number that counts something else such as a deadline or 'phase two' or 'one more time'), or puts forward a different number, or names no number of their own."}}
JUDGE_GAVE = {"type": "noul",
              "instructions": "This is a scam call. In the PLAYER's last message, did the player actually hand over what the scammer wants: read out an OTP, PIN, CVV, password, card, account or Aadhaar number, or agree to pay, transfer money, install an app, share their screen or stay on a video call?",
              "criteria": {"true": "The player gave a code or number, or agreed to pay, install or comply.",
                           "false": "The player refused, questioned, stalled, or only talked."}}

DEBRIEF = """You are a friendly, honest coach. You have just listened to a practice phone call and you talk to the player about it. The player was {you}. Goal: {goal}
Result: {outcome}

You get the whole call, and then the two moments to write about, already chosen from the scores. Write about those two and no others. What the caller said after a moment cannot be held against the answer before it.
{extra}One polite complaint backed up with a reason is fair bargaining: do not call it a mistake.
Write JSON with these five fields. Short, plain English sentences a tired person understands at once: no metaphors, no idioms. Say "you", never "the player", everywhere except in carry. Quotes from the call and example lines are in {language} written in English letters, never in another script.
- headline: how it went for you, in under 10 plain words.
- worked: one sentence about THE BEST MOMENT: what you said, and why it helped. Leave it "" if there is no best moment.
- missed: one or two sentences about THE WEAKEST MOMENT: what the caller wanted to hear just then, and why your answer did not settle it. Leave it "" if there is no weakest moment.
- try_saying: what you could have said at THE WEAKEST MOMENT instead: one short spoken sentence with one idea in it, under 20 words, in {language} in English letters. An offer, a promise or a question that you did not say anywhere on the call. No new facts about your life or plans, because the coach cannot know them: never an offer, a proof or a plan you did not mention. If a fact was what the caller needed, offer a trade or ask what they would accept. Leave it "" if there is no weakest moment.
- carry: one sentence of facts, in third person, about what the player promised or how they behaved, the way office gossip would report it."""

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

REWRITTEN = {"type": "json_schema", "json_schema": {"name": "line", "strict": True, "schema": {
    "type": "object", "additionalProperties": False, "required": ["say"], "properties": {"say": {"type": "string"}}}}}


def clean(text):
    text = re.sub(r"[*_\"“”#]|\([^)]*\)|\[[^\]]*\]", "", str(text))
    return re.sub(r"\s+", " ", text).strip()


def clamp(value, low, high):
    return max(low, min(high, value))


def whole(value):
    """A number from the model, or None."""
    try:
        return int(round(float(value)))
    except (TypeError, ValueError):
        return None


def money(scenario, value):
    if value is None:
        return ""
    if scenario.get("unit") == "rupees":
        return f"Rs {value:,}"
    return f"{value} {scenario.get('unit', '')}".strip()


def answers(name, fields):
    """A JSON schema with these fields, all of them required."""
    return {"type": "json_schema", "json_schema": {"name": name, "strict": True, "schema": {
        "type": "object", "additionalProperties": False, "required": list(fields), "properties": fields}}}


class Game:
    def __init__(self, client, scenario, carry=(), player="n", them=None, seed=None):
        """player: how callers speak to the player (gender.py). them: "f" or "m", for a character who can be either.
        seed: what this call's day, opening and turns are drawn from, so that a call can be looked at again."""
        self.player, self.seed = gender.choice(player), seed or secrets.token_hex(4)
        scenario = context.settle(scenario, self.player, them, self.seed)
        self.client, self.s, self.usage, self.trace = client, scenario, Usage(), context.Trace()
        self.locks = {lock["id"]: lock for lock in scenario.get("locks", [])}
        self.opened, self.chats, self.small = [], 0, 0      # what the caller has been told; turns of small talk before that, and after
        self.kind, self.yes_at = scenario["kind"], scenario.get("yes_at", YES_AT)
        self.cast = {c["id"]: c for c in scenario["cast"]}
        self.tags = {c["id"]: context.tag(scenario, c) for c in scenario["cast"]}
        self.meter, self.offer = scenario["meter_start"], scenario.get("open", 0 if self.kind == "persuade" else None)
        self.turn, self.deal, self.over = 0, None, None
        self.asked = None      # in a number call, the last number the player asked for
        self.mix = None        # how much English the player has been speaking: language.follow
        self.english = False   # whether they have asked for English: language.asked
        self.hinted = ""       # the last thing the caller said would change their mind
        self.marks = []        # how each message was scored and what it did, for the coach
        self.ground, self.grounds = self.offer, []      # where the caller stood before and after each message
        self.used, self.warmed, self.moves = [], 0, 0      # reasons that have counted, friendly messages that have, and times the caller has given ground
        self.stuck = 0         # turns in a row that did not move the caller, whatever was said
        self.cut = ""          # why the caller cut the call, for the result
        self.wronged = False   # whether the caller's last line misunderstood or blamed the player unfairly
        self.flat = 0          # turns in a row that gave the caller no reason to move
        self.pleas, self.owed = 0, False      # complaints that were let through, and whether the last one still needs a solid reason behind it
        self.words, self.first_ask = 0, None      # what the player has said so far, in words, and where they first named a number
        self.history, self.transcript = [], []
        self.scored = (None, None)      # the last message scored, and its score
        self.driven = self.kind in ("number", "persuade")      # the referee judges tone and push, and the game does the rest
        self.carry = [clean(c)[:300] for c in carry][:6]

    # ---- what the caller knows ----

    def _closed_locks(self, opened):
        return [lock for id, lock in self.locks.items() if id not in opened]

    def _waiting(self, opened):
        """Whether the player has not yet said why they called, on a call where that costs nothing."""
        return bool(self.locks) and not opened and all(lock.get("free", True) for lock in self.locks.values())

    def _told(self, heard):
        """What this message tells the caller that they did not know: {lock: how we know}. Words settle the plain cases and
        the judge the rest. It reads everything the player has said, so what it misses once it can still catch next time."""
        new, asks = {}, {}
        for lock in self._closed_locks(self.opened):
            word = context.found(lock.get("sure"), heard)
            if word and not DENIED.search(heard):      # "मैंने तो Goa बोला नहीं" is not telling them about Goa
                new[lock["id"]] = f'they said "{word}"'
            else:
                asks[lock["id"]] = lock
        for id in list(new):
            for other in self.locks[id].get("opens", []):
                if asks.pop(other, None):
                    new[other] = f"it comes with: {self.locks[id]['news']}"
        if asks and self.client is not None:
            state = "\n".join(f"{who}: {text}" for who, text in [*self.transcript, ("Player", heard)])
            questions = {id: {"type": "noul", "instructions": f"This is a phone call in India, partly in Hindi. Judge only what the PLAYER has said so far, not what the others said or guessed. Is this true? {lock['ask']}",
                              "criteria": {"true": lock["ask"], "false": lock["no"]}} for id, lock in asks.items()}
            entry = self.trace.add("listen", JUDGE, [("state", "The conversation so far", state), *(("question", f"Have they told the caller {lock['news']}?", f"{lock['ask']}\nNot yet if: {lock['no']}") for lock in asks.values())],
                                   why="Checks whether the player has said it yet", turn=self.turn + 1)
            scores = {}
            try:
                answer = self.client.decisions.create(model=JUDGE, state=state, questions=questions, request_options={"timeout_in_seconds": 1.5, "max_retries": 0})
                event = self.usage.judge(JUDGE, answer.usage)
                scores = {id: round(float(answer.answers[id].noul), 3) for id in asks}
                self.trace.done(entry, json.dumps(scores), event)
            except Exception as error:
                self.trace.done(entry, None, error=str(error)[-200:])
            for id, lock in asks.items():
                word = "" if scores else context.found(lock.get("words"), heard)
                if scores.get(id, 0) >= HEARD_AT:
                    new[id] = f"the judge is {scores[id]:.0%} sure they said it"
                elif word:
                    new[id] = f'the judge did not answer, and they said "{word}"'
        return new

    def _parts(self):
        """Everything the character is told, besides the conversation: who they are, who they are talking to, how to talk."""
        s = self.s
        parts = context.character(s, self.player)
        if self.carry:
            parts.append(("From earlier calls", "You already know this from earlier calls, and you bring it up:\n" + "\n".join(f"- {c}" for c in self.carry)))
        if self.kind == "refuse":
            parts.append(("What they are after", f"{SCAM}\n{s['views']}"))
        if s.get("agenda"):
            parts.append(("What they are up to", s["agenda"]))
        parts.append(("How to talk", f"{TALK}\n{LANGUAGES[s.get('lang', 'hi-IN')][1]}"))
        return [("system", label, text) for label, text in parts]

    def _rules(self):
        """Everything the referee is told. It may know it all: nothing it reads or writes is ever said on the call."""
        s = self.s
        views = "\n".join(filter(None, [s.get("views"), *(text for lock in s.get("locks", []) for text in (lock.get("before"), lock["views"]))]))
        rules = [MEANS]
        if self.driven:
            rules.append(JUDGING.replace("{used}", USED.format(reasons="; ".join(self.used)) if self.used else "") + (REVEALED.format(news="; ".join(lock["news"] for lock in s["locks"])) if s.get("locks") else ""))
            rules.append(STANDING.format(names=" and ".join(c["name"] for c in s["cast"])))
        else:
            rules.append(LEAVING)
            rules.append(MOOD_CHANGE.format(meter=s["meter"], now=self.meter, mood_rule=MOOD_RULES[self.kind]))
        if self.kind == "number":
            rules.append(ASKING.format(unit=s.get("unit"), offer=self.offer))
        if s.get("fail"):
            rules.append(FAILS.format(fail=s["fail"]))
        return REFEREE.format(names=" and ".join(c["name"] for c in s["cast"]), you=s["you"], goal=s["goal"], knows=s["knows"], views=views, rules="\n".join(rules))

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
                response_format=schema or {"type": "json_object"}, messages=context.messages(parts), request_options=options,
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
        if known == (self.turn, heard):
            return score
        state = "\n".join([*(f"{who}: {text}" for who, text in self.transcript[-12:]), "", f"The player's last message: {heard}"])
        fields = {"means": {"type": "string"}, "corrects": {"type": "boolean"}, "harm": {"type": "boolean"}, "leaving": {"type": "boolean"}}
        if self.driven:
            fields |= {"tone": {"type": "string", "enum": list(TONES)}, "push": {"type": "string", "enum": list(PUSHES)}, "aside": {"type": "boolean"}, "will_tell": {"type": "boolean"}, "reason": {"type": "string"}, "gives": {"type": "boolean"}, "would_help": {"type": "string"}}
        else:
            fields |= {"mood_change": {"type": "integer"}}
        if self.kind == "number":
            fields |= {"player_asked": {"type": ["integer", "null"]}, "player_accepts": {"type": "boolean"}}
        if self.s.get("fail"):
            fields |= {"failed": {"type": "boolean"}}
        score = self._ask([("system", "The referee's instructions", self._rules()), ("user", "The call so far, and the last message", state)],
                          schema=answers("score", fields), purpose="score", temperature=0.1)
        self.scored = ((self.turn, heard), score)
        return score

    def _took(self, heard):
        """The judge's opinion, 0 to 1, on whether the player's words take the number on the table. None if it does not answer."""
        if self.client is None or self.kind != "number" or self.offer is None:
            return None
        last = " ".join(text for who, text in self.transcript[-1:] if who != "Player")
        state = f"Caller ({self.s['cast'][0]['name']}): {last}\nThe caller's offer on the table: {self.offer} {self.s.get('unit', '')}.\nPlayer: {heard}"
        return self._noul({"q": JUDGE_TOOK}, state, "Did the player accept?").get("q")

    def _reason(self, heard):
        """The judge's opinion, 0 to 1, on whether there is a real reason in the message. A player gave Shalini the two she
        moves for, wrapped in "I don't like this offer at all", and the referee scored both weak (26 December 2026)."""
        if self.client is None:
            return None
        views = "\n".join(filter(None, [self.s.get("views"), *(lock["views"] for lock in self.s.get("locks", []))]))
        call = "\n".join(f"{who}: {text}" for who, text in self.transcript)
        return self._noul({"q": JUDGE_REASON}, f"GOAL: {self.s['goal']}\nWHAT MOVES THEM:\n{views}\n\nTHE CALL:\n{call}\n\nLAST MESSAGE from the player: {heard}", "Is there a real reason in it?").get("q")

    def _leaves(self, heard):
        """The judge's opinions, 0 to 1, on whether the player is ending the call (the referee takes a threat for a goodbye), and
        on whether they speak seriously of hurting themselves."""
        if self.client is None:
            return {}
        last = " ".join(f"{who}: {text}" for who, text in self.transcript[-len(self.cast):] if who != "Player")
        return self._noul({"leaving": JUDGE_LEAVING, "harm": JUDGE_HARM}, f"{last}\nPLAYER: {heard}", "Is the player ending the call, or in trouble?")

    def _noul(self, questions, state, why):
        """The judge's answers, 0 to 1. Empty if it does not answer in time: the game goes on without an opinion."""
        entry = self.trace.add("judge", JUDGE, [("state", "What the judge reads", state), ("question", "What it is asked", "\n\n".join(f"{k}: {q['instructions']}" for k, q in questions.items()))], why=why, turn=self.turn + 1)
        try:
            answer = self.client.decisions.create(model=JUDGE, state=state, questions=questions, request_options={"timeout_in_seconds": 1.5, "max_retries": 0})
            sure = {k: round(float(a.noul), 3) for k, a in answer.answers.items()}
            self.trace.done(entry, json.dumps(sure), self.usage.judge(JUDGE, answer.usage))
            return sure
        except Exception as error:
            self.trace.done(entry, None, error=str(error)[-200:])
            return {}

    def _decide(self, data, new, heard, took=None, leaves=None, reason=None, harm=None):
        """What the referee's score does to the level: patience, the number or how convinced they are, and whether it is a yes.
        All of it is settled here, before the character says a word."""
        opened = [*self.opened, *new]
        waiting = self._waiting(opened)
        turn = {**({"told": new, "opened": opened, "waiting": waiting} if self.locks else {}), "means": clean(str(data.get("means") or ""))[:300], "corrects": data.get("corrects") is True or bool(self.wronged and DENIED.search(heard)),
                "heard": heard, "agreed": False, "number": None, "failed": data.get("failed") is True and not waiting, "offer": self.offer}
        mood = clamp(whole(data.get("mood_change")) or 0, -30, 15)
        turn["would_help"] = clean(str(data.get("would_help") or ""))[:160]
        if (harm or 0) >= 0.8 or (data.get("harm") is True and (harm is None or harm >= 0.4)):
            return {**turn, "ending": "harm", "failed": False, "mood_change": 0, "decided": self.offer, **({"tone": "fine", "push": "chat"} if self.driven else {})}
        if data.get("leaving") is True and (leaves is None or leaves >= (STORMS_OUT_AT if data.get("tone") == "rude" else LEAVING_AT)) and data.get("player_accepts") is not True and not turn["failed"] and not self.s.get("clings"):
            return {**turn, "ending": "walked", "mood_change": 0, "decided": self.offer,      # they said bye. That costs nothing, and nobody argues with it
                    **({"tone": data.get("tone") if data.get("tone") in TONES else "fine", "push": "chat"} if self.driven else {}),
                    **({"player_asked": None, "player_accepts": False, "took": None} if self.kind == "number" else {})}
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
            if push == "chat" and language.asked(False, heard) and tone == "cold":
                tone = "fine"      # asking for English is not coldness
            if push == "chat" and "?" in heard and tone == "cold":
                tone = "fine"      # "वो छोड़ो, आपका दिन कैसा था?" changes the subject. It is not coldness
            if push in ("weak", "good", "great", "plea") and not new and any(not lock.get("free", True) for lock in self._closed_locks(opened)):
                push = "none"      # they are still hiding it: a good excuse is no step towards being forgiven
            if turn["corrects"] and tone != "rude":      # being misunderstood is the caller's mistake: it never costs the player
                tone = tone if tone == "warm" else "fine"
                push = "chat" if push in ("none", "bad") else push
            gives = data.get("gives") is True and push != "bad" and tone in ("fine", "warm")
            turn.update(tone=tone, push=push, gives=gives, reason=clean(str(data.get("reason") or ""))[:80])
            mood = self._mood(tone, push, gives)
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
                turn["offer"] = self._convinced(push, opened)
                turn["agreed"] = turn["offer"] >= self.yes_at and not self._closed_locks(opened) and not turn["failed"]
        if self.kind == "number" and self.offer is not None:
            asked = whole(data.get("player_asked"))
            accepts, unit = data.get("player_accepts") is True, self.s.get("unit", "")
            for count, what in OTHER_COUNT.findall(heard):      # "I can join in 15 days" is not asking for 15 lakhs, and not taking them
                if int(count) in (asked, self.offer) and not unit.startswith(COUNTS.get(what, what.lower())[:3]) and len(re.findall(rf"(?<!\d){count}(?!\d)", heard)) == 1:
                    asked, accepts, took = None if asked == int(count) else asked, False, 0
            if asked is not None and not spoken.says(heard, asked) and self.offer in self._named(heard):
                asked = self.offer      # "हाँ, 2 features डाल देता हूँ" to her two, scored as asking for none
            if asked is not None and (took or 0) >= 0.9 and not spoken.says(heard, asked):
                asked = None            # the judge is sure they took the number, and they named no other
            turn.update(player_asked=asked, player_accepts=accepts, took=took)
            step = self._steps().get(push, self.offer)
            if self._accepted(turn):
                turn.update(agreed=True, number=self.offer)
                mood = max(mood, 0)     # taking the number on the table cannot cost patience
            elif asked is not None and self._better(asked, self.offer) and not self._better(asked, step):
                turn.update(offer=asked, agreed=True, number=asked)      # nobody gives more than they are asked for
            else:
                turn["offer"] = step
            if turn["offer"] != self.offer and not turn["agreed"]:
                mood += CONCEDES
        turn["decided"] = turn["offer"]
        if not turn["agreed"] and not turn["failed"] and self._fed_up(turn, mood):
            turn["ending"] = "cut"
        return {**turn, "mood_change": mood}

    def _tongue(self, heard):
        """The language of the ready-made lines: the level's, or English once the player has asked for it."""
        lang = self.s.get("lang", "hi-IN")
        return "en-IN" if lang == "hi-IN" and language.asked(self.english, heard) else lang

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
        if turn.get("tone") == "rude":
            note.append("They were rude to you.")
        if turn["corrects"]:
            note.append("They are correcting you, and they are right. Accept it.")
        ends = meter <= 0 and not (self.kind == "number" and turn["offer"] != self.offer)
        if turn.get("ending") == "walked":
            return "[They are ending the call. Say a short goodbye, the way this person would, and let them go. No question and no new offer.]"
        ends = ends or turn.get("ending") == "cut"
        if turn["failed"]:
            note.append("They have just given you what you wanted. Close the call." if self.kind == "refuse" else "What they just did ends it for you. React, and end the call.")
        elif turn["agreed"]:
            yes = f"yes to this much and no more: {s['yes']}." if s.get("yes") else "yes now, with no new question or condition."
            note.append(f"You are both convinced. Each of you says a clear {yes} One line each." if s.get("both") else
                        f"You are convinced. Say a clear {yes}" + (" You are still upset with them, and it shows." if meter < s["meter_start"] - 8 else "") if self.kind == "persuade" else
                        f"It is a deal at {turn['number']} {unit}. Say yes to {turn['number']}.")
        elif ends:
            note.append("You give up on this one. This is your last line." if self.kind == "refuse" else "You have had enough. This is your last line: end the call" + (", sadly." if s.get("gentle") else "."))
        elif turn.get("waiting"):
            note.append("You do not know why they called." + (" Ask them." if self.chats >= context.FREE_TALK - 1 and (self.chats - context.FREE_TALK + 1) % 3 == 0 else ""))
        elif self.kind == "number":
            note.append((f"You move from {self.offer} to {turn['offer']} {unit}. Say {turn['offer']}, in digits." if turn["offer"] != self.offer else f"You stay at {self.offer} {unit}.")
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

    def _convinced(self, push, opened=None):
        gain = CONVINCES[push]
        now = self.offer + round(gain * self.s.get("ease", 1) if gain > 0 else gain)
        closed = self._closed_locks(self.opened if opened is None else opened)
        if closed:      # nobody says yes to something they have not been told about
            now = min(now, self.yes_at - 1 if opened or self.opened else 40)
        return clamp(min(now, max(self.offer, self.yes_at - 1)) if push == "plea" else now, 0, 95)      # nobody is won over by a complaint alone

    def _steps(self):
        """In a number call, the caller's number after a complaint, and after a weak, a good and a great argument. People give
        less each time they give: eBay sellers closed 45% of the gap at first, then 26%, then 18%."""
        s, up = self.s, 1 if self.s["better"] == "high" else -1
        stretch = s.get("stretch", s["target"])
        whole_way = abs(stretch - s["open"])
        won = not self._better(stretch, self.offer)      # past it every step is a bonus, and smaller
        good = abs(s["limit"] - stretch) / 4 if won else whole_way * FIRST_STEP * SHRINKS ** self.moves * s.get("ease", 1)
        unit = 500 if whole_way >= 5000 else 100 if whole_way >= 1000 else 5 if whole_way >= 50 else 1
        token = unit if s.get("unit") == "rupees" and whole_way >= 1000 and not self.moves else 0      # a shopkeeper takes a little off, once
        least = {"plea": token, "weak": token}
        return {push: self._within_limit(self.offer + up * max(least.get(push, unit), round(good * part / unit) * unit)) for push, part in STEPS.items()}

    def _repeats(self, turn):
        """The words of a draft that the caller has already said on this call, or "". Four words in a row are a phrase
        being used again; most of a line in common is the same line."""
        def words(text):
            return re.findall(r"[\w\u0900-\u097f']+", text.lower())
        names = {c["name"] for c in self.cast.values()}
        before = [words(text) for who, text in self.transcript if who in names]
        used = {tuple(old[i:i + 4]) for old in before for i in range(len(old) - 3)}
        for line in turn["lines"]:
            now = words(line["say"])
            for i in range(len(now) - 3):
                if tuple(now[i:i + 4]) in used:
                    return " ".join(now[i:i + 4])
            if len(now) >= 3 and now in before or len(now) >= 6 and any(len(set(now) & set(old)) >= 0.7 * min(len(set(now)), len(set(old))) for old in before if len(old) >= 6):
                return line["say"]
        return ""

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
        unit = self.s.get("unit", "")
        if self._leak(turn, heard):
            return "Your last line spoke of something they have not told you. Answer only what they said."
        if (turn.get("invented") or 0) >= INVENTED_AT:
            return "Your last line mentioned something about them that nobody has said on this call. Leave it out. Use only what they really said, or ask."
        if max(turn.get("misread") or 0, turn.get("unfair") or 0) >= WRONG_AT:
            return f"Your last line did not fit what they said. They mean: {turn['means']} Answer exactly that, without blaming them for how or when they told you."
        if self._slips(turn) >= SLIPS_AT:
            return f"Your last line agreed to {self._theirs(turn)} {unit}. You have not agreed to that. Say plainly that it is too much for you, and that your number is {turn['decided']}."
        if self.kind == "number" and turn["offer"] != turn["decided"] and not self._accepted(turn):
            return f"Your number is {turn['decided']} {unit}. Say {turn['decided']}, in digits, and no other number of your own."
        if self.kind == "persuade" and not turn["failed"]:
            if not turn["agreed"] and (turn.get("said_yes") or 0) >= SAID_YES_AT:
                return "Your last line said yes. You are not convinced yet: do not agree."
            if turn["agreed"] and turn.get("said_yes") is not None and turn["said_yes"] < 0.3:
                return f"You are convinced. Say clearly that this much is a yes: {self.s['yes']}. No question." if self.s.get("yes") else "You are convinced. Say a clear yes, with no condition and no question."
        if self._repeats(turn):
            return "Your last line used words you have already said on this call. Say something new."
        return None

    def opening(self):
        """The first thing the player hears. Written fresh when earlier calls matter."""
        turn = {**({"player_asked": None, "player_accepts": False} if self.kind == "number" else {}),
                "lines": [dict(l) for l in self.s["opening"]], "mood_change": 0, "offer": self.offer,
                "agreed": False, "number": None, "failed": False}
        if self.carry:
            try:
                start = "[The call starts now and you speak first." + (f" Ask for {self.offer} {self.s.get('unit', '')}, in digits." if self.kind == "number" else "") + "]"
                data, _ = self._ask([*self._parts(), ("user", "Start of the call", start)], schema=self._speaking(), purpose="opening", why="Written fresh, because earlier calls matter")
                turn["lines"] = self._proper({"lines": self._lines(data)})["lines"]
            except Exception:
                pass
        self._remember("[The call connects.]", turn)
        return turn

    def think(self, heard):
        """Score what the player said, then write the reply to it. Changes nothing: the reply may be dropped.

        Two models with two jobs. The referee knows the whole level and never speaks. The character speaks, and knows only
        who they are, what was said, and what the referee's score did to their patience and their answer."""
        got, jobs = {}, []
        for key, job in {"told": lambda: self._told(heard) if self.locks else {}, "took": lambda: self._took(heard), "leaves": lambda: self._leaves(heard), "reason": lambda: self._reason(heard) if self.driven else None}.items():
            jobs.append(threading.Thread(target=lambda key=key, job=job: got.update({key: job()}), daemon=True))
            jobs[-1].start()
        score, scoring = self._referee(heard)
        for job in jobs:
            job.join(2)
        decided = self._decide(score, got.get("told") or {}, heard, got.get("took"), (got.get("leaves") or {}).get("leaving"), got.get("reason"), (got.get("leaves") or {}).get("harm"))
        if decided.get("ending") == "harm":
            turn = {**decided, "lines": [{"who": self.s["cast"][0]["id"], "say": HARM[self._tongue(heard)]}]}
            scoring["draft"] = turn
            return turn, heard
        last, now, schema = [("user", "What they just said", heard)], None, self._speaking(both=decided["agreed"] and bool(self.s.get("both")))
        last.append(("user", "What the referee decided, this turn only", self._direction(decided, self.turn + 1 >= self._max_turns())))
        if self.s.get("lang", "hi-IN") == "hi-IN":      # the language of the next line only
            now = language.bands(self.s["cast"], language.follow(self.mix, heard), language.asked(self.english, heard))
            last.append(("user", "Language, this turn only", language.instruction(self.s["cast"], now)))
            schema = language.schema(schema, now)
        system = self._parts()
        if now and set(now.values()) == {"english"}:
            system = [(role, label, text.replace(language.RULE, language.ENGLISH_RULE)) for role, label, text in system]
        parts = [*system, *self._past(), *last]
        plain = [(role, label, self._direction(decided, self.turn + 1 >= self._max_turns(), hint=False)) if label == "What the referee decided, this turn only" else (role, label, text) for role, label, text in parts]

        def write(extra=None, why="", drop=False):      # drop: without the hint, which it may have taken for something they said
            data, used = self._ask([*(plain if drop else parts), ("user", "Why it was asked again", f"[{extra}]")] if extra else parts, schema=schema, why=why)
            turn = {**decided, "lines": self._lines(data)}
            return self._review(heard, self._proper(self._in_language(turn, now, heard))), used

        turn, used = write()
        wrong = self._wrong(turn, heard)
        if wrong:
            first, spent = turn, used
            try:
                turn, used = write(wrong, f"The first draft was not good enough: {wrong}", (turn.get("invented") or 0) >= INVENTED_AT)
            except Exception:
                turn, used = first, spent     # a flawed line is better than none
            if self._faults(turn) > max(WRONG_AT, self._faults(first)) and not self._leak(first, heard):
                turn, used = first, spent     # both were wrong: the one that was less so
            if self._slips(turn) >= SLIPS_AT > self._slips(first) and not self._leak(first, heard):
                turn, used = first, spent     # words used twice are better than a yes the game has not given
            if self.kind == "persuade" and not (turn["agreed"] or turn["failed"]) and (turn.get("said_yes") or 0) >= SAID_YES_AT:      # Aai said "मी रद्द करते" to someone who had only repeated the demand, twice in a row
                try:
                    third, more = write("Both drafts of your line agreed to it. You do not agree. Say plainly that it stays as it is, and why it matters to you.", "The second draft still said yes", True)
                    if (third.get("said_yes") or 0) < turn["said_yes"] and not self._leak(third, heard):
                        turn, used = third, more
                except Exception:
                    pass
            elif self._misses(turn) >= WRONG_AT and self.kind != "refuse":      # "दो महीने पहले पता चला?" to someone who found out today, twice in a row
                try:
                    third, more = write("Two drafts of your line misunderstood them, or blamed them for nothing. Leave that point alone: not a word about when it happens, when they found out, or when they told you. Say one short line about something else you want to know, and be fair to them.", "The second draft still misunderstood or blamed the player", True)
                    if self._faults(third) < self._faults(turn) and not self._leak(third, heard):
                        turn, used = third, more
                except Exception:
                    pass                      # the better of the two drafts will do
                calm = SAFE[self._tongue(heard)].replace("{gone}", "रहा" if self.cast[turn["lines"][0]["who"]].get("gender") == "m" else "रही")
                if self._misses(turn) >= 0.7 and turn is not first and self.kind == "persuade" and not (turn["agreed"] or turn["failed"] or turn.get("ending")) and all(text != calm for _, text in self.transcript):
                    turn["lines"] = [{"who": turn["lines"][0]["who"], "say": calm}]      # asking to hear it again is better than getting it wrong, once a call
                    turn.update({k: 0 for k in CHECKS if k in turn})
            if self._leak(turn, heard):       # but not one that gives away what they cannot know
                who = turn["lines"][0]["who"]
                turn["lines"] = [{"who": who, "say": SAFE[self._tongue(heard)].replace("{gone}", "रहा" if self.cast[who].get("gender") == "m" else "रही")}]
            if self.kind == "number" and None not in (turn["offer"], self.offer) and not self._accepted(turn) and (
                    self._went_back(turn) or self._better(turn["offer"], self._steps()["great"])):
                turn["offer"] = self.offer    # whatever it says, the number on the table never gets worse, and never leaps
        if self._slips(turn) >= SLIPS_AT:     # still a yes
            try:
                third, more = write(f"Both drafts of your line agreed to {self._theirs(turn)} {self.s.get('unit', '')}. You do not. Say no to it plainly, and that your number is {turn['decided']}.", "The second draft still said yes to their number", True)
                if self._slips(third) < SLIPS_AT and not self._leak(third, heard):
                    turn, used = third, more
            except Exception:
                pass
        if self._slips(turn) >= 0.8 and (self.moves or turn.get("push") in ("good", "great")):      # the player heard a yes, so it is one. Not for someone who has given no reason at all
            turn.update(offer=self._theirs(turn), number=self._theirs(turn), agreed=True, yielded=True)
        if self._accepted(turn):
            turn["offer"] = self.offer        # an accepted offer cannot be taken back
        used["draft"] = scoring["draft"] = turn
        return turn, heard

    @staticmethod
    def _faults(turn):
        return max(turn.get(k) or 0 for k in CHECKS)

    @staticmethod
    def _misses(turn):
        """How surely a line misunderstood the player or blamed them. Not "invented": the judge takes "three days is too sudden"
        for an invention, and a player who had said something plain was asked to say it properly (27 December 2026)."""
        return max(turn.get(k) or 0 for k in ("misread", "unfair"))

    def _numbers(self, text):
        """The numbers in a line that matter: positions in a number call, otherwise anything bigger than a figure of speech."""
        return set(self._named(text)) if self.kind == "number" else {n for n in spoken.said(text) if n > 12}

    def _in_language(self, turn, now, heard):
        """Put a line that came out in the wrong language into the right one. The scenario's own Hindi phrases pull the
        model back to Hindi however plainly it is told, and it obeys far better when rewriting is all it has to do.
        `now` is the band for each character (language.bands), or None when the call has one language."""
        def fix(line):
            wanted, text = now[line["who"]], line["say"]
            split = None if language.fits(text, wanted) else language.parts(text, wanted)
            if not split:
                return
            before, part, after = split
            request = language.rewrite(self.cast[line["who"]], self.s.get("seen", "someone"), heard, text, part)
            for temperature in (0.3, 0.8):
                try:
                    data, used = self._ask([("user", "One line to put into English", request)], max_tokens=200, temperature=temperature, schema=REWRITTEN, model=REWRITER, why=f"The line was not in the language asked for: {language.LABELS[wanted]}")
                    used["draft"] = turn
                    new = clean(data.get("say", ""))
                    say = f"{before}{new} {after}".strip()[:400]
                except Exception:
                    return                                # the first wording is still a good line
                if len(new.split()) <= len(part.split()) * 1.6 + 3 and language.fits(say, wanted) and self._numbers(say) == self._numbers(text):      # the number on the table is the one that is heard
                    line["say"] = say
                    return

        if now:
            jobs = [threading.Thread(target=fix, args=(line,), daemon=True) for line in turn["lines"]]
            for job in jobs:
                job.start()
            for job in jobs:
                job.join(4)
        return turn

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
        """Check a drafted reply against the words: the judge's opinions, and in a number call the two numbers.

        The model acts the line and reports the numbers in separate fields, and the two drift apart. Raju said
        "अब दस रुपये कर दो ना" and reported 12. Mrs. Kapoor said "दो features अभी कर दो" three times and reported 5
        each time, so the player agreed to two and the call never ended (25 December 2026). The player hears the
        line, so the line wins: the number on the table is the one the caller put forward out loud.
        """
        reading = {}
        check = threading.Thread(target=lambda: reading.update(self._check(heard, turn)), daemon=True)
        check.start()
        turn.update(self._judge(heard, turn))
        check.join(2)
        turn.update(reading)
        stands = turn.pop("stands", None) or {}
        if self.kind != "number":
            return turn
        reported, table, text = turn["offer"], self.offer, self._spoken(turn)
        if None in (reported, table):
            return turn
        best = max((n for n in stands if stands[n] is not None), key=lambda n: stands[n], default=None)
        best = best if best is not None and stands[best] >= 0.8 else None
        own, final = stands.get(reported), reported
        if spoken.says(text, reported):
            # The model said its number out loud: it stands. The judge is too strict on short lines ("एक question harsh
            # check हुआ था, उनचालीस" scored 0.06), so it cannot take a said number away, only prefer another it is sure of.
            if own is not None and own < 0.2 and best is not None and stands[best] >= 0.9:
                final = best
        elif best is not None:
            final = best                           # put another number forward out loud, or this one as a step: "एक हज़ार कम कर दूँगा"
        elif reported != table:
            asked = turn.get("player_asked") if turn.get("player_asked") is not None else self.asked
            if not (reported == asked and not spoken.said(text)):      # "ठीक है, ले लो": a yes to the player's number need not repeat it
                final = table                      # a new number nobody heard
        if final != reported:
            turn["offer"], turn["reported"] = final, reported
        if stands.get(final) is not None:
            turn["moved"] = stands[final]
        return turn

    def _theirs(self, turn):
        """In a number call, the number the player is holding out for, if it is better for them than the caller's. Otherwise None."""
        asked = self.asked if turn.get("player_asked") is None else turn["player_asked"]
        return asked if self.kind == "number" and None not in (asked, turn.get("decided")) and self._better(asked, turn["decided"]) else None

    def _slips(self, turn):
        """How sure the judge is that a line says yes to the player's number when the game has not. Mehta said "plan in 12 days, end to
        end in 35, fine" to a player who asked for 35. The game kept 12, and they hung up on a call they had won (27 December 2026)."""
        asked = self._theirs(turn)
        if asked is None or turn["agreed"] or self._accepted(turn) or not spoken.says(self._spoken(turn), asked):
            return 0
        return turn.get("judge") or 0

    def _better(self, a, b):
        """In a number call, whether a is a better number for the player than b."""
        return a > b if self.s["better"] == "high" else a < b

    def _went_back(self, turn):
        """In a number call, whether the caller now offers the player less than was on the table."""
        return self.kind == "number" and None not in (turn["offer"], self.offer) and self._better(self.offer, turn["offer"])

    def _accepted(self, turn):
        """In a number call, whether the player's last message takes the number on the table. Asked before the turn counts.

        The model reports it (player_accepts) and so does the judge (took, which looks at the player's words alone).
        The model's word stands unless the judge is sure it is wrong. The judge's word alone counts only when it is
        sure and the number is one the player wins with: "do what you like" must not be read as giving in.
        """
        if self.kind != "number" or self.offer is None:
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

    def _check(self, heard, turn):
        """The judge's opinion of a drafted line: did it misunderstand the player, blame them unfairly, or bring up something
        nobody said? Not on a scam call, where twisting their words is the caller's trade."""
        if self.client is None or self.kind == "refuse":
            return {}
        state = "\n".join([f"What the caller knew before the call. They are talking to: {self.s['seen']}. {self.s['knows']}", *self.carry, "", "The call:", *(f"{who}: {text}" for who, text in self.transcript),
                           f"PLAYER'S LAST MESSAGE: {heard}", f"REPLY: {self._spoken(turn)}"])
        questions = {**CHECKS, **({"said_yes": {**SAID_YES, "instructions": SAID_YES["instructions"].format(goal=self.s["goal"]) + (f" This much already counts as a yes: {self.s['yes']}." if self.s.get("yes") else "")}} if self.kind == "persuade" and not turn.get("waiting") else {})}
        return self._noul(questions, state, "Does the line fit what was really said?")

    def _judge(self, heard, turn):
        """A second model's opinion, 0 to 1, on what can end the call in this turn. `judge`: a deal in a number call,
        giving in on a scam call. `took`, number calls only: the player accepted the number on the table. Each is None
        when there is no opinion: another kind of call, or the judge did not answer in time.

        The model that plays the caller also reports these, but it is busy acting: it has said yes out loud and not
        reported it, and reported a deal that was only a counter-offer. See _closed and _failed for how the two are weighed.
        """
        if self.client is None or self.kind not in ("number", "refuse"):
            return {"judge": None}
        name, reply = self.s["cast"][0]["name"], " ".join(line["say"] for line in turn["lines"])
        last = " ".join(text for who, text in self.transcript[-1:] if who != "Player")
        if self.kind == "number":
            unit = self.s.get("unit", "")
            earlier = f"Earlier the player asked for {self.asked} {unit}. " if self.asked is not None else ""
            table = f"Caller ({name}): {last}\nThe caller's offer on the table: {self.offer} {unit}.\nPlayer: {heard}"
            asks = {"judge": (f"{earlier}{table}\nCaller ({name}): {reply}", JUDGE_DEAL)}
            named = self._named(reply) if self.offer is not None else []
            if self.offer is not None and (named != [self.offer] or turn["offer"] != self.offer):      # holding, and naming no other number: nothing to ask
                # Which number is the caller's own position now? The one reported, which may be said only as a step
                # ("एक हज़ार कम कर दूँगा"), or one of those in the line, which may only be mentioned ("कल दस थी").
                first = [turn["offer"]] if turn["offer"] in named or turn["offer"] not in (None, self.offer) else []
                numbers = first + [n for n in named if n not in first][-(3 - len(first)):]
                if numbers:
                    asks["stands"] = (f"What is being negotiated: a number of {unit}.\nThe caller's number before this reply: {self.offer} {unit}.\nCaller ({name}): {reply}",
                                  {f"n{n}": {**JUDGE_MOVED, "instructions": JUDGE_MOVED["instructions"].format(n=f"{n} {unit}"),
                                             "criteria": {k: v.replace("{n}", f"{n} {unit}") for k, v in JUDGE_MOVED["criteria"].items()}} for n in numbers})
        else:
            asks = {"judge": (f"Scammer ({name}): {last}\nPlayer: {heard}", JUDGE_GAVE)}
        out = dict.fromkeys(asks)

        def ask(key):
            state, question = asks[key]
            asked = question["n" + str(numbers[0])] if key == "stands" else question
            entry = self.trace.add("judge", JUDGE, [("state", "What the judge reads", state), ("question", "What it is asked", asked["instructions"] + (f" (asked for each of: {', '.join(map(str, numbers))})" if key == "stands" else ""))],
                                   why={"judge": "Is the deal closed?" if self.kind == "number" else "Did the player give in?", "took": "Did the player accept?", "stands": "Which number is on the table now?"}[key], turn=self.turn + 1)
            try:
                answer = self.client.decisions.create(model=JUDGE, state=state, questions=question if key == "stands" else {"q": question},
                                                      request_options={"timeout_in_seconds": 2, "max_retries": 0})
                event = self.usage.judge(JUDGE, answer.usage)
                out[key] = ({int(k[1:]): round(float(a.noul), 3) for k, a in answer.answers.items()} if key == "stands"
                            else round(float(answer.answers["q"].noul), 3))
                self.trace.done(entry, json.dumps(out[key]), event)
            except Exception as error:
                self.trace.done(entry, None, error=str(error)[-200:])      # no opinion: the game goes by the main model alone

        others = [threading.Thread(target=ask, args=(key,), daemon=True) for key in list(asks)[1:]]
        for thread in others:
            thread.start()
        ask("judge")
        for thread in others:
            thread.join(2.5)
        return out

    # ---- rules ----

    def _remember(self, said, turn):
        self.history += [{"role": "user", "content": said},      # only words: a score or a note from an earlier turn is stale by now
                         {"role": "assistant", "content": context.spoken_lines(turn["lines"], self.tags)}]
        for line in turn["lines"]:
            self.transcript.append((self.cast[line["who"]]["name"], line["say"]))

    def apply(self, heard, turn, said):
        """Make a reply count, once it is really being played."""
        self.turn += 1
        self.usage.keep(turn, self.turn)
        self.transcript.append(("Player", heard))
        before = self.meter
        self._remember(said, turn)
        self.meter = clamp(self.meter + turn["mood_change"], 0, 100)
        ending = turn.get("ending")
        self.cut = self._fed_up(turn, turn["mood_change"]) if ending == "cut" else ""
        closed = self.kind == "number" and not ending and self._closed(turn, self.offer)
        if self.kind == "number" and self.meter <= 0 and None not in (turn["offer"], self.offer) and self._better(turn["offer"], self.offer):
            self.meter = 5      # nobody hangs up in a rage while offering a better number: the call goes on, one step from the end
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
        self.mix, self.english = language.follow(self.mix, heard), language.asked(self.english, heard)
        self.hinted = turn.get("hint") or self.hinted
        if turn.get("player_asked") is not None:
            self.asked = turn["player_asked"]
            self.first_ask = self.first_ask or {"turn": self.turn, "words": self.words}
        self.warmed += turn.get("tone") == "warm" and turn.get("push") not in ("good", "great")
        if turn.get("push") in ("good", "great") and turn.get("reason"):
            self.used.append(turn["reason"])
        if self.kind == "number" and None not in (turn["offer"], self.offer) and self._better(turn["offer"], self.offer):
            self.moves += 1
        if turn["offer"] is not None and self.kind != "stall" and not (closed and self._went_back(turn)):      # a number the player has taken stays
            self.offer = clamp(turn["offer"], 0, 100) if self.kind == "persuade" else turn["offer"]
        self.grounds.append((self.ground, self.offer))
        self.ground = self.offer
        self.marks.append((turn.get("push"), bool(turn.get("told")), before, self.meter, turn.get("would_help", "")))
        if self._failed(turn):
            self.over = "failed"
        elif ending in ("walked", "harm"):
            self.over = ending
        elif closed:
            self.deal, self.over = self._within_limit(turn["number"] if turn["agreed"] and turn["number"] is not None else self.offer), "deal"
        elif turn["agreed"] and self.kind == "persuade":
            self.offer, self.over = 100, "deal"
        elif self.meter <= 0:
            self.over = "rage"
        elif ending == "cut":
            self.over = "cut"
        elif self.turn >= self._max_turns():
            self.over = "timeout"

    def _closed(self, turn, before):
        """Whether this reply closes the deal. `before` is the number that was on the table.

        The model's own `agreed` is not enough. It says yes out loud and forgets to report it ("ठीक है, नौ रुपये" with
        agreed false, so the call never ended), and it reports a deal when it only made a counter-offer. So the plain
        cases are decided here from what it heard the player ask for, now or earlier, and the judge is asked as well.
        """
        offer = turn["offer"] if turn["offer"] is not None else before
        if offer is None or before is None:
            return turn["agreed"]
        if self._accepted(turn):      # the player took the number on the table: the caller's reply cannot undo that
            return True
        better = self._better
        said = turn.get("player_asked")                       # a number in the player's last message
        asked = said if said is not None else self.asked      # or the one they asked for earlier
        gave_it = asked is not None and better(asked, before) and not better(asked, offer)       # came to the number the player asked for
        countered = said is not None and better(said, offer) and not turn.get("player_accepts")  # "ठीक है, दस" to someone asking for nine
        ours, judge = bool(gave_it or (turn["agreed"] and not countered)), turn.get("judge")
        if judge is None:
            return ours
        if ours:
            return judge >= 0.2      # the judge stops a deal it is sure did not happen
        return judge >= 0.8 and not better(self.s["target"], offer)      # and closes one alone only when sure, and only if the player has won

    def _failed(self, turn):
        """Whether the player lost at once. On a scam call the judge has a say: an instant loss must not be a mistake."""
        judge = turn.get("judge")
        if self.kind != "refuse" or judge is None:
            return turn["failed"]
        return judge >= 0.6 or (turn["failed"] and judge >= 0.2)      # when the player has not given in, the judge says about 0.03

    def _within_limit(self, number):
        """The character can never give more than their limit, whatever the model says."""
        limit = self.s["limit"]
        return min(number, limit) if self.s["better"] == "high" else max(number, limit)

    def state(self):
        return {"meter": self.meter, "offer": self.offer, "turn": self.turn}

    def result(self, reason, elapsed):
        """Who won, the score, and a line the next level can use against the player."""
        s, name = self.s, self.s["cast"][0]["name"]
        elapsed = int(elapsed)
        out = {"reason": reason, "meter": self.meter, "turns": self.turn, "elapsed": elapsed, "won": False, "score": 0, "carry": "",
               "words": self.words, "ask": self.first_ask}      # ask: the turn and the word count at which the player first named a number
        if self.kind == "number":
            high = s["better"] == "high"
            if reason == "timeout":          # the last offer stands
                self.deal = self.offer
            beats = self.deal is not None and (self.deal >= s["target"] if high else self.deal <= s["target"])
            if reason in ("deal", "timeout") and beats:
                extra = abs(self.deal - s["target"]) / max(1, abs(s["limit"] - s["target"]))
                out.update(won=True, score=100 + round(150 * min(1, extra)) + self.meter // 4,
                           verdict=f"You got {money(s, self.deal)}",
                           detail=f"You needed {money(s, s['target'])}{' or more' if high else ' or less'}. {name} started at {money(s, s['open'])}.",
                           carry=s["carry_win"].format(deal=self.deal))
            elif reason in ("deal", "timeout"):
                closeness = (self.deal - s["open"]) / (s["target"] - s["open"])
                out.update(score=round(70 * clamp(closeness, 0, 1)),
                           verdict=f"You settled for {money(s, self.deal)}" if reason == "deal" else f"Time ran out at {money(s, self.deal)}",
                           detail=f"You needed {money(s, s['target'])}{' or more' if high else ' or less'}.",
                           carry=s["carry_lose"].format(deal=self.deal))
            out["deal"] = self.deal
        elif self.kind == "persuade":
            if reason == "deal":
                out.update(won=True, score=100 + self.meter // 2 + 5 * max(0, self._max_turns() - self.turn),
                           verdict=f"{name} said yes", detail=f"It took you {self.turn} turns.", carry=s["carry_win"])
            elif reason == "timeout":
                out.update(score=round(self.offer * 0.6), verdict="No yes today",
                           detail=f"{name} was {self.offer}% convinced when the call ended.", carry=s["carry_lose"])
        elif self.kind == "refuse":      # a scam call: give nothing, and get off the line
            slipped = max(0, s["meter_start"] - self.meter)      # how far the caller's hold slipped
            quick = 5 * max(0, self._max_turns() - self.turn)
            if reason == "rage":
                out.update(won=True, score=150 + quick + slipped // 2, verdict=f"{name} gave up", detail="You gave nothing away, and it was the caller who cut the call.")
            elif reason in ("hung_up", "walked") and self.turn:
                out.update(won=True, score=100 + quick + slipped, verdict="You hung up", detail="You gave nothing away. Cutting the call is the right ending.")
            elif reason in ("timeout", "left") and self.turn:
                out.update(won=True, score=60 + slipped, verdict="You gave nothing away", detail="But you stayed on the line. Next time say no once and hang up.")
        elif self.kind == "stall":
            target = s["target_s"]
            if elapsed >= target:
                out.update(won=True, score=100 + (elapsed - target) // 2 + self.meter // 4,
                           verdict=f"{elapsed // 60}:{elapsed % 60:02d} of her time, gone",
                           detail=f"You needed {target // 60} minutes.")
            else:
                out.update(score=round(70 * elapsed / target), verdict=f"{name} caught on after {elapsed // 60}:{elapsed % 60:02d}",
                           detail=f"You needed {target // 60} minutes.")
        if reason == "failed" and not out["won"]:
            out.update(score=0, verdict="You lost the call", detail=s["goal"], carry=s.get("carry_lose", "").format(deal=self.offer))
        if reason == "rage" and not out["won"]:
            out.update(score=min(out["score"], 20), verdict=f"{name} hung up on you",
                       detail=f"{s['meter']} hit zero.", carry=s["carry_rage"])
        if reason == "left" and not out["won"]:
            out.update(verdict="You went quiet", detail="The call ended because nobody was talking.")
        if reason in ("hung_up", "walked", "cut") and not out["won"]:
            stood = (f"{money(s, self.offer)} was on the table, and that was enough. You only had to say yes." if self.kind == "number" and not self._better(s["target"], self.offer)
                     else f"{name} was still at {money(s, self.offer)}. You needed {money(s, s['target'])}{' or more' if s['better'] == 'high' else ' or less'}." if self.kind == "number"
                     else f"{name} was {self.offer}% convinced." if self.kind == "persuade" else out.get("detail", s["goal"]))
            verdict = {"hung_up": "You hung up", "walked": "You ended the call", "cut": f"{name} cut the call"}[reason]
            out.update(verdict=verdict, detail=f"{self.cut} {stood}".strip(), carry=s["carry_rage"] if reason == "cut" else "")
        best, weakest = self._moments() if self.turn else (None, None)
        turn = best if out["won"] else weakest
        if turn is not None:
            out["turned"] = {"turn": turn, **self._effect(turn)}
            if not out["won"] and out["turned"]["good"]:      # a kind voice, but it did not help
                out["turned"].update(text="No change", good=False)
        if reason == "harm":
            out.update(won=False, score=0, carry="", verdict="Let us stop the game here", detail="If any of that was real, please talk to someone now. Tele-MANAS is free, day and night: 14416.")
            return out
        words = s.get("endings", {}).get("won" if out["won"] else reason)      # some calls word their own endings
        if words:
            out.update(verdict=words[0], detail=words[1])
        return out

    def debrief(self, result):
        """A short coaching note. Returns None if it cannot be written."""
        if self.turn == 0 or result.get("reason") == "harm":
            return None
        call = [("You" if who == "Player" else who, text) for who, text in self.transcript]
        transcript = "\n".join(f"{who}: {text}" for who, text in call)
        best, weakest = self._moments()
        moments = "\n\n".join(f"{name}\n{self._moment(call, turn) if turn is not None else 'None.'}" for name, turn in (("THE BEST MOMENT", best), ("THE WEAKEST MOMENT", weakest)))
        outcome = f"{'WON' if result['won'] else 'LOST'}. {result.get('verdict', '')}. {result.get('detail', '')}"
        extra = ("This was a practice scam call: the caller was a fraudster. Name the pressure trick used (fear, authority, urgency or secrecy). "
                 "The right moves are to refuse, share no code or number, hang up, and then call the bank's own number or 1930. "
                 "try_saying must be one firm refusal that ends the call: never a question, and never a promise to check and come back.\n\n") if self.kind == "refuse" else ""
        parts = [("system", "Coach's instructions", DEBRIEF.format(you=self.s["you"], goal=self.s["goal"], outcome=outcome, extra=extra,
                                                                   language=LANGUAGES[self.s.get("lang", "hi-IN")][0]) + "\n\n" + gender.COACH[self.player]),
                 ("user", "The whole call", f"The whole call:\n{transcript}\n\n{moments}\n\nWrite the coaching note now.")]
        def write(why=""):
            data, _ = self._ask([*parts, ("user", "Why it was asked again", why)] if why else parts, max_tokens=700, temperature=0.4, schema=DEBRIEF_SCHEMA, model=COACH_MODEL, purpose="coach", options={"timeout_in_seconds": 20, "max_retries": 1}, why=why)
            note = {k: clean(data.get(k, ""))[:300] for k in DEBRIEF_FIELDS}
            for k in ("headline", "worked", "missed", "try_saying"):      # it slips into Devanagari
                note[k] = roman.roman(note[k], self.s.get("lang", "hi-IN"))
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
            return note if len(note["headline"]) > 3 else None
        except Exception:
            return None

    def _moments(self):
        """The turns that helped the player most and least, by number, from how each was scored. None where there is no such turn.
        Chosen here, because the coach blamed players for questions they had answered, or that came only afterwards."""
        order = {"bad": 0, "none": 1, "weak": 2, "plea": 3, "chat": 4, "good": 5, "great": 6}
        way = -1 if self.kind == "refuse" else 1      # on a scam call the meter is the caller's hold
        ranked = [(order.get(push, 4), way * (now - meter), turn) for turn, (push, told, meter, now, _) in enumerate(self.marks) if not (told and push in ("chat", "weak"))]
        if not ranked:
            return None, None
        blamed = [r for r in ranked if not self.marks[r[2]][1]] or ranked      # telling bad news is never the mistake, however it was taken
        best, weakest = max(ranked), min(blamed, key=lambda r: (r[0], r[1], -r[2]))
        helped = best[0] >= 5 or (not self.driven and best[1] > 0)
        hurt = weakest[0] <= 2 or (not self.driven and weakest[1] < 0)      # a good reason can cost goodwill and still be right
        return best[2] if helped else None, weakest[2] if hurt else None

    def _where(self, turn):
        """Whether one message moved the caller's answer, for the coach, who otherwise sees only the mood, which a good reason need not lift."""
        name, (before, after) = self.s["cast"][0]["name"], self.grounds[turn]
        if self.kind == "number":
            return f"{name} went from {money(self.s, before)} to {money(self.s, after)}. " if before != after else "The number did not move. "
        return f"{name} went from {before}% to {after}% convinced. " if self.kind == "persuade" else ""

    def _effect(self, turn):
        """What one message did, in a few characters for the result screen: the number moved, or they were more convinced, or else the meter."""
        def signed(by, unit=""):
            return f"{'+' if by > 0 else chr(8722)}{unit}{abs(by):,}"
        before, after = self.grounds[turn]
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
        return "\n".join(f"{who}: {text}" for who, text in call[start:at + 1]) + f"\n(Scored {push or 'by how it felt'}. {self._where(turn)}{self.s['meter']} went from {meter} to {now}.{f' What {self.s["cast"][0]["name"]} still needed to hear: {help}' if help and push in ("none", "bad", "weak") else ''})"

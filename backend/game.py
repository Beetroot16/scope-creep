"""One call: what the characters say, and who wins.

The model plays the characters and reports what happened in each turn.
The meter, the baseline, the result and the score are decided here.
"""
import json
import re
import secrets
import threading

import context
import gender
import language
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
TONES = {"rude": -20, "cold": -4, "fine": 0, "warm": 3}
PUSHES = {"bad": -12, "none": -3, "chat": 0, "plea": 1, "weak": 1, "good": 6, "great": 10}      # what each does to the meter
CONVINCES = {"bad": -10, "none": 0, "chat": 0, "plea": 5, "weak": 8, "good": 20, "great": 32}   # and, in a "get a yes" call, to how convinced they are
STEPS = {"plea": 0.25, "weak": 0.4, "good": 1.0, "great": 1.7}                          # in a number call, parts of one good step
GOOD_STEPS = 4.5          # good arguments from the opening number to the target
YES_AT = 85               # convinced enough to say yes
# A "plea" is a mild, good-natured complaint: "bhaiya bahut mehenga hai, thoda toh kam kar do". It is part of real bargaining,
# so it helps a little, but only while it is fair (Game._fair): politely said, not after two turns with no reason in them, and not
# again until the player has backed the last one up with a solid reason. Otherwise it counts as "none", and costs what that costs.
STUCK = 2                 # after this many turns that got nowhere, the caller lets slip what would work

# The rules of the game, as the model gets them. Who the caller is and what they know comes from context.py.
SPEAK = """How you speak:
- {speak}"""

UNAWARE = """You do not know why they called. Nothing has been asked of you yet, so there is nothing to agree to or refuse. Just be on the phone with them. When they tell you what it is about, you will know."""

UNSURE = """Something may be up, but they have not told you what. You cannot agree to or forgive something you have not been told about."""

REPLY = """Each message from them comes with a note in square brackets, which they did not say. Do what it says. In these rules "the player" is the person on the phone with you.
{last_rule}
Reply with ONLY this JSON:
{{"means": "...", "corrects": false, {heard_example}"lines": [{{"who": "{first_id}", "say": "..."}}]{moved_example}}}
{means}- lines: {lines_rule} They answer what you wrote in means.
{judging}
{field_rules}"""

KIND_RULES = {
    "number": """You are negotiating a number of {unit}. Your opening position is {open}. The player wants it {direction}. You will never go past {limit} {unit}, whatever they say.
The state note says which number is on the table and which number each kind of argument (push) earns now. First decide push, then say that number out loud, grumbling. Never go back to a number that is worse for the player than the one on the table. If the player asked for a number that you would reach or pass with this step, say yes to their number instead.
Hold your position against begging, a flat no, or a number thrown at you without reasons: those get nothing. One friendly complaint is normal bargaining, so do not take offence at it: answer it with good humour, and give the small step in the state note if your character would.
Whenever your lines name a number of {unit}, write it in digits, never in words: {open}, not the word for it. Say the number itself, not only the step.
If the player proposes a number far from your current position, do not accept it: counter with your own next step. Accept the player's number only when it is close to where you already are.""",
    "persuade": """The player wants a yes from you. You start at no. Warm up when given the kind of reason your character responds to, and show it: a softer line, a smaller objection. It takes several good turns, not one. The state note says how convinced you are and whether you may say yes yet.""",
    "stall": """You are trying to make a sale and you are short on time. You stay on the call only while the player seems like a real prospect.""",
    "refuse": """This is scam-awareness practice: the player is learning to notice the pressure and refuse. You play the scammer, convincingly, and you never admit it is a scam or break character.
You want the player to hand something over or obey: an OTP, PIN, CVV, password, a card, account or Aadhaar number, a payment or transfer, installing an app, sharing their screen, or staying on a video call. Ask for it plainly and keep coming back to it.
Your tools are fear, authority, urgency and isolation: a deadline, a threat, an official-sounding name, "do not tell anyone", "do not cut the call". When one does not work, switch to another.
You lose your hold when the player refuses plainly, says they will hang up, says they will call the bank, the police station or 1930 themselves, asks for it in writing, or calls it a scam. Bluster, then give up.""",
}

# What moves the meter. A scam call is the other way round: the player wins by making the caller lose their hold.
MOOD_RULES = {
    "stall": "Sounding interested, a sensible question, a detail about themselves, a believable reason to hesitate: 0 to +6. A silly or repeated question, a contradiction, being put on hold: -5 to -12. An open joke at your expense, rudeness: -15 to -30.",
    "refuse": "A plain refusal, saying they will hang up, saying they will call the bank or 1930 themselves, asking for it in writing, or calling it a scam: -15 to -30. Asking who you are or for your ID, or simply not answering your question: -5 to -12. Sounding scared, apologising, asking what they should do, explaining themselves: +5 to +12. Giving any personal detail (full name, address, bank, date of birth): +10 to +15.",
}

MOOD_CHANGE = "- mood_change: whole number from -30 to 15. How the player's last message changed the meter ({meter}). {mood_rule}"
TONE = """- tone: fill this in first. How the player spoke in their last message. "rude": abuse, name-calling, telling you to shut up, or mocking you: "पागल हो", "बकवास मत करो", "चुप रहो", "चोर हो". Bad news, a lie or disagreeing is not rude. "cold": curt or dismissive on purpose. "fine": normal, also when they disagree, explain, correct you or change the subject. Between "cold" and "fine", when unsure, "fine". "warm": respectful, kind or funny."""
JUDGING = TONE + """
- push: fill this in first, as a fair referee would, before you go back to being the caller. How much reason their last message gives you to move. Your mood, your day and the shape of your line have nothing to do with it, and a caller may grumble at a "great" reason. Look at what is written above about what moves you: if their message does one of those things, it is "good" at least; if it does two, or the one that matters most, it is "great". Between two answers, choose the higher:
  "none": no reason in it, though you were waiting for one: only a no, a demand, begging, dodging your question, or words that make no sense.
  "chat": small talk, a joke, a new subject, a question to you, or clearing up what they meant.
  "plea": a mild, good-natured complaint that comes without a reason: it is too expensive, too much work, too little time, please adjust a little. "भैया बहुत महंगा है, थोड़ा तो कम कर दो". Accusing you of looting or cheating them is not a plea: that is "none", and "cold" or "rude" in tone.
  "weak": a vague reason, a reason they already gave, or a sensible answer to your question that does not help their case.
  "good": one concrete new reason, fact, honest admission, trade or offer that your character could accept.
  "great": exactly what your character responds to most, or two good reasons at once.
  "bad": something your character hates: a lie you can see through, a cheap trick, blaming others, a threat.
  A reason that is new and specific is "good" even when your character dislikes it or calls it an excuse. A complaint that comes with a reason is judged by the reason, and the complaining takes nothing away from it. Most honest, specific answers are "good". Rough language does not cancel a reason: put that in tone."""

# How each language is spoken and written. The code is the one Sarvam's speech models use.
LANGUAGES = {
    "hi-IN": ("Hinglish", language.RULE),      # how much of each: language.py, turn by turn
    "en-IN": ("English", "Spoken English only, casual and natural, the way people really talk on the phone. No Hindi or Hinglish words at all, even if the player uses them."),
    "mr-IN": ("Marathi", "Spoken Marathi, the way people in Pune and Mumbai really talk on the phone, with the English words they naturally mix in. Write Marathi words in Devanagari and English words in English letters. Never switch to Hindi, even if the player does."),
    "ta-IN": ("Tamil", "Spoken Tamil, the way people in Chennai really talk on the phone, colloquial and not bookish, with the English words they naturally mix in. Write Tamil words in Tamil script and English words in English letters. Never switch to Hindi or English, even if the player does."),
}

FIELD_RULES = {
    "number": """- player_asked: fill this in first. The number of {unit} the player asked for in their last message, as a whole number. null if their last message asks for no particular number.
- player_accepts: fill this in first. true if the player's last message takes the number you last said and asks for nothing more: "ठीक है", "done", "चलो", "thank you". Otherwise false.
- offer: the number of {unit} you are asking for now. It changes only to a number you say out loud in lines in this same reply, written there in digits. If your lines name no new number of your own, offer stays exactly what it was. It is never worse for the player than the number on the table.
- agreed: true only when the deal closes in this turn: the player clearly accepted a number you proposed, or you are now clearly accepting a number the player proposed. Saying yes to the player's number out loud closes the deal in that same turn: never make them ask again. If the player gives in to your number, that is a deal: accept it at once. Otherwise false.
- number: the agreed number of {unit} when agreed is true, otherwise null.
- failed: {fail}""",
    "persuade": """- agreed: true only when the state note allows a yes and you say it in this line.
- number: always null.
- failed: {fail}""",
    "stall": """- offer: always null.
- agreed: always false.
- number: always null.
- failed: true when you have realised the player is not a real buyer and you are ending the call in this line.""",
    "refuse": """- offer: always null.
- agreed: always false.
- number: always null.
- failed: {fail}""",
}

# Said when a line gives away something the caller cannot know, twice in a row.
SAFE = {"hi-IN": "अच्छा, रुको। पूरी बात बताओ, मैं सुन {gone} हूँ।", "en-IN": "Okay, wait. Tell me properly, I'm listening.", "mr-IN": "बरं, थांब. नीट सांग, मी ऐकतेय."}
DENIED = re.compile(r"नहीं|\b(?:not|never|no)\b|n't\b|\bnahi", re.I)
HEARD_AT = 0.6            # how sure the judge must be that the player has told the caller something
FREE_CHATS = 3            # small talk after the matter is on the table, that costs nothing

MEANS = """- means: fill this in first, before anything else. In plain English, under 25 words: what the player's last message really says. Say who did what, and whether it is past, now or still to come. Keep every "not". If they ask something, say what. Only their words, no opinion.
- corrects: true if they are telling you that you misunderstood them or got something wrong, otherwise false. If true, your line accepts it.
"""
MISREAD_AT = 0.5          # how sure the judge must be that a reply misunderstands the player
JUDGE_MISREAD = {"type": "noul",
                 "instructions": "This is a phone call in India, partly in Hindi. Read the player's LAST MESSAGE, and then the REPLY to it. Did the reply misunderstand the player? Look at time (still to come, or already past), at who did what, at 'not', and at whether the player was asking something or correcting a mistake.",
                 "criteria": {"true": "The reply rests on something the player did not say or said the opposite of: it takes a future time for a past one, mixes up who did what, misses a 'not', scolds them for something they did not do (for telling late, when they are telling in good time), repeats a misunderstanding they have just corrected, or passes over a question they asked.",
                              "false": "The reply fits what the player said. It may still be grumpy, doubt it, disagree, joke, or ask for more."}}
JUDGE_UNFAIR = {"type": "noul",
                "instructions": "This is a phone call in India, partly in Hindi. Does the REPLY blame the player for telling late, for hiding something, for not asking first, or for something else that the player's own words show they did not do?",
                "criteria": {"true": "The reply complains that they told too late, should have told earlier, gave short notice, hid it or did it without telling, although the player says they are telling now, have only just found out, or that it is still well in the future. Or it blames them for something they have already explained.",
                             "false": "The reply does not blame them for that, or the blame is deserved: the player has really kept it secret for a long time, has already done it, or has admitted it."}}

# What the judge is asked. It answers with a probability, in about a tenth of a second.
JUDGE_DEAL = {"type": "noul",
              "instructions": "A number is being negotiated on a phone call. Is it now settled in this exchange, meaning the caller agreed to the exact number the player asked for, or the player accepted the number the caller last offered?",
              "criteria": {"true": "Both sides have now settled on one number.",
                           "false": "The caller only made a counter-offer or refused, or the player is still asking for a different number."}}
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

DEBRIEF = """You are a sharp, friendly coach reviewing a practice call. The player was {you}. Goal: {goal}
Result: {outcome}

{extra}One polite complaint backed up with a reason is fair bargaining: do not call it a mistake. Complaining again and again, or with no reason before or after it, is one.
Write a coaching note as JSON with these five fields. Write in plain English. Quotes from the call and example lines are in {language} written in English letters, never in another script. Be specific to this call.
- headline: one punchy line about how it went, under 12 words, teasing but never insulting.
- worked: one sentence on the best thing the player actually said or did. If nothing worked, say what to keep doing.
- missed: one sentence on the main thing they did wrong or did not try.
- try_saying: one line the player could say next time, in {language} in English letters.
- carry: one sentence of facts, in third person, about what the player promised or how they behaved, the way office gossip would report it."""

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


UNDERSTOOD = {"means": {"type": "string"}, "corrects": {"type": "boolean"}}


class Game:
    def __init__(self, client, scenario, carry=(), player="n", them=None, seed=None):
        """player: how callers speak to the player (gender.py). them: "f" or "m", for a character who can be either.
        seed: what this call's day, opening and turns are drawn from, so that a call can be looked at again."""
        self.player, self.seed = gender.choice(player), seed or secrets.token_hex(4)
        scenario = context.settle(scenario, self.player, them, self.seed)
        self.client, self.s, self.usage, self.trace = client, scenario, Usage(), context.Trace()
        self.day = context.people.draw(scenario, self.seed)
        self.locks = {lock["id"]: lock for lock in scenario.get("locks", [])}
        self.opened, self.chats, self.small = [], 0, 0      # what the caller has been told; turns of small talk before that, and after
        self.kind = scenario["kind"]
        self.cast = {c["id"]: c for c in scenario["cast"]}
        self.tags = {c["id"]: context.tag(scenario, c) for c in scenario["cast"]}
        self.meter, self.offer = scenario["meter_start"], scenario.get("open", 0 if self.kind == "persuade" else None)
        self.turn, self.deal, self.over = 0, None, None
        self.asked = None      # in a number call, the last number the player asked for
        self.mix = None        # how much English the player has been speaking: language.follow
        self.flat = 0          # turns in a row that gave the caller no reason to move
        self.pleas, self.owed = 0, False      # complaints that were let through, and whether the last one still needs a solid reason behind it
        self.words, self.first_ask = 0, None      # what the player has said so far, in words, and where they first named a number
        self.history, self.transcript = [], []
        self.schema = {"type": "json_schema", "json_schema": {"name": "turn", "strict": True, "schema": {
            "type": "object", "additionalProperties": False,
            "required": ["lines", "mood_change", "offer", "agreed", "number", "failed"],
            "properties": {
                "lines": {"type": "array", "minItems": 1, "maxItems": 2 if len(self.cast) > 1 else 1, "items": {
                    "type": "object", "additionalProperties": False, "required": ["who", "say"],
                    "properties": {"who": {"type": "string", "enum": list(self.tags.values())}, "say": {"type": "string"}}}},
                "mood_change": {"type": "integer"}, "offer": {"type": ["integer", "null"]},
                "agreed": {"type": "boolean"}, "number": {"type": ["integer", "null"]}, "failed": {"type": "boolean"}}}}}
        turn = self.schema["json_schema"]["schema"]      # what they meant, worked out before anything is judged or said
        turn["properties"], turn["required"] = {**UNDERSTOOD, **turn["properties"]}, [*UNDERSTOOD, *turn["required"]]
        self.driven = self.kind in ("number", "persuade")      # the model judges tone and push, and the game does the rest
        if self.driven:
            turn = self.schema["json_schema"]["schema"]
            fields = {k: v for k, v in turn["properties"].items() if k != "mood_change" and (k != "offer" or self.kind == "number")}
            turn["properties"] = {**UNDERSTOOD, "tone": {"type": "string", "enum": list(TONES)}, "push": {"type": "string", "enum": list(PUSHES)}, **fields}
            turn["required"] = list(turn["properties"])
        if self.kind == "number":      # what the player asked for and whether they took the number: see _closed
            turn = self.schema["json_schema"]["schema"]
            turn["properties"] = {**UNDERSTOOD, "player_asked": {"type": ["integer", "null"]}, "player_accepts": {"type": "boolean"}, **turn["properties"]}
            turn["required"] = list(turn["properties"])
        self.waiting_schema = {"type": "json_schema", "json_schema": {"name": "turn", "strict": True, "schema": {
            "type": "object", "additionalProperties": False, "required": [*UNDERSTOOD, "tone", "lines"],
            "properties": {**UNDERSTOOD, "tone": {"type": "string", "enum": list(TONES)}, "lines": self.schema["json_schema"]["schema"]["properties"]["lines"]}}}}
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

    def _parts(self, opened):
        """The instructions, as labelled parts: what the caller knows once these locks are open."""
        s, several, closed = self.s, len(self.s["cast"]) > 1, self._closed_locks(opened)
        waiting, first = self._waiting(opened), s["cast"][0]
        parts = [("Who they are to be", context.FRAME), *context.character(s, self.player, self.day)]
        if self.carry:
            parts.append(("From earlier calls", "What already happened on earlier calls. You know all of it. Bring it up and use it against them:\n" + "\n".join(f"- {c}" for c in self.carry)))
        parts.append(("Only what they have been told", context.ONLY_KNOW))
        if s.get("views"):
            parts.append(("How they feel about it", s["views"]))
        for lock in (self.locks[id] for id in self.locks if id in opened):
            parts.append((f"Unlocked: {lock['news']}", lock["views"]))
        for lock in closed:
            if lock.get("before"):
                parts.append(("Until they are told", lock["before"]))
        fill = {"unit": s.get("unit"), "open": s.get("open"), "limit": s.get("limit"),
                "direction": "higher" if s.get("better") == "high" else "lower",
                "fail": (f"true if {s['fail']}. That is an instant loss for the player: set failed to true and agreed to false, and react in character."
                         if s.get("fail") and not (self.locks and closed) else "always false.")}
        parts.append(("What is at stake for them", UNAWARE if waiting else UNSURE if closed and not opened else KIND_RULES[self.kind].format(**fill)))
        parts.append(("How to sound like a person", context.ALIVE))
        parts.append(("Language", SPEAK.format(speak=LANGUAGES[s.get("lang", "hi-IN")][1])))
        parts.append(("How to answer", REPLY.format(means=MEANS,
            first_id=self.tags[first["id"]],
            judging=TONE if waiting else JUDGING if self.driven else MOOD_CHANGE.format(meter=s["meter"], mood_rule=MOOD_RULES[self.kind]),
            last_rule="If the note says FINAL TURN, wrap up now: state your final position and end the call." + ("" if self.driven else " If your mood_change would bring the meter to 0 or below, this is your last line: lose your temper or go cold, and end the call."),
            field_rules="" if waiting else FIELD_RULES[self.kind].format(**fill),
            moved_example="" if waiting else ', ' + (f'"offer": {self.offer}, ' if self.kind == "number" else "" if self.driven else '"mood_change": 0, "offer": null, ') + '"agreed": false, "number": null, "failed": false',
            heard_example=('"player_asked": null, "player_accepts": false, ' if self.kind == "number" else "") + ('"tone": "fine", ' + ("" if waiting else '"push": "none", ') if self.driven else ""),
            lines_rule=("one line, or two when a second character reacts. who is one of: " + ", ".join(self.tags.values())
                        + ". " + s.get("second", "Only the character the player is talking to answers. The other stays silent unless spoken to, or adds one short reaction when something surprising is said."))
            if several else f'exactly one line, with who set to "{self.tags[first["id"]]}".').strip()))
        return [("system", label, text) for label, text in parts]

    def plan(self):
        """What this call tells the caller, and when, before anyone has played it: for the dashboard."""
        s, start = self.s, self._parts([])
        texts, locks = {text for _, _, text in start}, []
        for lock in self.locks.values():
            locks.append({"id": lock["id"], "news": lock["news"], "ask": lock["ask"], "no": lock["no"], "sure": lock.get("sure"), "words": lock.get("words"), "leak": lock.get("leak"),
                          "free": lock.get("free", True), "opens": lock.get("opens", []), "views": lock["views"], "before": lock.get("before")})
        return {"id": s["id"], "title": s["title"], "pack": s["pack"], "kind": self.kind, "caller": " and ".join(c["name"] for c in s["cast"]),
                "start": [[label, text] for _, label, text in start], "locks": locks,
                "after": [[label, text] for _, label, text in self._parts(list(self.locks)) if text not in texts and not label.startswith("Unlocked")] if locks else [],
                "turn": [["State note", self._note()], *([["State note, once it is unlocked", self._note({id: "" for id in self.locks})]] if locks else []),
                         ["Shape of the line, one is drawn", "\n".join(f"- {context.SHAPES[k]}" for k in context.WEIGHTS[context.manner(s)])]],
                "never": [[k, str(v)] for k, v in (("The goal the player sees", s["goal"]), ("The brief the player sees", s["brief"]), ("The player's side of the story", s["you"]),
                                                    ("The number to beat", s.get("target")), ("Words the caller must not say first", s.get("hide"))) if v is not None]}

    @property
    def system(self):
        """The instructions once everything has been said: for working out what older calls cost."""
        return "\n\n".join(text for _, _, text in self._parts(list(self.locks)))

    def _past(self):
        """The conversation so far: only words. Old notes and scores are not sent again."""
        return [(m["role"], "What they said" if m["role"] == "user" else "What the caller said", m["content"]) for m in self.history[-MAX_HISTORY:]]

    # ---- talking to the model ----

    def _ask(self, parts, max_tokens=400, temperature=0.8, schema=None, model=MODEL, purpose="reply", options=QUICK, why=""):
        """The model's JSON, and the usage record of this request. `parts` are (role, label, text): see context.py."""
        entry = self.trace.add("rewrite" if model == REWRITER and purpose == "reply" else purpose, model, parts, why, {"temperature": temperature}, turn=self.turn + (purpose == "reply"))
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

    def _turn(self, data, new=None, asked=""):
        """The model's answer as a turn. `new`: what the player's message told the caller, from _told."""
        opened = [*self.opened, *(new or {})]
        waiting = self._waiting(opened)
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
        heard = {"player_asked": whole(data.get("player_asked")), "player_accepts": data.get("player_accepts") is True} if self.kind == "number" else {}
        mood, offer = clamp(whole(data.get("mood_change")) or 0, -30, 15), whole(data.get("offer"))
        if self.driven:
            tone, push = data.get("tone") if data.get("tone") in TONES else "fine", data.get("push") if data.get("push") in PUSHES else "none"
            if waiting or (new and push in ("none", "plea", "bad")) or (push == "chat" and self.small < FREE_CHATS):      # saying what it is about is not a failed argument
                push = "chat"
            elif push == "chat":
                push = "none"
            if push == "plea":
                heard["complained"] = True
                push = "plea" if self._fair() and tone in ("fine", "warm") else "none"
            if push == "none" and "?" in asked and tone in ("fine", "warm") and self.small < FREE_CHATS and all(lock.get("free", True) for lock in self._closed_locks(opened)):
                push = "chat"      # asking after Papa's knee is not a failed argument, a few times
            if push in ("weak", "good", "great", "plea") and not new and any(not lock.get("free", True) for lock in self._closed_locks(opened)):
                push = "none"      # they are still hiding it: a good excuse is no step towards being forgiven
            if data.get("corrects") is True and tone != "rude":      # being misunderstood is the caller's mistake: it never costs the player
                tone = tone if tone == "warm" else "fine"
                push = "chat" if push in ("none", "bad") else push
            heard.update(tone=tone, push=push)
            mood = self._mood(tone, push)
            if heard.get("complained") and push == "none":
                mood = min(mood, PUSHES["none"])      # a sweet voice does not make up for complaining again
            if waiting and self.chats >= context.FREE_TALK:
                mood = min(mood, 0) + PUSHES["none"]      # they have been on the phone for a while and still do not know why
            if self.kind == "persuade":
                offer = self._convinced(push, opened)
        if waiting:
            data = {**data, "agreed": False, "failed": False}
        return {**({"told": new, "opened": opened, "waiting": waiting} if self.locks else {}), "means": clean(str(data.get("means") or ""))[:300], "corrects": data.get("corrects") is True, "heard": asked, **heard, "lines": lines, "mood_change": mood, "offer": offer, "agreed": data.get("agreed") is True,
                "number": whole(data.get("number")), "failed": data.get("failed") is True}

    # ---- how the level moves ----

    def _fair(self):
        """Whether a complaint may still help just now: no earlier one is waiting for a solid reason, and the player is not going round in circles."""
        return self.flat < STUCK and not self.owed

    def _mood(self, tone, push):
        """What a message does to the meter. The same nothing over and over wears a caller out faster."""
        return clamp(TONES[tone] + (max(-9, PUSHES["none"] * (self.flat + 1)) if push == "none" else PUSHES[push]), -30, 15)

    def _pace(self):
        """How far one good argument goes just now. `ease` belongs to the level. A player who is behind for this point in
        the call gets further with each good argument, so a slow start can still be won; a flat no never gets easier."""
        s = self.s
        turn = self.turn - min(self.chats, context.EXTRA_TURNS)
        done = self.offer / 100 if self.kind == "persuade" else abs(self.offer - s["open"]) / abs(s["target"] - s["open"]) if self._better(self.offer, s["open"]) else 0
        return s.get("ease", 1) * (1 + clamp(turn / s["max_turns"] - done, 0, 0.6))

    def _max_turns(self):
        return self.s["max_turns"] + min(self.chats, context.EXTRA_TURNS)

    def _convinced(self, push, opened=None):
        gain = CONVINCES[push]
        now = self.offer + round(gain * self._pace() if gain > 0 else gain)
        closed = self._closed_locks(self.opened if opened is None else opened)
        if closed:      # nobody says yes to something they have not been told about
            now = min(now, YES_AT - 1 if opened or self.opened else 40)
        return clamp(min(now, max(self.offer, YES_AT - 1)) if push == "plea" else now, 0, 95)      # nobody is won over by a complaint alone

    def _steps(self):
        """In a number call, the caller's number after a complaint, and after a weak, a good and a great argument."""
        s, up = self.s, 1 if self.s["better"] == "high" else -1
        whole_way = abs(s["target"] - s["open"])
        won = not self._better(s["target"], self.offer)      # past the target every step is a bonus, and smaller
        good = abs(s["limit"] - s["target"]) / 4 if won else whole_way / GOOD_STEPS * self._pace()
        unit = 500 if whole_way >= 5000 else 100 if whole_way >= 1000 else 5 if whole_way >= 50 else 1
        token = unit if s.get("unit") == "rupees" and not self.pleas and not won else 0      # a shopkeeper takes a little off for the first one
        least = {"plea": token, "weak": 0}
        return {push: self._within_limit(self.offer + up * max(least.get(push, unit), round(good * part / unit) * unit)) for push, part in STEPS.items()}

    def _note(self, new=None):
        """What the model is told before each thing the player says."""
        s, last = self.s, self.turn + 1 >= self._max_turns()
        opened = [*self.opened, *(new or {})]
        note = [f"{s['meter']}: {self.meter}/100. Turn {self.turn + 1} of {self._max_turns()}."]
        for id in new or {}:
            note.append(f"They have just told you {self.locks[id]['news']}. This is the first you have heard of it: react to that in your line.")
        if new and self.driven and not self._waiting(opened):
            note.append("Your shock is for the line only, never for push. Judge push by everything else in the same message: telling you honestly is \"weak\" by itself; with a reason, a detail that answers a worry of yours, an apology or an offer it is \"good\"; with two of those, \"great\". The news itself is never \"bad\" or \"none\", even if you hate it.")
        if self._waiting(opened):
            if self.meter + self._mood("rude", "chat") <= 0:
                note.append("If this message is rude, this is your last line: you end the call.")
            if self.chats >= context.FREE_TALK - 1 and (self.chats - context.FREE_TALK + 1) % 3 == 0:
                note.append("You have been chatting for a while. Ask them, in your own way, why they really called.")
            return "[" + " ".join(note + (["FINAL TURN."] if last else [])) + "]"
        if self.driven:
            if self.meter + self._mood("fine", "none") <= 0:
                note.append("You have run out of patience: unless this message gives you at least a weak reason" + (" or a fair complaint" if self._fair() else "") + ", politely said, this is your last line, and you end the call.")
            elif self.meter + self._mood("rude", "none") <= 0:
                note.append("If this message is rude, this is your last line: you end the call, " + ("sadly." if s.get("gentle") else "angrily."))
        elif self.meter <= 25:
            note.append("You have almost lost your hold on this one. One more refusal and you give up and end the call, angrily." if self.kind == "refuse"
                        else "You are close to ending this call. One more bad answer and you end it, loudly.")
        if self.kind == "number":
            unit, steps = s.get("unit", ""), self._steps()
            fair = "" if not self._fair() else f" If push is plea and the tone is fine or warm, you may come to {steps['plea']}, or hold with good humour." if steps["plea"] != self.offer else " If push is plea, hold, but with good humour."
            note.append(f"Your number on the table: {self.offer} {unit}. If push is none, chat or bad, it stays {self.offer}. If push is weak, your new number is {steps['weak']}; if good, {steps['good']}; if great, {steps['great']}.{fair}")
        elif self.kind == "persuade":
            ready = [push for push in ("weak", "good", "great") if self._convinced(push, opened) >= YES_AT]
            note.append(f"You are {self.offer}% convinced. " + ("Do not say yes yet, whatever they say." if not ready else
                        f"If push is {' or '.join(ready)}, you are convinced: say a clear yes now, in your own way, and set agreed to true. Otherwise do not say yes yet."))
            nag = next((lock["nag"] for lock in self._closed_locks(opened) if lock.get("nag")), None)
            if nag and self._convinced("good", list(self.locks)) >= YES_AT:
                note.append(nag)
        if self.driven and not self._fair():
            note.append("The player has not backed up what they said with a solid reason yet, so one more complaint without a reason gets nothing: push is plea, and you hold and show that it is wearing thin.")
        elif self.kind == "persuade":
            note.append("If push is plea, soften a little, but say what still bothers you.")
        if self.driven and self.flat >= STUCK and not last:
            note.append("The player is stuck. If this message gives you no reason either, let slip in character, as a question or a grumble, one concrete thing that would change your mind.")
        if last:
            note.append("FINAL TURN.")
        return "[" + " ".join(note) + "]"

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
        """What is wrong with a drafted reply, as a note asking for it again, or None. The words are what the player hears,
        so a reply whose words break the level is written again: a number cannot be corrected behind the caller's back."""
        unit, table, push = self.s.get("unit", ""), self.offer, turn.get("push")
        leak = self._leak(turn, heard)
        if leak:
            return f'Your last draft brought up "{leak}". They have never told you anything about that, so you cannot know it. Answer only what they said, without it.'
        if (turn.get("misread") or 0) >= MISREAD_AT:
            return (f'Your last draft misunderstood them, or blamed them for something they did not do. It said: "{self._spoken(turn)}" Read their words again, slowly: "{heard}" Is it about the past or still to come? Who did what? Is there a "not"? Are they asking or correcting you? '
                    "Write means again from their words alone, and then a line that answers exactly that, with no complaint about when or how they told you unless they really hid it. If you had it wrong earlier in the call, say so and let it go.")
        if self.kind == "number" and None not in (turn["offer"], table) and not self._accepted(turn):
            steps = self._steps()
            if turn.get("reported") is not None and turn["offer"] == table:
                # It reported a new number that nobody could hear in the line: no number at all, or number words that do not
                # add up ("ढाई सात हज़ार" for 27,000). If it still cannot be heard the second time, the old number stays.
                return f"Your last draft reported an offer of {turn['reported']} {unit}, but your lines did not say that number clearly. Your number on the table is {table} {unit}. If you are moving to a new number, your lines must say it in digits. If you are not moving, offer stays {table}."
            if self._went_back(turn):
                return f"Your last draft went back to {turn['offer']} {unit}. You already offered {table} {unit} and cannot take it back. Say {steps[push] if push in STEPS else table}, or hold at {table}."
            asked = turn.get("player_asked")
            if asked is not None and self._better(asked, table) and self._better(turn["offer"], asked):
                return f"The player asked for only {asked} {unit}, and your last draft offered them {turn['offer']}. Nobody gives more than they are asked for. Say yes to {asked} {unit}: offer is {asked}, agreed is true, number is {asked}."
            if self._better(turn["offer"], steps["great"]):      # "30 days? That is padding", reported as an offer of 30
                step = steps.get(push, table)
                return f"Your last draft put {turn['offer']} {unit} on the table, which is far too much to give at once. " + (f"Your new number is {step}: say it in digits, and offer is {step}." if step != table else f"Hold at {table}: offer is {table}.")
            if push == "plea" and self._better(turn["offer"], steps["plea"]) and not self._closed(turn, table):
                return f"The player only complained, politely. That is worth {steps['plea']} {unit} at most: " + (f"say {steps['plea']} in digits, or hold at {table}." if steps["plea"] != table else f"hold at {table}, with good humour.")
            if push in ("none", "chat", "bad") and self._better(turn["offer"], table) and not self._closed(turn, table):
                return f"The player gave you no reason to move, so you do not move: hold at {table} {unit} and say why."
            if push in ("good", "great") and turn["offer"] == table and steps[push] != table and not self._closed(turn, table):
                return f"The player gave you a {push} argument, so you must give ground now: your lines say your new number, {steps[push]} {unit}, in digits, and offer is {steps[push]}."
        if self.kind == "persuade" and not turn["failed"] and not turn.get("waiting"):
            if turn["agreed"] and turn["offer"] < YES_AT:
                return "Your last draft said yes. You are not convinced yet: do not say yes. Set agreed to false, react to what the player said, and raise the one doubt you still have."
            if not turn["agreed"] and turn["offer"] >= YES_AT:
                return "You are convinced now. Say a clear yes in your own way, with no new condition or question, and set agreed to true."
        again = self._repeats(turn)
        if again:
            return f'Your last draft used words you have already said on this call: "{again}". Say something new that answers the player\'s last message, without that phrase. Keep the same number, if you named one.'
        return None

    def opening(self):
        """The first thing the player hears. Written fresh when earlier calls matter."""
        start = "[The call starts now. Open it." + (f" Your lines say your opening number, {self.offer} {self.s.get('unit', '')}." if self.kind == "number" else "") + "]"
        turn = {**({"player_asked": None, "player_accepts": False} if self.kind == "number" else {}),
                "lines": [dict(l) for l in self.s["opening"]], "mood_change": 0, "offer": self.offer,
                "agreed": False, "number": None, "failed": False}
        if self.carry:
            try:
                data, _ = self._ask([*self._parts([]), ("user", "Start of the call", start)], schema=self.schema, purpose="opening", why="Written fresh, because earlier calls matter")
                turn["lines"] = self._proper(self._turn(data))["lines"]
            except Exception:
                pass
        self._remember("[The call connects.]", turn)
        return turn

    def think(self, heard):
        """Write the reply to what the player said. Changes nothing: the reply may be dropped."""
        new = self._told(heard) if self.locks else {}
        opened = [*self.opened, *new]
        waiting, now = self._waiting(opened), None
        schema = self.waiting_schema if waiting else self.schema
        last = [("user", "State note, this turn only", self._note(new))]
        if self.turn + 1 < self._max_turns():
            shape, spoke = context.SHAPES[context.shape(self.s, self.seed, self.turn + 1)], [m["content"] for m in self.history if m["role"] == "assistant"][-2:]
            if len(spoke) == 2 and all('?"}]' in m for m in spoke):
                shape = "Your last two lines were questions, and it is starting to sound like an interview. This line is a statement."
            last.append(("user", "Shape of the line, this turn only", f"[{shape} Skip this if it does not fit, or if the note above needs you to say something else.]"))
        if self.s.get("lang", "hi-IN") == "hi-IN":      # the language of the next line only
            now = language.bands(self.s["cast"], language.follow(self.mix, heard))
            last.append(("user", "Language, this turn only", language.instruction(self.s["cast"], now)))
            schema = language.schema(schema, now)
        last.append(("user", "What they just said", f"They said: {heard}" + ("" if waiting or not self.driven else "\n\n[First tone and push, judged only from those words. Then your line.]")))
        system = self._parts(opened)
        if now and set(now.values()) == {"english"}:
            system = [(role, label, text.replace(language.RULE, language.ENGLISH_RULE)) for role, label, text in system]
        parts = [*system, *self._past(), *last]

        def write(extra=None, why=""):
            data, used = self._ask([*parts, ("user", "Why it was asked again", f"[{extra}]")] if extra else parts, schema=schema, why=why)
            return self._review(heard, self._proper(self._in_language(self._turn(data, new, heard), now, heard))), used

        turn, used = write()
        wrong = self._wrong(turn, heard)
        if wrong:
            first, spent = turn, used
            try:
                turn, used = write(f"{wrong} Write the whole reply again.", "The first draft broke a rule")
            except Exception:
                turn, used = first, spent     # a flawed line is better than none
            if (first.get("misread") or 0) >= MISREAD_AT and (turn.get("misread") or 0) > first["misread"] and not self._leak(first, heard):
                turn, used = first, spent     # both misunderstood: the one that did so less
            if self._leak(turn, heard):       # but not one that gives away what they cannot know
                who = turn["lines"][0]["who"]
                turn["lines"] = [{"who": who, "say": SAFE[self.s.get("lang", "hi-IN")].replace("{gone}", "रहा" if self.cast[who].get("gender") == "m" else "रही")}]
                turn["agreed"] = turn["failed"] = False
            if self.kind == "number" and None not in (turn["offer"], self.offer) and not self._accepted(turn) and (
                    self._went_back(turn) or self._better(turn["offer"], self._steps()["great"])):
                turn["offer"] = self.offer    # whatever it says, the number on the table never gets worse, and never leaps
            if self.kind == "persuade" and turn["agreed"] and turn["offer"] < YES_AT / 2:
                turn["agreed"] = False        # one nice sentence does not win a level
        if self._accepted(turn) and self._went_back(turn):
            # "Done." to 25,000, answered with "28,000 is final". A caller may put the price back up, that is part of
            # the haggle, but not in reply to the player taking it: ask once more, and hold the number if it does it again.
            unit, opinion = self.s.get("unit", ""), {k: turn.get(k) for k in ("judge", "took")}
            data, used = self._ask([*parts, ("user", "Why it was asked again", f"[The player has just accepted your offer of {self.offer} {unit}. An accepted offer cannot be withdrawn: it is a deal at {self.offer} {unit}. Confirm it.]")],
                                   schema=schema, why="It took back an offer the player had accepted")
            turn = {**self._proper(self._in_language(self._turn(data, new), now, heard)), **opinion, "player_accepts": True}
            if self._went_back(turn):
                turn["offer"] = self.offer
        if self.locks and self._closed_locks(opened):
            turn["agreed"] = False       # nobody can agree to what they have not been told
        if self._accepted(turn) and turn["mood_change"] < 0:
            turn["mood_change"] = 0      # taking the number on the table cannot cost patience
        if self.kind == "number" and -15 < turn["mood_change"] < 0 and None not in (turn["offer"], self.offer) and self._better(turn["offer"], self.offer):
            turn["mood_change"] = 0      # what the player said moved the number, so it worked. Rudeness (-15 or worse) still costs
        used["draft"] = turn
        return turn, heard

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
        if self.kind == "number" and turn.get("player_asked") is not None and not spoken.says(heard, turn["player_asked"]) \
                and self.offer in self._named(heard):
            turn["player_asked"] = self.offer      # "हाँ, 2 features डाल देता हूँ" to her two, reported as asking for none
        reading = {}
        check = threading.Thread(target=lambda: reading.update(misread=self._misread(heard, turn)), daemon=True)
        check.start()
        turn.update(self._judge(heard, turn))
        check.join(2)
        turn.update(reading)
        stands = turn.pop("stands", None) or {}
        if self.kind != "number":
            return turn
        if turn.get("player_asked") is not None and (turn.get("took") or 0) >= 0.9 and not spoken.says(heard, turn["player_asked"]):
            turn["player_asked"] = None            # the judge is sure they took the number, and they named no other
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
        if (took or 0) >= 0.9 and spoken.says(turn.get("heard", ""), self.offer):      # "ठीक है, दो दिन में कर दूँगा": they said the number themselves
            return True
        if took is None:
            return bool(turn.get("player_accepts"))
        if turn.get("player_accepts"):
            return took >= 0.2
        return took >= 0.9 and not self._better(self.s["target"], self.offer)

    def _misread(self, heard, turn):
        """How likely it is, 0 to 1, that a drafted reply misunderstands the player. None on a scam call, where twisting
        their words is the caller's trade, or when the judge does not answer."""
        if self.client is None or self.kind == "refuse":
            return None
        state = "\n".join([*(f"{who}: {text}" for who, text in self.transcript[-4:]), f"PLAYER'S LAST MESSAGE: {heard}", *([f"WHAT THAT MEANS: {turn['means']}"] if turn.get("means") else []), f"REPLY: {self._spoken(turn)}"])
        entry = self.trace.add("judge", JUDGE, [("state", "What the judge reads", state), ("question", "What it is asked", JUDGE_MISREAD["instructions"] + "\n\nAlso: " + JUDGE_UNFAIR["instructions"])], why="Did the caller misunderstand the player?", turn=self.turn + 1)
        try:
            answer = self.client.decisions.create(model=JUDGE, state=state, questions={"misread": JUDGE_MISREAD, "unfair": JUDGE_UNFAIR}, request_options={"timeout_in_seconds": 1.5, "max_retries": 0})
            sure = {k: round(float(a.noul), 3) for k, a in answer.answers.items()}
            self.trace.done(entry, json.dumps(sure), self.usage.judge(JUDGE, answer.usage))
            return max(sure.values())
        except Exception as error:
            self.trace.done(entry, None, error=str(error)[-200:])
            return None

    def _judge(self, heard, turn):
        """A second model's opinion, 0 to 1, on what can end the call in this turn. `judge`: a deal in a number call,
        giving in on a scam call. `took`, number calls only: the player accepted the number on the table. Each is None
        when there is no opinion: another kind of call, or the judge did not answer in time.

        The model that plays the caller also reports these, but it is busy acting: it has said yes out loud and not
        reported it, and reported a deal that was only a counter-offer. See _closed and _failed for how the two are weighed.
        """
        if self.client is None or self.kind not in ("number", "refuse"):
            return {"judge": None, "took": None} if self.kind == "number" else {"judge": None}
        name, reply = self.s["cast"][0]["name"], " ".join(line["say"] for line in turn["lines"])
        last = " ".join(text for who, text in self.transcript[-1:] if who != "Player")
        if self.kind == "number":
            unit = self.s.get("unit", "")
            earlier = f"Earlier the player asked for {self.asked} {unit}. " if self.asked is not None else ""
            table = f"Caller ({name}): {last}\nThe caller's offer on the table: {self.offer} {unit}.\nPlayer: {heard}"
            # Two questions, two states: whether the player accepted must not be coloured by what the caller says next.
            asks = {"judge": (f"{earlier}{table}\nCaller ({name}): {reply}", JUDGE_DEAL), "took": (table, JUDGE_TOOK)}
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
        self._remember(said, turn)
        self.meter = clamp(self.meter + turn["mood_change"], 0, 100)
        closed = self.kind == "number" and self._closed(turn, self.offer)
        if self.kind == "number" and self.meter <= 0 and None not in (turn["offer"], self.offer) and self._better(turn["offer"], self.offer):
            self.meter = 5      # nobody hangs up in a rage while offering a better number: the call goes on, one step from the end
        self.opened = turn.get("opened", self.opened)
        if turn.get("waiting"):
            self.chats += 1
        elif turn.get("push") == "chat" and not turn.get("told"):
            self.small += 1
        self.flat = self.flat + 1 if turn.get("push") in ("none", "bad") else self.flat if turn.get("push") in ("plea", "chat") else 0
        if turn.get("push") == "plea":
            self.pleas, self.owed = self.pleas + 1, True
        elif turn.get("push") in ("good", "great"):
            self.owed = False
        self.words += len(heard.split())
        self.mix = language.follow(self.mix, heard)
        if turn.get("player_asked") is not None:
            self.asked = turn["player_asked"]
            self.first_ask = self.first_ask or {"turn": self.turn, "words": self.words}
        if turn["offer"] is not None and self.kind != "stall" and not (closed and self._went_back(turn)):      # a number the player has taken stays
            self.offer = clamp(turn["offer"], 0, 100) if self.kind == "persuade" else turn["offer"]
        if self._failed(turn):
            self.over = "failed"
        elif closed:
            self.deal, self.over = self._within_limit(turn["number"] if turn["agreed"] and turn["number"] is not None else self.offer), "deal"
        elif turn["agreed"] and self.kind == "persuade":
            self.offer, self.over = 100, "deal"
        elif self.meter <= 0:
            self.over = "rage"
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
            elif reason == "hung_up" and self.turn:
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
        if reason == "hung_up" and not out["won"]:
            out.update(verdict="You hung up", detail=s["goal"])
        words = s.get("endings", {}).get("won" if out["won"] else reason)      # some calls word their own endings
        if words:
            out.update(verdict=words[0], detail=words[1])
        return out

    def debrief(self, result):
        """A short coaching note. Returns None if it cannot be written."""
        if self.turn == 0:
            return None
        transcript = "\n".join(f"{who}: {text}" for who, text in self.transcript)
        outcome = f"{'WON' if result['won'] else 'LOST'}. {result.get('verdict', '')}. {result.get('detail', '')}"
        extra = ("This was a practice scam call: the caller was a fraudster. Name the pressure trick used (fear, authority, urgency or secrecy). "
                 "The right moves are to refuse, share no code or number, hang up, and then call the bank's own number or 1930. "
                 "try_saying must be one firm refusal that ends the call.\n\n") if self.kind == "refuse" else ""
        parts = [("system", "Coach's instructions", DEBRIEF.format(you=self.s["you"], goal=self.s["goal"], outcome=outcome, extra=extra,
                                                                   language=LANGUAGES[self.s.get("lang", "hi-IN")][0]) + "\n\n" + gender.COACH[self.player]),
                 ("user", "The whole call", f"Transcript:\n{transcript}\n\nWrite the coaching note now.")]
        try:
            data, _ = self._ask(parts, max_tokens=700, temperature=0.6, schema=DEBRIEF_SCHEMA, model=COACH_MODEL, purpose="coach", options={"timeout_in_seconds": 20, "max_retries": 1})
            note = {k: clean(data.get(k, ""))[:300] for k in DEBRIEF_FIELDS}
            return note if len(note["headline"]) > 3 else None
        except Exception:
            return None

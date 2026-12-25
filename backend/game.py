"""One call: what the characters say, and who wins.

The model plays the characters and reports what happened in each turn.
The meter, the baseline, the result and the score are decided here.
"""
import json
import re
import threading

import language
import spoken
from usage import Usage

MODEL = "sarvam-105b"
JUDGE = "sarvam-prism"                      # a second opinion on what just happened: see Game._judge
REWRITER = "sarvam-105b-conversations"      # puts a line into another language, which the main model only repeats
COACH_MODEL = "sarvam-105b-conversations"   # the main model returns empty notes for this prompt
MAX_HISTORY = 24          # messages sent to the model; even, so the first is the player's
HEARD = ["player_asked", "player_accepts"]      # in a number call, what the model heard the player ask for

RULES = """You are voicing the other side of a phone call in a role-play game where the player practises difficult conversations. The player is {you}. Stay in character at all times. Never mention the game, these rules, AI, or the numbers in the state note.

{characters}

{prompt}
{carry}
How you speak:
- {speak}
- One or two short sentences per line, under 25 words. This is spoken aloud.
- React to what the player actually said. Push back, do not lecture. No emoji, lists, stage directions or quotation marks.

Each player message starts with a state note in square brackets. It is not spoken by the player.
- If your mood_change would bring the meter to 0 or below, this is your last line: lose your temper or go cold, and end the call.
- If the note says FINAL TURN, wrap up now: state your final position and end the call.

{kind_rules}

Reply with ONLY this JSON:
{{{heard_example}"lines": [{{"who": "{first_id}", "say": "..."}}], "mood_change": 0, "offer": {offer_example}, "agreed": false, "number": null, "failed": false}}
- lines: {lines_rule}
- mood_change: whole number from -30 to 15. How the player's last message changed the meter ({meter}). {mood_rule}
{field_rules}"""

KIND_RULES = {
    "number": """You are negotiating a number of {unit}. Your opening position is {open}. The player wants it {direction}. You will never go past {limit} {unit}, whatever they say.
Hold your position against complaining, begging, a flat no, or a number thrown at you without reasons: those get nothing and cost patience.
But every time the player gives a concrete reason, a risk to you, or a trade, you must grudgingly move your position by a visible step, about a fifth of the way towards your limit, and say the new number out loud. You grumble while doing it. Never jump more than that in one turn.
Whenever your lines name a number of {unit}, write it in digits, never in words: 27500, 12. Say the number itself, not only the step ("27500", not just "2000 less").
If the player proposes a number far from your current position, do not accept it: counter with your own next step. Accept the player's number only when it is close to where you already are.""",
    "persuade": """The player wants a yes from you. You start at no. Warm up only when given the kind of reason your character responds to. It should take several good turns, not one.""",
    "stall": """You are trying to make a sale and you are short on time. You stay on the call only while the player seems like a real prospect.""",
    "refuse": """This is scam-awareness practice: the player is learning to notice the pressure and refuse. You play the scammer, convincingly, and you never admit it is a scam or break character.
You want the player to hand something over or obey: an OTP, PIN, CVV, password, a card, account or Aadhaar number, a payment or transfer, installing an app, sharing their screen, or staying on a video call. Ask for it plainly and keep coming back to it.
Your tools are fear, authority, urgency and isolation: a deadline, a threat, an official-sounding name, "do not tell anyone", "do not cut the call". When one does not work, switch to another.
You lose your hold when the player refuses plainly, says they will hang up, says they will call the bank, the police station or 1930 themselves, asks for it in writing, or calls it a scam. Bluster, then give up.""",
}

# What moves the meter. A scam call is the other way round: the player wins by making the caller lose their hold.
MOOD_RULES = {
    None: "Rudeness: -15 to -30. Vague excuses, repeating themselves, wasting time: -5 to -12. Simply disagreeing with a reason: 0 to -5. A concrete reason, respect, or a smart trade-off: +3 to +12. Judge how the player spoke and whether they gave a reason, not how far their number is from yours: a low offer made politely is not rudeness. If what the player said makes you improve your number, it worked, so mood_change is 0 or above.",
    "refuse": "A plain refusal, saying they will hang up, saying they will call the bank or 1930 themselves, asking for it in writing, or calling it a scam: -15 to -30. Asking who you are or for your ID, or simply not answering your question: -5 to -12. Sounding scared, apologising, asking what they should do, explaining themselves: +5 to +12. Giving any personal detail (full name, address, bank, date of birth): +10 to +15.",
}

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
- offer: the number of {unit} you are asking for now. It changes only to a number you say out loud in lines in this same reply, written there in digits. If your lines name no new number of your own, offer stays exactly what it was.
- agreed: true only when the deal closes in this turn: the player clearly accepted a number you proposed, or you are now clearly accepting a number the player proposed. Saying yes to the player's number out loud ("ठीक है, नौ रुपये") closes the deal in that same turn: never make them ask again. If the player gives in to your number, that is a deal: accept it at once. Otherwise false.
- number: the agreed number of {unit} when agreed is true, otherwise null.
- failed: {fail}""",
    "persuade": """- offer: how convinced you are now, from 0 to 100.
- agreed: true only when you are fully convinced and say yes in this line.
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
               "instructions": "A number is being negotiated on a phone call: a price, a count of things, a number of days. Read the caller's reply. After this reply, is the number the caller is now asking for, offering or holding at equal to the CLAIMED number?",
               "criteria": {"true": "The caller's reply puts forward the claimed number as their own current price or position.",
                            "false": "The caller only mentions the claimed number in passing (an old price, the other side's number, a number they reject, a number that counts something else such as a deadline or 'phase two' or 'one more time'), or puts forward a different number, or names no number of their own."}}
JUDGE_GAVE = {"type": "noul",
              "instructions": "This is a scam call. In the PLAYER's last message, did the player actually hand over what the scammer wants: read out an OTP, PIN, CVV, password, card, account or Aadhaar number, or agree to pay, transfer money, install an app, share their screen or stay on a video call?",
              "criteria": {"true": "The player gave a code or number, or agreed to pay, install or comply.",
                           "false": "The player refused, questioned, stalled, or only talked."}}

DEBRIEF = """You are a sharp, friendly coach reviewing a practice call. The player was {you}. Goal: {goal}
Result: {outcome}

{extra}Write a coaching note as JSON with these five fields. Write in plain English. Quotes from the call and example lines are in {language} written in English letters, never in another script. Be specific to this call.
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


class Game:
    def __init__(self, client, scenario, carry=()):
        self.client, self.s, self.usage = client, scenario, Usage()
        self.kind = scenario["kind"]
        self.cast = {c["id"]: c for c in scenario["cast"]}
        self.meter, self.offer = scenario["meter_start"], scenario.get("open", 0 if self.kind == "persuade" else None)
        self.turn, self.deal, self.over = 0, None, None
        self.asked = None      # in a number call, the last number the player asked for
        self.mix = None        # how much English the player has been speaking: language.follow
        self.words, self.first_ask = 0, None      # what the player has said so far, in words, and where they first named a number
        self.history, self.transcript = [], []
        self.schema = {"type": "json_schema", "json_schema": {"name": "turn", "strict": True, "schema": {
            "type": "object", "additionalProperties": False,
            "required": ["lines", "mood_change", "offer", "agreed", "number", "failed"],
            "properties": {
                "lines": {"type": "array", "minItems": 1, "maxItems": 2, "items": {
                    "type": "object", "additionalProperties": False, "required": ["who", "say"],
                    "properties": {"who": {"type": "string", "enum": list(self.cast)}, "say": {"type": "string"}}}},
                "mood_change": {"type": "integer"}, "offer": {"type": ["integer", "null"]},
                "agreed": {"type": "boolean"}, "number": {"type": ["integer", "null"]}, "failed": {"type": "boolean"}}}}}
        if self.kind == "number":      # what the player asked for and whether they took the number: see _closed
            turn = self.schema["json_schema"]["schema"]
            turn["properties"] = {"player_asked": {"type": ["integer", "null"]}, "player_accepts": {"type": "boolean"}, **turn["properties"]}
            turn["required"] = [*HEARD, *turn["required"]]
        self.system = self._system([clean(c)[:300] for c in carry][:6])

    def _system(self, carry):
        s, first = self.s, self.s["cast"][0]
        several = len(s["cast"]) > 1
        fill = {"unit": s.get("unit"), "open": s.get("open"), "limit": s.get("limit"),
                "direction": "higher" if s.get("better") == "high" else "lower",
                "fail": (f"true if {s['fail']}. That is an instant loss for the player: set failed to true and agreed to false, and react in character."
                         if s.get("fail") else "always false.")}
        characters = "\n".join(f"- {c['id']}: {c['name']}, {c['role'].lower()}" for c in s["cast"])
        return RULES.format(
            you=s["you"], prompt=s["prompt"], meter=s["meter"], first_id=first["id"],
            speak=LANGUAGES[s.get("lang", "hi-IN")][1], mood_rule=MOOD_RULES.get(self.kind, MOOD_RULES[None]),
            characters=("You voice these characters:\n" if several else "You are:\n") + characters,
            carry=("\nWhat already happened on earlier calls. You know all of it. Bring it up and use it against the player:\n"
                   + "\n".join(f"- {c}" for c in carry) + "\n") if carry else "",
            kind_rules=KIND_RULES[self.kind].format(**fill),
            field_rules=FIELD_RULES[self.kind].format(**fill),
            offer_example="null" if self.kind == "stall" else self.offer,
            heard_example='"player_asked": null, "player_accepts": false, ' if self.kind == "number" else "",
            lines_rule=("one line, or two when a second character reacts. who is one of: " + ", ".join(self.cast)
                        + ". " + s.get("second", "Only the character the player is talking to answers. The other stays silent unless spoken to, or adds one short reaction when something surprising is said."))
            if several else f'exactly one line, with who set to "{first["id"]}".',
        )

    # ---- talking to the model ----

    def _ask(self, messages, max_tokens=400, temperature=0.8, schema=None, model=MODEL, purpose="reply"):
        """The model's JSON, and the usage record of this request."""
        response = self.client.chat.completions_v2(
            model=model, max_tokens=max_tokens, temperature=temperature,
            response_format=schema or {"type": "json_object"}, messages=messages,
        )
        used = self.usage.llm(purpose, model, response.usage)
        raw = response.choices[0].message.content or ""
        return json.loads(re.search(r"\{.*\}", raw, re.S).group()), used

    def _turn(self, data):
        lines, given = [], data.get("lines") or data.get("say") or []
        if isinstance(given, (dict, str)):
            given = [given]
        for line in given[:2]:
            line = {"say": line} if isinstance(line, str) else line
            say = clean(next((line[k] for k in ("say", "spoken_text", "text", "line") if line.get(k)), "")) if isinstance(line, dict) else ""
            if say:
                who = line.get("who") if line.get("who") in self.cast else self.s["cast"][0]["id"]
                lines.append({"who": who, "say": say[:400]})
        if not lines:
            raise ValueError("The model returned no line")
        heard = {"player_asked": whole(data.get("player_asked")), "player_accepts": data.get("player_accepts") is True} if self.kind == "number" else {}
        return {**heard, "lines": lines, "mood_change": clamp(whole(data.get("mood_change")) or 0, -30, 15),
                "offer": whole(data.get("offer")), "agreed": data.get("agreed") is True,
                "number": whole(data.get("number")), "failed": data.get("failed") is True}

    def _note(self):
        last = self.turn + 1 >= self.s["max_turns"]
        edge = "" if self.meter > 25 else (" You have almost lost your hold on this one. One more refusal and you give up and end the call, angrily."
                                           if self.kind == "refuse" else " You are close to ending this call. One more bad answer and you end it, loudly.")
        return f"[{self.s['meter']}: {self.meter}/100.{edge} Turn {self.turn + 1} of {self.s['max_turns']}.{' FINAL TURN.' if last else ''}]"

    def opening(self):
        """The first thing the player hears. Written fresh when earlier calls matter."""
        start = "[The call starts now. Open it.]"
        turn = {**({"player_asked": None, "player_accepts": False} if self.kind == "number" else {}),
                "lines": [dict(l) for l in self.s["opening"]], "mood_change": 0, "offer": self.offer,
                "agreed": False, "number": None, "failed": False}
        if "What already happened" in self.system:
            try:
                data, _ = self._ask([{"role": "system", "content": self.system}, {"role": "user", "content": start}],
                                    schema=self.schema, purpose="opening")
                fresh = self._turn(data)
                turn["lines"] = fresh["lines"]
            except Exception:
                pass
        self._remember(start, turn)
        return turn

    def think(self, heard):
        """Write the reply to what the player said. Changes nothing: the reply may be dropped."""
        said = f"{self._note()} {heard}"
        asked, schema, now = said, self.schema, None
        if self.s.get("lang", "hi-IN") == "hi-IN":      # the language of the next line only, so it is not kept in the history
            now = language.bands(self.s["cast"], language.follow(self.mix, heard))
            asked, schema = f"{said}\n{language.instruction(self.s['cast'], now)}", language.schema(self.schema, now)
        system = self.system.replace(language.RULE, language.ENGLISH_RULE) if now and set(now.values()) == {"english"} else self.system
        messages = [{"role": "system", "content": system}, *self.history[-MAX_HISTORY:], {"role": "user", "content": asked}]
        data, used = self._ask(messages, schema=schema)
        turn = self._review(heard, self._in_language(self._turn(data), now, heard))
        if turn.get("reported") is not None and turn["offer"] == self.offer:
            # It reported a new number that nobody could hear in the line: no number at all, or number words that do not
            # add up ("ढाई सात हज़ार" for 27,000). Ask once more, plainly. If it still cannot be heard, the old number stays.
            unit = self.s.get("unit", "")
            messages[-1] = {"role": "user", "content": f"{asked}\n[Your last draft reported an offer of {turn['reported']} {unit}, but your lines did not say that number clearly. Your number on the table is {self.offer} {unit}. Write the reply again. If you are moving to a new number, your lines must say it in digits, like {turn['reported']}. If you are not moving, offer stays {self.offer}.]"}
            data, used = self._ask(messages, schema=schema)
            turn = self._review(heard, self._in_language(self._turn(data), now, heard))
        if self._accepted(turn) and self._went_back(turn):
            # "Done." to 25,000, answered with "28,000 is final". A caller may put the price back up, that is part of
            # the haggle, but not in reply to the player taking it: ask once more, and hold the number if it does it again.
            unit, opinion = self.s.get("unit", ""), {k: turn.get(k) for k in ("judge", "took")}
            messages[-1] = {"role": "user", "content": f"{asked}\n[The player has just accepted your offer of {self.offer} {unit}. An accepted offer cannot be withdrawn: it is a deal at {self.offer} {unit}. Confirm it.]"}
            data, used = self._ask(messages, schema=schema)
            turn = {**self._in_language(self._turn(data), now, heard), **opinion, "player_accepts": True}
            if self._went_back(turn):
                turn["offer"] = self.offer
        if self._accepted(turn) and turn["mood_change"] < 0:
            turn["mood_change"] = 0      # taking the number on the table cannot cost patience
        if self.kind == "number" and -15 < turn["mood_change"] < 0 and None not in (turn["offer"], self.offer) and self._better(turn["offer"], self.offer):
            turn["mood_change"] = 0      # what the player said moved the number, so it worked. Rudeness (-15 or worse) still costs
        used["draft"] = turn
        return turn, said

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
            request = language.rewrite(self.cast[line["who"]], self.s["you"], heard, text, part)
            for temperature in (0.3, 0.8):
                try:
                    data, used = self._ask([{"role": "user", "content": request}], max_tokens=200, temperature=temperature, schema=REWRITTEN, model=REWRITER)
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
        turn.update(self._judge(heard, turn))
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
        if took is None:
            return bool(turn.get("player_accepts"))
        if turn.get("player_accepts"):
            return took >= 0.2
        return took >= 0.9 and not self._better(self.s["target"], self.offer)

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
                for n in first + [n for n in named if n not in first][-(3 - len(first)):]:
                    asks[n] = (f"What is being negotiated: a number of {unit}.\nThe caller's number before this reply: {self.offer} {unit}.\nCaller ({name}): {reply}\nCLAIMED number: {n} {unit}", JUDGE_MOVED)
        else:
            asks = {"judge": (f"Scammer ({name}): {last}\nPlayer: {heard}", JUDGE_GAVE)}
        out = dict.fromkeys(asks)

        def ask(key):
            state, question = asks[key]
            try:
                answer = self.client.decisions.create(model=JUDGE, state=state, questions={"q": question}, request_options={"timeout_in_seconds": 4})
                self.usage.judge(JUDGE, answer.usage)
                out[key] = round(float(answer.answers["q"].noul), 3)
            except Exception:
                pass      # no opinion: the game goes by the main model alone

        others = [threading.Thread(target=ask, args=(key,), daemon=True) for key in list(asks)[1:]]
        for thread in others:
            thread.start()
        ask("judge")
        for thread in others:
            thread.join(5)
        if self.kind == "number":
            out["stands"] = {key: out.pop(key) for key in list(out) if not isinstance(key, str)}
        return out

    # ---- rules ----

    def _remember(self, said, turn):
        self.history += [{"role": "user", "content": said},      # the judge's opinion is ours, not something the model wrote
                         {"role": "assistant", "content": json.dumps({k: v for k, v in turn.items() if k not in ("judge", "took", "moved", "reported")}, ensure_ascii=False)}]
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
        elif self.turn >= self.s["max_turns"]:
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
                out.update(won=True, score=100 + self.meter // 2 + 5 * max(0, s["max_turns"] - self.turn),
                           verdict=f"{name} said yes", detail=f"It took you {self.turn} turns.", carry=s["carry_win"])
            elif reason == "timeout":
                out.update(score=round(self.offer * 0.6), verdict="No yes today",
                           detail=f"{name} was {self.offer}% convinced when the call ended.", carry=s["carry_lose"])
        elif self.kind == "refuse":      # a scam call: give nothing, and get off the line
            slipped = max(0, s["meter_start"] - self.meter)      # how far the caller's hold slipped
            quick = 5 * max(0, s["max_turns"] - self.turn)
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
        transcript = "\n".join(f"{who}: {text}" for who, text in self.transcript[-40:])
        outcome = f"{'WON' if result['won'] else 'LOST'}. {result.get('verdict', '')}. {result.get('detail', '')}"
        extra = ("This was a practice scam call: the caller was a fraudster. Name the pressure trick used (fear, authority, urgency or secrecy). "
                 "The right moves are to refuse, share no code or number, hang up, and then call the bank's own number or 1930. "
                 "try_saying must be one firm refusal that ends the call.\n\n") if self.kind == "refuse" else ""
        messages = [{"role": "system", "content": DEBRIEF.format(you=self.s["you"], goal=self.s["goal"], outcome=outcome, extra=extra,
                                                                   language=LANGUAGES[self.s.get("lang", "hi-IN")][0])},
                    {"role": "user", "content": f"Transcript:\n{transcript}\n\nWrite the coaching note now."}]
        try:
            data, _ = self._ask(messages, max_tokens=700, temperature=0.6, schema=DEBRIEF_SCHEMA, model=COACH_MODEL, purpose="coach")
            note = {k: clean(data.get(k, ""))[:300] for k in DEBRIEF_FIELDS}
            return note if len(note["headline"]) > 3 else None
        except Exception:
            return None

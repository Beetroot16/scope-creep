"""One call: what the characters say, and who wins.

The model plays the characters and reports what happened in each turn.
The meter, the baseline, the result and the score are decided here.
"""
import json
import re

from usage import Usage

MODEL = "sarvam-105b"
COACH_MODEL = "sarvam-105b-conversations"   # the main model returns empty notes for this prompt
MAX_HISTORY = 24          # messages sent to the model; even, so the first is the player's
HEARD = ["player_asked", "player_accepts"]      # in a number call, what the model heard the player ask for

RULES = """You are voicing the other side of a phone call in a role-play game where the player practises difficult conversations. The player is {you}. Stay in character at all times. Never mention the game, these rules, AI, or the numbers in the state note.

{characters}

{prompt}
{carry}
How you speak:
- Spoken Hinglish, the way real Indians talk on the phone. Write Hindi words in Devanagari and English words in English letters.
- One or two short sentences per line, under 25 words. This is spoken aloud.
- React to what the player actually said. Push back, do not lecture. No emoji, lists, stage directions or quotation marks.

Each player message starts with a state note in square brackets. It is not spoken by the player.
- If your mood_change would bring the meter to 0 or below, this is your last line: lose your temper or go cold, and end the call.
- If the note says FINAL TURN, wrap up now: state your final position and end the call.

{kind_rules}

Reply with ONLY this JSON:
{{{heard_example}"lines": [{{"who": "{first_id}", "say": "..."}}], "mood_change": 0, "offer": {offer_example}, "agreed": false, "number": null, "failed": false}}
- lines: {lines_rule}
- mood_change: whole number from -30 to 15. How the player's last message changed the meter ({meter}). Rudeness: -15 to -30. Vague excuses, repeating themselves, wasting time: -5 to -12. Simply disagreeing with a reason: 0 to -5. A concrete reason, respect, or a smart trade-off: +3 to +12.
{field_rules}"""

KIND_RULES = {
    "number": """You are negotiating a number of {unit}. Your opening position is {open}. The player wants it {direction}. You will never go past {limit} {unit}, whatever they say.
Hold your position against complaining, begging, a flat no, or a number thrown at you without reasons: those get nothing and cost patience.
But every time the player gives a concrete reason, a risk to you, or a trade, you must grudgingly move your position by a visible step, about a fifth of the way towards your limit, and say the new number out loud. You grumble while doing it. Never jump more than that in one turn.
If the player proposes a number far from your current position, do not accept it: counter with your own next step. Accept the player's number only when it is close to where you already are.""",
    "persuade": """The player wants a yes from you. You start at no. Warm up only when given the kind of reason your character responds to. It should take several good turns, not one.""",
    "stall": """You are trying to make a sale and you are short on time. You stay on the call only while the player seems like a real prospect.""",
}

FIELD_RULES = {
    "number": """- player_asked: fill this in first. The number of {unit} the player asked for in their last message, as a whole number. null if their last message asks for no particular number.
- player_accepts: fill this in first. true if the player's last message takes the number you last said and asks for nothing more: "ठीक है", "done", "चलो", "thank you". Otherwise false.
- offer: your current position, as a number of {unit}.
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
}

DEBRIEF = """You are a sharp, friendly coach reviewing a practice call. The player was {you}. Goal: {goal}
Result: {outcome}

Write a coaching note as JSON with these five fields. Write in plain English. Quotes from the call and example lines are in Hinglish written in English letters, never Devanagari. Be specific to this call.
- headline: one punchy line about how it went, under 12 words, teasing but never insulting.
- worked: one sentence on the best thing the player actually said or did. If nothing worked, say what to keep doing.
- missed: one sentence on the main thing they did wrong or did not try.
- try_saying: one line the player could say next time, in Hinglish in English letters.
- carry: one sentence of facts, in third person, about what the player promised or how they behaved, the way office gossip would report it."""

DEBRIEF_FIELDS = ("headline", "worked", "missed", "try_saying", "carry")
DEBRIEF_SCHEMA = {"type": "json_schema", "json_schema": {"name": "coaching_note", "strict": True, "schema": {
    "type": "object", "additionalProperties": False, "required": list(DEBRIEF_FIELDS),
    "properties": {k: {"type": "string"} for k in DEBRIEF_FIELDS}}}}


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
        edge = " You are close to ending this call. One more bad answer and you end it, loudly." if self.meter <= 25 else ""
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
        messages = [{"role": "system", "content": self.system}, *self.history[-MAX_HISTORY:], {"role": "user", "content": said}]
        data, used = self._ask(messages, schema=self.schema)
        used["draft"] = turn = self._turn(data)
        return turn, said

    # ---- rules ----

    def _remember(self, said, turn):
        self.history += [{"role": "user", "content": said},
                         {"role": "assistant", "content": json.dumps(turn, ensure_ascii=False)}]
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
        if turn["offer"] is not None and self.kind != "stall":
            self.offer = clamp(turn["offer"], 0, 100) if self.kind == "persuade" else turn["offer"]
        if turn["failed"]:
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
        cases are decided here from what it heard the player ask for.
        """
        offer, asked = turn["offer"] if turn["offer"] is not None else before, turn.get("player_asked")
        if offer is None or before is None:
            return turn["agreed"]
        high = self.s["better"] == "high"
        meets = asked is not None and (offer >= asked if high else offer <= asked)
        gave_it = meets and (asked > before if high else asked < before)      # came to the number the player asked for
        took_it = turn.get("player_accepts") and offer == before             # the player took the number on the table
        countered = asked is not None and not meets and not turn.get("player_accepts")      # "ठीक है, दस" to someone asking for nine
        return bool(gave_it or took_it or (turn["agreed"] and not countered))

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
        out = {"reason": reason, "meter": self.meter, "turns": self.turn, "elapsed": elapsed, "won": False, "score": 0, "carry": ""}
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
        messages = [{"role": "system", "content": DEBRIEF.format(you=self.s["you"], goal=self.s["goal"], outcome=outcome)},
                    {"role": "user", "content": f"Transcript:\n{transcript}\n\nWrite the coaching note now."}]
        try:
            data, _ = self._ask(messages, max_tokens=700, temperature=0.6, schema=DEBRIEF_SCHEMA, model=COACH_MODEL, purpose="coach")
            note = {k: clean(data.get(k, ""))[:300] for k in DEBRIEF_FIELDS}
            return note if len(note["headline"]) > 3 else None
        except Exception:
            return None

"""Stands between the game and a player who speaks another language than the game does.

The game (game.py) plays every call in the scenario's own language: Hinglish for nearly all of them. It scores, checks and
remembers the call in that language and never learns that the player spoke Tamil. So the meter, the numbers, the judge
and the coach work the same for everyone. What the player says is put into English on its way in, which the game reads as
well as Hindi, and the finished, checked line is put into the player's language on its way out, just before it is voiced.

A player who speaks the game's own language costs nothing extra: no request and no wait. For the others each way is one
short request to the model that writes fastest: 0.1 to 0.25 s, where Sarvam's translation API took 1.3 to 1.9 s (27 December 2026).
"""
import re
import unicodedata

import language
import roman
import spoken
from engine import dialogue
from engine.rules import money
from voice import work
from game import HARM, REWRITER, answers, clean

IN = """You translate what a player said on a practice phone call in India, from {tongue} into plain spoken English. It was written down by speech recognition.
Translate only what is there: keep every "not", who does what, when it happens, a question as a question, rudeness as rudeness, and names. Write every number in digits. Add nothing and leave nothing out."""
OUT = """You translate one line of a phone call into {tongue}. Write casual spoken {tongue}, the way people really talk on the phone. {how}
Keep the meaning, the attitude, the length and the names. Keep a refusal a refusal and a yes a yes. Write every number in full, in digits: 25,000, not 25 thousand.
{speaker} says it to {you}. {gender}"""
SHOWN = "- {tongue}_in_english_letters: the {what} again, still in {tongue}, typed in English letters only, the way people type {tongue} in a chat."
LETTERS_ONLY = """Write this {tongue} text in English letters, the way people type {tongue} in a chat. Do not translate it. Reply with ONLY this JSON: {{"letters": "..."}}"""
NOTE = """Below is part of a coach's note about a practice phone call. {task} Keep names, dishes and places as they are. Keep the meaning, the length and every number, and add nothing. Reply with ONLY this JSON: {{"say": "..."}}"""
LETTERS = {"en-IN": "All of it must be in English, with no Hindi words, also none in English letters.",
           "hi-IN": "Everyday Hinglish: Hindi words in Devanagari, English words in English letters."}
YOU = {"f": "The one listening is a woman.", "m": "The one listening is a man.", "n": "You do not know if the one listening is a man or a woman: use words that fit anyone, and no sir or ma'am."}
SAY = {"type": "string"}

# A translated numeric agreement is a receipt. Use the same terms for both
# channels, including the unit from the scenario, without another model call.
AGREED = {
    "en-IN": ("Agreed", "Agreed"),
    "hi-IN": ("पक्का", "Pakka"),
    "mr-IN": ("ठरलं", "Tharla"),
    "bn-IN": ("রাজি", "Raji"),
    "pa-IN": ("ਮਨਜ਼ੂਰ ਹੈ", "Manzoor hai"),
    "gu-IN": ("મંજૂર છે", "Manjur chhe"),
    "od-IN": ("ରାଜି", "Raji"),
    "ta-IN": ("சம்மதம்", "Sammadham"),
    "te-IN": ("ఒప్పుకుంటున్నాను", "Oppukuntunnanu"),
    "kn-IN": ("ಒಪ್ಪಿಗೆ ಇದೆ", "Oppige ide"),
    "ml-IN": ("സമ്മതം", "Sammatham"),
}


def digits(text):
    """Digits of every script as 0 to 9: Bengali and Marathi lines come back with their own."""
    return "".join(str(unicodedata.digit(ch)) if ch.isdigit() and not ch.isascii() else ch for ch in text)


class Interpreter:
    """For one call. Changes nothing in the game: it only borrows its connection, its cost record and its list of requests."""

    def __init__(self, game, home):
        self.game, self.home = game, home

    def _ask(self, label, system, text, fields, why, draft=None):
        data, used = self.game._ask([("system", "The interpreter's instructions", system), ("user", label, text)], max_tokens=500, temperature=0.2,
                                    schema=answers("line", fields), model=REWRITER, why=why)
        used["draft"] = draft
        return data, used

    # ---- what the player says ----

    def hear(self, heard):
        """(what the game is told, what the page shows, the request's cost record). Hindi, English and the game's own language go straight through."""
        code, _ = language.of(heard)
        if code in (None, "hi-IN", "en-IN", self.home):
            return heard, heard, None
        tongue = language.NAMES[code]
        letters = f"{tongue}_in_english_letters"
        system = f'{IN.format(tongue=tongue)}\nReply with ONLY JSON:\n- english: what they said, translated into English.\n{SHOWN.format(what="words they said", tongue=tongue)}'
        for again in ("", "\n\n[Your last answer was not in English. Translate it.]"):
            data, used = self._ask("What they said", system, heard + again, {"english": SAY, letters: SAY}, f"The player speaks {tongue}, and the game does not")
            plain = clean(data["english"])
            if self._is_english(plain):
                return plain, self._letters(data.get(letters), heard, tongue), used
        plain = clean(self._translated(heard, code, "en-IN"))
        if not plain:
            raise ValueError("The interpreter returned nothing")      # turns.py tries the turn again
        return plain, self._letters(data.get(letters), heard, tongue), used

    @staticmethod
    def _is_english(text):
        """Whether it was translated, and not only written in English letters ("Appa, naan friends kooda Goa poganum")."""
        return bool(text) and not re.search(r"[\u0900-\u0dff]", text) and (len(text.split()) < 4 or language.of(text)[0] == "en-IN")

    def _translated(self, text, source, target):
        """By Sarvam's translation API: slower, but it always answers in the language it is asked for."""
        return self.game.client.text.translate(input=text, source_language_code=source, target_language_code=target, model="mayura:v1", mode="modern-colloquial",
                                               request_options=work.options({"timeout_in_seconds": 3, "max_retries": 0})).translated_text

    # ---- what the caller says ----

    def _needed(self, text, code):
        """Whether a line of the game's has to be translated for someone who speaks `code`."""
        if code not in ("hi-IN", "en-IN"):
            return code != self.home
        said, shown = language.of(text)
        return said is not None and shown >= language.ENOUGH and said != code or (code == "en-IN" and bool(language.DEVANAGARI.search(text)))

    @staticmethod
    def _same_numbers(new, text, offer):
        """Whether a translation kept the numbers that matter: the one on the table and any big one, with no new one.
        Small ones may go: "एक बात बताओ" is "tell me something"."""
        had, has = set(spoken.said(digits(text))), set(spoken.said(digits(new)))
        written = {float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", digits(new))}
        return {n for n in had if n > 12 or n == offer} <= has and all(n in had or any(n * scale in had for scale in (100, 1000, 100000)) for n in written)

    def _fits(self, new, text, code, offer=None):
        """Whether a translation can be spoken: in the right language, with the same numbers, and not much longer."""
        if not new or len(new) > 2.5 * len(text) + 40 or not self._same_numbers(new, text, offer):
            return False
        if offer is not None:
            # Even a small number matters on a negotiation. Never drop its unit
            # or introduce an agreement or refusal that was absent in the source.
            numeric = digits(new)
            old, changed = set(spoken.said(digits(text))), set(spoken.said(numeric))
            if old != changed:
                return False
            unit = self.game.s.get("unit")
            if changed and unit in dialogue.UNITS:
                if not re.search(dialogue.UNITS[unit], numeric, re.I) or any(
                        key != unit and re.search(pattern, numeric, re.I) for key, pattern in dialogue.UNITS.items()):
                    return False
            if dialogue.NO.search(numeric) and not dialogue.NO.search(text):
                return False
            if changed and code == "en-IN" and dialogue.NO.search(text) and not dialogue.NO.search(numeric):
                return False
            if dialogue.YES.search(numeric) and not dialogue.YES.search(text):
                return False
            if changed and dialogue.YES.search(text) and not dialogue.NO.search(text):
                if code == "en-IN" and not re.search(r"\b(?:yes|done|deal|agree[d]?|accept(?:ed)?)\b", numeric, re.I):
                    return False
                if dialogue.CONDITIONAL.search(numeric) or dialogue.HESITATION.search(numeric):
                    return False
        if code == "en-IN":
            return new.isascii() or not re.search(r"[\u0900-\u0dff]", new) and not language.ROMAN & set(re.findall(r"[a-z]+", new.lower()))
        said, shown = language.of(new)
        return said == code or shown < 3

    def _letters(self, shown, text, tongue):
        """What the page shows, in English letters like everything else on it. Asked for by itself if the model answered in its own script."""
        def good(words):
            return bool(words) and not re.search(r"[\u0900-\u0dff]", words)
        shown = clean(shown or "")
        if good(shown) or good(text):
            return shown if good(shown) else text
        try:
            data, _ = self._ask("The words", LETTERS_ONLY.format(tongue=tongue), text, {"letters": SAY}, "For the page, which shows English letters")
            shown = clean(data["letters"])
        except Exception:
            pass
        return shown if good(shown) else text

    def line(self, line, code, draft):
        """One finished line of the caller's as the player hears it: {who, say, shown}. It never fails: a line in the wrong language is better than silence."""
        text, game = line["say"], self.game
        same = {**line, "shown": text}
        if draft.get("ending") == "harm" or text == HARM.get(self.home):      # these words are never written by a model. Without them in the player's language, English is understood by more people
            words = HARM.get(code, HARM["en-IN"])
            return {**line, "say": words, "shown": words}
        offer = draft.get("offer") if game.kind == "number" else None
        if offer is not None and draft.get("agreed") and (code != self.home or self._needed(text, code)):
            spoken_yes, shown_yes = AGREED[code]
            amount = money(game.s, offer)
            primary = line["who"] == (draft.get("lines") or [line])[0]["who"]
            suffix = f", {amount}." if primary else "."
            return {**line, "say": spoken_yes + suffix, "shown": shown_yes + suffix}
        if not self._needed(text, code):
            return same

        def rendered(new, caption):
            # A separate transliteration must not be allowed to rewrite a term.
            shown = self._letters(caption, new, tongue)
            if offer is not None and spoken.said(digits(new)):
                if not self._fits(shown, text, "en-IN", offer):
                    shown = new
            elif not self._same_numbers(shown, text, offer):
                shown = new
            return {**line, "say": new, "shown": shown}
        who, tongue = game.cast[line["who"]], language.NAMES[code]
        letters = LETTERS.get(code, f"{tongue} words in {tongue} letters; everyday English words may stay in English letters. No Hindi.")
        system = OUT.format(tongue=tongue, how=letters, speaker=who["name"] + {"f": ", a woman,", "m": ", a man,"}.get(who.get("gender"), ""),
                            you=game.s.get("seen", "someone"), gender=YOU[game.player])
        if offer is not None:
            system += f" Keep amounts in digits with the unit {game.s.get('unit', '')} in English letters. This is not an agreement."
        shown = f"{tongue}_in_english_letters"
        fields = {"say": SAY} if code == "en-IN" else {"say": SAY, shown: SAY}
        system += f'\nReply with ONLY JSON:\n- say: the line in {tongue}.' + ("" if code == "en-IN" else "\n" + SHOWN.format(what="line", tongue=tongue))
        for again in ("", "\n\n[Your last translation was in the wrong language or changed a number. Keep every number, in digits.]"):
            try:
                data, _ = self._ask("The line", system, text + again, fields, f"The player speaks {tongue}" + (", second try" if again else ""), draft)
            except Exception:
                continue
            new = clean(data.get("say", ""))[:400]
            if self._fits(new, text, code, offer):
                return rendered(new, data.get(shown))
        try:
            new = clean(self._translated(text, self.home, code))
            if self._fits(new, text, code, offer):
                return rendered(new, "")
        except Exception as error:
            print(f"    Could not put a line into {tongue}: {str(error)[-120:]}", flush=True)
        return same

    # ---- the coach's note ----

    def note(self, note, code):
        """The coach's note for the player's language. The advice stays in English, as for everyone: only what is quoted from the
        call, and the line to say back, are in the language the player spoke. The page shows English letters."""
        if not note or code == self.home or note.get("lang") == "en-IN":
            return note
        out, tongue = {**note, "lang": code}, language.NAMES[code]
        for key in ("headline", "worked", "missed"):
            if note.get(key) and (language.ROMAN & set(re.findall(r"[a-z]+", note[key].lower())) or re.search(r"[\"'\u2018\u201c]", note[key])):
                out[key] = self._reworded(note[key], "Write it again in plain English. If it quotes Hindi words, give the quote in English instead.", tongue) or note[key]
        if note.get("try_saying"):
            out["try_saying"] = self._to_say(note["try_saying"], code, tongue)
        return out

    def _to_say(self, text, code, tongue):
        """The line to say back, or "": one in a language they do not speak is no use. It comes as Hindi in English letters, which the
        fast model leaves as it is, so this goes by the translation API, through English. Nobody is on the phone any more."""
        try:
            line = clean(self._translated(text, self.home, "en-IN"))
            if not self._is_english(line) or language.ROMAN & set(re.findall(r"[a-z]+", line.lower())):
                return ""
            if code != "en-IN":
                line = clean(self._translated(line, "en-IN", code))
                if language.of(line)[0] != code and code != "hi-IN":
                    return ""
                line = roman.roman(line, code) if code == "hi-IN" else self._letters("", line, tongue)
            return "" if re.search(r"[\u0900-\u0dff]", line) else line[:300]
        except Exception:
            return ""

    def _reworded(self, text, task, tongue):
        """One part of the note, or "" if it did not work. Much longer than it was means something was made up."""
        try:
            data, _ = self.game._ask([("system", "The interpreter's instructions", NOTE.format(task=task)), ("user", "From the coach's note", text)], max_tokens=300, temperature=0.2,
                                     schema=answers("line", {"say": SAY}), model=REWRITER, purpose="coach", why=f"The player spoke {tongue}")
            new = clean(data["say"])[:300]
            return new if len(new) <= 1.7 * len(text) + 20 else ""
        except Exception:
            return ""

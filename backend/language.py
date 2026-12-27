"""Which language the player is speaking. The caller answers in the same one.

The game itself (game.py) runs in one language for the whole call, the scenario's own. What is worked out here only
decides whether interpreter.py has to stand in between. Nothing here asks a model, so it adds no wait.
"""
import re
from typing import NamedTuple

# Every language the voices can speak, and what its words look like. Marathi shares its letters with Hindi: see MARATHI.
NAMES = {"hi-IN": "Hinglish", "en-IN": "English", "mr-IN": "Marathi", "bn-IN": "Bengali", "pa-IN": "Punjabi", "gu-IN": "Gujarati",
         "od-IN": "Odia", "ta-IN": "Tamil", "te-IN": "Telugu", "kn-IN": "Kannada", "ml-IN": "Malayalam"}
SCRIPTS = {"bn-IN": "\u0980-\u09ff", "pa-IN": "\u0a00-\u0a7f", "gu-IN": "\u0a80-\u0aff", "od-IN": "\u0b00-\u0b7f",
           "ta-IN": "\u0b80-\u0bff", "te-IN": "\u0c00-\u0c7f", "kn-IN": "\u0c80-\u0cff", "ml-IN": "\u0d00-\u0d7f"}
DEVANAGARI = re.compile(r"[\u0900-\u0963\u0970-\u097f]+")
MARATHI = set("आहे आहेत आहेस आहोत नाही नाहीये नको मला तुला आम्हाला तुम्हाला त्याला तिला माझा माझी माझे माझं तुझा तुझी तुझे तुझं आणि पण काय कसं कसा कशी कुठे "
              "केव्हा मी आम्ही तुम्ही होतं होता होती होते झालं झाला झाली पाहिजे हवं हवा हवी जायचं करायचं सांगा सांग ठीके बरं मग खूप".split()) - {"होता", "होती", "होते", "हवा"}      # those are Hindi words too

# English words that carry a sentence. Nouns do not count: "मुझे thirty days चाहिए" is a Hindi sentence.
GRAMMAR = set("""i i'm i've i'll i'd me my mine we we're we've we'll us our you you're you've you'll your he he's she she's him his her they they're them their
it it's its this that that's these those there there's here what what's who which when where why how the a an is isn't are aren't was wasn't were be been being am
do don't does doesn't did didn't have haven't has hasn't had can can't could couldn't will won't would wouldn't should shouldn't may might must need want wanna gonna
let let's not no yes and or but if because so then than as of to in on at by for from with without about into after before until just only also even still already
too very really more most much many some any all both give gave get got make made take took tell told say said know think see come go going went""".split())
ROMAN = set("hai hain hoon hun nahi nahin kya kyun kyon mera meri mere tera teri tere aap tum mujhe tumhe aapko aapki aapka tumhara karo karna raha rahi rahe wala gaya gayi kahan abhi bahut lekin kuch hoga hogi tha thi".split())      # Hindi in English letters
ENOUGH = 3                # words in a language before it is taken for the player's: "ठीक है, done" was once heard as Marathi
MOSTLY_ENGLISH = 0.7      # from here on it is English, below it Hinglish

ASKS_ENGLISH = re.compile(r"\b(?:don'?t|do not|can'?t|cannot|not)\s+(?:really\s+)?(?:understand|speak|know|follow)\b[^.?!]{0,20}\bhindi\b"
                          r"|(?:हिंदी|हिन्दी|\bhindi)\s+(?:समझ\s+|samajh\s+)?(?:में\s+|mein\s+)?(?:नहीं|nahi|nahin)\s+(?:आती|आता|समझ|aati|aata|samajh)", re.I)
SPELLINGS = {"hi-IN": "hindi|hinglish|हिंदी|हिन्दी", "en-IN": "english|इंग्लिश|अंग्रेज़ी|अंग्रेजी", "mr-IN": "marathi|मराठी", "bn-IN": "bengali|bangla|बंगाली|बांग्ला", "pa-IN": "punjabi|पंजाबी",
             "gu-IN": "gujarati|गुजराती", "od-IN": "odia|oriya|उड़िया|ओड़िया", "ta-IN": "tamil|तमिल", "te-IN": "telugu|तेलुगु|तेलुगू", "kn-IN": "kannada|कन्नड़", "ml-IN": "malayalam|मलयालम"}
ASKS = {code: re.compile(rf"(?<!why )(?<!don't )(?<!not )\b(?:speak|talk|say it|reply|answer)\b(?: to me| with me)?(?: only)? (?:in )?(?:{words})\b"
                         rf"|(?:{words})\s+(?:में|mein|me)\s+(?:ही\s+|hi\s+)?(?:बोल|बात|bol|baat)", re.I) for code, words in SPELLINGS.items()}


def asked(text):
    """The language the player asks to be spoken to in, or None."""
    text = text.replace("\u2019", "'")
    not_hindi = bool(ASKS_ENGLISH.search(text))      # "I can't speak Hindi" is not asking for Hindi
    return next((code for code, asks in ASKS.items() if asks.search(text) and not (not_hindi and code == "hi-IN")), "en-IN" if not_hindi else None)


def english(text):
    """How English a Hinglish line is, 0 to 1, and how many words showed it. (None, 0) if nothing does: "ok", a number, a name."""
    words = re.findall(r"[a-z]+(?:'[a-z]+)?", text.lower().replace("\u2019", "'"))
    latin, hindi = sum(w in GRAMMAR for w in words), len(DEVANAGARI.findall(text)) + sum(w in ROMAN for w in words)
    shown = latin + hindi
    return (latin / shown if shown else None), shown


def of(text):
    """The language of what was said, and how many of its words showed it. (None, 0) when nothing does."""
    share, shown = english(text)
    counts = {code: len(re.findall(f"[{letters}]+", text)) for code, letters in SCRIPTS.items()}
    code = max(counts, key=counts.get)
    if counts[code] and counts[code] >= shown * (share or 0):      # people put English into every language: "நான் friends கூட போறேன்"
        return code, counts[code]
    if share is None:
        return None, 0
    if share >= MOSTLY_ENGLISH:
        return "en-IN", shown
    words = DEVANAGARI.findall(text)
    return "mr-IN" if any(w in MARATHI or "ळ" in w for w in words) and not {"है", "हैं", "हूँ", "हूं", "नहीं"} & set(words) else "hi-IN", shown


class Speaking(NamedTuple):
    """The language the player is being answered in."""
    now: str
    held: bool = False        # they asked for it, so one sentence in another language does not change it: a television is often written down as Hindi
    other: str | None = None  # that other language, if their last message was in one

    def after(self, heard, plain=""):
        """The same, after one more thing they said. plain: what they said in English, when it had to be translated."""
        wants = asked(heard) or asked(plain)
        if wants:
            return Speaking(wants, True)
        code, shown = of(heard)
        if code in (None, self.now) or shown < ENOUGH:
            return self if code != self.now else self._replace(other=None)
        if self.held and self.other != code:
            return self._replace(other=code)
        return Speaking(code)

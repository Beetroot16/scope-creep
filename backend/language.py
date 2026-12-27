"""How much English a character speaks, turn by turn.

People answer in the language they are spoken to, some more readily than others. Every character in a Hinglish call
has two numbers from 0 to 1: `home`, how much English they speak left to themselves, and `flex`, how far they follow
the player. After each thing the player says, the mix is measured and every character gets an instruction for the
next line only (Game.think). Nothing here asks a model, so it adds no wait.

Two ways of mixing, from how people in India really do it: older speakers put English words into Hindi sentences,
younger ones change language at the clause ("मुझे घर जाना है, it's already too late").
"""
import copy
import re

SPEAKS = {      # character: (home, flex)
    "chaiwala": (0.05, 0.15), "bua": (0.10, 0.25), "mummy": (0.15, 0.45), "papa": (0.15, 0.50),
    "hoverer": (0.15, 0.40), "it": (0.10, 0.45), "invigilator": (0.25, 0.65),
    "teacher": (0.35, 0.85), "queen": (0.80, 0.90), "crush": (0.45, 1.0), "friend": (0.35, 0.95), "partner": (0.40, 1.0),
    "pm": (0.35, 0.95), "founder": (0.80, 0.90), "client": (0.35, 0.75), "employee": (0.30, 0.95), "recruiter": (0.60, 0.95), "boss": (0.55, 0.95),
    "rep": (0.20, 0.90), "agent": (0.20, 0.90), "host": (0.55, 0.95), "stranger": (0.45, 1.0), "banker": (0.40, 0.85),
    "fakecop": (0.20, 0.90), "fakebank": (0.20, 0.95), "fakeline": (0.10, 0.85),
}
DEFAULT = (0.30, 0.90)
OLDER = {"chaiwala", "bua", "mummy", "papa", "hoverer", "it", "invigilator", "client", "banker"}
CUSTOM = {"mostly hindi": (0.10, 0.35), "mixed": DEFAULT, "mostly english": (0.75, 0.90)}      # what custom.py's writer may choose

# English words that carry a sentence. Nouns do not count: "मुझे thirty days चाहिए" is a Hindi sentence.
GRAMMAR = set("""i i'm i've i'll i'd me my mine we we're we've we'll us our you you're you've you'll your he he's she she's him his her they they're them their
it it's its this that that's these those there there's here what what's who which when where why how the a an is isn't are aren't was wasn't were be been being am
do don't does doesn't did didn't have haven't has hasn't had can can't could couldn't will won't would wouldn't should shouldn't may might must need want wanna gonna
let let's not no yes and or but if because so then than as of to in on at by for from with without about into after before until just only also even still already
too very really more most much many some any all both give gave get got make made take took tell told say said know think see come go going went""".split())

ASKS_ENGLISH = re.compile(r"\b(?:don'?t|do not|can'?t|cannot|not)\s+(?:really\s+)?(?:understand|speak|know|follow)\b[^.?!]{0,20}\bhindi\b"
                          r"|(?<!why )(?<!don't )(?<!not )\b(?:speak|talk|say it|reply|answer)\b(?: to me| with me)?(?: only)? (?:in )?english\b"
                          r"|(?:हिंदी|हिन्दी|\bhindi)\s+(?:समझ\s+|samajh\s+)?(?:में\s+|mein\s+)?(?:नहीं|nahi|nahin)\s+(?:आती|आता|समझ|aati|aata|samajh)"
                          r"|(?:\benglish|इंग्लिश|अंग्रेज़ी|अंग्रेजी)\s+(?:में|mein|me)\s+(?:ही\s+|hi\s+)?(?:बोल|बात|bol|baat)", re.I)
ASKS_HINDI = re.compile(r"\b(?:speak|talk|say it|reply|answer)\b(?: to me| with me)? (?:in )?hindi\b|(?:हिंदी|हिन्दी|\bhindi)\s+(?:में|mein|me)\s+(?:ही\s+|hi\s+)?(?:बोल|बात|bol|baat)", re.I)


def asked(before, text):
    """Whether the player has asked for English. It holds until they ask for Hindi: background noise is often written down as Hindi."""
    text = text.replace("\u2019", "'")
    return False if ASKS_HINDI.search(text) else True if ASKS_ENGLISH.search(text) else before


LABELS = {"hindi": "Hindi", "hinglish": "Hindi with one English phrase", "mixed": "half Hindi, half English", "english": "English"}
HOW = {
    "hindi": "English only for words everyone uses, never a whole English phrase.",
    "hinglish": "Mostly Hindi, with one short, whole English phrase in the line.",
    "mixed": "At least one full clause in Hindi and one full clause in English.",
    "english": "Whole English sentences.",
}
RULE = "Everyday spoken Hinglish, never bookish. Hindi words in Devanagari, English words in English letters."
ENGLISH_RULE = "Casual spoken Indian English: they are speaking English now, so every sentence is an English sentence, even if your earlier lines were in Hindi."


def english(text):
    """How English a line is, 0 to 1, and how many words showed it. (None, 0) if nothing does: "ok", a number, a name."""
    latin = sum(word in GRAMMAR for word in re.findall(r"[a-z]+(?:'[a-z]+)?", text.lower().replace("\u2019", "'")))
    hindi = len(re.findall(r"[\u0900-\u0963\u0970-\u097f]+", text))
    shown = latin + hindi
    return (latin / shown if shown else None), shown


def follow(before, text):
    """The player's recent mix, after one more thing they said. A short line says less about it than a long one."""
    now, shown = english(text)
    if now is None:
        return before
    if before is None:
        return now
    return before + (now - before) * (0.85 if shown >= 4 else 0.45)


def level(character, player):
    """How much English this character speaks now, 0 to 1. `player` is follow()'s answer, None before they have spoken."""
    home, flex = character.get("speaks") or SPEAKS.get(character["id"], DEFAULT)
    return home if player is None else home + flex * (player - home)


def band(amount):
    return "hindi" if amount < 0.2 else "hinglish" if amount < 0.4 else "mixed" if amount < 0.7 else "english"


def bands(cast, player, english=False):
    """The band each character is in for the next line, by character id. english: the player has asked for it, so everyone speaks it."""
    if english:
        return {c["id"]: "english" for c in cast}
    return {c["id"]: band(level(c, player)) for c in cast}


def instruction(cast, now):
    """What the model is told about language, straight after the player's words. `now` is bands()."""
    several = len(cast) > 1
    each = [f"{c['id'] + ': ' if several else ''}{LABELS[now[c['id']]]}. {HOW[now[c['id']]]}" for c in cast]
    return "[Language of this line: " + " ".join(each) + "]"


FITS = {"hindi": (0, 0.15), "hinglish": (0.08, 0.6), "mixed": (0.2, 0.85), "english": (0.7, 1)}      # english() of a line in each band
ROMAN = set("hai hain hoon hun nahi nahin kya kyun kyon mera meri mere tera teri tere aap tum mujhe tumhe aapko aapki aapka tumhara karo karna raha rahi rahe wala gaya gayi kahan abhi bahut lekin kuch hoga hogi tha thi".split())


def fits(text, wanted):
    """Whether a line is in the band asked for, and its Hindi is in Devanagari, which is what the voices read well."""
    if ROMAN & set(re.findall(r"[a-z]+", text.lower())):
        return False
    share, shown = english(text)
    return shown < 3 or FITS[wanted][0] <= share <= FITS[wanted][1]      # "Hello? अरे!" is fine in any


REWRITE = """This is a phone call in India. {name} was told who is on the other end: "{you}".
They just said: {heard}
{name}'s reply, in Hindi: {line}

Say {part} in casual spoken Indian English, as {name} would. All of it must be in English, also Hindi that is written in English letters ("kahan the" is "where were you"). "You" is still the person on the other end and "I" is still {name}. Keep the meaning, the attitude and the length, and keep names and numbers exactly, in digits.

Reply with ONLY this JSON: {{"say": "..."}}"""


def parts(text, wanted):
    """Which part of a line to put into English for a band, as (before, part, after). None if that is not how to fix it.

    For a mix it is one whole sentence of two or more, so the languages change where a person would change them.
    """
    if wanted == "english":
        return "", text, ""
    said = [p for p in re.findall(r"[^।.?!]+[।.?!]*\s*", text) if p.strip()]
    if wanted not in ("mixed", "hinglish") or len(said) < 2 or ROMAN & set(re.findall(r"[a-z]+", text.lower())):
        return None
    # the last sentence with something in it: people drift into English to make the point
    at = next((i for i in range(len(said) - 1, -1, -1) if len(said[i].split()) >= 3), len(said) - 1)
    return "".join(said[:at]), said[at].strip(), "".join(said[at + 1:])


def rewrite(character, you, heard, text, part):
    """The request that puts one part of a finished line into English."""
    return REWRITE.format(name=character["name"], you=you, heard=heard, line=text,
                          part="the whole reply" if part == text else f'only this part of it, "{part}",')


def schema(turn, now):
    """The reply's JSON schema with the language named before each line's words, so the model commits to it first."""
    turn = copy.deepcopy(turn)
    line = turn["json_schema"]["schema"]["properties"]["lines"]["items"]
    line["properties"] = {"who": line["properties"]["who"], "language": {"type": "string", "enum": sorted({LABELS[b] for b in now.values()})}, "say": line["properties"]["say"]}
    line["required"] = ["who", "language", "say"]
    return turn

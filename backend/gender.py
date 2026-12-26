"""Who is being spoken to, and who is speaking. Hindi marks both in the verb, so a caller cannot avoid the question.

The player says once how callers should talk to them: "f" (ma'am, "kar rahi ho"), "m" (sir, "kar rahe ho") or "n"
(neither). It is never guessed from a name or a voice. The model is told, and `fix` corrects the common slips in a
finished line without asking the model again, so it adds no wait.
"""
import re

CHOICES = ("f", "m", "n")
END = r"(?![\u0900-\u0963\u0966-\u097f\w])"      # the end of a word: \b does not work after a Devanagari vowel sign
START = r"(?<![\u0900-\u0963\u0966-\u097f\w])"

SPOKEN_TO = {
    "f": "The person on the phone is a woman. Every verb and adjective about her is feminine. A character who would say sir says ma'am.",
    "m": "The person on the phone is a man. Every verb and adjective about him is masculine. A character who would say ma'am says sir.",
    "n": "You do not know whether the person on the phone is a man or a woman, and you never guess, ask or remark on it. No sir, ma'am, भैया, भाई or दीदी. Prefer words that fit anyone: ask what the plan is, not what they are doing.",
}
SPEAKS_AS = {"f": "{name} is a woman, and her verbs about herself are feminine.", "m": "{name} is a man, and his verbs about himself are masculine."}
COACH = {"f": 'The player is a woman. Write her lines as she would say them ("main karungi", "main soch rahi thi").',
         "m": 'The player is a man. Write his lines as he would say them ("main karunga", "main soch raha tha").',
         "n": 'Do not call the player he or she. Write their lines without a gendered verb: "ho jaayega", not "main karunga" or "main karungi".'}


def choice(value, default="n"):
    return value if value in CHOICES else default


def fill(text, player, caller="f"):
    """An opening line with its slots filled: {sir|ma'am|} is for a man, a woman and neither; <रही|रहा> is a caller who is a woman or a man."""
    text = re.sub(r"\{([^{}|]*)\|([^{}|]*)\|([^{}|]*)\}", lambda m: m["mfn".index(player) + 1], text)
    text = re.sub(r"<([^<>|]*)\|([^<>|]*)>", lambda m: m["fm".index(caller) + 1], text)
    return tidy(text)


def tidy(text):
    text = re.sub(r"\s+([,।.?!])", r"\1", re.sub(r"\s+", " ", text))
    text = re.sub(r"([,।.?!])\s*,", r"\1", text)
    return re.sub(r"^[\s,।.]+", "", text).strip()


# "तुम जा रहे हो": the forms that go with हो or थे and mean the person being spoken to.
TO_WOMAN = [(rf"(रह|सकत|चाहत|करत|जात|आत|रहत|कहत|बोलत|समझत|सोचत|लगत|देखत|होत|देत|लेत)े(\s+(?:हो|थे){END})", r"\1ी\2"), (rf"ग(?:ए|ये)(\s+हो{END})", r"गई\1"), (rf"आ(?:ए|ये)(\s+हो{END})", r"आई\1"),
            (rf"(\w*[\u0900-\u097f]*[ओो])गे{END}", r"\1गी")]
TO_MAN = [(rf"(रह|सकत|चाहत|करत|जात|आत|रहत|कहत|बोलत|समझत|सोचत|लगत|देखत|होत|देत|लेत)ी(\s+हो{END})", r"\1े\2"), (rf"गई(\s+हो{END})", r"गए\1"), (rf"आई(\s+हो{END})", r"आए\1"),
          (rf"(\w*[\u0900-\u097f]*[ओो])गी{END}", r"\1गे")]
AS_WOMAN = [(rf"(रह|सकत|चाहत|करत|जात|आत|रहत|कहत|बोलत|समझत|सोचत|देत|लेत|होत)ा(\s+(?:हूँ|हूं){END})", r"\1ी\2"), (rf"([ूऊ][ँं])गा{END}", r"\1गी")]
AS_MAN = [(rf"(रह|सकत|चाहत|करत|जात|आत|रहत|कहत|बोलत|समझत|सोचत|देत|लेत|होत)ी(\s+(?:हूँ|हूं){END})", r"\1ा\2"), (rf"([ूऊ][ँं])गी{END}", r"\1गा")]
SEVERAL = re.compile(rf"{START}(?:लोग|लोगों|दोनों|सब|सभी|बच्चे|वो|वे){END}|\b(?:friends|guys|people)\b", re.I)      # "तुम लोग जा रहे हो" is right for anyone

# A word used to address someone, not to talk about someone: "manager sir से पूछो" and "Deshmukh sir" stay.
SIR, MAAM = r"(?<![A-Za-z] )\b[Ss]ir\b(?! (?:से|को|ने|का|की|के)\b)|(?<=[Hh]ello )[Ss]ir\b|(?<=[Oo]k )[Ss]ir\b|(?<=[Oo]kay )[Ss]ir\b|(?<=[Nn]o )[Ss]ir\b|(?<=[Yy]es )[Ss]ir\b|(?<=[Ss]orry )[Ss]ir\b", r"(?<![A-Za-z] )\b(?:[Mm]a'am|[Mm]adam)\b|(?<=[Hh]ello )(?:[Mm]a'am|[Mm]adam)\b"
BROTHER, SISTER = rf"{START}(?:भैया|भइया){END}|\b[Bb]haiya\b", rf"{START}दीदी{END}|\b[Dd]idi\b"


def fix(text, speaker, player):
    """A finished line with the wrong forms put right. speaker: "f" or "m"."""
    for find, put in (AS_WOMAN if speaker == "f" else AS_MAN if speaker == "m" else ()):
        text = re.sub(find, put, text)
    if player == "n":
        for word in (SIR, MAAM, BROTHER, SISTER):
            text = re.sub(word, "", text)
        return tidy(text) or text
    for find, put in ((SIR, "ma'am"), (BROTHER, "दीदी")) if player == "f" else ((MAAM, "sir"), (SISTER, "भैया")):
        text = re.sub(find, put, text)
    parts = re.findall(r"[^।.?!]+[।.?!]*\s*", text) or [text]
    for i, part in enumerate(parts):
        if not SEVERAL.search(part):
            for find, put in (TO_WOMAN if player == "f" else TO_MAN):
                parts[i] = re.sub(find, put, parts[i])
    return "".join(parts)

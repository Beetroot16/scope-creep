"""The numbers a line says out loud, whether written as digits, Hindi words or English words.

    said("Sir, चौबीस हज़ार बहुत कम है। पच्चीस हज़ार पाँच सौ बता सकता हूँ।")  ->  [24000, 25500]
    said("twenty-seven हज़ार पाँच सौ, या ₹27,000")                        ->  [27500, 27000]

The game uses it to check that the number a caller reports as their offer is one they actually said. No model.
"""
import re
import unicodedata

HINDI = """शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस
बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस
चालीस इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ
साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उन्यासी
अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे पचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे""".split()
OTHER_SPELLINGS = {"छः": 6, "छे": 6, "छ": 6, "पन्द्रह": 15, "पंदरह": 15, "सतरह": 17, "अट्ठारह": 18, "उन्नीश": 19, "इक्किस": 21, "पचीस": 25, "छब्बिस": 26,
                   "अठाईस": 28, "अठ्ठाईस": 28, "उन्तीस": 29, "इकत्तीस": 31, "तैतीस": 33, "चौतीस": 34, "पैतीस": 35, "उनचालीस": 39, "बयालिस": 42, "चौवालीस": 44,
                   "पैतालीस": 45, "पचपन्न": 55, "पैसठ": 65, "नब्बें": 90, "एक्कीस": 21}
ENGLISH = dict(zip("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(), range(20)))
ENGLISH |= dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10)))
TIMES = {"सौ": 100, "हज़ार": 1000, "लाख": 100000, "करोड़": 10000000, "hundred": 100, "thousand": 1000, "lakh": 100000, "lakhs": 100000, "lac": 100000, "crore": 10000000, "k": 1000}
PARTS = {"साढ़े": 0.5, "सवा": 0.25, "पौने": -0.25}      # साढ़े नौ हज़ार: nine and a half thousand
WHOLE = {"डेढ़": 1.5, "ढाई": 2.5, "आधा": 0.5}
GIVE = "कर दे ले बता छोड़ रहने जाने भेज कह बोल लगा बना करा दिला रख हटा मान सुन दिखा समझा लिख डाल निकाल".split()      # कर दो: "do it", not "two"


def _plain(word):
    """One spelling for each word: no dot under the letter, one kind of nasal mark."""
    return unicodedata.normalize("NFD", word).replace("\u093c", "").replace("\u0901", "\u0902")


UNITS = {_plain(word): n for n, word in enumerate(HINDI)} | {_plain(word): n for word, n in OTHER_SPELLINGS.items()} | ENGLISH
TIMES = {_plain(word): n for word, n in TIMES.items()}
PARTS = {_plain(word): n for word, n in PARTS.items()}
GIVE = {_plain(word) for word in GIVE}
WHOLE = {_plain(word): n for word, n in WHOLE.items()}
TOKEN = re.compile(r"\d[\d,]*(?:\.\d+)?|[\u0900-\u0963\u0970-\u097f]+|[a-z]+")
DIGITS = str.maketrans({chr(0x0966 + n): str(n) for n in range(10)})


def said(text):
    """Every number in the text, in the order said. Whole numbers come back as int."""
    out = []
    total, current, part, last, active = 0, None, 0, None, False      # 25,000 so far; the 5 of "पाँच सौ"; the half of साढ़े

    def close():
        nonlocal total, current, part, last, active
        if active:
            value = total + (current or 0)
            out.append(int(value) if float(value).is_integer() else value)
        total, current, part, last, active = 0, None, 0, None, False

    before = ""
    for token in TOKEN.findall(text.translate(DIGITS).lower().replace("-", " ")):
        word, earlier, before = _plain(token), before, _plain(token)
        if word == _plain("दो") and earlier in GIVE:
            close()
            continue
        if word in PARTS:
            close()
            part = PARTS[word]                      # waits for the number it belongs to
            continue
        if word in TIMES and (active or word != "k"):
            times, active = TIMES[word], True       # "सौ रुपये" alone is a hundred
            if times == 100:
                current = (current if current is not None else 1) * 100
            else:
                total, current = total + (current if current is not None else 1) * times, None
            last = "times"
            continue
        if word == "point" and active:
            last = "point"
            continue
        digits = token[0].isdigit()
        if digits:
            n = float(token.replace(",", ""))
        elif word in UNITS:
            n = UNITS[word]
        elif word in WHOLE:
            n = WHOLE[word]
        else:
            close()
            continue
        if last == "point":                         # sixteen point five
            current, last = (current or 0) + n / 10 ** len(str(int(n))), "unit"
            continue
        joins = last == "unit" and word in ENGLISH and current is not None and current >= 20 and current % 10 == 0 and 0 < n < 10      # twenty seven
        if last == "unit" and not joins:
            close()                                 # दस बारह: two numbers, not one
        current = (current or 0) + n + part
        part, last, active = 0, "unit", True
    close()
    return out


def says(text, number):
    """Whether the text says this number, allowing पच्चीस for 25,000 and fifteen lakh for 15 LPA."""
    return any(abs(n * scale - number) < 1e-6 for n in said(text) for scale in (1, 1000, 100000, 1 / 100000, 1 / 1000))

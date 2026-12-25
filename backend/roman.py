"""Write Devanagari in English letters, the way people type Hinglish: "ठीक है, पच्चीस हज़ार" becomes "Theek hai, pachchees hazaar".

Only for what is shown: the caller's lines and what the player was heard to say, on the page and in the dashboard.
The game, the voice and the saved calls keep the original script. Fixed rules and a short list of common words, no
model: it is instant, it costs nothing, and it never changes a word. Text already in English letters passes through.

    roman("अरे भैया, आ गए! पंद्रह रुपये हुए।")  ->  "Are bhaiya, aa gaye! Pandrah rupaye hue."
"""
import re
import unicodedata
from functools import lru_cache

CONSONANTS = dict(zip("कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसहळ",
                      "k kh g gh n ch ch j jh n t th d dh n t th d dh n p f b bh m y r l v sh sh s h l".split()))      # फ is f: taraf, saaf, maaf
DOTTED = {"क": "k", "ख": "kh", "ग": "g", "ज": "z", "फ": "f", "ड": "d", "ढ": "dh", "य": "y", "र": "r", "न": "n", "ळ": "l"}      # with a nukta: ज़ फ़ ड़ ढ़
VOWELS = dict(zip("अआइईउऊएऐओऔऋऑऍ", "a aa i ii u uu e ai o au ri o e".split()))
MARKS = dict(zip("ािीुूेैोौृॉॅॆॊ", "aa i ii u uu e ai o au ri o e e o".split()))
VIRAMA, NUKTA, NASALS, VISARGA = "\u094d", "\u093c", "\u0902\u0901", "\u0903"
LABIAL = ("p", "b", "m", "f")
KEEPS_LAST_A = ("y", "v")      # सत्य satya, तत्व tatva: after a joined consonant these keep the last "a"

# Common words whose usual spelling the rules do not reach.
WORDS = {
    "यह": "yeh", "वह": "woh", "वो": "wo", "नहीं": "nahi", "नही": "nahi", "नाही": "nahi", "कह": "keh", "रह": "reh",
    "रुपये": "rupaye", "रुपए": "rupaye", "रुपया": "rupaya", "रुपयों": "rupayon", "ज़्यादा": "zyada", "ज्यादा": "zyada", "माँ": "maa",
    "क्यों": "kyun", "क्यूँ": "kyun", "दोनों": "dono", "बहन": "behen", "खत्म": "khatam", "ख़त्म": "khatam", "वक्त": "waqt", "वक़्त": "waqt",
    "शर्म": "sharam", "उम्र": "umar", "फ़िक्र": "fikar", "फिक्र": "fikar", "सब्र": "sabar", "कद्र": "kadar", "जन्म": "janam", "शहर": "shehar",
    "ॐ": "Om", "श्री": "shri", "जी": "ji", "एवं": "evam", "फिर": "phir", "फूल": "phool", "फल": "phal", "तूने": "tune",
    "फोन": "phone", "मैंने": "maine", "मम्मी": "mummy", "परसों": "parso", "चाय": "chai", "चीज": "cheez", "चीजें": "cheezein", "चीज़ें": "cheezein",
    "हम": "hum", "हमें": "humein", "हमको": "humko", "हमने": "humne", "हमारा": "humara", "हमारे": "humare", "हमारी": "humari",
    "रोज": "roz", "जरूर": "zaroor", "जरूरी": "zaroori", "ज़रूरी": "zaroori", "जरूरत": "zaroorat", "ज़रूरत": "zaroorat", "हम्म": "hmm", "अं": "um",
    # Two-beat words that are always typed with one "a": wala, papa, khana. The rule would write waala, paapa, khaana.
    "वाला": "wala", "वाली": "wali", "वाले": "wale", "पापा": "papa", "बाबा": "baba", "मामा": "mama", "नाना": "nana", "दादा": "dada", "काका": "kaka",
    "राजा": "raja", "राजू": "raju", "खाना": "khana", "जाना": "jana", "लाना": "lana", "पाना": "pana", "जाता": "jata", "जाती": "jati", "जाते": "jate",
    # English words that speech recognition sometimes writes in Devanagari.
    "ट्रांसफर": "transfer", "कंफ्यूज": "confuse", "कन्फ्यूज": "confuse", "टाइम": "time", "प्लान": "plan", "सर": "sir", "मैडम": "madam", "ऑफिस": "office",
    "पेमेंट": "payment", "बैंक": "bank", "अकाउंट": "account", "नंबर": "number", "मैसेज": "message", "लिंक": "link", "कॉल": "call", "ऑनलाइन": "online",
    "ओटीपी": "OTP", "डिस्काउंट": "discount", "मैनेजर": "manager", "बजट": "budget", "सैलरी": "salary", "ऑफर": "offer", "डील": "deal", "प्लीज": "please",
    "प्लीज़": "please", "सॉरी": "sorry", "थैंक्यू": "thank you", "ओके": "ok", "डन": "done", "गिटार": "guitar", "प्राइस": "price", "कैश": "cash",
    "ऑर्डर": "order", "डिलीवरी": "delivery", "टीम": "team", "क्लाइंट": "client", "प्रोजेक्ट": "project", "डेडलाइन": "deadline", "मीटिंग": "meeting",
    "ईमेल": "email", "पार्टी": "party", "स्कूल": "school", "कॉलेज": "college", "हॉस्टल": "hostel", "एग्जाम": "exam", "फीस": "fees", "ट्रिप": "trip",
    "टिकट": "ticket", "फ्लाइट": "flight", "होटल": "hotel", "डॉक्टर": "doctor", "पुलिस": "police", "केस": "case", "कार्ड": "card", "ऐप": "app",
    "फॉर्म": "form", "रिपोर्ट": "report", "प्रॉब्लम": "problem", "टेंशन": "tension", "चांस": "chance", "लास्ट": "last", "फाइनल": "final",
    "परसेंट": "percent", "मिनट": "minute", "सेकंड": "second", "लाइन": "line", "बिल": "bill", "चार्ज": "charge", "अपडेट": "update", "केवाईसी": "KYC",
    "बुक": "book", "चेक": "check", "ट्राई": "try", "हेलो": "hello", "हैलो": "hello", "बाय": "bye", "डेमो": "demo", "डैशबोर्ड": "dashboard",
}


def _key(word):
    return unicodedata.normalize("NFD", word).replace("\u0901", "\u0902").replace("\u200c", "").replace("\u200d", "")


WORDS = {_key(word): spelling for word, spelling in WORDS.items()}


def _units(word):
    """The word as sounds: [consonant in English letters, vowel, nasal?]. The vowel is "a" for the unwritten one,
    None where the consonant is joined to the next, and "ii" and "uu" for the long ones. A vowel written on its own
    has "" for its consonant."""
    units, i = [], 0
    while i < len(word):
        ch = word[i]
        i += 1
        if ch in CONSONANTS:
            sound = CONSONANTS[ch]
            if word[i:i + 1] == NUKTA:
                sound, i = DOTTED.get(ch, sound), i + 1
            nxt = word[i:i + 1]
            if nxt == VIRAMA:
                vowel, i = None, i + 1
            elif nxt in MARKS:
                vowel, i = MARKS[nxt], i + 1
            else:
                vowel = "a"
            units.append([sound, vowel, False, ch])
        elif ch in VOWELS:
            units.append(["", VOWELS[ch], False, ch])
        elif ch in MARKS and units and units[-1][1] in (None, "a"):      # a vowel sign after a dotted or oddly ordered letter
            units[-1][1] = MARKS[ch]
        elif ch in NASALS and units:
            units[-1][2] = True
        elif ch == VISARGA and units:
            units.append(["h", None, False, ch])
    return units


def _drop_unsaid(units):
    """Hindi does not say every unwritten "a": करना is karna, not karana. Mark the ones that are dropped."""
    said = [vowel is not None for _, vowel, _, _ in units]
    last = len(units) - 1
    if last > 0 and units[last][1] == "a" and not units[last][2] and units[last][0]:
        joined = units[last - 1][1] is None
        tr = joined and units[last][0] == "r" and units[last - 1][0] == "t"      # मित्र mitra, पत्र patra
        if not (joined and units[last][0] in KEEPS_LAST_A) and not tr:
            said[last] = False
    for i in range(last - 1, 0, -1):      # from the end: between a vowel and a consonant that carries a vowel
        if units[i][1] == "a" and not units[i][2] and units[i][0] and said[i - 1] and said[i + 1] and units[i + 1][0]:      # not before a bare vowel: मुंबई
            said[i] = False
    return said


def _word(word, marathi=False):
    known = WORDS.get(_key(word))
    if known:
        return known
    units = _units(unicodedata.normalize("NFD", word))
    if not units:
        return ""
    said = _drop_unsaid(units)
    voiced = [i for i, yes in enumerate(said) if yes]
    first, final = (voiced[0], voiced[-1]) if voiced else (-1, -1)
    out, last = [], len(units) - 1
    for i, (sound, vowel, nasal, letter) in enumerate(units):
        ends = i == final and i == last                 # the word ends in this vowel
        closed = i == final and i < last                # the last vowel, with a consonant after it: baat, theek
        alone = sound == ""                             # a vowel written on its own
        after = alone and i > 0 and said[i - 1]         # straight after another vowel: गए, कोई, बताइए
        before = units[i - 1][1] if after else None
        nxt = units[i + 1] if i < last else None

        # ---- the consonant
        if letter == "छ":
            sound = "h" if i and units[i - 1][3] == "च" and units[i - 1][1] is None else "chh" if i == 0 else "ch"      # अच्छा achha, छोटा chhota, कुछ kuch
        elif letter == "व" and sound == "v":
            joined = i > 0 and units[i - 1][1] is None
            if joined or (said[i] and vowel in ("a", "aa", "o", "ai", "au")):
                sound = "w"                              # वाला wala, जवाब jawaab, स्वागत swagat; विश्वास stays v
        elif letter == "ञ" and i and units[i - 1][3] == "ज" and units[i - 1][1] is None:
            sound = "y"                                  # ज्ञ: gy
        if letter == "ज" and vowel is None and nxt and nxt[3] == "ञ":
            sound = "g"

        # ---- the vowel
        if not said[i]:
            text = ""
        elif vowel == "a":
            leans = nxt and nxt[3] == "ह" and not said[i + 1] and i + 1 < last      # पहले pehle, कहना kehna
            text = "e" if leans and not nasal else "a"
            if nasal and marathi and (i == last or (i == last - 1 and units[last][3] in "चय")):
                nasal = False                                                       # Marathi: झालं zhala, खरंच kharach, not "n"
        elif vowel == "aa":
            if nasal:
                text = "a" if ends and len(voiced) > 1 else "aa"                    # यहाँ yahan, हाँ haan, पाँच paanch
            else:
                pair = i == first and len(voiced) == 2 and final == last and units[final][0]      # two beats, ending in a vowel
                text = "aa" if (alone and i == 0) or closed or pair else "a"        # आप aap, बात baat, गाड़ी gaadi, हमारा hamara
        elif vowel == "ii":
            if after:
                text = "yi" if before == "a" and last == 1 else "i"                 # गई gayi, कोई koi, मुंबई mumbai, अट्ठाईस atthais
            elif ends:
                text = "i"                                                          # की ki, पानी pani
            elif nxt and nxt[3] == "ज" and nxt[1] == "i":
                text = "i"                                                          # कीजिए kijiye, दीजिए dijiye
            else:
                text = "ee" if closed or i == first or (alone and i == 0) else "i"  # ठीक theek, नीचे neeche, महीना mahina
        elif vowel == "uu":
            text = "oo" if nasal or closed or i == first or (alone and i == 0) else "u"      # हूँ hoon, ज़रूर zaroor, पूरा poora
            if ends and not nasal:
                text = "u"                                                          # तू tu, राजू raju
        elif vowel == "e":
            text = ("e" if before in ("u", "uu") else "ye") if after else "e"       # हुए hue, गए gaye, लिए liye
            if nasal and ends:
                text += "i"                                                         # में mein, करें karein
        elif vowel == "i" and after and before == "a":
            text = "yi"
        else:
            text = vowel
        if nasal and said[i]:
            text += "m" if nxt and nxt[0].startswith(LABIAL) else "n"               # संभव sambhav, मुंबई mumbai
        out.append(sound + text)
    return "".join(out)


DEVANAGARI = re.compile(r"[\u0900-\u0963\u0970-\u097f\u200c\u200d]+")
MARKS_AND_DIGITS = str.maketrans({"\u0964": ".", "\u0965": ".", **{chr(0x0966 + n): str(n) for n in range(10)}})


@lru_cache(20_000)
def roman(text, lang="hi-IN"):
    """The same words in English letters. Each sentence starts with a capital. lang: "mr-IN" for a call in Marathi."""
    if not isinstance(text, str) or not re.search(r"[\u0900-\u097f]", text):
        return text
    out = DEVANAGARI.sub(lambda found: _word(found.group(), lang == "mr-IN"), text.translate(MARKS_AND_DIGITS))
    return re.sub(r"(^|[.?!]\s+)([a-z])", lambda found: found.group(1) + found.group(2).upper(), out)


def roman_all(value, lang="hi-IN"):
    """roman() for every string inside a dict or list, for messages on their way to the page."""
    if isinstance(value, str):
        return roman(value, lang)
    if isinstance(value, dict):
        return {key: roman_all(inner, lang) for key, inner in value.items()}
    if isinstance(value, list):
        return [roman_all(inner, lang) for inner in value]
    return value

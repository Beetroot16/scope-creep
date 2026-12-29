"""Local, in-character replies when no generated draft passes review.

Keep the number in the game state. A caller has a reason to say it out loud
when it changes, when asked directly, and when the two sides settle.
"""
import re

from engine.rules import money


ASKS_TERMS = re.compile(
    r"\b(?:how (?:much|many)|(?:what(?:['’]s| is| was)|tell me|repeat|remind me of) "
    r"(?:your|the) (?:best |final |current )?(?:offer|rate|price|wait|deadline|budget|limit)"
    r"|what (?:can|will|are) you (?:give|offer|pay|offering)|best you can do|last price|kitn[aei])\b"
    r"|कितन[ाेी]|क्या भाव|आख़िरी दाम", re.I)

# Each caller has a different objection, a concrete question, and a way of
# making a concession. The latter is always paired with the actual amount.
LINES = {
    "pm": ("Client को खाली screen तो नहीं दिखा सकते।", "Dashboard का कौन सा हिस्सा पहले दिखा सकते हैं?", "पूरे dashboard के लिए {} निकाल सकता हूँ।"),
    "founder": ("Release खिसका दी तो users को क्या बताऊँगा?", "सबसे ज़्यादा वक़्त कहाँ लग रहा है?", "पूरी release के लिए {} दे सकता हूँ।"),
    "client": ("मेरी team को ये बदलाव launch पर चाहिए।", "कौन सा बदलाव launch के बाद तक रुक सकता है?", "फिलहाल मुझे {} चाहिए।"),
    "chai": ("दूध का भाव भी तो देखो यार।", "रोज़ की चाय यहीं से होगी क्या?", "चलो, तुम्हारे लिए {} लगा देता हूँ।"),
    "guitar": ("इस guitar पे margin वैसे ही कम है।", "आज ही लेने का इरादा है क्या?", "इसका दाम {} कर सकता हूँ।"),
    "leave": ("Release भी तो इसी हफ़्ते है यार।", "तुम्हारी जगह काम कौन संभालेगा?", "अभी {} की छुट्टी निकाल सकता हूँ।"),
    "kt": ("सिर्फ़ final answer नहीं, मैं पूरा तरीका देखती हूँ।", "मैं तुम्हारा हल फिर से देखती हूँ। शुरुआत कैसे की थी?", "अभी तुम्हारे {} बनते हैं।"),
    "cafe": ("अभी सारी tables भरी हुई हैं।", "Counter पर बैठना चलेगा?", "Wait घटाकर {} कर सकता हूँ।"),
    "bank": ("Rate बदलने के लिए मुझे branch में वजह देनी होगी।", "किसी और bank का written offer है आपके पास?", "आपके लिए {} का rate लगा सकता हूँ।"),
    "salary": ("मुझे ये बढ़ोतरी finance को समझानी पड़ेगी।", "इस role के लिए आपकी सबसे बड़ी strength क्या है?", "मेरे पास {} तक की गुंजाइश है।"),
}

# Only refer to a tactic the referee actually saw in this reply.
REACTIONS = {
    "pm": {"plan": "Demo अलग रखने से बात बन सकती है।", "evidence": "अब समझा कि वक़्त कहाँ जा रहा है।",
           "trade": "Scope घटा तो client को समझाना पड़ेगा।"},
    "founder": {"plan": "कम से कम users को कुछ आज़माने को मिलेगा।", "evidence": "अब estimate समझ में आया।"},
    "client": {"trade": "कुछ चीज़ें बाद में रखने पर सोच सकती हूँ।", "plan": "अलग releases का मतलब अब समझ आया।"},
    "guitar": {"payment": "आज ही payment हो तो गुंजाइश है।", "alternative": "उस price में warranty भी मिल रही है?"},
    "bank": {"alternative": "दूसरे bank का offer है तो उसकी copy चाहिए होगी।"},
    "salary": {"alternative": "दूसरा offer है तो मुझे भी budget फिर से देखना पड़ेगा।"},
}


def _amount(game, value, lang):
    unit = game.s["unit"]
    if lang == "hi-IN" and unit in ("days", "minutes", "rupees"):
        return f"{value:,} " + {"days": "दिन", "minutes": "मिनट", "rupees": "रुपये"}[unit]
    if value == 1 and unit in ("days", "minutes", "extra features", "marks"):
        return f"1 {unit[:-1]}"
    return money(game.s, value)


def bare_repeat(game, turn, text):
    """A bare amount can answer a question. Otherwise a held offer needs a real reply."""
    if turn.get("ending") or turn["agreed"] or turn["offer"] != game.offer or ASKS_TERMS.search(turn.get("heard") or ""):
        return False
    words = text.rstrip(" .,!।?").casefold()
    return words == str(game.offer) or any(words == _amount(game, game.offer, lang).casefold() for lang in ("hi-IN", "en-IN"))


def role_correction(turn):
    return re.search(r"\b(?:you(?:['’]re| are)?|i(?:['’]m| am)? not) (?:the |my |a )?(?:teacher|examiner)\b"
                     r"|(?:आप|तुम) (?:ही )?(?:टीचर|teacher)|मैं (?:टीचर|teacher) नहीं", turn.get("heard") or "", re.I)


def counteroffer(game, turn, lang):
    amount = _amount(game, turn["offer"], lang)
    english = lang == "en-IN"
    if turn["agreed"]:
        return f"Agreed. It's {amount}." if english else f"ठीक है, {amount} पक्का।"
    if turn.get("ending") == "timeout":
        return f"I have to go. My limit is {amount}." if english else f"बस, {amount} तक ही हो पाएगा। अब फ़ोन रखना होगा।"

    changed = turn["offer"] != game.offer
    asked = ASKS_TERMS.search(turn.get("heard") or "")
    if english:
        if changed:
            return (f"I can stretch to {amount}." if game.moves % 2 == 0 else f"How about {amount} instead?")
        if asked:
            return f"I'm still at {amount}."
        return _unsaid(game, ["What's making that difficult for you?", "I need a reason to change this.",
                             "What could we do differently?", "That still leaves me in a bind."])

    name = game.s["id"]
    objection, question, concession = LINES.get(name, (
        "इसमें मेरे लिए भी मुश्किल है।", "इससे क्या फ़र्क पड़ेगा?", "अभी {} तक हो सकता है।"))
    reactions = REACTIONS.get(name, {})
    reaction = next((reactions[t] for t in turn.get("fresh", ()) if t in reactions), "")
    if changed:
        # Vary the wording even across *different* amounts.
        alternatives = [concession, "{} पर बात बन सकती है?", "{} से आगे जाना मुश्किल है।"]
        line = alternatives[game.moves % len(alternatives)].format(amount)
        return f"{reaction} {line}" if reaction and not reaction.endswith("?") else line
    if asked:
        return _unsaid(game, [f"अभी तो {amount} है।", f"{amount} से आगे मुश्किल है।", f"फिलहाल {amount}।"])
    if name == "kt":
        if role_correction(turn):
            return "माफ़ करना, जाँचने का काम मेरा है। मैं तुम्हारा हल देखती हूँ।"
        if re.search(r"recheck|check|question|सवाल|जाँच|चेक", turn.get("heard") or "", re.I):
            return _unsaid(game, ["मैं उस सवाल का हल फिर से देखती हूँ।", "मैं देखती हूँ कि हर सही step के marks जुड़े हैं या नहीं।", objection])
    if turn.get("corrects"):
        return _unsaid(game, ["अच्छा, मैंने ग़लत समझा था।", "वो बात समझने में मुझसे चूक हुई।", objection])
    last = next((text for who, text in reversed(game.transcript) if who != "Player"), "")
    lines = [objection, question] if "?" in last else [question, objection]
    if reaction:
        lines.insert(0, reaction)
    if turn.get("tone") == "rude":
        lines.insert(0, "आराम से बात कर सकते हैं ना?")
    return _unsaid(game, [*lines, "मेरी भी कुछ मजबूरियाँ हैं।", "कुछ और रास्ता है आपके पास?", "ऐसे तो बात नहीं बनेगी।"])


def _unsaid(game, lines):
    # Once all options have been used, bring back the least recently heard one.
    last = {text: i for i, (who, text) in enumerate(game.transcript) if who != "Player"}
    return min(lines, key=lambda line: last.get(line, -1))


# These lines use only the public premise. With a hidden topic, wait until
# the player has disclosed it before referring to it, even on a failed draft.
CONCERNS = {
    "it": ("Admin access का हिसाब मुझे देना पड़ता है।", "किस काम के लिए access चाहिए?"),
    "insurance": ("Policy में आपको किस चीज़ की चिंता है?", "Premium वाली बात पहले कर लें?"),
    "goa": ("बेटा, चिंता तो होगी ना मुझे।", "वहाँ ज़रूरत पड़ी तो किसे फ़ोन करूँ?"),
    "fire": ("मुझे थोड़ा वक़्त चाहिए ये समझने के लिए।", "अब मेरा क्या होगा?"),
    "hover": ("अरे, असली मज़ा तो आगे है।", "अच्छा, तुम्हें कहीं जाना है क्या?"),
    "gf": ("बेटा, मेरे लिए ये सब नया है।", "तुम दोनों की मुलाक़ात कैसे हुई?"),
    "pc": ("बेटा, ये छोटा खर्चा नहीं है।", "अभी वाले computer में दिक्कत क्या है?"),
    "doodh": ("अब चाय किससे बनाऊँ मैं?", "और उस बर्तन का क्या हाल है?"),
    "comingout": ("बेटा, मैं सुन रही हूँ। आराम से कहो।", "तुम्हें अभी मुझसे क्या चाहिए?", "मुझे थोड़ा समझने दो, बेटा।"),
    "toilet": ("बीच में class छोड़ना ज़रूरी है?", "कितनी देर लगेगी?"),
    "emptyseat": ("What do you usually do at lunch?", "We barely know you yet.", "What made you pick our table?"),
    "crush": ("मुझे थोड़ा सोचने का वक़्त चाहिए।", "अभी मुझसे जवाब की उम्मीद मत रखो।"),
    "anime": ("यार, मुझे तो अपना पुराना show ही पसंद है।", "इसमें ऐसा क्या है जो मुझे अच्छा लगेगा?"),
    "genshin": ("मेरे फ़ोन में जगह का भी तो चक्कर है।", "और अगर मुझे मज़ा नहीं आया तो?"),
    "stranger": ("मुझे सच में जल्दी है।", "बस सीधी सी बात बताइए, मुझसे क्या चाहिए?"),
    "smoking": ("मुझे तुम्हारी फ़िक्र है, बेटा।", "आगे क्या करने का सोचा है?"),
    "exam": ("मुझे report भी लिखनी है।", "Answer sheet में क्या देखूँ मैं?"),
    "flight": ("बेटा, ये सब सुनकर मुझे घबराहट हो रही है।", "उतर के फ़ोन आएगा ना तुम्हारा?"),
    "affair": ("मुझे अभी भी बहुत तकलीफ़ हो रही है।", "तुम्हें मुझसे क्या उम्मीद है?"),
    "kandepohe": ("आता जोशींना काय सांगू मी?", "पण तुला नेमकी कसली काळजी वाटतेय?"),
}
HOLDS = {
    "hi-IN": ("अच्छा, फिर?", "मुझे ये बात पूरी समझ नहीं आई।", "तुम्हें क्या लगता है?", "ज़रा रुकना, सोचने दो।"),
    "mr-IN": ("थोडं अजून सांग.", "हं. अजून पटलं नाही.", "मला जरा विचार करू दे."),
    "en-IN": ("I'm still thinking about it.", "What's your take on that?", "Hang on, let me think."),
}


def hold(game, turn, lang):
    name = game.s["id"]
    if game.kind == "refuse":
        return _unsaid(game, ("आप लाइन पर हैं?", "मेरी आवाज़ आ रही है?", "लगता है आप मेरी बात नहीं मानेंगे।"))
    if game.s.get("guarded") and game.meter + turn.get("mood_change", 0) <= game.s["meter_start"] - 15:
        return _unsaid(game, ("नहीं, मुझे ऐसे बात करना पसंद नहीं।", "मुझ पर दबाव मत डालो। मेरा जवाब ना है।"))
    if game._closed_locks(turn.get("opened", game.opened)):
        return _unsaid(game, ("क्या बात है? आराम से कहो।", "जल्दी नहीं है, मैं सुन रही हूँ।" if game.s.get("gentle") else "अच्छा, फिर क्या हुआ?",
                              "कोई परेशानी है क्या?", "मन में क्या चल रहा है?"))
    options = CONCERNS.get(name, ())
    if game.s.get("gentle"):
        return _unsaid(game, options or HOLDS["hi-IN"])
    if turn.get("push") in ("good", "great") and lang == "hi-IN" and not game.s.get("guarded"):
        options = ("अब बात थोड़ी साफ़ हुई।", "ये बात तो समझ में आती है।", *options)
    return _unsaid(game, [*options, *HOLDS.get(lang, HOLDS["en-IN"])])

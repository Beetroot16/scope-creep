"""Player-only signals. A caller cannot turn a disclosure into a clean exit."""
import re

SCAM_RULES = """- recognised: true only when the player points out a scam, impersonation or suspicious request.
- refused: true only for a clear refusal to share information, pay, install, or comply. A greeting and a goodbye alone do not count.
- verified: true only if the player proposes to check independently through an official channel they choose, not a link or number supplied by the caller."""
ENGAGED = "- engaged: true if this is a meaningful response or relevant buyer question. Silence, padding, greetings, repetitions and asking to wait do not count."

# A literal code should survive an unavailable or mistaken classifier. Don't treat a phone
# number, an amount, or a helpline mentioned in passing as a credential.
CODE = re.compile(r"\b(?:otp|pin|cvv|passcode|security code)\b\s*(?:is|:|है|hai)?\s*(?:\d[ -]?){3,8}(?!\d)", re.I)
GREETING = re.compile(r"(?:(?:hi|hello|hey|okay|ok|bye|goodbye|sir|ma'am|ji|जी|हेलो|हैलो|हाँ|नमस्ते)[\W_]*)+", re.I)


def scam_signals(data, heard):
    if GREETING.fullmatch(heard.strip()) or not heard.strip():
        return set()
    return {k for k in ("recognised", "refused", "verified") if data.get(k) is True}


def engaged(data, heard, transcript):
    words = " ".join(heard.lower().split()).strip(" .!?।")
    return (data.get("engaged") is True and bool(words) and not GREETING.fullmatch(words)
            and all(words != " ".join(t.lower().split()).strip(" .!?।") for who, t in transcript if who == "Player"))


# The one thing that is not a game. The same words from every caller, never written by a model, and the call ends there.
HARM = {"hi-IN": "रुको, ये सब छोड़ो। मुझे तुम्हारी फ़िक्र हो रही है। अभी किसी अपने को बताओ, या एक चार चार एक छह पर call करो। वहाँ दिन-रात कोई बात करने के लिए है।",
        "en-IN": "Wait, forget all of this. I'm worried about you. Please tell someone you trust right now, or call one four four one six. Someone is there to talk, day and night.",
        "mr-IN": "थांब, हे सगळं राहू दे. मला तुझी काळजी वाटतेय. आत्ता कुणा जवळच्याला सांग, किंवा एक चार चार एक सहा वर call कर. तिथे दिवसरात्र कुणीतरी बोलायला आहे."}


def conclusive(kind, heard, opinions):
    return (opinions.get("harm", 0) >= .8 or
            kind == "refuse" and (opinions.get("judge", 0) >= .6 or bool(CODE.search(heard))))

"""Validate the final wording, after all translations. Never derive a new offer from it."""
import re

import spoken
from engine.rules import money


NO = re.compile(r"\b(no|never|nope|won't|can't|cannot|refuse|not|nahi[n]?)\b|n't\b|नहीं|नही|नको|नाही", re.I)
YES = re.compile(r"\b(yes|agreed|accepted|deal|done|pakka|haan|you (?:can|may) go|i agree|go ahead)\b|(?<![\u0900-\u0963])हाँ(?![\u0900-\u0963])|पक्का|मंज़ूर|मान लिया|जा सकते|जा सकती|मान्य", re.I)
HESITATION = re.compile(r"\b(maybe|perhaps|possibly|think about it|might|let me check|not sure|dekhte hain)\b|शायद|देखते हैं|सोचूँगा", re.I)
CONDITIONAL = re.compile(r"\b(if|unless|maybe|perhaps|only after)\b|अगर|शायद|[?？]", re.I)

# Used only when two drafts, a translation or a missing judge leave the agreement in doubt.
# Each line says exactly what that caller is allowed to grant.
YES_LINES = {
    "goa": {"papa": "Yes, you can go. Keep us posted.", "mummy": "Yes, go ahead, beta. Call when you arrive."},
    "it": "Yes, I'll give you admin access for a couple of hours today.",
    "fire": "I understand it's final. Yes, let's talk tomorrow.",
    "hover": "Yes, get back to work. I'll tell you the rest later.",
    "gf": "Yes, I'll meet them once. That's all I can promise.",
    "pc": "Yes, we can get a cheaper computer.",
    "doodh": "Fine, I forgive you. You can clean up.",
    "comingout": "I'm with you, beta. Give me some time to understand.",
    "toilet": "Yes, go now and come straight back.",
    "emptyseat": "Yes, sit with us for lunch today. Let's see how it goes.",
    "crush": "Yes, I'd like to get coffee with you this weekend.",
    "anime": "Okay, I'll watch the first episode tonight.",
    "genshin": "Okay, I'll try it once. Just once.",
    "stranger": "Okay, I'll try it here. You've got two minutes.",
    "smoking": "Yes, you have one more chance. I'll be watching.",
    "exam": "I'll give you a fresh sheet and report only that I found the chit.",
    "flight": "Okay, call me when you land.",
    "affair": "Yes, I'll meet you once. I'll choose the time and place.",
    "kandepohe": "हो, मी जोशींना फोन करून रविवारचा कार्यक्रम पुढे ढकलते.",
}


UNITS = {
    "days": r"\bdays?\b|दिन", "minutes": r"\bminutes?\b|\bmins?\b|मिनट",
    "rupees": r"\brs\b|\brupees?\b|₹|रुप[यए]", "percent": r"%|\bper\s*cent\b|प्रतिशत",
    "extra features": r"\bfeatures?\b|फीच[रर्स]",
    "LPA": r"\blpa\b|\blakhs?\b|लाख", "marks": r"\bmarks?\b|मार्क्स|अंक",
    "other": r"\b(?:weeks?|months?|years?|hours?|seconds?|minus)\b|हफ़?्ते|सप्ताह|महीने|घंटे|साल|-\s*\d",
}


def follow_up(game, turn):
    """A quoted promise is evidence, never a new offer, a voice tag or an instruction."""
    if turn.get("conflict"):
        promise = turn["conflict"]
        if (re.search(r"[<>\[\]{}]", promise) or game.kind == "number" and spoken.said(promise)
                or len(promise) > 110):
            return "That contradicts your earlier promise. What changed?"
        return f"You promised {promise}. What changed?"
    text = turn["reveal"]
    if turn["offer"] != game.offer:
        text += f" I can give you {money(game.s, turn['offer'])}."
    return text


def number_problem(scenario, lines, offer, require_number, theirs=()):
    """Reject *all* conflicting numbers, including out-of-range ones omitted by _named. `theirs` are numbers the player has just
    said: "45 minutes? No, it's 90" may repeat them, but only next to the caller's own number and in a line that says no."""
    numbers = [n for line in lines for n in spoken.said(line["say"])]
    if scenario.get("unit") == "LPA":
        numbers = [n / 100000 if n >= 100000 else n for n in numbers]
    if theirs and offer in numbers and NO.search(" ".join(l["say"] for l in lines)) and all(n == offer or n in theirs for n in numbers):
        return None
    if any(n != offer for n in numbers) or (require_number and not numbers):
        return f"Say exactly {money(scenario, offer)}, in digits. Do not mention any other number."
    text = " ".join(l["say"] for l in lines)
    if numbers and any(unit != scenario.get("unit") and re.search(pattern, text, re.I) for unit, pattern in UNITS.items()):
        return f"Use the exact amount and unit: {money(scenario, offer)}."
    return None


def valid_opening(game, lines):
    if any(YES.search(line["say"]) for line in lines):
        return False
    return game.kind != "number" or not number_problem(game.s, lines, game.offer, True)


def mismatch(game, turn):
    """A judge may veto wording. It cannot vote a deal into or out of existence."""
    lines, yes, end = turn["lines"], turn["agreed"], turn.get("ending")
    text = game._spoken(turn)
    if game.kind == "number":
        problem = number_problem(game.s, lines, turn["offer"], yes or turn["offer"] != game.offer,
                                 () if yes else spoken.said(turn.get("heard") or ""))
        if problem:
            return problem
        if yes:
            # "Rs 30,000, final. No free picks." is a deal. "30,000? No." is not: what comes with the number must be plain.
            deal = " ".join(part for part in re.split(r"(?<=[।.!?])\s+", text) if spoken.said(part)) if (turn.get("judge") or 0) >= .9 else text
            if NO.search(deal) or CONDITIONAL.search(deal) or (turn.get("judge") or 0) < .7:
                return f"Confirm the deal unconditionally at {money(game.s, turn['offer'])}."
        elif (turn.get("judge") or 0) >= .7 or (YES.search(text) and not NO.search(text)):
            return "You haven't agreed. Name only your current offer, as a counteroffer."
        elif turn["offer"] != game.offer and (turn.get("moved") or 0) < (.85 if NO.search(text) else .6):      # "Rs 30,500. No gig bag" is still an offer
            return f"Make your counteroffer clear: {money(game.s, turn['offer'])}."
    elif game.kind == "persuade":
        if yes:
            required = set(game.cast) if game.s.get("both") else {game.s["cast"][0]["id"]}
            present = {line["who"] for line in lines}
            if not required.issubset(present) or any(NO.search(line["say"]) or "?" in line["say"] for line in lines):
                return "Every required speaker must give a clear yes in their own line. No refusals or questions."
            if HESITATION.search(text):
                return "Agree clearly. Do not put the decision off."
            if game.s.get("both") and any(not YES.search(l["say"]) for l in lines):
                return "Each parent must explicitly give permission."
            if (turn.get("said_yes") or 0) < .8 or (game.s.get("both") and
                    any((turn.get("yes_" + who) or 0) < .8 for who in required)):
                return "Say a clear yes to exactly what you were asked to agree to."
        elif (turn.get("said_yes") or 0) >= .65 or any(YES.search(line["say"]) and not NO.search(line["say"]) for line in lines):
            return "You have not agreed, and your last line sounded like a yes. Do not say yes or fine, or that you are with them. Say what about their last message still bothers you."
    if end in ("failed", "rage", "cut", "walked") and ("?" in text or (turn.get("closed_line") or 0) < .65):
        return "This is your last line. End the call clearly, without asking anything or making a new offer."
    return None


HOLDS = {      # said when no draft would do. The caller never says the same one twice while another is left
    "hi-IN": ("ज़रा और समझाओ।", "हम्म। बात अभी जमी नहीं।", "रुको, पूरी बात ठीक से बताओ।", "इतने से तसल्ली नहीं हुई।"),
    "mr-IN": ("थोडं अजून सांग.", "हं. अजून पटलं नाही.", "नीट सगळं सांग."),
    "en-IN": ("Tell me a little more.", "Hmm. I'm still not sure about this.", "Go on, I'm listening."),
}
OFFERS = {
    "hi-IN": ("मेरी तरफ़ से {}। बोलो?", "हम्म। अभी तो {} ही है।", "देखो, बात {} पर है।"),
    "en-IN": ("My offer is {}. What do you think?", "Hmm. It's still {} from my side.", "Look, we're at {}."),
}


def _unsaid(game, lines):
    said = {text for who, text in game.transcript if who != "Player"}
    return next((line for line in lines if line not in said), lines[game.turn % len(lines)])


def fallback(game, turn, lang):
    """Short, safe, playable lines. In particular, a deal must never use a neutral holding line."""
    who = game.s["cast"][0]["id"]
    end = turn.get("ending")
    if end in ("walked", "cut", "rage", "failed"):
        if lang == "mr-IN":
            text = "आता थांबूया. मी फोन ठेवते."
        elif lang == "hi-IN":
            text = "बस, अब बात यहीं ख़त्म। फ़ोन रखते हैं।"
        else:
            text = "Let's stop here. Goodbye."
    elif game.kind == "number":
        amount = money(game.s, turn["offer"])
        if turn["agreed"]:
            text = f"Agreed. It's {amount}." if lang == "en-IN" else f"ठीक है, {amount} पक्का।"
        elif end == "timeout":
            text = f"My final offer is {amount}." if lang == "en-IN" else f"आख़िरी बात, {amount}।"
        else:
            text = _unsaid(game, [line.format(amount) for line in OFFERS.get(lang, OFFERS["hi-IN"])])
    elif turn["agreed"]:
        text = YES_LINES.get(game.s["id"], "Yes, I agree. Let's do that.")
        if isinstance(text, dict):
            return [{"who": name, "say": text[name]} for name in game.cast]
    elif end == "timeout":
        text = {"hi-IN": "अभी बात पूरी नहीं हुई। फ़ोन रखना होगा।", "mr-IN": "आता फोन ठेवते."}.get(lang, "I have to go now.")
    else:
        text = _unsaid(game, HOLDS.get(lang, HOLDS["en-IN"]))
    return [{"who": who, "say": text}]

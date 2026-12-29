"""Validate the final wording, after all translations. Never derive a new offer from it."""
import re

import spoken
from engine import replies
from engine.rules import money


NO = re.compile(r"\b(no|never|nope|won't|can't|cannot|refuse|not|nahi[n]?)\b|n't\b|नहीं|नही|नको|नाही", re.I)
YES = re.compile(r"\b(yes|agreed|accepted|deal|done|pakka|haan|you (?:can|may) go|i agree|go ahead)\b|(?<![\u0900-\u0963])हाँ(?![\u0900-\u0963])|पक्क[ाीे]|मंज़ूर|मान लिया|जा सकते|जा सकती|मान्य", re.I)
HESITATION = re.compile(r"\b(maybe|perhaps|possibly|think about it|might|let me check|not sure|dekhte hain)\b|शायद|देखते हैं|सोचूँगा", re.I)
CONDITIONAL = re.compile(r"\b(if|unless|maybe|perhaps|only after)\b|अगर|शायद|[?？]", re.I)

# A rejected stock line must not return via a generated draft or translation.
STOCK_OFFER = re.compile(
    r"(?:मेरी\s+तर[फफ़]़?\s+से|meri\s+tara(?:f|ph)\s+se).{0,60}(?:बोलो|bolo)"
    r"|\d\s*(?:दिन|मिनट|रुपये|days?|minutes?|rupees|marks|LPA|%|extra features?)?[\s,.।!?]+(?:बोलो|bolo)[.?!।]*$"
    r"|(?:हम्म[।,. ]+अभी तो|देखो[।,. ]+बात \d).{0,40}(?:ही है|पर है)"
    r"|\b(?:my offer is .{1,40}what do you think|it's still .{1,40}from my side)\b", re.I)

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
    text = " ".join(l["say"] for l in lines)
    quoted = theirs and offer in numbers and NO.search(text) and all(n == offer or n in theirs for n in numbers)
    if (not quoted and any(n != offer for n in numbers)) or (require_number and not numbers):
        return f"Say exactly {money(scenario, offer)}, in digits. Do not mention any other number."
    if numbers and any(unit != scenario.get("unit") and re.search(pattern, text, re.I) for unit, pattern in UNITS.items()):
        return f"Use the exact amount and unit: {money(scenario, offer)}."
    return None


# In school calls the named teacher is the speaker. The player is a student.
SCHOOL = {"kt", "toilet", "exam"}
TEACHER_ADDRESS = re.compile(
    r"(?:^|[,!?.।:])\s*(?:ma['’]?am|madam|mam|sir|professor|teacher|kulkarni|deshmukh|मैडम|मैम|सर|कुलकर्णी|देशमुख)"
    r"(?=\s|[,!?.।:]|$)|\byou(?:'re| are) (?:the |my )?(?:teacher|professor|examiner)\b"
    r"|(?:तुम|आप) (?:ही )?(?:टीचर|प्रोफेसर|शिक्षक|examiner|teacher) (?:हैं|हो)", re.I)


def wrong_address(scenario, text):
    return scenario.get("id") in SCHOOL and bool(TEACHER_ADDRESS.search(text or ""))


def valid_opening(game, lines):
    if any(YES.search(line["say"]) or STOCK_OFFER.search(line["say"]) or wrong_address(game.s, line["say"]) for line in lines):
        return False
    return game.kind != "number" or not number_problem(game.s, lines, game.offer, True)


def mismatch(game, turn):
    """A judge may veto wording. It cannot vote a deal into or out of existence."""
    lines, yes, end = turn["lines"], turn["agreed"], turn.get("ending")
    text = game._spoken(turn)
    if wrong_address(game.s, text):
        return "You are the teacher speaking to your student. Do not address them by your name or title."
    if game.kind == "number":
        if game.s["id"] == "kt" and not end and not yes and turn["offer"] == game.offer and replies.role_correction(turn):
            if not re.search(r"sorry|apologi[sz]e|my mistake|माफ़? करना|मेरी गलती", text, re.I):
                return "Apologize briefly for the mix-up. You grade the work. Return to reviewing their answer."
        if STOCK_OFFER.search(text):
            return "React to their point without asking them to speak. Keep the exact amount if it changed or you agreed."
        if replies.bare_repeat(game, turn, text):
            return "They know the amount. Explain what still bothers you about their proposal."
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
        text = replies.counteroffer(game, turn, lang)
    elif turn["agreed"]:
        text = YES_LINES.get(game.s["id"], "Yes, I agree. Let's do that.")
        if isinstance(text, dict):
            return [{"who": name, "say": text[name]} for name in game.cast]
    elif end == "timeout":
        text = {"hi-IN": "अभी बात पूरी नहीं हुई। फ़ोन रखना होगा।", "mr-IN": "आता फोन ठेवते."}.get(lang, "I have to go now.")
    else:
        text = replies.hold(game, turn, lang)
    return [{"who": who, "say": text}]

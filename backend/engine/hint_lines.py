"""Short, player-only alternatives when the writer has no usable hint by the end of playback."""

# Each is a move the scenario rewards. Keep these out of the caller and referee prompts.
BY_CALLER = {
    "chai": ("Try asking for yesterday's price just for today", "Try offering exact change", "Try asking about a group order"),
    "founder": ("Try naming what could ship first", "Try explaining a risk to users", "Try breaking down the work by task"),
    "client": ("Try moving an extra feature to a later release", "Try explaining the risk to launch day", "Try offering a simpler version"),
    "it": ("Try requesting temporary access to a single tool", "Try naming who gets blocked today", "Try offering to file the ticket now"),
    "guitar": ("Try offering to pay on the spot", "Try asking about the display guitar", "Try bundling a case with the guitar"),
    "insurance": ("Try asking what the policy excludes", "Try asking how claims work", "Try asking about renewal costs"),
    "goa": ("Try naming someone your parents can contact", "Try suggesting a regular check-in time", "Try explaining where you'll stay"),
    "leave": ("Try naming who can cover your work", "Try explaining what you'll finish before leaving", "Try setting a check-in time"),
    "fire": ("Try offering help with the next job", "Try arranging a time to talk tomorrow", "Try acknowledging something he did well"),
    "hover": ("Try setting a specific time to catch up", "Try naming your immediate deadline", "Try recalling a detail from the story"),
    "gf": ("Try suggesting a casual meeting over tea", "Try describing your partner's interests", "Try asking what worries Papa most"),
    "pc": ("Try naming software your laptop can't run", "Try offering to cover part of the cost", "Try suggesting a cheaper build"),
    "doodh": ("Try explaining what happened to the pan", "Try offering to replace the milk", "Try offering to make the chai"),
    "comingout": ("Try sharing how you feel right now", "Try asking for time to explain", "Try telling her what support would help"),
    "kt": ("Try pointing to a specific uncredited step", "Try checking how the marks add up", "Try offering to solve a question now"),
    "toilet": ("Try saying how soon you'll be back", "Try offering to leave your phone behind", "Try explaining why it can't wait"),
    "emptyseat": ("Try sharing a funny detail about yourself", "Try asking about something they enjoy", "Try suggesting a trial lunch"),
    "crush": ("Try making it easy to say no", "Try suggesting a specific cafe", "Try offering a choice of times"),
    "anime": ("Try comparing it to something Kabir loves", "Try offering to watch together", "Try trading episodes of your favourite shows"),
    "genshin": ("Try suggesting a device with more space", "Try offering to play together", "Try setting a short time to try it"),
    "cafe": ("Try asking about seats at the counter", "Try offering to leave before a reservation", "Try asking about no-shows"),
    "bank": ("Try asking about a shorter repayment term", "Try discussing your repayment history", "Try asking what written proof would help"),
    "stranger": ("Try explaining whose problem your product solves", "Try asking for honest criticism", "Try setting a clear end to the demo"),
    "smoking": ("Try owning what you hid from Papa", "Try explaining how it started", "Try suggesting a quit plan he can check"),
    "exam": ("Try suggesting a check against your answer sheet", "Try offering to start a fresh sheet", "Try explaining what the teacher can verify"),
    "flight": ("Try telling her who is with you", "Try explaining where you'll stay", "Try owning the lie without blaming her"),
    "affair": ("Try answering Noor's last question directly", "Try taking responsibility without making excuses", "Try letting Noor choose what happens next"),
    "salary": ("Try naming a benefit you'd lose by switching", "Try trading an earlier start for better pay", "Try pointing to a specific interview result"),
    "arrest": ("Try refusing the money transfer", "Try refusing to stay on video", "Try ending the call after refusing"),
    "kyc": ("Try refusing to share any codes", "Try refusing to open their link", "Try ending the call after refusing"),
    "bijli": ("Try refusing to install anything", "Try refusing to pay over the phone", "Try ending the call after refusing"),
    "kandepohe": ("Try offering to call the Joshis yourself", "Try suggesting another weekend to visit", "Try explaining why you're not ready"),
}

# These calls have different immediate needs before the player raises the subject.
OPENERS = {
    "goa": "Try naming where you want to travel",
    "fire": "Try explaining what happened to his role",
    "gf": "Try telling Papa about your relationship",
    "doodh": "Try telling her what happened to the milk",
    "crush": "Try inviting Arya for coffee without pressure",
    "flight": "Try telling her where you really are",
}

MEHTA = {
    "evidence": "Try breaking down how long each task takes",
    "plan": "Try offering a demo before the full build",
    "trade": "Try asking which features can wait",
    "inquiry": "Try asking what the client needs first",
}
CUSTOM = (
    "Try asking what worries them most",
    "Try suggesting a smaller first step",
    "Try offering a specific compromise",
    "Try naming what you can commit to today",
    "Try asking what would change their mind",
    "Try checking you understood their main concern",
    "Try giving an example from your own experience",
)


def choices(game):
    name = game.s["id"]
    if game.kind == "refuse" and "refused" in game.scam_skills:
        yield "Try hanging up now that you've refused", None
        yield "Try ending the call without sharing anything", None
        yield "Try using the hang up button", None
    if game.kind == "number" and not game._better(game.s["target"], game.offer):
        yield "Try confirming the offer that meets your goal", None
    if game._closed_locks(game.opened) and name in OPENERS:
        yield OPENERS[name], None
    if name == "pm":
        used = game.memory.tactics.union(n.get("move") for n in game.nudges)
        for move, text in MEHTA.items():
            if move not in used:
                yield text, move
    for text in BY_CALLER.get(name, ()):
        yield text, None
    # Also covers a custom scenario or a caller whose usual options have all been tried.
    for text in CUSTOM:
        yield text, None


def previous_lines(game):
    return {line.casefold() for n in game.nudges for line in (n["text"], n.get("source", ""))}


def backup(game, tried=()):
    skip = previous_lines(game).union(tried)
    text, move = next((text, move) for text, move in choices(game) if text.casefold() not in skip)
    return {"text": text, "source": text, "move": move, "fallback": True}

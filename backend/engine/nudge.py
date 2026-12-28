"""A small hint on the player's screen when the call is going round in circles: "Try naming who you are going with".

It is for the player alone. Neither the referee, the judge that scores the player nor the character is told that there was
a hint, or what it said, and nothing here touches the score: an answer that follows it is judged like any other. So if
hints do not help, the engine or the hint is wrong. nudge_trial.py measures that against the real models.

When: a message is a step forward if the number moved, the caller grew clearly more convinced, or they were told something
they did not know. After three in a row that were not, the judge is asked whether the call is going in circles. After four
nobody needs to ask. Five without a reason and the caller cuts the call (DEAD_END in game.py), so later is too late.
"""
import re

from engine.learning import MOVES

LOOKS_STUCK, IS_STUCK = 3, 4      # messages in a row without a step forward: when to ask the judge, and when it is plain
AGAIN, MOST = 2, 3                # further such messages before another hint, and hints in one call
CONVINCED_BY = 6                  # percent. A vague answer earns 3, which nobody would notice
LOOP_AT = .5
DONE_AT = .6
WORDS = 11

REPEAT = "That hint was shown already and did not help. Suggest a different move."
LOOP = {"type": "noul", "instructions": "Is this phone call going round in circles?",
        "criteria": {"true": "The caller keeps asking for, or objecting to, the same thing and has still not been given it, or the player keeps making the same point.",
                     "false": "The last few messages each bring up something new, and the call is getting somewhere."}}
DONE = {"type": "noul", "instructions": "Has the PLAYER already done what the HINT suggests, somewhere on this call?",
        "criteria": {"true": "The player has already said, offered or asked that, with the specifics the hint is about.",
                     "false": "The player has not, or has only touched on it vaguely."}}

WRITE = """You help a player who is stuck in a practice phone call. A small hint will appear on their screen while they think of what to say next.
The player is {you}. Their goal: {goal}
They are talking to {names}. {knows}
What moves {names}, and what does not:
{views}
{state}
Reply with ONLY JSON:
- stuck_on: under 15 words: what the caller keeps asking for or objecting to that the player has not settled.
- tried: under 15 words: what the player has already tried.
- nudge: one thing to do next, 4 to 9 plain English words, starting with "Try" and a verb ending in -ing. One thing the list above calls good or best, that answers what the caller is stuck on and that the player has not done yet. Never something the list calls weak or useless.
  Keep the detail that makes it count: if the list says a written offer from another named bank, "a competing offer" is not enough, "a written offer from another bank" is. If the caller asked a question, the hint is to answer that question, and says what about.
  It speaks to the player: "you" and "your", never "they" or "their" for the player.
  It names a kind of move and what it is about. It is never the line to say, never a quote, and has no numbers, prices or dates in it. Not "Try explaining more", "Try being honest" or "Try giving a reason": say about what. It must be something the player can do right now by talking, and it must not claim a fact about their life."""
FIELDS = {k: {"type": "string"} for k in ("stuck_on", "tried", "nudge")}


def step_forward(game, turn, before):
    """Whether the message just counted got the player anywhere. None if it says nothing either way."""
    if turn.get("told"):
        return True
    if game.kind == "refuse":
        return bool(game.impacts[-1]["skills"])
    if game.kind == "stall":
        return bool(turn.get("engaged"))
    if turn.get("waiting"):
        return False
    if turn.get("push") in ("chat", None):
        return None      # a question or a joke is neither. After a few of them the engine stops calling it chat
    gained = game._better(game.offer, before) if game.kind == "number" else game.offer - before >= CONVINCED_BY
    return bool(gained and turn["push"] in ("good", "great"))      # a token discount for a vague answer is not progress


def count(game, turn, before):
    step = step_forward(game, turn, before)
    game.idle = 0 if step else game.idle if step is None else game.idle + 1
    if step:
        game.nudged_at = 0
    return step


def due(game):
    """Whether to look for a hint now, before the player's next message."""
    if game.over or len(game.nudges) >= MOST or game.turn + 1 > game._max_turns():
        return False
    if game.nudged_at:
        return game.idle >= game.nudged_at + AGAIN
    return game.idle >= (IS_STUCK if game._waiting(game.opened) else LOOKS_STUCK)


def problem(text):
    """What is wrong with a hint as written, or ""."""
    if not re.match(r"Try [a-z]+ing\b", text):
        return 'Start with "Try" and a verb ending in -ing.'
    if len(text.split()) > WORDS:
        return "Make it shorter: at most 9 words."
    if re.search(r"[\d\"“”₹]|[^\x00-\x7f]", text.replace("’", "'")):
        return "No numbers, no quotes and only plain English."
    return ""


def find(game):
    """The hint, or "". Slow: it asks two models. Call it while the caller is talking, never while the player waits."""
    turn, idle, s = game.turn, game.idle, game.s
    names = " and ".join(c["name"] for c in s["cast"])
    call = "\n".join(f"{'PLAYER' if who == 'Player' else who}: {text}" for who, text in game.transcript)
    views = "\n".join(filter(None, [s.get("views"), *(lock["views"] for lock in game.locks.values())]))
    untold = [lock["news"] for lock in game._closed_locks(game.opened)]
    state = "\n".join(filter(None, [
        "The caller does not know this yet, and the player has to say it first: " + "; ".join(untold) + "." if untold else "",
        "Reasons that have already counted, and are worth nothing again: " + "; ".join(game.used) + "." if game.used else "",
        f"What the caller was missing after the last message: {game.missing}." if game.missing else "",
        "The player has already refused. What is left is to hang up." if "refused" in game.scam_skills else ""]))
    if not game.nudged_at and idle < IS_STUCK and game._noul({"loop": LOOP}, call, "Is the player stuck?").get("loop", 0) < LOOP_AT:
        return ""
    parts = [("system", "What the hint writer is told", WRITE.format(you=s["you"], goal=s["goal"], names=names, knows=s["knows"], views=views, state=state)),
             ("user", "The call so far", call + "".join(f"\nHINT ALREADY SHOWN, and it did not help: {n['text']}" for n in game.nudges))]
    wrong = ""
    for _ in range(2):
        data = game._write_nudge([*parts, ("user", "Why it was asked again", wrong)] if wrong else parts, wrong)
        text = " ".join(str(data.get("nudge") or "").split()).rstrip(".!")
        wrong = problem(text) or (REPEAT if any(text.casefold() == old.get("source", old["text"]).casefold() for old in game.nudges) else "")
        if not wrong and game._noul({"done": DONE}, f"{call}\nHINT: {text}", "Is the hint something new?").get("done", 0) >= DONE_AT:
            wrong = f'"{text}" is what the player has already done. Suggest a different move.'
        if not wrong:
            break
    if wrong or game.turn != turn or game.over:      # no hint is better than a bad one, or one for the turn before
        return ""
    move = data.get("move")
    source = text
    local = " ".join(str(data.get("local") or "").split())
    if (game.speaking.now != "en-IN" and 2 <= len(local.split()) <= 12 and len(local) <= 100
            and re.fullmatch(r"[A-Za-z ,.’'?!-]+", local)):
        if not any(local.casefold() == old["text"].casefold() for old in game.nudges):
            text = local
    game.nudges.append({"turn": turn, "text": text, "source": source, "idle": idle, "move": move if move in MOVES else None})
    game.nudged_at = idle
    return text

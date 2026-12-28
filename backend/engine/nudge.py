"""A small hint on the player's screen when the call is going round in circles: "Try naming who you are going with".

It is for the player alone. Neither the referee, the judge that scores the player nor the character is told that there was
a hint, or what it said, and nothing here touches the score: an answer that follows it is judged like any other. So if
hints do not help, the engine or the hint is wrong. nudge_trial.py measures that against the real models.

The game decides when help is due. The writer only suggests what to say next.
Only the call thread commits a suggestion, so late drafts cannot use up a hint.
"""
import re

from engine.hint_lines import backup, previous_lines
from engine.learning import MOVES
from voice import work

AFTER, MOST = 2, 3                # stalled replies before each hint, and hints per call
CONVINCED_BY = 6                  # percent. A vague answer earns 3, which nobody would notice
DONE_AT = .6
WORDS, CHARACTERS = 9, 80

REPEAT = "That hint was shown already and did not help. Suggest a different move."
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
    """Watch the visible meter separately from the goal progress measured in the review."""
    step = step_forward(game, turn, before)
    # Losing patience can be the price of a genuine concession. In a scam,
    # a drop in the caller's hold is itself an improvement.
    change = turn["mood_change"]
    recovering = change < 0 if game.kind == "refuse" else change > 0
    if step or recovering or "inquiry" in turn.get("fresh", ()):
        game.idle = 0
    else:
        game.idle += 1
    return step


def due(game):
    """Whether to look for a hint now, before the player's next message."""
    if game.over or game.turn >= game._max_turns() or len(game.nudges) >= MOST:
        return False
    return game.idle >= AFTER and (not game.nudges or game.turn - game.nudges[-1]["turn"] >= AFTER)


def problem(text):
    """What is wrong with a hint as written, or ""."""
    if not re.match(r"Try [a-z]+ing\b", text):
        return 'Start with "Try" and a verb ending in -ing.'
    if not 4 <= len(text.split()) <= WORDS or len(text) > CHARACTERS:
        return "Use 4 to 9 short words."
    if re.search(r"[\d\"“”₹]|[^\x00-\x7f]", text.replace("’", "'")):
        return "No numbers, no quotes and only plain English."
    return ""


def draft(game):
    """Prepare a suggestion during playback. This may finish after the player has moved on."""
    turn, s = game.turn, game.s
    names = " and ".join(c["name"] for c in s["cast"])
    call = "\n".join(f"{'PLAYER' if who == 'Player' else who}: {text}" for who, text in game.transcript)
    views = "\n".join(filter(None, [s.get("views"), *(lock["views"] for lock in game.locks.values())]))
    untold = [lock["news"] for lock in game._closed_locks(game.opened)]
    state = "\n".join(filter(None, [
        "The caller does not know this yet, and the player has to say it first: " + "; ".join(untold) + "." if untold else "",
        "Reasons that have already counted, and are worth nothing again: " + "; ".join(game.used) + "." if game.used else "",
        f"What the caller was missing after the last message: {game.missing}." if game.missing else "",
        "The player has already refused. What is left is to hang up." if "refused" in game.scam_skills else ""]))
    parts = [("system", "What the hint writer is told", WRITE.format(you=s["you"], goal=s["goal"], names=names, knows=s["knows"], views=views, state=state)),
             ("user", "The call so far", call + "".join(f"\nHINT ALREADY SHOWN: {n.get('source', n['text'])}" for n in game.nudges))]
    previous = previous_lines(game)
    tried = set()
    wrong = ""
    for _ in range(2):
        work.check()
        if work.leaving() or game.turn != turn or game.over:
            return None
        try:
            data = game._write_nudge([*parts, ("user", "Why it was asked again", wrong)] if wrong else parts, wrong)
        except Exception:  # The writer records errors in the trace. Use the local suggestion.
            break
        work.check()
        if work.leaving() or game.turn != turn or game.over:
            return None
        text = " ".join(str(data.get("nudge") or "").split()).rstrip(".!")
        wrong = problem(text) or (REPEAT if text.casefold() in previous else "")
        if wrong:
            continue
        done = game._noul({"done": DONE}, f"{call}\nHINT: {text}", "Is the hint something new?").get("done")
        if done is None:
            break
        if done >= DONE_AT:
            tried.add(text.casefold())
            wrong = f'"{text}" is what the player has already done. Suggest a different move.'
            continue
        move = data.get("move")
        local = " ".join(str(data.get("local") or "").split())
        translated = (game.speaking.now != "en-IN" and 2 <= len(local.split()) <= 12 and len(local) <= CHARACTERS
                      and re.fullmatch(r"[A-Za-z ,.’'?!-]+", local) and local.casefold() not in previous)
        return {"text": local if translated else text, "source": text, "move": move if move in MOVES else None}
    return backup(game, tried) if tried else None


def commit(game, turn, suggestion):
    """Choose once, right before the player can answer. Never wait for a model here."""
    if game.turn != turn or not due(game):
        return ""
    hint = suggestion or backup(game)
    game.nudges.append({"turn": turn, "idle": game.idle, **hint})
    return hint["text"]

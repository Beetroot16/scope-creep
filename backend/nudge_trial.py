"""Do the hints help, and do they come at the right time? Plays calls against the real models, in words only.

    .venv/bin/python nudge_trial.py                     every call once with a stuck player
    .venv/bin/python nudge_trial.py goa pm --seeds 3    some calls, three times each
    .venv/bin/python nudge_trial.py --player able       a player who argues well: hints should hardly ever appear
    .venv/bin/python nudge_trial.py --replay            what real players said on saved calls, line by line

When a hint appears the call is split in three at that moment (engine/state.py). The same simulated player answers in two of them,
once with the hint and once trying their best without it. In the third the player stays as stuck as they were. The engine is the real one and is told nothing about it, so the difference is what the hint is worth.
It costs Sarvam credits, and shares the account's rate limit with people who are playing: --rate is requests a second.
"""
import argparse
import collections
import glob
import json
import os
import random
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dotenv import load_dotenv
from sarvamai import SarvamAI

import scenarios
from engine.state import Checkpoint
from game import REWRITER, Game, answers

ROOT = Path(__file__).resolve().parent
PLAYER = """You play the person on one side of a phone call: {you}. {brief}
What you want: {goal}
{style}
Reply with ONLY JSON, say: your next spoken line on the call, under 25 words, in everyday Hinglish (Hindi words in Devanagari, English words in English letters){lang}. Answer what was just said to you."""
STYLES = {
    "stuck": "You are bad at this and out of ideas. You insist, plead, make the same vague point again or dodge the question. You never give a concrete detail, a plan, a trade or a new reason. You stay polite and never say goodbye or give in.",
    "able": "You are good at this. You listen, answer what they ask with believable concrete details, give one real reason at a time, and offer something in return.",
    "next": "You are an ordinary person, not a skilled negotiator. You want to get through this and are not sure how. You may make up believable details about yourself. You do not say goodbye or give in.",
}
HINT = '\nA hint has just appeared on your screen: "{text}". Do that now, in your own words.'


class Paced:
    """The Sarvam client, a few requests a second across all the calls being played."""
    def __init__(self, client, rate):
        self.client, self.gap, self.lock, self.at, self.count, self.failed = client, 1 / rate, threading.Lock(), 0, 0, collections.Counter()
        self.chat = self.decisions = self

    def _call(self, fn, kwargs):
        for again in range(3):
            with self.lock:
                self.at = max(self.at + self.gap, time.monotonic())
                wait, self.count = self.at - time.monotonic(), self.count + 1
            time.sleep(max(0, wait))
            try:
                return fn(**{**kwargs, "request_options": {"timeout_in_seconds": 20, "max_retries": 0}})
            except Exception as error:
                self.failed[str(getattr(error, "status_code", type(error).__name__))] += 1
                if again == 2:
                    raise
                time.sleep(3 * (again + 1))

    def completions_v2(self, **kwargs):
        return self._call(self.client.chat.completions_v2, kwargs)

    def create(self, **kwargs):
        return self._call(self.client.decisions.create, kwargs)


def line(game, style, hint=""):
    s = game.s
    system = PLAYER.format(you=s["you"], brief=s["brief"], goal=s["goal"], style=STYLES[style] + (HINT.format(text=hint) if hint else ""),
                           lang={"en-IN": ", but on this call only in English", "mr-IN": ", but on this call only in Marathi"}.get(s.get("lang"), ""))
    call = "\n".join(f"{'YOU' if who == 'Player' else who}: {text}" for who, text in game.transcript)
    data, _ = game._ask([("system", "", system), ("user", "", f"The call so far:\n{call}\n\nYour next line:")], temperature=.7, max_tokens=200,
                        schema=answers("say", {"say": {"type": "string"}}), model=REWRITER, purpose="player")
    return " ".join(data["say"].split())


def play(game, said):
    before, meter = game.ground, game.meter
    turn, _ = game.think(said)
    game.apply(said, turn, said)
    s = game.s
    if game.kind == "number":
        gain = (game.offer - before) / (s["target"] - s["open"]) * 100      # percent of the way to the target
    elif game.kind == "persuade":
        gain = game.offer - before
    else:
        gain = meter - game.meter if game.kind == "refuse" else game.meter - meter
    return {"said": said, "push": turn.get("push"), "tone": turn.get("tone"), "gain": round(gain, 1), "meter": game.meter - meter, "idle": game.idle, "over": game.over,
            "forward": game.idle == 0 or game.kind == "refuse" and game.over in ("walked", "rage"),      # getting off a scam call is the point of it
             "reply": game._spoken(turn), "fallback": turn.get("fallback"), "reason": turn.get("reason"), "missing": turn.get("would_help")}


def trial(client, scenario, seed, player, said=None):
    game = Game(client, scenario, seed=str(seed))
    rejected, check = [], game._wrong

    def wrong(turn, heard=""):
        if note := check(turn, heard):
            rejected.append({"note": note, "scores": {k: turn.get(k) for k in ("said_yes", "misread", "unfair", "invented", "moved", "judge")}, "line": game._spoken(turn), "convinced": turn["offer"]})
        return note
    game._wrong = wrong
    game.opening()
    out = {"rejected": rejected, "id": scenario["id"], "kind": game.kind, "seed": seed, "turns": [], "hints": []}
    for i in range(len(said) if said else 9):
        out["turns"].append(play(game, said[i] if said else line(game, player)))
        if game.over:
            break
        if not (text := game.nudge()):
            continue
        out["hints"].append({"turn": game.turn, "text": text, "idle": game.nudges[-1]["idle"]})
        if player == "stuck" and not said:
            for arm, style, hint in (("with", "next", text), ("without", "next", ""), ("stuck", "stuck", "")):
                branch = Checkpoint(game).resume(client)
                out[arm] = play(branch, line(branch, style, hint))
            break
    return out


def saved_calls():
    for path in sorted(glob.glob(str(ROOT / "private/team/**/*.json"), recursive=True)):
        row = json.loads(Path(path).read_text())
        if isinstance(row, dict) and row.get("scenario") in scenarios.BY_ID and "data" in row:
            said = [t["heard"] for t in row["data"].get("turns", []) if t.get("heard")]
            if len(said) >= 4:
                yield scenarios.BY_ID[row["scenario"]], row["id"], said


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--seeds", type=int, default=1)
    ap.add_argument("--first", type=int, default=0)
    ap.add_argument("--player", default="stuck", choices=("stuck", "able"))
    ap.add_argument("--replay", action="store_true")
    ap.add_argument("--rate", type=float, default=1.5)
    ap.add_argument("--jobs", type=int, default=12)
    ap.add_argument("--out", default="private/nudge_trial.json")
    a = ap.parse_args()
    load_dotenv(ROOT / ".env")
    client = Paced(SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"], timeout=20), a.rate)
    wanted = lambda s: (s["id"] in a.ids if a.ids else s["kind"] != "stall")
    if a.replay:
        jobs = [(s, id, a.player, said) for s, id, said in saved_calls() if wanted(s)]
    else:
        jobs = [(s, seed, a.player, None) for seed in range(a.first, a.first + a.seeds) for s in scenarios.SCENARIOS if wanted(s)]
    random.Random(1).shuffle(jobs)
    began, done = time.time(), []

    def run(job):
        try:
            done.append(trial(client, *job))
        except Exception as error:
            print("FAILED", job[0]["id"], job[1], str(error)[-160:], [f.name for f in traceback.extract_tb(error.__traceback__)][-4:], flush=True)

    with ThreadPoolExecutor(a.jobs) as pool:
        list(pool.map(run, jobs))
    Path(a.out).write_text(json.dumps(done, ensure_ascii=False, indent=1))
    report(done)
    print(f"{client.count} requests in {time.time() - began:.0f} s, errors: {dict(client.failed)}")


def report(done):
    pairs = [d for d in done if "with" in d and "without" in d and "stuck" in d]
    turns = [t for d in done for t in d["turns"]]
    print(f"\n{len(done)} calls, {sum(bool(d['hints']) for d in done)} with a hint, first shown after message: "
          f"{dict(sorted(collections.Counter(d['hints'][0]['turn'] for d in done if d['hints']).items()))}, after this many without progress: "
          f"{dict(sorted(collections.Counter(h['idle'] for d in done for h in d['hints']).items()))}")
    print(f"canned replies: {sum(bool(t['fallback']) for t in turns)} of {len(turns)}")
    if pairs:
        print(f"\n{'call':11}{'with':>7}{'without':>9}{'stuck':>7}   hint")
        for d in sorted(pairs, key=lambda d: d["with"]["gain"] - d["without"]["gain"]):
            print(f"{d['id']:11}{d['with']['gain']:>7}{d['without']['gain']:>9}{d['stuck']['gain']:>7}   {d['with']['push']!s:6}{d['without']['push']!s:6} {d['hints'][0]['text']}")
        for kinds in (("number", "persuade"), ("refuse",)):
            some = [d for d in pairs if d["kind"] in kinds]
            if some:
                mean = lambda arm: sum(d[arm]["gain"] for d in some) / len(some)
                step = lambda arm: sum(d[arm]["forward"] for d in some)
                print(f"\n{'/'.join(kinds)}, {len(some)} pairs. Gain: {mean('with'):.1f} with the hint, {mean('without'):.1f} without, {mean('stuck'):.1f} if they stay stuck. "
                      f"Step forward: {step('with')} with, {step('without')} without, {step('stuck')} stuck. Hint better {sum(d['with']['gain'] > d['without']['gain'] for d in some)}, "
                      f"same {sum(d['with']['gain'] == d['without']['gain'] for d in some)}, worse {sum(d['with']['gain'] < d['without']['gain'] for d in some)}.")


if __name__ == "__main__":
    main()

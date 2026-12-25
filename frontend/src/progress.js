// Best scores and what happened on earlier calls, kept in this browser.
const KEY = "scopecreep";

export function readProgress() {
  try { return JSON.parse(localStorage.getItem(KEY) || "{}"); } catch { return {}; }
}

export function writeProgress(progress) {
  localStorage.setItem(KEY, JSON.stringify(progress));
}

/** Add what the account remembers to what this browser does, so levels won on another device are open here too. */
export function mergeCalls(progress, calls) {
  const merged = { ...progress };
  for (const c of calls) {                         // newest first, so the latest call is the one the next level hears about
    if (!c.saved || c.score == null) continue;
    const old = merged[c.scenario] || { best: 0, won: false, carry: "" };
    merged[c.scenario] = { best: Math.max(old.best, c.score), won: old.won || Boolean(c.won), carry: old.carry || c.carry };
  }
  return merged;
}

/** A level opens once the level before it in the same pack is won. */
export function unlocked(scenario, scenarios, progress) {
  if (!scenario.level || scenario.level === 1) return true;
  const before = scenarios.find(s => s.pack === scenario.pack && s.level === scenario.level - 1);
  return !before || Boolean(progress[before.id]?.won);
}

/** What the earlier levels of this pack know about the player. */
export function carryFor(scenario, scenarios, progress) {
  if (!scenario.level) return [];
  return scenarios.filter(s => s.pack === scenario.pack && s.level < scenario.level)
    .map(s => progress[s.id]?.carry).filter(Boolean);
}

/* How the last calls went, for the skill card on the home screen. */
const SKILLS = "scopecreep.skills", REMEMBER = 30;

function readCalls() {
  try { const calls = JSON.parse(localStorage.getItem(SKILLS) || "[]"); return Array.isArray(calls) ? calls : []; } catch { return []; }
}

/**
 * How directly the player spoke on one call, 0 to 100, or null if the call does not say. Where the server saw them name
 * a number, it is how many words they spent before doing so (20 or fewer is 100, 110 or more is 0). Otherwise it is how
 * long their turns were (18 words a turn or fewer is 100, 60 or more is 0).
 */
export function directness(result) {
  const scale = (n, best, worst) => Math.round(100 * Math.max(0, Math.min(1, (worst - n) / (worst - best))));
  if (result.ask?.words) return scale(result.ask.words, 20, 110);
  if (result.words && result.turns) return scale(result.words / result.turns, 18, 60);
  return null;
}

/** Remember how one call ended. */
export function noteCall(scenario, result) {
  const calls = [...readCalls(), { id: scenario.id, kind: scenario.kind, won: Boolean(result.won), meter: result.meter || 0, turns: result.turns || 0, score: result.score || 0,
                                   direct: directness(result) }];
  try { localStorage.setItem(SKILLS, JSON.stringify(calls.slice(-REMEMBER))); } catch { /* a full or blocked store: the card just stays as it was */ }
}

/** How many calls are remembered, and five skills from 0 to 100. A skill is null until a call has tested it. */
export function skills() {
  const calls = readCalls();
  const share = list => (list.length ? Math.round(100 * list.filter(c => c.won).length / list.length) : null);
  const mean = list => (list.length ? Math.round(list.reduce((sum, n) => sum + n, 0) / list.length) : null);
  const wins = calls.filter(c => c.won);
  return {
    played: calls.length,
    bars: [
      ["Holds the line", share(calls.filter(c => c.kind === "number"))],
      ["Keeps them calm", mean(calls.filter(c => c.kind !== "refuse").map(c => Math.max(0, Math.min(100, c.meter))))],      // on a scam call a calm caller is a bad sign
      ["Gets the yes", share(calls.filter(c => c.kind === "persuade"))],
      ["Closes fast", mean(wins.map(c => Math.max(0, Math.min(100, (12 - c.turns) / 9 * 100))))],
      ["Gets to the point", mean(calls.map(c => c.direct).filter(n => typeof n === "number"))],
      ["Spots a scam", share(calls.filter(c => c.kind === "refuse"))],
    ],
  };
}

export function nextLevel(scenario, scenarios, progress) {
  if (!scenario.level) return null;
  const next = scenarios.find(s => s.pack === scenario.pack && s.level === scenario.level + 1);
  return next && unlocked(next, scenarios, progress) ? next : null;
}

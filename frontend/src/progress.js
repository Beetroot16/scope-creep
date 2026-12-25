// Best scores and what happened on earlier calls, kept in this browser.
const KEY = "scopecreep";

export function readProgress() {
  try { return JSON.parse(localStorage.getItem(KEY) || "{}"); } catch { return {}; }
}

export function writeProgress(progress) {
  localStorage.setItem(KEY, JSON.stringify(progress));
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

/** Remember how one call ended. */
export function noteCall(scenario, result) {
  const calls = [...readCalls(), { id: scenario.id, kind: scenario.kind, won: Boolean(result.won), meter: result.meter || 0, turns: result.turns || 0, score: result.score || 0 }];
  try { localStorage.setItem(SKILLS, JSON.stringify(calls.slice(-REMEMBER))); } catch { /* a full or blocked store: the card just stays as it was */ }
}

/** How many calls are remembered, and four skills from 0 to 100. A skill is null until a call has tested it. */
export function skills() {
  const calls = readCalls();
  const share = list => (list.length ? Math.round(100 * list.filter(c => c.won).length / list.length) : null);
  const mean = list => (list.length ? Math.round(list.reduce((sum, n) => sum + n, 0) / list.length) : null);
  const wins = calls.filter(c => c.won);
  return {
    played: calls.length,
    bars: [
      ["Holds the line", share(calls.filter(c => c.kind === "number"))],
      ["Keeps them calm", mean(calls.map(c => Math.max(0, Math.min(100, c.meter))))],
      ["Gets the yes", share(calls.filter(c => c.kind === "persuade"))],
      ["Closes fast", mean(wins.map(c => Math.max(0, Math.min(100, (12 - c.turns) / 9 * 100))))],
    ],
  };
}

export function nextLevel(scenario, scenarios, progress) {
  if (!scenario.level) return null;
  const next = scenarios.find(s => s.pack === scenario.pack && s.level === scenario.level + 1);
  return next && unlocked(next, scenarios, progress) ? next : null;
}

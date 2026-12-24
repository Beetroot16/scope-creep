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

export function nextLevel(scenario, scenarios, progress) {
  if (!scenario.level) return null;
  const next = scenarios.find(s => s.pack === scenario.pack && s.level === scenario.level + 1);
  return next && unlocked(next, scenarios, progress) ? next : null;
}

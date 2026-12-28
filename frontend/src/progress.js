// A pre-account, browser-wide entry has no provable owner. Never import it.
const key = owner => "scopecreep.v2." + owner;

export function readProgress(owner) {
  if (!owner) return {};
  try {
    const saved = JSON.parse(localStorage.getItem(key(owner)) || "{}");
    return saved && typeof saved === "object" && !Array.isArray(saved) ? saved : {};
  } catch { return {}; }
}

export function writeProgress(progress, owner) {
  if (!owner) return;
  try { localStorage.setItem(key(owner), JSON.stringify(progress)); } catch { /* Keep the in-memory result. */ }
}

export function countsForProgress(c) {
  return c.saved && c.score != null && !c.practice && c.verified !== false &&
    !["harm", "unverified", "startup_failed"].includes(c.reason);
}

/** Wins and high scores accumulate. Promises always come from a single, newest call. */
export function mergeCalls(progress, calls) {
  const merged = { ...progress };
  for (const c of calls) {
    if (!countsForProgress(c)) continue;
    const old = merged[c.scenario] || { best: 0, won: false, carry: "" };
    const at = Date.parse(c.started_at) || 0;
    const latest = at > (old.at || 0) || (at === (old.at || 0) && (c.id || "") >= (old.id || ""));
    merged[c.scenario] = {
      ...old, best: Math.max(old.best, c.score), won: old.won || Boolean(c.won),
      ...(latest ? { id: c.id, at, carry: c.carry || "" } : {}),
    };
  }
  return merged;
}

export function prerequisite(scenario, scenarios, progress) {
  if (!scenario.level) return null;
  return scenarios.find(s => s.pack === scenario.pack && s.level < scenario.level && !progress[s.id]?.won) || null;
}

export const unlocked = (scenario, scenarios, progress) => !prerequisite(scenario, scenarios, progress);

/* How the last calls went, for the skill card on the home screen. */
const REMEMBER = 30;

function readCalls(owner) {
  if (!owner) return [];
  try { const calls = JSON.parse(localStorage.getItem(key(owner) + ".skills") || "[]"); return Array.isArray(calls) ? calls : []; } catch { return []; }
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

function summary(id, kind, result) {
  return { id, kind, callId: result.id, at: Date.parse(result.started_at) || Date.now(), won: Boolean(result.won),
    meter: result.meter, turns: result.turns, direct: directness(result), recognised: result.skills?.recognised };
}

function storeSkills(owner, calls) {
  const recent = [...new Map(calls.map(c => [c.callId || c, c])).values()]
    .sort((a, b) => (a.at || 0) - (b.at || 0) || (a.callId || "").localeCompare(b.callId || "")).slice(-REMEMBER);
  try { localStorage.setItem(key(owner) + ".skills", JSON.stringify(recent)); } catch { /* Storage may be blocked. */ }
}

/** A just-finished local call can still be uploading. A matching server row wins. */
export function syncSkills(owner, rows) {
  if (!owner || !Array.isArray(rows)) return;
  const remote = rows.map(c => summary(c.scenario, c.kind, {
    ...c, ask: { words: c.ask_words }, skills: { recognised: c.recognised },
  }));
  // Legacy summaries lack call IDs. They cannot safely be joined to synced history.
  storeSkills(owner, [...readCalls(owner).filter(c => c.callId || !rows.length), ...remote]);
}

export function noteCall(scenario, result, owner) {
  if (!owner || result.practice || ["harm", "unverified", "startup_failed", "error"].includes(result.reason)) return;
  storeSkills(owner, [...readCalls(owner), summary(scenario.id, scenario.kind, result)]);
}

/** A skill is unknown until a call has tested it. */
export function skills(owner) {
  const calls = readCalls(owner);
  const share = (list, key = "won") => (list.length ? Math.round(100 * list.filter(c => c[key]).length / list.length) : null);
  const mean = list => (list.length ? Math.round(list.reduce((sum, n) => sum + n, 0) / list.length) : null);
  const wins = calls.filter(c => c.won);
  return {
    played: calls.length,
    bars: [
      ["Holds the line", share(calls.filter(c => c.kind === "number"))],
      ["Keeps them calm", mean(calls.filter(c => c.kind !== "refuse" && Number.isFinite(c.meter)).map(c => Math.max(0, Math.min(100, c.meter))))],      // on a scam call a calm caller is a bad sign
      ["Gets the yes", share(calls.filter(c => c.kind === "persuade"))],
      ["Closes fast", mean(wins.filter(c => c.turns > 0).map(c => Math.max(0, Math.min(100, (12 - c.turns) / 9 * 100))))],
      ["Gets to the point", mean(calls.map(c => c.direct).filter(n => typeof n === "number"))],
      ["Spots a scam", share(calls.filter(c => c.kind === "refuse" && typeof c.recognised === "boolean"), "recognised")],
    ],
  };
}

export function nextLevel(scenario, scenarios, progress) {
  if (!scenario.level) return null;
  const next = scenarios.find(s => s.pack === scenario.pack && s.level === scenario.level + 1);
  return next && unlocked(next, scenarios, progress) ? next : null;
}

const drills = {
  "Holds the line": [["guitar", "Offer to buy today in exchange for a discount."], ["pm", "Offer a smaller first delivery before agreeing to a date."]],
  "Keeps them calm": [["goa", "Acknowledge one worry before you offer a solution."], ["leave", "Start with how you’ll cover the release."]],
  "Gets the yes": [["goa", "Give a concrete safety plan and ask what still worries them."], ["anime", "Ask for one episode and offer a stopping point."]],
  "Closes fast": [["chai", "Make one counteroffer and close when you reach your target."]],
  "Gets to the point": [["salary", "Name your target salary in your first 20 words."], ["pm", "Name a realistic deadline in your first 20 words."]],
  "Spots a scam": [["kyc", "Name the pressure tactic, refuse the request and hang up."], ["arrest", "Challenge the caller’s identity and end the call."]],
};

export function trainingPlan(skill, scenarios, progress) {
  const known = skill.bars.filter(([, value]) => Number.isFinite(value)).sort((a,b) => a[1] - b[1]);
  for (const [label, value] of known) {
    const candidates = drills[label].map(([id, goal]) => ({ call: scenarios.find(s => s.id === id), goal }))
      .filter(({call}) => call && unlocked(call, scenarios, progress));
    const choice = candidates.find(({call}) => !progress[call.id]?.won) || candidates[0];
    if (choice) return { ...choice, label, value };
  }
  return null;
}

export function milestones(history) {
  const valid = history.filter(c => c.saved && c.verified && c.score != null &&
    !["harm","unverified","startup_failed","error"].includes(c.reason));
  const practice = valid.filter(c => c.practice);
  const wins = new Set(valid.filter(c => c.won && !c.practice && !c.scenario.startsWith("own-")).map(c => c.scenario));
  return { attempts: practice.length, wins: wins.size, badges: [
    practice.length && "Second try",
    practice.some(c => c.won) && "Practice win",
    wins.size >= 3 && "Three different wins",
    wins.size >= 10 && "Ten different wins",
  ].filter(Boolean) };
}

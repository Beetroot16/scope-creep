export const names = scenario => scenario.cast.map(c => c.name);

/** Everyone on the call in one line: "Papa & Mummy", "Reeva, Gunjan & Kuhu". */
export const together = scenario => names(scenario).join(", ").replace(/, (?=[^,]*$)/, " & ");

/** What a card says about a call that is not in Hinglish, or nothing. */
export const languageNote = scenario => (scenario.lang === "en-IN" ? "English only" : null);

/* Lower case, no accents or punctuation, so "cafe" finds "café" and "maam" finds "ma'am". */
const plain = text => String(text || "").normalize("NFD").replace(/[\u0300-\u036f'’]/g, "").toLowerCase().split(/[^\p{L}\p{N}]+/u).filter(Boolean);

/** The calls that match what the player typed. Every word must start some word of the call; matches in the title or a name come first. */
export function findCalls(scenarios, query) {
  const asked = plain(query);
  if (!asked.length) return [];
  const has = (words, word) => words.some(w => w.startsWith(word));
  return scenarios.map(s => {
    const top = plain([s.title, ...names(s)].join(" ")), rest = plain([s.pack, s.brief, s.goal, languageNote(s), ...s.cast.map(c => c.role)].join(" "));
    return { s, fits: asked.every(w => has(top, w) || has(rest, w)), first: asked.every(w => has(top, w)) };
  }).filter(r => r.fits).sort((a, b) => b.first - a.first).map(r => r.s);
}

export function amount(scenario, n) {
  if (n == null) return "";
  return scenario.unit === "rupees" ? "Rs " + Number(n).toLocaleString("en-IN") : `${n} ${scenario.unit}`;
}

export function clock(seconds) {
  return Math.floor(seconds / 60) + ":" + String(Math.floor(seconds % 60)).padStart(2, "0");
}

/** The meter's colour: green while they are calm, gold when they are not sure, red when they are close to hanging up. */
export function moodColour(meter) {
  return meter >= 62 ? "var(--mint)" : meter >= 38 ? "var(--gold)" : "var(--rani)";
}

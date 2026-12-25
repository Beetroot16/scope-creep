export const names = scenario => scenario.cast.map(c => c.name);

/** Everyone on the call in one line: "Papa & Mummy", "Reeva, Gunjan & Kuhu". */
export const together = scenario => names(scenario).join(", ").replace(/, (?=[^,]*$)/, " & ");

/** What a card says about a call that is not in Hinglish, or nothing. */
export const languageNote = scenario => (scenario.lang === "en-IN" ? "English only" : null);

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

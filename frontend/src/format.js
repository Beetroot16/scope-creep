export const names = scenario => scenario.cast.map(c => c.name);

export function amount(scenario, n) {
  if (n == null) return "";
  return scenario.unit === "rupees" ? "Rs " + Number(n).toLocaleString("en-IN") : `${n} ${scenario.unit}`;
}

export function clock(seconds) {
  return Math.floor(seconds / 60) + ":" + String(Math.floor(seconds % 60)).padStart(2, "0");
}

/** The call screen's colour is the meter: green when calm, gold in the middle, red at zero. */
export function moodColour(meter) {
  const stops = [[240, 44, 60], [255, 180, 0], [25, 197, 139]];
  const t = Math.max(0, Math.min(100, meter)) / 50, i = Math.min(1, Math.floor(t)), f = t - i;
  const c = stops[i].map((v, k) => Math.round(v + (stops[i + 1][k] - v) * f));
  return `rgb(${c.join(" ")})`;
}

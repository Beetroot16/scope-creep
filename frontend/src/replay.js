import { amount, clock } from "./format.js";

/** Practice recordings start with the cue for the retried turn. Earlier turns are text only. */
export function playingTurn(timings, time) {
  return (timings.findLast(mark => mark.at <= time) || timings[0]).turn;
}

export function change(scenario, row) {
  if (scenario.kind === "stall") return clock(row.elapsed || 0) + " active";
  if (scenario.kind === "refuse") return "";
  const value = n => scenario.kind === "number" ? amount(scenario, n) : n + "%";
  return row.offerBefore === row.offerAfter ? value(row.offerAfter) : value(row.offerBefore) + " → " + value(row.offerAfter);
}

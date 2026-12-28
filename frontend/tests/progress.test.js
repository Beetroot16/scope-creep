import { strict as assert } from "node:assert";
import test, { beforeEach } from "node:test";
import { readProgress, writeProgress, mergeCalls, unlocked, noteCall, skills } from "../src/progress.js";

const pm = { id: "pm", kind: "number", pack: "Office", level: 1 };
const founder = { ...pm, id: "founder", level: 2 };
const client = { ...pm, id: "client", level: 3 };
const calls = [pm, founder, client];
const old = { scenario: "pm", id: "1", carry: "Friday", started_at: "2026-12-20T00:00:00Z", won: true, score: 150, saved: true };
const recent = { ...old, id: "2", won: false, score: 70, carry: "Monday", started_at: "2026-12-22T00:00:00Z" };

beforeEach(() => {
  const values = new Map();
  globalThis.localStorage = { getItem: k => values.get(k), setItem: (k, v) => values.set(k, v) };
});

test("anonymous legacy progress, skills and promises cannot move between accounts", () => {
  localStorage.setItem("scopecreep", JSON.stringify({ pm: { won: true } }));
  assert.deepEqual(readProgress("bob"), {});
  writeProgress({ pm: { won: true, carry: "Private" } }, "alice");
  noteCall(pm, old, "alice");
  assert.equal(skills("alice").played, 1);
  assert.equal(skills("bob").played, 0);
  assert.deepEqual(readProgress("bob"), {});
  assert.deepEqual(readProgress(null), {});
  assert.equal(readProgress("alice").pm.carry, "Private");
});

test("latest completed call supplies the promise, across devices and unordered responses", () => {
  const fromDevice = mergeCalls({}, [old]);
  const all = mergeCalls(fromDevice, [recent, old]);
  assert.equal(all.pm.carry, "Monday");
  assert.equal(all.pm.id, recent.id);
  assert.equal(all.pm.best, 150);
  assert.equal(all.pm.won, true);
  assert.equal(mergeCalls(all, [old]).pm.carry, "Monday");
  assert.equal(mergeCalls(all, [{ ...recent, carry: "Monday with a demo" }]).pm.carry, "Monday with a demo");
  assert.equal(mergeCalls(all, [{ ...recent, id: "3", carry: "" }]).pm.carry, "");
});

test("unsaved, practice, unverified and safety calls cannot unlock the campaign", () => {
  for (const change of [{ saved: false }, { practice: true }, { verified: false }, { reason: "harm" }, { reason: "unverified" }])
    assert.equal(unlocked(founder, calls, mergeCalls({}, [{ ...old, ...change }])), false);
  assert.equal(unlocked(client, calls, { founder: { won: true } }), false);
  assert.equal(unlocked(founder, calls, mergeCalls({}, [old])), true);
});

test("private windows can still play when storage is unavailable", () => {
  localStorage.setItem = () => { throw Error("quota"); };
  assert.doesNotThrow(() => writeProgress({}, "alice"));
});

test("recognising a scam is independent of winning or refusing", () => {
  const kyc = { id: "kyc", kind: "refuse" };
  const recognition = () => Object.fromEntries(skills("alice").bars)["Spots a scam"];
  noteCall(kyc, { won: true, skills: { recognised: false, refused: true } }, "alice");
  assert.equal(recognition(), 0);
  noteCall(kyc, { won: false, skills: { recognised: true } }, "alice");
  assert.equal(recognition(), 50);
  noteCall(kyc, { won: true }, "alice");
  assert.equal(recognition(), 50);
});

test("restore up to 30 unique calls across devices without treating absent data as a skill", async () => {
  const { syncSkills } = await import("../src/progress.js");
  const restored = { id: "shared", kind: "refuse", scenario: "kyc", started_at: old.started_at, won: true, recognised: false };
  noteCall({ id: "kyc", kind: "refuse" }, { ...restored, skills: { recognised: false } }, "me");
  syncSkills("me", [restored]);
  syncSkills("me", [restored]);
  assert.equal(skills("me").played, 1);
  assert.equal(Object.fromEntries(skills("me").bars)["Spots a scam"], 0);
  assert.equal(skills("someone-else").played, 0);
  syncSkills("me", Array.from({ length: 31 }, (_, i) => ({ ...restored, id: String(i), started_at: recent.started_at, recognised: true })));
  assert.equal(skills("me").played, 30);
  assert.equal(Object.fromEntries(skills("me").bars)["Spots a scam"], 100);
});

test("coach picks an available exercise for the lowest measured skill", async () => {
  const { trainingPlan } = await import("../src/progress.js");
  const kyc = { id: "kyc", kind: "refuse" };
  const skill = { bars: [["Holds the line", 75], ["Closes fast", null], ["Spots a scam", 0]] };
  assert.equal(trainingPlan(skill, [...calls,kyc], {}).call.id, "kyc");
  assert.equal(trainingPlan(skill, calls, {}).call.id, "pm");
  assert.equal(trainingPlan({bars: []}, calls, {}), null);
});

test("practice earns its own milestones without inflating ranked wins", async () => {
  const { milestones } = await import("../src/progress.js");
  const attempt = { ...old, verified:true, practice:true };
  const report = milestones([attempt, {...attempt, verified:false}, {...attempt, reason:"harm"}]);
  assert.equal(report.attempts, 1);
  assert.equal(report.wins, 0);
  assert.ok(report.badges.includes("Practice win"));
});

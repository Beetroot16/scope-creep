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

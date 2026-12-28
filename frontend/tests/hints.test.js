import { strict as assert } from "node:assert";
import test from "node:test";
import { Hints } from "../src/hints.js";

test("a fast hint waits for its own lines and one on-screen acknowledgement", () => {
  const hints = new Hints();
  assert.equal(hints.begin(2), "");
  assert.equal(hints.receive(3, "Try asking what matters first"), "");
  assert.equal(hints.acknowledge(3), false);
  assert.equal(hints.begin(3), "Try asking what matters first");
  assert.equal(hints.acknowledge(3), true);
  assert.equal(hints.acknowledge(3), false);
  assert.equal(hints.begin(4), "");
  assert.equal(hints.receive(3, "Stale"), "");
});

test("a late hint cannot replace a different turn or leak across calls", () => {
  const hints = new Hints();
  hints.begin(7);
  assert.equal(hints.receive(7, "Try trading scope for time"), "Try trading scope for time");
  assert.equal(hints.receive(6, "Not yours"), "");
  assert.equal(hints.acknowledge(7), true);
  assert.equal(hints.receive(9, "Not yours either"), "");
  assert.equal(hints.begin(9), "");
  assert.equal(new Hints().begin(7), "");
});

test("a hint received during playback is available when listening begins", () => {
  const hints = new Hints();
  hints.begin(3);
  hints.receive(3, "Try naming a concrete milestone");
  assert.equal(hints.forTurn(3), "Try naming a concrete milestone");
  assert.equal(hints.forTurn(4), "");
  hints.begin(4);
  assert.equal(hints.forTurn(4), "");
});

test("a missed reply can show the same hint again without counting another display", () => {
  const hints = new Hints();
  hints.begin(2);
  const text = hints.receive(2, "Try naming a concrete milestone");
  assert.equal(hints.acknowledge(2), true);
  assert.equal(hints.receive(2, "A late replacement"), "");
  assert.equal(hints.forTurn(2), text);
  assert.equal(hints.acknowledge(2), false);
  assert.equal(hints.begin(3), "");
});

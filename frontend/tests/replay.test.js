import { strict as assert } from "node:assert";
import test from "node:test";
import { change, playingTurn } from "../src/replay.js";

test("the spoken exchange and the visible offer change at the same boundary", () => {
  const markers = [{ turn: 1, at: 2 }, { turn: 2, at: 9.23 }, { turn: 3, at: 17 }];
  assert.equal(playingTurn(markers, 0), 1);
  assert.equal(playingTurn(markers, 9.22), 1);
  assert.equal(playingTurn(markers, 9.23), 2);
  assert.equal(playingTurn(markers, 100), 3);
  assert.equal(playingTurn(markers.slice(1), 0), 2);
});

test("negotiations, persuasion and active time show their own units", () => {
  const row = { offerBefore: 20, offerAfter: 26, elapsed: 67.5 };
  assert.equal(change({ kind: "number", unit: "days" }, row), "20 days → 26 days");
  assert.equal(change({ kind: "persuade" }, row), "20% → 26%");
  assert.equal(change({ kind: "stall" }, row), "1:07 active");
  assert.equal(change({ kind: "refuse" }, row), "");
});

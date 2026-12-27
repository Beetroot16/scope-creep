import { strict as assert } from "node:assert";
import test from "node:test";

function audio() {
  const nodes = [];
  return {
    nodes, currentTime: 5, state: "running",
    createBuffer: (_, size, rate) => ({ getChannelData: () => new Float32Array(size), duration: size / rate }),
    createBufferSource() {
      const node = { connect() {}, disconnect() {}, start(t) { this.at = t; }, stop() { this.stopped = true; } };
      nodes.push(node);
      return node;
    },
  };
}

test("PCM starts on the first chunk and only acknowledges after the last source ends", async () => {
  const { Playback } = await import("../src/playback.js");
  const ctx = audio(), acks = [];
  const p = new Playback(ctx, {}, 24000, () => {});
  p.push(new Int16Array(2400).buffer, 0);
  assert.equal(ctx.nodes.length, 1);
  p.push(new Int16Array(4800).buffer, 1);
  assert.ok(Math.abs(ctx.nodes[1].at - ctx.nodes[0].at - .1) < .001);
  p.finish(ok => acks.push(ok));
  ctx.nodes[0].onended();
  assert.deepEqual(acks, []);
  ctx.nodes[1].onended();
  assert.deepEqual(acks, [true]);
});

test("interrupt stops every queued source immediately and ignores obsolete audio", async () => {
  const { Playback } = await import("../src/playback.js");
  const ctx = audio(), acks = [];
  const p = new Playback(ctx, {}, 24000, () => {});
  for (let i = 0; i < 4; i++) p.push(new Int16Array(2400).buffer, 0);
  p.finish(ok => acks.push(ok));
  p.stop();
  p.push(new Int16Array(2400).buffer, 0);
  assert.equal(ctx.nodes.length, 4);
  assert.ok(ctx.nodes.every(n => n.stopped));
  assert.deepEqual(acks, []);
});

test("an empty opening is never acknowledged", async () => {
  const { Playback } = await import("../src/playback.js");
  const results = [];
  new Playback(audio(), {}, 24000, () => {}).finish(ok => results.push(ok));
  assert.deepEqual(results, [false]);
});

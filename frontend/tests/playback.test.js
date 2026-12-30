import { strict as assert } from "node:assert";
import test from "node:test";

function audio() {
  const nodes = [], events = new EventTarget();
  return {
    nodes, currentTime: 5, state: "running", resumed: 0,
    addEventListener: (...a) => events.addEventListener(...a), removeEventListener: (...a) => events.removeEventListener(...a),
    turn(state) { this.state = state; events.dispatchEvent(new Event("statechange")); },
    resume() { this.resumed++; return Promise.resolve(); },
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

/** One line of 0.1 s that the server has finished sending, with the clock under our control. */
async function opening(t, state = "running") {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const { Playback } = await import("../src/playback.js");
  const ctx = audio(), acks = [];
  ctx.state = state;
  const p = new Playback(ctx, {}, 24000, () => {});
  p.push(new Int16Array(2400).buffer, 0);
  p.finish(ok => acks.push(ok));
  return { ctx, acks, p };
}

for (const pause of ["suspended", "interrupted"]) test(`audio ${pause} for 4 seconds is acknowledged once it has been heard`, async t => {
  const { ctx, acks } = await opening(t);
  ctx.turn(pause);
  t.mock.timers.tick(4000);
  assert.deepEqual(acks, []);
  ctx.turn("running");
  t.mock.timers.tick(2000);      // the whole wait starts again
  assert.deepEqual(acks, []);
  ctx.nodes[0].onended();
  assert.deepEqual(acks, [true]);
  t.mock.timers.tick(60000);
  assert.deepEqual(acks, [true]);
});

test("audio that stays paused is neither acknowledged nor failed", async t => {
  const { ctx, acks, p } = await opening(t, "suspended");
  t.mock.timers.tick(120000);
  assert.deepEqual(acks, []);
  p.stop();
  ctx.turn("running");
  t.mock.timers.tick(120000);
  assert.deepEqual(acks, []);
});

test("a clock that says running but stands still fails, also after a pause", async t => {
  const { ctx, acks } = await opening(t);
  ctx.turn("suspended");
  t.mock.timers.tick(4000);
  ctx.turn("running");
  t.mock.timers.tick(2700);
  assert.deepEqual(acks, [false]);
});

test("a line that ends just as the sound pauses is acknowledged when it runs again", async t => {
  const { ctx, acks } = await opening(t);
  ctx.state = "suspended";
  ctx.nodes[0].onended();
  assert.deepEqual(acks, []);
  ctx.turn("running");
  assert.deepEqual(acks, [true]);
});

test("a pause is reported at once, and asks for a tap only if it lasts", async t => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const { watchSound } = await import("../src/sound.js");
  const ctx = audio(), heard = [];
  const stop = watchSound(ctx, { onChange: r => heard.push(r), onStuck: s => heard.push(s ? "tap" : "fine"), patience: () => 600 });
  assert.deepEqual(heard.splice(0), ["fine", true]);
  ctx.turn("interrupted");
  assert.equal(ctx.resumed, 1);
  assert.deepEqual(heard.splice(0), [false]);
  t.mock.timers.tick(500);
  ctx.turn("running");
  t.mock.timers.tick(600);
  assert.deepEqual(heard.splice(0), ["fine", true]);
  ctx.turn("suspended");
  t.mock.timers.tick(600);
  assert.deepEqual(heard.splice(0), [false, "tap"]);
  stop();
  ctx.turn("running");
  assert.deepEqual(heard, []);
});

/** Schedule raw PCM on the audio clock. Captions follow speaker boundaries, even when the network gets ahead. */
export class Playback {
  constructor(context, destination, rate, onLine) {
    this.context = context;
    this.destination = destination;
    this.rate = rate;
    this.onLine = onLine;
    this.sources = new Set();
    this.timers = [];
    this.next = 0;
    this.expect = this.expect.bind(this);
  }

  push(bytes, line) {
    if (this.stopped || this.done || !bytes.byteLength) return;
    const ctx = this.context;
    const samples = new Int16Array(bytes);
    const buffer = ctx.createBuffer(1, samples.length, this.rate);
    const channel = buffer.getChannelData(0);
    for (let i = 0; i < samples.length; i++) channel[i] = samples[i] / 32768;
    const node = ctx.createBufferSource();
    node.buffer = buffer;
    node.connect(this.destination);
    const start = Math.max(ctx.currentTime + .025, this.next);
    if (line !== this.line) {
      this.line = line;
      const delay = Math.max(0, (start - ctx.currentTime) * 1000);
      this.timers.push(setTimeout(() => { if (!this.stopped) this.onLine(line); }, delay));
    }
    this.next = start + buffer.duration;
    this.sources.add(node);
    node.onended = () => {
      this.sources.delete(node);
      node.disconnect();
      if (!this.sources.size && this.done) this.expect();
    };
    node.start(start);
  }

  finish(done) {
    if (this.stopped || this.done) return;
    this.done = done;
    if (!this.next) return this.complete(false);
    this.context.addEventListener("statechange", this.expect);
    this.expect();
  }

  /** Give up when the rest should have been heard by now. A paused context (suspended, or interrupted on iOS) gets the time again once it runs. */
  expect() {
    clearTimeout(this.deadline);
    if (this.context.state !== "running") return;
    if (!this.sources.size) return this.complete(true);
    this.deadline = setTimeout(() => this.complete(false), Math.max(0, this.next - this.context.currentTime) * 1000 + 2500);
  }

  complete(ok) {
    const done = this.done;
    this.stop();
    done?.(ok);
  }

  stop() {
    this.stopped = true;
    this.done = null;
    this.context.removeEventListener("statechange", this.expect);
    clearTimeout(this.deadline);
    for (const timer of this.timers) clearTimeout(timer);
    for (const source of this.sources) {
      source.onended = null;
      try { source.stop(); } catch { /* already ended */ }
      source.disconnect();
    }
    this.sources.clear();
  }
}

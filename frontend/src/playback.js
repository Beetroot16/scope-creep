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
      if (!this.sources.size && this.done) this.complete(true);
    };
    node.start(start);
  }

  finish(done) {
    if (this.stopped || this.done) return;
    this.done = done;
    if (!this.sources.size) return this.complete(Boolean(this.next));
    // Suspended/interrupted contexts must never confirm inaudible opening audio.
    this.timers.push(setTimeout(() => this.complete(false), Math.max(0, this.next - this.context.currentTime) * 1000 + 2500));
  }

  complete(ok) {
    const done = this.done;
    this.stop();
    done?.(ok && this.context.state === "running");
  }

  stop() {
    this.stopped = true;
    this.done = null;
    for (const timer of this.timers) clearTimeout(timer);
    for (const source of this.sources) {
      source.onended = null;
      try { source.stop(); } catch { /* already ended */ }
      source.disconnect();
    }
    this.sources.clear();
  }
}

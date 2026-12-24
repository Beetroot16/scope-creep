// Turns microphone audio into 30 ms frames of 16 kHz, 16-bit mono for the game server.
registerProcessor("mic", class extends AudioWorkletProcessor {
  constructor() { super(); this.out = new Int16Array(480); this.n = 0; this.sum = 0; this.count = 0; this.phase = 0; }
  process(inputs) {
    const input = inputs[0][0];
    if (!input) return true;
    for (const s of input) {
      this.sum += s; this.count++; this.phase += 16000 / sampleRate;
      if (this.phase >= 1) {
        this.phase -= 1;
        this.out[this.n++] = Math.max(-1, Math.min(1, this.sum / this.count)) * 32767;
        this.sum = 0; this.count = 0;
        if (this.n === 480) { this.port.postMessage(this.out.slice().buffer); this.n = 0; }
      }
    }
    return true;
  }
});

// Small sounds, made in code. Nothing plays during a call except the caller's voice, so the microphone never hears us.
const KEY = "scopecreep.sound";
let context = null;
let on = true;
try { on = localStorage.getItem(KEY) !== "off"; } catch { /* private window */ }

export const soundOn = () => on;
export function setSound(value) {
  on = value;
  try { localStorage.setItem(KEY, value ? "on" : "off"); } catch { /* private window */ }
}

function audio() {
  if (!on) return null;
  try {
    context ||= new AudioContext();
    if (context.state === "suspended") context.resume();
    return context;
  } catch { return null; }
}

function note(ctx, out, freq, at, length, { type = "sine", peak = 0.09, slide = 0 } = {}) {
  const osc = ctx.createOscillator(), gain = ctx.createGain(), t = ctx.currentTime + at;
  osc.type = type;
  osc.frequency.setValueAtTime(freq, t);
  if (slide) osc.frequency.exponentialRampToValueAtTime(freq * slide, t + length);
  gain.gain.setValueAtTime(0.0001, t);
  gain.gain.exponentialRampToValueAtTime(peak, t + 0.012);
  gain.gain.exponentialRampToValueAtTime(0.0001, t + length);
  osc.connect(gain).connect(out);
  osc.start(t);
  osc.stop(t + length + 0.02);
}

/** Where sound goes, for anything else on the page that makes some (the guided tour's voices). Null when sound is off. */
export const speaker = audio;

const play = notes => { const ctx = audio(); if (ctx) notes.forEach(n => note(ctx, ctx.destination, ...n)); };

export const sfx = {
  tap: () => play([[520, 0, 0.07, { type: "triangle", peak: 0.05, slide: 1.5 }]]),
  pickup: () => play([[440, 0, 0.09, { type: "triangle" }], [660, 0.08, 0.14, { type: "triangle" }]]),
  hangup: () => play([[420, 0, 0.12, { type: "triangle" }], [280, 0.11, 0.2, { type: "triangle" }]]),
  win: () => play([[523, 0, 0.14], [659, 0.12, 0.14], [784, 0.24, 0.14], [1047, 0.36, 0.42, { peak: 0.11 }]].map(([f, at, len, o]) => [f, at, len, { type: "triangle", ...o }])),
  lose: () => play([[392, 0, 0.22, { type: "sawtooth", peak: 0.045 }], [330, 0.2, 0.22, { type: "sawtooth", peak: 0.045 }], [247, 0.4, 0.5, { type: "sawtooth", peak: 0.045, slide: 0.8 }]]),

  /** An old telephone: tring tring, pause, tring tring. Returns a function that stops it. */
  ring() {
    const ctx = audio();
    if (!ctx) return () => {};
    const out = ctx.createGain();
    out.gain.value = 0.5;
    out.connect(ctx.destination);
    const burst = at => {
      for (let i = 0; i < 9; i++) {           // a bell is two tones, struck fast
        note(ctx, out, 1320, at + i * 0.045, 0.05, { type: "triangle", peak: 0.07 });
        note(ctx, out, 1760, at + i * 0.045 + 0.022, 0.04, { type: "sine", peak: 0.04 });
      }
    };
    const tring = () => { burst(0); burst(0.55); };
    tring();
    const timer = setInterval(tring, 2600);
    return () => {
      clearInterval(timer);
      out.gain.setTargetAtTime(0, ctx.currentTime, 0.03);
      setTimeout(() => out.disconnect(), 400);
    };
  },
};

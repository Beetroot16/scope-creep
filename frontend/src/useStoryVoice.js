import { useEffect, useRef, useState } from "react";
import LENGTHS from "./tour-clips.json";
import { setSound, soundOn, speaker } from "./sounds.js";

const lines = [
  ["goal", "caller", "open"],
  ["turn", "bad", "hold", "drops"],
  ["do", "good", "deal", "falls"],
  ["coach"],
  ["pick"],
];

// Only remember chapters that actually produced audio. Skipping a chapter
// or reading with sound off leaves it available for the first listen.
const heard = new Set();
const heardKey = step => "scopecreep.papa.v1." + lines[step][0];
function hasPlayed(step) {
  if (heard.has(step)) return true;
  try { return localStorage.getItem(heardKey(step)) === "1"; } catch { return false; }
}

// A wheel gesture alone doesn't always give the page permission to play audio.
// Resume the game's context on the first eligible interaction and reuse it
// across chapters. Never ask for the microphone on this page.
export function useStoryVoice(step) {
  const [enabled, setEnabled] = useState(soundOn);
  const [ready, setReady] = useState(false);
  const [cue, setCue] = useState(null);
  const [replay, setReplay] = useState(0);
  const [canReplay, setCanReplay] = useState(false);
  const manual = useRef(false);
  const clip = cue?.step === step ? cue.name : "";
  const [failed, setFailed] = useState(false);
  const buffers = useRef(new Map());

  useEffect(() => {
    if (!enabled) return;
    const context = speaker();
    if (!context) { setFailed(true); return; }
    const sync = () => setReady(context.state === "running" && !document.hidden);
    function unlock() {
      if (context.state === "suspended") context.resume().catch(() => {});
      sync();
    }
    const gestures = ["pointerdown", "touchend", "keydown"];
    gestures.forEach(name => window.addEventListener(name, unlock, { passive: true }));
    context.addEventListener("statechange", sync);
    document.addEventListener("visibilitychange", sync);
    sync();
    return () => {
      gestures.forEach(name => window.removeEventListener(name, unlock));
      context.removeEventListener("statechange", sync);
      document.removeEventListener("visibilitychange", sync);
    };
  }, [enabled]);

  // Captions and reactions run on their own clock. Muting or unlocking
  // audio partway through a line never skips or restarts the explanation.
  useEffect(() => {
    setCue(null);
    setFailed(false);
    const sequence = lines[step];
    const requested = manual.current;
    manual.current = false;
    const silent = !!sequence && !requested && hasPlayed(step);
    setCanReplay(silent);
    if (!sequence) return;
    let timer;
    function show(index) {
      const name = sequence[index];
      if (!name) {
        setCue(null);
        setCanReplay(true);
        return;
      }
      setCue({ name, step, silent, start: performance.now() });
      timer = setTimeout(() => show(index + 1), LENGTHS[name] * 1000 + (name === "caller" ? 850 : 170));
    }
    timer = setTimeout(() => show(0), requested ? 0 : 80);
    return () => clearTimeout(timer);
  }, [step, replay]);

  useEffect(() => {
    if (!enabled || !ready || !clip || cue.silent) return;
    const context = speaker();
    if (!context) return;
    const cache = buffers.current;
    for (const name of lines[step]) {
      if (cache.has(name)) continue;
      const url = import.meta.env.BASE_URL + "tour/" + name + ".mp3";
      cache.set(name, fetch(url).then(r => {
        if (!r.ok) throw new Error("Missing voice");
        return r.arrayBuffer();
      }).then(bytes => context.decodeAudioData(bytes)).catch(() => {
        cache.delete(name);
        return null;
      }));
    }
    let cancelled = false, source;
    const level = context.createGain();
    cache.get(clip).then(buffer => {
      if (cancelled) return;
      if (!buffer) { setFailed(true); return; }
      const offset = (performance.now() - cue.start) / 1000;
      if (offset >= buffer.duration) return;
      source = context.createBufferSource();
      source.buffer = buffer;
      source.connect(level).connect(context.destination);
      source.start(0, offset < .1 ? 0 : offset);
      if (!heard.has(step)) {
        heard.add(step);
        try { localStorage.setItem(heardKey(step), "1"); } catch { /* In-memory fallback. */ }
      }
    });
    return () => {
      cancelled = true;
      if (!source) return;
      level.gain.linearRampToValueAtTime(0, context.currentTime + .04);
      source.stop(context.currentTime + .05);
    };
  }, [step, clip, cue, enabled, ready]);

  function toggle() {
    const next = !enabled || !ready;
    setSound(next);
    setEnabled(next);
    if (next) speaker();
  }

  function playAgain() {
    manual.current = true;
    setSound(true);
    setEnabled(true);
    speaker();
    setReplay(n => n + 1);
  }

  return { clip, toggle, enabled, ready, failed, playAgain, canReplay, speaking: !!clip && !cue.silent && ready && enabled };
}

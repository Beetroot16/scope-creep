import { useEffect, useRef, useState } from "react";
import LENGTHS from "./tour-clips.json";
import { setSound, soundOn, speaker } from "./sounds.js";

// Scenes that have been spoken. Scrolling back to one shows its captions again without repeating the audio.
const heard = new Set();

// A wheel gesture alone doesn't always give the page permission to play audio.
// Resume the game's context on the first eligible interaction and reuse it
// across scenes. Never ask for the microphone on this page.
// `scene` names what is playing and `sequence` lists its recordings. A new name starts from the first one.
export function useStoryVoice(scene, sequence) {
  const lines = useRef(sequence);
  lines.current = sequence;
  const [enabled, setEnabled] = useState(soundOn);
  const [ready, setReady] = useState(false);
  const [cue, setCue] = useState(null);
  const [replay, setReplay] = useState(0);
  const [canReplay, setCanReplay] = useState(false);
  const manual = useRef(false);
  const clip = cue?.scene === scene ? cue.name : "";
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
    const sequence = scene && lines.current?.length ? lines.current : null;
    const requested = manual.current;
    manual.current = false;
    const silent = !!sequence && !requested && heard.has(scene);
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
      setCue({ name, scene, silent, start: performance.now() });
      timer = setTimeout(() => show(index + 1), LENGTHS[name] * 1000 + (name === "caller" ? 850 : 170));
    }
    timer = setTimeout(() => show(0), requested ? 0 : 80);
    return () => clearTimeout(timer);
  }, [scene, replay]);

  useEffect(() => {
    if (!enabled || !ready || !clip || cue.silent) return;
    const context = speaker();
    if (!context) return;
    const cache = buffers.current;
    for (const name of lines.current) {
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
      heard.add(scene);
    });
    return () => {
      cancelled = true;
      if (!source) return;
      level.gain.linearRampToValueAtTime(0, context.currentTime + .04);
      source.stop(context.currentTime + .05);
    };
  }, [scene, clip, cue, enabled, ready]);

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

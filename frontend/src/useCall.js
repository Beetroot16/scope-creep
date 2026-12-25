import { useCallback, useEffect, useRef, useState } from "react";
import { openCallSocket } from "./api.js";
import { token } from "./auth.js";

// phase: connecting, talking (the caller), listening (your turn), thinking, missed (your turn again)
const QUIET = { phase: "", status: "", speaker: "", who: "", caption: "", heard: "", game: null, seconds: 0 };

/**
 * One voice call with the game server.
 *
 * The server sends a "lines" message, then one WAV per line. We play them in order,
 * tell the server when we are done ("played"), and only then send microphone audio again.
 *
 * How loud the caller and the player are changes every frame, so it does not go through React:
 * attach `stage` to an element and it gets --v (the caller's voice) and --l (the player's), both 0 to 1.
 *
 * onResult also gets the call's turns: [{ said, before, after, reply }], the meter before and after each thing the player said.
 */
export function useCall({ onResult, onCoach, onDropped, onLeft }) {
  const [view, setView] = useState(QUIET);
  const call = useRef(null);            // everything that belongs to the call in progress
  const stage = useRef(null);
  const handlers = useRef({});
  handlers.current = { onResult, onCoach, onDropped, onLeft };

  const stop = useCallback(() => {
    const c = call.current;
    if (!c) return;
    call.current = null;
    c.live = false;
    clearInterval(c.ticker);
    cancelAnimationFrame(c.frame);
    c.socket?.close();
    c.stream?.getTracks().forEach(track => track.stop());
    c.context?.close();
  }, []);

  useEffect(() => stop, [stop]);

  const start = useCallback(async (scenario, carry) => {
    stop();
    const c = { live: true, speaking: true, finished: false, pending: [], chain: Promise.resolve(), began: 0, loud: 0,
                turns: [], said: null, meter: scenario.meter_start,       // turns: what the player said and what it did to the meter
                kind: scenario.kind, leaving: false, source: null };      // leaving: the player cut a scam call and is waiting for the result
    call.current = c;
    const patch = change => { if (c.live || c.finished) setView(v => ({ ...v, ...change })); };
    setView({ ...QUIET, phase: "connecting", status: "Connecting", speaker: scenario.cast[0].name, who: scenario.cast[0].id,
              game: { meter: scenario.meter_start, offer: scenario.open ?? null } });

    const drop = message => {
      if (!c.live) return;
      const finished = c.finished, leaving = c.leaving;
      stop();
      if (finished) return;
      if (leaving) handlers.current.onLeft?.();      // they hung up, and there was nothing to score
      else handlers.current.onDropped(message);
    };

    try {
      c.context = new AudioContext();
      c.context.resume();
      c.stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
      await c.context.audioWorklet.addModule("/mic-worklet.js");
    } catch {
      return drop("The game needs your microphone. Allow it for this page, then pick up again.");
    }
    if (!c.live) return;

    // The caller's mouth and the microphone bars follow the sound itself.
    const voice = c.context.createAnalyser();
    voice.fftSize = 512;
    voice.connect(c.context.destination);
    const wave = new Uint8Array(voice.fftSize);
    let v = 0, l = 0;
    const levels = () => {
      if (!c.live) return;
      voice.getByteTimeDomainData(wave);
      let sum = 0;
      for (const sample of wave) sum += (sample - 128) * (sample - 128);
      const now = Math.min(1, Math.sqrt(sum / wave.length) / 128 * 4.5);
      v += (now - v) * (now > v ? 0.6 : 0.22);
      l += ((c.speaking ? 0 : c.loud) - l) * 0.35;
      stage.current?.style.setProperty("--v", v.toFixed(3));
      stage.current?.style.setProperty("--l", l.toFixed(3));
      c.frame = requestAnimationFrame(levels);
    };
    levels();

    const playLine = async (line, bytes) => {
      if (!c.live || c.leaving) return;
      patch({ phase: "talking", speaker: line.name, who: line.who || "", caption: line.text, status: "Talking" });
      try {
        const source = c.context.createBufferSource();
        source.buffer = await c.context.decodeAudioData(bytes);
        source.connect(voice);
        c.source = source;
        await new Promise(done => { source.onended = done; source.start(); });
        c.source = null;
      } catch (error) { console.error(error); }
    };

    const mic = new AudioWorkletNode(c.context, "mic");
    c.context.createMediaStreamSource(c.stream).connect(mic);
    const socket = c.socket = openCallSocket();
    let why = "The call dropped. Pick up again.";
    socket.onopen = async () => {
      const proof = await token().catch(() => null);
      if (socket.readyState === 1) socket.send(JSON.stringify({ scenario: scenario.id, carry, token: proof, page: __CODE__ }));
    };
    socket.onmessage = ({ data }) => {
      if (typeof data !== "string") {             // the audio for the next waiting line
        const line = c.pending.shift(), last = c.pending.length === 0;
        c.chain = c.chain.then(() => playLine(line, data)).then(() => {
          if (last && c.live && !c.finished && !c.leaving) {
            c.speaking = false;
            patch({ phase: "listening", status: "Your turn. Speak." });
            socket.send("played");
          }
        });
        return;
      }
      const m = JSON.parse(data);
      if (m.t === "start") {
        c.began = Date.now();
        c.ticker = setInterval(() => patch({ seconds: (Date.now() - c.began) / 1000 }), 250);
      }
      if (m.t === "lines") {
        const meter = m.game?.meter;
        if (c.said !== null && typeof meter === "number") c.turns.push({ said: c.said, before: c.meter, after: meter, reply: m.lines[0]?.text || "", from: m.lines[0]?.name || "" });
        if (typeof meter === "number") c.meter = meter;
        c.said = null;
        c.speaking = true; c.pending.push(...m.lines); c.chain = c.chain.then(() => patch({ game: m.game }));
      }
      if (m.t === "heard") { c.said = m.text; patch({ phase: "thinking", heard: m.text, status: "Thinking" }); }
      if (m.t === "again") patch({ phase: "missed", status: "Missed that. Say it again." });
      if (m.t === "result") {
        c.speaking = true;
        clearInterval(c.ticker);
        c.chain = c.chain.then(() => { c.finished = true; handlers.current.onResult(m.result, c.turns); });
      }
      if (m.t === "debrief") c.chain = c.chain.then(() => handlers.current.onCoach(m.debrief));
      if (m.t === "end" && m.why) why = m.why;
    };
    socket.onclose = () => c.chain.then(() => drop(why));
    mic.port.onmessage = ({ data }) => {
      if (c.speaking || !c.live || socket.readyState !== 1) return;
      socket.send(data);
      let peak = 0;
      for (const sample of new Int16Array(data)) peak = Math.max(peak, Math.abs(sample));
      c.loud = Math.min(1, peak / 12000);
    };
  }, [stop]);

  /**
   * Cut the call. On a scam call the player has answered, hanging up is the right move and is scored: the server is
   * told, the result arrives as usual, and this returns true. Otherwise the call just ends and this returns false.
   */
  const hangUp = useCallback(() => {
    const c = call.current;
    if (c?.kind === "refuse" && c.turns.length && !c.finished && c.socket?.readyState === 1) {
      if (c.leaving) return true;
      c.leaving = c.speaking = true;
      c.pending.length = 0;
      try { c.source?.stop(); } catch { /* it had already ended */ }
      c.socket.send("hangup");
      setView(v => ({ ...v, phase: "leaving", status: "Hanging up", heard: "" }));
      setTimeout(() => { if (call.current === c && !c.finished) { stop(); handlers.current.onLeft?.(); } }, 9000);     // no result came
      return true;
    }
    stop();
    return false;
  }, [stop]);

  return { ...view, stage, start, hangUp };
}

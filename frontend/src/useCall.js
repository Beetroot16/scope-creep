import { useCallback, useEffect, useRef, useState } from "react";
import { openCallSocket } from "./api.js";
import { token } from "./auth.js";

// phase, before the call: "" (not asked for yet), asking (the browser is asking for the microphone), briefing (ready, and
// held until begin()), blocked (no microphone: `problem` says why). Then: connecting, talking (the caller),
// listening (your turn), thinking, missed (your turn again).
const QUIET = { phase: "", status: "", speaker: "", who: "", caption: "", heard: "", problem: "", game: null, seconds: 0 };
/** A call that has not begun: who is calling, and the meter and the number it opens with. */
const quiet = scenario => ({ ...QUIET, speaker: scenario.cast[0].name, who: scenario.cast[0].id, game: { meter: scenario.meter_start, offer: scenario.open ?? null } });
const noMicrophone = error => (["NotFoundError", "OverconstrainedError"].includes(error?.name)
  ? "No microphone was found. Plug one in or switch it on, then try again."
  : "The game needs your microphone. Allow it for this page (the lock or the microphone in the address bar), then try again.");

/**
 * One voice call with the game server.
 *
 * The server sends a "lines" message, then one audio file per line. We play them in order,
 * tell the server when we are done ("played", and how many ms the player had waited for the reply),
 * and only then send microphone audio again.
 *
 * A call can be started in two steps, so that one tap is enough: start(scenario, carry, { hold: true }) asks for the
 * microphone and the sound at once, inside the tap, and then waits. Nothing is sent and no connection is opened, so
 * the server has not started a call and no token is used, until begin(). Leaving before that costs nothing.
 *
 * Phones pause a page's sound for a message or a switched app, and the microphone can stop without a word. Either one
 * used to leave the call hanging, so playing has a time limit and a microphone that goes quiet is opened again.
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
    c.open?.();      // held before it began: let it see that it is over
    clearInterval(c.ticker);
    cancelAnimationFrame(c.frame);
    clearInterval(c.watch);
    document.removeEventListener("visibilitychange", c.wake);
    c.socket?.close();
    c.stream?.getTracks().forEach(track => track.stop());
    if (c.context && c.context.state !== "closed") c.context.close().catch(() => {});
  }, []);

  useEffect(() => stop, [stop]);

  /** Show a call that is not being started yet: the screen is ready, and start() waits for the player. */
  const ready = useCallback(scenario => { stop(); setView(quiet(scenario)); }, [stop]);

  /** Let a held call begin. False if no call is waiting, so the caller of this can start one instead. */
  const begin = useCallback(() => {
    const c = call.current;
    if (!c || c.socket) return false;
    c.go = true;          // still asking for the microphone: it begins as soon as that is done
    c.open?.();
    return true;
  }, []);

  const start = useCallback(async (scenario, carry, { hold = false } = {}) => {
    stop();
    const c = { live: true, speaking: true, finished: false, pending: [], chain: Promise.resolve(), began: 0, loud: 0,
                turns: [], said: null, meter: scenario.meter_start,       // turns: what the player said and what it did to the meter
                kind: scenario.kind, leaving: false, source: null, go: !hold, open: null,
                spokeAt: 0, waited: null, frameAt: 0, mutedAt: performance.now(), retryAt: 0, reopening: false };      // when the player was last loud, how long the reply took, when the microphone last sent      // leaving: the player cut a scam call and is waiting for the result
    call.current = c;
    const patch = change => { if (c.live || c.finished) setView(v => ({ ...v, ...change })); };
    setView({ ...quiet(scenario), phase: "asking", status: "Microphone" });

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
    } catch (error) {
      // No microphone. The player stays on the call's own screen, which says why and offers to try again.
      const live = c.live;      // false if they left, or started another call, while the browser was asking
      if (live) stop();
      c.stream?.getTracks().forEach(track => track.stop());
      if (c.context && c.context.state !== "closed") c.context.close().catch(() => {});
      if (live) setView({ ...quiet(scenario), phase: "blocked", status: "No microphone", problem: noMicrophone(error) });
      return;
    }
    if (!c.live) {          // they left while the browser was asking: let go of what arrived afterwards
      c.stream.getTracks().forEach(track => track.stop());
      if (c.context.state !== "closed") c.context.close().catch(() => {});
      return;
    }
    if (!c.go) {
      patch({ phase: "briefing", status: "Incoming call" });
      await new Promise(open => { c.open = open; });
      if (!c.live) return;      // they left before it began: no connection was opened, and stop() let the microphone go
    }
    patch({ phase: "connecting", status: "Connecting" });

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
        if (c.context.state !== "running") await Promise.race([c.context.resume(), new Promise(done => setTimeout(done, 1500))]);
        if (c.spokeAt) { c.waited = Math.round(performance.now() - c.spokeAt); c.spokeAt = 0; }
        await new Promise(done => { source.onended = done; source.start(); setTimeout(done, source.buffer.duration * 1000 + 1500); });
        c.source = null;
      } catch (error) { console.error(error); }
    };

    const mic = new AudioWorkletNode(c.context, "mic");
    c.input = c.context.createMediaStreamSource(c.stream);
    c.input.connect(mic);
    c.wake = () => { if (!document.hidden) c.context.resume().catch(() => {}); };
    document.addEventListener("visibilitychange", c.wake);
    // The player's turn, and the microphone is gone. A dead one goes on sending perfect silence, so ask it, and do not only
    // wait for the sound to stop.
    c.watch = setInterval(async () => {
      const track = c.stream.getAudioTracks()[0], now = performance.now();
      if (!track?.muted) c.mutedAt = now;
      const gone = track?.readyState !== "live" || now - c.mutedAt > 2500 || now - c.frameAt > 2500;
      if (!c.live || c.speaking || c.reopening || document.hidden || !gone || now < c.retryAt) return;
      c.retryAt = now + 5000;
      c.reopening = true;
      try {
        c.context.resume().catch(() => {});
        const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
        if (!c.live) return stream.getTracks().forEach(track => track.stop());
        c.input.disconnect();
        c.stream.getTracks().forEach(track => track.stop());
        c.stream = stream;
        c.input = c.context.createMediaStreamSource(stream);
        c.input.connect(mic);
      } catch (error) { console.error(error); }
      c.frameAt = performance.now();
      c.reopening = false;
    }, 1000);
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
            c.frameAt = performance.now();
            patch({ phase: "listening", status: "Your turn. Speak." });
            if (socket.readyState === 1) socket.send(c.waited === null ? "played" : "played " + c.waited);
            c.waited = null;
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
      c.frameAt = performance.now();
      if (c.speaking || !c.live || socket.readyState !== 1) return;
      socket.send(data);
      let peak = 0;
      for (const sample of new Int16Array(data)) peak = Math.max(peak, Math.abs(sample));
      c.loud = Math.min(1, peak / 12000);
      if (peak > 2500) c.spokeAt = performance.now();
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

  return { ...view, stage, start, begin, ready, hangUp };
}

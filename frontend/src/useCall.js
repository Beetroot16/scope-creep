import { useCallback, useEffect, useRef, useState } from "react";
import { openCallSocket } from "./api.js";
import { token } from "./auth.js";

const QUIET = { status: "", speaker: "", caption: "", heard: "", game: null, seconds: 0, loud: 0 };

/**
 * One voice call with the game server.
 *
 * The server sends a "lines" message, then one WAV per line. We play them in order,
 * tell the server when we are done ("played"), and only then send microphone audio again.
 */
export function useCall({ onResult, onCoach, onDropped }) {
  const [view, setView] = useState(QUIET);
  const call = useRef(null);            // everything that belongs to the call in progress
  const handlers = useRef({});
  handlers.current = { onResult, onCoach, onDropped };

  const stop = useCallback(() => {
    const c = call.current;
    if (!c) return;
    call.current = null;
    c.live = false;
    clearInterval(c.ticker);
    c.socket?.close();
    c.stream?.getTracks().forEach(track => track.stop());
    c.context?.close();
  }, []);

  useEffect(() => stop, [stop]);

  const start = useCallback(async (scenario, carry) => {
    stop();
    const c = { live: true, speaking: true, finished: false, pending: [], chain: Promise.resolve(), began: 0 };
    call.current = c;
    const patch = change => { if (c.live || c.finished) setView(v => ({ ...v, ...change })); };
    setView({ ...QUIET, status: "Connecting", speaker: scenario.cast[0].name,
              game: { meter: scenario.meter_start, offer: scenario.open ?? null } });

    const drop = message => {
      if (!c.live) return;
      const finished = c.finished;
      stop();
      if (!finished) handlers.current.onDropped(message);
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

    const playLine = async (line, bytes) => {
      if (!c.live) return;
      patch({ speaker: line.name, caption: line.text, status: "Talking" });
      try {
        const source = c.context.createBufferSource();
        source.buffer = await c.context.decodeAudioData(bytes);
        source.connect(c.context.destination);
        await new Promise(done => { source.onended = done; source.start(); });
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
          if (last && c.live && !c.finished) {
            c.speaking = false;
            patch({ status: "Your turn. Speak." });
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
      if (m.t === "lines") { c.speaking = true; c.pending.push(...m.lines); c.chain = c.chain.then(() => patch({ game: m.game })); }
      if (m.t === "heard") patch({ heard: m.text, status: "Thinking" });
      if (m.t === "again") patch({ status: "Missed that. Say it again." });
      if (m.t === "result") {
        c.speaking = true;
        clearInterval(c.ticker);
        c.chain = c.chain.then(() => { c.finished = true; handlers.current.onResult(m.result); });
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
      patch({ loud: Math.min(1, peak / 12000) });
    };
  }, [stop]);

  return { ...view, start, hangUp: stop };
}

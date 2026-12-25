// Where the game server runs. Set VITE_BACKEND_URL when the frontend is hosted separately (Vercel).
const fallback = import.meta.env.DEV ? "http://127.0.0.1:8765" : window.location.origin;
export const BACKEND = (import.meta.env.VITE_BACKEND_URL || fallback).replace(/\/$/, "");

/** The list of calls, and whether the server records them. */
export async function loadCalls() {
  const response = await fetch(BACKEND + "/api/scenarios");
  if (!response.ok) throw new Error("The server answered " + response.status);
  return response.json();
}

export function openCallSocket() {
  const socket = new WebSocket(BACKEND.replace(/^http/, "ws") + "/call");
  socket.binaryType = "arraybuffer";
  return socket;
}

/**
 * Say it instead of typing it. Starts the microphone and returns { stop }: call stop() and it resolves to the words,
 * written down by the game server. It stops by itself after 28 seconds. onLevel hears how loud the voice is, 0 to 1.
 */
export async function listen(onLevel = () => {}) {
  const context = new AudioContext();
  let stream;
  try {
    context.resume();
    stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
    await context.audioWorklet.addModule("/mic-worklet.js");
  } catch {
    stream?.getTracks().forEach(track => track.stop());
    context.close();
    throw new Error("Allow the microphone for this page, then try again. Or type it.");
  }
  const socket = new WebSocket(BACKEND.replace(/^http/, "ws") + "/say");
  const mic = new AudioWorkletNode(context, "mic");
  const waiting = [];
  mic.port.onmessage = ({ data }) => {
    let peak = 0;
    for (const sample of new Int16Array(data)) peak = Math.max(peak, Math.abs(sample));
    onLevel(Math.min(1, peak / 12000));
    if (socket.readyState === WebSocket.OPEN) { while (waiting.length) socket.send(waiting.shift()); socket.send(data); }
    else if (socket.readyState === WebSocket.CONNECTING) waiting.push(data);
  };
  context.createMediaStreamSource(stream).connect(mic);

  let finished = false, timer;
  const quiet = () => {
    clearTimeout(timer);
    mic.port.onmessage = null;
    stream.getTracks().forEach(track => track.stop());
    context.close().catch(() => {});
  };
  const words = new Promise((resolve, reject) => {
    socket.onmessage = ({ data }) => {
      finished = true;
      const answer = JSON.parse(data);
      answer.text ? resolve(answer.text) : reject(new Error(answer.error || "Could not hear that. Type it instead."));
      socket.close();
    };
    socket.onerror = socket.onclose = () => {
      quiet();
      if (!finished) reject(new Error("The game server is not answering. Type it instead."));
    };
  });
  words.catch(() => {});
  const stop = () => {
    quiet();
    if (socket.readyState === WebSocket.OPEN) { while (waiting.length) socket.send(waiting.shift()); socket.send("done"); }
    else if (socket.readyState === WebSocket.CONNECTING) socket.onopen = () => { while (waiting.length) socket.send(waiting.shift()); socket.send("done"); };
    return words;
  };
  timer = setTimeout(stop, 28000);
  return { stop, words };
}

/**
 * Say a line out loud and hear whether you said it: the drill on the result screen. Works like listen(), with two
 * differences. The first message on the socket is {"target": the line}, sent before any audio. And `words` resolves
 * to { text, match }: what was heard, and how likely it is that it says the same thing as the target, from 0 to 1
 * (null when the server could not judge).
 */
export async function sayBack(target, onLevel = () => {}, lang) {
  const context = new AudioContext();
  let stream;
  try {
    context.resume();
    stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
    await context.audioWorklet.addModule("/mic-worklet.js");
  } catch {
    stream?.getTracks().forEach(track => track.stop());
    context.close();
    throw new Error("Allow the microphone for this page, then try again.");
  }
  const socket = new WebSocket(BACKEND.replace(/^http/, "ws") + "/say");
  const mic = new AudioWorkletNode(context, "mic");
  const waiting = [];
  let greeted = false, ending = false, finished = false, timer;
  const flush = () => { while (waiting.length) socket.send(waiting.shift()); };
  socket.onopen = () => {                       // the target goes first, then whatever was said while connecting
    socket.send(JSON.stringify(lang ? { target, lang } : { target }));
    greeted = true;
    flush();
    if (ending) socket.send("done");
  };
  mic.port.onmessage = ({ data }) => {
    let peak = 0;
    for (const sample of new Int16Array(data)) peak = Math.max(peak, Math.abs(sample));
    onLevel(Math.min(1, peak / 12000));
    if (greeted) { if (socket.readyState === WebSocket.OPEN) socket.send(data); }
    else if (socket.readyState === WebSocket.CONNECTING) waiting.push(data);
  };
  context.createMediaStreamSource(stream).connect(mic);

  const quiet = () => {
    clearTimeout(timer);
    mic.port.onmessage = null;
    stream.getTracks().forEach(track => track.stop());
    context.close().catch(() => {});
  };
  const words = new Promise((resolve, reject) => {
    socket.onmessage = ({ data }) => {
      finished = true;
      let answer = null;
      try { answer = JSON.parse(data); } catch { /* not an answer */ }
      if (answer?.text) resolve({ text: answer.text, match: typeof answer.match === "number" ? Math.max(0, Math.min(1, answer.match)) : null });
      else reject(new Error(answer?.error || "Could not hear that. Say it again."));
      socket.close();
    };
    socket.onerror = socket.onclose = () => {
      quiet();
      if (!finished) reject(new Error("The game server is not answering. Try again in a moment."));
    };
  });
  words.catch(() => {});
  const stop = () => {
    quiet();
    if (!ending) {
      ending = true;
      if (greeted && socket.readyState === WebSocket.OPEN) socket.send("done");      // otherwise onopen sends it
    }
    return words;
  };
  timer = setTimeout(stop, 28000);
  return { stop, words };
}

/** A call the player described: the server writes the caller and returns the call, ready to play. */
export async function makeCall(text, food) {
  const response = await fetch(`${BACKEND}/api/custom?text=${encodeURIComponent(text)}&food=${encodeURIComponent(food)}`);
  const answer = await response.json().catch(() => null);
  if (!response.ok || !answer?.id) throw new Error(answer?.error || "The server answered " + response.status);
  return answer;
}

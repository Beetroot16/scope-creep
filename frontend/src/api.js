import { token } from "./auth.js";
import { openMic } from "./mic.js";

// Where the game server runs. Set VITE_BACKEND_URL when the frontend is hosted separately (Vercel).
const fallback = import.meta.env.DEV ? "http://127.0.0.1:8765" : window.location.origin;
export const BACKEND = (import.meta.env.VITE_BACKEND_URL || fallback).replace(/\/$/, "");

/** The list of calls, and whether the server records them. */
export async function loadCalls() {
  const response = await fetch(BACKEND + "/api/scenarios");
  if (!response.ok) throw new Error("The server answered " + response.status);
  return response.json();
}

// Public-link guests have no login. Isolate their temporary server data per tab session.
let guest;
export function guestId() {
  if (guest) return guest;
  try { guest = sessionStorage.getItem("scopecreep.guest"); } catch { /* private window */ }
  if (!guest) {
    guest = crypto.randomUUID();
    try { sessionStorage.setItem("scopecreep.guest", guest); } catch { /* memory only */ }
  }
  return guest;
}

export function openCallSocket() {
  const socket = new WebSocket(BACKEND.replace(/^http/, "ws") + "/call");
  socket.binaryType = "arraybuffer";
  return socket;
}

/**
 * Say it instead of typing it. Starts the microphone and returns { stop, words }: call stop(), and `words` resolves to
 * what was said, written down by the game server. It stops by itself after 28 seconds. onLevel hears how loud the voice is, 0 to 1.
 */
export async function listen(onLevel) {
  const { stop, words } = await sayBack(null, onLevel);
  const text = words.then(heard => heard.text);
  text.catch(() => {});
  return { stop, words: text };
}

/**
 * Say a line out loud and hear whether you said it: the drill on the result screen. Works like listen(), with two
 * differences. The first message on the socket has the sign-in and {"target": the line}, sent before any audio. And `words` resolves
 * to { text, match }: what was heard, and how likely it is that it says the same thing as the target, from 0 to 1
 * (null when the server could not judge).
 */
export async function sayBack(target, onLevel = () => {}, lang) {
  const context = new AudioContext();
  let stream;
  try {
    context.resume();
    stream = await openMic();
    await context.audioWorklet.addModule("/mic-worklet.js");
  } catch (error) {
    stream?.getTracks().forEach(track => track.stop());
    context.close();
    throw stream ? new Error("The sound would not start. Check your connection, then try again.") : error;
  }
  const socket = new WebSocket(BACKEND.replace(/^http/, "ws") + "/say");
  const mic = new AudioWorkletNode(context, "mic");
  const waiting = [];
  let greeted = false, ending = false, finished = false, timer;
  const flush = () => { while (waiting.length) socket.send(waiting.shift()); };
  socket.onopen = async () => {                 // the target goes first, then whatever was said while connecting
    const proof = await token().catch(() => null);
    if (socket.readyState !== WebSocket.OPEN) return;
    socket.send(JSON.stringify({ token: proof, target, lang }));
    greeted = true;
    flush();
    if (ending) socket.send("done");
  };
  mic.port.onmessage = ({ data }) => {
    let peak = 0;
    for (const sample of new Int16Array(data)) peak = Math.max(peak, Math.abs(sample));
    onLevel(Math.min(1, peak / 12000));
    if (!greeted) waiting.push(data);
    else if (socket.readyState === WebSocket.OPEN) socket.send(data);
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
async function customRequest(request) {
  const proof = await token().catch(() => null);
  return new Promise((resolve, reject) => {
    const socket = new WebSocket(BACKEND.replace(/^http/, "ws") + "/make");
    const timer = setTimeout(() => socket.close(), request.list ? 10000 : 130000);
    socket.onopen = () => socket.send(JSON.stringify({ ...request, token: proof, guest: proof ? undefined : guestId() }));
    socket.onmessage = ({ data }) => {
      const { call, calls, error } = JSON.parse(data);
      call || calls ? resolve(call || calls) : reject(new Error(error));
      socket.close();
    };
    socket.onclose = () => {
      clearTimeout(timer);
      reject(new Error("The game server is not answering. Try again in a moment."));
    };
  });
}


export const makeCall = (text, food) => customRequest({ text, food });
export const customCalls = () => customRequest({ list: true });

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

/** A call the player described: the server writes the caller and returns the call, ready to play. */
export async function makeCall(text, food) {
  const response = await fetch(`${BACKEND}/api/custom?text=${encodeURIComponent(text)}&food=${encodeURIComponent(food)}`);
  const answer = await response.json().catch(() => null);
  if (!response.ok || !answer?.id) throw new Error(answer?.error || "The server answered " + response.status);
  return answer;
}

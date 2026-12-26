import { useEffect, useSyncExternalStore } from "react";

/**
 * May this page use the microphone? One answer for the whole page, kept up to date.
 *
 * A page cannot switch the microphone on by itself. Only the browser's own question can, and it is asked once: after a
 * no the browser refuses without showing anything. So we say which of these it is, and what the player can do about it.
 *
 *   checking   not known yet
 *   granted    on
 *   prompt     the browser will ask when we open it
 *   dismissed  it asked just now, and the player closed it or said no. It may ask again
 *   denied     refused without asking: only the player can change it, in the browser's or the phone's settings
 *   missing    there is no microphone
 *   busy       there is one, and it would not start (another app or a phone call has it)
 *   insecure   the page is on http, where browsers have no microphone
 *   unsupported  this browser has none to give (often the one inside another app)
 */
let state = "checking";
let refused = false;       // the last try was refused. Then "granted" from the browser is not the whole story: the phone itself can say no
let watching = false;
const listeners = new Set();
const subscribe = heard => { listeners.add(heard); return () => listeners.delete(heard); };
function set(next) {
  if (next === state) return;
  state = next;
  listeners.forEach(heard => heard());
}

const missingApi = () => (!window.isSecureContext ? "insecure" : !navigator.mediaDevices?.getUserMedia ? "unsupported" : null);
/** What the browser says without asking the player: granted, prompt, denied, or null if it will not say. */
const query = () => (navigator.permissions?.query({ name: "microphone" }) ?? Promise.reject()).catch(() => null);

async function look() {
  const none = missingApi();
  if (none) return set(none);
  const status = await query();
  if (status && !watching) {      // switched on or off in the settings while the page is open
    watching = true;
    status.onchange = () => { refused = false; set(status.state); };
  }
  if (refused) return;
  if (status) set(status.state);
  else if (state === "checking") set("prompt");
}

const REFUSED = ["NotAllowedError", "SecurityError"], MISSING = ["NotFoundError", "OverconstrainedError"];
const WHY = {
  dismissed: "The game needs your microphone. Try again, and choose Allow when your browser asks.",
  denied: "Your microphone is blocked for this page. Allow it in your browser's settings, then try again.",
  missing: "No microphone was found. Plug one in or switch it on, then try again.",
  busy: "Your microphone would not start. Close any other app that is using it, then try again.",
  insecure: "Browsers only share the microphone with secure pages. Open this page with https.",
  unsupported: "This browser cannot use the microphone. Open this page in Safari or Chrome.",
};

/** Open the microphone. The browser asks the player if it has to. Throws an Error that says why not. */
export async function openMic() {
  const began = performance.now();
  try {
    const none = missingApi();
    if (none) throw Object.assign(new Error(), { mic: none });
    const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
    refused = false;
    set("granted");
    return stream;
  } catch (error) {
    let why = error.mic || (MISSING.includes(error?.name) ? "missing" : "busy");
    if (REFUSED.includes(error?.name)) {
      // Nobody answers a question in under 0.4 s: a refusal that fast means none was shown.
      const asked = performance.now() - began > 400, status = await query();
      why = asked && status?.state !== "denied" ? "dismissed" : "denied";
      refused = true;
    }
    set(why);
    throw new Error(WHY[why]);
  }
}

/** Ask for the microphone ahead of a call, and let go of it again. */
export const askForMic = () => openMic().then(stream => stream.getTracks().forEach(track => track.stop()), () => {});

export function useMic() {
  const now = useSyncExternalStore(subscribe, () => state);
  useEffect(() => {
    look();
    const back = () => { if (!document.hidden) look(); };      // maybe back from the settings
    document.addEventListener("visibilitychange", back);
    return () => document.removeEventListener("visibilitychange", back);
  }, []);
  return now;
}

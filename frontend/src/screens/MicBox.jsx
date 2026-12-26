import { useEffect, useRef, useState } from "react";
import { askForMic } from "../mic.js";
import { Mic } from "../ui.jsx";

const agent = navigator.userAgent;
const iPhone = /iPhone|iPad|iPod/.test(agent) || (/Macintosh/.test(agent) && navigator.maxTouchPoints > 1);      // an iPad says it is a Mac
const phone = iPhone || /Android/.test(agent);
const safari = /Safari/.test(agent) && !/Chrome|Chromium|CriOS|FxiOS|EdgiOS|Android/.test(agent);

/** How to switch it back on, in the browser at hand. */
const STEPS = iPhone && safari ? ["Tap the button at the left of the address bar, then the website settings.", "Set Microphone to Allow.", "Still off? Open iPhone Settings, Apps, Safari, Microphone."]
  : iPhone ? ["Open iPhone Settings, then Apps, then this browser.", "Switch Microphone on, then come back here."]
  : phone ? ["Tap the icon at the left of the web address.", "Open Permissions and allow the Microphone.", "Still off? Allow it for this browser in your phone's Settings, under Apps."]
  : safari ? ["In the menu bar, open Safari, then Settings for this website.", "Set Microphone to Allow."]
  : ["Click the icon at the left of the web address.", "Switch Microphone on."];

const SAYS = {
  prompt: ["Turn on your microphone", "You play by talking. Tap Allow here, then Allow again when your browser asks."],
  dismissed: ["The microphone is still off", "You play by talking. Tap Allow, then choose Allow when your browser asks."],
  denied: ["Your microphone is blocked", "Your browser will not ask again until you change it:"],
  missing: ["No microphone found", "Plug one in or switch it on, then try again."],
  busy: ["Your microphone would not start", "Close any other app that is using it, then try again."],
  insecure: ["The microphone needs a secure page", "Browsers only share it with pages that start with https. Open this page that way."],
  unsupported: ["This browser has no microphone", "You may be inside another app. Copy the link and open it in Safari or Chrome."],
};
/** Whether the player has something to do before a call can hear them. */
export const micOff = mic => mic in SAYS;

/** Asks for the microphone on the call's own card, in place of "Pick up", until it is on. */
export default function MicBox({ mic, onCancel }) {
  const [asking, setAsking] = useState(false);
  const [copied, setCopied] = useState(false);
  const allow = useRef(null);
  const [title, text] = SAYS[mic];
  const nowhere = mic === "insecure" || mic === "unsupported";

  useEffect(() => { allow.current?.focus({ preventScroll: true }); }, []);

  async function ask() {
    setAsking(true);
    await askForMic();
    setAsking(false);
  }
  const copy = () => navigator.clipboard?.writeText(location.href).then(() => setCopied(true), () => {});

  return (
    <div className="micbox" data-mic={mic}>
      <div className="micbox-say" role="status">
        <span className="micbox-icon"><Mic size={24} /></span>
        <p><b>{asking ? "Now choose Allow" : title}</b>{asking ? "Your browser is asking for the microphone." : text}</p>
      </div>
      {mic === "denied" && !asking && <ol>{STEPS.map(step => <li key={step}>{step}</li>)}<li>Tap Try again. If nothing changes, reload the page.</li></ol>}
      <div className="intro-go">
        <button className="intro-later" onClick={onCancel}>Not now</button>
        {mic === "insecure" ? null : nowhere
          ? <button className="micbox-allow" ref={allow} onClick={copy}>{copied ? "Link copied" : "Copy link"}</button>
          : <button className="micbox-allow" ref={allow} onClick={ask} disabled={asking}>{asking ? "Waiting…" : mic === "prompt" || mic === "dismissed" ? "Allow microphone" : "Try again"}</button>}
      </div>
    </div>
  );
}

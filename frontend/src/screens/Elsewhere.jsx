import { useEffect, useRef, useState } from "react";
import "../elsewhere.css";

const agent = navigator.userAgent;
const APPS = [["Instagram", /Instagram/], ["Facebook", /FBAN|FBAV|FB_IAB/], ["LinkedIn", /LinkedInApp/], ["Snapchat", /Snapchat/], ["TikTok", /musical_ly|Bytedance/i], ["another app", /; wv\)/]];
const android = /Android/.test(agent);

/** The app whose built-in browser this page is open in, or "". Google refuses to sign anyone in there. */
export const insideApp = APPS.find(([, mark]) => mark.test(agent))?.[0] ?? "";

/** With the friend's challenge they came for, which App.jsx has already taken out of the address. */
function query() {
  try {
    const { id, beat } = JSON.parse(sessionStorage.getItem("scopecreep.challenge")) ?? {};
    return id ? `?${new URLSearchParams({ call: id, beat })}` : "";
  } catch { return ""; }
}
const address = () => window.location.origin + "/" + query();
/** Android can be asked to open a page in Chrome. An iPhone cannot, so there it is the app's own menu. */
const inChrome = () => `intent://${window.location.host}/${query()}#Intent;scheme=https;package=com.android.chrome;end`;

/** Shown in place of Google's error page: how to open the game where signing in works. */
export default function Elsewhere({ onAnyway, onClose }) {
  const [copied, setCopied] = useState("");
  const box = useRef(null);
  const browser = android ? "Chrome" : "Safari";

  useEffect(() => {
    const before = document.activeElement;
    box.current.focus({ preventScroll: true });
    return () => before?.focus?.({ preventScroll: true });
  }, []);

  function copy() {
    const failed = () => setCopied("no");
    if (navigator.clipboard?.writeText) navigator.clipboard.writeText(address()).then(() => setCopied("yes"), failed);
    else failed();
  }

  return (
    <div className="elsewhere" onClick={e => e.target === e.currentTarget && onClose()} onKeyDown={e => e.key === "Escape" && onClose()}>
      <div className="elsewhere-box" role="dialog" aria-modal="true" aria-labelledby="elsewhere-title" tabIndex={-1} ref={box}>
        <h2 id="elsewhere-title">Open this in {browser} to play</h2>
        <p>You are inside {insideApp || "another app"}, and Google often blocks signing in here.</p>
        <ol>
          <li>Tap the three dots at the top of the screen.</li>
          <li>Choose “Open in {android ? "Chrome” or “Open in browser" : "browser” or “Open in Safari"}”.</li>
        </ol>
        {android && <a className="elsewhere-go" href={inChrome()}>Open in Chrome</a>}
        <button type="button" className={android ? "elsewhere-copy" : "elsewhere-go"} onClick={copy}>{copied === "yes" ? "Link copied" : "Copy link"}</button>
        <p className="elsewhere-link" role="status">{copied === "yes" ? `Now paste it in ${browser}.` : copied === "no" ? <>Copy this: <b>{address()}</b></> : ""}</p>
        <div className="elsewhere-more">
          <button type="button" onClick={onClose}>Not now</button>
          <button type="button" onClick={onAnyway}>Try signing in here</button>
        </div>
      </div>
    </div>
  );
}

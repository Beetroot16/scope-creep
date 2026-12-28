import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { together } from "../format.js";
import { useMic } from "../mic.js";
import { sfx } from "../sounds.js";
import { Phone } from "../ui.jsx";
import MicBox, { micOff } from "./MicBox.jsx";
import WhoBox, { WhoLine, unknown } from "./WhoBox.jsx";
import "../intro.css";
import "../result-extras.css";

const BEFORE = ["", "asking", "briefing", "blocked"];
/** Whether the call on screen has not begun: the situation is up, and the meter and the number mean nothing yet. */
export const waiting = (intro, call) => Boolean(intro) && BEFORE.includes(call.phase);

/**
 * The situation, floated over the call before it begins: who is calling, what happened, what counts as a win.
 */
export default function Intro({ scenario, call, intro }) {
  const up = waiting(intro, call);
  const { retry, turn, hard, study } = intro.options || {};
  const blocked = call.phase === "blocked";
  const mic = useMic();
  // Ask for the microphone before the call can be picked up. Signing in reloads the page, so that comes first.
  const needsMic = !intro.quiet && !intro.needsSignIn && call.phase !== "asking" && micOff(mic);
  // Callers speak Hindi, which needs to know who it is speaking to. Asked once, before the first call.
  const [change, setChange] = useState("");             // the player wants to answer one of them again
  const [, answered] = useState(0);
  const ask = retry || intro.quiet || call.phase === "asking" ? "" : change || unknown(scenario);
  const [slow, setSlow] = useState(false);              // the browser has been asking for the microphone for a while
  const latest = useRef(null), main = useRef(null), card = useRef(null);
  latest.current = intro;

  // On a phone the card sits over the top of the caller. Move the caller down to just below it, as far as there is room
  // for the face. The styles let it rise again when the call begins.
  useLayoutEffect(() => {
    const el = card.current, screen = el.parentElement, stage = screen.querySelector(".stage");
    if (!stage) return;
    const down = node => { let y = 0; for (let n = node; n && n !== screen; n = n.offsetParent) y += n.offsetTop; return y; };      // where it is laid out, whatever is animating
    const place = () => {
      const heads = [...stage.children].map(down);
      if (!heads.length) return;
      const head = Math.min(...heads), room = Math.min(el.offsetTop + el.offsetHeight + 10, screen.clientHeight - 150);
      screen.style.setProperty("--intro-push", Math.max(0, Math.round(room - head)) + "px");
    };
    place();
    const watch = new ResizeObserver(place);
    watch.observe(el); watch.observe(screen);
    return () => { watch.disconnect(); screen.style.removeProperty("--intro-push"); };
  }, []);

  function start() {
    latest.current.onStart();
  }

  useEffect(() => {
    if (call.phase !== "asking") return setSlow(false);
    const timer = setTimeout(() => setSlow(true), 900);
    return () => clearTimeout(timer);
  }, [call.phase]);

  const live = up && !intro.quiet;
  useEffect(() => (live ? sfx.ring() : undefined), [live]);       // rings until the call begins or the player leaves

  const busy = intro.checking || call.phase === "asking";
  // With a keyboard: Enter begins, Escape declines.
  useEffect(() => {
    if (!live) return;
    const key = e => {
      if (e.key === "Escape") latest.current.onCancel();
      else if (e.key === "Enter" && !e.target.closest?.("button") && !busy && !needsMic && !ask) start();
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [live, busy, needsMic, ask]);

  useEffect(() => { if (!latest.current.quiet) main.current?.focus({ preventScroll: true }); }, [needsMic, ask]);      // also when the microphone has just come on

  const many = scenario.cast.length;
  return (
    <section className="intro" ref={card} aria-label="Incoming call" data-gone={!up || undefined} inert={!up} aria-hidden={!up || undefined}>
      <p className="ringing"><i />{retry ? "Practice · Turn " + turn : hard ? "Hard mode" : study === "transfer-v1" ? "Playtest · First two replies compared" : study ? "Hint playtest" : many > 2 ? "Incoming group call" : many > 1 ? "Incoming situation" : "Incoming call"}</p>
      <h2 className="intro-who"><b className="display">{together(scenario)}</b><span className="dots">{scenario.cast.map(c => <span key={c.id}>{c.role}</span>)}</span></h2>
      {!retry && intro.beat > 0 && <p className="dare"><b>Challenge</b>Beat {intro.beat} points</p>}
      <p className="situation">{retry ? "Pick up where you left off. You’ll hear the last line again, with your earlier promises intact. Practice doesn’t change your score or unlock calls." : scenario.brief}</p>
      {hard && <p className="asked">Same situation, less room to manoeuvre.</p>}
      <p className="mission"><small>To win this call</small>{scenario.goal}</p>
      {blocked && !needsMic && !ask && <p className="intro-problem" role="alert">{call.problem}</p>}
      {intro.notice && <p className="intro-problem" role="alert">{intro.notice}</p>}
      {ask ? <WhoBox scenario={scenario} ask={ask} onAnswer={() => { setChange(""); answered(n => n + 1); }} onCancel={() => (change ? setChange("") : intro.onCancel())} />
        : needsMic ? <MicBox mic={mic} onCancel={() => intro.onCancel()} /> : <div className="intro-go" data-signin={intro.needsSignIn || undefined}>
        <button className="intro-later" onClick={() => intro.onCancel()}>Not now</button>
        <button className="pickup" ref={main} onClick={start} disabled={busy}>
          <Phone size={22} />
          <span>{intro.checking ? "Checking sign-in…" : intro.needsSignIn ? "Sign in to pick up the call" : blocked ? "Try again" : "Pick up"}</span>
        </button>
      </div>}
      {slow && <p className="intro-wait" role="status">Allow the microphone when your browser asks.</p>}
      <p className="fine">
        Talk out loud, in your own language. Headphones help.
        {intro.needsSignIn && " Sign in with Google to play. Each call uses 1 token."}
        {typeof intro.tokens === "number" && ` This call uses 1 of your ${intro.tokens} ${intro.tokens === 1 ? "token" : "tokens"}.`}
        {scenario.kind === "refuse" && " This is practice: the caller is the game, playing a scammer."}
        {!retry && !intro.quiet && !ask && <WhoLine scenario={scenario} onChange={setChange} />}
        {intro.recording && " This call is recorded (voice and text) so the team can improve the game. Your speech is processed by Sarvam AI."}
      </p>
    </section>
  );
}

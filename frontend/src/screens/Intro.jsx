import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { together } from "../format.js";
import { sfx } from "../sounds.js";
import { Phone } from "../ui.jsx";
import "../intro.css";
import "../result-extras.css";

const BEFORE = ["", "asking", "briefing", "blocked"];
/** Whether the call on screen has not begun: the situation is up, and the meter and the number mean nothing yet. */
export const waiting = (intro, call) => Boolean(intro) && BEFORE.includes(call.phase);

/**
 * The situation, floated over the call before it begins: who is calling, what happened, what counts as a win.
 *
 * One tap on a call is enough. In "auto" mode the microphone is already being asked for, and once it is there the card
 * counts down the time it takes to read it (intro.ms) and then calls onStart by itself; "Start now" does not wait.
 * In "manual" mode nothing happens until the player presses "Pick up": that is for a call that no tap opened (a friend's
 * link) and for people who asked for less motion. Without a microphone the card stays, says why, and offers to try again.
 * intro.quiet is for a card that is only being shown (the tutorial): no ringing, and the keyboard is left alone.
 */
export default function Intro({ scenario, call, intro }) {
  const up = waiting(intro, call);
  const blocked = call.phase === "blocked";
  const auto = intro.mode === "auto" && !blocked;
  const counting = up && auto && call.phase === "briefing";
  const [left, setLeft] = useState(intro.ms);           // reading time still to go, in ms
  const [pressed, setPressed] = useState(false);
  const [slow, setSlow] = useState(false);              // the browser has been asking for the microphone for a while
  const latest = useRef(null), timeLeft = useRef(intro.ms), fired = useRef(false), main = useRef(null), card = useRef(null);
  latest.current = intro;

  // On a phone the card sits over the top of the caller. Move the caller down to just below it, as far as there is room
  // above the bar at the bottom, so the face shows; the styles let it rise again when the call begins.
  useLayoutEffect(() => {
    const el = card.current, screen = el.parentElement, stage = screen.querySelector(".stage"), dock = screen.querySelector(".dock");
    if (!stage || !dock) return;
    const down = node => { let y = 0; for (let n = node; n && n !== screen; n = n.offsetParent) y += n.offsetTop; return y; };      // where it is laid out, whatever is animating
    const place = () => {
      const heads = [...stage.children].map(down);
      if (!heads.length) return;
      const head = Math.min(...heads), room = Math.min(el.offsetTop + el.offsetHeight + 10, down(dock) - 150);
      screen.style.setProperty("--intro-push", Math.max(0, Math.round(room - head)) + "px");
    };
    place();
    const watch = new ResizeObserver(place);
    watch.observe(el); watch.observe(screen);
    return () => { watch.disconnect(); screen.style.removeProperty("--intro-push"); };
  }, []);

  function start() {
    fired.current = true;
    setPressed(true);
    latest.current.onStart();
  }

  // The reading time runs only while the card can be read: the microphone is settled and the page is in front.
  useEffect(() => {
    if (!counting) return;
    let last = performance.now();
    const tick = setInterval(() => {
      const now = performance.now(), gone = now - last;
      last = now;
      if (document.hidden) return;          // nobody is reading, and a call must not begin in a tab nobody is looking at
      timeLeft.current = Math.max(0, timeLeft.current - gone);
      setLeft(timeLeft.current);
      if (timeLeft.current <= 0 && !fired.current) start();
    }, 100);
    return () => clearInterval(tick);
  }, [counting]);

  useEffect(() => { if (blocked) setPressed(false); }, [blocked]);      // "Try again" can be pressed

  useEffect(() => {
    if (call.phase !== "asking") return setSlow(false);
    const timer = setTimeout(() => setSlow(true), 900);
    return () => clearTimeout(timer);
  }, [call.phase]);

  const live = up && !intro.quiet;
  useEffect(() => (live ? sfx.ring() : undefined), [live]);       // rings until the call begins or the player leaves

  const busy = pressed && call.phase === "asking";
  // With a keyboard: Enter begins, Escape declines.
  useEffect(() => {
    if (!live) return;
    const key = e => {
      if (e.key === "Escape") latest.current.onCancel();
      else if (e.key === "Enter" && !e.target.closest?.("button") && !busy) start();
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [live, busy]);

  useEffect(() => { if (!latest.current.quiet) main.current?.focus({ preventScroll: true }); }, []);

  const seconds = Math.ceil(left / 1000), many = scenario.cast.length;
  return (
    <section className="intro" ref={card} aria-label="Incoming call" data-gone={!up || undefined} inert={!up} aria-hidden={!up || undefined}>
      <p className="ringing"><i />{many > 2 ? "Incoming group call" : many > 1 ? "Incoming situation" : "Incoming call"}</p>
      <h2 className="intro-who"><b className="display">{together(scenario)}</b><span className="dots">{scenario.cast.map(c => <span key={c.id}>{c.role}</span>)}</span></h2>
      {intro.beat > 0 && <p className="dare"><b>Challenge</b>Beat {intro.beat} points</p>}
      <p className="situation">{scenario.brief}</p>
      <p className="mission"><small>To win this call</small>{scenario.goal}</p>
      {blocked && <p className="intro-problem" role="alert">{call.problem}</p>}
      <div className="intro-go">
        <button className="intro-later" onClick={() => intro.onCancel()}>Not now</button>
        <button className="pickup" ref={main} onClick={start} disabled={busy} aria-describedby={auto ? "intro-auto" : undefined}>
          {auto && <i className="intro-fill" style={{ transform: `scaleX(${Math.min(1, 1 - left / intro.ms)})` }} />}
          <Phone size={22} />
          <span>{blocked ? "Try again" : auto ? "Start now" : "Pick up"}</span>
          {auto && seconds > 0 && <em aria-hidden="true">{seconds}</em>}
        </button>
      </div>
      {auto && <p className="sr" id="intro-auto">The call starts by itself in a few seconds.</p>}
      {slow && <p className="intro-wait" role="status">Allow the microphone when your browser asks.</p>}
      <p className="fine">
        {scenario.lang === "mr-IN" ? "Talk out loud, in Marathi." : scenario.lang === "en-IN" ? "Talk out loud, in English." : "Talk out loud, Hinglish is fine."} Headphones help.
        {typeof intro.tokens === "number" && ` This call uses 1 of your ${intro.tokens} ${intro.tokens === 1 ? "token" : "tokens"}.`}
        {scenario.kind === "refuse" && " This is practice: the caller is the game, playing a scammer."}
        {intro.recording && " This call is recorded (voice and text) so the team can improve the game. Your speech is processed by Sarvam AI."}
      </p>
    </section>
  );
}

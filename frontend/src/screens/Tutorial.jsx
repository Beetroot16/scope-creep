import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { sfx } from "../sounds.js";
import { Arrow, Back, Mic } from "../ui.jsx";
import Call from "./Call.jsx";
import Home from "./Home.jsx";
import Result from "./Result.jsx";
import "../tutorial.css";

/*
 * The guided tour: one call with Raju, played by the page itself on the real screens, one step at a time.
 * Nothing here listens, records, reaches the game server or uses a token. Each step points at one thing on the screen,
 * says what it is and why it is there, and waits for Next.
 */

const SEEN = "scopecreep.tour";
export const tourSeen = () => { try { return localStorage.getItem(SEEN) === "seen"; } catch { return false; } };
const markSeen = () => { try { localStorage.setItem(SEEN, "seen"); } catch { /* private window: the tour shows again next time */ } };
const still = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/* Raju's call, as the game server sends it. Used when the server is offline, so the tour always plays. */
const RAJU = {
  id: "chai", pack: "Warm-up", kind: "number", better: "low", title: "Paanch Rupaye Zyada",
  brief: "Your cutting chai was Rs 10 yesterday. Today Raju says Rs 15, with a smile, as if nothing happened.",
  goal: "Pay Rs 10 or less. Give him one good reason and he will listen.",
  unit: "rupees", open: 15, target: 10, meter: "Raju's mood", meter_start: 70,
  cast: [{ id: "chaiwala", name: "Raju", role: "Chaiwala at the corner" }],
};

const SAID = {
  open: "Are bhaiya, aa gaye! Ye lo aapki cutting chai. Pandrah rupaye hue.",
  rude: "Pandrah? Ye toh loot hai yaar!",
  hold: "Loot? Doodh mehenga ho gaya bhaiya. Pandrah hi lagenge.",
  reason: "Roz aata hoon bhaiya, kal das ki thi. Exact change hai, das mein de do.",
  twelve: "Roz ke customer ho, isliye 12 de do.",
  close: "Kal se dost ko bhi laaunga. Das final karo.",
  deal: "Chalo theek hai, 10 rupaye. Dost ko zaroor laana.",
};

const RESULT = { won: true, reason: "deal", verdict: "You got Rs 10", detail: "You needed Rs 10 or less. Raju started at Rs 15.", score: 120, before: 0, meter: 74, turns: 3 };
const COACH = {
  headline: "A reason did what complaining could not.",
  worked: "“Roz aata hoon, exact change hai” gave Raju a reason to say yes, and the price moved at once.",
  missed: "You opened with “loot hai”. It cost 12 points of his mood and the price did not move.",
  try_saying: "Bhaiya, roz ka customer hoon aur exact das rupaye hain. Das mein de do.",
};
const TURNS = [{ said: SAID.reason, before: 58, after: 66, reply: SAID.twelve, from: "Raju" }];

/*
 * The steps. `target` is what the light falls on and `tap` is where the finger goes, both as selectors inside the
 * screen being shown. `frames` are what the call looks like, each one a change to the one before: [ms after the step
 * opens, change]. `mic` is the player talking.
 */
const STEPS = [
  {
    id: "pick", screen: "home", target: ".hero", tap: ".hero", scroll: "start", next: "Show me",
    title: "Every card is a call",
    text: "Someone is phoning you with a problem: a chaiwala, your manager, Papa, a fake police officer. Pick one. Start with Raju.",
    why: "The talks that decide your pay, your time and your savings happen live, and the first try is the one that counts. This is where you rehearse.",
  },
  {
    id: "context", screen: "call", target: ".intro",
    frames: [[0, { phase: "briefing", caption: "", heard: "", meter: 70, offer: 15, seconds: 0, mic: false }]],
    title: "One tap, and you know the goal",
    text: "The situation and what counts as a win float up for a few seconds. Then the call starts by itself. Here: pay Rs 10 or less.",
    why: "Knowing your number before the talking starts is the first habit this builds.",
  },
  {
    id: "caller", screen: "call", target: ".bubble",
    frames: [[0, { phase: "talking", caption: SAID.open, seconds: 2 }]],
    title: "The caller speaks first",
    text: "No real phone rings. The call plays on this page, and an AI character talks to you out loud. Each one has a voice and a temper.",
    why: "He is built to push back. A character who agrees with everything teaches you nothing.",
  },
  {
    id: "speak", screen: "call", target: ".dock",
    frames: [[0, { phase: "listening", seconds: 6 }], [700, { mic: true }], [2700, { heard: SAID.rude, seconds: 9 }]],     // the bar stays green while this step is read
    title: "Now you talk. Out loud.",
    text: "When the bar turns green it is your turn. Speak the way you would on a real call: Hinglish, Hindi or English.",
    why: "Answering at once, while someone waits, is the hard part. That is the part you practise.",
  },
  {
    id: "mood", screen: "call", target: ".meter",
    frames: [[0, { phase: "talking", mic: false, caption: SAID.hold, meter: 58, seconds: 11 }]],
    title: "Watch the mood",
    text: "That was a complaint, not a reason. Raju's mood fell by 12 and the price stayed at Rs 15. If the meter reaches zero, he hangs up and you lose.",
    why: "Snapping at the person who holds the price usually gets you a worse deal. In real bargaining too.",
  },
  {
    id: "reason", screen: "call", target: ".goal",
    frames: [
      [0, { phase: "listening", seconds: 15 }], [600, { mic: true }], [2300, { mic: false, phase: "thinking", heard: SAID.reason, seconds: 18 }],
      [3100, { phase: "talking", caption: SAID.twelve, meter: 66, offer: 12, seconds: 20 }],
      [6000, { phase: "listening", mic: true, seconds: 24 }], [7500, { mic: false, phase: "thinking", heard: SAID.close, seconds: 26 }],
      [8300, { phase: "talking", caption: SAID.deal, meter: 74, offer: 10, seconds: 28 }],
    ],
    title: "A reason moves the number",
    text: "Give him something real, like being a regular with exact change, and the price comes down. Reach your number and the call ends as a win.",
    why: "Complaints and empty excuses get nothing. When your ask costs the other side something, only a real reason works.",
  },
  {
    id: "coach", screen: "result", target: ".coach", scroll: "start",
    title: "Then a coach reads your call",
    text: "After every call: what worked, what you missed, and one better line. Say that line out loud, then call again and beat your score.",
    why: "In a 2024 study of 86 people, practice with feedback raised skill by 17.6%. Practice alone raised it by 0.1%.",
  },
  { id: "start", screen: "home", title: "Your turn" },
];

// What the call looks like at each frame of each step, with everything that came before it already applied.
{
  let state = {};
  for (const step of STEPS) {
    step.states = (step.frames || [[0, {}]]).map(([, change]) => (state = { ...state, ...change }));
    step.times = (step.frames || [[0]]).map(([at]) => at);
  }
}

const NONE = {}, nothing = () => {};

export default function Tutorial({ scenarios = [], account = { needed: false, me: null }, recording = false, onSignIn, onPlay, onDone }) {
  const [at, setAt] = useState(0);              // which step
  const [frame, setFrame] = useState(0);        // how far the step has played
  const [take, setTake] = useState(0);          // goes up when the player steps back, so the call starts clean and nothing reacts to time running backwards
  const [spot, setSpot] = useState(null);       // { hole, tap, x, y }: where the light, the finger and the card are
  const root = useRef(null), demo = useRef(null), card = useRef(null), forward = useRef(null), stage = useRef(null);
  const going = useRef(0);                      // the step being opened, which is ahead of `at` for a moment while a new screen is drawn

  const step = STEPS[at], last = at === STEPS.length - 1;
  const state = step.states[Math.min(frame, step.states.length - 1)];
  const raju = scenarios.find(s => s.id === RAJU.id) || RAJU;
  const calls = scenarios.length ? scenarios : [RAJU];
  const signIn = account.needed && !account.me, online = scenarios.length > 0;
  const target = last ? (signIn ? ".signin" : ".hero") : step.target;
  const scroll = last ? (signIn ? undefined : "start") : step.scroll;

  /** Go to a step. A new screen opens as a circle from where the finger was, the way it does in the game. */
  function go(to) {
    const from = going.current;
    if (to < 0 || to >= STEPS.length || to === from) return;
    going.current = to;
    const change = () => {
      setAt(to);
      setFrame(still() ? STEPS[to].states.length - 1 : 0);
      if (to < from) setTake(n => n + 1);
    };
    if (STEPS[to].screen === STEPS[from].screen || !document.startViewTransition || still()) return change();
    if (spot?.tap && to > from) {
      const box = root.current.getBoundingClientRect();
      document.documentElement.style.setProperty("--x", box.left + spot.tap.x + "px");
      document.documentElement.style.setProperty("--y", box.top + spot.tap.y + "px");
    }
    document.startViewTransition(() => flushSync(change)).ready.catch(() => {});      // a second press before the first has opened skips it, which is fine
  }
  const next = () => { sfx.tap(); go(going.current + 1); };
  const leave = () => { markSeen(); onDone(); };
  const play = () => { markSeen(); if (online) onPlay(raju); else if (signIn) onSignIn(); else onDone(); };      // signed out, the app remembers Raju and opens his call after Google

  // The step plays by itself, like a short film: each frame arrives at its time.
  useEffect(() => {
    if (still()) return;
    const timers = step.times.slice(1).map((ms, i) => setTimeout(() => setFrame(i + 1), ms));
    return () => timers.forEach(clearTimeout);
  }, [at, take]);

  // Arrow keys and Escape. Enter and Space press whichever button has the focus, which starts on Next.
  const keys = useRef(null);
  keys.current = e => {
    if (e.key === "Escape") leave();
    else if (e.key === "ArrowRight" && !last) next();
    else if (e.key === "ArrowLeft") go(going.current - 1);
  };
  useEffect(() => {
    const key = e => keys.current(e);
    // While a new screen is opening the browser gives every tap to the page itself, not to the button under the finger.
    // Pass it on, so that someone tapping Next quickly does not have a tap go missing.
    const through = e => {
      if (e.target !== document.documentElement) return;
      const hit = [...card.current.querySelectorAll("button")].find(button => {
        const r = button.getBoundingClientRect();
        return e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom;
      });
      hit?.click();
    };
    window.addEventListener("keydown", key);
    document.addEventListener("click", through);
    forward.current?.focus({ preventScroll: true });
    return () => { window.removeEventListener("keydown", key); document.removeEventListener("click", through); };
  }, []);

  // The player's voice, made up: the microphone bars and the caller's eyebrows move with it.
  useEffect(() => {
    const el = demo.current;
    if (!state.mic) return void el.style.removeProperty("--l");
    if (still()) return void el.style.setProperty("--l", "0.5");
    let frameId;
    const began = performance.now();
    const tick = now => {
      const t = (now - began) / 1000;
      el.style.setProperty("--l", Math.max(0.05, Math.min(1, 0.5 + 0.3 * Math.sin(t * 9.1) + 0.22 * Math.sin(t * 23.7 + 1))).toFixed(2));
      frameId = requestAnimationFrame(tick);
    };
    frameId = requestAnimationFrame(tick);
    return () => { cancelAnimationFrame(frameId); el.style.removeProperty("--l"); };
  }, [state.mic]);

  // Find the thing this step is about, and put the light on it, the finger on it, and the card where it hides neither.
  useLayoutEffect(() => {
    let scrolled = false;
    const measure = () => {
      const base = root.current.getBoundingClientRect(), words = card.current;
      const el = target && demo.current.querySelector(target), tapOn = step.tap && demo.current.querySelector(step.tap);
      if (el && !scrolled && scroll) { el.scrollIntoView({ block: scroll, behavior: "instant" }); scrolled = true; }
      let hole = null;
      if (el) {
        const r = el.getBoundingClientRect(), pad = 8;
        const x = Math.max(4, r.left - base.left - pad), y = Math.max(4, r.top - base.top - pad);
        hole = { x, y, w: Math.min(base.width - 4, r.right - base.left + pad) - x, h: Math.min(base.height - 4, r.bottom - base.top + pad) - y,
                 r: Math.min(44, Math.max(14, parseFloat(getComputedStyle(el).borderTopLeftRadius) || 0) + pad) };
        if (hole.w < 8 || hole.h < 8) hole = null;      // scrolled out of sight, or not laid out yet
      }
      let tap = null;
      if (tapOn) { const r = tapOn.getBoundingClientRect(); tap = { x: r.left - base.left + r.width * 0.5, y: r.top - base.top + r.height * 0.62 }; }

      // The card goes to the bottom, or to the top if that keeps it off what the step is about. On a wide screen it also picks a side.
      const wide = base.width >= 900 && base.height >= 600, side = wide ? Math.max(48, (base.width - 1320) / 2) : 10, gap = wide ? 32 : 10;
      const w = wide ? Math.min(440, base.width - side * 2) : base.width - 20, h = words.offsetHeight;
      const away = hole && hole.x + hole.w / 2 < base.width / 2 ? "right" : "left";
      const xs = wide ? [away, away === "left" ? "right" : "left"] : ["full"], ys = ["bottom", "top"];
      const over = (x, y) => {
        if (!hole) return 0;
        const left = x === "right" ? base.width - side - w : side, top = y === "top" ? gap : base.height - gap - h;
        return Math.max(0, Math.min(left + w, hole.x + hole.w) - Math.max(left, hole.x)) * Math.max(0, Math.min(top + h, hole.y + hole.h) - Math.max(top, hole.y));
      };
      let best = null;
      for (const x of xs) for (const y of ys) { const o = over(x, y); if (!best || o < best.o) best = { x, y, o }; }
      const found = { hole, tap, x: best.x, y: best.y };
      setSpot(old => (JSON.stringify(old) === JSON.stringify(found) ? old : found));
    };
    measure();
    // Screens arrive with a little movement, so look again as they settle.
    const timers = [60, 180, 400, 750, 1100, 1600].map(ms => setTimeout(measure, ms));
    const watch = new ResizeObserver(measure);
    watch.observe(root.current);
    watch.observe(card.current);
    return () => { timers.forEach(clearTimeout); watch.disconnect(); };
  }, [at, take, frame, target, scroll]);

  const call = { phase: state.phase || "", game: { meter: state.meter ?? raju.meter_start, offer: state.offer ?? raju.open }, seconds: state.seconds || 0,
                 who: raju.cast[0].id, speaker: raju.cast[0].name, caption: state.caption || "", heard: state.heard || "", problem: "", stage };
  const intro = step.id === "context" ? { mode: still() ? "manual" : "auto", ms: 8000, quiet: true, recording, tokens: account.me?.tokens, beat: 0, onStart: nothing, onCancel: nothing } : null;

  let screen;
  if (step.screen === "home") screen = <Home key={step.id} scenarios={calls} progress={NONE} notice="" account={account} onSignIn={nothing} onProfile={nothing} onLeaderboard={nothing} onPick={nothing} onAbout={nothing} />;
  else if (step.screen === "call") screen = <Call key={"call" + take} scenario={raju} call={call} intro={intro} onHangUp={nothing} />;
  else screen = <Result key="result" scenario={raju} result={RESULT} coach={COACH} next={null} turns={TURNS} onNext={nothing} onAgain={nothing} onBack={nothing} />;

  const hole = spot?.hole;
  return (
    <main className="screen tour" ref={root} data-step={step.id}>
      {/* The real screens, played by the page. Nothing in here can be pressed or focused. */}
      <div className={"tour-demo" + (step.screen === "call" && state.phase === "talking" ? " talking" : "")} ref={demo} inert aria-hidden="true">{screen}</div>

      <div className="tour-light" data-on={hole ? "" : undefined} aria-hidden="true"
           style={hole ? { left: hole.x, top: hole.y, width: hole.w, height: hole.h, borderRadius: hole.r } : undefined} />
      <span className="tour-finger" key={step.id} data-on={spot?.tap ? "" : undefined} aria-hidden="true" style={spot?.tap ? { left: spot.tap.x, top: spot.tap.y } : undefined}><i /></span>

      <section className="tour-card" ref={card} role="dialog" aria-label={`How to play, step ${at + 1} of ${STEPS.length}`} data-x={spot?.x || "full"} data-y={spot?.y || "bottom"}>
        <div className="tour-top">
          <ol className="tour-dots" aria-hidden="true">{STEPS.map((s, i) => <li key={s.id} data-done={i < at || undefined} data-now={i === at || undefined} />)}</ol>
          {!last && <button className="tour-skip" onClick={leave}>Skip</button>}
        </div>

        <div className="tour-words" key={step.id} aria-live="polite">
          <h2 className="display">{step.title}</h2>
          {last ? (
            <>
              <p>{signIn ? "Raju is waiting, and one call takes about a minute. Sign in with Google to play." : online ? "Raju is waiting. One call takes about a minute." : "The game server is not online right now. You can still look around."}</p>
              <ul className="tour-facts">
                <li>It is free. Each call uses one of your free tokens{typeof account.me?.tokens === "number" ? `, and you have ${account.me.tokens}` : ""}.</li>
                <li><Mic size={16} />It needs your microphone. Headphones help.</li>
                {recording && <li>Calls are recorded, voice and text, so the team can improve the game.</li>}
              </ul>
            </>
          ) : (
            <>
              <p>{step.text}</p>
              <p className="tour-why"><b>Why</b>{step.why}</p>
            </>
          )}
        </div>

        <div className="tour-nav">
          {at > 0 && <button className="tour-back" aria-label="Back one step" onClick={() => go(going.current - 1)}><Back /></button>}
          {last
            ? <button className="tour-next" ref={forward} onClick={play}><span>{signIn ? "Sign in to play" : online ? "Call Raju" : "See the calls"}</span><Arrow size={22} /></button>
            : <button className="tour-next" ref={forward} onClick={next}><span>{step.next || "Next"}</span><Arrow size={22} /></button>}
        </div>
        {last && (signIn || online) && <button className="tour-later" onClick={leave}>Look around first</button>}
      </section>
    </main>
  );
}

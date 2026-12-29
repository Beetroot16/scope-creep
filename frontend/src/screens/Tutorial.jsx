import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { setSound, sfx, soundOn, speaker } from "../sounds.js";
import { GUIDE, SAID } from "../tourScript.js";
import LENGTHS from "../tour-clips.json";
import { Arrow, Back, Check, Cross, Pause, Phone, Play, Sound } from "../ui.jsx";
import Call from "./Call.jsx";
import Home from "./Home.jsx";
import Result from "./Result.jsx";
import "../tutorial.css";

/*
 * The guided tour: one call with Mehta, played by the page itself on the real screens.
 *
 * One thing at a time. Each moment has one short line, which a voice reads out, and a light on the one thing the line
 * is about; then it moves on by itself. It shows what not to say and what to say, and ends by opening Mehta's call for
 * the player to try. Nothing here listens, records, reaches the game server or uses a token. The voices were recorded
 * once (backend/tour_voice.py) and are kept with the page in public/tour.
 */

const SEEN = "scopecreep.tour";
export const tourSeen = () => { try { return localStorage.getItem(SEEN) === "seen"; } catch { return false; } };
const markSeen = () => { try { localStorage.setItem(SEEN, "seen"); } catch { /* private window: the tour shows again next time */ } };
const still = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/* Mehta's call, as the game server sends it. Used when the server is offline, so the tour always plays. */
const MEHTA = {
  id: "pm", pack: "Office", level: 1, kind: "number", better: "high", title: "Scope Creep",
  brief: "Mehta promised a client a brand new dashboard. The demo is in 2 days. You know it needs a month, minimum.",
  goal: "Get at least 30 days. Every extra day is bonus points.",
  unit: "days", open: 2, target: 30, limit: 60,
  meter: "Mehta's patience", meter_start: 65,
  cast: [{ id: "pm", name: "Mehta", role: "Your product manager" }],
};

/* The first try is a loss, because that is when the coach's better line and the second call mean something. */
const RESULT = { won: false, reason: "deal", verdict: "You settled for 2 days", detail: "You needed 30 days or more.", score: 0, before: 0, meter: 65, turns: 1, turned: { turn: 0, text: "No change", good: false } };
const COACH = {
  headline: "You said yes to end the call.",
  worked: "You stayed polite, and Mehta stayed calm.",
  missed: "You never told him the work needs 30 days.",
  try_saying: "Sir, demo das din mein ho jaayega. Poora dashboard tees din mein.",
};
const TURNS = [{ said: SAID.bad, before: 65, after: 65, reply: SAID.hold, from: "Mehta" }];

/*
 * The steps. Each is a list of cues, played one after another. A cue is one recording (`clip`), with what changes as it
 * begins: the line on the card (only the guide's lines have one), what the light is on (`target`, a selector inside the
 * screen being shown), and how the call looks (`set`; `then` is how it looks once the recording ends).
 * `tap` is where the finger goes. `hold` is the pause, in seconds, before the next step.
 */
const STEPS = [
  { id: "pick", screen: "home", tap: ".feature-pick", hold: 0.7,
    cues: [{ clip: "pick", line: GUIDE.pick, target: ".feature-pick" }] },
  { id: "goal", screen: "call", hold: 1.0,
    cues: [{ clip: "goal", line: GUIDE.goal, target: ".intro .mission", set: { phase: "briefing", caption: "", heard: "", meter: 65, offer: 2, seconds: 0, mic: false, mouth: false } }] },
  { id: "caller", screen: "call", hold: 0.5,
    cues: [{ clip: "caller", line: GUIDE.caller, target: ".stage", set: { phase: "connecting" } },
           { clip: "open", target: ".bubble", set: { phase: "talking", caption: SAID.open, mouth: true, seconds: 2 }, then: { mouth: false } }] },
  { id: "turn", screen: "call", hold: 0.9,
    cues: [{ clip: "turn", line: GUIDE.turn, target: ".dock", set: { phase: "listening", mic: true, seconds: 7 } }] },
  { id: "dont", screen: "call", badge: "dont", hold: 0.9,
    cues: [{ clip: "dont", line: GUIDE.dont, target: ".dock", set: { phase: "listening", mic: false } },
           { clip: "bad", target: ".heard", set: { mic: true, heard: SAID.bad, seconds: 9 }, then: { mic: false, phase: "thinking" } },
           { clip: "hold", target: ".bubble", set: { phase: "talking", caption: SAID.hold, mouth: true, seconds: 12 }, then: { mouth: false } },
           { clip: "drops", line: GUIDE.drops, target: ".goal" }] },
  { id: "coach", screen: "result", scroll: "center", hold: 1.0,
    cues: [{ clip: "coach", line: GUIDE.coach, target: ".coach .say" }] },
  { id: "do", screen: "call", badge: "do", hold: 0.9,
    cues: [{ clip: "do", line: GUIDE.do, target: ".dock", set: { phase: "listening", caption: SAID.open, mic: false, heard: "", meter: 65, offer: 2, seconds: 5 } },
           { clip: "good", target: ".heard", set: { mic: true, heard: SAID.good, seconds: 8 }, then: { mic: false, phase: "thinking" } },
           { clip: "fifteen", target: ".bubble", set: { phase: "talking", caption: SAID.fifteen, mouth: true, meter: 62, offer: 15, seconds: 14 }, then: { mouth: false } },
           { clip: "falls", line: GUIDE.falls, target: ".goal" }] },
  { id: "yours", screen: "home", hold: 0.6, last: true,
    cues: [{ clip: "yours", line: GUIDE.yours, target: ".feature-copy h1" }] },
];

/*
 * Each step as a list of moments on a clock: { at (seconds), set, line, target, clip }. The first cue's look is there
 * from the start of the step, and its recording begins once the screen has had time to arrive.
 */
{
  let state = {}, screen = "";
  for (const step of STEPS) {
    const events = [];
    let t = step.screen === screen ? 0.2 : 0.7;
    step.cues.forEach((cue, i) => {
      events.push({ at: i ? t : 0, set: cue.set, line: cue.line, target: cue.target });
      events.push({ at: t, clip: cue.clip });
      t += LENGTHS[cue.clip] || 2;
      if (cue.then) events.push({ at: t, set: cue.then });
      t += 0.1;      // each recording ends with a breath of its own
    });
    const first = step.cues[0];
    step.start = { state: { ...state, ...first.set }, line: first.line, target: first.target };      // how the step looks as it opens
    step.events = events;
    step.length = t + step.hold;
    for (const event of events) state = { ...state, ...event.set };
    screen = step.screen;
  }
}
const TOTAL = Math.round(STEPS.reduce((sum, step) => sum + step.length, 0) / 5) * 5;      // seconds, to the nearest five

const NONE = {}, nothing = () => {};
const address = name => `${import.meta.env.BASE_URL}tour/${name}.mp3`;

export default function Tutorial({ scenarios = [], account = { needed: false, me: null }, recording = false, onPlay, onDone }) {
  const [at, setAt] = useState(0);              // which step
  const [take, setTake] = useState(0);          // goes up each time a step is opened, so it plays from its start and the call starts clean
  const [look, setLook] = useState(STEPS[0].start);       // { state, line, target }: what is showing now
  const [started, setStarted] = useState(() => !soundOn() || speaker()?.state === "running");      // a voice needs one tap first; with no sound, or sound already going, there is nothing to wait for
  const [paused, setPaused] = useState(false);
  const [fresh, setFresh] = useState(0);        // goes up on a step back, so the call screen starts clean and nothing reacts to time running backwards
  const [over, setOver] = useState(false);      // the step has played to its end and is waiting (nothing moves by itself for people who asked for less motion)
  const [quiet, setQuiet] = useState(() => !soundOn());
  const [spot, setSpot] = useState(null);       // { hole, tap, x, y }: where the light, the finger and the card are
  const root = useRef(null), demo = useRef(null), card = useRef(null), forward = useRef(null), stage = useRef(null);
  const placed = useRef(null);                  // where the card is: { x, y }
  const going = useRef(0);                      // the step being opened, which is ahead of `at` for a moment while a new screen is drawn
  const clock = useRef({ elapsed: 0, clip: null, from: 0 });      // where this step's clock is, and the recording that is playing
  const sound = useRef({ files: {}, ready: {}, playing: null, n: 0 });
  const live = useRef({});                      // the latest of what the timers need
  live.current = { paused, quiet };

  const step = STEPS[at], state = look.state;
  const mehta = scenarios.find(s => s.id === MEHTA.id) || MEHTA;
  const calls = scenarios.includes(mehta) ? scenarios : [mehta, ...scenarios];
  const signIn = account.needed && !account.me, online = scenarios.includes(mehta);

  /* ---- The voices ---- */

  // Fetch the recordings as the tour opens; they are small. They are turned into sound when they are first needed.
  useEffect(() => {
    for (const name of Object.keys(LENGTHS)) sound.current.files[name] = fetch(address(name)).then(reply => (reply.ok ? reply.arrayBuffer() : null)).catch(() => null);
    return hush;
  }, []);

  function hush() {
    const s = sound.current;
    s.n++;
    const was = s.playing;
    s.playing = null;
    if (!was) return;
    try {      // fade it out, so that stopping mid-word does not click
      const now = was.context.currentTime;
      was.level.gain.setValueAtTime(was.level.gain.value, now);
      was.level.gain.linearRampToValueAtTime(0, now + 0.06);
      was.stop(now + 0.07);
    } catch { /* it had ended */ }
  }

  /** Play a recording from where this step's clock says it should be by now. Without sound the line is only shown. */
  function voice(name) {
    hush();
    const s = sound.current, mine = s.n;
    const out = live.current.quiet ? null : speaker();
    if (!out || !s.files[name]) return;
    s.ready[name] ||= s.files[name].then(bytes => (bytes ? out.decodeAudioData(bytes.slice(0)) : null)).catch(() => null);
    s.ready[name].then(buffer => {
      const late = clock.current.elapsed - clock.current.from;
      if (!buffer || mine !== s.n || live.current.paused || late >= buffer.duration - 0.05) return;
      const source = out.createBufferSource(), level = out.createGain();
      source.buffer = buffer;
      source.level = level;
      source.connect(level).connect(out.destination);
      if (late < 0.25) source.start();      // on time, give or take: play it whole, from its own soft start
      else {                                 // picked up after a pause: come in part-way, softly
        level.gain.setValueAtTime(0, out.currentTime);
        level.gain.linearRampToValueAtTime(1, out.currentTime + 0.05);
        source.start(0, late);
      }
      s.playing = source;
    });
  }

  /* ---- Moving through the steps ---- */

  /** Go to a step. A new screen opens as a circle from where the finger was, the way it does in the game. */
  function go(to) {
    const from = going.current;
    if (to < 0 || to >= STEPS.length) return;
    going.current = to;
    hush();
    const change = () => { setAt(to); setLook(STEPS[to].start); setOver(false); setTake(n => n + 1); if (to < from) setFresh(n => n + 1); };
    if (STEPS[to].screen === STEPS[from].screen || !document.startViewTransition || still()) return change();
    if (spot?.tap && to > from) {
      const box = root.current.getBoundingClientRect();
      document.documentElement.style.setProperty("--x", box.left + spot.tap.x + "px");
      document.documentElement.style.setProperty("--y", box.top + spot.tap.y + "px");
    }
    document.startViewTransition(() => flushSync(change)).ready.catch(() => {});      // a second press before the first has opened skips it, which is fine
  }

  function begin() { sfx.tap(); setStarted(true); }      // the tap that lets the page make sound
  const leave = () => { hush(); markSeen(); onDone(); };
  /** The tour is over: open Mehta's call. The real microphone waits for pickup. */
  function launch() {
    hush();
    markSeen();
    if (online) onPlay(mehta);
    else onDone();
  }

  function pause(value) {
    setPaused(value);
    live.current.paused = value;
    if (value) hush();
    else if (clock.current.clip) voice(clock.current.clip);
  }
  function mute(value) {
    setSound(!value);
    setQuiet(value);
    live.current.quiet = value;
    if (value) hush();
    else if (clock.current.clip && !live.current.paused) voice(clock.current.clip);
  }

  // The step plays by itself against a clock that stops while it is paused or the page is not in front.
  useEffect(() => {
    if (!started) return;
    const events = step.events;
    let next = 0, last = performance.now(), done = false;
    clock.current = { elapsed: 0, clip: null, from: 0 };
    const tick = () => {
      const now = performance.now(), gone = (now - last) / 1000;
      last = now;
      if (live.current.paused || document.hidden || done) return;
      const time = clock.current;
      time.elapsed += Math.min(gone, 0.25);
      while (next < events.length && events[next].at <= time.elapsed) {
        const event = events[next++];
        if (event.clip) { time.clip = event.clip; time.from = event.at; voice(event.clip); }
        else setLook(old => ({ state: { ...old.state, ...event.set }, line: event.line || old.line, target: event.target || old.target }));
      }
      if (time.clip && time.elapsed > time.from + (LENGTHS[time.clip] || 2)) time.clip = null;
      if (time.elapsed < step.length) return;
      done = true;
      if (step.last || still()) setOver(true);
      else go(at + 1);
    };
    tick();
    const timer = setInterval(tick, 40);
    return () => { clearInterval(timer); clock.current.clip = null; };
  }, [at, take, started]);

  // Keys: the arrows step, Space pauses, Escape skips. Enter presses whichever button has the focus.
  const keys = useRef(null);
  keys.current = e => {
    if (e.key === "Escape") leave();
    else if (!started) { if (e.key === "ArrowRight") begin(); }
    else if (e.key === "ArrowRight") go(going.current + 1);
    else if (e.key === "ArrowLeft") go(going.current - 1);
    else if (e.key === " " && !e.target.closest?.("button")) { e.preventDefault(); pause(!paused); }
  };
  useEffect(() => {
    const key = e => keys.current(e);
    // While a new screen is opening the browser gives every tap to the page itself, not to the button under the finger.
    // Pass it on, so that someone tapping quickly does not have a tap go missing.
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

  // The player's voice in the examples: the microphone bars and the caller's eyebrows move with it.
  useEffect(() => {
    const el = demo.current;
    if (!state.mic || paused) return void el.style.removeProperty("--l");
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
  }, [state.mic, paused]);

  /* ---- The light, the finger and the card ---- */

  const target = started ? look.target : null;
  useLayoutEffect(() => {
    let scrolled = false;
    const measure = () => {
      const base = root.current.getBoundingClientRect(), words = card.current;
      const el = target && demo.current.querySelector(target), tapOn = started && step.tap && demo.current.querySelector(step.tap);
      if (el && !scrolled && step.scroll && base.width < 900) { el.scrollIntoView({ block: step.scroll, behavior: "instant" }); scrolled = true; }
      let hole = null;
      if (el) {
        const r = el.getBoundingClientRect(), pad = 8;
        const x = Math.max(4, r.left - base.left - pad), y = Math.max(4, r.top - base.top - pad);
        hole = { x, y, w: Math.min(base.width - 4, r.right - base.left + pad) - x, h: Math.min(base.height - 4, r.bottom - base.top + pad) - y,
                 r: Math.min(44, Math.max(14, parseFloat(getComputedStyle(el).borderTopLeftRadius) || 0) + pad) };
        if (hole.w < 8 || hole.h < 8) hole = null;      // scrolled out of sight, or not laid out yet
      }
      let tap = null;
      if (tapOn) { const r = tapOn.getBoundingClientRect(); tap = { x: r.left - base.left + r.width * 0.83, y: r.top - base.top + r.height * 0.82 }; }

      // The card goes to the bottom, or to the top if that keeps it off what the line is about. On a wide screen it also picks a side.
      const wide = base.width >= 900 && base.height >= 600, side = wide ? Math.max(48, (base.width - 1320) / 2) : 10, gap = wide ? 32 : 10;
      const w = wide ? Math.min(440, base.width - side * 2) : base.width - 20, h = words.offsetHeight;
      const away = hole && hole.x + hole.w / 2 < base.width / 2 ? "right" : "left";
      const xs = wide ? [away, away === "left" ? "right" : "left"] : ["full"], ys = ["bottom", "top"];
      const covered = (x, y) => {
        if (!hole) return 0;
        const left = x === "right" ? base.width - side - w : side, top = y === "top" ? gap : base.height - gap - h;
        return Math.max(0, Math.min(left + w, hole.x + hole.w) - Math.max(left, hole.x)) * Math.max(0, Math.min(top + h, hole.y + hole.h) - Math.max(top, hole.y));
      };
      // It stays where it is unless it would be in the way: a card that hops about is one more thing to follow.
      const now = placed.current;
      let best = now && xs.includes(now.x) && covered(now.x, now.y) === 0 ? { ...now, o: 0 } : null;
      if (!best) for (const x of xs) for (const y of ys) { const o = covered(x, y); if (!best || o < best.o) best = { x, y, o }; }
      placed.current = { x: best.x, y: best.y };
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
  }, [at, take, target, started, state.heard, state.caption, scenarios, signIn]);

  /* ---- What is on screen ---- */

  const call = { phase: state.phase || "", game: { meter: state.meter ?? mehta.meter_start, offer: state.offer ?? mehta.open }, seconds: state.seconds || 0,
                 who: mehta.cast[0].id, speaker: mehta.cast[0].name, caption: state.caption || "", heard: state.heard || "", problem: "", stage };
  const intro = step.screen === "call" ? { quiet: true, recording, needsSignIn: signIn, tokens: account.me?.tokens, beat: 0, onStart: nothing, onCancel: nothing } : null;      // it floats away when the call begins, as it does in the game

  let screen;
  if (step.screen === "home") screen = <Home key={step.id} scenarios={calls} progress={NONE} notice="" account={account} onSignIn={nothing} onProfile={nothing} onLeaderboard={nothing} onPick={nothing} onAbout={nothing} />;
  else if (step.screen === "call") screen = <Call key={"call" + fresh} scenario={mehta} call={call} intro={intro} onHangUp={nothing} />;
  else screen = <Result key="result" tutorial scenario={mehta} result={RESULT} coach={COACH} next={null} turns={TURNS} onNext={nothing} onAgain={nothing} onBack={nothing} />;

  const hole = spot?.hole, waits = over && !step.last;
  return (
    <main className="screen tour" ref={root} data-step={step.id} data-started={started || undefined}>
      {/* The real screens, played by the page. Nothing in here can be pressed or focused. */}
      <div className={"tour-demo" + (step.screen === "call" && state.mouth && !paused ? " talking" : "")} ref={demo} inert aria-hidden="true">{screen}</div>

      <div className="tour-light" data-on={hole ? "" : undefined} aria-hidden="true"
           style={hole ? { left: hole.x, top: hole.y, width: hole.w, height: hole.h, borderRadius: hole.r } : undefined} />
      <span className="tour-finger" key={step.id} data-on={spot?.tap ? "" : undefined} aria-hidden="true" style={spot?.tap ? { left: spot.tap.x, top: spot.tap.y } : undefined}><i /></span>

      <section className="tour-card" ref={card} role="dialog" aria-label="How a call goes" data-x={spot?.x || "full"} data-y={spot?.y || "bottom"}>
        {started ? (
          <>
            <ol className="tour-bars" aria-hidden="true" data-paused={paused || undefined}>
              {STEPS.map((s, i) => <li key={s.id} data-done={i < at || undefined}>{i === at && <i key={take} style={{ animationDuration: s.length + "s" }} />}</li>)}
            </ol>
            <p className="tour-line" key={look.line} aria-live="polite">
              {step.badge === "dont" && <b className="tour-badge dont"><Cross size={15} />Don’t</b>}
              {step.badge === "do" && <b className="tour-badge do"><Check size={15} />Do</b>}
              <span>{look.line}</span>
            </p>
            {step.last && (
              <button className="tour-go" ref={forward} onClick={launch}>
                <Phone size={22} /><span>{online ? "Call Mehta" : "See the calls"}</span><Arrow size={22} />
              </button>
            )}
            <div className="tour-controls">
              <button aria-label="Back one step" disabled={at === 0} onClick={() => go(going.current - 1)}><Back size={20} /></button>
              <button aria-label={paused ? "Play" : "Pause"} onClick={() => pause(!paused)}>{paused ? <Play size={18} /> : <Pause size={18} />}</button>
              <button aria-label={quiet ? "Turn the voice on" : "Turn the voice off"} onClick={() => mute(!quiet)}><Sound on={!quiet} /></button>
              <button className="tour-skip" onClick={leave}>Skip</button>
              {!step.last && <button className="tour-next" ref={forward} data-waits={waits || undefined} aria-label="Next" onClick={() => go(going.current + 1)}><Arrow size={22} /></button>}
            </div>
          </>
        ) : (
          <>
            <p className="tour-line"><span>See one call, start to finish.</span></p>
            <button className="tour-go" ref={forward} onClick={begin}><Play size={18} /><span>Start</span><em>{TOTAL} seconds, with sound</em></button>
            <div className="tour-controls"><button className="tour-skip" onClick={leave}>Skip</button></div>
          </>
        )}
      </section>
    </main>
  );
}

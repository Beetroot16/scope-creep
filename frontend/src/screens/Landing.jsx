import { useLayoutEffect, useRef, useState } from "react";
import { Character } from "../cast.jsx";
import { Again, Arrow, Phone, Play, Sound, Mic } from "../ui.jsx";
import { SAID, GUIDE } from "../tourScript.js";
import { useStoryVoice } from "../useStoryVoice.js";
import "../landing.css";

// The examples use the same recorded conversation as the narrated tour.
const scenes = [
  { label: "The brief", title: "“Kuch bolna hai?”", guide: ["goal","caller"], text: "Get Papa to say he still trusts you.", reply: SAID.open, mood: 45 },
  { label: "Your turn", title: "“Dost ka hai.”", guide: ["turn","drops"], text: "You blame a friend.", reply: SAID.hold, mood: 25 },
  { label: "Try again", title: "“Papa, mera hai.”", guide: ["do","falls"], text: "You tell him how long it’s been and ask for help quitting.", reply: SAID.deal, mood: 54 },
  { label: "After the call", title: "Start with the truth.", guide: ["coach"], text: "Try saying “Papa, maine jhooth bola. Packet mera hai. Mujhe chhodne mein madad chahiye.”", reply: "You owned up and asked for help.", mood: 54 },
];

function DemoPhone({ step, clip }) {
  const talking = ["open", "hold", "deal"].includes(clip);
  const listening = ["turn", "bad", "do", "good"].includes(clip);
  const scene = scenes[step];
  const reaction = listening ? step - 1 : step;
  const patience = scenes[reaction]?.mood ?? 45;
  const sample = clip === "bad" || clip === "good" ? SAID[clip] : "";
  return (
    <div className="story-stage" aria-hidden="true">
      <div className="story-orbit" />
      <div className="story-device" data-listening={listening || undefined}>
        <svg className="story-rays" viewBox="0 0 94 88" fill="none" stroke="currentColor" strokeWidth="10" strokeLinecap="round">
          <path d="M10 25l36 28M56 7l10 32M6 71l28 4"/>
        </svg>
        {step === 2 && <div className="deal-burst">{Array.from({length: 14}, (_,i) => <i key={i} style={{"--i":i}} />)}</div>}
        <div className="story-glass">
          <div className="story-ear" />
          <div className="story-name"><small>{scene ? "Practice call" : "Incoming call"}</small><b className="display">Papa</b></div>
          <div className="story-caller">
            <Character id="papa" size={188} tall={384} mood={reaction === 1 ? "angry" : reaction < 1 ? "wary" : "calm"}
              className={talking ? "talking" : ""} speaking={talking} state={!scene ? "ringing" : listening ? "listening" : "idle"} />
          </div>
          <div className="story-meter">
            <span>Papa’s patience <b>{reaction === 1 && "−20  ·  "}{patience}</b></span>
            <div><i style={{ width: patience + "%" }} /></div>
          </div>
          <div className="story-dock">
            {listening ? <><Mic/><span>Your turn</span></> :
             step === 3 ? <><span>Score</span><b className="display">120</b></> :
             scene ? <span className="story-verdict">{["He’s waiting…","Losing patience","He trusts you"][step]}</span> :
              <>{[8,16,24,12,32,18,10].map((height,i) => <i key={i} style={{height, animationDelay:i*.1+"s"}}/>)}<Phone size={32}/>{[10,18,32,12,24,16,8].map((height,i) => <i key={i} style={{height, animationDelay:-i*.1+"s"}}/>)}</>}
          </div>
        </div>
        <div className="story-quote" key={sample || step}>
          {sample ? <small>You</small> : step === 3 && <small>Coach</small>}
          {sample || scenes[reaction]?.reply || "Ye kya hai?"}
        </div>
      </div>
    </div>
  );
}

function stageHeight(el) {
  return el.clientWidth < 800 ? el.querySelector(".story-stage").offsetHeight : 0;
}

export default function Landing({ onTour }) {
  const root = useRef(null), chapters = useRef([]), end = useRef(null);
  const [step, setStep] = useState(-1);
  const [settled, setSettled] = useState(-1);
  const voice = useStoryVoice(settled === step ? step : -1);

  useLayoutEffect(() => {
    const el = root.current, reduced = matchMedia("(prefers-reduced-motion: reduce)");
    let frame = 0, settleTimer;
    function update() {
      frame = 0;
      const height = el.clientHeight;
      const marker = el.scrollTop + height * .5 + stageHeight(el) * .5;
      const index = chapters.current.findLastIndex(node => node.offsetTop <= marker);
      const current = el.scrollTop + height / 2 >= end.current.offsetTop ? scenes.length : index;
      setStep(current);
      clearTimeout(settleTimer);
      settleTimer = setTimeout(() => setSettled(current), 90);
      const progress = Math.min(1, Math.max(0, el.scrollTop / (height * .55)));
      // Float the part of the phone the text refers to as it crosses the reading line.
      const chapter = chapters.current[index];
      const fraction = chapter ? (marker - chapter.offsetTop) / chapter.offsetHeight : 0;
      const lift = reduced.matches ? 0 : Math.max(0, Math.min(1, fraction * 3, (1 - fraction) * 3));
      const swing = reduced.matches || !chapter || fraction > 1 ? 0 : Math.sin(fraction * Math.PI * 2);
      el.style.setProperty("--swing", swing);
      el.style.setProperty("--lift", lift);
      el.style.setProperty("--turn", reduced.matches ? "0deg" : (1-progress)*9+"deg");
      el.style.setProperty("--zoom", reduced.matches ? 1 : 1+progress*.055);
    }
    function schedule() { if (!frame) frame = requestAnimationFrame(update); }
    // Some wheels report a tiny fraction of a screen, others skip multiple
    // snap points. Treat a burst and its momentum tail as one gesture.
    let lastWheel = -Infinity, lastSnap = -Infinity, lastDelta = 0, destination = 0;
    function positions() {
      const inset = stageHeight(el);
      return [0, ...chapters.current.map(node => node.offsetTop - inset), end.current.offsetTop];
    }
    function closest(stops) {
      return stops.reduce((best, y, i) => Math.abs(y - el.scrollTop) < Math.abs(stops[best] - el.scrollTop) ? i : best, 0);
    }
    function keys(event) {
      if (event.altKey || event.ctrlKey || event.metaKey || event.defaultPrevented) return;
      const stops = positions();
      const current = closest(stops);
      const next = { ArrowDown: current+1, PageDown: current+1, ArrowUp: current-1, PageUp: current-1, Home: 0, End: stops.length-1 }[event.key];
      if (next === undefined || stops[next] === undefined) return;
      event.preventDefault();
      if (event.repeat) return;
      const node = [el, ...chapters.current, end.current][next];
      node.focus({ preventScroll: true });
      el.scrollTo({ top: stops[next], behavior: reduced.matches ? "instant" : "smooth" });
    }
    function wheel(event) {
      if (event.ctrlKey || event.metaKey || Math.abs(event.deltaX) >= Math.abs(event.deltaY)) return;
      const now = performance.now();
      const dy = event.deltaY * (event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? el.clientHeight : 1);
      // Trackpad momentum tapers off. A reversal, a fresh acceleration
      // or another wheel notch should interrupt the current glide immediately.
      const reverse = dy * lastDelta < 0;
      const gap = now - lastWheel;
      const fresh = gap > 105 || reverse || (now - lastSnap > 210 && Math.abs(dy) > Math.abs(lastDelta) * 1.5 + 4);
      lastWheel = now;
      lastDelta = dy;
      const direction = Math.sign(dy);
      const stops = positions();
      const nearest = closest(stops);
      // Leave oversized chapters to native scrolling at high text zoom.
      const height = (stops[nearest + 1] ?? el.scrollHeight) - stops[nearest];
      if (height > el.clientHeight + 2 && el.scrollTop >= stops[nearest] &&
          (direction > 0 ? el.scrollTop < stops[nearest] + height - el.clientHeight - 1 : el.scrollTop > stops[nearest] + 1)) return;
      event.preventDefault();
      if (!fresh) return;
      const base = now - lastSnap < 460 ? destination : nearest;
      destination = Math.max(0, Math.min(stops.length - 1, base + direction));
      lastSnap = now;
      if (stops[destination] !== el.scrollTop) {
        el.scrollTo({ top: stops[destination], behavior: reduced.matches ? "instant" : "smooth" });
      }
    }
    window.addEventListener("keydown", keys);
    el.addEventListener("wheel", wheel, { passive: false });
    update();
    const resize = new ResizeObserver(schedule);
    resize.observe(el);
    resize.observe(el.firstElementChild);
    el.addEventListener("scroll", schedule);
    reduced.addEventListener("change", schedule);
    return () => {
      resize.disconnect();
      cancelAnimationFrame(frame);
      clearTimeout(settleTimer);
      el.removeEventListener("scroll", schedule);
      el.removeEventListener("wheel", wheel);
      window.removeEventListener("keydown", keys);
      reduced.removeEventListener("change", schedule);
    };
  }, []);

  function backToTop() {
    root.current.focus({ preventScroll: true });
    root.current.scrollTo({ top: 0, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth" });
  }

  function advance(index) {
    const node = chapters.current[index] || end.current;
    node.focus({ preventScroll: true });
    node.scrollIntoView({block: "start", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth"});
  }

  return (
    <main className="landing" ref={root} tabIndex={-1} data-scene={step}>
      <div className="story-track">
        <header className="story-nav">
          <span className="display">Scope Creep</span>
          <a href="#calls">Pick your call <Arrow size={20}/></a>
        </header>
        <section className="story-hero">
          <small className="story-missed"><Phone size={16}/>3 missed calls</small>
          <h1 className="display">Papa is<br/><em>calling.<svg viewBox="0 0 350 27" preserveAspectRatio="none" aria-hidden="true"><path d="M5 21Q149 -4 341 13Q203 6 113 21" /></svg></em></h1>
          <p>He went looking for the car keys in your jacket. He found your cigarettes.</p>
          <p className="story-promise">Practise the calls you dread with AI callers in Hinglish.</p>
          <div className="story-actions">
            <button onClick={() => advance(0)}>How to play <Arrow size={22}/></button>
            <button onClick={onTour}><Play/> Watch demo</button>
          </div>
        </section>
        <DemoPhone step={Math.min(step, scenes.length - 1)} clip={voice.clip} />
        <div className="story-lessons">
          {scenes.map((scene,i) => (
            <section key={scene.label} tabIndex={-1} ref={node=>{chapters.current[i]=node;}} data-active={i===step}>
              <small>0{i+1} / 04 &nbsp; · &nbsp; {scene.label}</small>
              <h2 className="display">{scene.title}</h2>
              <p>
                <span data-speaking={voice.clip === scene.guide[0] || undefined}>{GUIDE[scene.guide[0]]}</span>{" "}
                {scene.text}{" "}
                {scene.guide[1] && <span data-speaking={voice.clip === scene.guide[1] || undefined}>{GUIDE[scene.guide[1]]}</span>}
              </p>
              <button onClick={() => advance(i + 1)}>{["Try a reply", "Try a better line", "See the feedback", "Meet the callers"][i]}<Arrow size={20}/></button>
            </section>
          ))}
        </div>
      </div>
      <section className="story-end" ref={end} tabIndex={-1}>
        <h2 className="display">Who’s calling<br/>you?</h2>
        <p>{GUIDE.pick} Talk to Papa, face your manager or make up your own call.</p>
        <a href="#calls">Pick your call <Arrow/></a>
        <div aria-hidden="true">{["chaiwala","pm","papa","bua","founder"].map((id,i) =>
          <Character key={id} id={id} size={200} tall={460} style={{left: (10+20*i)+"%",top:[18,4,27,7,19][i]+"%"}}/>)}</div>
      </section>
      {step >= 0 && <button className="story-top" onClick={backToTop} aria-label="Back to top" title="Back to top">
        <Arrow size={22}/><span>Back to top</span>
      </button>}
      <div className="story-tools">
        {step >= 0 && settled === step && voice.canReplay && <button onClick={voice.playAgain} aria-label="Replay this section with sound" title="Replay this section with sound"><Again size={21}/></button>}
        <button className="story-audio" onClick={voice.toggle}
        aria-label={voice.enabled && voice.ready ? "Mute narration" : "Enable narration"}>
        <Sound on={voice.enabled && voice.ready} />
        {voice.failed ? "Audio unavailable" : !voice.ready && voice.enabled && step >= 0 ? "Enable sound" :
          voice.speaking && <span className="story-levels" aria-hidden="true"><i/><i/><i/><i/></span>}
        </button>
      </div>
    </main>
  );
}

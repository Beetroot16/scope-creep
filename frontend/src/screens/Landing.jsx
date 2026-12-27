import { useLayoutEffect, useRef, useState } from "react";
import { Character, moodFor, tones } from "../cast.jsx";
import { Again, Arrow, Check, Cross, Phone, Sound } from "../ui.jsx";
import { SAID } from "../tourScript.js";
import { useStoryVoice } from "../useStoryVoice.js";
import "../landing.css";

// Sources and caveats: reports/Real time conversation skills gap.md
const stakes = [
  { id: "pm", scene: "blue", label: "Your time", number: "Nearly 1 in 2", text: "working Indians put in 49 or more hours a week. Every “haan sir, ho jaayega” adds to it." },
  { id: "recruiter", scene: "mint", label: "Your pay", number: "81%", text: "of Indians surveyed plan to ask for a raise within a year. Only 29% are happy with their pay." },
  { id: "founder", scene: "gold", label: "Your peace", number: "79%", text: "of Indians surveyed fear that ignoring work after hours could hurt their career." },
];

function Sources({ note, links }) {
  return <p className="why-sources">{note} {links.map(([name, href], i) => <span key={href}>{i > 0 && ", "}<a href={href} target="_blank" rel="noreferrer">{name}</a></span>)}</p>;
}

/*
 * One call, three ways to answer it: what the player says, what Mehta does, and where it ends. It is a picture to read,
 * with nothing to press: the answers used to be buttons, and people took the game for a quiz. The rules are the real
 * game's: giving in ends the call, rudeness costs patience, and only a reason moves the number.
 * `say` is a line in tourScript.js; `days` is what is on the table after it, of the 30 the player needs.
 */
const PATHS = [
  { id: "yes", name: "You give in", patience: 65, mood: "smug", end: "2 days", cost: "It’s 2 am and you’re still coding.",
    steps: [{ say: "bad", then: "He says done and hangs up.", days: 2 }] },
  { id: "snap", name: "You snap", patience: 8, end: "No deal", cost: "He hangs up. The client still wants it in 2 days.",
    steps: [{ say: "rude", then: "Now he’s angry. Still 2 days.", days: 2 }, { say: "snap", then: "His patience runs out.", days: 2 }] },
  { id: "reason", name: "You give reasons", patience: 64, won: true, end: "30 days", cost: "It ships. You sleep.",
    steps: [{ say: "design", then: "He moves to 7 days.", days: 7 }, { say: "phases", then: "He moves to 15 days.", days: 15 }, { say: "testing", then: "He says yes to 30.", days: 30 }] },
];
const NEED = 30, WINNING = ["open", "design", "phases", "testing", "deal"];      // the one path that is also heard

function Paths({ clip }) {
  return (
    <div className="paths-map">
      <div className="paths-ask" data-now={clip === "open" || undefined}>
        <span className="paths-face" aria-hidden="true"><Character id="pm" size={150} tall={200} mood="calm" speaking={clip === "open"} /></span>
        <p><small>Mehta calls</small>“{SAID.open}”</p>
      </div>
      <ol className="paths">
        {PATHS.map(path => (
          <li key={path.id} className="path" data-path={path.id}>
            <h3 className="display">{path.name}</h3>
            <ol className="path-steps">
              {path.steps.map((step, i) => (
                <li key={step.say} style={{ "--i": i }} data-now={clip === step.say || undefined}>
                  <p className="path-say"><small>You say</small>“{SAID[step.say]}”</p>
                  <p className="path-then">{step.then}</p>
                  <div className="path-days" aria-hidden="true"><i style={{ width: step.days / NEED * 100 + "%" }} /></div>
                </li>
              ))}
            </ol>
            <div className="path-end" data-now={(path.won && clip === "deal") || undefined}>
              <span className="paths-face" aria-hidden="true"><Character id="pm" size={130} tall={180} mood={path.mood || moodFor(path.patience)} /></span>
              <small>{path.won ? <Check size={13} /> : <Cross size={13} />}{path.won ? "You win" : "You lose"}</small>
              <b className="display">{path.end}</b>
              <p>{path.cost}</p>
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}

function RingingPhone() {
  const bars = [8, 16, 24, 12, 32, 18, 10];
  return (
    <div className="story-stage" aria-hidden="true">
      <div className="story-orbit" />
      <div className="story-device">
        <svg className="story-rays" viewBox="0 0 94 88" fill="none" stroke="currentColor" strokeWidth="10" strokeLinecap="round">
          <path d="M10 25l36 28M56 7l10 32M6 71l28 4"/>
        </svg>
        <div className="story-glass">
          <div className="story-ear" />
          <div className="story-name"><small>Incoming call</small><b className="display">Mehta</b></div>
          <div className="story-caller"><Character id="pm" size={188} tall={384} mood="furious" heat={.5} state="ringing" /></div>
          <div className="story-dock">
            {bars.map((height, i) => <i key={i} style={{ height, animationDelay: i * .1 + "s" }} />)}<Phone size={32} />
            {[...bars].reverse().map((height, i) => <i key={i} style={{ height, animationDelay: -i * .1 + "s" }} />)}
          </div>
        </div>
        <div className="story-quote">Do din. Done?</div>
      </div>
    </div>
  );
}

export default function Landing({ onCall }) {
  const root = useRef(null), panels = useRef([]);      // the full-width sections under the ringing phone
  const [step, setStep] = useState(-1);
  const [settled, setSettled] = useState(-1);
  const scene = settled !== step ? "" : step === 0 ? "paths" : step === 1 ? "end" : "";
  const voice = useStoryVoice(scene, step === 0 ? WINNING : ["pick"]);

  useLayoutEffect(() => {
    const el = root.current, reduced = matchMedia("(prefers-reduced-motion: reduce)");
    let frame = 0, settleTimer;
    function update() {
      frame = 0;
      const height = el.clientHeight;
      const current = panels.current.findLastIndex(node => node.offsetTop <= el.scrollTop + height / 2);
      setStep(current);
      clearTimeout(settleTimer);
      settleTimer = setTimeout(() => setSettled(current), 90);
      const progress = Math.min(1, Math.max(0, el.scrollTop / (height * .55)));
      el.style.setProperty("--turn", reduced.matches ? "0deg" : (1-progress)*9+"deg");
      el.style.setProperty("--zoom", reduced.matches ? 1 : 1+progress*.055);
    }
    function schedule() { if (!frame) frame = requestAnimationFrame(update); }
    // Some wheels report a tiny fraction of a screen, others skip multiple
    // snap points. Treat a burst and its momentum tail as one gesture.
    let lastWheel = -Infinity, lastSnap = -Infinity, lastDelta = 0, destination = 0;
    function positions() {
      return [0, ...panels.current.map(node => node.offsetTop)];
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
      const node = [el, ...panels.current][next];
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
    const node = panels.current[index];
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
          <small className="story-missed"><Phone size={16}/>3 missed calls from Mehta</small>
          <h1 className="display">Your boss is<br/><em>a samosa.<svg viewBox="0 0 350 27" preserveAspectRatio="none" aria-hidden="true"><path d="M5 21Q149 -4 341 13Q203 6 113 21" /></svg></em></h1>
          <p>He just promised a client your month of work. In two days.</p>
          <p className="story-promise">Practise the calls you dread, out loud in Hinglish, before the real one comes.</p>
          <div className="story-actions">
            <button onClick={onCall}><Phone size={21}/> Pick up</button>
            <button onClick={() => advance(0)}>See how a call goes</button>
          </div>
        </section>
        <RingingPhone />
      </div>
      <section className="why paths-panel" ref={node => { panels.current[0] = node; }} tabIndex={-1}>
        <small>How a call goes</small>
        <h2 className="display">Same call. What you say decides the ending.</h2>
        <Paths clip={voice.clip} />
        <p className="paths-note">These are just three ways it can go. On a real call you talk out loud, say anything you like, and he reacts.</p>
      </section>
      <section className="story-end" ref={node => { panels.current[1] = node; }} tabIndex={-1}>
        <h2 className="display">Who’s calling<br/>you?</h2>
        <p>Your boss, your parents, a fake cop. Or make up your own.</p>
        <a href="#calls">Ready? Pick your first call <Arrow/></a>
        <div aria-hidden="true">{["chaiwala","pm","papa","bua","founder"].map((id,i) =>
          <Character key={id} id={id} size={200} tall={460} style={{left: (10+20*i)+"%",top:[18,4,27,7,19][i]+"%"}}/>)}</div>
      </section>
      <section className="why why-shot" ref={node => { panels.current[2] = node; }} tabIndex={-1}>
        <small>Why we built this</small>
        <h2 className="display">You get one shot at the call that matters.</h2>
        <p>Indians spend about 950 minutes a month on the phone. Nobody gets to rehearse the few that count. So we freeze, give in or snap. The perfect line arrives ten minutes later.</p>
        <ul className="why-cards">
          {stakes.map(card => (
            <li key={card.id} style={tones(card.scene)}>
              <small>{card.label}</small>
              <b className="display">{card.number}</b>
              <p>{card.text}</p>
              <span className="why-face" aria-hidden="true"><Character id={card.id} size={150} tall={520} mood={card.id === "pm" ? "angry" : "calm"} /></span>
            </li>
          ))}
        </ul>
        <Sources note="Sources:" links={[
          ["TRAI 2025-26", "https://trai.gov.in/sites/default/files/2026-10/YIR_05102026_0.pdf"],
          ["ILO 2025", "https://rplumber.ilo.org/data/indicator/?id=EMP_TEMP_SEX_HOW_NB_A&ref_area=IND&format=.csv"],
          ["ACCA 2026, via ANI", "https://www.newkerala.com/news/a/only-29-indians-satisfied-current-pay-levels-majority-851.htm"],
          ["Indeed 2024, via People Matters", "https://www.peoplematters.in/article/life-at-work/indian-workers-say-yes-to-right-to-disconnect-42887"],
        ]}/>
      </section>
      <section className="why why-who" ref={node => { panels.current[3] = node; }} tabIndex={-1}>
        <small>Who it’s for</small>
        <h2 className="display">For everyone who said haan and meant no.</h2>
        <p>Your first job. Your first salary talk. Parents you love but can’t always talk to. Lose here, where nothing is at stake. Then call back.</p>
        <ul className="why-cards">
          <li>
            <small>Why it works</small>
            <h3 className="display">Feedback, then a retry</h3>
            <dl>
              <div><dt>Practice with feedback <b>+17.6%</b></dt><dd><i style={{ width: "100%" }}/></dd></div>
              <div><dt>Practice alone <b>+0.1%</b></dt><dd><i style={{ width: "0.6%" }}/></dd></div>
            </dl>
            <p>Skill gained in a study of 86 people practising by text with AI.</p>
          </li>
          <li>
            <small>Why it matters</small>
            <h3 className="display">It rubs off on others</h3>
            <p>Indian garment workers trained in soft skills, in person, got 13.5% more productive. Untrained colleagues on their lines improved too.</p>
            <span className="why-face" aria-hidden="true"><Character id="employee" size={150} tall={260} /><Character id="chaiwala" size={150} tall={260} /></span>
          </li>
          <li>
            <small>What we want</small>
            <h3 className="display">Fewer silent yeses</h3>
            <p>More people who ask for time, money or trust and get it, without a fight. In the language they actually speak.</p>
            <span className="why-face" aria-hidden="true"><Character id="papa" size={150} tall={260} /><Character id="mummy" size={150} tall={260} /></span>
          </li>
        </ul>
        <Sources note="Sources:" links={[
          ["Lin et al., ACL 2024", "https://aclanthology.org/2024.acl-long.47/"],
          ["Adhvaryu et al., 2023", "https://doi.org/10.1086/724320"],
        ]}/>
      </section>
      {step >= 0 && <button className="story-top" onClick={backToTop} aria-label="Back to top" title="Back to top">
        <Arrow size={22}/><span>Back to top</span>
      </button>}
      <div className="story-tools">
        {scene && voice.canReplay && <button onClick={voice.playAgain} aria-label="Replay this section with sound" title="Replay this section with sound"><Again size={21}/></button>}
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

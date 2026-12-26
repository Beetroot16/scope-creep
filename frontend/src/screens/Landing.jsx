import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Character, heatFor, moodFor, tones } from "../cast.jsx";
import { Again, Arrow, Check, Cross, Phone, Sound, Mic } from "../ui.jsx";
import { ENDINGS, ROUNDS } from "../bossCall.js";
import { SAID, GUIDE } from "../tourScript.js";
import LENGTHS from "../tour-clips.json";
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

const sceneAt = at => ROUNDS[at] || ENDINGS[at];

/** The phone beside the call. `at` is the round or ending, `reply` the line the visitor just picked, `clip` what is being said. */
function DemoPhone({ ringing, at, reply, clip }) {
  const now = sceneAt(at), ending = ENDINGS[at];
  // Saying yes has a price: once Mehta is done, the founder rings.
  const founder = !ringing && !reply && now.after === "founder" && clip !== now.says && clip !== now.guide;
  const talking = !ringing && !reply && (clip === now.says || clip === "founder");
  const listening = !!reply || (!ringing && !ending && !talking && clip !== "goal");
  const patience = now.patience;
  const mood = ringing ? "furious" : founder ? "smug" : at === "caved" || at.startsWith("settled") ? "smug" : moodFor(patience);
  const quote = ringing ? "Do din. Done?" : reply ? SAID[reply.say] : founder ? SAID.founder : SAID[now.says];
  const beat = ringing ? undefined : founder ? "founder" : reply ? undefined : ending?.won ? "won" : ending ? "lost" : undefined;
  return (
    <div className="story-stage" aria-hidden="true">
      <div className="story-orbit" />
      <div className="story-device" data-listening={listening || undefined} data-beat={beat}>
        <svg className="story-rays" viewBox="0 0 94 88" fill="none" stroke="currentColor" strokeWidth="10" strokeLinecap="round">
          <path d="M10 25l36 28M56 7l10 32M6 71l28 4"/>
        </svg>
        {beat === "won" && <div className="deal-burst">{Array.from({length: 14}, (_,i) => <i key={i} style={{"--i":i}} />)}</div>}
        <div className="story-glass">
          <div className="story-ear" />
          <div className="story-name"><small>{ringing ? "Incoming call" : founder ? "Next week" : "Practice call"}</small><b className="display">{founder ? "Vikram" : "Mehta"}</b></div>
          <div className="story-caller">
            <Character key={founder ? "founder" : "pm"} id={founder ? "founder" : "pm"} size={188} tall={384} mood={mood} heat={ringing ? .5 : founder ? 0 : heatFor(patience)}
              className={talking ? "talking" : ""} speaking={talking} state={ringing ? "ringing" : listening ? "listening" : "idle"} />
          </div>
          {!founder && <div className="story-meter">
            <span>Your deadline <b>{now.days} of 30 days</b></span>
            <div><i style={{ width: now.days / 30 * 100 + "%" }} /></div>
            <span>His patience <b>{patience}</b></span>
            <div><i style={{ width: patience + "%" }} /></div>
          </div>}
          <div className="story-dock">
            {ringing ? <>{[8,16,24,12,32,18,10].map((height,i) => <i key={i} style={{height, animationDelay:i*.1+"s"}}/>)}<Phone size={32}/>{[10,18,32,12,24,16,8].map((height,i) => <i key={i} style={{height, animationDelay:-i*.1+"s"}}/>)}</> :
             listening ? <><Mic/><span>{reply ? "You’re talking" : "Your turn"}</span></> :
             <span className="story-verdict">{founder ? "Vikram is talking" : ending ? ending.dock : "Mehta is talking"}</span>}
          </div>
        </div>
        <div className="story-quote" key={quote}>
          {reply && <small>You</small>}
          {quote}
        </div>
      </div>
    </div>
  );
}

/** The round being played, or how the call ended. */
function PlayCall({ at, reply, clip, onPick, onAgain, onCall, onSkip }) {
  const round = ROUNDS[at], ending = ENDINGS[at];
  const skip = <button className="story-skip" onClick={onSkip}>{ending ? "Why we built this" : "Skip to why we built this"} <Arrow size={18}/></button>;
  if (round) return (
    <div className="play" key={at}>
      <small>Round {round.round} of 3</small>
      <h2 className="display" tabIndex={-1}>{round.title}</h2>
      <p>{at === "ask" && <><span data-speaking={clip === "goal" || undefined}>{GUIDE.goal}</span> </>}{round.hint}</p>
      <div className="play-replies" role="group" aria-label="Pick your reply">
        {round.replies.map(option => (
          <button key={option.say} aria-disabled={!!reply} data-picked={reply === option || undefined} onClick={() => !reply && onPick(option)}>{SAID[option.say]}</button>
        ))}
      </div>
      {skip}
    </div>
  );
  return (
    <div className="play play-end" key={at}>
      <small className="play-tag" data-won={ending.won || undefined}>{ending.won ? <Check size={14}/> : <Cross size={14}/>}{ending.tag}</small>
      <h2 className="display" tabIndex={-1}>{ending.title}</h2>
      <p data-speaking={clip === ending.guide || undefined}>{GUIDE[ending.guide]}</p>
      <dl className="play-bill">{ending.bill.map(([when, what], i) => <div key={when} style={{ "--i": i }}><dt>{when}</dt><dd>{what}</dd></div>)}</dl>
      {ending.better && <p className="play-better"><small>Coach: try this instead</small>{SAID[ending.better]}</p>}
      <p className="play-real">You had three replies here. The real call has no buttons. Say anything, and he reacts.</p>
      <div className="play-actions">
        <button onClick={onCall}><Mic size={20}/>Call Mehta for real</button>
        <button onClick={onAgain}><Again size={19}/>{ending.won ? "Play again" : "Try another reply"}</button>
      </div>
      {skip}
    </div>
  );
}

function stageHeight(el) {
  return el.clientWidth < 800 ? el.querySelector(".story-stage").offsetHeight : 0;
}

export default function Landing({ onCall }) {
  const root = useRef(null), chapters = useRef([]), panels = useRef([]);      // panels: the full-width sections after the call
  const [step, setStep] = useState(-1);
  const [settled, setSettled] = useState(-1);
  const [play, setPlay] = useState({ at: "ask", reply: null, take: 0 });      // take goes up on every move, so each one is spoken
  const last = 1 + 2;      // the closing section, after the call and the two about why
  const now = sceneAt(play.at);
  const spoken = play.reply ? [play.reply.say] : [play.at === "ask" && !play.take && "goal", now.says, now.guide, now.after].filter(Boolean);
  const scene = settled !== step ? "" : step === 0 ? play.at + play.take : step === last ? "end" : "";
  const voice = useStoryVoice(scene, step === last ? ["pick"] : spoken);

  // The reply is heard first. Then Mehta answers it.
  useEffect(() => {
    if (!play.reply) return;
    const timer = setTimeout(() => setPlay(old => ({ at: old.reply.to, reply: null, take: old.take + 1 })), LENGTHS[play.reply.say] * 1000 + 250);
    return () => clearTimeout(timer);
  }, [play.reply]);

  // Each move replaces what was pressed, so bring the reader, and the keyboard, to the new headline.
  const moved = useRef(0);
  useEffect(() => {
    if (play.reply || play.take === moved.current) return;
    moved.current = play.take;
    if (root.current.dataset.scene !== "0") return;
    const chapter = chapters.current[0];
    chapter.querySelector("h2").focus({ preventScroll: true });
    root.current.scrollTo({ top: chapter.offsetTop - stageHeight(root.current), behavior: "instant" });
  }, [play]);

  const pick = reply => setPlay(old => ({ ...old, reply, take: old.take + 1 }));
  const again = () => setPlay(old => ({ at: "ask", reply: null, take: old.take + 1 }));

  useLayoutEffect(() => {
    const el = root.current, reduced = matchMedia("(prefers-reduced-motion: reduce)");
    let frame = 0, settleTimer;
    function update() {
      frame = 0;
      const height = el.clientHeight;
      const marker = el.scrollTop + height * .5 + stageHeight(el) * .5;
      const index = chapters.current.findLastIndex(node => node.offsetTop <= marker);
      const panel = panels.current.findLastIndex(node => node.offsetTop <= el.scrollTop + height / 2);
      const current = panel < 0 ? index : 1 + panel;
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
      return [0, ...chapters.current.map(node => node.offsetTop - inset), ...panels.current.map(node => node.offsetTop)];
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
      const node = [el, ...chapters.current, ...panels.current][next];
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
    const node = [...chapters.current, ...panels.current][index];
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
            <button onClick={() => advance(0)}><Phone size={21}/> Pick up</button>
            <button onClick={() => advance(1)}>Skip to why we built this</button>
          </div>
        </section>
        <DemoPhone ringing={step < 0} at={play.at} reply={play.reply} clip={voice.clip} />
        <div className="story-lessons">
          <section tabIndex={-1} ref={node => { chapters.current[0] = node; }} aria-label="Play the call" data-active={step === 0}>
            <PlayCall at={play.at} reply={play.reply} clip={voice.clip} onPick={pick} onAgain={again} onCall={onCall} onSkip={() => advance(1)} />
          </section>
        </div>
      </div>
      <section className="why" ref={node => { panels.current[0] = node; }} tabIndex={-1}>
        <small>Why we built this</small>
        <h2 className="display">You get one shot at the calls that matter.</h2>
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
      <section className="why why-who" ref={node => { panels.current[1] = node; }} tabIndex={-1}>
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
      <section className="story-end" ref={node => { panels.current[2] = node; }} tabIndex={-1}>
        <h2 className="display">Who’s calling<br/>you?</h2>
        <p>{GUIDE.pick} Get a yes for Goa, shut down a fake cop or make up your own call.</p>
        <a href="#calls">Pick your call <Arrow/></a>
        <div aria-hidden="true">{["chaiwala","pm","papa","bua","founder"].map((id,i) =>
          <Character key={id} id={id} size={200} tall={460} style={{left: (10+20*i)+"%",top:[18,4,27,7,19][i]+"%"}}/>)}</div>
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

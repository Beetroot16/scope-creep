import { previews } from "../previews.js";
import { useEffect, useRef, useState } from "react";
import { Character, sceneOf, spot } from "../cast.jsx";
import { findCalls, languageNote, together } from "../format.js";
import { skills, unlocked, trainingPlan } from "../progress.js";
import "../home-extras.css";
import "../catalog.css";
import CallBackdrop from "./CallBackdrop.jsx";
import { setSound, sfx, soundOn } from "../sounds.js";
import { Arrow, Back, Check, Cross, Find, Lock, Phone, Play, Sound, Tokens } from "../ui.jsx";
import Custom from "./Custom.jsx";

const ORDER = ["Warm-up", "Office", "Work", "Family", "Campus", "Friends", "Everyday", "Scams", "Caught", "Marathi"];     // packs not named here come last
const NOTES = {
  "Warm-up": "One easy call to find your voice.",
  Office: "Four calls, in order. Each caller knows what you told the last one.",
  Work: "The rest of the office. Any order.",
  Family: "Ghar ki baat. They know you too well.",
  Campus: "College, where every answer is no.",
  Friends: "Easy to talk to. Hard to convince.",
  Everyday: "Shops, banks and queues. Any order.",
  Scams: "Fake police, fake bank. Give nothing, say no, hang up.",
  Caught: "You did it. Now talk. Honesty scores, excuses do not.",
  Marathi: "One call in Marathi.",
  Yours: "Calls you made. Only you can open them.",
};
const rank = pack => (ORDER.indexOf(pack) + 1) || ORDER.length + 1;

/** The call the player should take next: the first one they can open and have not won. */
function nextUp(scenarios, progress) {
  const open = scenarios.filter(s => unlocked(s, scenarios, progress)).sort((a, b) => rank(a.pack) - rank(b.pack));   // in the order the packs are shown
  return open.find(s => !progress[s.id]?.won) || open[0];
}

/** One call for each calendar day, the same for everyone: any call that is open, but not the warm-up. */
function callOfTheDay(scenarios, progress) {
  const open = scenarios.filter(s => s.pack !== "Warm-up" && unlocked(s, scenarios, progress));
  if (!open.length) return null;
  const now = new Date(), day = `${now.getFullYear()}-${now.getMonth() + 1}-${now.getDate()}`;
  let n = 2166136261;
  for (const ch of day) n = Math.imul(n ^ ch.charCodeAt(0), 16777619) >>> 0;
  return open[n % open.length];
}

/** One, two or three callers, standing in a card. */
function Heads({ scenario, size, tall, eyes, asleep }) {
  const share = [1, 0.78, 0.56][scenario.cast.length - 1];
  return scenario.cast.map((c, i) => (
    <Character key={c.id} id={c.id} size={size * share} tall={tall} eyes={eyes} mood={asleep ? "asleep" : "calm"}
               className={`rise ${spot(scenario.cast, i)}`} style={{ "--i": i }} />
  ));
}

const motion = () => matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth";

function Poster({ scenario: s, scenarios, progress, onPick, daily }) {
  const best = progress[s.id], open = unlocked(s, scenarios, progress);
  const before = !open && scenarios.find(b => b.pack === s.pack && b.level === s.level - 1);
  const label = daily ? "Call of the day" : languageNote(s) || (s.level ? "Level " + s.level : s.pack);
  return (
    <button className="poster" style={sceneOf(s)} disabled={!open} onClick={() => onPick(s)}>
      <span className="poster-art"><Heads scenario={s} size={143} tall={245} eyes={81} asleep={!open} /></span>
      <span className="poster-tag">
        {!open ? <><Lock size={14}/>After {before?.cast[0].name}</> : label}
      </span>
      {best && <span className="poster-score">{best.won && <Check size={14}/>}{best.best}</span>}
      <span className="poster-title"><small>{together(s)}</small><b>{s.title}</b><span className="poster-preview"><span>{previews[s.id] || s.brief}</span></span></span>
      {open && <span className="poster-phone"><Phone size={17}/></span>}
    </button>
  );
}

function Shelf({ title, calls, children, count, note }) {
  const track = useRef(null);
  const [edges,setEdges] = useState({left:false, right:false});
  useEffect(() => {
    const el = track.current;
    function measure() {
      const left = el.scrollLeft > 2, right = el.scrollLeft + el.clientWidth < el.scrollWidth - 2;
      setEdges(old => old.left === left && old.right === right ? old : { left, right });
    }
    const observer = new ResizeObserver(measure);
    observer.observe(el);
    el.addEventListener("scroll",measure);
    return () => { observer.disconnect(); el.removeEventListener("scroll",measure); };
  }, [calls.length]);
  function slide(by) {
    const el = track.current;
    el.scrollBy({left: by * (el.clientWidth - el.firstElementChild.offsetWidth * .6), behavior: motion()});
  }
  return (
    <section className="shelf" id={"pack-" + title} aria-label={title}>
      <div className="shelf-heading">
        <h2>{title}</h2>{count && <small>{count}</small>}
        {(edges.left || edges.right) && <div>
          <button aria-label={"Previous " + title} disabled={!edges.left} onClick={() => slide(-1)}><Back/></button>
          <button aria-label={"More " + title} disabled={!edges.right} onClick={() => slide(1)}><Arrow/></button>
        </div>}
      </div>
      {note && <p>{note}</p>}
      <div className="shelf-track" ref={track}>{children}</div>
    </section>
  );
}

function Feature({ calls, next, today, progress, onPick, onTour, onAbout }) {
  const [index, setIndex] = useState(0);
  const s = calls[index] || next;
  const label = s === next ? !Object.keys(progress).length ? "Start here" : progress[s.id]?.won ? "Call again" : "Next call" :
    s === today ? "Call of the day" : s.pack;
  return (
    <section className="feature" aria-label="Featured calls">
      <div className="feature-scene" key={s.id}>
        <CallBackdrop scenario={s}/>
        <div className="feature-cast ring"><Heads scenario={s} size={296} tall={620} eyes={189}/></div>
      </div>
      <div className="feature-copy" key={"copy" + s.id} aria-live="polite">
        <span className="ringing"><i/>{label}{s.level ? " · Level " + s.level : ""}</span>
        <h1 className="display" data-long={s.title.length > 20 || undefined}>{s.title}</h1>
        <div className="feature-info">{together(s)} <span>·</span> {s.pack} <span>·</span> {s.lang === "mr-IN" ? "Marathi" : languageNote(s) || "Hinglish"}</div>
        <p>{s.goal}</p>
        <div className="feature-actions">
          <button className="feature-pick" onClick={() => onPick(s)}><Phone size={23}/>Pick up</button>
          <button onClick={onTour || onAbout}><Play size={17}/>How to play</button>
        </div>
      </div>
      {calls.length > 1 && <div className="feature-nav">
        {calls.map((call,i) => <button key={call.id} aria-label={"Feature " + call.title} aria-pressed={s===call} onClick={() => setIndex(i)}><i/></button>)}
      </div>}
    </section>
  );
}

export default function Home({ scenarios, progress, notice, account = { needed: false, me: null }, onSignIn, onProfile, onLeaderboard, onPick, onTour, onAbout }) {
  const [sound, setSoundOn] = useState(soundOn);
  const [query, setQuery] = useState("");
  const [searching, setSearching] = useState(false);
  const [browse, setBrowse] = useState(false);
  const root = useRef(null), menu = useRef(null), search = useRef(null);
  const packs = [...new Set(scenarios.map(s => s.pack))].sort((a,b) => rank(a) - rank(b));
  const fresh = !Object.keys(progress).length;
  const next = (fresh && scenarios.find(s => s.id === "pm")) || nextUp(scenarios, progress);
  const today = Object.values(progress).some(p => p.won) ? callOfTheDay(scenarios, progress) : null;
  const skill = skills(account.owner);
  const plan = account.me && trainingPlan(skill, scenarios, progress);
  const found = findCalls(scenarios,query);
  const quick = ["chai","goa","guitar","salary","arrest","kt","crush","cafe","smoking"].map(id => scenarios.find(s => s.id === id)).filter(Boolean);
  const picks = [...new Set([today,...quick])].filter(s => s && (s !== next || s.pack === "Warm-up"));
  const featured = [...new Set([next,...picks])].filter(Boolean).slice(0,4);
  const tile = s => <Poster key={s.id} scenario={s} scenarios={scenarios} progress={progress} daily={s === today} onPick={onPick}/>;
  const toggle = () => { setSound(!sound); setSoundOn(!sound); if (!sound) sfx.tap(); };

  function jump(id) {
    if (id === "pack-Warm-up") id = "pack-Quick picks";
    setBrowse(false);
    setQuery("");
    setSearching(false);
    requestAnimationFrame(() => {
      const target = document.getElementById(id);
      target?.scrollIntoView({behavior:motion(),block:"start"});
      if (id === "custom-call") target?.querySelector("textarea")?.focus({preventScroll:true});
    });
  }

  useEffect(() => {
    function close(e) {
      if (!menu.current?.contains(e.target)) setBrowse(false);
    }
    function escape(e) {
      if (e.key === "Escape") { setBrowse(false); setSearching(false); setQuery(""); }
    }
    document.addEventListener("pointerdown", close);
    document.addEventListener("keydown", escape);
    return () => { document.removeEventListener("pointerdown", close); document.removeEventListener("keydown", escape); };
  }, []);

  return (
    <main className="screen scroll catalog" ref={root} onScroll={e => e.currentTarget.toggleAttribute("data-scrolled",e.currentTarget.scrollTop > 20)}>
      <header className="catalog-bar">
        <a href="#" className="display catalog-logo" aria-label="Scope Creep homepage">Scope Creep</a>
        <div className="catalog-menu" ref={menu}>
          <button aria-expanded={browse} onClick={() => setBrowse(!browse)}>Browse <span>▾</span></button>
          {browse && <div className="catalog-options">
            {packs.map(pack => <button key={pack} onClick={() => jump("pack-" + pack)}>{pack}</button>)}
            <button onClick={() => jump("custom-call")}>Make a call</button>
            {skill.played >= 2 && <button onClick={() => jump("skills")}>Your skills</button>}
            {account.needed && <button onClick={onLeaderboard}>Leaderboard</button>}
            {account.needed && <button onClick={onProfile}>My profile</button>}
            <button onClick={onAbout}>About</button>
            <button onClick={toggle}>{sound ? "Mute sounds" : "Enable sounds"}</button>
          </div>}
        </div>
        <button className="catalog-wide" onClick={() => jump("custom-call")}>Make your own</button>
        {account.needed && <button className="catalog-wide" onClick={onLeaderboard}>Leaderboard</button>}
        <button className="catalog-search" aria-label={searching ? "Close search" : "Search calls"} onClick={() => {
          setQuery(""); setSearching(!searching);
          root.current.scrollTop = 0;
          if (!searching) requestAnimationFrame(() => search.current?.focus());
        }}>{searching ? <Cross/> : <Find/>}</button>
        <button className="catalog-wide" aria-label={sound ? "Turn sounds off" : "Turn sounds on"} aria-pressed={sound} onClick={toggle}><Sound on={sound}/></button>
        {account.me ? <button className="catalog-user" aria-label={"My profile and past calls, " + account.me.name} onClick={onProfile}>
          <Tokens left={account.me.tokens}/><b>{account.me.name?.[0]}</b>
        </button> : account.needed && <button className="catalog-signin" aria-label="Sign in with Google" onClick={onSignIn}>Sign in</button>}
      </header>
      {notice && <p role="status" className="catalog-notice">{notice}</p>}
      {searching && <section className="catalog-results">
        <label><Find/><input ref={search} type="search" aria-label="Search the calls" placeholder="Search calls, people or situations" value={query} onChange={e => setQuery(e.target.value)} maxLength={60}/></label>
        <p role="status">{query.trim() ? found.length ? found.length + (found.length === 1 ? " call found" : " calls found") : "No calls found. Try a different name or make your own call." : "All calls"}</p>
        <div>{(query.trim() ? found : scenarios).map(tile)}</div>
      </section>}
      <div hidden={searching}>
        {next && <Feature calls={featured} next={next} today={today} progress={progress} onPick={onPick} onTour={onTour} onAbout={onAbout}/>}
        {!next && !notice && <p className="catalog-notice" role="status">Loading calls…</p>}
        {plan && <section className="training" aria-label="Your next exercise">
          <div><small>Coach’s pick · {plan.label} · {plan.value}/100</small>
            <h2>{plan.goal}</h2></div>
          <button onClick={() => onPick(plan.call)}>See {plan.call.cast[0].name}’s brief <Arrow size={20}/></button>
        </section>}
        {picks.length > 0 && <Shelf title="Quick picks" calls={picks}>{picks.map(tile)}</Shelf>}
        {packs.filter(pack => pack !== "Warm-up").map(pack => {
          const calls = scenarios.filter(s => s.pack === pack);
          const won = calls.filter(s => progress[s.id]?.won).length;
          return <Shelf key={pack} title={pack} calls={calls} note={NOTES[pack]} count={won + "/" + calls.length}>
            {calls.map(tile)}
          </Shelf>;
        })}
      </div>
      <div className="catalog-extra">
        <div id="custom-call"><Custom onMade={onPick} onSignIn={!account.me ? onSignIn : null}/></div>
        <div>
          {skill.played >= 2 && <section className="skills" id="skills" aria-label="Your skills">
            <h2>Your skills <small>last {skill.played} calls</small></h2>
            <ul>{skill.bars.map(([label,value],i) => <li key={label} style={{"--i":i}}>
              <span>{label}</span>
              <i role="meter" aria-label={label} aria-valuemin={0} aria-valuemax={100} aria-valuenow={value ?? 0}><b style={{width:(value ?? 0)+"%"}}/></i>
              <em>{value ?? "–"}</em>
            </li>)}</ul>
            {skill.played >= 3 && <p className="mastery">{skill.bars.filter(([,v]) => v >= 80).length} skills at 80+ · {skill.bars.filter(([,v]) => v != null).length} measured</p>}
          </section>}
          <button className="about-link" onClick={onAbout}>About Scope Creep <Arrow size={20}/></button>
          <p className="credit">Voices, ears and brains by Sarvam AI.</p>
        </div>
      </div>
    </main>
  );
}

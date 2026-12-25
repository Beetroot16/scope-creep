import { useRef, useState } from "react";
import { Character, sceneOf, spot, tones, u } from "../cast.jsx";
import { findCalls, languageNote, together } from "../format.js";
import { skills, unlocked } from "../progress.js";
import "../home-extras.css";
import "../tutorial.css";
import { setSound, sfx, soundOn } from "../sounds.js";
import { Arrow, Check, Cross, Find, Go, Letters, Lock, Phone, Play, Sound, Tokens, nameSize } from "../ui.jsx";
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
};
const rank = pack => (ORDER.indexOf(pack) + 1) || ORDER.length + 1;
const CREEP = [[0, 0], [-3, 1], [4, 3], [-6, 6], [10, 12]];      // the last word slides off, letter by letter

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

/** One call on the home screen: a card to tap, locked until the level before it is won. */
function Tile({ scenario: s, i, scenarios, progress, onPick }) {
  const best = progress[s.id], open = unlocked(s, scenarios, progress);
  const before = !open && scenarios.find(b => b.pack === s.pack && b.level === s.level - 1);
  return (
    <button className="tile" style={{ ...sceneOf(s), "--i": i }} disabled={!open} onClick={() => onPick(s)}>
      <span className="badge" data-won={best?.won || undefined}>
        {!open ? <><Lock />{before ? `After ${before.cast[0].name}` : null}</> : best ? <>{best.won && <Check size={15} />}{best.best}</> : s.level ? `Level ${s.level}` : <Arrow size={18} />}
      </span>
      {languageNote(s) && <span className="badge language">{languageNote(s)}</span>}
      <span className="what" data-three={s.cast.length > 2 || undefined}>{together(s)}</span>
      <b>{s.title}</b>
      <span className="tile-cast"><Heads scenario={s} size={120} tall={130} asleep={!open} /></span>
    </button>
  );
}

export default function Home({ scenarios, progress, notice, account = { needed: false, me: null }, onSignIn, onProfile, onLeaderboard, onPick, onTour, onAbout }) {
  const [sound, setSoundOn] = useState(soundOn);
  const packs = [...new Set(scenarios.map(s => s.pack))].sort((a, b) => rank(a) - rank(b));
  const jump = pack => document.getElementById("pack-" + pack)?.scrollIntoView({ behavior: "smooth", block: "start" });
  const next = nextUp(scenarios, progress);
  const fresh = !Object.keys(progress).length;
  const today = Object.values(progress).some(p => p.won) ? callOfTheDay(scenarios, progress) : null;      // a new player sees only where to start
  const skill = skills();
  const [query, setQuery] = useState("");
  const searching = query.trim() !== "", found = searching ? findCalls(scenarios, query) : [];
  const box = useRef(null);
  const tile = (s, i) => <Tile key={s.id} scenario={s} i={i} scenarios={scenarios} progress={progress} onPick={onPick} />;
  const lift = () => { if (window.innerWidth < 900) box.current.scrollIntoView({ behavior: "smooth", block: "start" }); };      // on a phone the keyboard covers the lower half
  const toggle = () => { setSound(!sound); setSoundOn(!sound); if (!sound) sfx.tap(); };

  return (
    <main className="screen scroll home" style={tones("cream")}>
      {/* On a phone the two halves follow each other. On a laptop the first stays put beside the second. */}
      <div className="home-side">
      <header className="home-top">
        <h1 className="display logo"><Letters text="Scope" /><br /><Letters text="Creep" from={5} tilt={CREEP} /></h1>
        <div className="tools">
          <button className="round" aria-label={sound ? "Turn sounds off" : "Turn sounds on"} aria-pressed={sound} onClick={toggle}><Sound on={sound} /></button>
          <button className="round" aria-label="What is this, and how does it work?" onClick={onAbout}><b>?</b></button>
        </div>
      </header>
      <p className="pitch">Pick up the calls you dread. Talk your way out, <mark>out loud.</mark></p>
      {account.needed && !account.me && <Go className="signin" onClick={onSignIn}>Sign in with Google to play</Go>}
      {account.me && (
        <button className="mine" onClick={onProfile}>
          <span><b>{account.me.name}</b>My profile and past calls</span>
          <Tokens left={account.me.tokens} />
          <Arrow size={20} />
        </button>
      )}
      {account.needed && <button className="board-link" onClick={onLeaderboard}>Leaderboard <Arrow size={20} /></button>}
      {notice && <p className="notice" role="status">{notice}</p>}

      {next && (
        <button className="hero" style={sceneOf(next)} onClick={() => onPick(next)}>
          <span className="ringing"><i />{fresh ? "Start here" : progress[next.id]?.won ? "Call again" : "Next call"}</span>
          <b className="display hero-name" style={{ fontSize: u(nameSize(together(next), 48)) }}>{together(next)}</b>
          <span className="hero-role">{next.cast[0].role}</span>
          <span className="hero-goal">{next.goal.split(". ")[0].replace(/\.$/, "")}.</span>
          <span className="hero-go">Pick up <Phone size={20} /></span>
          <span className="hero-cast ring"><Heads scenario={next} size={170} tall={380} eyes={92} /></span>
        </button>
      )}

      {fresh && scenarios.length > 0 && (
        <ol className="steps" aria-label="How it works">
          <li><b>1</b>Pick up</li>
          <li><b>2</b>Talk out loud</li>
          <li><b>3</b>Don’t give in</li>
        </ol>
      )}
      {fresh && onTour && (
        <button className="tour-link" onClick={onTour}>
          <i><Play /></i>
          <span>See how a call goes<small>Under a minute, with a voice. Nothing is recorded.</small></span>
          <Arrow size={20} />
        </button>
      )}

      {skill.played >= 2 && (
        <section className="skills" aria-label="Your skills">
          <h2>Your skills <small>last {skill.played} {skill.played === 1 ? "call" : "calls"}</small></h2>
          <ul>
            {skill.bars.map(([label, value], i) => (
              <li key={label} style={{ "--i": i }}>
                <span>{label}</span>
                <i role="meter" aria-label={label} aria-valuemin={0} aria-valuemax={100} aria-valuenow={value ?? 0}><b style={{ width: `${value ?? 0}%` }} /></i>
                <em>{value ?? "–"}</em>
              </li>
            ))}
          </ul>
        </section>
      )}

      </div>

      <div className="home-list">
      {scenarios.length > 0 && (
        <form className="find" role="search" ref={box} onSubmit={e => { e.preventDefault(); document.activeElement?.blur(); }}>
          <Find />
          <input type="search" aria-label="Search the calls" placeholder="Search calls: Mummy, Goa, loan…" value={query} maxLength={60} autoComplete="off" enterKeyHint="search"
                 onFocus={lift} onChange={e => setQuery(e.target.value)} onKeyDown={e => { if (e.key === "Escape") setQuery(""); }} />
          {query && <button type="button" aria-label="Clear the search" onClick={() => { setQuery(""); box.current.querySelector("input").focus(); }}><Cross /></button>}
        </form>
      )}
      {searching && (
        <section className="pack found">
          <p role="status">{found.length ? `${found.length} ${found.length === 1 ? "call" : "calls"} found` : `No call matches “${query.trim()}”. Try a name or a place, or make your own call below.`}</p>
          <div className="tiles">{found.map(tile)}</div>
        </section>
      )}
      {!searching && today && (
        <button className="daily" style={sceneOf(today)} onClick={() => onPick(today)}>
          <span className="ringing"><i />Call of the day</span>
          <b>{today.title}</b>
          <span className="daily-who">{together(today)}</span>
          <span className="daily-go"><Arrow size={18} /></span>
          <span className="daily-cast"><Heads scenario={today} size={120} tall={130} /></span>
        </button>
      )}
      {!searching && packs.length > 2 && (
        <nav className="packs" aria-label="Packs">
          {packs.map(pack => {
            const calls = scenarios.filter(s => s.pack === pack), won = calls.filter(s => progress[s.id]?.won).length;
            return <button key={pack} onClick={() => jump(pack)}>{pack}<small>{won}/{calls.length}</small></button>;
          })}
        </nav>
      )}

      {!searching && packs.map(pack => (
        <section className="pack" key={pack} id={"pack-" + pack}>
          <h2 className="display">{pack}</h2>
          <p>{NOTES[pack] || ""}</p>
          <div className="tiles">
            {scenarios.filter(s => s.pack === pack).map(tile)}
          </div>
        </section>
      ))}

      <Custom onMade={onPick} onSignIn={account.needed && !account.me ? onSignIn : null} />
      {onTour && <button className="about-link" onClick={onTour}>See how a call goes <Arrow size={20} /></button>}
      <button className="about-link second" onClick={onAbout}>What is this, and how does it work? <Arrow size={20} /></button>
      <p className="credit">Voices, ears and brains by Sarvam AI.</p>
      </div>
    </main>
  );
}

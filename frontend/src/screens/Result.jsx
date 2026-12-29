import { useEffect, useRef, useState } from "react";
import { myCall } from "../auth.js";
import { sayBack } from "../api.js";
import { Character, sceneOf, spot } from "../cast.jsx";
import { together } from "../format.js";
import { Again, Back, Arrow, Check, Count, Cross, Go, Mic, Quote, Share } from "../ui.jsx";
import Replay from "./Replay.jsx";
import StoryShare from "./StoryShare.jsx";
import { canShareResult, challengeLink } from "../story.js";
import { HintReview } from "./HintStudy.jsx";
import "../result-extras.css";

/** The moment the game says decided the call (Game._moments): the best thing the player said if they won, the weakest if they lost. */
function turningPoint(turns, turned) {
  const turn = turned && (turns || [])[turned.turn];
  return turn ? { ...turn, ...turned } : null;
}

const VERDICTS = {
  hit: "That's it. Now you have said it once.",
  near: "Close. Say it once more.",
  miss: "That was a different line. Try again.",
};

/** Say the coach's line out loud: one press starts the microphone, the next stops it, and the game says whether that was the line. */
function SayIt({ line, lang }) {
  const [ear, setEar] = useState("off");            // off, on (listening), checking (the server is writing it down)
  const [heard, setHeard] = useState(null);         // { text, match } from the last try
  const [problem, setProblem] = useState("");
  const hearing = useRef(null), bars = useRef(null), alive = useRef(true);

  useEffect(() => {
    alive.current = true;
    return () => { alive.current = false; hearing.current?.stop(); };
  }, []);

  async function say() {
    if (ear === "on" && hearing.current) { setEar("checking"); hearing.current.stop(); }
    if (ear !== "off") return;
    setProblem("");
    setHeard(null);
    setEar("on");
    try {
      const mic = await sayBack(line, level => bars.current?.style.setProperty("--loud", level.toFixed(2)), lang);
      if (!alive.current) return void mic.stop();          // the player left while the browser was asking for the microphone
      hearing.current = mic;
      const answer = await mic.words;
      if (alive.current) setHeard(answer);
    } catch (error) {
      if (alive.current) setProblem(error.message);
    } finally {
      hearing.current = null;
      if (alive.current) setEar("off");
    }
  }

  const grade = !heard || heard.match === null ? null : heard.match >= 0.75 ? "hit" : heard.match >= 0.4 ? "near" : "miss";
  const label = ear === "on" ? "Done" : ear === "checking" ? "Checking…" : !heard ? "Say it out loud" : grade === "hit" ? "Once more" : "Say it again";

  return (
    <div className="sayit" data-ear={ear}>
      <div className="sayit-row">
        <button type="button" className="sayit-go" onClick={say} disabled={ear === "checking"} aria-pressed={ear === "on"}>
          {ear === "on" ? <span className="sayit-bars" ref={bars} aria-hidden="true"><i /><i /><i /></span> : <Mic size={19} />}
          <span>{label}</span>
        </button>
        {ear === "on" && <p className="sayit-hint">Say the line above</p>}
      </div>
      <div className="sayit-out" role="status" aria-live="polite">
        {ear === "off" && heard && (
          <>
            <p className="sayit-heard"><small>You said</small>{heard.text}</p>
            {grade && <p className="sayit-verdict" data-grade={grade}>{grade === "hit" && <span><Check size={14} /></span>}{VERDICTS[grade]}</p>}
          </>
        )}
        {ear === "off" && problem && <p className="sayit-problem">{problem}</p>}
      </div>
    </div>
  );
}

/** The coach's note. */
export const Note = ({ coach }) => (
  <>
    <h2>{coach.headline}</h2>
    <dl>
      {coach.worked && <div className="worked"><dt><span><Check size={15} /></span>What worked</dt><dd>{coach.worked}</dd></div>}
      {coach.missed && <div className="missed"><dt><span><Cross size={15} /></span>What helped least</dt><dd>{coach.missed}</dd></div>}
      {coach.try_saying && <div className="say"><dt><span><Quote size={15} /></span>You could have said</dt><dd>{coach.try_saying}</dd></div>}
    </dl>
  </>
);

const CONFETTI = ["#e8115b", "#2a22e8", "#19c58b", "#fff4d9", "#170a3d", "#ff6a1f"];

/** The result is delivered before the recording and note finish uploading. */
function SaveStatus({ id }) {
  const [state, setState] = useState("saving");
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let gone = false, timer, controller, deadline;
    const delays = [1500, 2500, 4000, 6000, 10000, 15000];
    setState("saving");
    async function check() {
      controller = new AbortController();
      deadline = setTimeout(() => controller.abort(), 6500);
      const saved = await myCall(id, controller.signal).catch(() => null);
      clearTimeout(deadline);
      if (gone) return;
      if (saved?.result) setState("saved");
      else if (delays.length) timer = setTimeout(check, delays.shift());
      else setState("pending");
    }
    timer = setTimeout(check, delays.shift());
    return () => { gone = true; clearTimeout(timer); clearTimeout(deadline); controller?.abort(); };
  }, [id, attempt]);
  return <span role="status" className="save-state" data-state={state}>
    {state === "saved" ? "Saved in My profile." : state === "saving" ? "Saving to My profile…" :
      <>Sync pending. <button onClick={() => setAttempt(n => n + 1)}>Check again</button></>}
  </span>;
}

export default function Result({ scenario, result, coach, next, recording = true, tutorial = false, onTransfer, turns = [], beat = 0, tokens, me, onNext, onAgain, onHarder, onRetry, onBack }) {
  const portrait = useRef(null);
  const [shared, setShared] = useState(false);
  const two = scenario.cast.length > 1, three = scenario.cast.length > 2;
  const stopped = ["harm", "unverified"].includes(result.reason);      // the player spoke of hurting themselves: no score, no stamp, only where to find help
  const gentle = scenario.gentle || stopped;       // a sincere call: nobody gloats and nobody fumes
  const mood = gentle ? (result.won ? "calm" : "beaten") : result.won ? "beaten" : result.reason === "rage" || result.reason === "cut" ? "furious" : "smug";
  const record = !result.practice && result.won && result.score > result.before;
  const turned = turningPoint(turns, result.turned);

  const shareable = canShareResult(scenario, result);
  const link = challengeLink(window.location.origin, scenario.id, result.score);
  async function share() {
    const text = `I got ${result.score} points against ${together(scenario)} on Scope Creep. Beat that: ${link}`;
    try {
      if (navigator.share) await navigator.share({ text });
      else { await navigator.clipboard.writeText(text); setShared(true); }
    } catch { /* the player closed the share sheet */ }
  }

  return (
    <main className="screen scroll result" data-won={result.won || undefined}>
      {result.won && <div className="confetti" aria-hidden="true">{Array.from({ length: 26 }, (_, i) => (
        <i key={i} style={{ "--i": i, "--x": `${(i * 37) % 100}%`, "--c": CONFETTI[i % CONFETTI.length], "--spin": `${(i % 2 ? 1 : -1) * (300 + (i * 53) % 400)}deg`, "--t": `${2.2 + (i % 5) * 0.35}s` }} />
      ))}</div>}

      <button className="round result-back" aria-label="Back to all calls" onClick={onBack}><Back /></button>
      <div className="result-top">
        <div className="porthole" ref={portrait} style={sceneOf(scenario)}>
          {scenario.cast.map((c, i) => (
            <Character key={c.id} id={c.id} size={three ? (i ? 72 : 84) : two ? 104 : 136} tall={190} eyes={three ? (i ? 76 : 62) : two ? 58 + i * 8 : 62} mood={mood} heat={mood === "furious" ? 0.9 : 0}
                       className={`rise ${spot(scenario.cast, i)}`} style={{ "--i": i }} />
          ))}
        </div>
        {!stopped && <span className="stamp display">{result.won ? (gentle ? "You said it" : "You won") : gentle ? "Not yet" : "You lost"}</span>}
      </div>

      <p className="who dots"><span>{together(scenario)}</span><span>{scenario.title}</span></p>
      <h1 className="display verdict">{result.verdict || (result.won ? "You won" : "You lost")}</h1>
      <p className="detail">{result.detail}</p>
      {!stopped && result.practice && <p className="asked"><b>Practice</b> · {Number.isFinite(result.practiceFrom) && <>
        {result.practiceFrom} → {result.score} points. {result.score > result.practiceFrom && <strong>Up {result.score - result.practiceFrom}! </strong>}
      </>}Your best score and campaign stay the same.</p>}
      {!stopped && result.ask?.words > 0 && (
        <p className="asked">You named your number after <b>{result.ask.words} words</b>{result.ask.turn > 1 ? `, on your turn ${result.ask.turn}` : ""}. {result.ask.words <= 25 ? "Straight to it." : result.ask.words >= 70 ? "Get there sooner." : ""}</p>
      )}

      {!stopped && <p className="score">
        <b className="display"><Count to={result.score} /></b>
        <span>points{record && <em>New best</em>}{!record && !result.practice && result.before > 0 && <small>Your best: {result.before}</small>}</span>
      </p>}

      {!stopped && !result.practice && scenario.pack !== "Yours" && typeof result.points === "number" && tokens !== undefined &&
        <p className="asked">Leaderboard score <b>{result.points} / 100</b></p>}
      {shareable && !tutorial && <StoryShare scenario={scenario} score={result.score} won={result.won} deal={result.deal} portrait={portrait} link={link} />}
      {result.skills && <ul className="scam-skills" aria-label="Scam skills">
        {[["recognised", "Spotted the scam"], ["refused", "Refused the request"], ["verified", "Chose an independent check"], ["prompt", "Ended the call promptly"]].map(([key, label]) =>
          <li key={key} data-earned={result.skills[key] || undefined}>
            <span aria-label={result.skills[key] ? "Earned" : "Missed"}>{result.skills[key] ? <Check size={15}/> : <Cross size={15}/>}</span>{label}
          </li>)}
      </ul>}

      {!stopped && me?.id && result.id && <p className="asked">
        {typeof tokens === "number" && <>This call used <b>1 token</b>. You have <b>{tokens} left</b>. </>}
        {recording ? <SaveStatus key={result.id} id={result.id} /> : "Only the score and call statistics are kept."}
      </p>}

      {!stopped && !result.practice && beat > 0 && (
        <p className="dared" data-won={result.score > beat || undefined}>
          {result.score > beat ? `You beat the challenge of ${beat}.` : result.score === beat ? `You matched the challenge of ${beat}. One more point.` : `The challenge was ${beat}. You were ${beat - result.score} short.`}
        </p>
      )}

      {turned && !stopped && (
        <section className="turned" aria-label="The moment it turned">
          <h2>{turned.good ? "What changed their mind" : "Where you lost ground"}</h2>
          <div className="turned-said">
            <p><small>You</small>{turned.said}</p>
            <b className={turned.good ? "up" : "down"}>{turned.text}</b>
          </div>
          {turned.reply && <p className="turned-reply"><small>{turned.from || scenario.cast[0].name}</small>{turned.reply}</p>}
          {turned.why && <p className="turned-why">{turned.why}</p>}
          {!result.won && coach?.try_saying && <p className="turned-try"><small>Try instead</small>{coach.try_saying}</p>}
        </section>
      )}

      {!stopped && <aside className="lesson">
        <section className="coach" aria-live="polite">
          {coach === null ? <p role="status">Coaching is unavailable for this call.</p> : coach === undefined ? <p className="writing">Your coach is writing notes<i>.</i><i>.</i><i>.</i></p> : (
            <>
              <Note coach={coach} />
              {coach.try_saying && <SayIt line={coach.try_saying} lang={coach.lang || scenario.lang} />}
            </>
          )}
        </section>

        <HintReview result={result} turns={turns} scenario={scenario} />
        {onRetry && <div className="review-actions">
          {result.study && onTransfer && <button className="soft" onClick={onTransfer}>Try it with Rohit · Guitar shop <Arrow size={21}/></button>}
          {result.study && next && <button className="soft" onClick={onAgain}>Try a fresh Mehta call <Arrow size={21}/></button>}
          {result.retry && Number.isInteger(result.weakest) && (
            <button className="soft practice" onClick={onRetry}><Again size={21} />Retry turn {result.weakest + 1}<Arrow size={21}/></button>
          )}
          {!scenario.gentle && !result.hard && !result.practice && result.again && onHarder &&
            <button className="soft" onClick={onHarder}>Try a harder version<Arrow size={21}/></button>}
          <Replay scenario={scenario} turns={turns} result={result} me={me} />
        </div>}
      </aside>}

      {!stopped && <div className="more">
        {shareable && <button className="soft" onClick={share}><Share />{shared ? "Copied. Paste it anywhere." : "Send this to a friend"}</button>}
        <button className="soft" onClick={onBack}>All calls</button>
      </div>}

      {stopped ? <Go className="stick" onClick={onBack}>All calls</Go> : next
        ? <Go className="stick" onClick={onNext}>Next call: {next.cast[0].name}</Go>
        : <Go className="stick" onClick={onAgain} icon={<Again />}>{result.study ? "Try a fresh Mehta call" : gentle ? "Try it again" : result.won ? "Call again, beat your score" : "Call again"}</Go>}
    </main>
  );
}

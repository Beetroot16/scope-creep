import { useState } from "react";
import { Character, sceneOf, tones } from "../cast.jsx";
import { names } from "../format.js";
import { Again, Arrow, Check, Count, Cross, Go, Quote, Share } from "../ui.jsx";

const CONFETTI = ["#e8115b", "#2a22e8", "#19c58b", "#fff4d9", "#170a3d", "#ff6a1f"];

export default function Result({ scenario, result, coach, next, onNext, onAgain, onBack }) {
  const [shared, setShared] = useState(false);
  const two = scenario.cast.length > 1;
  const gentle = scenario.gentle;       // a sincere call: nobody gloats and nobody fumes
  const mood = gentle ? (result.won ? "calm" : "beaten") : result.won ? "beaten" : result.reason === "rage" ? "furious" : "smug";
  const record = result.won && result.score > result.before;

  async function share() {
    const text = `${result.verdict} on Scope Creep (${scenario.cast[0].name}, ${result.score} points). Beat that: ${window.location.origin}`;
    try {
      if (navigator.share) await navigator.share({ text });
      else { await navigator.clipboard.writeText(text); setShared(true); }
    } catch { /* the player closed the share sheet */ }
  }

  return (
    <main className="screen scroll result" data-won={result.won || undefined} style={tones(result.won ? "gold" : "ink")}>
      {result.won && <div className="confetti" aria-hidden="true">{Array.from({ length: 26 }, (_, i) => (
        <i key={i} style={{ "--i": i, "--x": `${(i * 37) % 100}%`, "--c": CONFETTI[i % CONFETTI.length], "--spin": `${(i % 2 ? 1 : -1) * (300 + (i * 53) % 400)}deg`, "--t": `${2.2 + (i % 5) * 0.35}s` }} />
      ))}</div>}

      <div className="result-top">
        <div className="porthole" style={sceneOf(scenario)}>
          {scenario.cast.map((c, i) => (
            <Character key={c.id} id={c.id} size={two ? 104 : 136} tall={190} eyes={two ? 58 + i * 8 : 62} mood={mood} heat={mood === "furious" ? 0.9 : 0}
                       className={`rise ${two ? (i ? "second" : "first") : "solo"}`} style={{ "--i": i }} />
          ))}
        </div>
        <span className="stamp display">{result.won ? (gentle ? "You said it" : "You won") : gentle ? "Not yet" : "You lost"}</span>
      </div>

      <p className="who dots"><span>{names(scenario).join(" & ")}</span><span>{scenario.title}</span></p>
      <h1 className="display verdict">{result.verdict || (result.won ? "You won" : "You lost")}</h1>
      <p className="detail">{result.detail}</p>

      <p className="score">
        <b className="display"><Count to={result.score} /></b>
        <span>points{record && <em>New best</em>}{!record && result.before > 0 && <small>Your best: {result.before}</small>}</span>
      </p>

      {coach !== null && (
        <section className="coach" aria-live="polite">
          {coach === undefined ? <p className="writing">Your coach is writing notes<i>.</i><i>.</i><i>.</i></p> : (
            <>
              <h2>{coach.headline}</h2>
              <dl>
                <div className="worked"><dt><span><Check size={15} /></span>What worked</dt><dd>{coach.worked}</dd></div>
                <div className="missed"><dt><span><Cross size={15} /></span>What you missed</dt><dd>{coach.missed}</dd></div>
                <div className="say"><dt><span><Quote size={15} /></span>Next time, try saying</dt><dd>{coach.try_saying}</dd></div>
              </dl>
            </>
          )}
        </section>
      )}

      <div className="more">
        <button className="soft" onClick={share}><Share />{shared ? "Copied. Paste it anywhere." : "Send this to a friend"}</button>
        <button className="soft" onClick={onBack}>All calls</button>
      </div>

      {next
        ? <Go className="stick" onClick={onNext}>Next call: {next.cast[0].name}</Go>
        : <Go className="stick" onClick={onAgain} icon={<Again />}>{gentle ? "Try it again" : result.won ? "Call again, beat your score" : "Call again"}</Go>}
    </main>
  );
}

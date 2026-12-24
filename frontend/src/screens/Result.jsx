import { useState } from "react";
import { names } from "../format.js";

export default function Result({ scenario, result, coach, next, onNext, onAgain, onBack }) {
  const [shared, setShared] = useState(false);

  async function share() {
    const text = `${result.verdict} on Scope Creep (${scenario.cast[0].name}, ${result.score} points). Beat that: ${window.location.origin}`;
    try {
      if (navigator.share) await navigator.share({ text });
      else { await navigator.clipboard.writeText(text); setShared(true); }
    } catch { /* the player closed the share sheet */ }
  }

  return (
    <main id="result">
      <p className="who">{names(scenario).join(" & ")}{result.won ? ": you won" : ": you lost"}</p>
      <h1 className="display" id="verdict">{result.verdict || (result.won ? "You won" : "You lost")}</h1>
      <p id="detail">{result.detail}</p>
      <p className="score"><b>{result.score}</b><span>points</span></p>
      {coach !== null && (
        <div id="coach">
          {coach === undefined ? <p>Your coach is writing notes...</p> : (
            <>
              <h3>{coach.headline}</h3>
              <dl>
                <div><dt>What worked</dt><dd>{coach.worked}</dd></div>
                <div><dt>What you missed</dt><dd>{coach.missed}</dd></div>
                <div><dt>Next time, try saying</dt><dd className="say">{coach.try_saying}</dd></div>
              </dl>
            </>
          )}
        </div>
      )}
      <div className="actions">
        {next
          ? <button className="big-button" onClick={onNext}>Next call: {next.cast[0].name}</button>
          : <button className="big-button" onClick={onAgain}>Call again</button>}
        <button className="quiet-button" onClick={share}>{shared ? "Copied. Paste it anywhere." : "Send this to a friend"}</button>
        <button className="quiet-button" onClick={onBack}>Back to all calls</button>
      </div>
    </main>
  );
}

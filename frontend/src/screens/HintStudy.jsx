import { AccountNav } from "./AccountLayout.jsx";
import { Character } from "../cast.jsx";
import { Arrow } from "../ui.jsx";
import { change } from "../replay.js";
import "./hint-study.css";

export default function HintStudy({ account, mehta, notice, available, onStart, onSignIn, onBack }) {
  const ready = account.checked && account.needed && available && mehta;
  return <main className="screen scroll profile account-gate hint-study">
    <AccountNav page="study" onBack={onBack} />
    <div className="gate-body">
      <div>
        <small className="account-label">Mehta · Optional playtest</small>
        <h1 className="display">Does a hint <br/>stick?</h1>
        <p>Mehta wants a month of work in two days. Negotiate a realistic deadline.</p>
        <p>If you get stuck on your first playtest, a random draw decides who gets a hint. Everyone gets coaching.</p>
        <p>We check your next reply. Come back within seven days and we’ll also compare your opening moves on both calls, before hints appear.</p>
        <p className="study-terms">Both calls are optional and recorded. {account.me?.tokens === null ? "Admin calls use no tokens." : "Each costs 1 token when you pick up."} <a href="/privacy.html" target="_blank" rel="noreferrer">Privacy</a></p>
        {notice && <p role="alert">{notice}</p>}
        {!account.checked ? <p role="status">Checking sign-in…</p> :
          !ready ? <p role="status">This playtest needs the signed-in, recorded version of Scope Creep.</p> :
          !account.me ? <button className="account-action" onClick={onSignIn}>Sign in with Google <Arrow/></button> :
          account.me.tokens === 0 ? <p role="status">You need a token to take part.</p> :
          <button className="account-action" onClick={() => onStart(mehta)}>Join and see the brief <Arrow/></button>}
        <button className="gate-browse" onClick={onBack}>Back to calls</button>
      </div>
      <div className="study-caller" aria-hidden="true">
        <span className="display">Do din. Done?</span>
        <div className="study-portrait">
          <Character id={mehta?.cast[0].id || "pm"} size={326} tall={460} mood="smug" />
        </div>
      </div>
    </div>
  </main>;
}

export function HintReview({ result, turns, scenario, history = false }) {
  const reviews = result.hint_review || [];
  if (!reviews.length && (history || !result.study)) return null;
  return <section className="hint-review">
    {reviews.length > 0 && <h2>After the hint</h2>}
    {reviews.map(({ turn, hint, effect, forward }) => {
      const row = turns[turn - 1];
      const moved = row && row.offerBefore != null && row.offerAfter != null && row.offerBefore !== row.offerAfter;
      return <div className="hint-moment" key={turn}>
        <small>Turn {turn} · {hint}</small>
        {row?.said && <q>{row.said}</q>}
        <b data-forward={forward || undefined}>{moved ? change(scenario, row) :
          forward ? effect?.why || "Your next answer moved the call forward." : "No clear progress on this turn."}</b>
      </div>;
    })}
    {!history && result.study && <p>Thanks for taking part. Within seven days, try Mehta again or negotiate a guitar price with Rohit. We compare your first two answers before any hints. Both are optional recorded calls at the usual token cost.</p>}
  </section>;
}

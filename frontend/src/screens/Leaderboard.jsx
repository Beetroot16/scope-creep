import { useEffect, useState } from "react";
import { leaderboard } from "../auth.js";
import { AccountGate, AccountNav } from "./AccountLayout.jsx";
import { Arrow } from "../ui.jsx";

export default function Leaderboard({ account, notice, onSignIn, onBack }) {
  const me = account.me;
  const [rows, setRows] = useState(null);
  const [problem, setProblem] = useState(false);
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    if (!me) return;
    let gone = false;
    setProblem(false);
    leaderboard().then(data => { if (!gone) setRows(data); }).catch(() => { if (!gone) setProblem(true); });
    return () => { gone = true; };
  }, [me?.id, retry]);

  if (!me) return <AccountGate page="leaderboard" {...{account, notice, onSignIn, onBack}}/>;
  const mine = rows?.find(r => r.me);
  return (
    <main className="screen scroll profile">
      <AccountNav page="leaderboard" onBack={onBack}/>
      <div className="account-grid">
        <div>
          <h1 className="display">Leaderboard</h1>
          <p className="soft-line">Each call is worth up to 100 points. Your best attempt counts. Custom calls and practice retries are excluded.</p>
          {mine ? <section className="rank">
            <div><small>Your rank</small><b className="display">#{mine.place}</b></div>
            <div><small>Points</small><b className="display">{mine.points.toLocaleString("en-IN")}</b></div>
          </section> : rows && <p className="empty">Finish your first call to earn a place.</p>}
          <button className="account-action" onClick={onBack}>Pick your call <Arrow/></button>
        </div>
        <section>
          <h2>All players</h2>
          {problem && <p role="alert">Could not load the scores. <button className="soft" onClick={() => setRetry(n => n+1)}>Try again</button></p>}
          {!rows && !problem && <p role="status">Loading the scores…</p>}
          {rows?.length === 0 && <p className="empty">No scores yet. You could be first.</p>}
          {rows?.length > 0 && (
            <ol className="board">
              {rows.map((r, i) => (
                <li key={i} data-me={r.me || undefined}>
                  <b className="display">{r.place}</b>
                  <span><strong>{r.name}{r.me && " (you)"}</strong><small>{r.won} {r.won === 1 ? "call" : "calls"} won{r.team && " / Made this game"}</small></span>
                  <em>{r.points.toLocaleString("en-IN")}<small> pts</small></em>
                </li>
              ))}
            </ol>
          )}
        </section>
      </div>
    </main>
  );
}

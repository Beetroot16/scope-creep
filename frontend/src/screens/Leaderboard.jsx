import { useEffect, useState } from "react";
import { leaderboard } from "../auth.js";
import { tones } from "../cast.jsx";
import { Back, Go } from "../ui.jsx";
import "../profile.css";

/** Everyone who has played, by their best score on each call added up. */
export default function Leaderboard({ account, notice, onSignIn, onBack }) {
  const me = account.me;
  const [rows, setRows] = useState(null);
  const [problem, setProblem] = useState("");

  useEffect(() => {
    if (me) leaderboard().then(setRows).catch(() => setProblem("Could not load the leaderboard. Go back and try again."));
  }, [me?.id]);

  return (
    <main className="screen scroll profile" style={tones("cream")}>
      <div className="profile-in">
        <div className="top"><button className="round" aria-label="Back to all calls" onClick={onBack}><Back /></button></div>
        <h1 className="display">Leaderboard</h1>
        <p className="soft-line">Your best score on each call, added up. Calls you made yourself do not count.</p>
        {!me && (account.needed && account.checked ? <Go className="signin" onClick={onSignIn}>Sign in with Google to see it</Go> : <p className="soft-line">{notice || "Loading..."}</p>)}
        {problem && <p className="notice" role="alert">{problem}</p>}
        {me && !rows && !problem && <p className="soft-line">Loading the scores...</p>}
        {rows && !rows.some(r => r.me) && <p className="empty">You are not on it yet. Finish one call to get a place.</p>}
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
      </div>
    </main>
  );
}

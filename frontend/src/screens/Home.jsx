import { unlocked } from "../progress.js";
import { names } from "../format.js";

const NOTES = {
  Office: "Four calls. Each one knows what you said on the last.",
  Everyday: "Take these in any order.",
};

export default function Home({ scenarios, progress, notice, account, onSignIn, onSignOut, onPick, onAbout }) {
  const packs = [...new Set(scenarios.map(s => s.pack))];
  return (
    <main id="home">
      <h1 className="display">Scope Creep</h1>
      <p className="pitch">Pick up the calls you dread. Talk your way out, out loud.</p>
      <button className="about-link" onClick={onAbout}>What is this, and how does it work?</button>
      {account.needed && !account.me && <button className="big-button" id="signin" onClick={onSignIn}>Sign in with Google to play</button>}
      {account.me && (
        <p className="account">
          {account.me.name ? `Signed in as ${account.me.name}. ` : `${account.me.email} is not on the testers list yet. Ask the project owner to add it. `}
          <button onClick={onSignOut}>Sign out</button>
        </p>
      )}
      {notice && <p id="notice" role="status">{notice}</p>}
      {packs.map(pack => (
        <section className="pack" key={pack}>
          <h2>{pack}</h2>
          <p>{NOTES[pack] || ""}</p>
          {scenarios.filter(s => s.pack === pack).map(s => {
            const best = progress[s.id], open = unlocked(s, scenarios, progress);
            return (
              <button className="row" key={s.id} disabled={!open} onClick={() => onPick(s)}>
                <span className="face" aria-hidden="true">{s.cast[0].name[0]}</span>
                <span><b>{names(s).join(" and ")}</b><span>{open ? s.title : "Win the call above to unlock"}</span></span>
                <span className="best">{best && <>{best.best}<small>{best.won ? "won" : "lost"}</small></>}</span>
              </button>
            );
          })}
        </section>
      ))}
    </main>
  );
}

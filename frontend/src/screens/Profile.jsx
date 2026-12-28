import { useEffect, useState } from "react";
import { myCall, myCalls, myRecording } from "../auth.js";
import { Character, sceneOf } from "../cast.jsx";
import { countsForProgress, milestones } from "../progress.js";
import { amount, clock, together } from "../format.js";
import { WAYS, setSpokenTo, spokenTo } from "../me.js";
import { Arrow, Check, Tokens } from "../ui.jsx";
import { HintReview } from "./HintStudy.jsx";
import { Note } from "./Result.jsx";
import { AccountGate, AccountNav } from "./AccountLayout.jsx";

const when = time => new Date(time).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
const paid = tokens => (tokens ? `${tokens} ${tokens === 1 ? "token" : "tokens"} used` : "No tokens used");
const titleOf = (call, scenarios) => call.title || scenarios.find(s => s.id === call.scenario)?.title || "A call you made";
function callerOf(call, scenarios) {
  const scenario = scenarios.find(s => s.id === call.scenario);
  return call.caller || (scenario ? together(scenario) : "");
}

/** The meter over one call. Every dot is one thing the player said; the red ones cost them. Pick one to read it. */
function Patience({ turns, name, picked, onPick }) {
  const W = 320, H = 150, left = 26, right = 10, top = 10, bottom = 10;
  const x = i => left + (i * (W - left - right)) / Math.max(1, turns.length - 1), y = meter => top + (1 - meter / 100) * (H - top - bottom);
  const change = i => (i ? turns[i].meter - turns[i - 1].meter : 0);
  const at = turns[picked];
  return (
    <figure className="patience">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${name}, from ${turns[0].meter} at the start to ${turns.at(-1).meter} at the end. Every step is listed in the conversation below.`}>
        {[0, 50, 100].map(n => <g key={n}><line x1={left} x2={W - right} y1={y(n)} y2={y(n)} className="grid" /><text x={left - 6} y={y(n) + 3.5} textAnchor="end">{n}</text></g>)}
        {at && <line x1={x(picked)} x2={x(picked)} y1={top} y2={H - bottom} className="cross" />}
        <polyline points={turns.map((t, i) => `${x(i)},${y(t.meter)}`).join(" ")} />
        {turns.map((t, i) => <circle key={i} cx={x(i)} cy={y(t.meter)} r={i === picked ? 7 : 5} data-lost={change(i) < 0 || undefined} />)}
        {turns.map((t, i) => <rect key={i} x={x(i) - (W - left - right) / Math.max(1, turns.length - 1) / 2} y="0" width={(W - left - right) / Math.max(1, turns.length - 1)} height={H}
                                   onPointerEnter={() => onPick(i)} onClick={() => onPick(i)} />)}
      </svg>
      <figcaption aria-live="polite">
        {!at ? "Pick a dot to see what you said there." : picked === 0 ? `The call began at ${at.meter}.` : <><b>{at.meter} ({change(picked) > 0 ? "+" : ""}{change(picked)})</b> {at.heard ? `You: ${at.heard}` : ""}</>}
      </figcaption>
    </figure>
  );
}

/** One past call: what the result screen showed, how the meter moved, and the whole conversation. */
function PastCall({ me, call, scenarios, onPractice, onBack }) {
  const [shown, setShown] = useState(undefined);         // undefined: loading. null: not kept.
  const [picked, setPicked] = useState(-1);
  const [sound, setSound] = useState("");                // "", "loading", an address, or "none"

  useEffect(() => { myCall(call.id).then(setShown).catch(() => setShown(null)); }, [call.id]);
  useEffect(() => () => { if (sound.startsWith("blob:")) URL.revokeObjectURL(sound); }, [sound]);

  const turns = shown?.turns || [], result = shown?.result;
  const scenario = scenarios.find(s => s.id === call.scenario);
  const link = shown?.practice_link;
  const stopped = ["harm", "unverified"].includes(result?.reason);
  const losses = turns.map((t, i) => ({ ...t, i, by: i ? t.meter - turns[i - 1].meter : 0 })).filter(t => t.by < 0 && t.heard).sort((a, b) => a.by - b.by).slice(0, 3);
  const listen = () => { setSound("loading"); myRecording(me, call.id).then(setSound).catch(() => setSound("none")); };

  return (
    <main className="screen scroll profile">
      <AccountNav page="detail" onBack={onBack}/>
      <div className="profile-in">
        <h1 className="display">{titleOf(call, scenarios)}</h1>
        <p className="soft-line">{[callerOf(call, scenarios), when(call.started_at), call.duration_s != null && clock(call.duration_s), paid(call.play_tokens)].filter(Boolean).join(" / ")}</p>

        {shown === undefined && <p className="soft-line">Loading the call...</p>}
        {shown === null && <p className="empty">The details of this call were not kept. Calls from before profiles existed only have a score.</p>}
        {shown && (
          <>
            {result?.practice && <p className="soft-line">Practice · This attempt doesn’t affect your progress.</p>}
            <section className="ended" data-won={result?.won || undefined}>
              <div><b>{result ? result.verdict || (result.won ? "You won" : "You lost") : "You hung up"}</b><p>{result ? result.detail : "The call ended before there was a result."}</p></div>
              {result && !stopped && <span className="display">{result.score}</span>}
            </section>

            {!stopped && scenario && link?.handle && link.expires * 1000 > Date.now() && Number.isInteger(result?.weakest) &&
              <section>
                <button className="soft" onClick={() => onPractice(scenario, link.handle, result.weakest + 1, result.score)}>
                  Retry turn {result.weakest + 1} <Arrow/>
                </button>
                <p className="soft-line">Practice until {when(link.expires * 1000)}. {me.tokens !== null && "Uses 1 token."}</p>
              </section>}
            {!stopped && turns.length > 1 && <section><h2>{shown.meter}</h2><Patience turns={turns} name={shown.meter} picked={picked} onPick={setPicked} /></section>}

            {!stopped && losses.length > 0 && (
              <section>
                <h2>{shown.kind === "refuse" ? "Where the caller lost their grip" : "Where you lost them"}</h2>
                <ul className="losses">{losses.map(t => <li key={t.i}><b>{t.by}</b><p>{t.heard}{t.lines?.[0] && <small>{t.lines[0].name}: {t.lines[0].text}</small>}</p></li>)}</ul>
              </section>
            )}

            {!stopped && shown.debrief && <section className="coach"><Note coach={shown.debrief} /></section>}

            {!stopped && scenario && result?.hint_review?.length > 0 &&
              <HintReview history result={result} scenario={scenario} turns={turns.slice(1).map((t, i) => ({
                said: t.heard, offerBefore: turns[i].offer, offerAfter: t.offer
              }))} />}

            {turns.length > 0 && (
              <section>
                <h2>The conversation</h2>
                {sound.startsWith("blob:") ? <audio controls autoPlay src={sound} onError={() => setSound("none")} />
                  : sound === "none" ? <p className="soft-line">The recording could not be played.</p>
                  : <button className="soft" onClick={listen} disabled={sound === "loading"}>{sound ? "Loading the recording..." : "Listen to the call"}</button>}
                <ol className="talk">
                  {turns.map((t, i) => (
                    <li key={i}>
                      {t.heard && <p className="you"><small>You</small>{t.heard}</p>}
                      {t.lines?.map((l, n) => <p key={n}><small>{l.name}</small>{l.text}</p>)}
                      {!stopped && <em>{shown.meter} {t.meter}
                        {t.offer != null && shown.kind === "number" && " · " + amount(shown, t.offer)}
                        {t.offer != null && shown.kind === "persuade" && " · " + t.offer + "% convinced"}</em>}
                    </li>
                  ))}
                </ol>
              </section>
            )}
          </>
        )}
      </div>
    </main>
  );
}

/** The player's account: tokens left, levels, and every past call. */
export default function Profile({ account, studyAvailable, scenarios, notice, onSignIn, onSignOut, onPractice, onBack }) {
  const me = account.me;
  const [calls, setCalls] = useState(null);
  const [retry, setRetry] = useState(0);
  const [pending, setPending] = useState(false);
  const [problem, setProblem] = useState("");
  const [open, setOpen] = useState(null);
  const [as, setAs] = useState(spokenTo);

  useEffect(() => {
    if (!me) return;
    setProblem("");
    setPending(false);
    let timer, tries = 0, gone = false;
    const load = () => myCalls().then(all => {
      if (gone) return;
      setCalls(all);
      if (all.some(c => !c.saved && c.reason !== "startup_failed" && Date.now() - Date.parse(c.started_at) < 600000)) {
        if (tries++ < 6) timer = setTimeout(load, 5000);
        else setPending(true);
      }
    }).catch(() => { if (!gone) setProblem("Could not load your calls."); });
    load();
    return () => { gone = true; clearTimeout(timer); };
  }, [me?.id, retry]);

  if (!me) return <AccountGate page="profile" {...{account, notice, onSignIn, onBack}}/>;
  if (open) return <PastCall me={me} onPractice={onPractice} call={open} scenarios={scenarios} onBack={() => setOpen(null)} />;

  const achievements = milestones(calls || []);
  const best = new Map();
  for (const c of calls || []) if (countsForProgress(c)) {
    const old = best.get(c.scenario) || { score: 0, won: false };
    best.set(c.scenario, { score: Math.max(old.score, c.score), won: old.won || c.won });
  }
  const packs = [...new Set(scenarios.map(s => s.pack))].map(pack => ({ pack, all: scenarios.filter(s => s.pack === pack) }))
    .map(p => ({ ...p, played: p.all.filter(s => best.has(s.id)), won: p.all.filter(s => best.get(s.id)?.won).length })).filter(p => p.played.length);

  return (
    <main className="screen scroll profile">
      <AccountNav page="profile" onBack={onBack} onSignOut={onSignOut}/>
      <div className="account-grid">
        <div>
          <small className="account-label">My profile</small>
          <h1 className="display">{me.name}</h1>
          <section className="wallet"><Tokens left={me.tokens} /><p>{me.tokens === null ? "You are an admin, so calls are free." : me.tokens === 0 ? "You have used all your tokens, so you cannot start another call. Your past calls stay here." : "Each call uses 1 token."}</p></section>
          <button className="account-action" onClick={onBack}>Pick your call <Arrow/></button>
          <section>
            <h2 id="as">Callers should talk to you like</h2>
            <div className="ways" role="group" aria-labelledby="as">
              {WAYS.map(([id, name, how]) => <button key={id} aria-pressed={as === id} onClick={() => { setSpokenTo(id); setAs(id); }}><b>{name}</b><small>{how}</small></button>)}
            </div>
          </section>
          {achievements.badges.length > 0 && <section>
            <h2>Personal milestones</h2>
            <p className="soft-line">{achievements.attempts} practice attempts · {achievements.wins} different calls won in verified history</p>
            <ul className="milestones">{achievements.badges.map(b => <li key={b}>{b}</li>)}</ul>
          </section>}
          {studyAvailable && <section className="study-invite">
            <h2>Do hints help?</h2>
            <p className="soft-line">Help test what sticks after a call with Mehta.</p>
            <a href="#hint-study">See the playtest <Arrow/></a>
          </section>}
          {packs.length > 0 && (
            <section>
              <h2>Levels</h2>
              {packs.map(p => (
                <div className="levels" key={p.pack}>
                  <h3>{p.pack}<small>{p.won} of {p.all.length} won</small></h3>
                  <ul>{p.played.map(s => <li key={s.id} data-won={best.get(s.id).won || undefined}>{best.get(s.id).won && <Check size={15} />}<span>{s.title}</span><b>{best.get(s.id).score}</b></li>)}</ul>
                </div>
              ))}
            </section>
          )}
        </div>
        <section className="history">
          <h2>Past calls</h2>
          {pending && <p role="status">Some calls are still syncing. <button className="soft" onClick={() => setRetry(n => n+1)}>Check again</button></p>}
          {problem && <p role="alert">{problem} <button className="soft" onClick={() => setRetry(n => n+1)}>Try again</button></p>}
          {!calls && !problem && <p role="status">Loading your calls…</p>}
          {calls && <>
            {calls.length === 0 && <p className="empty">No calls yet. Pick one and it will be saved here.</p>}
            <ul className="past">
              {calls.map(c => {
                const scenario = scenarios.find(s => s.id === c.scenario);
                return <li key={c.id}>
                  <button disabled={!c.saved} onClick={() => setOpen(c)}>
                    {scenario && <div className="past-face" style={sceneOf(scenario)}><Character id={scenario.cast[0].id} size={62} tall={92} eyes={42}/></div>}
                    <span><b>{titleOf(c, scenarios)}</b><small>{[callerOf(c, scenarios), when(c.started_at), paid(c.play_tokens)].filter(Boolean).join(" / ")}</small>
                      <small>{c.practice && "Practice · "}{c.reason === "startup_failed" ? "Call didn’t start" : c.saved ? c.verdict || "You hung up" : pending || Date.now() - Date.parse(c.started_at) >= 600000 ? "Sync pending" : "Saving…"}</small></span>
                    {c.score != null && !["harm", "unverified", "startup_failed"].includes(c.reason) && <em data-won={c.won || undefined}>{c.won ? "Won" : "Lost"} {c.score}</em>}
                  </button>
                </li>;
              })}
            </ul>
          </>}
        </section>
      </div>
    </main>
  );
}

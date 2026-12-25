import { useEffect } from "react";
import { Character, sceneOf, u } from "../cast.jsx";
import { names } from "../format.js";
import { sfx } from "../sounds.js";
import { Back, Letters, Phone, PhoneDown, nameSize } from "../ui.jsx";
import "../result-extras.css";

/** The situation and the baseline to beat, shown as an incoming call. */
export default function Brief({ scenario, recording, beat = 0, onPickUp, onBack }) {
  const two = scenario.cast.length > 1;
  const title = names(scenario).join(" & ");

  useEffect(() => sfx.ring(), []);       // rings until the player answers or leaves

  // With a keyboard: Enter answers, Escape declines.
  useEffect(() => {
    const key = e => {
      if (e.key === "Escape") onBack();
      else if (e.key === "Enter" && !e.target.closest?.("button")) onPickUp();
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [onBack, onPickUp]);

  return (
    <main className="screen brief" style={sceneOf(scenario)}>
      <div className="top">
        <button className="round" aria-label="Back to all calls" onClick={onBack}><Back /></button>
        <span className="tag dots"><span>{scenario.pack}</span>{scenario.level && <span>Level {scenario.level}</span>}</span>
      </div>

      <div className="brief-head">
        <p className="ringing"><i />{two ? "Incoming situation" : "Incoming call"}</p>
        {beat > 0 && <p className="dare"><b>Challenge</b>Beat {beat} points</p>}
        <h1 className="display" style={{ fontSize: u(nameSize(title)) }}><Letters text={title} /></h1>
        <p className="role dots">{scenario.cast.map(c => <span key={c.id}>{c.role}</span>)}</p>
      </div>

      <div className="stage ring">
        <span className="waves" aria-hidden="true"><i /><i /><i /></span>
        {scenario.cast.map((c, i) => (
          <Character key={c.id} id={c.id} size={two ? 200 : 262} tall={620} eyes={two ? 100 + i * 24 : 112}
                     className={`rise ${two ? (i ? "second" : "first") : "solo"}`} style={{ "--i": i }} />
        ))}
      </div>

      <section className="sheet">
        <p className="situation">{scenario.brief}</p>
        <p className="mission"><small>To win this call</small>{scenario.goal}</p>
        <div className="answer">
          <button className="decline" aria-label="Not now. Back to all calls" onClick={onBack}><PhoneDown size={28} /></button>
          <button className="pickup" onClick={onPickUp}><Phone size={26} /><span>Pick up</span></button>
        </div>
        <p className="fine">
          {scenario.lang === "mr-IN" ? "Talk out loud, in Marathi." : "Talk out loud, Hinglish is fine."} Headphones help.
          {scenario.kind === "refuse" && " This is practice: the caller is the game, playing a scammer."}
          {recording && " This call is recorded (voice and text) so the team can improve the game. Your speech is processed by Sarvam AI."}
        </p>
      </section>
    </main>
  );
}

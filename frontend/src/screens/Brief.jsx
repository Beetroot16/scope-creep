import { useEffect } from "react";
import { Character, sceneOf, spot, u } from "../cast.jsx";
import { languageNote, together } from "../format.js";
import { sfx } from "../sounds.js";
import { Back, Letters, Phone, PhoneDown, nameSize } from "../ui.jsx";
import "../result-extras.css";

/** The situation and the baseline to beat, shown as an incoming call. */
export default function Brief({ scenario, recording, beat = 0, tokens, onPickUp, onBack }) {
  const two = scenario.cast.length > 1, three = scenario.cast.length > 2;
  const title = together(scenario);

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
        <span className="tag dots"><span>{scenario.pack}</span>{scenario.level && <span>Level {scenario.level}</span>}{languageNote(scenario) && <span>{languageNote(scenario)}</span>}</span>
      </div>

      <div className="brief-head">
        <p className="ringing"><i />{three ? "Incoming group call" : two ? "Incoming situation" : "Incoming call"}</p>
        {beat > 0 && <p className="dare"><b>Challenge</b>Beat {beat} points</p>}
        <h1 className="display" style={{ fontSize: u(nameSize(title)) }}><Letters text={title} /></h1>
        <p className="role dots">{scenario.cast.map(c => <span key={c.id}>{c.role}</span>)}</p>
      </div>

      <div className="stage ring">
        <span className="waves" aria-hidden="true"><i /><i /><i /></span>
        {scenario.cast.map((c, i) => (
          <Character key={c.id} id={c.id} size={three ? (i ? 126 : 164) : two ? 200 : 262} tall={620} eyes={three ? (i ? 118 : 96) : two ? 100 + i * 24 : 112}
                     className={`rise ${spot(scenario.cast, i)}`} style={{ "--i": i }} />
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
          {scenario.lang === "mr-IN" ? "Talk out loud, in Marathi." : scenario.lang === "en-IN" ? "Talk out loud, in English." : "Talk out loud, Hinglish is fine."} Headphones help.
          {typeof tokens === "number" && ` This call uses 1 of your ${tokens} ${tokens === 1 ? "token" : "tokens"}.`}
          {scenario.kind === "refuse" && " This is practice: the caller is the game, playing a scammer."}
          {recording && " This call is recorded (voice and text) so the team can improve the game. Your speech is processed by Sarvam AI."}
        </p>
      </section>
    </main>
  );
}

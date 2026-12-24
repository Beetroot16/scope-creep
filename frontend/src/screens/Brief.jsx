import { names } from "../format.js";

/** The situation and the baseline to beat, shown as an incoming call. */
export default function Brief({ scenario, recording, onPickUp, onBack }) {
  return (
    <main id="brief">
      <div>
        <button className="quiet-button back-link" onClick={onBack}>Back to all calls</button>
        <p className="calling">{scenario.cast.length > 1 ? "Incoming situation" : "Incoming call"}</p>
        <h1 className="display" id="caller">{names(scenario).join(" & ")}</h1>
        <p className="role">{scenario.cast.map(c => c.role).join(", ")}</p>
      </div>
      <p className="situation">{scenario.brief}</p>
      <p className="mission"><small>To win this call</small>{scenario.goal}</p>
      <div>
        <button className="big-button" id="pickup" onClick={onPickUp}>Pick up</button>
        {recording && <p className="recorded">This call is recorded (voice and text) so the team can improve the game. Your speech is processed by Sarvam AI.</p>}
      </div>
    </main>
  );
}

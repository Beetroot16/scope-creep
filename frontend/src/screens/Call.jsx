import { amount, clock } from "../format.js";

const TABLE_LABEL = { number: "On the table", persuade: "Convinced", stall: "Time on the line" };

export default function Call({ scenario, call, onHangUp }) {
  const game = call.game || { meter: scenario.meter_start, offer: scenario.open };
  const table = scenario.kind === "number" ? amount(scenario, game.offer)
    : scenario.kind === "persuade" ? `${game.offer || 0}%`
    : `${clock(call.seconds)} / ${clock(scenario.target_s)}`;
  return (
    <main id="call">
      <header><span>{scenario.title}</span><span id="clock">{clock(call.seconds)}</span></header>
      <div>
        <h1 className="display" id="speaker">{call.speaker || scenario.cast[0].name}</h1>
        <p id="status" role="status">{call.status}</p>
      </div>
      <p id="caption" aria-live="polite">{call.caption}</p>
      <p id="heard">{call.heard}</p>
      <div className="stats">
        <div className="table"><span>{TABLE_LABEL[scenario.kind]}</span><b>{table}</b></div>
        <div>
          <div className="meter-label"><span>{scenario.meter}</span><span>{game.meter}</span></div>
          <div className="meter"><i style={{ width: game.meter + "%" }} /></div>
        </div>
        <button className="big-button" id="hangup" style={{ "--loud": call.loud }} onClick={onHangUp}>Hang up</button>
      </div>
    </main>
  );
}

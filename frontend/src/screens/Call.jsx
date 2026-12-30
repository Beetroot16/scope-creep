import CallBackdrop from "./CallBackdrop.jsx";
import { useEffect, useRef, useState } from "react";
import { Character, heatFor, moodFor, spot } from "../cast.jsx";
import { amount, clock, moodColour } from "../format.js";
import { Bulb, Flag, Mic, MicOff, PhoneDown, Send, Words } from "../ui.jsx";
import Intro, { waiting } from "./Intro.jsx";

/** What is on the table, where it started, and where it has to get to. */
function goalOf(scenario, game, seconds) {
  if (scenario.kind === "number") {
    const high = scenario.better === "high";
    return {
      label: "On the table", now: amount(scenario, game.offer), need: amount(scenario, scenario.target) + (high ? " or more" : " or less"),
      done: (game.offer - scenario.open) / (scenario.target - scenario.open),
    };
  }
  if (scenario.kind === "persuade") return { label: "Convinced", now: `${game.offer || 0}%`, need: "a yes", done: (game.offer || 0) / 100 };
  if (scenario.kind === "refuse") return { label: "Status", now: game.disclosed ? "Gave in" : "On guard", need: "to say no, then hang up", done: 1 - game.meter / scenario.meter_start };
  return { label: "Active time", now: clock(seconds), need: clock(scenario.target_s), done: seconds / scenario.target_s };
}

/**
 * The call. `intro`, if given, is how it begins: { recording, tokens, beat, onStart, onCancel }.
 * Until the call has begun the situation floats over this screen (see Intro.jsx).
 */
export default function Call({ scenario, call, onHangUp, intro = null }) {
  const before = waiting(intro, call);
  const game = call.game || { meter: scenario.meter_start, offer: scenario.open };
  const seconds = scenario.kind === "stall" ? game.elapsed || 0 : call.seconds;
  const goal = goalOf(scenario, game, seconds);
  const paused = call.paused;      // the browser paused the sound: nothing is heard, either way, until a tap
  const action = paused || call.phase === "retry" || (call.phase === "talking" && call.interruptible && !call.muted);
  const done = Math.max(0, Math.min(1.18, goal.done || 0));
  const who = scenario.cast.find(c => c.id === call.who) || scenario.cast.find(c => c.name === call.speaker) || scenario.cast[0];
  const two = scenario.cast.length > 1, three = scenario.cast.length > 2;
  const mine = call.phase === "listening" || call.phase === "missed";

  // When the meter moves, say by how much, and let the caller react.
  const last = useRef(game.meter);
  const [jolt, setJolt] = useState(null);         // { by, n }
  useEffect(() => {
    const by = game.meter - last.current;
    last.current = game.meter;
    if (by) setJolt(old => ({ by, n: (old?.n || 0) + 1 }));
  }, [game.meter]);

  const scam = scenario.kind === "refuse";      // the meter is the caller's hold on you: down is good
  const worse = jolt && (scam ? jolt.by > 0 : jolt.by < 0);
  const kick = jolt ? (worse ? "down" : "up") + (jolt.n % 2) : undefined;     // restarts the reaction each time

  const status = paused ? "Sound is paused" : {
    connecting: "Connecting…",
    talking: `${who.name} is talking`,
    listening: call.muted ? "You are muted" : "Your turn. Speak.",
    missed: call.muted ? "You are muted" : "Missed that. Say it again.",
    sending: "Sending…",
    retry: "Answer saved",
    thinking: `${who.name} is thinking…`,
    leaving: "You hung up",
  }[call.phase] || "";
  const state = before ? "ringing" : { connecting: "ringing", talking: "idle", listening: "listening", missed: "listening", sending: "thinking", thinking: "thinking" }[call.phase] || "idle";
  const length = call.caption.length;
  const hint = mine && call.nudge;
  const sawHint = call.sawHint;
  useEffect(() => {
    if (!hint || !sawHint) return;
    let frame;
    const confirm = () => {
      cancelAnimationFrame(frame);
      if (!document.hidden) frame = requestAnimationFrame(() => {
        frame = requestAnimationFrame(() => { if (!document.hidden) sawHint(game.turn); });
      });
    };
    confirm();
    document.addEventListener("visibilitychange", confirm);
    return () => {
      cancelAnimationFrame(frame);
      document.removeEventListener("visibilitychange", confirm);
    };
  }, [game.turn, hint, sawHint]);

  return (
    <main className="screen call" ref={call.stage} data-phase={call.phase} data-hint={hint ? "" : undefined} data-low={(game.meter < 25 && !game.safety && !scenario.gentle && !scam) || undefined} data-scam={scam || undefined} data-intro={before || undefined}>
      <div className="call-place"><CallBackdrop scenario={scenario} /></div>
      <header className="call-top"><span>{scenario.title}</span>{!before && scenario.kind !== "stall" && <span className="clock">{clock(seconds)}</span>}</header>

      <div className="meter" data-jolt={kick}>
        <div className="meter-label">
          <span>{scenario.meter}</span>
          <b>{game.meter}{jolt && <i key={jolt.n} className={worse ? "down" : "up"}>{jolt.by > 0 ? "+" : "−"}{Math.abs(jolt.by)}</i>}</b>
        </div>
        <div className="meter-bar" role="meter" aria-label={scenario.meter} aria-valuemin={0} aria-valuemax={100} aria-valuenow={game.meter}>
          <i style={{ width: game.meter + "%", background: moodColour(scam ? 100 - game.meter : game.meter) }} />
        </div>
      </div>

      <div className="goal">
        <div className="goal-row">
          <span><small>{goal.label}</small><b className="display" key={goal.now.length > 5 ? "" : goal.now}>{goal.now}</b></span>
          <span className="need"><small>You need</small><b>{goal.need}</b></span>
        </div>
        <div className="goal-line" aria-hidden="true"><i style={{ width: `${done * 84}%` }} /><em data-reached={done >= 1 || undefined}><Flag /></em></div>
      </div>

      <div className="says" aria-live="polite">
        {call.caption
          ? <p className="bubble" key={call.caption} style={two ? { "--tail": { first: "30%", second: "70%", lead: "50%", left: "18%", right: "82%" }[spot(scenario.cast, scenario.cast.indexOf(who))] } : undefined} data-long={length > 110 ? 2 : length > 70 ? 1 : undefined}><small>{call.speaker}</small><Words text={call.caption} /></p>
          : <p className="dialling">Ringing<i>.</i><i>.</i><i>.</i></p>}
      </div>

      <div className="stage" data-jolt={kick}>
        {scenario.cast.map((c, i) => {
          const active = c.id === who.id;
          return <Character key={c.id} id={c.id} size={three ? (i ? 132 : 164) : two ? 214 : 318} tall={560} eyes={three ? (i ? 132 : 112) : two ? 124 + i * 16 : 150}
                            mood={moodFor(game.meter, game.safety || scenario.gentle)} heat={heatFor(game.meter, game.safety || scenario.gentle)} speaking={active && call.phase === "talking"} state={active ? state : "idle"}
                            className={`${spot(scenario.cast, i)} ${two && !active ? "aside" : ""}`} />;
        })}
      </div>

      <div className="hint-slot" role="status" aria-atomic="true">
        {hint && <p className="nudge" key={game.turn}><strong><Bulb />Hint</strong> {hint}</p>}
      </div>
      {!hint && call.heard && <p className="heard" key={call.heard}><small>You</small>{call.heard}</p>}

      {intro && <Intro scenario={scenario} call={call} intro={intro} />}

      {!before && <div className="dock" data-action={action || undefined} data-paused={paused || undefined} data-mine={(mine && !paused) || undefined} data-muted={call.muted || undefined}>
        <button className="dock-mic" aria-label={call.muted ? "Unmute your microphone" : "Mute your microphone"} title={call.muted ? "Unmute" : "Mute"} onClick={() => call.mute?.()}>{call.muted ? <MicOff /> : <Mic />}</button>
        <span className="bars" aria-hidden="true">{[0.5, 0.85, 1, 0.7, 0.95, 0.6].map((k, i) => <i key={i} style={{ "--k": k }} />)}</span>
        <span className="dock-status" role="status">{status}</span>
        {action && (paused
          ? <button className="dock-action" onClick={call.resume}>Tap to continue</button>
          : call.phase === "retry"
          ? <button className="dock-action" onClick={call.retry}>Retry</button>
          : <button className="dock-action" onClick={call.interrupt}>Talk now</button>)}
        {mine && !paused && <button className="dock-send" aria-label="Done speaking, send" title="Done speaking, send" onClick={() => call.send?.()}><Send /></button>}
        <button className="hangup" aria-label="Hang up" onClick={onHangUp} disabled={call.phase === "leaving"}><PhoneDown size={26} />{scam && <b>Hang up</b>}</button>
      </div>}
    </main>
  );
}

import { useEffect, useRef, useState } from "react";
import { myRecording } from "../auth.js";
import { change, playingTurn } from "../replay.js";
import { moodColour } from "../format.js";
import { Arrow, Back, Play, Sound } from "../ui.jsx";

function Recording({ result, me, current, audio, onMove }) {
  const [src, setSrc] = useState(null);
  const [status, setStatus] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!attempt) return;
    let disposed = false, url;
    setStatus("Loading…");
    myRecording(me, result.id).then(address => {
      if (disposed) return URL.revokeObjectURL(address);
      url = address;
      setSrc(url);
      setStatus("");
    }).catch(() => { if (!disposed) setStatus("Recording unavailable. It may still be saving."); });
    return () => { disposed = true; if (url) URL.revokeObjectURL(url); };
  }, [attempt, me.id, result.id]);

  if (!src) return <div className="review-audio">
    <button className="soft" disabled={status === "Loading…"} onClick={() => setAttempt(attempt + 1)}>
      <Sound on />{attempt ? "Reload recording" : "Load recording"}
    </button>
    {status && <p role="status">{status}</p>}
  </div>;

  return <audio controls ref={audio} src={src} aria-label="Call recording"
    onLoadedMetadata={e => { if (current > 1) e.target.currentTime = result.timings.find(mark => mark.turn === current)?.at ?? 0; }}
    onError={() => { setSrc(null); setStatus("This recording could not play."); }}
    onTimeUpdate={e => { if (!e.target.paused) onMove(playingTurn(result.timings, e.target.currentTime)); }} />;
}

export default function Replay({ scenario, turns, result, me }) {
  const [open, setOpen] = useState(false);
  const [current, setCurrent] = useState(1);
  const audio = useRef(null), panel = useRef(null);
  useEffect(() => {
    if (!open || !panel.current) return;
    const rect = panel.current.getBoundingClientRect();
    if (rect.top < 0 || rect.bottom > window.innerHeight) {
      const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      panel.current.scrollIntoView({ block: rect.height > window.innerHeight ? "start" : "center", behavior: reduced ? "instant" : "smooth" });
    }
  }, [open]);
  const row = turns[current - 1];

  function seek(n) {
    if (!turns[n - 1]) return;
    setCurrent(n);
    const mark = result.timings?.find(m => m.turn === n);
    if (audio.current) {
      if (mark) audio.current.currentTime = mark.at;
      else audio.current.pause();
    }
  }

  if (!row) return null;
  return <section ref={panel} className="review" aria-label="Call replay">
    <button className="review-toggle" aria-expanded={open} onClick={() => setOpen(!open)}>
      <Play size={21}/>{open ? "Close replay" : "Replay the call"}
      <span>{turns.length} {turns.length === 1 ? "turn" : "turns"}</span>
    </button>
    {open && <div className="review-body">
      <div className="review-step">
        <button className="round" aria-label="Previous turn" disabled={current === 1} onClick={() => seek(current - 1)}><Back /></button>
        <label>Turn {current} of {turns.length}
          <input aria-label="Turn" type="range" min={1} max={turns.length} disabled={turns.length < 2}
            value={current} onChange={e => seek(Number(e.target.value))} />
        </label>
        <button className="round" aria-label="Next turn" disabled={current === turns.length} onClick={() => seek(current + 1)}><Arrow /></button>
      </div>
      {me && result.timings?.length > 0 && <Recording me={me} result={result} current={current} audio={audio} onMove={setCurrent} />}
      <div className="review-state">
        <span>{scenario.meter} {row.before} → {row.after}</span><b>{change(scenario, row)}</b>
        <div aria-hidden="true"><i style={{ width: row.after + "%", background: moodColour(scenario.kind === "refuse" ? 100 - row.after : row.after) }} /></div>
      </div>
      <div className="review-words" key={current} aria-live="polite">
        {current === 1 && result.opening?.map((l, i) => <p key={i}><small>{l.name}</small>{l.text}</p>)}
        <p className="review-me"><small>You</small>{row.said}</p>
        {row.lines?.map((l, i) => <p key={i}><small>{l.name}</small>{l.text}</p>)}
        {row.lines?.length === 0 && <p>Call ended before a reply.</p>}
      </div>
    </div>}
  </section>;
}

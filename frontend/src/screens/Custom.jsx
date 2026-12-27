import { useEffect, useRef, useState } from "react";
import { listen, makeCall } from "../api.js";
import { Character, PANTRY_FOODS, castOf, tones } from "../cast.jsx";
import { Phone } from "../ui.jsx";
import "../custom.css";

const MicIcon = () => (
  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <rect x="9" y="3" width="6" height="11" rx="3" fill="currentColor" /><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21" />
  </svg>
);

/** Make your own call: say who is calling and why, pick what they are made of, and play it. onSignIn is given while the player still has to sign in. */
export default function Custom({ onMade, onSignIn }) {
  const [text, setText] = useState("");
  const [food, setFood] = useState(PANTRY_FOODS[0].key);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const [ear, setEar] = useState("off");                // off, on (listening), writing (the server is writing it down)
  const hearing = useRef(null), bars = useRef(null), active = useRef(false);

  useEffect(() => {
    active.current = true;
    return () => { active.current = false; hearing.current?.stop(); };
  }, []);

  /** Say it instead of typing it: one press starts the microphone, the next one stops it and the words land in the box. */
  async function say() {
    if (onSignIn) return onSignIn();
    if (ear === "on" && hearing.current) { setEar("writing"); hearing.current.stop(); }
    if (ear !== "off") return;
    setProblem("");
    setEar("on");
    try {
      const heard = hearing.current = await listen(level => bars.current?.style.setProperty("--loud", level.toFixed(2)));
      if (!active.current) return void heard.stop();
      const words = await heard.words;
      setText(was => ((was.trim() ? was.trim() + " " : "") + words).slice(0, 300));
    } catch (error) {
      setProblem(error.message);
    } finally {
      hearing.current = null;
      setEar("off");
    }
  }

  async function make(event) {
    event.preventDefault();
    if (onSignIn) return onSignIn();
    if (busy || ear !== "off" || text.trim().length < 4) return setProblem("Say who is calling and what they want.");
    setBusy(true);
    setProblem("");
    try {
      const scenario = await makeCall(text.trim(), food);
      if (active.current) onMade(scenario);
    } catch (error) {
      setProblem(error.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="own" onSubmit={make}>
      <h2 className="display">Make your own call</h2>
      <p className="own-note">Who do you dread hearing from? Say it in a line and we will put them on the phone.</p>
      <label className="sr" htmlFor="own-text">The situation</label>
      <div className="own-say" data-ear={ear}>
        <textarea id="own-text" rows={2} maxLength={300} value={text} disabled={busy || ear !== "off"} onChange={e => setText(e.target.value)}
                  placeholder={ear === "on" ? "Listening… say who is calling and what they want." : ear === "writing" ? "Writing it down…" : "My landlord wants Rs 3,000 more rent…"} />
        <button type="button" className="own-mic" onClick={say} disabled={busy || ear === "writing"} aria-pressed={ear === "on"}
                aria-label={ear === "on" ? "Stop listening" : "Say it instead of typing"}>
          {ear === "on" ? <span className="own-bars" ref={bars}><i /><i /><i /></span> : <MicIcon />}
          <span>{ear === "on" ? "Done" : ear === "writing" ? "Writing…" : "Say it"}</span>
        </button>
      </div>
      <p className="own-pick" id="own-pick">Pick your caller</p>
      <div className="own-foods" role="radiogroup" aria-labelledby="own-pick">
        {PANTRY_FOODS.map(({ key, food: name }) => (
          <button type="button" key={key} role="radio" aria-checked={food === key} disabled={busy} onClick={() => setFood(key)}>
            <span className="own-mug" style={tones(castOf(`own-${key}-0`).screen)}><Character id={`own-${key}-0`} size={64} tall={80} eyes={30} /></span>
            <small>{name}</small>
          </button>
        ))}
      </div>
      {problem && <p className="own-problem" role="alert">{problem}</p>}
      <button className="own-go" disabled={busy}>
        {busy ? <span>Writing your caller<i>.</i><i>.</i><i>.</i></span> : <><Phone size={22} /><span>Get them on the line</span></>}
      </button>
    </form>
  );
}

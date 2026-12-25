import { useState } from "react";
import { makeCall } from "../api.js";
import { Character, PANTRY_FOODS, castOf, tones } from "../cast.jsx";
import { Phone } from "../ui.jsx";
import "../custom.css";

/** Make your own call: say who is calling and why, pick what they are made of, and play it. */
export default function Custom({ onMade }) {
  const [text, setText] = useState("");
  const [food, setFood] = useState(PANTRY_FOODS[0].key);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  async function make(event) {
    event.preventDefault();
    if (busy || text.trim().length < 4) return setProblem("Say who is calling and what they want.");
    setBusy(true);
    setProblem("");
    try {
      onMade(await makeCall(text.trim(), food));
    } catch (error) {
      setProblem(error.message === "Failed to fetch" ? "The game server is not answering. Is it running?" : error.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="own" onSubmit={make}>
      <h2 className="display">Make your own call</h2>
      <p className="own-note">Who do you dread hearing from? Say it in a line and we will put them on the phone.</p>
      <label className="sr" htmlFor="own-text">The situation</label>
      <textarea id="own-text" rows={2} maxLength={300} value={text} disabled={busy} onChange={e => setText(e.target.value)}
                placeholder="My landlord wants Rs 3,000 more rent…" />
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

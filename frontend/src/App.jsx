import { useEffect, useState } from "react";
import { loadCalls } from "./api.js";
import { moodColour } from "./format.js";
import { carryFor, nextLevel, readProgress, writeProgress } from "./progress.js";
import { useCall } from "./useCall.js";
import Home from "./screens/Home.jsx";
import Brief from "./screens/Brief.jsx";
import Call from "./screens/Call.jsx";
import Result from "./screens/Result.jsx";

export default function App() {
  const [scenarios, setScenarios] = useState([]);
  const [recording, setRecording] = useState(false);
  const [progress, setProgress] = useState(readProgress);
  const [screen, setScreen] = useState("home");        // home, brief, call, result
  const [scenario, setScenario] = useState(null);
  const [result, setResult] = useState(null);
  const [coach, setCoach] = useState(undefined);        // undefined: being written. null: none.
  const [notice, setNotice] = useState("");

  useEffect(() => {
    loadCalls()
      .then(data => { setScenarios(data.scenarios); setRecording(data.recording); })
      .catch(() => setNotice("Could not load the calls. Check that the game server is running, then reload."));
  }, []);

  function save(id, change) {
    setProgress(old => {
      const before = old[id] || { best: 0, won: false, carry: "" };
      const updated = { ...old, [id]: change(before) };
      writeProgress(updated);
      return updated;
    });
  }

  const call = useCall({
    onResult(r) {
      save(scenario.id, p => ({ best: Math.max(p.best, r.score), won: p.won || r.won, carry: r.carry || p.carry }));
      setResult(r);
      setCoach(undefined);
      setScreen("result");
    },
    onCoach(note) {
      setCoach(note);
      if (note?.carry) save(scenario.id, p => ({ ...p, carry: [p.carry, note.carry].filter(Boolean).join(" ") }));
    },
    onDropped(message) {
      setNotice(message);
      setScreen("home");
    },
  });

  function open(s) {
    setScenario(s);
    setNotice("");
    setScreen("brief");
  }

  function pickUp() {
    setScreen("call");
    call.start(scenario, carryFor(scenario, scenarios, progress));
  }

  function home() {
    call.hangUp();
    setScreen("home");
  }

  // The page colour follows the screen, and during a call it follows the meter.
  useEffect(() => {
    const colours = {
      home: ["var(--blue)", "var(--cream)"],
      brief: ["var(--gold)", "var(--ink)"],
      call: [moodColour(call.game?.meter ?? 60), "var(--ink)"],
      result: result?.won ? ["var(--gold)", "var(--ink)"] : ["var(--rani)", "var(--cream)"],
    }[screen];
    document.documentElement.style.setProperty("--bg", colours[0]);
    document.documentElement.style.setProperty("--fg", colours[1]);
  }, [screen, call.game?.meter, result]);

  useEffect(() => window.scrollTo(0, 0), [screen]);

  if (screen === "brief") return <Brief scenario={scenario} recording={recording} onPickUp={pickUp} onBack={home} />;
  if (screen === "call") return <Call scenario={scenario} call={call} onHangUp={home} />;
  if (screen === "result") {
    const next = result.won ? nextLevel(scenario, scenarios, progress) : null;
    return <Result scenario={scenario} result={result} coach={coach} next={next}
                   onNext={() => open(next)} onAgain={() => open(scenario)} onBack={home} />;
  }
  return <Home scenarios={scenarios} progress={progress} notice={notice} onPick={open} />;
}

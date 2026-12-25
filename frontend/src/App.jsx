import { useEffect, useState } from "react";
import { loadCalls } from "./api.js";
import { connect, signIn, signOut, whoAmI } from "./auth.js";
import { moodColour } from "./format.js";
import { carryFor, nextLevel, readProgress, writeProgress } from "./progress.js";
import { useCall } from "./useCall.js";
import Home from "./screens/Home.jsx";
import Brief from "./screens/Brief.jsx";
import Call from "./screens/Call.jsx";
import Result from "./screens/Result.jsx";
import About from "./screens/About.jsx";

export default function App() {
  const [scenarios, setScenarios] = useState([]);
  const [recording, setRecording] = useState(false);
  const [progress, setProgress] = useState(readProgress);
  const [screen, setScreen] = useState(() => window.location.hash === "#about" ? "about" : "home");   // home, about, brief, call, result
  const [scenario, setScenario] = useState(null);
  const [result, setResult] = useState(null);
  const [coach, setCoach] = useState(undefined);        // undefined: being written. null: none.
  const [notice, setNotice] = useState("");
  const [account, setAccount] = useState({ needed: false, me: null });      // guests on a public link need none

  useEffect(() => {
    loadCalls()
      .then(data => {
        setScenarios(data.scenarios);
        setRecording(data.recording);
        if (!data.signin) return;
        const failed = new URLSearchParams(window.location.search).get("error_description");
        if (failed) setNotice("Google sign-in did not work: " + failed);
        connect(data.signin);
        setAccount({ needed: true, me: null });
        whoAmI().then(me => setAccount({ needed: true, me })).catch(() => setNotice("Could not check who is signed in. Reload the page to try again."));
      })
      .catch(() => setNotice("The game server is not online right now, so calls cannot be played from this page. You can still read what the game is."));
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

  const startSignIn = () => signIn().catch(() => setNotice("Could not open Google sign-in. Try again."));
  const leave = () => signOut().then(() => setAccount({ needed: true, me: null }));

  function open(s) {
    if (account.needed && !account.me) return startSignIn();
    if (account.needed && !account.me.name) return window.scrollTo(0, 0);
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

  // The about page has its own address (#about), so it can be shared directly.
  useEffect(() => {
    const wanted = screen === "about" ? "#about" : "";
    if (window.location.hash !== wanted) window.history.replaceState(null, "", window.location.pathname + wanted);
  }, [screen]);

  // The page colour follows the screen, and during a call it follows the meter.
  useEffect(() => {
    const colours = {
      home: ["var(--blue)", "var(--cream)"],
      about: ["var(--cream)", "var(--ink)"],
      brief: ["var(--gold)", "var(--ink)"],
      call: [moodColour(call.game?.meter ?? 60), "var(--ink)"],
      result: result?.won ? ["var(--gold)", "var(--ink)"] : ["var(--rani)", "var(--cream)"],
    }[screen];
    document.documentElement.style.setProperty("--bg", colours[0]);
    document.documentElement.style.setProperty("--fg", colours[1]);
  }, [screen, call.game?.meter, result]);

  useEffect(() => { window.scrollTo(0, 0); }, [screen]);      // braces: Chrome returns a promise here, which React would call

  if (screen === "about") return <About onBack={home} />;
  if (screen === "brief") return <Brief scenario={scenario} recording={recording} onPickUp={pickUp} onBack={home} />;
  if (screen === "call") return <Call scenario={scenario} call={call} onHangUp={home} />;
  if (screen === "result") {
    const next = result.won ? nextLevel(scenario, scenarios, progress) : null;
    return <Result scenario={scenario} result={result} coach={coach} next={next}
                   onNext={() => open(next)} onAgain={() => open(scenario)} onBack={home} />;
  }
  return <Home scenarios={scenarios} progress={progress} notice={notice} account={account} onSignIn={startSignIn} onSignOut={leave} onPick={open} onAbout={() => setScreen("about")} />;
}

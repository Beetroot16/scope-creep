import { useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { loadCalls } from "./api.js";
import { connect, myCalls, problem, signIn, signOut, whoAmI } from "./auth.js";
import { carryFor, mergeCalls, nextLevel, noteCall, readProgress, writeProgress } from "./progress.js";
import { sfx } from "./sounds.js";
import { useCall } from "./useCall.js";
import Home from "./screens/Home.jsx";
import Call from "./screens/Call.jsx";
import Result from "./screens/Result.jsx";
import About from "./screens/About.jsx";
import CastSheet from "./screens/CastSheet.jsx";
import Profile from "./screens/Profile.jsx";
import Leaderboard from "./screens/Leaderboard.jsx";
import Landing from "./screens/Landing.jsx";
import Tutorial from "./screens/Tutorial.jsx";
import Elsewhere, { insideApp } from "./screens/Elsewhere.jsx";

const PAGES = { "#calls": "home", "#about": "about", "#cast": "cast", "#profile": "profile", "#leaderboard": "leaderboard", "#tour": "tour" };      // screens with their own address
const RETURN_PAGE = "scopecreep.returnPage";
const still = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
/**
 * A challenge link is /?call=<id>&beat=<score>. It is read once, taken out of the address, and kept for this tab,
 * so it survives the trip to Google and back when the player has to sign in first.
 */
function challenge() {
  const asked = new URLSearchParams(window.location.search);
  if (asked.get("call")) {
    try { sessionStorage.setItem("scopecreep.challenge", JSON.stringify({ id: asked.get("call"), beat: Math.max(0, Math.round(Number(asked.get("beat")) || 0)) })); } catch { /* private mode */ }
    asked.delete("call");
    asked.delete("beat");
    const rest = asked.toString();
    window.history.replaceState(null, "", window.location.pathname + (rest ? "?" + rest : "") + window.location.hash);
  }
  try { return JSON.parse(sessionStorage.getItem("scopecreep.challenge")); } catch { return null; }
}

// Keep shared calls and the return from Google on the play path.
function entryScreen() {
  if (PAGES[location.hash]) return PAGES[location.hash];
  const asked = new URLSearchParams(location.search);
  if (asked.has("call")) return "home";
  if (["code", "error", "error_description"].some(key => asked.has(key)) || location.hash.includes("access_token")) {
    try {
      const page = sessionStorage.getItem(RETURN_PAGE);
      if (page === "profile" || page === "leaderboard") return page;
    } catch { /* Storage can be disabled. */ }
    return "home";
  }
  try { if (sessionStorage.getItem("scopecreep.challenge")) return "home"; } catch { /* private window */ }
  return "landing";
}

/** Change screen. The new one opens as a circle from wherever the player last touched. */
function move(update) {
  if (!document.startViewTransition || still()) return update();
  document.startViewTransition(() => flushSync(update));
}

export default function App() {
  const [scenarios, setScenarios] = useState([]);
  const [recording, setRecording] = useState(false);
  const [progress, setProgress] = useState(readProgress);
  const [screen, setScreen] = useState(entryScreen);
  const [scenario, setScenario] = useState(null);
  const [result, setResult] = useState(null);
  const [coach, setCoach] = useState(undefined);        // undefined: being written. null: none.
  const [notice, setNotice] = useState("");
  const [account, setAccount] = useState({ needed: false, me: null, checked: false });      // guests on a public link need none
  const [turns, setTurns] = useState([]);               // the finished call, turn by turn
  const [dare, setDare] = useState(challenge);          // { id, beat } from a friend's link, or null
  const phone = useRef(null);

  useEffect(() => {
    try { sessionStorage.removeItem(RETURN_PAGE); } catch { /* Private mode. */ }
    loadCalls()
      .then(data => {
        setScenarios(data.scenarios);
        setRecording(data.recording);
        if (!data.signin) return setAccount({ needed: false, me: null, checked: true });
        const failed = new URLSearchParams(window.location.search).get("error_description");
        if (failed) setNotice("Google sign-in did not work: " + failed);
        connect(data.signin);
        setAccount({ needed: true, me: null, checked: false });
        whoAmI().then(async me => {
          setAccount({ needed: true, me, checked: true });
          if (me) myCalls().then(calls => setProgress(old => { const all = mergeCalls(old, calls); writeProgress(all); return all; })).catch(() => {});      // this browser's own progress still works
          const why = me ? null : await problem();      // came back from Google, and it still did not work: say why
          if (why) setNotice("Google sign-in did not finish: " + why);
        }).catch(() => { setAccount({ needed: true, me: null, checked: true }); setNotice("Could not check who is signed in. Reload the page to try again."); });
      })
      .catch(() => setNotice("The game server is not online right now, so calls cannot be played from this page. You can still read what the game is."));
  }, []);

  /** Read the tokens again: a call has just used one. */
  const recount = () => { if (account.me) whoAmI().then(me => setAccount(old => ({ ...old, me }))).catch(() => {}); };

  function save(id, change) {
    setProgress(old => {
      const before = old[id] || { best: 0, won: false, carry: "" };
      const updated = { ...old, [id]: change(before) };
      writeProgress(updated);
      return updated;
    });
  }

  const call = useCall({
    onResult(r, moves) {
      recount();
      setTurns(moves || []);
      const before = progress[scenario.id]?.best || 0;
      noteCall(scenario, r);
      if (r.won) sfx.win();
      else if (!scenario.gentle) sfx.lose();
      move(() => {
        save(scenario.id, p => ({ best: Math.max(p.best, r.score), won: p.won || r.won, carry: r.carry || p.carry }));
        setResult({ ...r, before });
        setCoach(undefined);
        setScreen("result");
      });
    },
    onCoach(note) {
      setCoach(note);
      if (note?.carry) save(scenario.id, p => ({ ...p, carry: [p.carry, note.carry].filter(Boolean).join(" ") }));
    },
    onDropped(message) {
      recount();
      move(() => { setNotice(message); setScreen("home"); });
    },
    onLeft() {
      recount();
      move(() => setScreen("home"));
    },
  });

  const [elsewhere, setElsewhere] = useState(false);
  function startSignIn(anyway) {
    if (insideApp && anyway !== true) return setElsewhere(true);      // a tap passes its event here
    try {
      if (screen === "profile" || screen === "leaderboard") sessionStorage.setItem(RETURN_PAGE, screen);
      else sessionStorage.removeItem(RETURN_PAGE);
    } catch { /* Sign-in still works without a saved destination. */ }
    return signIn().catch(() => setNotice("Could not open Google sign-in. Try again."));
  }
  const leave = () => signOut().then(() => setAccount({ needed: true, me: null, checked: true }));

  const needsSignIn = account.needed && !account.me;
  function open(s, tapped = true) {
    if (account.me?.tokens === 0) return move(() => setScreen("profile"));      // it says there are none left
    sfx.tap();
    call.ready(s);
    move(() => { setScenario(s); if (tapped) setNotice(""); setScreen("call"); });
  }

  // Only an explicit pickup can request the microphone or begin a call.
  function pickUp() {
    if (needsSignIn) {
      if (!account.checked) return;
      // Store the choice only when leaving for Google. Declining a preview
      // must never put the caller back on screen on the next visit.
      try { sessionStorage.setItem("scopecreep.challenge", JSON.stringify({ id: scenario.id, beat })); } catch { /* private window */ }
      return startSignIn();
    }
    if (account.me?.tokens === 0) return move(() => setScreen("profile"));
    sfx.pickup();
    call.start(scenario, carryFor(scenario, scenarios, progress));
  }

  function home() {
    if (screen === "call") sfx.hangup();
    if (call.hangUp()) return;      // they have said something, so it is scored: wait for the result
    if (screen === "call") recount();
    move(() => setScreen("home"));
  }

  // Shared calls and Google returns always open the brief and wait for pickup.
  const dared = useRef(false);
  useEffect(() => {
    if (dared.current || !dare || !scenarios.length || screen !== "home") return;
    if (account.needed && !account.checked) return;
    dared.current = true;
    try { sessionStorage.removeItem("scopecreep.challenge"); } catch { /* private mode */ }
    const wanted = scenarios.find(s => s.id === dare.id);
    if (wanted) open(wanted, false);
    else { setDare(null); setNotice("That call is unavailable. Pick another one below."); }
  }, [dare, scenarios, account, screen]);
  const beat = dare && scenario && dare.id === scenario.id ? dare.beat : 0;

  // Native links between the story and the picker also work with browser Back.
  useEffect(() => {
    function navigate() {
      if (screen === "call" && !needsSignIn) return;
      const target = PAGES[location.hash] || "landing";
      move(() => setScreen(target));
    }
    window.addEventListener("hashchange", navigate);
    return () => window.removeEventListener("hashchange", navigate);
  }, [screen, needsSignIn]);

  useEffect(() => {
    const wanted = screen === "call" || screen === "result" ? "#calls" : Object.keys(PAGES).find(hash => PAGES[hash] === screen) || "";
    if (window.location.hash !== wanted) window.history.replaceState(null, "", window.location.pathname + window.location.search + wanted);
  }, [screen]);

  // Every caller looks at the player's finger, and a new screen opens from where it last landed.
  useEffect(() => {
    const look = e => {
      const box = phone.current.getBoundingClientRect();
      phone.current.style.setProperty("--gx", (((e.clientX - box.left) / box.width) * 2 - 1).toFixed(2));
      phone.current.style.setProperty("--gy", (((e.clientY - box.top) / box.height) * 2 - 1).toFixed(2));
    };
    const touch = e => {
      document.documentElement.style.setProperty("--x", e.clientX + "px");
      document.documentElement.style.setProperty("--y", e.clientY + "px");
      look(e);
    };
    window.addEventListener("pointermove", look, { passive: true });
    window.addEventListener("pointerdown", touch, { passive: true });
    return () => { window.removeEventListener("pointermove", look); window.removeEventListener("pointerdown", touch); };
  }, []);

  // The browser's own bar takes the colour of the screen.
  useEffect(() => {
    const colour = getComputedStyle(phone.current.firstElementChild).backgroundColor;
    document.querySelector('meta[name="theme-color"]')?.setAttribute("content", colour);
  }, [screen, scenario, result]);

  let page;
  const tour = () => { sfx.tap(); move(() => setScreen("tour")); };      // the tap also lets the tour's voice start at once
  if (screen === "landing") {
    const boss = scenarios.find(s => s.id === "pm");      // with the game server offline, the list of calls says so
    page = <Landing onCall={() => (boss ? open(boss) : home())} />;
  }
  else if (screen === "about") page = <About scenarios={scenarios} onTour={tour} onBack={home} />;
  else if (screen === "tour") page = <Tutorial scenarios={scenarios} account={account} recording={recording} onPlay={open} onDone={() => move(() => setScreen("home"))} />;
  else if (screen === "cast") page = <CastSheet onBack={home} />;
  else if (screen === "profile") page = <Profile account={account} scenarios={scenarios} notice={notice} onSignIn={startSignIn} onSignOut={() => { leave(); home(); }} onBack={home} />;
  else if (screen === "leaderboard") page = <Leaderboard account={account} notice={notice} onSignIn={startSignIn} onBack={home} />;
  else if (screen === "call") page = <Call scenario={scenario} call={call} onHangUp={home} intro={{ recording, tokens: account.me?.tokens, beat, needsSignIn, checking: needsSignIn && !account.checked, notice, onStart: pickUp, onCancel: home }} />;
  else if (screen === "result") {
    const next = result.won ? nextLevel(scenario, scenarios, progress) : null;
    page = <Result scenario={scenario} result={result} coach={coach} next={next} turns={turns} beat={beat} tokens={account.me?.tokens}
                   onNext={() => open(next)} onAgain={() => open(scenario)} onBack={home} />;
  } else page = <Home scenarios={scenarios} progress={progress} notice={notice} account={account} onSignIn={startSignIn} onLeaderboard={() => move(() => setScreen("leaderboard"))} onProfile={() => move(() => setScreen("profile"))} onPick={open} onTour={tour} onAbout={() => move(() => setScreen("about"))} />;

  return <div className="phone" ref={phone}>{page}{elsewhere && <Elsewhere onClose={() => setElsewhere(false)} onAnyway={() => { setElsewhere(false); startSignIn(true); }} />}</div>;
}

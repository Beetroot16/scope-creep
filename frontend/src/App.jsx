import { useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { customCalls, loadCalls } from "./api.js";
import { campaign, connect, myCalls, recentSkills, problem, signIn, signOut, watchIdentity, whoAmI } from "./auth.js";
import { mergeCalls, prerequisite, nextLevel, noteCall, syncSkills, readProgress, writeProgress } from "./progress.js";
import { setPreferenceOwner } from "./me.js";
import { sfx } from "./sounds.js";
import { useCall } from "./useCall.js";
import Home from "./screens/Home.jsx";
import Call from "./screens/Call.jsx";
import Result from "./screens/Result.jsx";
import About from "./screens/About.jsx";
import CastSheet from "./screens/CastSheet.jsx";
import Profile from "./screens/Profile.jsx";
import HintStudy from "./screens/HintStudy.jsx";
import Leaderboard from "./screens/Leaderboard.jsx";
import Landing from "./screens/Landing.jsx";
import Tutorial from "./screens/Tutorial.jsx";
import Elsewhere, { insideApp } from "./screens/Elsewhere.jsx";

const PAGES = { "#hint-study": "study", "#calls": "home", "#about": "about", "#cast": "cast", "#profile": "profile", "#leaderboard": "leaderboard", "#tour": "tour" };      // screens with their own address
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
      if (page === "profile" || page === "leaderboard" || page === "study") return page;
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
  const [studyAvailable, setStudyAvailable] = useState(false);
  const [progress, setProgress] = useState({});
  const [screen, setScreen] = useState(entryScreen);
  const [scenario, setScenario] = useState(null);
  const [result, setResult] = useState(null);
  const [coach, setCoach] = useState(undefined);        // undefined: being written. null: none.
  const [notice, setNotice] = useState("");
  const [account, setAccount] = useState({ needed: false, me: null, checked: false });
  const [turns, setTurns] = useState([]);               // the finished call, turn by turn
  const [dare, setDare] = useState(challenge);          // { id, beat } from a friend's link, or null
  const phone = useRef(null);
  const identity = useRef(0);
  const [options, setOptions] = useState({});

  useEffect(() => {
    try { sessionStorage.removeItem(RETURN_PAGE); } catch { /* Private mode. */ }
    let disposed = false, unsubscribe;
    loadCalls().then(async data => {
      if (disposed) return;
      setScenarios(data.scenarios);
      setRecording(data.recording);
      setStudyAvailable(Boolean(data.recording && data.hint_study));
      if (!data.signin?.url || !data.signin?.key) {
        setAccount({ needed: false, me: null, checked: true });
        setNotice("Sign-in is unavailable. You can still browse the calls.");
        return;
      }
      const needed = Boolean(data.signin);
      const failed = new URLSearchParams(window.location.search).get("error_description");
      if (failed) setNotice("Google sign-in did not work. " + failed);

      function change(id) {
        const version = ++identity.current;
        const valid = () => !disposed && identity.current === version;
        const owner = id;
        if (version > 1) {
          call.stop();
          setScenario(null);
          setResult(null);
          setCoach(null);
          setTurns([]);
          setOptions({});
          setNotice("");
          setScreen("home");
        }
        setPreferenceOwner(owner);
        setScenarios(data.scenarios);
        setProgress({});
        setAccount({ needed, me: null, owner, checked: false });
        // Supabase holds its auth lock inside the notification callback.
        setTimeout(async () => {
          if (!valid()) return;
          try {
            const me = id ? await whoAmI() : null;
            if (!valid() || (me && me.id !== id)) return;
            if (!me) {
              setAccount({ needed, me: null, owner: null, checked: true });
              const why = await problem();
              if (why && valid()) setNotice("Google sign-in did not finish. " + why);
              return;
            }
            customCalls().then(calls => {
              if (valid()) setScenarios(old => [...old, ...calls.filter(c => !old.some(s => s.id === c.id))]);
            }).catch(() => { /* Built-in calls still work. */ });
            const [calls, office, history] = await Promise.all([
              myCalls().catch(() => []), campaign().catch(() => []), recentSkills().catch(() => null),
            ]);
            if (!valid()) return;
            syncSkills(owner, history);
            const levels = new Set(data.scenarios.filter(s => s.level).map(s => s.id));
            const all = mergeCalls(readProgress(owner), [
              ...calls.filter(c => !levels.has(c.scenario)), ...office.map(c => ({ ...c, saved: true })),
            ]);
            writeProgress(all, owner);
            setProgress(all);
            setAccount({ needed, me, owner, checked: true });
          } catch {
            if (!valid()) return;
            setAccount({ needed, me: null, checked: true });
            setNotice("Could not check who is signed in. Reload the page to try again.");
          }
        }, 0);
      }

      setAccount({ needed, me: null, checked: false });
      await connect(data.signin);
      if (disposed) return;
      unsubscribe = watchIdentity(change);
    }).catch(() => setNotice("The game server is not online right now, so calls cannot be played from this page. You can still read what the game is."));
    return () => { disposed = true; unsubscribe?.(); };
  }, []);

  const recount = () => {
    if (account.me) whoAmI().then(me => {
      if (me) setAccount(old => old.owner === me.id ? { ...old, me } : old);
    }).catch(() => {});
  };

  function save(change) {
    const owner = account.owner, version = identity.current;
    setProgress(old => {
      if (!owner || version !== identity.current) return old;
      const updated = change(old);
      writeProgress(updated, owner);
      return updated;
    });
  }

  const call = useCall({
    onResult(r, moves) {
      const version = identity.current;
      recount();
      const before = progress[scenario.id]?.best || 0;
      noteCall(scenario, r, account.owner);
      const stopped = ["harm", "unverified"].includes(r.reason);
      if (!stopped) {
        if (r.won) sfx.win();
        else if (!scenario.gentle) sfx.lose();
        save(old => mergeCalls(old, [{ ...r, scenario: scenario.id, saved: true }]));
      }
      setTurns(moves || []);
      setResult({ ...r, before, practiceFrom: options.practiceFrom });
      setCoach(stopped ? null : undefined);
      move(() => { if (identity.current === version) setScreen("result"); });
    },
    onCoach(note, completed) {
      setCoach(note);
      if (note?.carry && !completed.practice) save(old => {
        const row = old[scenario.id];
        if (!row || row.id !== completed.id) return old;
        const carry = [completed.carry, note.carry].filter(Boolean).join(" ");
        return { ...old, [scenario.id]: { ...row, carry } };
      });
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
    if (!account.needed) return setNotice("Sign-in is unavailable. Reload the page to try again.");
    if (insideApp && anyway !== true) return setElsewhere(true);      // a tap passes its event here
    try {
      if (screen === "profile" || screen === "leaderboard" || screen === "study") sessionStorage.setItem(RETURN_PAGE, screen);
      else sessionStorage.removeItem(RETURN_PAGE);
    } catch { /* Sign-in still works without a saved destination. */ }
    return signIn().catch(() => setNotice("Could not open Google sign-in. Try again."));
  }
  const leave = () => signOut().then(({ error }) => {
    if (error) setNotice("Could not sign out. Please try again.");
  });

  const needsSignIn = !account.me;
  function locked(s) {
    const prior = prerequisite(s, scenarios, progress);
    if (!prior) return false;
    setNotice("Win the call with " + prior.cast[0].name + " first to unlock " + s.title + "." + (needsSignIn ? " Sign in to restore your progress." : ""));
    if (screen !== "home") move(() => setScreen("home"));
    return true;
  }
  const ownerVersion = identity.current;
  function open(s, tapped = true, mode = {}) {
    if (ownerVersion !== identity.current || locked(s)) return;
    if (s.pack === "Yours" && !scenarios.some(c => c.id === s.id)) setScenarios(old => [...old, s]);
    setOptions(mode);
    if (!account.needed && account.checked) return home();
    if (account.me?.tokens === 0) return move(() => setScreen("profile"));      // it says there are none left
    sfx.tap();
    call.ready(s);
    move(() => {
      if (ownerVersion !== identity.current) return;
      setScenario(s);
      if (tapped) setNotice("");
      setScreen("call");
    });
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
    if (!account.checked || locked(scenario)) return;
    call.start(scenario, options);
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
    if (!account.checked) return;
    dared.current = true;
    try { sessionStorage.removeItem("scopecreep.challenge"); } catch { /* private mode */ }
    const wanted = scenarios.find(s => s.id === dare.id);
    if (wanted) open(wanted, false);
    else { setDare(null); setNotice("That call is unavailable. Pick another one below."); }
  }, [dare, scenarios, account, screen, progress]);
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
  else if (screen === "study") page = <HintStudy account={account} notice={notice} available={studyAvailable}
    mehta={scenarios.find(s => s.id === "pm")} onSignIn={startSignIn} onBack={home}
    onStart={s => open(s, true, { study: "mehta-v1" })} />;
  else if (screen === "profile") page = <Profile account={account} studyAvailable={studyAvailable} scenarios={scenarios} onPractice={(s, retry, turn, practiceFrom) => open(s, true, { retry, turn, practiceFrom })} notice={notice} onSignIn={startSignIn} onSignOut={() => { leave(); home(); }} onBack={home} />;
  else if (screen === "leaderboard") page = <Leaderboard account={account} notice={notice} onSignIn={startSignIn} onBack={home} />;
  else if (screen === "call") page = <Call scenario={scenario} call={call} onHangUp={home} intro={{ recording, tokens: account.me?.tokens, beat, needsSignIn, checking: !account.checked, options, notice, onStart: pickUp, onCancel: home }} />;
  else if (screen === "result") {
    const next = result.won && !result.practice ? nextLevel(scenario, scenarios, progress) : null;
    const transfer = result.study && scenarios.find(s => s.id === "guitar");
    page = <Result onTransfer={transfer ? () => open(transfer, true, { study: "transfer-v1" }) : null} me={account.me} recording={recording} scenario={scenario} result={result} coach={coach} next={next} turns={turns} beat={beat} tokens={account.me?.tokens}
                   onNext={() => open(next)} onAgain={() => open(scenario)}
                   onHarder={() => open(scenario, true, { hard: true, again: result.again })}
                   onRetry={() => open(scenario, true, { retry: result.retry, turn: result.weakest + 1, practiceFrom: result.score })} onBack={home} />;
  } else page = <Home key={account.owner || "anonymous"} scenarios={scenarios} progress={progress} notice={notice} account={account} onSignIn={startSignIn} onLeaderboard={() => move(() => setScreen("leaderboard"))} onProfile={() => move(() => setScreen("profile"))} onPick={open} onTour={tour} onAbout={() => move(() => setScreen("about"))} />;

  return <div className="phone" ref={phone}>{page}{elsewhere && <Elsewhere onClose={() => setElsewhere(false)} onAnyway={() => { setElsewhere(false); startSignIn(true); }} />}</div>;
}

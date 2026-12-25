import { Character, castOf, tones } from "../cast.jsx";
import { together } from "../format.js";
import { Back, Go, Letters } from "../ui.jsx";

const LINEUP = [["client", 150, 26], ["pm", 122, 58], ["papa", 132, 0], ["founder", 100, 42], ["bua", 150, 70]];     // who, width, how far down
const STEPS = [
  ["Pick a call", "The home screen shows who is calling and what they want."],
  ["Read the brief", "Two sentences on the situation, and the baseline you must beat. You always know it before you pick up."],
  ["Pick up and talk", "The caller speaks first. You reply out loud. They push back, guilt-trip, stall and bargain like the real person would."],
  ["Get your result", "Win or loss, a score, and a short coaching note: what worked, what you missed, and one line to try next time."],
];
const RULES = [
  ["One meter", "Every caller has a patience meter from 100 to 0, and you can read it on their face. Rudeness and vague excuses drain it: the red rises and the eyebrows drop. Concrete reasons, respect and smart trade-offs refill it. At zero they hang up and you lose."],
  ["One baseline", "A number or a yes. Thirty days from a manager who wants it in two. Rs 26,000 for a guitar listed at Rs 32,000. A yes from both parents."],
  ["Giving in is losing", "Agree to a number on the wrong side of the baseline and the call ends there."],
  ["Beating the baseline is bonus", "Every extra day, or every rupee less, adds points."],
  ["Levels remember", "In the Office pack each caller knows what you promised the last one, and uses it against you."],
];
/* Used when the game server is offline, so this page still reads whole. */
const CALLS = [
  ["pm", "Mehta, your product manager", "Promised a client a new dashboard in 2 days. Get at least 30."],
  ["founder", "Vikram, the founder", "Heard your number and wants it in a week. Hold the line."],
  ["client", "Mrs. Kapoor, the client", "Six \"small changes\", same deadline, no extra money. Leave with two or fewer."],
  ["it", "Pandey ji, IT", "\"Ticket raise karo.\" Get admin access on this call."],
  ["rep", "Rohit, guitar store sales", "The price is \"already discounted\". Get it for Rs 26,000 or less."],
  ["agent", "Priya, insurance telecaller", "Waste her time for a change: keep her on the line for 2 minutes without her catching on."],
  ["bua", "Bua ji and Mummy", "Refuse the Rs 500 note so warmly that Bua ji gives up happy. Take it and you lose."],
  ["papa", "Papa and Mummy", "Your friends booked Goa for New Year. Get a yes from both."],
];
const SARVAM = [
  ["Saaras", "hears you: real-time speech to text in code-mixed Hindi and English."],
  ["Sarvam 105B", "plays every caller, tracks the negotiation, and writes the coaching note."],
  ["Bulbul", "speaks: a different voice for each caller."],
];

/** What the product is, for someone who has never seen it. Works without the game server. */
export default function About({ scenarios = [], onBack }) {
  // One row per caller. Someone who calls more than once (Papa does, a lot) lists the calls by name.
  const callers = new Map();
  for (const s of scenarios) {
    const id = s.cast.map(c => c.id).join("+");
    if (!callers.has(id)) callers.set(id, { first: s, all: [] });
    callers.get(id).all.push(s);
  }
  const calls = scenarios.length
    ? [...callers.entries()].map(([key, { first, all }]) => [key, first.cast[0].id, `${together(first).replace(" & ", " and ")}, ${first.cast[0].role.replace(/^[A-Z](?=[a-z])/, c => c.toLowerCase())}`,
        all.length > 1 ? all.map(s => s.title).join(" / ") : first.goal, tones(castOf(first.cast[0].id).screen)])
    : CALLS.map(([id, who, what]) => [id, id, who, what, tones(castOf(id).screen)]);

  return (
    <main className="screen scroll about" style={tones("cream")}>
      <section className="about-hero" style={tones("blue")}>
        <div className="top"><button className="round" aria-label="Back to all calls" onClick={onBack}><Back /></button><span className="tag">How it works</span></div>
        <h1 className="display"><Letters text="The calls" /><br /><Letters text="you dread." from={9} /></h1>
        <p className="lead">
          A voice game for practising them. An AI character phones you, you answer out loud in Hinglish,
          and you try to get your way without wrecking the relationship.
        </p>
        <div className="lineup">
          {LINEUP.map(([id, size, down], i) => (
            <span key={id} style={{ left: `${10 + i * 20}%`, top: `calc(var(--u) * ${down})` }}>
              <Character id={id} size={size} tall={230} mood={i === 2 ? "wary" : "calm"} className="rise" style={{ "--i": i }} />
            </span>
          ))}
        </div>
      </section>

      <section className="block">
        <h2 className="display">The problem</h2>
        <p>
          Most people know what they should have said about ten minutes after the call ends. You cannot rehearse a hard
          conversation on the real manager, parent or shopkeeper, because the first attempt is the one that counts.
          Advice is read, not spoken. The hard part is saying it aloud while someone pushes back.
        </p>
      </section>

      <section className="block">
        <h2 className="display">How one call works</h2>
        <ol className="how">
          {STEPS.map(([title, text], i) => <li key={title}><b className="display">{i + 1}</b><div><h3>{title}</h3><p>{text}</p></div></li>)}
        </ol>
      </section>

      <section className="block panel" style={tones("gold")}>
        <h2 className="display">The rules</h2>
        <ul className="rules">
          {RULES.map(([title, text]) => <li key={title}><h3>{title}</h3><p>{text}</p></li>)}
        </ul>
        <div className="moods" aria-hidden="true">
          {[["calm", 0], ["wary", 0.3], ["angry", 0.62], ["furious", 1]].map(([mood, heat], i) => (
            <span key={mood} style={tones("blue")}><Character id="pm" size={84} tall={130} eyes={44} mood={mood} heat={heat * 0.62} /><em>{[80, 50, 30, 10][i]}</em></span>
          ))}
        </div>
      </section>

      <section className="block">
        <h2 className="display">{scenarios.length > 8 ? `${scenarios.length} calls` : "The calls"}</h2>
        <ul className="roster">
          {calls.map(([key, id, who, what, scene]) => (
            <li key={key}>
              <span className="mug" style={scene} aria-hidden="true"><Character id={id} size={castOf(id).w > 420 ? 74 : 62} tall={90} eyes={30} /></span>
              <div><h3>{who}</h3>{castOf(id).food && <em className="food">{castOf(id).food}</em>}<p>{what}</p></div>
            </li>
          ))}
        </ul>
      </section>

      <section className="block">
        <h2 className="display">Why it is a skill</h2>
        <p>
          This is not only about saying no. It is about getting what you need from a difficult conversation while the
          other person stays on your side: giving a reason instead of a complaint, offering a trade, knowing when to
          hold and when to move. The coaching note after every call points at what you actually said, and the retry
          button sits right under it.
        </p>
      </section>

      <section className="block panel" style={tones("ink")}>
        <h2 className="display">Built on Sarvam</h2>
        <ul className="rules">
          {SARVAM.map(([name, text]) => <li key={name}><p><b>{name}</b> {text}</p></li>)}
        </ul>
        <p className="aside-note">
          The model plays the caller and reports what happened in each turn. The game server owns the meter, the
          baseline, the result and the score, so the model cannot hand out a win.
        </p>
      </section>

      <section className="block">
        <h2 className="display">Where it stands</h2>
        <p>
          An early build for the Sarvam Year-End Hackathon 2026, in the Learn a New Skill track. Voice calls, scoring,
          level memory and the coaching note work today. Next: talking over the caller to interrupt, playing with a
          friend against one caller, and sending a friend your score to beat.
        </p>
      </section>

      <Go className="about-go" onClick={onBack}>See who is calling</Go>
    </main>
  );
}

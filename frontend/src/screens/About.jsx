/** What the product is, for someone who has never seen it. Works without the game server. */
export default function About({ onBack }) {
  return (
    <main id="about">
      <button className="quiet-button back-link" onClick={onBack}>Back to all calls</button>
      <h1 className="display">What Scope Creep is</h1>
      <p className="lead">
        A voice game for practising the calls you dread. An AI character phones you, you answer out loud in Hinglish,
        and you try to get your way without wrecking the relationship.
      </p>

      <h2>The problem</h2>
      <p>
        Most people know what they should have said about ten minutes after the call ends. You cannot rehearse a hard
        conversation on the real manager, parent or shopkeeper, because the first attempt is the one that counts.
        Advice is read, not spoken. The hard part is saying it aloud while someone pushes back.
      </p>

      <h2>How one call works</h2>
      <ol>
        <li><b>Pick a call.</b> The home screen is a call log: who is calling and what they want.</li>
        <li><b>Read the brief.</b> Two sentences on the situation, and the baseline you must beat. You always know it before you pick up.</li>
        <li><b>Pick up and talk.</b> The character speaks first. You reply by voice. They push back, guilt-trip, stall and bargain like the real person would.</li>
        <li><b>Get your result.</b> Win or loss, a score, and a short coaching note: what worked, what you missed, and one line to try next time.</li>
      </ol>

      <h2>The rules</h2>
      <ul>
        <li><b>One meter.</b> Every character has a patience meter from 100 to 0, and the whole screen changes colour with it. Rudeness and vague excuses drain it. Concrete reasons, respect and smart trade-offs refill it. At zero they hang up and you lose.</li>
        <li><b>One baseline.</b> A number or a yes. Thirty days from a manager who wants it in two. Rs 26,000 for a guitar listed at Rs 32,000. A yes from both parents.</li>
        <li><b>Giving in is losing.</b> Agree to a number on the wrong side of the baseline and the call ends there.</li>
        <li><b>Beating the baseline is bonus.</b> Every extra day, or every rupee less, adds points.</li>
        <li><b>Levels remember.</b> In the Office pack each caller knows what you promised the last one, and uses it against you.</li>
      </ul>

      <h2>The calls</h2>
      <dl>
        <div><dt>Mehta, your product manager</dt><dd>Promised a client a new dashboard in 2 days. Get at least 30.</dd></div>
        <div><dt>Vikram, the founder</dt><dd>Heard your number and wants it in a week. Hold the line.</dd></div>
        <div><dt>Mrs. Kapoor, the client</dt><dd>Six "small changes", same deadline, no extra money. Leave with two or fewer.</dd></div>
        <div><dt>Pandey ji, IT</dt><dd>"Ticket raise karo." Get admin access on this call.</dd></div>
        <div><dt>Rohit, guitar store sales</dt><dd>The price is "already discounted". Get it for Rs 26,000 or less.</dd></div>
        <div><dt>Priya, insurance telecaller</dt><dd>Waste her time for a change: keep her on the line for 2 minutes without her catching on.</dd></div>
        <div><dt>Bua ji and Mummy</dt><dd>Refuse the Rs 500 note so warmly that Bua ji gives up happy. Take it and you lose.</dd></div>
        <div><dt>Papa and Mummy</dt><dd>Your friends booked Goa for New Year. Get a yes from both.</dd></div>
      </dl>

      <h2>Why it is a skill</h2>
      <p>
        This is not only about saying no. It is about getting what you need from a difficult conversation while the
        other person stays on your side: giving a reason instead of a complaint, offering a trade, knowing when to
        hold and when to move. The coaching note after every call points at what you actually said, and the retry
        button sits right under it.
      </p>

      <h2>Built on Sarvam</h2>
      <ul>
        <li><b>Saaras</b> hears you: real-time speech to text in code-mixed Hindi and English.</li>
        <li><b>Sarvam 105B</b> plays every character, tracks the negotiation, and writes the coaching note.</li>
        <li><b>Bulbul</b> speaks: a different voice for each character.</li>
      </ul>
      <p>
        The model plays the character and reports what happened in each turn. The game server owns the meter, the
        baseline, the result and the score, so the model cannot hand out a win.
      </p>

      <h2>Where it stands</h2>
      <p>
        An early build for the Sarvam Year-End Hackathon 2026, in the Learn a New Skill track. Voice calls, scoring,
        level memory and the coaching note work today. Next: talking over the character to interrupt, playing with a
        friend against one character, and sending a friend your score to beat.
      </p>

      <button className="big-button" onClick={onBack}>See the calls</button>
    </main>
  );
}

/*
 * The call a visitor plays on the home page: Mehta wants 30 days of work in 2.
 *
 * Three rounds at most, three replies each. A round is what Mehta says, where the deadline and his patience now stand,
 * and the replies. A reply is { say, to }: the recording and its words (SAID in tourScript.js), and the round or ending
 * it leads to. No model runs here. It follows the real game's rules: giving in ends the call, a bare no gets nothing,
 * rudeness costs patience, and only a reason moves the number.
 */
export const ROUNDS = {
  ask: { round: 1, title: "“Bas haan bol de.”", days: 2, patience: 65, says: "open",
    hint: "That’s what the work needs. What do you say?",
    replies: [{ say: "bad", to: "caved" }, { say: "design", to: "push" }, { say: "rude", to: "angry" }] },

  push: { round: 2, title: "He moved to 7.", days: 7, patience: 72, says: "seven",
    hint: "You gave a reason, so he gave you days. Now he wants something to tell the client.",
    replies: [{ say: "flat", to: "stuck" }, { say: "takeSeven", to: "settled7" }, { say: "phases", to: "guilt" }] },
  angry: { round: 2, title: "Now he’s angry.", days: 2, patience: 28, says: "tone",
    hint: "Fair point, wrong tone. Still 2 days, and he’s close to hanging up.",
    replies: [{ say: "recover", to: "stuck" }, { say: "snap", to: "hungUp" }, { say: "sorry", to: "caved" }] },

  guilt: { round: 3, title: "15. Then the guilt.", days: 15, patience: 60, says: "fifteen",
    hint: "Halfway there. “Team player” is not a reason. Do you hold?",
    replies: [{ say: "testing", to: "won" }, { say: "drama", to: "hungUp" }, { say: "takeFifteen", to: "settled15" }] },
  stuck: { round: 3, title: "Stuck at 7.", days: 7, patience: 42, says: "final",
    hint: "You used up a round without giving a new reason. One chance left.",
    replies: [{ say: "drama", to: "hungUp" }, { say: "testing", to: "late15" }, { say: "takeSeven", to: "settled7" }] },
};

const short = days => ({
  tag: "You settled", days, patience: 70, dock: `Settled at ${days} days`, guide: "short",
  title: `${days} days. For 30 days of work.`,
  bill: [["Weekends", "Gone, until it ships."], ["Testing", "Skipped. You’ll fix it live."], ["Next time", `He starts at ${days}, because you said yes.`]],
  better: "testing",
});

export const ENDINGS = {
  caved: { tag: "You gave in", days: 2, patience: 65, says: "hold", dock: "You gave in", guide: "bill", after: "founder",
    title: "You said yes. Here’s the bill.",
    bill: [["Tonight", "It’s 2 am and you’re still coding."], ["Demo day", "No time to test. It crashes in front of the client."], ["After", "Your name is on it. Not Mehta’s."], ["Next week", "The founder calls. Now he wants it in one day."]],
    better: "design" },
  hungUp: { tag: "He hung up", days: 2, patience: 0, says: "hangs", dock: "Call ended", guide: "right",
    title: "You were right. You still lost.",
    bill: [["Now", "No new deadline. The client still expects 2 days."], ["Tomorrow", "Mehta tells the founder you’re “difficult”."], ["After", "You still have to call him back."]],
    better: "recover" },
  settled7: { ...short(7), says: "settles" },
  settled15: { ...short(15), says: "settles" },
  late15: { ...short(15), says: "bas" },
  won: { tag: "You won", won: true, days: 30, patience: 75, says: "deal", dock: "You got 30 days", guide: "won",
    title: "It ships. You sleep.",
    bill: [["Day 2", "The client sees a design and relaxes."], ["Every week", "One update. Nobody panics."], ["Day 30", "The dashboard is live, and it works."]] },
};

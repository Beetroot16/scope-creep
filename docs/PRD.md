# Scope Creep: product requirements

Status: draft, 25 December 2026
Event: Sarvam Year-End Hackathon, 25-30 December 2026
Track: Learn a New Skill
Team: Vishrut Deshmukh, Dhruv Bhagatkar, and one more teammate
Replaces: docs/PRD.md (Kal), which is no longer the plan

## 1. Summary

Scope Creep is a voice game where you pick up the phone calls you dread and try to get your way.

An AI character calls you: a product manager who wants a month of work in 2 days, a guitar salesman who swears the price is final, a bua pushing a Rs 500 note into your hand while your mother watches. You talk back out loud, in Hinglish. Each call has a known baseline you must beat and a patience meter you must not empty. After the call you get a score and a short coaching note on what worked and what to say next time.

The skill being taught is not only saying no. It is getting what you want from a difficult conversation while the other person stays on your side.

## 2. Problem

- Most people know what they should have said about ten minutes after the call ends.
- You cannot practise these conversations on the real person. The first attempt is the one that counts.
- Advice in articles and videos is read, not spoken. The hard part is saying it out loud, under pressure, to someone who pushes back.
- Existing role-play tools are in English, are text-first, and do not sound like an Indian manager, parent or shopkeeper.

## 3. Who it is for

| User | Situation | What success looks like |
|---|---|---|
| Early-career employee | Agrees to every deadline, then works weekends | Gets a realistic date from the manager without a fight |
| Anyone who hates haggling | Pays the first price quoted | Asks for a lower price and gives a reason |
| Young adult at home | Cannot ask parents for a trip, or refuse a relative politely | Gets a yes, or refuses without offending anyone |
| Friends in a group chat | Want something funny to compete on | Send each other a score to beat |

First user to design for: the early-career employee. The office story gives the product its name and its levels.

## 4. Goals and non-goals

**Goals**
1. A new player is in their first call within 30 seconds of opening the page. No sign-up.
2. The call feels live: the character answers in under 2 seconds and sounds like a real person.
3. Every call ends with a clear win or loss, a score, and one thing to say differently next time.
4. The result is worth sending to a friend.

**Non-goals for the hackathon**
- Real phone calls. The call happens in the browser.
- Voice cloning of real people.
- Native mobile apps.
- Accounts, payments, or a global leaderboard with anti-cheat.

## 5. How one call works

1. **Pick a call.** The home screen lists calls like a phone's call log: who is calling and what they want.
2. **Read the brief.** The situation in two sentences, and the baseline to beat. The player always knows the baseline before picking up.
3. **Pick up.** The character speaks first. The player answers by voice. The screen shows the meter, what is currently on the table, a timer and live captions.
4. **The call ends** when a deal is reached, the meter hits zero, the player gives in, or time runs out.
5. **Result.** Win or loss, the score, the number they ended on against the baseline, and a coaching note.
6. **Next.** Retry, take the next level, or send the result to a friend.

## 6. Game rules

### The meter
Every call has one meter from 100 to 0, named for the scenario: "Mehta's patience", "Mummy's mood", "Priya's trust in you". Rudeness, vague excuses and repeating yourself lower it. Concrete reasons, respect and smart trade-offs raise it. At 0 the character ends the call and the player loses.

### The baseline
Every call has a baseline the player is told up front.

| Kind of call | Example | Win | Bonus |
|---|---|---|---|
| Number, higher is better | Deadline: baseline 30 days | Agree on 30 days or more | Each day above 30 |
| Number, lower is better | Guitar: baseline Rs 26,000 | Agree on Rs 26,000 or less | Each rupee below |
| Get a yes | Goa trip, leave, admin access | The character agrees | Turns and meter left over |
| Stall | Insurance telecaller | Keep them on the line past the target time | Each extra second |

### Ways to lose
1. **They snap.** The meter reaches 0 and the character hangs up.
2. **You give in.** You agree to a number on the wrong side of the baseline.
3. **Time runs out.** The character's last offer stands. If it misses the baseline, you lose.
4. **Scenario rule.** Some calls have their own instant loss, such as taking the money from Bua ji.

### Score
- Win: 100 points, plus bonus for how far past the baseline, plus a small bonus for meter left.
- Loss: 0 to 70 points for how close the player got, so a near miss feels different from a collapse.

### Levels remember
Inside a pack, each level knows what happened on the earlier calls. If you told the PM 2 months, the founder opens the next call with "2 months is not startup speed" and doubles down. If you caved to 5 days, he asks for 3. What you say on level 1 decides how hard level 2 is.

## 7. Scenarios

### Office pack (levels, with memory)

| Level | Caller | They want | Your baseline |
|---|---|---|---|
| 1 | Mehta, product manager | New dashboard in 2 days, already promised to the client | 30 days or more |
| 2 | Vikram, founder | Heard your number, wants it in a week | Hold 30 days or more |
| 3 | Mrs. Kapoor, client | 6 "small changes" in the same deadline, for free | 2 extra features or fewer |
| 4 | Pandey ji, IT | "Ticket raise karo", 7 working days | Admin access on this call |

### Everyday pack (no order)

| Call | Who | Goal |
|---|---|---|
| Last Price Bolo | Online guitar store sales rep, listed at Rs 32,000 | Rs 26,000 or less |
| Sir, Ek Minute | Insurance telecaller | Keep her on the line 2 minutes while sounding interested |
| Nahi Aunty, Rehne Do | Bua ji and Mummy (two characters) | Refuse the money warmly; taking it is a loss |
| Goa Trip | Papa and Mummy (two characters) | Get a yes from both |
| Leave Approval | Manager | Get 5 days of leave approved in a busy week |
| Seat Hai Kya | Stranger on a train with a bag on the empty seat | Get the seat without a scene |

### Caught pack (discussed, needs a decision: see section 16)

| Call | Who |
|---|---|
| Papa found your cigarettes | Father |
| Mummy knows you drink | Mother |
| Something was found in your bag | Parents |
| You bypassed the parental tracker on your laptop | Parents |
| Your partner found out about the other person, and is calling | Partner |
| Coming out to your parents | Parents |

### Writing rules for scenarios
- Daily Indian situations first. A scenario is in if most players have lived it or feared it.
- The character has a clear want, two or three pressure tactics, and specific things that move them.
- The baseline is one number or one yes. If it needs a paragraph to explain, the scenario is out.
- The insurance call was discussed as 30 to 60 minutes. For the hackathon the target is 2 minutes, because of credits and because nobody watches a 30-minute clip.

## 8. Modes

| Mode | What it is | Priority |
|---|---|---|
| Solo | One player, one or more AI characters | P0 |
| Two characters on one call | For example Bua ji and Mummy. Each knows who is being spoken to; the other stays quiet unless addressed or provoked. They can react to each other | P0 for one scenario |
| Challenge a friend | Send a link to the same call with your score on it. The friend plays and the two results are compared | P1 |
| Co-op | Two friends on one device against one character, for example convincing parents about Goa | P1, same device only |
| Make a call for a friend | Fill a short form (who is calling, what they want, what your friend must achieve) and share the link. The AI plays the character and judges the result | P2 |
| Remote co-op and friend-judged rounds | Two devices on one call; players score each other | P2 |

### Interruptions
- The player can talk over the character. The character stops and listens. P1.
- Characters do not talk over the player.
- With two characters, only one speaks at a time, and a second line is a short reaction, not a speech.

## 9. Learning (why this fits the track)

After every call the player gets a coaching note:
- one line on the result, in the game's voice
- what worked, pointing at something they actually said
- what they missed
- one line they could have said, in Hinglish, to try on the retry

Rules for the note: specific to this call, never generic advice, never shaming. The retry button sits directly under it.

Later: a profile across calls ("you cave on the third push", "you never give a reason"). P2.

## 10. Sharing

Virality on X is the team's own success measure, and social posts count toward the leaderboard.

- The result screen is designed to be screenshotted: the caller, the verdict, the number against the baseline, and the score.
- "Send to a friend" shares a link to the same call with the score to beat.
- Screen recordings of a call should look good without editing: big captions, the meter moving, the screen changing colour as the character gets angrier.
- A recorded clip of the best 20 seconds of a call. P2.

## 11. Interface direction

Decided in discussion:
- Not a plain dark theme. Bold, saturated colour with high contrast: "aankh mein ghusna chahiye".
- Not the usual neo-brutalism palette (yellow, pink, black outlines, hard shadows). It works, but it has been seen on many products.
- Must not look like a default AI-generated page.

Proposed:
- Phone-first, single column, because people will play and record on a phone.
- The home screen is a call log, not a grid of cards.
- The brief looks like an incoming call, floated over the call screen for a few seconds before the call begins by itself (since 25 December 2026; before that it was its own screen with a "Pick up" button).
- During the call the whole screen colour is the meter: calm at 100, red at 0.
- One typeface that covers both Latin and Devanagari, since captions are Hinglish.
- A new visual direction is still to be explored (owner: Vishrut).

## 12. How it works

| Step | Service | Checked on 25 Dec |
|---|---|---|
| Speech to text while the player talks | Sarvam `saaras:v4`, real-time, code-mixed | Works in the earlier prototype |
| The character's reply and the game state, as JSON | Sarvam `sarvam-105b` | About 0.3 s per reply, valid JSON every time in a small test |
| The character's voice | Sarvam `bulbul:v4-flash`, a different stock voice per character | First audio in about 0.12 s |
| Coaching note after the call | Sarvam `sarvam-105b` | Not tested |
| Browser call | Python server, one web page, WebSocket audio | Works in the earlier prototype |

Decisions already made: Sarvam 105B and voice agents are used; Translate is not. Player answers are by voice.

How the game stays fair:
- The model plays the character and reports what happened in each turn: what was said, the change in the meter, the number on the table, whether a deal was closed.
- The server, not the model, owns the meter, the baseline, the win and loss rules and the score.
- Memory between levels is a short written record of what was promised, passed into the next character's instructions.

From the earlier prototype, reusable as is: microphone capture in the browser, turn-taking that prepares a reply at the first pause and drops it if the player carries on, and the WebSocket call server. Reply delay there was 1.6 to 2.2 s with a slower voice step.

## 13. Requirements

P0 is needed for the submission, P1 makes it stronger, P2 is for later.

| # | Requirement | Priority |
|---|---|---|
| 1 | Live voice call with one AI character in Hinglish | P0 |
| 2 | Meter, baseline, win and loss rules, score | P0 |
| 3 | Office pack, 4 levels, each remembering the earlier calls | P0 |
| 4 | At least 3 Everyday calls, including the guitar and insurance calls | P0 |
| 5 | One call with two characters | P0 |
| 6 | Coaching note after every call | P0 |
| 7 | Result screen made for screenshots, with a share link | P0 |
| 8 | New visual direction applied to every screen | P0 |
| 9 | Limits on call length and calls per day, so a shared link cannot drain the credits | P0 |
| 10 | Public hosting that works on a phone | P0 |
| 11 | Talk over the character to interrupt | P1 |
| 12 | Challenge a friend with a score to beat | P1 |
| 13 | Co-op on one device | P1 |
| 14 | Caught pack | P1, after the decision in section 16 |
| 15 | Character's voice changes with mood | P1 |
| 16 | Make a call for a friend | P2 |
| 17 | Remote co-op, friend-judged rounds | P2 |
| 18 | Shareable clip of the call | P2 |
| 19 | Profile of the player's habits across calls | P2 |

## 14. Success measures

| Measure | Target |
|---|---|
| Time from opening the page to the first call | Under 30 seconds |
| Reply delay after the player stops talking | Under 1.5 s typical |
| First-time players who finish a call | 8 of 10 |
| Players who retry or take a second call | 6 of 10 |
| Testers who say the character felt like someone they know | 4 of 5 |
| Testers who say the coaching note was useful | 3 of 5 |
| Players who send a result to someone | 3 of 10 |
| Credits per call | To be measured on day 1; budget is 1,000 credits |

## 15. Plan

| Date | Outcome |
|---|---|
| 25 Dec | PRD agreed. One playable call end to end (Mehta). Cost per call measured. Public repo open |
| 26 Dec | Office pack with memory between levels. Coaching note. Visual direction chosen |
| 27 Dec | Everyday calls, including the two-character call. Result screen and share link |
| 28 Dec | Five people play it. Fix the biggest problem. Interruptions if time allows |
| 29 Dec | Hosting, limits, demo video. Challenge a friend if time allows |
| 30 Dec | Submit |

Every day: one commit and one post tagging @SarvamAI and @SarvamForDevs with #SarvamYearEndHackathon.

## 16. Risks and open questions

| Risk | Plan |
|---|---|
| The model closes a deal too early, or misreads what the player agreed to | Strict definitions in the instructions; the server checks numbers; test each scenario with scripted players |
| Characters are too easy or impossible | Each character has a hidden limit and named things that move them; tune with real players on 28 Dec |
| Credits run out once a link is public | Call length limit, daily cap, one voice take per line |
| Speech recognition mishears numbers ("do din" against "do mahine") | Show the heard text on screen; the character repeats the number back before closing |
| Two-character calls feel chaotic | One speaker at a time, short second lines, only one such call in P0 |
| Voices do not match the characters | Audition the stock voices for each character on day 1 |

Open questions:
1. **Caught pack.** These are the scenarios most likely to be shared and most likely to go wrong in public. My recommendation: keep the parent ones (cigarettes, drinking, the bag, the tracker), since everyone has lived them. Keep coming out only if it is written as a sincere practice call and not as a joke about being gay. Drop "your girlfriend finds out you are gay" and rethink the affair call, because the skill it teaches is lying well.
2. Is the product name Scope Creep, with "Survive an Indian product manager" as the line under it?
3. Who owns scenarios, who owns the interface, who owns the voice pipeline?
4. Is code written before 25 December allowed? The call plumbing comes from the earlier prototype.
5. What do the judges need: a live link, a video, or both?

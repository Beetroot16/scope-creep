# Scope Creep

**A voice game for practising the calls you dread.** An AI character phones you, you answer out loud in Hinglish, and you try to get your way without wrecking the relationship.

Built for the Sarvam Year-End Hackathon 2026, Learn a New Skill track.

- Play or read about it: https://scope-creep-three.vercel.app (the explainer is at [/#about](https://scope-creep-three.vercel.app/#about))
- Full product requirements: [docs/PRD.md](docs/PRD.md)
- Known bugs and what is next: [TODO.md](TODO.md)

## What it does

Most people know what they should have said about ten minutes after the call ends. You cannot rehearse a hard conversation on the real manager, parent or shopkeeper, because the first attempt is the one that counts. Scope Creep lets you have that conversation first, aloud, with a character who pushes back the way the real person would.

**How one call works**

1. **Pick a call.** The home screen is a call log: who is calling and what they want.
2. **Read the brief.** Two sentences on the situation, and the baseline you must beat, float over the call for a few seconds. You always know it before the talking starts.
3. **Talk.** Pick up to start. The caller speaks first. Reply by voice, tap Send to finish, or tap Talk now to interrupt a reply.
4. **Get your result.** Review your strongest or weakest turn, try the coach’s line out loud, replay the conversation or try the call again.

**The rules**

- **One visible meter.** Rudeness, repetition and vague excuses can drain patience. Giving something back can restore it. Zero patience ends the negotiation. In scam calls, the meter shows the caller’s hold on you. Getting that down to zero after refusing is a win.
- **One baseline.** A number or a yes: 30 days from a manager who wants it in 2, Rs 28,000 for a guitar listed at Rs 32,000, a yes from both parents.
- **Giving in is losing.** Agree to a number on the wrong side of the baseline and the call ends there.
- **Beating the baseline is bonus.** Every extra day, or every rupee less, adds points.
- **Levels remember.** Each Office win unlocks the next call. Later callers know about earlier commitments. Vikram’s opening deadline depends on your most recent deal with Mehta.

**The calls**

| Who calls | What you have to do |
|---|---|
| Mehta, your product manager | He promised a client a new dashboard in 2 days. Get at least 30 |
| Vikram, the founder | He heard your number and wants it in a week. Hold the line |
| Mrs. Kapoor, the client | Six "small changes", same deadline, no extra money. Leave with three or fewer |
| Pandey ji, IT | "Ticket raise karo." Get admin access on this call |
| Rohit, guitar store sales | The price is "already discounted". Get it for Rs 28,000 or less |
| Priya, insurance telecaller | Keep her on the line for 2 minutes without her catching on |
| Papa and Mummy | Your friends booked Goa for New Year. Get a yes from both |

Nineteen more calls were added on 25 December 2026 and **have not been played yet** (see `TODO.md`):

| Pack | Calls |
|---|---|
| Work | Get 4 days of leave from Mehta in release week. Tell Rajesh his role is cut, kindly. Get Sharma ji to leave your desk without hurting him |
| Family | Tell Papa you are seeing someone. Get a gaming PC "for studies". Own up to the burnt milk. Come out to Mummy (a sincere practice call: nobody shouts) |
| Campus | Get your KT paper from 34 to 37 marks, which 3 grace marks turn into a pass. "May I go to toilet." The Empty Seat, in English only: three on one call, win over Reeva without being mean |
| Friends | Ask Arya out for coffee. Get Kabir to watch your show. Get Kabir to try Genshin once |
| Everyday | A table in Bandra on Christmas evening. A lower loan rate from Mr. Iyer. Get Naina, a stranger in a café, to try the product you built (added 27 December 2026) |
| Caught | Papa found your cigarettes. The invigilator found your chit. Mummy hears the flight announcement. Noor saw the messages |

In the Caught pack and the crush call the character is written to reward honesty: excuses, pressure and lies cost the most.

**Why it is a skill.** This is not only about saying no. It is about getting what you need from a difficult conversation while the other person stays on your side: giving a reason instead of a complaint, offering a trade, knowing when to hold and when to move.

**Built on Sarvam**

- **Saaras** (`saaras:v4`) hears the player: real-time speech to text in code-mixed Hindi and English.
- **Sarvam 105B** (`sarvam-105b`, `sarvam-105b-conversations`) plays every character, tracks the negotiation, and writes the coaching note.
- **Bulbul** (`bulbul:v4-pro`, with `bulbul:v4-flash` as the fallback) speaks, with a different voice for each character. The v4-pro model acts: an angry caller sounds angry.
- **Sarvam Prism** (`sarvam-prism`) gives an independent opinion on the player’s intent, checks drafts against the rules and checks coaching advice.

One request scores the player's message, the game works out what that is worth, and another request speaks as the character. The game server owns the meter, the baseline, the result and the score, so the model cannot hand out a win.

## How a turn works

The referee and a separate intent check evaluate the player in parallel. Python settles the meter, offer and ending before asking the character to speak. The wording must fit that decision. A conflicting draft gets one rewrite and then a fixed line for the scenario. Both parents have to give permission on Goa. Distress ends play with a calm, fixed response and skips scoring, coaching and challenges.

A turn counts once. An abandoned draft cannot create a promise or change the meter. Hanging up finalizes pending speech. A disclosure still counts, and a player can accept the existing offer. An unheard counteroffer does not count. On a number-call timeout, the last committed offer stands.

**What callers remember.** The referee identifies promises, open questions and concrete tactics. Broken promises cost trust. Apologising can recover patience. Alternatives and trades can put pressure on the caller. Ask Mehta what matters to uncover one of five seeded circumstances. A staged plan, an estimate, immediate payment and a change in scope matter differently to Mehta, Vikram, Rohit and Mrs. Kapoor. Goa needs both a practical plan and reassurance.

**Scam and insurance scoring.** A scam win requires an explicit refusal and an exit or the caller giving up. Recognition, refusal, independent verification and a prompt exit earn separate credit. Insurance needs 120 active seconds and at least three meaningful exchanges. Each counts voiced time up to 28 seconds and 1.5 seconds per word, plus up to 15 seconds of acknowledged caller audio. The browser displays the server’s time after each exchange. Silence, repeated filler, setup and model latency earn nothing.

**Practice and replay.** Replay steps through the transcript, offers and meter without starting a new call. When a recording is available, seeking also selects the matching exchange. Retry restores the state before the weakest answer on a recorded call. Practice stays in your history and is excluded from best scores, level unlocks and rankings. Hard mode starts a fresh scored call with the same seed and a tougher caller. Picking up either version costs the usual token. Retry handles are private to the player and scenario, expire after 30 minutes, and can be evicted on restart or after 128 more handles.

## Added on 25 December 2026

- **Warm-up call.** Raju the chaiwala charges Rs 15 for a Rs 10 chai. It is the first thing a new player sees and is meant to be won.
- **Make your own call.** Type a situation or press "Say it" and say it out loud (Saaras writes it down), pick a food for the caller, and Sarvam 105B writes the call.
- **The moment it turned.** The result screen shows the line that moved the call most (the number, how convinced they were, or the meter), and what to say instead.
- **Challenge link.** “Send this to a friend” shares `/?call=<id>&beat=<score>`. A challenge respects the same Office prerequisites as the catalogue. The server checks them again before reserving a token.
- **Call of the day** and **Your skills** (four bars from the last 30 calls) on the home screen.

### Callers who know only what you told them (26 December 2026)

- **Two models, two jobs.** The character and the scoring used to share one request of about 9,000 characters of rules, notes and example lines, and the character kept repeating them: Papa said "do mahine" to a player who had never mentioned a date, and "ladkiyan" to one who had only said "daaru" (26 December 2026). Now a **referee** reads the whole level and the call, and scores the player's message. It never speaks. The game turns that score into patience, a number or a decision. The **character** then writes the line, from about 1,000 characters: who they are, who they are talking to, how to talk, the conversation, and one short note such as "Papa's patience is now 60 out of 100. You are 27% convinced." No scoring rules, no list of what would convince them, no examples.
- **Locks.** What a caller has to find out from the player is not in the character's request at all. The game still notes when the player has said it (the words first, then the judge, about 0.1 seconds), because nobody can say yes to something they have not been told about. A draft that brings it up first is written again; a second leak is replaced by a neutral line.
- **Every line is checked.** Before it is spoken, the judge compares the draft with what was really said (about 0.05 seconds): does it misunderstand the player, blame them for something they did not do, or bring up something about them that nobody mentioned? Then it is written again, once.
- **Small talk is free.** Until the caller knows why the player called, chatting costs no patience for the first 5 messages. "Kyun phone kiya?" comes after that. Dodging a caller who already suspects something (the milk, the flight) still costs.
- **Understand first.** A player said the study trip was two months away; Papa heard that they had hidden it for two months, and scolded them again for correcting him. The referee first writes in plain English what the message means (`means`) and whether it puts the caller right (`corrects`). That reading is only for scoring and the dashboard: the character answers the player's own words, so one wrong reading cannot spread. Only when the judge has already found that a draft misunderstood them is the reading sent along with the second try. Correcting the caller never costs patience, and neither does a question or a new subject, the first three times. While the player is still hiding something the caller suspects, no excuse earns points.
- **A vague answer costs a little.** A player won Goa in seven turns with patience going up after every single answer, "weak" ones too (26 December 2026). Now a weak answer costs a little, a good one moves the answer and not the mood, repeating yourself after an objection counts as no reason, and an unconvinced caller says what bothers them. Goa needs a spoken yes from both parents (`both` in `scenarios.py`).
- **The coach explains; it does not choose.** The same player had answered "hotel ka naam?" with "Taj, 30th December", and the coach said they had ignored the question and should say "Taj, 30th December". Now the game picks the answer that helped most and the one that helped least from the scores (`Game._moments`), the coach only explains those two, and the judge checks the note against the call. Advice that is still untrue after a second try is left out.
- **Callers can end the call, and so can you.** A player told Shalini "I won't be joining" and then "bye bye", and she only got angrier (26 December 2026). Now a goodbye ends the call at no cost (`walked`; the referee and the judge must agree, so a threat is not a goodbye). A caller cuts the call before zero when 40 patience goes in two answers, or after four answers in a row without a reason (`cut`), and the result says which. Hanging up yourself now also gives a result and a coaching note, once you have said something. `clings` in `scenarios.py` is for a caller who does not take a goodbye (Sharma ji).
- **A stuck player is told what would help.** After two answers that did not move them, the caller says what they still need to hear. The judge also looks for a real reason in each message (`Game._reason`), because the referee scored "my current job pays the same, and I get two days at home" as weak: it saw the demand and missed the reason.
- **Send and mute.** A turn ends after a short silence, which a noisy room never gives: with voices in the background it ran to the 28 second limit and the caller answered the background too. The paper plane ends the turn at once (the page sends the text `send` on `WS /call`, `turns.SEND` on the server). The microphone button mutes the player: the caller hears silence, so whatever was said before muting is still answered.
- **Voices in the background.** `backend/nearby.py` learns how loud the player is from the first three seconds they speak, and leaves out speech at least 16 dB quieter: a television, the next room. It keeps one loudness number for the call and nothing about the voice itself. After 5 seconds of nothing but quiet speech it starts learning again, in case they moved away from the microphone. It cannot tell apart two people at the same distance. Recognising the player's voice was tried on 58 saved calls (27 December 2026) and left out: set so that it loses almost none of the player's answers, it stops only about a third of other people's.
- **Consistent agreements.** The character can confirm only the offer or permission chosen by the rules. A misplaced yes in a draft triggers a rewrite.
- **Inside Instagram.** Google often blocks signing in inside another app's browser. There, "Sign in" first shows how to open the game in Chrome or Safari (`frontend/src/screens/Elsewhere.jsx`).
- **Man, woman or neutral.** The page asks once, before the first call, how callers should talk to the player, and who Arya and Noor are. It is never guessed from a name or a voice. `backend/gender.py` puts it in the instructions and corrects the common slips (sir/ma'am, rahe ho/rahi ho) in code. My profile and the call card can change it.
- **Conversation history.** The spoken transcript travels with the structured promises and concerns. Private game variables stay off the player’s screen.

### Later the same day (25 December)

- **Scam calls.** Refuse the fake inspector, bank or electricity office and get off the line. A greeting alone earns no victory.
- **Callers that sound angry.** The caller's voice follows the meter: a sigh when giving ground, anger below 38, shouting below 18, the same levels at which the face changes.
- **A judge.** Player-only questions run in one batch. A second batch checks the final wording, including each parent’s reply in Goa.
- **Callers that react like people.** A caller used to grow happier with every discount given (a guitar went from Rs 32,000 to Rs 26,000 while the patience rose from 70 to 90, 26 December 2026). `reports/human-research/` has a report on each level: how a real person would react, and what a good player could really get. `reports/Our callers against real people.md` compares that with the old engine. Mood (the meter) and position (the number, or how convinced they are) now move separately: giving ground never cheers a caller up, politeness lifts the mood twice at most, and bad news hurts first (`shock`). Winning means getting what a strong player usually gets from a real person: `target`, and for a smaller yes `yes` and `yes_at`. `stretch` keeps the size of the steps when a target moves. The research gives estimates, not measured rates.
- **A caller under pressure says so.** With `guarded`, someone pressed for a yes gets firm instead of explaining what would change their mind, and a threat ends the call (`fail`). A line that misunderstands the player twice is written a third time, away from the point it got wrong.
- **Levels that move by rule.** The model only judges how the player spoke (`tone`) and how much of a reason they gave (`push`: bad, none, weak, good, great). `backend/game.py` works out what that is worth for this level and this moment: the next number, how convinced the caller is, and the patience it costs. Each reason counts once, and each step is smaller than the one before. A player who is stuck gets a hint from the caller, in character. `ease` in `scenarios.py` makes a level easier or harder. A draft that goes backwards, leaps, says yes too early or repeats an earlier line is written again once.
- **One fair complaint.** "Bhaiya bahut mehenga hai, thoda toh kam kar do" is part of bargaining, so a mild complaint (`push`: plea) helps a little. It stops helping, and costs patience, when it is rude, when it comes again before a solid reason, or when the last two turns had no reason in them. A complaint said together with a reason is judged by the reason.
- **Long answers.** Sarvam's live transcriber sends an answer longer than about 18 seconds in pieces. `turns.py` waits for the last one; taking the first for the whole answer once left the caller replying one turn behind.
- **A price you accept is yours.** A player said "Done." to Rohit's Rs 25,000 and Rohit answered "Rs 28,000 is final" (25 December 2026). A caller can never put the price back up, least of all in reply to the player taking it: the call ends as a deal at the accepted number. Accepting never costs patience, and a caller cannot hang up in a rage in the same breath as a better offer.
- **Spoken amounts.** `backend/spoken.py` reads digits, Hindi number words and English number words. `backend/engine/dialogue.py` checks amounts and units against the decided offer after any language rewrite.
- **Say it back.** On the result screen, say the coach's better line out loud and see whether you said it.
- **Gets to the point.** The result says how many words the player spent before naming a number. Two new skill bars: "Gets to the point" and "Spots a scam".
- **Salary call** with two people on the line (HR and the hiring manager), in the Work pack.
- **One call in Marathi** (Kande Pohe), in its own pack at the end. Every other call starts in Hinglish, except The Empty Seat, which starts in English. The caller then follows the player's language.
- **Everything on screen is in English letters.** The caller's lines and what the player was heard to say are shown as people type Hinglish ("Theek hai sir, pachchees hazaar mein done"), on the call screen, the result screen and the developer dashboard. `backend/roman.py` does it with fixed rules and a list of common words, no model. The voice, the game and the saved calls keep Devanagari.
- **The home page is a playable call** (26 December 2026). It opens on "Your boss is a samosa". "Pick up" starts a short version of Mehta's call: up to three rounds, three replies each, 13 paths and four kinds of ending (you gave in, he hung up, you settled, you won). It follows the real rules: giving in ends the call, a bare no gets nothing, rudeness costs patience, only a reason moves the number. Each ending shows what it cost, and giving in brings a second call from the founder. No model, microphone or token is used. "Skip to why we built this" is there throughout. The rounds are data in `frontend/src/bossCall.js`, the words are in `tourScript.js` and the recordings come from `backend/tour_voice.py`; change them together. Two sections follow: why we built it, and who it is for. Their numbers come from `reports/Real time conversation skills gap.md`; check its "What to quote and what to avoid" list before changing one. The guided tour (`/#tour`) also plays Mehta's call, and he is the first call a new player is offered. This replaces the Raju and Papa versions described below.
- **A guided tour for first-time visitors.** Someone who has never been here sees one call with Raju played by the page itself, on the real screens. One thing at a time: each moment has one short line ("First, pick a call.", "You see your goal before it starts.", "When it turns green, it's your turn. Talk out loud."), a voice reads it out, a light falls on the one thing it is about, and then it moves on by itself. It shows what not to say ("Pandrah? Ye toh loot hai yaar!": his mood drops, the price stays) and what to say ("Roz aata hoon bhaiya. Exact change hai, das mein de do.": the price comes down), with a player's voice and Raju's. It takes about 55 seconds and ends by opening Raju's call for the player to try; signed out, it ends on "Sign in to call Raju", and the call opens after Google. Back, pause, voice off, Skip and Next are on the card (arrow keys, Space and Escape too); for someone who asked their device for less motion each step waits for Next. Nothing in the tour listens, records, reaches the game server or uses a token, so it also plays when the server is offline. It shows once (`scopecreep.tour` in the browser's storage); "See how a call goes" on the home screen, the About page and `/#tour` play it again. It does not open for someone who arrives by a challenge link or is on the way back from Google sign-in. The 15 voice lines were recorded once with Bulbul: the guide is `aparna_en_edtech`, Sarvam's pick for an English tutor, a little slower than talk; the player and Raju are Hindi voices. A voice is made for one language, and the first recording had a Hindi voice reading the English lines, which sounded bad. Every line is levelled to the same loudness and starts and ends softly (`python backend/tour_voice.py`, which writes `frontend/public/tour/*.mp3` and their lengths in `frontend/src/tour-clips.json`; run it again after changing a line or a voice). Code: `frontend/src/screens/Tutorial.jsx`.
- **One tap starts a call.** Tapping a call opens the call screen straight away; there is no separate "incoming call" screen any more. The situation, the goal and the fine print (language, headphones, token cost, recording) float over it for 5 to 8 seconds depending on how much there is to read, or 4 seconds for a call played before, and then the call begins by itself. "Start now" skips the wait; "Not now", Escape or the red button leaves. The microphone is asked for inside the tap, but the game server is contacted only when the call begins, so leaving before that uses no token. If the microphone is refused, the card stays, says why, and offers "Try again". A call opened from a friend's link, and every call for someone who asked their device for less motion, shows "Pick up" with no countdown. Code: `frontend/src/screens/Intro.jsx`, and `start(…, { hold: true })` and `begin()` in `useCall.js`.
- **The call card asks for the microphone.** Until it is on, a box with "Allow microphone" stands in place of "Pick up"; tapping it brings up the browser's own question. If the browser has blocked the microphone it will not ask again, so the box says how to switch it on for that browser, and "Pick up" comes back as soon as it is on. Code: `frontend/src/mic.js` and `frontend/src/screens/MicBox.jsx`.
- **Sign-in remembers the call you picked.** A signed-out player who taps a call is sent to Google and, on the way back, lands on that call with "Pick up", the same way a friend's link is kept.
- **Two calls removed.** "Canteen Ki Rani" (Tanya) and "Nahi Aunty, Rehne Do" (Bua ji and Mummy) are out of the game. Saved calls of either still open in the profile and the dashboard.

## Layout

```
backend/    Python game server: speech, characters, rules, scoring (WebSocket + a small HTTP API)
frontend/   React app (Vite): the whole interface
docs/       The PRD
```

The two are separate. The frontend only needs to know the backend's address.

## Offline regression checks

With the project dependencies installed, run these from the repository root. They use fake model responses, simulated microphone frames and temporary storage. They do not contact Sarvam or charge an account.

```sh
(cd backend && .venv/bin/python -m unittest discover -s tests)
(cd frontend && npm test && npm run build)
```

To test the database contract, apply the migrations in order to a disposable local Supabase database, then run `psql -X -v ON_ERROR_STOP=1 -f supabase/tests/call_integrity.sql` against it. The test transaction rolls back its fixtures.

## The testing rule

**No test call unless your code is on GitHub.** The hosted game server runs what is on `main`: push there, wait for the deploy, and play at https://scope-creep-three.vercel.app.

To test a branch, run the game server yourself. It enforces the same rule:

1. Commit your changes and push them to your branch.
2. Start the game server. It refuses to start if anything in `backend/` or `frontend/` is uncommitted or unpushed.
3. Play. If you edit code meanwhile, the next call is refused until you commit, push and restart.

Every call is logged in Supabase as it begins, with your name, the database's own time, and the exact commit. A call that cannot be logged is not played. Finished calls cannot be edited or deleted by players.

On your own machine the check stops mistakes, not somebody determined to get around it.

**Signing in.** Click "Sign in with Google" on the game page, and once on the dashboard. Each call is logged under the account signed in on the page. The page must also be the same code as the server: an old tab, build or Vercel deployment is refused.

**Players and tokens.** A new player gets 5 tokens. The database reserves one atomically at startup. The server confirms it after the browser finishes the opening audio. Failed starts return the token and daily slot. If a server disappears, the player’s next account read after three minutes returns any expired hold. The daily limits on creating calls and speech outside calls are `EACH_MADE_CALLS` (5) and `EACH_SAID` (25).

**Leaderboard.** Add each player’s best normalized score per built-in scenario, up to 100 points each. Profiles keep raw scores. Historical records without ranking points use their old scenario range at read time. Only verified, non-public calls count. Practice, custom calls, distress endings and unscored attempts stay off the board.

**Language.** The caller answers in the language the player speaks: Hinglish, English, Marathi, Bengali, Punjabi, Gujarati, Odia, Tamil, Telugu, Kannada or Malayalam. The first line is in the call's own language, because nobody has spoken yet. After that at least three words in another language switch the caller to it. Asking for a language ("I don't understand Hindi", "Tamil mein bolo") switches at once and holds: it then takes two messages in a row in another language to change it. The game itself never changes language: `backend/interpreter.py` puts what the player says into English for it, and puts the finished, checked line into the player's language just before it is voiced. So the score, the numbers and the coach work the same for everyone. Hinglish and English are heard as before; a second transcriber listens for any other language (`TwoEars` in `backend/turns.py`).

**Admins** play without tokens and are the only ones who can use the dashboard and see everyone's calls. In the Supabase SQL editor, with the email in lower case:

```sql
insert into admins (email, name, github) values ('person@example.com', 'Name', 'github-name');      -- add an admin
update players set tokens = tokens + 5 where email = 'person@example.com';                         -- give a player more tokens
```

## Hosting

Apply [the call integrity migration](supabase/migrations/20261227000000_call_integrity.sql) after the existing migrations and before rolling out the backend and frontend together. Keep `backend/private/` on persistent storage. The `game.sqlite3` file holds daily limits, signed-in custom scenarios and recent Office outcomes. Workers sharing that file share reservations. Independent hosts do not share those local counters or custom scenarios. The hosted campaign sync uses verified Supabase results and the latest timestamp followed by call ID. Each account keeps its prior wins and best scores.

Private calls use an incrementally written WAV and a JSON file. Public guest scenarios and progress live in memory on the host. Without `--save`, guest call logs omit transcripts, promises and recordings, and no practice checkpoint is retained after the call.

**Frontend on Vercel.** Linked to GitHub: a push to `main` updates the site, and other branches get a preview. The root directory is `frontend`. To set it up again, import the repo, set the root directory to `frontend`, and add the environment variable `VITE_BACKEND_URL` with the backend's https address. Vercel detects Vite by itself.

**Backend on a server (EC2).** The page is https, so the backend must be too: it needs a domain name and a certificate. `server.py` listens on `127.0.0.1:8765` and a proxy on the same machine handles https. (If the proxy is elsewhere, such as a load balancer, set `LISTEN_HOST=0.0.0.0` and open the port to the proxy only.)

1. **Clone the repo with git**, as the same user that runs the server. The server reads the commit from git, so a copied folder without `.git` will not start.
2. **Install and configure** as under "Run it on your own computer" below. In `backend/.env`, also set `ALLOWED_ORIGINS=https://scope-creep-three.vercel.app`.
3. **Run it with systemd**, for example `/etc/systemd/system/scope-creep.service`:

   ```
   [Unit]
   After=network-online.target
   Wants=network-online.target

   [Service]
   User=ubuntu
   WorkingDirectory=/home/ubuntu/scope-creep/backend
   ExecStart=/home/ubuntu/scope-creep/backend/.venv/bin/python server.py
   Restart=always
   RestartSec=5
   KillMode=mixed
   TimeoutStopSec=540

   [Install]
   WantedBy=multi-user.target
   ```

4. **Proxy with https.** With Caddy, the whole Caddyfile is below; it gets the certificate and passes WebSockets through by itself. Open ports 80 and 443, not 8765.

   ```
   api.example.com {
       reverse_proxy 127.0.0.1:8765
   }
   ```

5. **Point the page at it.** Set `VITE_BACKEND_URL=https://api.example.com` in Vercel and redeploy.

**What the pipeline runs on each push to `main`:**

```
cd /home/ubuntu/scope-creep
git fetch origin && git reset --hard origin/main
cd backend && uv pip install -r requirements.txt
sudo systemctl restart scope-creep
```

A restart lets calls in progress finish, so it can take several minutes; new calls are turned away meanwhile. `GET /health` answers `ok` and the running commit, so the pipeline can check the update took. Keep `backend/.env` and `backend/private/` on the server between deploys: both are ignored by git, and `private/` holds recordings that may not be uploaded yet.

## Run it on your own computer

Only needed to test a branch before it reaches `main`. You need Python 3.12, `uv` and a Sarvam API key.

```
cd backend
uv venv --python 3.12
uv pip install -r requirements.txt
cp .env.example .env        # then fill it in; ask a teammate for the two Supabase values
.venv/bin/python server.py
```

Then start the page with `VITE_BACKEND_URL=http://127.0.0.1:8765 npm run dev` in `frontend/` (after `npm install`) and open http://127.0.0.1:5173. Sign in, allow the microphone, and use headphones, or the character will hear itself.

One link for guests: run `npm install` and `npm run build` in `frontend/`, then `.venv/bin/python server.py --public` in `backend/`. The game server then serves its own copy of the page and prints a temporary public link (needs `cloudflared`).

## Backend API

| Route | What it returns |
|---|---|
| `GET /api/scenarios` | `{"scenarios": [...], "recording": true or false, "signin": the Supabase project, or null}` |
| `WS /make` | Send `{text, food, token}` to create a scenario or `{list: true, token}` for the player’s saved scenarios. Public guests send a temporary `guest` id. |
| `WS /say` | Say a situation instead of typing it. The browser sends `{"token": sign-in}`, then the same 30 ms audio frames (30 seconds at most), then the text `done`; the answer is `{"text": ...}` from Saaras, or `{"error": ...}`. At most `MAX_SAID` (90) a day. With `"target": "a line"` (and optionally `"lang": "mr-IN"`) beside the token it is a drill: the answer also has `match`, from 0 to 1, Sarvam Prism's estimate that the player said that line, or null if the judge did not answer |
| `GET /health` | `ok` and the running commit |
| `WS /call` | Send `{scenario, token, page, as, them}` plus optional `retry` or `hard` and `again`. Public guests send a temporary `guest` id. The server loads progression and earlier promises. |

After `start` the server sends `lines`, binary 24 kHz mono PCM16 chunks, `next_line` at speaker boundaries and `audio_end`. Acknowledge with `played` after the last buffer ends or `audio_error` on failure. Send `interrupt` only for interruptible replies. On `listening`, stream 30 ms frames of 16 kHz mono PCM16. Use `send` for a forced endpoint, `retry` after a recoverable failure and `hangup` to finish. Results arrive before coaching. A null note, disconnect or 25-second wait ends the writing indicator.

## How it works

| File | What it does |
|---|---|
| `backend/scenarios.py` | Every call: who is calling, what they want, the baseline to beat, the character's instructions |
| `backend/game.py` | Coordinates player evidence, the decision, character drafts and a single commit |
| `backend/engine/` | Referee instructions, rules, tactics, memory, dialogue checks, safety, scoring, coaching and practice checkpoints |
| `backend/voice/` | Adaptive pauses, cancellation, shared deadlines and streaming playback |
| `backend/storage.py` | Host-local SQLite reservations, custom scenarios and campaign progress awaiting sync |
| `backend/context.py` | What the character is told, checks for leaks, and a record of every request for the dashboard |
| `backend/gender.py` | How to speak to the player and how a character speaks of themselves |
| `backend/turns.py` | Turn-taking. Transcribes while you speak and prepares a reply at the first pause |
| `backend/nearby.py` | Leaves out speech much quieter than the player's: a television, the next room |
| `backend/server.py` | HTTP API, the audio WebSocket, and saving calls |
| `frontend/src/useCall.js` | The call in the browser: microphone, playback, messages from the server |
| `frontend/src/screens/` | Home, Tutorial (the guided tour), Call with Intro (the situation floated over it before it begins), Result and About screens |
| `frontend/src/cast.jsx` | The characters, all food: each caller's shape, colours and live face, and the moods that follow the meter |
| `frontend/src/paint.js` | Paints the shaded bodies in the browser, so there are no image files |
| `frontend/src/sounds.js` | The ring and the small sounds, made in code |
| `frontend/src/styles.css` | Every colour, size and animation. Phone first; the wide layout for laptops is the block at the end |
| `frontend/src/progress.js` | Account-specific best scores, skill history, prerequisites and timestamped campaign progress. Old unowned browser entries are ignored. |
| `backend/custom.py` | Writes a call from the player's own description ("Make your own call") |
| `backend/interpreter.py` | Stands between the game and a player who speaks another language than the game does |
| `backend/roman.py` | Writes Devanagari in English letters for everything shown on the page and in the dashboard |
| `backend/spoken.py` | Reads the numbers a line says out loud, so the number on the table is one the caller said |
| `frontend/src/screens/Custom.jsx` | The "Make your own call" card: describe it, pick a food |

Calls are saved to `backend/private/calls` (JSON and audio), which is never committed. They are then uploaded to Supabase, with the audio compressed. With `--public` only numbers are kept (length, cost, result), no words or audio, unless you add `--save`; the page then tells players the call is recorded.

## Developer dashboard

See what happened in every call by every player, on which code, what it cost and where it went wrong:

```
cd backend
uv pip install -r requirements-dashboard.txt     # once; adds search by meaning
.venv/bin/python dashboard.py                    # then open http://127.0.0.1:8766 and sign in
```

It shows cost, tokens, length, score and patience per call and per scenario, the player lines that won or lost patience, how long replies took, money spent on replies nobody heard, and calls that look broken. Open a call for its transcript, patience chart and audio.

**What the models were sent.** Under each turn of a call, open "What the models were sent" to read every request of that turn word for word, in order: which model, why, each labelled part, what it answered, tokens and time. The line itself names what was added to the caller's instructions on that turn, and the right-hand column says what was unlocked and why. Blue parts are new from this turn, orange ones are sent for this turn only. Rewrites, dropped drafts, the judge and the coach are there too. "What each character is told", at the top of the dashboard, shows the same for all calls before anyone plays them: told from the start, held back until the player says it, sent for one turn, and never sent. Calls saved before 26 December 2026 have no record of this.

It also estimates the Sarvam credits left. Sarvam offers no way to read the balance, so somebody types in Credits Left from Sarvam's billing page, and the cost of every logged call on the same key is subtracted from then on. Re-enter it now and then: spending outside logged calls is not seen.

Search works on words in either script ("paise" finds the Devanagari spelling) and on meaning ("player asks for a discount"). It uses no LLM: a small embedding model runs on your machine, downloaded the first time (about 220 MB).

It shows the whole team's calls from Supabase, plus older ones on your machine, and can filter by player and code version. It answers only on your own machine, because the transcripts are private. Calls saved before 25 December's usage metering show estimated cost, marked `~`. Prices are in `backend/usage.py`; check them against Sarvam's pricing page now and then.

| File | What it does |
|---|---|
| `backend/version.py` | The testing rule: is this exact code on GitHub? |
| `frontend/src/auth.js` | Google sign-in on the game page |
| `backend/team.py` | Accounts, and sending calls to and from Supabase |
| `supabase/migrations/` | The tables, and who may do what |
| `backend/usage.py` | Counts tokens, speech seconds and voiced characters during a call, and prices them |
| `backend/insights.py` | Turns saved calls into metrics and warnings. Warning rules and thresholds are at the top |
| `backend/search.py` | Search by word and by meaning |
| `backend/dashboard.py`, `backend/dashboard.html` | The local server and the page |

## Add a call

Add an entry to `SCENARIOS` in `backend/scenarios.py`. There are four kinds: `number` (haggle over days, rupees, features), `persuade` (get a yes), `stall` (keep them on the line) and `refuse` (a scam: give nothing, then hang up; the meter is the caller's hold on the player, and it needs a `fail` that says what giving in means). Copy the closest existing call and change it.

The character is told only `seen` and `knows`. Everything else is for the referee, the coach and the game, so put nothing in `knows` that you do not want to hear on the call:

- `seen`: who the caller thinks the player is.
- `knows`: one to three short sentences: the person, and only the facts they cannot do without. No topics to raise, no phrases, no examples.
- `views`: for the referee: what they think about the matter, what moves them and what angers them. `agenda`: rarely, things the character themselves is up to on the call.
- `openings`: two or three first lines.
- `locks`: what they learn only from the player. `news`, `ask` and `no` tell the judge when it has been said, `sure` or `words` are patterns that open it, `leak` is what the caller may not say before that, `views` is for the referee. `free: False` when keeping quiet should cost the player.
- `gender` on each character, or `either` with two voices when the player chooses. Write `{man|woman|neither}` where the words depend on the player and `<woman|man>` where they depend on the caller.

Check the result under "What each character is told" in the dashboard.

Five optional fields: `fail` (something the player can do that loses at once), `second` (for two or three characters: who speaks when, instead of the usual one short reaction; at most two lines a turn), `endings` (the call's own words for a result), `gentle` (a sincere call: nobody loses their temper on screen and a loss is worded kindly) and `lang` (`mr-IN` for a call in Marathi, `en-IN` for English only; the voice must be one that speaks it). A new `pack` name gets its own section on the home screen; add a line for it to `ORDER` and `NOTES` in `frontend/src/screens/Home.jsx`.

**The character comes for free.** Every caller is something to eat: Mehta is a samosa, Papa is a coconut, Mummy is a raw mango. A cast id the frontend has not seen gets something from the pantry (a laddu, a momo, a mirchi), a screen colour and a face made up from the id, the same every time, with every mood and the talking mouth. To draw one by hand instead, add an entry under the same id to `CAST` in `frontend/src/cast.jsx`: the food's name, a shape, three colours, where the eyes and mouth sit, and any extras (a leaf, a bindi, a headset). Do not make the body red: callers turn red as they lose patience.

Open the page at `/#cast` to see every caller in every mood. Add `?try=landlord,hr` before the `#` to see what a new id would look like before you write the call.

## Voice and judge

`VOICE_MODEL` (default `bulbul:v4-pro`) is the voice. It is a beta model that acts out `<angry>`, `<shout>` and `[SIGH]` at the start of a line. If it refuses a line or a speaker, that line is spoken by `bulbul:v4-flash` with no tag, because v4-flash reads tags out loud. Set `VOICE_MODEL=bulbul:v4-flash` to turn the acting off.

Referee and intent requests run in parallel. A turn has a shared 16-second budget across retries, dialogue validation and synthesis. Reply workers and voice generators run on separate pools. Only validated words enter the audio stream. If a stream breaks mid-reply, the player can read the complete caption. The fixed distress response never receives an emotion tag.

## Limits

`MAX_LIVE_CALLS` (default 3) and `MAX_CALLS` (default 150 a day) stop a shared link from using up the credits. Each call also has its own time limit.

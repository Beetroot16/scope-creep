# Bugs and to-do

Last updated 25 December 2026, after the first five calls from friends through the public link (3 Goa Trip, 1 guitar, 1 Bua ji) plus my own scripted tests. Requirement numbers refer to docs/PRD.md section 13.

## Bugs

### Rules and characters
- [ ] **Goa Trip is too hard.** Papa's patience fell to 0 in both finished calls. In one, the player offered own savings, friends he knows, parents' numbers, a day-by-day plan and daily calls, which are the things his instructions say soften him. In the other the player was mild throughout and patience still went 60 to 0 in six turns. Look at the mood_change per turn in the saved JSON, then rebalance the prompt or the starting meter.
- [ ] **Deal detection is inconsistent** (improved on 25 December 2026: the judge and the rule for taking the number on the table; see "Not tested yet"). "2 din mein kar dunga, pakka" closed the deal with Mehta in one run and not in another. Check the `agreed` field across saved calls. Possible fix: a server-side check when the player's words contain the character's current number plus an acceptance word.
- [ ] **Mehta's stubbornness varies between runs.** The same good argument (phased delivery) moved him in one run and got nothing in another.
- [ ] **No proper blow-up at zero.** When the meter hits 0 the last line is often ordinary pushback, then the call just ends. The final line should be a clear hang-up.
- [ ] **A big jump can close the deal early.** Mehta went from 15 days to accepting 35 in one turn. A rule against this was added to the prompt but has not been re-checked.

### Speech
- [ ] **Numbers get garbled both ways.** Speech recognition heard a budget as "20. 2000". The voice confirmed Rs 25,000 as "dhai das hazaar". The score was right because it uses the number field, but the player hears nonsense. Options: tell the model to write numbers as words it can say, or format numbers in code before voicing.
- [ ] **A pause of about 0.85 s ends the player's turn.** Not seen cutting anyone off in the friend calls, but players speak in long turns with many fillers, so keep watching.
- [ ] **Voices were chosen by name, never auditioned.** Listen to each character and swap where the voice does not fit.

### Interface
- [ ] **The new screens have only been checked in headless Chrome, against a scripted fake server.** Home, brief, call, result and about were looked at in screenshots at 390x780 and 360x640 and in the laptop frame, with a made-up call played through them. Not yet checked: a real call with the real backend, a real phone, Safari.
- [ ] **The laptop layout has only been checked in headless Chrome** (1280x680, 1440x820, 1920x1050) with the scripted fake call. Windows narrower than 900px or shorter than 600px still show the phone on a wall. Not checked: Safari, Firefox, a real call.
- [ ] **Coaching note sometimes comes back in Hinglish, sometimes in English.** Pick one.

## Not tested yet
- [ ] **One fair complaint** (`push`: plea in `backend/game.py`, 26 December 2026). The rules were checked with made-up judgements only. Whether the real model tells a mild complaint ("bahut mehenga hai, thoda kam kar do") from a flat no, an accusation ("ye to loot hai") and a reason has not been checked. Play Raju and Rohit, complain once, twice in a row, and with a reason.
- [ ] **One tap starts a call** (`frontend/src/screens/Intro.jsx`, `useCall.js`, 25 December 2026). Checked in headless Chrome with a stand-in server, socket and microphone at phone and laptop sizes: the countdown, "Start now", "Not now" (no socket opened, microphone released), a refused microphone and "Try again", a slow microphone prompt, a hidden tab, a friend's link, reduced motion, "Call again", and the longest situations down to 320x568. Not checked: a real microphone prompt on iOS Safari and Android Chrome (the reason the microphone is asked for inside the tap), the real server and its token charge, and whether 5 to 8 seconds is enough to read the longest situations. A real trip to Google and back with a call picked has not been made either; only that the pick is stored was checked.
- [ ] **The guided tour** (`frontend/src/screens/Tutorial.jsx`, 25 December 2026). The first recording sounded very bad (Dhruv, 26 December 2026): the guide was a Hindi voice reading English. It was recorded again with `aparna_en_edtech`, levelled, and played whole with soft starts and ends, and nobody has heard that version yet. Each of the 15 recordings was given back to Saaras, which wrote down the line as written, but whether the guide, the player (`manan_hi_conversational`) and the pacing sound right needs ears. `python tour_voice.py --guide <voice>` records the guide's lines in another voice. Checked in headless Chrome only, with a stand-in for the game server: it plays itself from Start to Raju's call at 390x780, 360x640 and 1280x800, every recording starts in order, pause and voice-off stop and pick up where they were, Back, Skip, replay from home and About, signed out it waits on "Sign in to call Raju", with reduced motion each step waits for Next, and a second visit goes straight to home. Not checked: on a real phone, in Safari or Firefox (no circle animation between screens there; on iOS the voice depends on the Start tap unlocking sound), with a screen reader, or by anyone who has not seen the game before, which is the only test that says whether it explains anything.
- [ ] **The number on the table follows the voice** (`backend/spoken.py` and `Game._review`, 25 December 2026, not on main yet). The client call of 18:19 replayed exactly as it was said ends at turn 4 with "You got 2 extra features", 8 times in 8. The player's lines from the three calls said again to the live model: no number moved without being said in 43 moves; Rohit closed on "Done." 4 times in 4. On the code before, the client lines ended in a deal 1 time in 5. Not played by a person, and nobody has listened to how the voice reads prices written in digits ("27500"): about a quarter of caller lines already had digits before this. Mrs. Kapoor now comes down one feature at a time more often, so that call may feel harder. The judge misses a number that is only implied by a list ("dark mode aur ek feature" for two); the old number stays on screen until she says one. `spoken.py` knows Hindi and English number words only; the one Marathi call has no number to haggle.
- [ ] **English letters on screen** (`backend/roman.py`, 25 December 2026). Checked on the 700 different words in the saved calls, one scripted call through the real server, and the dashboard's call list. Not looked at in a browser. Odd spellings are fixed by adding the word to `WORDS`. Sarvam's transliteration API was tried first and dropped: 0.7 to 0.9 s a line, and it changed words ("पंद्रह रुपये हुए" became "Pandey Rs.").
- [ ] **Nothing added in the evening of 25 December 2026 has been heard by a person.** The scam calls, the salary call, the Marathi call, the judge and the acting voice were played by a script that speaks the player's lines with text to speech into the real server code and the real models (13 scripted calls). The screens were checked in headless Chrome against a fake server. Play each one by voice.
- [ ] **`bulbul:v4-pro` is a beta voice model.** Its price is not in `usage.py`, so the cost shown for voice is the v4-flash price. Listen to whether `<angry>` and `<shout>` sound right on each of the voices, and whether the sigh is too much.
- [ ] **The Marathi call needs a Marathi speaker** to read Aai's lines and to play it. The coach's line to say back is in Marathi; the rest of the note is in English.
- [ ] Scam calls: play them scared, play them angry, read out a made-up OTP. Giving the code and then cutting the call at once is a loss; check it by hand.
- [ ] The developer dashboard reads the new calls (scam endings, the judge's opinion on each turn); checked by loading scripted calls through `insights.load`, not by looking at the page. Restart `dashboard.py` after pulling, or new calls show without their titles.
- [ ] A caller sometimes makes one very large step (Rohit went from Rs 32,000 to Rs 25,000 on a polite first ask in one replay). The step size is only in the instructions, not enforced.
- [ ] Number calls now end when the caller comes to the number the player asked for, or the player takes the number on the table, even if the model forgets to report the deal (Raju said "ठीक है, नौ रुपये" and the call went on, 25 December 2026). Checked by replaying that call 8 times and a guitar haggle 3 times against the real model, not by voice. Watch for calls that end too early.
- [ ] Office levels 3 and 4 (Mrs. Kapoor, Pandey ji), the insurance stall, and the timeout ending have never been played.
- [ ] **The 19 calls added on 25 December 2026 have never been played against the real models.** Work, Family, Campus, Friends, Caught, and the café and bank calls. They were only checked to load, to build their instructions and to produce a result for every ending. Play each once and tune the difficulty; the number calls (leave, KT marks, Genshin sessions, café wait, loan rate) need it most, because the steps are small numbers.
- [ ] The new calls reuse the nine voices already in use. Audition them: Arya, Noor, Kabir, Rajesh, Jatin, Mr. Iyer, Deshmukh sir and Sharma ji have never been heard.
- [ ] The coming-out call is marked `gentle`. Have someone it is about read the script and play it before it goes on a public link.
- [ ] Nobody has played the Office pack through the public link, so memory between levels is only checked by one scripted opening line.
- [ ] **Everything added on the afternoon of 25 December 2026 has only been checked with a fake server in headless Chrome:** the food characters, the warm-up call (Raju), the turning-point card, the challenge link, the call of the day and the skill bars. Play each once.
- [ ] "Make your own call" was tried twice against the real model before its instructions were last reworded. Make three or four calls and read what comes back: the first try once put the player's line in the caller's mouth.
- [ ] The "Say it" button on "Make your own call" has not been pressed by a person: the server route was tested with a recorded sentence, the browser's microphone part was not.
- [ ] The Empty Seat (Campus) is the first English-only call and the first call with three characters. Checked only with a scripted fake server: never played with the real model, and its three English voices were chosen by name, not heard. Listen for whether the three sound different, whether Gunjan and Kuhu get enough lines, and whether the "Reeva is on mute" trap happens once and makes sense.
- [ ] Safari and mobile browsers.
- [ ] More than one call at the same time.

## To do
- [ ] Hosted backend and the testing rule: `version.py` needs a git checkout, so the server will not start on a host without one yet.
- [ ] Hosting (PRD 10). Frontend is on Vercel at https://scope-creep-three.vercel.app, deployed from GitHub on every push to `main`. Its `VITE_BACKEND_URL` is `http://127.0.0.1:8765`, so it only works on a machine running the backend; change it and redeploy once the backend is on Render. The backend cannot run on Vercel because calls are long WebSocket connections; pick a host for it (Render, Railway, Fly.io or a VM) and set `ALLOWED_ORIGINS`. Until then the link is a temporary tunnel that changes on every restart.
- [ ] The React call, brief and result screens have only been built, not played. Play one full call in the browser after the split.
- [ ] Measure credits per call (PRD success measures). New calls now record real usage; play a few full ones and read the figure off the dashboard, then compare with the credits Sarvam actually deducted.
- [ ] Interrupt the character by talking over it (PRD 11).
- [ ] Challenge a friend: share link carries the scenario and score to beat (PRD 12). The share button currently sends only text and the home link.
- [ ] Co-op on one device (PRD 13).
- [ ] Remaining Everyday call: train seat. (Leave approval is written, in the Work pack.)
- [x] Caught pack written: cigarettes, exam chit, the flight, the affair. Still to write from PRD 7: drinking, the bag, the parental tracker.
- [ ] Ideas from the team's list that are not calls yet. "Partner finds out you are gay" was left out on purpose (PRD 16: it treats being gay as the thing you were caught at); it needs a different goal before it is written. "Movie characters choose another storyline" is a new mode and uses other people's characters. "Tag team with a friend" is the co-op feature above.
- [x] New visual direction (PRD 8). Done on 25 December 2026: characters drawn in code as food with faces (`frontend/src/cast.jsx`), one colour per caller, the meter shown on the caller's face, sounds, and motion on every screen. Left to do: hand-draw callers for new calls as they are added (new ids get a generated one until then), and listen to the ring and the win and lose sounds on a phone speaker.
- [x] Summarise backend/private/calls: done as `backend/dashboard.py`.
- [ ] Ask the organisers whether the turn-taking code from before 25 December is allowed.

## Working
- Full voice call end to end, replies 1.1 to 1.7 s after the player stops, including over the public link.
- Guitar call played as designed: the player used Rohit's own lines against him and closed at Rs 25,000 in four turns.
- Caving to a bad number is scored as a loss; insults drain the meter.
- Every call is saved to private/calls (JSON and audio), with a notice on the page.

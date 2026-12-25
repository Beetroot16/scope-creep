# Bugs and to-do

Last updated 25 December 2026, after the first five calls from friends through the public link (3 Goa Trip, 1 guitar, 1 Bua ji) plus my own scripted tests. Requirement numbers refer to docs/PRD.md section 13.

## Bugs

### Rules and characters
- [ ] **Goa Trip is too hard.** Papa's patience fell to 0 in both finished calls. In one, the player offered own savings, friends he knows, parents' numbers, a day-by-day plan and daily calls, which are the things his instructions say soften him. In the other the player was mild throughout and patience still went 60 to 0 in six turns. Look at the mood_change per turn in the saved JSON, then rebalance the prompt or the starting meter.
- [ ] **Bua ji and Mummy: taking the money is not caught.** A player said "theek hai, de dijiye" and then "Thank you" and the call carried on. `failed` was never set. Same thing happened in a scripted test.
- [ ] **Bua ji and Mummy: the two characters are incoherent.** Mummy's lines contradict each other ("let them take it", then "do not take it"), and Bua ji reversed herself after handing over the money. The two-character instructions need a rewrite and probably a clearer rule for who speaks when.
- [ ] **Deal detection is inconsistent.** "2 din mein kar dunga, pakka" closed the deal with Mehta in one run and not in another. Check the `agreed` field across saved calls. Possible fix: a server-side check when the player's words contain the character's current number plus an acceptance word.
- [ ] **Mehta's stubbornness varies between runs.** The same good argument (phased delivery) moved him in one run and got nothing in another.
- [ ] **No proper blow-up at zero.** When the meter hits 0 the last line is often ordinary pushback, then the call just ends. The final line should be a clear hang-up.
- [ ] **A big jump can close the deal early.** Mehta went from 15 days to accepting 35 in one turn. A rule against this was added to the prompt but has not been re-checked.

### Speech
- [ ] **Numbers get garbled both ways.** Speech recognition heard a budget as "20. 2000". The voice confirmed Rs 25,000 as "dhai das hazaar". The score was right because it uses the number field, but the player hears nonsense. Options: tell the model to write numbers as words it can say, or format numbers in code before voicing.
- [ ] **A pause of about 0.85 s ends the player's turn.** Not seen cutting anyone off in the friend calls, but players speak in long turns with many fillers, so keep watching.
- [ ] **Voices were chosen by name, never auditioned.** Listen to each character and swap where the voice does not fit.

### Interface
- [ ] **Brief, call and result screens have never been looked at by me.** Only the home screen was checked, in headless Chrome. Check all four on a real phone.
- [ ] **Coaching note sometimes comes back in Hinglish, sometimes in English.** Pick one.

## Not tested yet
- [ ] Office levels 3 and 4 (Mrs. Kapoor, Pandey ji), the insurance stall, and the timeout ending have never been played.
- [ ] Nobody has played the Office pack through the public link, so memory between levels is only checked by one scripted opening line.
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
- [ ] Remaining Everyday calls: leave approval, train seat.
- [ ] Caught pack, after the team decides which scenarios stay (PRD 14 and section 16).
- [ ] New visual direction (PRD 8). The current look is a first pass.
- [x] Summarise backend/private/calls: done as `backend/dashboard.py`.
- [ ] Ask the organisers whether the turn-taking code from before 25 December is allowed.

## Working
- Full voice call end to end, replies 1.1 to 1.7 s after the player stops, including over the public link.
- Guitar call played as designed: the player used Rohit's own lines against him and closed at Rs 25,000 in four turns.
- Caving to a bad number is scored as a loss; insults drain the meter.
- Every call is saved to private/calls (JSON and audio), with a notice on the page.

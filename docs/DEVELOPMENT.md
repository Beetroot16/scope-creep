# Developing and running Scope Creep

Back to the [README](../README.md). How the game decides things is in [HOW_IT_WORKS.md](HOW_IT_WORKS.md).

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

For a temporary tunnel, run `npm install` and `npm run build` in `frontend/`, then `.venv/bin/python server.py --public` in `backend/`. The game server then serves its own copy of the page and prints a temporary public link (needs `cloudflared`). Visitors must sign in with their own accounts. Allow the tunnel’s Google sign-in return URL in Supabase before testing. The tunnel never lends visitors the host’s account.

## Layout

```
backend/    Python game server: speech, characters, rules, scoring (WebSocket + a small HTTP API)
frontend/   React app (Vite): the whole interface
docs/       The PRD, these guides, and the media in the README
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
**Admins** play without tokens and are the only ones who can use the dashboard and see everyone's calls. In the Supabase SQL editor, with the email in lower case:

```sql
insert into admins (email, name, github) values ('person@example.com', 'Name', 'github-name');      -- add an admin
update players set tokens = tokens + 5 where email = 'person@example.com';                         -- give a player more tokens
```

## Hosting

Apply [the call integrity migration](../supabase/migrations/20261227000000_call_integrity.sql) after the earlier migrations, then [recent skills](../supabase/migrations/20261228000000_recent_skills.sql) before rolling out the backend and frontend together. The latter adds the signed-in, read-only `my_recent_skills()` function. Existing browser history still works if the function is unavailable. Keep `backend/private/` on persistent storage. The `game.sqlite3` file holds daily limits, signed-in custom scenarios, recent Office outcomes, practice snapshots and playtest participation. Keep players on a host that shares this file for retries and playtest follow-ups. Workers sharing that file share reservations. Independent hosts do not share those local counters or custom scenarios. The hosted campaign sync uses verified Supabase results and the latest timestamp followed by call ID. Each account keeps its prior wins and best scores.

Private calls use an incrementally written WAV and a JSON file. The regular server keeps owner-scoped retries for seven days. Temporary tunnels keep scenarios and progress in memory. Without `--save`, tunnel logs omit transcripts, promises and recordings, and no practice checkpoint is retained.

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

## Limits

`MAX_LIVE_CALLS` (default 3) and `MAX_CALLS` (default 150 a day) stop a shared link from using up the credits. Each call also has its own time limit.

## Backend API

| Route | What it returns |
|---|---|
| `GET /api/scenarios` | `{"scenarios": [...], "recording": true or false, "signin": the Supabase project, "hint_study": true or false}` |
| `WS /make` | Send `{text, food, token}` to create a scenario or `{list: true, token}` for the player’s saved scenarios. |
| `WS /say` | Say a situation instead of typing it. The browser sends `{"token": sign-in}`, then the same 30 ms audio frames (30 seconds at most), then the text `done`; the answer is `{"text": ...}` from Saaras, or `{"error": ...}`. At most `MAX_SAID` (90) a day. With `"target": "a line"` (and optionally `"lang": "mr-IN"`) beside the token it is a drill: the answer also has `match`, from 0 to 1, Sarvam Prism's estimate that the player said that line, or null if the judge did not answer |
| `GET /health` | `ok` and the running commit |
| `WS /call` | Send `{scenario, token, page, as, them}` plus optional `retry` or `hard` and `again`. The [opt-in playtest](HINT_STUDY.md) adds `study: "mehta-v1"` to the first Mehta call. The server loads progression and earlier promises. |

After `start` the server sends `lines`, binary 24 kHz mono PCM16 chunks, `next_line` at speaker boundaries and `audio_end`. Acknowledge with `played` after the last buffer ends or `audio_error` on failure. Send `interrupt` only for interruptible replies. When help is due, the server sends `nudge` (`{text, turn}`) at the end of playback or on interruption, before `listening`. Show it on the matching player turn, keep it through `again` and clear it on `heard`. Send `hint_seen <turn>` once after the hint paints in a visible tab. On `listening`, stream 30 ms frames of 16 kHz mono PCM16. Use `send` for a forced endpoint, `retry` after a recoverable failure and `hangup` to finish. Open the socket only once the page's AudioContext is running. If the browser pauses it later, send `audio_paused` at once and `audio_running` when it plays again, whoever is speaking. While paused, send neither `played` nor `audio_error`: the server waits for the pause, then allows the full playback time again, up to 60 extra seconds for each reply. Results arrive before coaching. A null note, disconnect or 25-second wait ends the writing indicator.

## What each file does

| File | What it does |
|---|---|
| `backend/scenarios.py` | Every call: who is calling, what they want, the baseline to beat, the character's instructions |
| `backend/game.py` | Coordinates player evidence, the decision, character drafts and a single commit |
| `backend/engine/` | Referee instructions, rules, tactics, memory, dialogue checks, safety, scoring, coaching and practice checkpoints |
| `backend/engine/nudge.py`, `backend/engine/hint_lines.py`, `backend/nudge_trial.py` | The hint on the player's screen when the call goes in circles, and the trial that measures whether hints help (real models, costs credits) |
| `backend/voice/` | Adaptive pauses, cancellation, shared deadlines and streaming playback |
| `backend/storage.py` | Host-local SQLite reservations, custom scenarios and campaign progress awaiting sync |
| `backend/context.py` | What the character is told, checks for leaks, and a record of every request for the dashboard |
| `backend/gender.py` | How to speak to the player and how a character speaks of themselves |
| `backend/turns.py` | Turn-taking. Transcribes while you speak and prepares a reply at the first pause |
| `backend/nearby.py` | Leaves out speech much quieter than the player's: a television, the next room |
| `backend/server.py` | HTTP API, the audio WebSocket, and saving calls |
| `frontend/src/useCall.js` | The call in the browser: microphone, playback, messages from the server |
| `frontend/src/sound.js` | Notices when the browser pauses the sound, and tries to resume it |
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

Each saved call has a `connection` field, and the server prints the same as one `ended:` line: `by` (`hangup` if the player pressed it, `socket` if their connection closed, `game` for the rest), the WebSocket `close_code` (null if the connection was still open) and `close_reason` (`hangup` if they pressed it before their first turn), `pauses` and `paused_s` for the browser's sound, whether the page sent `audio_error`, and the `browser` and `os` names. Without saving (`--public`), the reason, browser and system are left out.

## Developer dashboard

The [hint report](HINT_STUDY.md) counts verified, synced calls from enrolled accounts. It works across the full local dashboard archive, regardless of call-list filters. A local recording alone cannot enter this report.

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

# Scope Creep

A voice game for practising the calls you dread. An AI character phones you (a product manager who wants a month of work in 2 days, a salesman whose price is "already discounted", a bua pushing money into your hand) and you talk your way out, out loud, in Hinglish.

Built for the Sarvam Year-End Hackathon 2026, Learn a New Skill track. The full plan is in [docs/PRD.md](docs/PRD.md).

## Layout

```
backend/    Python game server: speech, characters, rules, scoring (WebSocket + a small HTTP API)
frontend/   React app (Vite): the whole interface
docs/       The PRD
```

The two are separate. The frontend only needs to know the backend's address.

## Run it locally

You need Python 3.12, Node 20 or newer, and a Sarvam API key.

Backend:

```
cd backend
uv venv --python 3.12
uv pip install -r requirements.txt
cp .env.example .env        # then put your key in it
.venv/bin/python server.py
```

Frontend, in a second terminal:

```
cd frontend
npm install
npm run dev
```

Open the address Vite prints (http://localhost:5173) in Chrome and allow the microphone. Use headphones, or the character will hear itself. In development the frontend talks to http://127.0.0.1:8765.

One link for friends: run `npm run build` in `frontend/`, then `.venv/bin/python server.py --public` in `backend/`. The backend serves the built frontend too and prints a temporary public link (needs `cloudflared`).

## Hosting

**Frontend on Vercel.** Import the repo, set the root directory to `frontend`, and add the environment variable `VITE_BACKEND_URL` with the backend's https address. Vercel detects Vite by itself.

**Backend somewhere that keeps a process running.** It cannot go on Vercel: a call is one long WebSocket connection with audio streaming both ways, and Vercel functions do not hold connections open like that. Use a host that runs a long-lived server (Render, Railway, Fly.io or a small VM). Set `SARVAM_API_KEY`, and set `ALLOWED_ORIGINS` to the Vercel address so only your frontend can use it. The host must serve it over https so the browser can open `wss://`.

## Backend API

| Route | What it returns |
|---|---|
| `GET /api/scenarios` | `{"scenarios": [...], "recording": true or false}` |
| `GET /health` | `ok` |
| `WS /call` | One call. The browser sends `{"scenario": id, "carry": [...]}`, then 30 ms frames of 16 kHz 16-bit mono audio, and the text `played` after it finishes playing each reply. The server sends JSON messages (`start`, `lines`, `heard`, `again`, `result`, `debrief`, `end`) and one WAV per spoken line |

## How it works

| File | What it does |
|---|---|
| `backend/scenarios.py` | Every call: who is calling, what they want, the baseline to beat, the character's instructions |
| `backend/game.py` | One call. Asks the model for the character's next line, then applies the rules: meter, deal, result, score, coaching note |
| `backend/turns.py` | Turn-taking. Transcribes while you speak and prepares a reply at the first pause |
| `backend/server.py` | HTTP API, the audio WebSocket, and saving calls |
| `frontend/src/useCall.js` | The call in the browser: microphone, playback, messages from the server |
| `frontend/src/screens/` | Home, Brief, Call and Result screens |
| `frontend/src/progress.js` | Scores and level memory, kept in the browser |

Sarvam products used: `saaras:v4` (speech to text, real-time), `sarvam-105b` (characters and game state), `sarvam-105b-conversations` (coaching note), `bulbul:v4-flash` (voices).

The model plays the character and reports what happened in each turn. The server owns the meter, the baseline, the result and the score.

Calls are saved to `backend/private/calls` (JSON and audio), which is never committed. They are not saved with `--public` unless you add `--save`; the page then tells players the call is recorded.

## Add a call

Add an entry to `SCENARIOS` in `backend/scenarios.py`. There are three kinds: `number` (haggle over days, rupees, features), `persuade` (get a yes) and `stall` (keep them on the line). Copy the closest existing call and change it.

## Limits

`MAX_LIVE_CALLS` (default 3) and `MAX_CALLS` (default 150 per run) stop a shared link from using up the credits. Each call also has its own time limit.

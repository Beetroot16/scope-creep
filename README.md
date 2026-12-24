# Scope Creep

A voice game for practising the calls you dread. An AI character phones you (a product manager who wants a month of work in 2 days, a salesman whose price is "already discounted", a bua pushing money into your hand) and you talk your way out, out loud, in Hinglish.

Built for the Sarvam Year-End Hackathon 2026, Learn a New Skill track. The full plan is in [docs/PRD.md](docs/PRD.md).

## Run it

You need Python 3.12 and a Sarvam API key.

```
uv venv --python 3.12
uv pip install -r requirements.txt
cp .env.example .env        # then put your key in it
.venv/bin/python server.py
```

Open http://127.0.0.1:8765 in Chrome and allow the microphone. Use headphones, or the character will hear itself.

`.venv/bin/python server.py --public` also prints a temporary public link (needs `cloudflared`).

## How it works

| File | What it does |
|---|---|
| `scenarios.py` | Every call: who is calling, what they want, the baseline to beat, the character's instructions |
| `game.py` | One call. Asks the model for the character's next line, then applies the rules: meter, deal, result, score, coaching note |
| `turns.py` | Turn-taking. Transcribes while you speak and prepares a reply at the first pause |
| `server.py` | Web server and the audio WebSocket |
| `web/index.html` | The whole interface |

Sarvam products used: `saaras:v4` (speech to text, real-time), `sarvam-105b` (characters and game state), `sarvam-105b-conversations` (coaching note), `bulbul:v4-flash` (voices).

The model plays the character and reports what happened in each turn. The server owns the meter, the baseline, the result and the score.

## Add a call

Add an entry to `SCENARIOS` in `scenarios.py`. There are three kinds: `number` (haggle over days, rupees, features), `persuade` (get a yes) and `stall` (keep them on the line). Copy the closest existing call and change it.

## Limits

`MAX_LIVE_CALLS` (default 3) and `MAX_CALLS` (default 150 per run) stop a shared link from using up the credits. Each call also has its own time limit.

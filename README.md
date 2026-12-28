# Scope Creep

**Rehearse the calls you dread, out loud, before the real one comes.**

An AI character phones you: the manager who wants a month of work in two days, the parents who hold the veto on your Goa trip, the "inspector" who says you are under digital arrest. You answer by voice, in Hinglish or your own language. You try to get what you need without wrecking the relationship. Then a coach gives you one better line, and you call back and say it.

**[Play it now](https://scope-creep-three.vercel.app)** | [Watch the 35-second film](docs/media/demo-with-and-without.mp4) | [See a call step by step](https://scope-creep-three.vercel.app/#tour)

Built for the Sarvam Year-End Hackathon 2026, **Learn a New Skill** track.

[![The Scope Creep home page: Your boss is a samosa](docs/media/landing.png)](https://scope-creep-three.vercel.app)

## Demo videos

Click a preview to watch it with sound. The voices are Sarvam's Bulbul, the same ones as in the game.

| With and without practice (35 s) | Your boss is a samosa (30 s) |
|:---:|:---:|
| [![Preview: the same call from the same boss, with and without practice](docs/media/demo-with-and-without.gif)](docs/media/demo-with-and-without.mp4) | [![Preview: a better answer turns 2 days into 30](docs/media/demo-your-boss-is-a-samosa.gif)](docs/media/demo-your-boss-is-a-samosa.mp4) |
| Same boss, same call, two very different Mondays | Lose the call, get coached, call back and win |

## The problem

You know the feeling: the call ends, and ten minutes later the perfect line arrives. Too late. You already said "haan sir, ho jayega".

The conversations that decide your pay, your time, your savings and your family's trust happen live, against someone with more power or a prepared script. The first attempt is the one that counts. So people freeze, give in, or snap.

| Where it hurts | What the evidence says |
|---|---|
| **Pay** | 46% of US workers aged 18 to 29 who did not ask for higher starting pay said they were not comfortable asking. Of all those who did ask, 66% got more than the first offer ([Pew, 2023](https://www.pewresearch.org/short-reads/2023/04/05/when-negotiating-starting-salaries-most-us-women-and-men-dont-ask-for-higher-pay/)) |
| **Work** | 31% of Indian employees felt anger for much of the previous day, against 22% globally ([Gallup, 2026](https://www.gallup.com/workplace/705650/state-global-workplace-india-country-level-data.aspx)) |
| **Scam calls** | Reported "digital arrest" losses in India rose from Rs 91 crore in 2022 to Rs 1,936 crore in 2024 ([government reply in Parliament, via PTI](https://www.theweek.in/wire-updates/national/2025/03/12/del54-rsq-cybercrime.html)) |

**It is the skill behind many New Year resolutions.** "I will ask for a raise." "I will stop saying yes to everything." "I will finally tell my parents." Each one comes down to a single hard conversation. In one 2026 survey, 81% of Indian respondents planned to ask for a raise within a year ([ACCA, via ANI](https://www.newkerala.com/news/a/only-29-indians-satisfied-current-pay-levels-majority-851.htm)). Few people have anywhere to practise that ask.

**Why rehearsal, and not another article of tips.** Advice is read; this skill is spoken, under pressure. Two studies shaped the design:

- 25 minutes with an AI conflict simulator cut competitive moves by 67% and doubled cooperative ones in a live conflict afterwards (40 people, [Stanford, CHI 2024](https://arxiv.org/abs/2309.12309)).
- Practice **with feedback** raised skill by 17.6%. Practice alone raised it by 0.1% (86 people, [ACL 2024](https://aclanthology.org/2024.acl-long.47/)). When the game finds a weak turn, the player can practise a different answer from that moment.

**What we do not claim.** Those studies used text chat, not voice or Hinglish, and we have not yet measured whether our players do better in real life. The scam calls are practice at refusing, not proof against fraud. All sources and their limits are in [our research report](reports/Real%20time%20conversation%20skills%20gap.md).

## Who it is for

Young Indians facing a conversation they keep putting off: a first job, a salary offer, a difficult client, a talk with their parents. They speak Hinglish at work and at home, so that is how they need to practise.

## How it works

1. **Pick a call** and read the brief: what happened, and what you must walk away with.
2. **Pick up and talk.** The caller speaks first. You see their patience on their face and on a meter.
3. **Win or lose.** Get 30 days from Mehta and you win. Give in at 2 and you lose. Rudeness and vague excuses cost patience; real reasons and fair trades move people.
4. **Get coached.** See which answer helped least and what you could have said, and practise that line out loud.
5. **Call again**, retry only the turn that went wrong, or send a friend your score to beat.

| In a call: the offer, the goal and the caller's patience | After it: what worked, what did not, and a better line |
|:---:|:---:|
| ![Mehta asks for a dashboard in two days, with his patience and the offer on screen](docs/media/call.png) | ![Result screen: you settled for 2 days, with coaching](docs/media/result.png) |

**On a phone**

| The brief | Your turn | The coach |
|:---:|:---:|:---:|
| <img src="docs/media/phone-brief.png" width="240" alt="The situation and the goal, before the call begins"> | <img src="docs/media/phone-call.png" width="240" alt="The microphone bar turns green when it is your turn"> | <img src="docs/media/phone-result.png" width="240" alt="The coach's note with a better line to say"> |

*Screenshots are from the live site. The call and result screens show its built-in guided tour.*

## Try it

| Time | What to do | You need |
|---|---|---|
| 1 minute | Open the [home page](https://scope-creep-three.vercel.app) and scroll. It shows how one call can end three ways, depending on what you say | Nothing |
| 5 minutes | Go to [the calls](https://scope-creep-three.vercel.app/#calls), sign in and play Mehta or Raju by voice | Google sign-in, a microphone, ideally headphones |

New players get 5 free calls. A good test: first say "haan, ho jayega" and lose. Then call back and offer Mehta a small demo in ten days and the full dashboard in thirty.

## The calls

There are 33, and you can write your own.

![The home screen, with callers drawn as food](docs/media/home.png)

| Pack | What you practise |
|---|---|
| **Warm-up** | Raju wants Rs 15 for a Rs 10 chai |
| **Office** (4 linked levels) | A 2-day deadline, a founder in a hurry, a client's "small changes", IT's "ticket raise karo". Each caller knows what you promised the last one |
| **Work** | A salary offer, leave in release week, telling someone their role is cut, a colleague who will not stop talking |
| **Family** | Telling Papa you are seeing someone, a gaming PC "for studies", the burnt milk, coming out to Mummy |
| **Everyday** | A guitar's "last price", a loan rate, a cafe table, the Goa trip, an insurance telecaller, pitching your product to a stranger |
| **Campus** | Three marks short of a pass, asking to leave class, one empty seat at the scary table |
| **Friends** | Asking Arya for coffee, getting Kabir to watch one episode or try one game |
| **Caught** | Cigarettes, an exam chit, a secret flight, an affair. Honesty works best here |
| **Scams** | Digital arrest, a KYC call asking for an OTP, a power-cut threat. Refuse, then hang up |
| **Marathi** | Aai has arranged a kande pohe meeting without asking you |
| **Make your own** | Describe the call you dread, pick a food for the caller, and play it |

## Built on Sarvam

Sarvam runs every step of a voice call: hearing, judging, replying, speaking and coaching.

| Sarvam model | What it does here |
|---|---|
| **Saaras** `saaras:v4` | Transcribes code-mixed speech live. A second stream listens for other languages. It also checks the line you practise and writes down calls you describe aloud |
| **Sarvam 105B** `sarvam-105b` | Plays every caller. In a separate request, it referees what you said. It also writes custom calls |
| **Sarvam 105B Conversations** `sarvam-105b-conversations` | Writes the coaching note, and puts lines into the player's language |
| **Sarvam Prism** `sarvam-prism` | Gives a second opinion on what the player meant, and checks callers' lines and coaching before they are used |
| **Bulbul** `bulbul:v4-pro`, with `v4-flash` as fallback | Voices the callers, and acts: they sigh when they give ground and shout when patience runs out |
| **Mayura** `mayura:v1` | Backup translation when a player speaks another language |

```mermaid
flowchart LR
    You([You speak]) --> Saaras[Saaras<br/>transcribes]
    Saaras --> Ref[Sarvam 105B<br/>referee]
    Saaras --> Prism[Sarvam Prism<br/>intent check]
    Ref --> Rules{{Game rules in Python<br/>patience, offer, win or lose}}
    Prism --> Rules
    Rules --> Char[Sarvam 105B<br/>plays the caller]
    Char --> Check[Sarvam Prism<br/>checks the line]
    Check --> Bulbul[Bulbul<br/>speaks with emotion]
    Bulbul --> Caller([The caller replies])
```

**Speak your own language.** Callers can follow you into Hinglish, English, Marathi, Bengali, Punjabi, Gujarati, Odia, Tamil, Telugu, Kannada or Malayalam.

## What makes it different

- **You cannot charm the AI into a win.** Chatbots tend to agree with you, which teaches nothing. Here the model judges and acts, but ordinary code owns the patience, the offer and the result.
- **Callers know only what you have told them.** The referee knows the whole scenario; the character does not. Papa cannot object to a trip you have not mentioned.
- **Winning is not about being pushy.** Bargain with a shopkeeper, reassure your parents, own up when you are caught, refuse a scammer. Reading the situation is the skill.
- **Callers remember.** Break a promise and it costs you trust. Tell Mehta a number and the founder brings it up.
- **It is fun enough to repeat.** Your boss is a samosa, Papa is a coconut, and losing is part of it.

## Status

Live calls require Google sign-in and the usual token. The tour and call briefs are free to browse. The [offline checks](docs/DEVELOPMENT.md#offline-regression-checks) cover the game, login, billing, hints and practice without contacting Sarvam.

### Do hints teach anything?

In the [recorded simulation](docs/HOW_IT_WORKS.md), a model player made progress on **48 of 50** next answers when told to follow a hint, compared with **25 of 50** without it. That measures immediate help for a simulated player. Human learning is still an open question.

The [optional Mehta playtest](docs/HINT_STUDY.md) compares two groups of signed-in players. Both get coaching. One group can also get a hint. On a fresh call within seven days, we check whether players use the same tactic before any new hint. An optional guitar negotiation with Rohit tests whether the same move works with a different caller. Open **My profile → See the playtest** to take part.

It is still an early build. Some newer calls and languages have been tested mainly with scripted players, so their difficulty and voices need tuning with real people. The open list is in [TODO.md](TODO.md).

### What to practise next

The coach recommends one exercise based on your lowest measured skill. A retry compares the new score with the original attempt. Verified practice wins earn personal milestones while competitive points stay unchanged. Hints and coaching follow your speaking language in English letters, with an English fallback. The game allows longer pauses after common unfinished phrases across the supported languages.

The private developer dashboard includes **Voice performance**. Use **Copy totals only** to share measured waits, scored-call rates and fallback counts by reply language without copying names or conversations. Language groups reflect the first known reply language. These measurements describe delivery and completion, not transcription accuracy.

## Run it yourself

You need Python 3.12, `uv`, Node.js and a Sarvam API key. You also need the two Supabase values for sign-in and saved calls.

```sh
# Terminal 1: the game server
cd backend
uv venv --python 3.12
uv pip install -r requirements.txt
cp .env.example .env        # then fill it in
.venv/bin/python server.py

# Terminal 2: the page, at http://127.0.0.1:5173
cd frontend
npm install
VITE_BACKEND_URL=http://127.0.0.1:8765 npm run dev
```

The server starts only when the code in `backend/` and `frontend/` is committed and pushed, so that every logged call can be traced to a commit. [The development guide](docs/DEVELOPMENT.md) explains this and covers hosting.

```sh
# Tests, from the repository root
(cd backend && .venv/bin/python -m unittest discover -s tests)
(cd frontend && npm test && npm run build)
```

**Stack:** React and Vite on Vercel, a Python WebSocket server, and Supabase for sign-in and saved calls.

## More

| Document | What is in it |
|---|---|
| [How it works](docs/HOW_IT_WORKS.md) | Rules, scoring, memory, languages, and the reasons behind them |
| [Development guide](docs/DEVELOPMENT.md) | Files, API, hosting, the dashboard, and how to add a call |
| [Research report](reports/Real%20time%20conversation%20skills%20gap.md) | The evidence for the problem, with sources and limits |
| [Our callers against real people](reports/Our%20callers%20against%20real%20people.md) | How we tuned callers against research on how people react |
| [Product requirements](docs/PRD.md) | The original plan |
| [Privacy policy](https://scope-creep-three.vercel.app/privacy.html) | What is recorded and why |

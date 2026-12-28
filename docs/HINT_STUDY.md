# Can a player use a hint on the next call?

**Human results are pending.** The [earlier simulation](HOW_IT_WORKS.md) found progress on 48 of 50 next answers with a hint and 25 of 50 without one. The [script](../backend/nudge_trial.py) split the same simulated call at the hint and told one model player to follow it. This tests whether a suggestion can help immediately. It cannot tell us whether a person learns. Running that script uses Sarvam credits.

## Run a first pilot with 10 people

1. Use the normal recorded server with a persistent `backend/private/` directory and verified result uploads. Send interested players to `/#hint-study` on that build, or to **My profile → See the playtest**. Let them read the recording and token terms before joining.
2. Ask each person to negotiate a realistic deadline with Mehta in their usual language. Let them choose their own strategy. Avoid prompting a particular move or asking them to stall.
3. Joining opens the brief. The first confirmed playtest randomly assigns each account to coaching with a possible hint or coaching alone. Both groups use the same referee, scoring rules and coaching process. The first playtest allows one suggestion after three consecutive stalled replies. Regular calls allow a hint after two stalled replies. Only the hint group can see it. Some calls never need one.
4. Invite both groups to start one fresh, normal Mehta call on the same account within seven days, ideally the following day. They should avoid rehearsing the coached line or retrying a turn between calls. Each call is optional and uses the usual token for a regular player. Two calls per person would use 20 play tokens for 10 regular players. No automatic calls, token grants or extra model requests are needed for measurement.
5. Open the [developer dashboard](DEVELOPMENT.md#developer-dashboard) after results sync. Read **Mehta · Do hints help on the next call?** Share only the aggregate table. Keep the dashboard, audio, names and transcripts private.

## Read the results

| Measure | What counts |
|---|---|
| Scored playtests | First verified, completed study result per account with at least one scored answer. Exclude public tunnels, practice, hard mode, safety stops and errors. |
| Opportunity | The game selected a validated suggestion or a prepared backup. Count both withheld suggestions and hints that never appeared. |
| Display and reply | A visible browser acknowledged the hint. Count an answer after the opportunity separately. A display receipt cannot tell us whether someone read it. |
| Immediate help | Among opportunities, how many next answers made progress? A missing answer stays in the denominator. The engine counts new information or an improved offer backed by a good reason. |
| Fresh opening | Compare progress in the first two answers of each call for the same returning players. Use the first eligible fresh call only. Hints cannot appear this early. Show both improvements and declines. |
| Reuse | Among returners with a suggestion classified as a plan, trade, evidence or question, count matches on the fresh opening. Also count people who used the tactic for the first time immediately after the opportunity and then used it again with progress on the fresh opening. In the coaching group the suggestion was hidden. |

The [report code](../backend/engine/learning.py) uses account IDs for matching and call IDs for deduplication. The referee never sees the suggestion or group. The hint writer labels the proposed move. Prepared Mehta hints carry the same labels when applicable. Tactic recognition can be wrong. Review the counts alongside the number who reached an opportunity and the number who returned.

## What to say to judges

Report both groups with raw counts. For example, fill in **“Of __ players who reached a hint opportunity, __ replied and __ made progress. __ returned. Of __ returners with a classified suggestion, __ used that move immediately and then again with progress before another hint.”**

Ten people can show whether the measurement works. A small, self-selected group, different calls, coaching and repeat exposure can all affect the outcome. A same-day return tests short-term recall. Even a successful retest on Mehta does not establish a lasting change in real workplace conversations. If nobody returns, report that directly and leave learning unmeasured.

## Can the player switch callers?

After the first playtest, **Try it with Rohit** opens an optional guitar negotiation brief. Picking up uses the normal token and recording rules. Only this explicit follow-up sends `transfer-v1`. Ordinary guitar calls stay out of the experiment. The dashboard compares the first two answers of the first verified, eligible guitar follow-up within seven days against the suggestion on the initial Mehta call. It reports progress separately from same-tactic progress. Trades, evidence and questions can transfer. A software delivery plan has no direct counterpart in a guitar purchase.

The two follow-ups are independent. A player may choose either, both or neither. Report return rates alongside results. Differences in caller difficulty and voluntary participation can affect these comparisons.

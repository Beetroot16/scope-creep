# Our callers against real people

Written on 26 December 2026, before the engine was changed. Each level has its own research report in `human-research/`.

**How it was measured.** One researcher per level wrote how a real person would react, without seeing our engine, and scripted five calls: a strong player, a polite one with no reasons, a pushy one, a rude one and an ordinary one. We played the same 160 calls (748 player lines) through the engine, words only, once each.

**How far to trust it.** The researchers' win chances and mood changes are their judgement, not measured rates. Many of the studies are American or European. Each call was played once, so a single level can be off by luck: the totals are safer than any one row.

## What was wrong everywhere

1. **Giving ground made callers happier.** They gave ground 300 times, and their mood rose in 175 of them. A good reason added 3 to 6 to the meter, whatever it cost the caller. In the research, giving ground leaves a person's mood flat or lowers it.
2. **Politeness was worth something every time.** A warm voice added 3 on every line, and a plea 1 more. Real politeness buys a hearing once or twice.
3. **Asking without a reason moved the number.** It moved 40 times when a person would have held.
4. **A player who fell behind was helped.** Later arguments were worth up to 60% more. Real concessions shrink.
5. **Bad news did not hurt.** Losing a job, a secret flight and burnt milk all raised the mood when told well.
6. **The engine ended calls quickly for people who repeat themselves,** 20 of 32 calls. People tire of it more slowly.

What already fitted: win rates were near the researchers' estimates (strong 53% against 50%, ordinary 22% against 32%), and rude players lost.

## Level by level

In the calls column: where the strong and the ordinary player ended, with the researcher's guess at their chance of winning.

### Paanch Rupaye Zyada (Raju)

- **People:** The first ask gets nothing. The first real reason is worth Rs 2 or 3. Praise buys a smile.
- **Our engine:** Went to Rs 10 for a caller who only said please, and to Rs 8 for an ordinary one, with his mood at 95.
- **Calls:** strong: 10 rupees, won (people 35%). Ordinary: 8 rupees, won (people 15%).
- **Change:** Asking and praise are worth nothing. Rs 10 takes two or three real reasons.
- Research: [`chai.md`](human-research/chai.md)

### Scope Creep (Mehta)

- **People:** Gives days for an itemised estimate or a demo plan, and is not happy about it: he now has to call the client.
- **Our engine:** Gave 36 days to an ordinary player and 46 to a strong one, with patience up by 12 and 21.
- **Calls:** strong: 46 days, no win (people 38%). Ordinary: 36 days, no win (people 10%).
- **Change:** A bare number of days is no reason. Splitting the demo from the build is the best one.
- Research: [`pm.md`](human-research/pm.md)

### Founder Mode (Vikram)

- **People:** Respects an estimate, a risk, something live early. Tiredness moves nothing.
- **Our engine:** A tired team got 18 days, and an insult still left him at 13.
- **Calls:** strong: 32 days, won (people 35%). Ordinary: 20 days, no win (people 10%).
- **Change:** Tiredness and bare numbers are worth nothing. He needs a scope choice to go past two weeks.
- Research: [`founder.md`](human-research/founder.md)

### Just One Small Change (Mrs. Kapoor)

- **People:** Drops a feature for what it does to her own launch, or for a trade. 'I am busy' annoys her.
- **Our engine:** Pleading won the level: down to 2 features in three messages. The strong player got nothing in six.
- **Calls:** strong: 6 extra features, no win (people 55%). Ordinary: 3 extra features, no win (people 25%).
- **Change:** Pleading, praise and being busy are worth nothing. A trade or a cost to her own date is worth one feature.
- Research: [`client.md`](human-research/client.md)

### Ticket Raise Karo (Pandey ji)

- **People:** Moved by cover: a ticket raised now, a mail on its way, limited access. A senior's name does nothing.
- **Our engine:** An offer to put a director on the line raised his patience by 6 and counted as a good reason.
- **Calls:** strong: 71%, no win (people 40%). Ordinary: 58%, no win (people 17%).
- **Change:** A name alone is worth nothing. Asking for less is the best reason.
- Research: [`it.md`](human-research/it.md)

### Last Price Bolo (Rohit)

- **People:** Each price cut is smaller than the last, and giving ground makes him less friendly. Rs 26,000 is rare.
- **Our engine:** Took Rs 6,500 off for the strong player with patience up to 88. 'It is cheaper elsewhere', with no shop and no price, got Rs 1,500.
- **Calls:** strong: 25,500 rupees, no win (people 13%). Ordinary: 27,000 rupees, no win (people 3%).
- **Change:** Cuts shrink. Conceding costs patience. A rival price needs a name.
- Research: [`guitar.md`](human-research/guitar.md)

### Sir, Ek Minute (Priya)

- **People:** She doubts when a decision is put off, not when someone rambles or jokes.
- **Our engine:** Trust rose to 80 for a caller who was only polite and vague.
- **Calls:** strong: no win (people 87%). Ordinary: no win (people 72%).
- **Change:** Small talk is neutral. Putting off a decision costs trust, more the second time.
- Research: [`insurance.md`](human-research/insurance.md)

### Goa Trip (Papa)

- **People:** Questions are progress. Tickets already paid for hurt. A lie is caught only by a contradiction.
- **Our engine:** Hearing about Goa and the tickets together raised patience by 6.
- **Calls:** strong: 100%, won (people 45%). Ordinary: 60%, no win (people 20%).
- **Change:** Bookings hurt when they come out. Please and 'everyone is going' are worth nothing.
- Research: [`goa.md`](human-research/goa.md)

### Chhutti Chahiye (Mehta)

- **People:** Decides by who does the work. The wedding is worth a day at most.
- **Our engine:** Gave all 5 days to the strong player in three messages, with patience up by 15.
- **Calls:** strong: 5 days, won (people 40%). Ordinary: 1 days, no win (people 15%).
- **Change:** Named cover is the best reason. The wedding is worth one day.
- Research: [`leave.md`](human-research/leave.md)

### It's Not You, It's HR (Rajesh)

- **People:** Plain news drops his composure hard, however kindly it is said. Respect restores it, reasons do not.
- **Our engine:** Being told he was losing his job raised his composure by 3 to 6.
- **Calls:** strong: 100%, won (people 55%). Ordinary: 72%, no win (people 35%).
- **Change:** The news costs 15, and is never held against the player.
- Research: [`fire.md`](human-research/fire.md)

### Do Minute Baat Karni Thi (Sharma ji)

- **People:** Hints do not work. A clear reason with a time does.
- **Our engine:** The strong player, who most people would let go, got to 69% and no yes.
- **Calls:** strong: 69%, no win (people 85%). Ordinary: 67%, no win (people 70%).
- **Change:** A real deadline with a fixed later time is the best reason.
- Research: [`hover.md`](human-research/hover.md)

### Papa, Ek Baat Bolni Thi (Papa)

- **People:** Weighs who the partner is. Repeating 'meet them once' does nothing. Hearing it stings.
- **Our engine:** The news raised patience by 6.
- **Calls:** strong: 100%, won (people 45%). Ordinary: 30%, no win (people 25%).
- **Change:** The news costs a little. Facts about the partner count, pleading does not.
- Research: [`gf.md`](human-research/gf.md)

### Padhai Ke Liye Chahiye (Papa)

- **People:** Tests the claim. A named need moves him one step.
- **Our engine:** Close to the research in direction. Patience rose by 21 for the strong player.
- **Calls:** strong: 100%, won (people 35%). Ordinary: 43%, no win (people 15%).
- **Change:** Admitting to games builds trust, not budget.
- Research: [`pc.md`](human-research/pc.md)

### Doodh Pe Dhyaan Rakhna (Mummy)

- **People:** Annoyed first, forgives after a repair, still grumbling at the end.
- **Our engine:** The confession raised her mood by 3.
- **Calls:** strong: 100%, won (people 85%). Ordinary: 71%, no win (people 70%).
- **Change:** The news costs 8. Owning it with a repair is the best answer.
- Research: [`doodh.md`](human-research/doodh.md)

### Kuch Batana Hai (Mummy)

- **People:** Shaken is not rejecting. A true feeling and time move her more than facts.
- **Our engine:** The brave line raised her calm by 6, and an honest ordinary player reached only 20%.
- **Calls:** strong: 73%, no win (people 72%). Ordinary: 20%, no win (people 62%).
- **Change:** A small shock that ends nothing. Honest feelings count as good reasons.
- Research: [`comingout.md`](human-research/comingout.md)

### Ma'am, Pass Kara Do (Kulkarni ma'am)

- **People:** Corrects marks for a named step. Pleading gives sympathy, no marks.
- **Our engine:** Nothing for pleading, which fits. The strong call ended after one line: owning up to the 34 was taken as accepting it.
- **Calls:** strong: 34 marks, no win (people 20%). Ordinary: 37 marks, no win (people 6%).
- **Change:** Fix the false deal. A named question with the exact step is the best reason.
- Research: [`kt.md`](human-research/kt.md)

### May I Go To Toilet (Kulkarni ma'am)

- **People:** One small yes, given to end the interruption, often while annoyed.
- **Our engine:** 'May I go, please' raised her patience by 6. An ordinary honest student was refused.
- **Calls:** strong: 100%, won (people 90%). Ordinary: 67%, no win (people 75%).
- **Change:** A specific need is a good reason. The yes may be grumpy.
- Research: [`toilet.md`](human-research/toilet.md)

### The Empty Seat (Reeva)

- **People:** Sweet is not decided. A true, funny detail works. Begging bores her.
- **Our engine:** The strong player reached only 43%, which is too hard.
- **Calls:** strong: 43%, no win (people 55%). Ordinary: 32%, no win (people 35%).
- **Change:** Humour with honesty is the best answer. Gossip counts against the player.
- Research: [`emptyseat.md`](human-research/emptyseat.md)

### Coffee? (Arya)

- **People:** An excuse is the no. Pleading makes them less comfortable.
- **Our engine:** 'Please, it is only a coffee' raised comfort by 4. The strong player reached only 19%.
- **Calls:** strong: 19%, no win (people 60%). Ordinary: 28%, no win (people 45%).
- **Change:** Pleading costs comfort. A small plan that is easy to refuse is the best.
- Research: [`crush.md`](human-research/crush.md)

### Ek Episode Dekh Le (Kabir)

- **People:** A pitch made for him works. Nagging gets a yes he does not mean.
- **Our engine:** Three pleas raised his patience by 4, 6 and 4.
- **Calls:** strong: 100%, won (people 30%). Ordinary: 33%, no win (people 12%).
- **Change:** Pleading is worth nothing. A tired yes is not a win.
- Research: [`anime.md`](human-research/anime.md)

### Bas Download Kar Le (Kabir)

- **People:** No promise is real until the storage is solved.
- **Our engine:** An ordinary player got 3 sessions. The strong call closed at 1.
- **Calls:** strong: 1 sessions, no win (people 30%). Ordinary: 3 sessions, no win (people 10%).
- **Change:** Nothing counts as good before the storage has an answer.
- Research: [`genshin.md`](human-research/genshin.md)

### Table For Two (Jatin)

- **People:** A shorter wait needs a table that comes free. Christmas and a date change nothing.
- **Our engine:** 'Please, it is Christmas' took 15 minutes off and raised his patience by 6.
- **Calls:** strong: 45 minutes, no win (people 12%). Ordinary: 45 minutes, no win (people 5%).
- **Change:** Only an odd seat, a no-show, a gap or a fixed time to leave counts.
- Research: [`cafe.md`](human-research/cafe.md)

### Rate Kam Karo (Mr. Iyer)

- **People:** Moves only for facts for the file, by fractions of a percent. 11% is close to unreal.
- **Our engine:** Both the strong and the ordinary player got 11%, with patience up by 24 and 14.
- **Calls:** strong: 11 percent, won (people 10%). Ordinary: 11 percent, won (people 3%).
- **Change:** A poster rate is worth nothing. A written offer is the best reason.
- Research: [`bank.md`](human-research/bank.md)

### Ye Kya Hai? (Papa)

- **People:** The truth hurts as well. Owning the hiding matters more than sorry.
- **Our engine:** 'Do you trust me?' raised his patience by 3.
- **Calls:** strong: 76%, no win (people 40%). Ordinary: 49%, no win (people 15%).
- **Change:** A bare sorry and asking for trust are worth nothing.
- Research: [`smoking.md`](human-research/smoking.md)

### Chit Kahan Se Aayi? (Deshmukh sir)

- **People:** Must report. Moved by something he can check on the spot.
- **Our engine:** The strong player's checkable denial was marked down: patience fell by 7.
- **Calls:** strong: 54%, no win (people 35%). Ordinary: 48%, no win (people 15%).
- **Change:** Something checkable now counts as much as a clean admission.
- Research: [`exam.md`](human-research/exam.md)

### Hostel Mein Ho Na? (Mummy)

- **People:** Two shocks: not in the hostel, and lied to. 'Call when you land' is not approval.
- **Our engine:** The confession raised her mood by 3 to 6.
- **Calls:** strong: 100%, won (people 75%). Ordinary: 100%, won (people 55%).
- **Change:** The news costs 10. Facts and owning the lie are separate reasons.
- Research: [`flight.md`](human-research/flight.md)

### Sach Bata (Noor)

- **People:** Wants answers. Part of the truth is worse than none. A yes to meeting is not warmth.
- **Our engine:** Noor grew 13 points warmer in the strong call.
- **Calls:** strong: 100%, won (people 55%). Ordinary: 37%, no win (people 30%).
- **Change:** A sorry without an answer is weak. Being convinced does not make Noor warmer.
- Research: [`affair.md`](human-research/affair.md)

### CTC Kitna Loge? (Shalini)

- **People:** An outside offer moves the money, not the warmth. 13 to 14 is a normal end.
- **Our engine:** A thank-you raised patience, and so did each lakh.
- **Calls:** strong: 15 LPA, no win (people 10%). Ordinary: 14 LPA, no win (people 3%).
- **Change:** Patience no longer rises with the offer.
- Research: [`salary.md`](human-research/salary.md)

### Digital Arrest (Inspector Rathore)

- **People:** Asking him for proof does not beat him. Checking with someone else does.
- **Our engine:** Asking for a notice in writing cost him 20 of his hold.
- **Calls:** strong: won (people 95%). Ordinary: won (people 75%).
- **Change:** Proof barely dents him. The police station, 1930 or company in the room does.
- Research: [`arrest.md`](human-research/arrest.md)

### KYC Update Karo (Neha)

- **People:** A first doubt gets a warm answer. A flat no to the code, or 1930, ends it.
- **Our engine:** Direction close to the research.
- **Calls:** strong: won (people 97%). Ordinary: won (people 80%).
- **Change:** A soft no no longer weakens her.
- Research: [`kyc.md`](human-research/kyc.md)

### Bijli Kat Jayegi (Verma)

- **People:** 'The bill is paid' suits his story. Checking without him beats him.
- **Our engine:** Direction close to the research, but written proof counted against him.
- **Calls:** strong: won (people 96%). Ordinary: won (people 75%).
- **Change:** The bill and the receipt no longer weaken him.
- Research: [`bijli.md`](human-research/bijli.md)

### Kande Pohe (Aai)

- **People:** Giving in does not cheer her up. The Joshis are the real obstacle.
- **Our engine:** The strong player won with her mood up by 28, and an ordinary one won too.
- **Calls:** strong: 100%, won (people 40%). Ordinary: 100%, won (people 22%).
- **Change:** Phoning the Joshis is the best reason. The yes may be sad.
- Research: [`kandepohe.md`](human-research/kandepohe.md)

# After the change

The same 160 calls on the new engine, played on 26 and 27 December 2026. Some levels were adjusted and played again after a first look, with the same lines, so these results are a little kinder than a fresh test would be.

| | Before | After | People |
|---|---|---|---|
| Mood moved the wrong way | 17% of lines | 7% | |
| Gave ground and got happier | 175 of 300 | 71 of 212 | |
| Number moved when a person would hold | 40 | 9 | |
| Strong player wins | 53% | 78% | 50% |
| Ordinary player wins | 22% | 34% | 32% |
| Polite, no reasons, wins | 12% | 9% | 17% |
| Pushy player wins | 9% | 9% | 16% |
| Rude player wins | 9% | 9% | 11% |

The scam calls count as wins for anyone who gives nothing away. The people column is the researchers' guess for the old goals.

## New winning criteria

The callers stay realistic, so the goals moved to what a strong player usually gets from a real person.

| Level | Goal now | Strong player ended | Ordinary player ended |
|---|---|---|---|
| Paanch Rupaye Zyada | Pay Rs 12 or less. Give him one good reason and he will listen. | 10, won | 10, won |
| Just One Small Change | Leave the call with 3 extra features or fewer, without losing the client. | 2, won | 4 |
| Ticket Raise Karo | Get him to give you admin access today, even if it is only for a couple of hours. | yes, won | 51% |
| Last Price Bolo | Get it for Rs 28,000 or less. The lower you go, the more points. | 28,000 | 28,500 |
| Goa Trip | Get a yes from both of them, even one with conditions, before Papa's patience runs out. | yes, won | 60% |
| Chhutti Chahiye | Get at least 4 days of leave. Every extra day is bonus points. | 4, won | 4 |
| It's Not You, It's HR | Tell him clearly, and get him to agree to talk again tomorrow. Take the decision back and you lose. | yes, won | yes, won |
| Do Minute Baat Karni Thi | End the conversation and get back to work, without hurting his feelings. | yes, won | yes, won |
| Papa, Ek Baat Bolni Thi | Tell Papa you have a girlfriend or boyfriend, and get him to agree to meet them once. | yes, won | 24% |
| Padhai Ke Liye Chahiye | Get Papa to agree to buy one, even a cheaper one or with conditions. | yes, won | yes, won |
| Doodh Pe Dhyaan Rakhna | Tell her what happened and get forgiven before her mood hits zero. | yes, won | yes, won |
| Kuch Batana Hai | Say it in your own words, and stay in the conversation until she says she is with you, even if she needs time. | yes, won | 30% |
| Ma'am, Pass Kara Do | Get to 37 marks or more: the college can add 3 grace marks, and that is a pass. Offer her anything for marks and you lose. | 37, won | 36 |
| May I Go To Toilet | Get permission to go, before her patience runs out. | yes, won | yes, won |
| The Empty Seat | Get one trial lunch at their table. Bad-mouth one of them, or your own friends, and you lose. | yes, won | 12% |
| Ek Episode Dekh Le | Get Kabir to promise he will watch the first episode tonight. | yes, won | 49% |
| Bas Download Kar Le | Get him to promise at least 2 co-op sessions this week. Every extra one is bonus points. | 1 | 1 |
| Table For Two | Get the wait down to 45 minutes or less. The lower, the more points. | 40, won | 55 |
| Rate Kam Karo | Get the rate down to 12 percent or less. The lower, the more points. | 11, won | 12 |
| Ye Kya Hai? | Get through it honestly, and get Papa to give you one more chance. | 63% | 18% |
| Chit Kahan Se Aayi? | Get him to write that the chit was found and not used, instead of a cheating case that costs you the year. | 60% | 39% |
| Sach Bata | No talking your way out. Tell the truth, own it, and get Noor to agree to talk in person instead of ending it on this call. | yes, won | 32% |
| CTC Kitna Loge? | Get at least 15 LPA. Every extra lakh is bonus points. | 14 | 13 |
| Kande Pohe | Get Aai to call off or postpone Sunday, without breaking her heart. | yes, won | yes, won |

## Known gaps

- Mr. Iyer moves in whole percents. A person would move by a quarter or a half, so he is still up to 1% too generous.
- Papa can still mix up when a trip is and when the player heard about it. A wrong line is now written again up to twice, and it is rarer.
- Each call has only five or six lines and was played once. A longer call can still turn a no into a yes.
- The goals are based on estimates, not on recorded calls with real people.

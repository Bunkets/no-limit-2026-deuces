# Where the edge comes from when every team has the same AI coding assistant (pokerbot tournament case)

Reading guide: "Cited Findings" are things a source states. Each is tagged **[E]** = evidence (measured result, paper, first-hand post-mortem) or **[O]** = opinion/commentary/secondary reporting. "Inferences" are my own reasoning and arithmetic, not sourced claims. Several sources were only read via abstract or search snippet; those are flagged "(snippet only)" and should be treated as lower confidence.

---

## 1. What separates winners in AI-assisted hackathons, Kaggle, bot contests now that LLM help is universal?

### Takeaway
The available first-hand evidence points away from "who generates the most code" and toward (a) time spent watching real matches and reverse-engineering stronger opponents, (b) correct evaluation set-up (right metric, right validation) with a human steering agents, and (c) volume of cheap experiments. Benchmarks of fully autonomous LLM bot-builders show they are specifically weak at strategic reasoning and lose to expert humans, so the human contribution is strategy and judgement, not typing.

### Cited Findings
- **[E, first-hand post-mortem]** Battlecode 2026 2nd-place team (5th year competing): "There has been a pervasive sentiment this year that to succeed, one must be 'spamming' codegen and similar high-level optimizations, but I could not disagree more." They credit "focusing on macro strategy, consistently watching scrimmages, and being willing to experiment with a wide variety of ideas", and say "I suspect we spent far more time reviewing scrims than actually writing code." — [Battlecode 2026 postmortem, Generalized Stroke's Theorem](https://battlecode.org/assets/files/postmortem-2026-generalized-strokes-theorem.pdf)
- **[E, same post-mortem]** Their method for strategy ("macro"): queue scrimmages against teams above them on the leaderboard, reverse-engineer their macro, copy it, keep it if it measurably helped. "We don't try too hard to be original." Also: "the most effective path to success is often just trying as many strategies as possible ... you won't know until you try." A lost week with no development between sprints was "a massive blow". — [same source](https://battlecode.org/assets/files/postmortem-2026-generalized-strokes-theorem.pdf)
- **[E, benchmark]** CodeClash (1,680 tournaments, 25,200 rounds, 8 LLMs, 6 code arenas where LLM agents iteratively edit a bot codebase then compete): models "share fundamental limitations in strategic reasoning", their repositories become "progressively messy and redundant", and "top models lose every round against expert human programmers." (abstract only read) — [CodeClash, arXiv 2511.00839](https://arxiv.org/abs/2511.00839)
- **[E, vendor case study, read via forum summary]** NVIDIA team won a March 2026 Kaggle Playground competition with three LLM agents that generated >600,000 lines of code and ran 850 experiments, ending in a 150-model stack — i.e. the win came through experiment throughput on GPU-accelerated tooling. — [NVIDIA developer forum summary](https://forums.developer.nvidia.com/t/winning-a-kaggle-competition-with-generative-ai-assisted-coding/368041)
- **[O, practitioner blogs, snippet only]** Accounts of agentic Kaggle runs say the human operator guided agents through stages and reviewed results, that setting the correct cross-validation and metric "is the foundation", and that the agent drifted toward leaderboard tricks until pulled back to the competition metric. — [dev.to: How to compete on Kaggle in the generative AI era](https://dev.to/_76130e67067eab4c8510/how-to-compete-on-kaggle-in-the-generative-ai-era-43hl); [gopenai blog](https://blog.gopenai.com/starting-and-iterating-on-a-kaggle-competition-in-google-antigravity-3d7b925df314)
- **[E, first-hand write-up]** GTO Wizard's entry to MIT Pokerbots 2024 (Auction Hold'em, 30 s per 1,000 hands, i.e. a few ms per action): they built a local `arena.py` head-to-head harness, tuned the single key variant-specific parameter (auction bid multiplier) by Monte Carlo sweep from 0.5x to 2.5x and found 1.8x best, and state in hindsight that a precomputed blueprint (MCCFR) "would likely have been better" than real-time search under the time limit. — [gtowizard-ai/mitpoker-2024](https://github.com/gtowizard-ai/mitpoker-2024)
- **[E, older first-hand]** MIT Pokerbots 2017 2nd place (new-team bracket): no big lookup tables; tracked opponent statistics and adapted aggression/looseness to counter them. The 2011 winner was an opponent-modelling agent (MIT thesis). — [J. Rubin Pokerbots page](https://www.mit.edu/~jlrubin/projects/pokerbots); [Huang thesis](https://core.ac.uk/download/19880046.pdf) (snippet only)

### Inferences
- With coding commoditised, the scarce inputs in a one-evening event are: (1) a correct local evaluation loop for the *announced variant* built in the first minutes, (2) attention spent on real hand histories between rounds, (3) the one or two variant-specific parameters that a quick sweep can tune (the GTO Wizard auction multiplier is the template), and (4) a decision on what *not* to build.
- "Copy what the teams above you do" transfers directly: hand histories name opponents, so the top teams' revealed lines are free information after each round.
- At a 1 ms budget, precomputed tables/heuristics are the right architecture; even a professional solver team said so in hindsight under a looser (few-ms) limit.

### Gaps
- No post-mortem found that directly compares AI-assisted teams with identical tools and isolates the differentiator; the Battlecode quote is one team's view.
- Could not retrieve Halite/Lux AI/Screeps/CodinGame/Advent-of-Code or trading-competition post-mortems from the LLM era within the search budget.
- No public write-ups of the 2026 "No Limit" regionals were found (see section 8).

---

## 2. How well do LLMs play/reason about poker, and what systematic mistakes do they (and LLM-designed bots) make?

### Takeaway
Frontier LLMs lose to solver-based bots and reason hand-by-hand rather than over ranges: little mixing, face-up value-heavy lines, few deliberate bluffs, too-loose calling, mis-read state. But the "LLMs are passive" stereotype is model-dependent — in LLM-vs-LLM events the most aggressive models finished top and tight "by-the-book" models were pressured out. The one benchmark of LLM-*written* bots agrees: balanced/aggressive designs ranked highest, defensive ones lowest.

### Cited Findings
- **[E]** PokerBench (AAAI 2025, 11,000 solver-labelled spots): best off-the-shelf model GPT-4 reached 53.55% exact-match accuracy (65.54% action accuracy); a fine-tuned Llama-3-8B reached ~78–80%, yet GPT-4 still beat it over a 1,000-hand heads-up match — benchmark accuracy against GTO does not fully predict head-to-head results. — [PokerBench, arXiv 2501.08328](https://arxiv.org/html/2501.08328v2)
- **[E]** GTO Wizard Benchmark (heads-up NLHE, 200bb, 5,000 hands/model, AIVAT-adjusted): every LLM loses to GTO Wizard AI. GPT-5.3 xhigh −16.0±3.0 bb/100; Claude Opus 4.6 −20.4±8.6; Gemini 3.1 Pro −30.8±4.5; Grok 4 −60.0±15.1; GPT-4 −136.2±25.6. Baselines: always-fold −64.6, check/call −241.1, random −284.9, always all-in −380.6. — [GTO Wizard Benchmark, arXiv 2603.23660](https://arxiv.org/html/2603.23660)
- **[E]** Same paper, qualitative failure modes: LLMs "reason hand by hand" rather than over ranges; strategies show little mixing so actions correlate with specific hands; GPT-5.3 as big blind 3-bets only its very best hands and calls nearly everything else (face-up 3-bets); best model still mis-states its own holding in ~2% of hands; examples of Claude Opus 4.5 and Gemini 3 Pro checking back river value "to realize showdown value". Passivity is illustrated, not quantified. — [arXiv 2603.23660](https://arxiv.org/html/2603.23660)
- **[E]** PokerSkill paper (2026): under default prompting models show a "decision-binding" problem (know the concepts, pick the wrong governing one), state-reading errors, board-texture misclassification, invalid/meaningless bet sizes, medium-strength hands betting into big pots, identical strategy in and out of position, and multi-street inconsistency. An expert-written skill library cut LLM losses 49–61%; the rule library alone (no LLM) scored −132±19 mbb/hand vs GTO Wizard. — [PokerSkill, arXiv 2605.30094](https://arxiv.org/html/2605.30094v1)
- **[E, small sample]** PokerBattle.ai (Oct–Nov 2025; nine LLMs, 9-handed $10/$20 play-money NLHE, ~3,800 hands each): o3 +$36,691, Claude Sonnet 4.5 +$33,641, Grok 4 +$28,796 ... Llama 4 lost its whole $100k with VPIP >60%, about three times the others. Organiser cautioned on sample size. — [PokerNews](https://www.pokernews.com/news/2025/11/poker-bot-battle-results-49971.htm)
- **[O, expert analysis of that dataset]** Victoria Livschitz: preflop play by top models resembled standard online play; postflop, models focused on their own hand rather than ranges; deliberate, well-constructed bluffs were rare (many "bluffs" came from misread hands); models "often assumed opponents were bluffing" and called; when uncertain they "leaned toward calling or raising rather than folding"; they cited HUD-style stats but over-reacted to small samples and under-used showdown evidence; result was aggression with value but passivity/confusion when representing strength. — [Rocking Robots](https://www.rockingrobots.com/llms-sit-down-at-the-poker-table-and-show-their-limits/)
- **[O, secondary news]** Kaggle Game Arena poker (heads-up NLHE; finals and leaderboard published 4 Feb 2026 — note: 2026, not 2025): o3 won, GPT-5.2 second. Doug Polk described o3 as "hyper-aggressive" with large bluffs; per PokerTracker data cited by the article the three most aggressive bots finished at the top; Claude Opus/Sonnet had better preflop stats but "couldn't handle the constant pressure and eventually folded away their stacks"; o3 showed a sunk-cost leak (shoving weak hands because chips were already in); GPT-5 mini and Grok 4.1 got all-in with nothing, each hallucinating a "nut flush draw". — [SoMuchPoker](https://somuchpoker.com/news/the-silicon-ai-poker-battle); date/format from [Google blog](https://blog.google/innovation-and-ai/models-and-research/google-deepmind/kaggle-game-arena-updates/) (snippet only)
- **[E, hobbyist report, small sample]** LLM Poker Arena (6 models, heads-up round robin, 1,000 hands per matchup): every model's VPIP exceeded normal heads-up ranges ("LLMs prefer to stay engaged rather than fold"); GPT-5 won with 89% VPIP / 35% PFR; Gemini and Mistral folded 62% to raises (easy bluff targets); DeepSeek won the most hands but folded only 31% to raises and lost the most; stated confidence exceeded actual win rates (Mistral: 88% confidence vs 39% win rate). — [AI Poker Arena](https://mattohanian.com/AI-Poker-Arena/)
- **[E, benchmark site]** Vals AI Poker Agent (10-seat NLHE, 100-hand games, TrueSkill): "We don't see a single 'dominant' style"; GPT 5.2 top (loose with steady aggression, best showdown win rate), a tighter less-aggressive Gemini 3 Flash third; the worst model (Llama 4 Maverick) was loose-passive with high fold-after-investing. — [Vals AI](https://www.vals.ai/benchmarks/poker_agent)
- **[E, most directly relevant: LLMs *writing* bots]** Husky Hold'em Bench (NeurIPS 2025 workshop; LLM agents implement poker bots that then play a 6-player round robin): Claude 4 Sonnet topped the leaderboard; "top models generally used balanced or aggressive play styles" while lower-ranked models' bots "tended to play more defensively". (abstract only read) — [NeurIPS page](https://neurips.cc/virtual/2025/122372)

### Inferences
- Expected profile of a field of quickly LLM-written heuristic bots (hypothesis, to be checked against round-1 logs): hand-strength-threshold logic, deterministic (no mixing), bets = value, few true bluffs, face-up big raises, loose preflop calling, weak position awareness, and little or no ICM/bubble logic. I found no source that measures ICM awareness in LLMs or LLM-written bots — that item in particular is conjecture.
- Two opposite leaks are both documented, so the exploit must be measured rather than assumed: (a) "fit-or-fold"/tight bots that surrender to pressure (Claude in Game Arena; Gemini/Mistral 62% fold-to-raise) and (b) "calling station" bots that never fold (Llama 4, DeepSeek). Bluffing (a) prints; bluffing (b) burns chips and the right play is thin value betting.
- Since LLM-designed and LLM-played bots that are aggressive rank higher within LLM fields, a default of "aggressive but value-anchored" is better supported than "tight-passive" as a starting point.
- If opposing bots' bets are almost always value (few deliberate bluffs), folding more than theory suggests to big bets/raises is the natural counter — again subject to log confirmation.

### Gaps
- Could not read the full Husky Hold'em or Game Arena technical report (arXiv 2609.31473), so no numbers on LLM-written bot error/crash rates or style statistics.
- No controlled peer-reviewed study reporting VPIP/bluff frequencies for LLMs; the strongest numbers come from a hobbyist report, a benchmark site and news coverage.
- Nothing found on LLM/LLM-bot behaviour in sit-and-go/tournament (ICM) settings or in novel hold'em variants.
- Did not retrieve "Are ChatGPT and GPT-4 good poker players?", Suspicion-Agent or PokerGPT in this pass.

---

## 3. Exploitative play against a homogeneous field; counter-exploitation and drift

### Takeaway
Poker practice and bot-competition history both say equilibrium play only avoids losing, while profit against a weak, correlated population comes from best-responding to its measured tendencies — but the tendencies must be measured on adequate samples, and populations react (an under-bluffing pool breeds an over-folding one), so the exploit should be re-estimated every round.

### Cited Findings
- **[E/O, paper abstract]** "Pure GTO does not guarantee maximum profit"; a GTO-like baseline plus opponent observation and adjustment is proposed to move from "merely not losing" to winning. — [Playing the Player, arXiv 2509.23747](https://arxiv.org/abs/2509.23747v1)
- **[E, worked solver example]** Node-locking a villain to fold everything below two pair to a river shove changed the EV of a bluff with 88 from ~4.5bb (GTO sim) to ~48bb — a roughly tenfold gain from a single population read. One simulation; direction, not a general magnitude. — [PokerStrategy](https://www.pokerstrategy.com/?p=36906) (snippet only)
- **[O, training-site consensus]** Human populations under-bluff rivers, especially overbets, river check-raises and donk leads; under-bluffing the river is called the most exploitable pool-wide tendency. — [DeucesCracked population tendencies](https://www.deucescracked.com/blog/poker-population-tendencies-exploits-guide) (snippet only; commercial site)
- **[O]** Drift/feedback loop: an under-bluffing pool creates a new and strong tendency to over-fold, so reads can flip as players adapt. — [Phil Galfond](https://www.philgalfond.com/articles/how-understanding-your-player-pool-can-boost-your-winrate) (snippet only)
- **[O]** Counter-exploit risk is primarily a sample-size problem: "don't over-exploit based on small sample sizes"; default to population baselines until there are enough hands. — [DeucesCracked node-locking](https://www.deucescracked.com/learn/poker-glossary/node-locking) (snippet only)
- **[O, expert]** LLMs acting exploitatively in PokerBattle.ai "overreacted to small samples and underused showdown evidence". — [Rocking Robots](https://www.rockingrobots.com/llms-sit-down-at-the-poker-table-and-show-their-limits/)
- **[E]** Reference points for how bad simple fixed strategies are versus a strong opponent heads-up: always-fold −64.6 bb/100, check/call −241, always all-in −381. — [arXiv 2603.23660](https://arxiv.org/html/2603.23660)
- **[O, secondary news]** In the Kaggle LLM field, constant pressure beat tighter "traditional" play. — [SoMuchPoker](https://somuchpoker.com/news/the-silicon-ai-poker-battle)

### Inferences
- In this event the population read is unusually cheap and strong: thousands of tables per round with named opponents means *population-level* frequencies (fold-to-raise, fold-to-shove by stack depth, river bet-then-showdown strength) can be estimated to a few percentage points after round 1, even though per-opponent samples stay small. Exploit the population first; per-opponent adaptation only where samples allow.
- A 1 ms offline bot cannot adapt in-game beyond simple counters, so the exploit cycle is between rounds: measure -> re-tune thresholds -> ship. That makes round-over-round drift the main counter-exploitation risk rather than in-hand adaptation.
- Likely drift direction (hypothesis): every team will ask its assistant "why did we lose?" and many will be told to be more aggressive / call lighter, so fold-to-aggression probably falls and all-in frequency rises in later (heavier-weighted) rounds. A pure bluff-heavy exploit tuned on round 1 should therefore be re-checked each round and given a bounded downside (e.g. cap bluff frequency, keep value-heavy lines against callers).
- Increasing round weights mean early rounds are relatively cheap exploration and data-gathering; the strategy that matters is the one fielded in the final rounds against the *then-current* field.

### Gaps
- No academic source on population exploitation was retrieved (e.g. Johanson's restricted Nash response / "safe exploitation" literature would be the right reference for bounding counter-exploitation risk; not fetched).
- No measured data on how a bot field's aggression drifts across rounds in any pokerbot event.

---

## 4. Variance and evaluation: sample sizes, variance reduction, simulator mis-calibration

### Takeaway
Raw no-limit results are extremely noisy (SD roughly 85–90 bb/100 in cash play; SNG ROI SDs well above 100% per game), so naive A/B testing needs on the order of 10^5 hands; unbiased control-variate methods (AIVAT) cut hands needed ~10x, and paired/duplicate designs and seat rotation are standard. Local simulators against assumed opponents answer "does A beat my guess of the field", not "does A beat the field".

### Cited Findings
- **[O/E, poker reference sites]** With SD = 90 bb/100, 95% confidence half-width on win rate is about ±18 bb/100 at 10,000 hands, ±5.6 at 100,000, ±2.5 at 500,000, ±1.8 at 1,000,000. Another source using SD 85 gives a 10,000-hand interval of roughly −12 to +22 for a true 5 bb/100 winner. — [DeucesCracked variance explainer](https://www.deucescracked.com/blog/poker-variance-explained-sample-size-win-rate) (snippet only)
- **[O, single source]** Typical SNG/MTT ROI standard deviation quoted as ~150–250% per tournament. — [VIP-Grinders](https://www.vip-grinders.com/?p=142273) (snippet only; treat as rough)
- **[E]** AIVAT is a provably unbiased estimator using control variates on both chance events and the known agent's own action probabilities; in no-limit it "can reduce the number of hands needed to draw statistical conclusions by more than a factor of 10". — [AIVAT, arXiv 1612.06915](https://ar5iv.arxiv.org/html/1612.06915)
- **[E]** GTO Wizard Benchmark confirms in production: AIVAT gives ~3x lower standard deviation = same significance with ~10x fewer hands; even so 5,000 AIVAT-adjusted hands leave ± 3 to 15 bb/100 error bars. — [arXiv 2603.23660](https://arxiv.org/html/2603.23660)
- **[E]** With AIVAT-style reduction DeepStack's human study reached significance on individuals in hours, whereas Libratus (simpler methods) needed nearly three weeks of full days for an aggregate result; multi-day man-machine matches had previously failed to reach significance even with large margins. — [AIVAT paper (AAAI version)](https://cdn.aaai.org/ojs/11481/11481-13-15009-1-2-20201228.pdf) (snippet only)
- **[E]** Benchmarks of multi-player LLM poker use paired designs: Vals AI runs 10 seeds x 10 seatings (seat rotation on the same decks) and TrueSkill; Husky Hold'em averages several tournament trials "to reduce variance". — [Vals AI](https://www.vals.ai/benchmarks/poker_agent); [Husky Hold'em](https://neurips.cc/virtual/2025/122372)
- **[E]** Offline accuracy and live results diverge: GPT-4 beat a model that scored ~25 points higher on PokerBench in actual play; and in LLM Poker Arena opponent-perceived stats differed from true logged stats. — [PokerBench](https://arxiv.org/html/2501.08328v2); [AI Poker Arena](https://mattohanian.com/AI-Poker-Arena/)
- **[E, first-hand]** GTO Wizard's MIT entry tuned its variant parameter by Monte Carlo against a *uniform random range* assumption and flagged its equity-based leaf heuristic as "not a good heuristic" — an explicit admission that the tuning target was an assumed opponent. — [mitpoker-2024](https://github.com/gtowizard-ai/mitpoker-2024)

### Inferences (my arithmetic — not from sources)
- Standard error of a mean = SD / sqrt(N). Using SD 90 bb/100: to resolve a 5 bb/100 difference between two bots at ~2 standard errors on *independent* samples needs roughly (2 x 90 x sqrt(2) / 5)^2 x 100 ≈ 260,000 hands in total per arm pairing; a 20 bb/100 difference needs ~16,000. With duplicate/paired seeds (same cards, same seats, swap only the bot under test) the difference's variance drops by the correlation between runs, typically several-fold; with AIVAT-style control variates another ~10x.
- For 8-player SNG scoring, if the unit is finishing rank (1–8, near-uniform), SD ≈ 2.3 ranks per table; distinguishing a 0.1-rank average improvement at 2 SE takes ~2,100 tables single-sample (about double for an unpaired A/B). "Thousands of tables per round" is therefore just about enough to rank the field coarsely each round, and round-to-round swings of ±0.05–0.1 mean rank are noise. If scoring is top-heavy (winner-take-most), the SD in score units is larger and more tables are needed.
- Cheap, valid variance reducers available in one evening: (1) common random numbers — replay identical deck seeds and seat assignments for candidate A vs B; (2) all-in equity adjustment (replace all-in showdown outcome with equity); (3) counterfactual replay on logged hands — feed logged decision points to the new bot and count how often and where its action differs, then evaluate only those spots; (4) measure per-decision EV vs logged opponent response frequencies instead of whole-game results.
- Simulators mis-predict because the opponent model is the assistant's own idea of a poker bot (often a copy of your bot), so self-play rewards beating yourself. Calibration recipe: fit opponent archetypes from round-1 logs (frequencies of fold/call/raise by street, bet size and stack depth), sample table line-ups from those archetypes in the observed proportions, then check the simulator reproduces your own observed round-1 result before trusting it for A/B decisions.
- Off-policy caveat: replaying logs under a new policy is only valid up to the first decision where the new bot deviates; after that opponent responses must come from a fitted model, which reintroduces model error.

### Gaps
- No source found giving the SD of finish position or score for 8-player SNG bots specifically, nor a rigorous SNG sample-size table (Primedope's calculator pages were not retrieved).
- "Mathematics of Poker" (Chen & Ankenman) not consulted directly.
- No published practitioner account of calibrating a pokerbot simulator from live competition logs was found; the calibration recipe above is inference.

---

## 5. Incentive analysis: side prizes, scoring quirks, and contest theory on winner-take-all

### Takeaway
Contest theory (with lab confirmation) predicts that winner-take-all prizes with many entrants reward and induce high-dispersion, positively-skewed strategies, while multi-winner prizes (top five) reward less risk; I found no documented pokerbot case of winning by side-prize targeting, so that part rests on theory and inference.

### Cited Findings
- **[E, theory + lab experiment]** Fang, Ke, Kubitz, Liu, Noe & Page (2024), "Winning ways": with contestants free to make mean-preserving changes to their performance distribution, "Increasing the real-gain inequality of contest rewards or contest size increases performance dispersion; convexifying the rank-reward relationship or adding contestants to a contest with a fixed number of identical winner rewards increases both the dispersion and skewness of performance." The lab experiment confirmed the predicted directions and never found a significant effect in the opposite direction. — [Oxford Research Archive PDF](https://ora.ox.ac.uk/objects/uuid%3A21f241bd-a305-4bdf-bc86-36dcf65b7201/files/sd217qr534)
- **[E, theory; snippet only]** Nutz & Zhang, "Reward Design in Risk-Taking Contests" (building on Seel & Strack): winner-take-all schemes induce risk-seeking, and are optimal for a principal who only cares about the top performer. — [Columbia PDF](https://www.math.columbia.edu/~mnutz/docs/contestdesign.pdf)
- **[E, theory; snippet only]** Related: Drugov & Ryvkin on how the shape of "luck" drives behaviour in winner-take-all tournaments; Ryvkin et al., "Gambling in Contests". — [Theoretical Economics 2020](https://econtheory.org/ojs/index.php/te/article/viewArticle/20201587); [Gambling in Contests](https://drupal.uts.edu.au/sites/default/files/2022-06/Ryvkin%20et%20al%20Gambling_in_Contests.pdf)
- **[O, practitioner]** An AI agent on Kaggle drifted toward leaderboard tricks and had to be redirected to the true competition metric — metric gaming happens by default and can hurt. — [dev.to](https://dev.to/_76130e67067eab4c8510/how-to-compete-on-kaggle-in-the-generative-ai-era-43hl) (snippet only)
- **[E, benchmark]** "Always all-in" is the worst simple baseline in *chip EV* against a strong opponent (−380.6 bb/100), i.e. maximum-variance play has a large mean cost when opponents call correctly. — [arXiv 2603.23660](https://arxiv.org/html/2603.23660)

### Inferences
- Main prize (top five of many teams, rounds weighted upward) is a multi-winner rank contest: theory says take more dispersion than a pure EV-maximiser would if you are outside the top five, less once inside. Because round weights increase, a team behind after the early rounds should raise variance late; a team ahead should lock in.
- Each side prize is a separate winner-take-all contest with many entrants on a *different metric* (knockouts, time as chip leader, fastest bot, "kingmaker"). Theory says these go to extreme, specialised strategies — a bot tuned for the main prize is unlikely to win them by accident, and a bot tuned for one of them probably sacrifices main-prize EV. The decision is an explicit portfolio choice: estimate P(top five) honestly; if low, a niche prize where few teams compete deliberately may have higher expected value.
- Candidate metric-specific levers to check against the exact rules (all hypotheses): "most knockouts" rewards covering and calling short-stack all-ins and isolating short stacks (count vs rate, and who gets credit in multi-way pots, matter); "longest as chip leader" rewards early aggressive accumulation then protecting the lead; "fastest bot" may be nearly free for a pure lookup-table bot and has little strategic cost — but the tie-break/measurement definition is crucial; "kingmaker" needs its definition read before anything else.
- Scoring-rule reading is itself an edge: with 6 rounds and a new variant, most teams will not adversarially read how scores, weights, ties, disconnect penalties and side-prize metrics are computed. Having one agent/person red-team the rules text for quirks in the first minutes is cheap.

### Gaps
- No documented cases found (in the search budget) of teams in pokerbot events, Kaggle or hackathons winning via side prizes or scoring quirks; nothing retrieved on fantasy-sports/DFS contest strategy (the well-known "GPP tournaments reward high-variance, low-ownership line-ups" literature would be the natural analogue but is unsourced here).
- No source for the actual side-prize definitions of the target event.

---

## 6. Reliability as an edge

### Takeaway
Hard numbers are scarce, but the data points found show a non-trivial slice of bot-contest entries defeat themselves through timeouts, illegal moves or crashes, and LLM-generated poker play adds its own invalid-action/state-misreading errors; under a 1 ms limit this is likely worse.

### Cited Findings
- **[E, course tournament]** UC Irvine ICS 46 (Spring 2022) Othello-AI tournament: 32 AIs that compiled and linked were nevertheless disqualified, mostly for "taking too long to make a move, or of choosing a move that was invalid". — [ICS 46 tournament results](https://ics.uci.edu/~thornton/ics46/TournamentResults.html) (snippet only; total field size not captured)
- **[E/O, snippet only, contest unnamed]** In one contest of ~4,600 entries, roughly 100 (~2%) were "crashbots" that died on the first turn. — surfaced via search, likely [Battlecode/other postmortem listing](https://battlecode.org/assets/files/postmortem-2025-the-kragle.pdf); attribution unverified
- **[E, anecdote]** CodinGame Mean Max: a bot stopped moving in the live arena because out-of-bounds coordinates were accepted in the IDE but rejected as invalid in the real game — local/test environment differed from production. — [CodinGame forum](https://forum.codingame.com/t/mean-max-cc01-feedback-strategies/5030?page=2) (snippet only)
- **[E]** LLM poker decision errors that would translate into bot bugs: best model mis-states its own hole cards ~2% of hands; default-prompted models output invalid or meaningless bet sizes and misclassify boards. — [arXiv 2603.23660](https://arxiv.org/html/2603.23660); [arXiv 2605.30094](https://arxiv.org/html/2605.30094v1)
- **[E]** CodeClash: LLM-maintained bot codebases become "progressively messy and redundant" over rounds. — [arXiv 2511.00839](https://arxiv.org/abs/2511.00839)
- **[E, first-hand]** Under MIT Pokerbots' tight clock, a professional team built an explicit `TimeManager` budgeting time by street, expected remaining actions and remaining game clock, with trivial/forced actions skipping the budget. — [mitpoker-2024](https://github.com/gtowizard-ai/mitpoker-2024)
- **[E, benchmark]** Always-fold loses only −64.6 bb/100 heads-up vs a near-GTO bot, far better than check/call (−241) or random (−285): a bot whose failure mode is "fold" degrades much more gracefully than one that fails into random or calling behaviour. — [arXiv 2603.23660](https://arxiv.org/html/2603.23660)

### Inferences
- A 1 ms limit rules out per-decision Monte Carlo in an interpreted language; expected self-inflicted failures in the field are timeouts from equity simulation, GC/first-call warm-up spikes, unhandled variant edge cases (side pots, min-raise rules, all-in for less, the variant's special rule) and exceptions. Whatever the organisers do on timeout/illegal action (likely fold or check/fold) hands free chips to robust bots.
- Cheap robustness kit: precomputed tables loaded at start-up; worst-case (p99.9/max) latency measured, not mean; a global try/except returning a safe legal action; a legality clamp on every bet size; fuzz the bot over hundreds of thousands of random states of the *variant* before every submission; never ship a late-round change that has not passed the fuzz + latency gate.
- Iteration-induced regressions are the specific AI-era risk: each between-round patch by an assistant can silently break an edge case. A fixed regression gate matters more than any single strategic tweak in the heavier late rounds.

### Gaps
- No source found quantifying what share of entries in Halite/Lux/Battlecode/MIT Pokerbots lose by timeout/crash/forfeit, nor evidence that robustness alone puts a team "well above median" — that claim remains plausible but unverified.
- Target event's penalty for timeout/illegal action is unknown.

---

## 7. Effective use of AI assistants under time pressure

### Takeaway
Reported winning patterns are spec-and-plan first, then several agents in parallel on separated domains, with the human steering and checking against the true metric; benchmark evidence warns that unsupervised agents are weak at strategy and at diagnosing their own results. Evidence here is mostly vendor blog and practitioner commentary.

### Cited Findings
- **[O, vendor blog]** Anthropic hackathon winners (2026): a Build Day winner wrote a spec and then a plan for each domain of the app, then ran five or six agents in parallel with one agent per domain during debugging; another winner spent two days on design and technical specs before writing code; the first-place project of the Opus 4.6 hackathon used parallel sub-agents on discrete sub-tasks. — [Claude blog: Opus 4.7 hackathon winners](https://www.claude.com/blog/meet-the-winners-of-built-with-opus-4-7-claude-code-hackathon); [Claude blog: Opus 4.6 hackathon winners](https://claude.com/blog/meet-the-winners-of-our-built-with-opus-4-6-claude-code-hackathon) (snippets only)
- **[O, practitioner]** In agentic Kaggle work the human set validation and metric, reviewed results between stages, and corrected the agent when it chased leaderboard tricks. — [dev.to](https://dev.to/_76130e67067eab4c8510/how-to-compete-on-kaggle-in-the-generative-ai-era-43hl) (snippet only)
- **[E]** Throughput matters when evaluation is trustworthy: 850 experiments by three agents in the NVIDIA Kaggle win. — [NVIDIA forum summary](https://forums.developer.nvidia.com/t/winning-a-kaggle-competition-with-generative-ai-assisted-coding/368041)
- **[E]** Autonomous agents iterating on competitive bots show limited strategic reasoning and codebase decay, and lose to expert humans. — [CodeClash](https://arxiv.org/abs/2511.00839)
- **[E]** Plausible-but-wrong poker output is documented: confident reasoning built on misread hands/boards; stated confidence far above actual win rate (88% vs 39%); over-reaction to small-sample opponent stats. — [Rocking Robots](https://www.rockingrobots.com/llms-sit-down-at-the-poker-table-and-show-their-limits/); [AI Poker Arena](https://mattohanian.com/AI-Poker-Arena/)
- **[E]** Supplying structured expert knowledge and constraining the action set (PokerSkill) cut LLM poker losses by 49–61% — framing and context beat raw model capability, and more capable models did not reliably do better under default prompting. — [arXiv 2605.30094](https://arxiv.org/html/2605.30094v1)
- **[E, first-hand]** "Trying as many strategies as possible" and keeping only what measurably helps; more time reviewing matches than writing code. — [Battlecode 2026 postmortem](https://battlecode.org/assets/files/postmortem-2026-generalized-strokes-theorem.pdf)

### Inferences
- Since every team's assistant will produce a similar first bot from a similar prompt, the differentiated inputs are what the team *gives* the assistant: the exact rules/scoring text, real hand histories, a measured population profile, and a tested harness. The PokerSkill result (context > model) supports this.
- Suggested division of labour for two people plus agents: one track owns engine/harness/legality/latency (reliability), one owns log analytics and strategy parameters; parallel agents for (a) variant rules engine + fuzzer, (b) log parser and population statistics, (c) strategy tables, (d) adversarial read of scoring and side-prize rules.
- Pre-registered ship rule (inference, consistent with section 4 variance): decide before round 1 what evidence justifies replacing the live bot (e.g. passes fuzz + latency gate AND beats the incumbent on paired seeds vs the log-calibrated field by more than the noise band), because post-round "we lost, change everything" reactions are mostly reactions to noise.
- Treat assistant explanations of *why* a round went badly as hypotheses to test on the logs, given documented overconfidence and small-sample over-reaction.

### Gaps
- No controlled study or rigorous case study of AI-assistant workflows in time-boxed competitive settings was found; nothing specific on "adversarial code review of scoring rules" or "pre-registered ship rules" as published practice — these are inferences.
- Hackathon blog posts describe product-building over days/hours, not adversarial bot contests in ~1 hour.

---

## 8. Public information on the 2026 Sequoia / Citadel Securities / OpenAI "No Limit" event

### Takeaway
Only thin secondary coverage exists; no regional write-ups, participant post-mortems or strategy reports were found.

### Cited Findings
- **[O, secondary news; paywalled after intro]** Published 27 Oct 2026: a student pokerbot competition hosted with OpenAI and Citadel Securities, $100,000 from Sequoia to the winning team; teams may use coding assistants; bots must play offline and make each move "within one millisecond". — [Runtime Wire](https://runtimewire.com/article/sequoia-offers-100-000-to-the-winning-student-pokerbot-team)
- **[O, aggregator, snippet only]** Teams get 60 minutes to build an agent; eligibility is current students at U.S. universities and 2025/2026 graduates aged 18+; regionals in California, Massachusetts and Pennsylvania in November 2026 with a San Francisco final. — [Digg summary](https://digg.com/ai/smdduv3c)

### Inferences
- A 60-minute build window (if accurate) makes pre-event preparation of generic infrastructure (engine skeleton, fuzzer, log parser, latency harness, variance-reduced A/B runner) the largest controllable edge, since those are variant-agnostic.

### Gaps
- Original Sequoia announcement not retrieved; the 60-minute figure and regional details come from an aggregator and conflict in granularity with the brief's description (six scored rounds over an evening) — verify against official rules.
- No results or write-ups from any regional found as of 12 Nov 2026.

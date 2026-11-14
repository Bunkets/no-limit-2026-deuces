# Competition write-ups: what worked in past poker-bot contests (new-variant, tight-time-limit events)

Source-quality legend used below: **[1st-hand]** = written by the competitor/organiser; **[2nd-hand]** = press, aggregator, or a search-engine summary of a page I could not open directly; **[unverified]** = single third-party source, not confirmed by an official one.

## 1. MIT Pokerbots: variants by year, time limits, and what top teams published

### Takeaway
MIT Pokerbots changes the variant every year and gives bots only milliseconds per action (2024: 30 s per 1,000 hands); published entries that did well either (a) solved an abstracted game offline with CFR and shipped lookup tables (2017 winner), or (b) used precomputed/Monte Carlo equity plus a small number of variant-specific heuristics and tuned constants by simulation (GTO Wizard 2024, 2013 runner-up). Public first-hand winner write-ups for 2020-2026 are scarce; the best-documented entry is GTO Wizard AI's 2024 sponsor bot.

### Cited Findings
- Organisers "come up with a creative poker variant to make the tournament unique each year" [1st-hand, sponsor/competitor] — [gtowizard-ai/mitpoker-2024](https://github.com/gtowizard-ai/mitpoker-2024)
- 2021 variant: Blotto Hold'em (heads-up NLHE, multiple boards played separately) [2nd-hand: search summary of the 2021 lecture notes] — [Poker Lecture Notes 2021 (Scribd)](https://www.scribd.com/document/690354262/Poker-Lecture-Notes-2021)
- 2024 variant: Auction Hold'em — NLHE plus a bidding round right after the flop for a third hole card; second-price (winner pays the second-highest bid); exact ties give both players a card; bids go into the pot [1st-hand] — [gtowizard-ai/mitpoker-2024](https://github.com/gtowizard-ai/mitpoker-2024)
- 2024 resource limits: 30 seconds to play 1,000 hands (i.e. a few ms per action at most), 1 GB RAM, 100 MB compressed submission [1st-hand] — [gtowizard-ai/mitpoker-2024](https://github.com/gtowizard-ai/mitpoker-2024)
- 2026 variant: heads-up, three hole cards, two-card flop, each player discards one card face-up onto the shared board (six board cards by the river); 1,000 rounds, 1/2 blinds, 400-chip stacks [1st-hand by a participant, not organiser] — [Markus112105/pokerbot](https://github.com/Markus112105/pokerbot)
- Variant list as emulated by a third-party practice engine: 2020 Permutation Hold'em (card ranks secretly shuffled, bots must learn which ranks are strong), 2022 Swap Hold'em (hole cards randomly exchanged with deck cards), 2023 "Red River Hold'em" (red river card triggers an extra board card and betting round), 2024 Auction Hold'em, 2025 Bounty Hold'em (secret bounty rank, changes every 25 hands), 2026 "Toss Hold'em" (three hole cards) [unverified; third-party repo, 2nd-hand via search summary] — [aniketxdey/pokerbots](https://github.com/aniketxdey/pokerbots)
- Official org hosts engine-2021, engine-2023, engine-2025, engine-2026, class-resources-2024/2025/2026 (lecture material), reference-1/2/3-2026 (three reference bots), and `pbots_calc` (a ranged equity calculator in C) [1st-hand] — [github.com/mitpokerbots](https://github.com/mitpokerbots)
- 2017 winner (Fro116): trained with Counterfactual Regret Minimization on an abstracted game; repo covers hand bucketing, state-space abstraction, precomputed discard logic using poker-specific knowledge, and explicit handling of "off-tree" opponent actions; includes `report.pdf` strategy overview [1st-hand] — [Fro116/Pokerbots](https://github.com/Fro116/Pokerbots)
- 2017 prize winner (SPAM): basic win-rate-table bot plus a reinforcement-style learner [2nd-hand: search summary of repo] — [sebLopezCot/SPAM_pokerbot_2017](https://github.com/sebLopezCot/SPAM_pokerbot_2017)
- 2013, 2nd place in new-team bracket (Jeremy Rubin): no big lookup tables; decisions driven by Monte Carlo equity (10,000 rollouts) and tracked opponent statistics, adjusting aggression/looseness per opponent; author notes equity precision was not the bottleneck [1st-hand] — [mit.edu/~jlrubin/projects/pokerbots](https://www.mit.edu/~jlrubin/projects/pokerbots)
- 2021 entry (ngnnah): pot-odds calculations plus randomisation, self-reported >50% win rate [2nd-hand: search summary] — [ngnnah/python_AutonomousPokerbot](https://github.com/ngnnah/python_AutonomousPokerbot)
- GTO Wizard AI 2024 bot architecture: C++17 core with Cython/Python wrapper; custom evaluator (OMPEval-based, extended to 5-8 cards, ~400M hands/s single thread); real-time search with the leaf value set to all-in equity; a time manager that budgets per street from remaining game clock and expected remaining actions, exempting precomputed lookups and forced actions; built in about 5 days [1st-hand] — [gtowizard-ai/mitpoker-2024](https://github.com/gtowizard-ai/mitpoker-2024)
- GTO Wizard considered an MCCFR-solved abstraction "blueprint" the optimal approach for the time limit but chose search for scalability; they state equity-as-leaf-value undervalues draws and a hand-written draw "boost" did not significantly help [1st-hand] — [gtowizard-ai/mitpoker-2024](https://github.com/gtowizard-ai/mitpoker-2024)
- A 2026 participant bot beat MIT's skeleton and three 2026 reference bots 12/12 matches (+9.8 to +14.4 bb/hand) using only precomputed tables and heuristics, no solver in the decision path; author cautions these are course baselines, not winners [1st-hand] — [Markus112105/pokerbot](https://github.com/Markus112105/pokerbot)

### Inferences
- The recurring winning recipe at MIT is "precompute offline, look up online": either CFR tables on a bucketed game (weeks of prep) or equity tables + tuned heuristics (days). For a one-evening event only the second is feasible.
- Edge came from variant-specific valuation (e.g. what the extra card/auction is worth) rather than from generic hold'em strength; teams that re-derived equity tables for the new rule quickly had an advantage.
- Per-action time at MIT (roughly 30 ms/hand total) is looser than 1 ms/decision; MIT approaches that do Monte Carlo at decision time must be converted to lookups for a 1 ms Python limit.

### Gaps
- No official MIT page listing every year's variant and time limit was retrieved; "River of Blood" and "Flip Hold'em" were not confirmed by any source (the one third-party list names 2023 as "Red River Hold'em"). 2019 and earlier variants not found.
- No first-hand write-ups found from the 2020-2023 or 2025-2026 MIT winning teams; official final standings were not retrieved.
- GTO Wizard's final 2024 placement is not stated in its repo (they were a sponsor).
- Lecture slides/videos in class-resources repos were not opened; their contents (reference-bot strategies) are unreported here.

## 2. Auction-style and discard/expose-style variants: reported strategic insights

### Takeaway
For auctions, the documented method is: value = (equity with the prize) minus (equity without it), precomputed per hand/board, then scaled by a multiplier found by simulation (GTO Wizard: 1.8x in a heads-up second-price auction) and, in tournament formats, budgeted against stack/survival. For discard/expose, public bots keep the best two-card combination by equity, expose the card that leaks least, and use opponents' exposed cards to narrow ranges.

### Cited Findings
- GTO Wizard 2024 bid: precompute for every hand and flop the "3v2 minus 2v3" equity difference vs a uniform random range (a 1,755 x 1,326 matrix), then multiply by a constant 1.8 because the holder of the third card "overrealises" equity; 1.8x beat multipliers from 0.5 to 2.5 in Monte Carlo bot-vs-bot simulation; authors note the multiplier should probably vary by position [1st-hand] — [gtowizard-ai/mitpoker-2024](https://github.com/gtowizard-ai/mitpoker-2024)
- Boston "No Limit" regional variant per a participant: eight-player NLHE "with a five-card flop auction"; their bot "scores five-card flop combinations and budgets a separate auction-chip balance over an estimated survival horizon" [1st-hand] — [AlexPha45/No-Limit-Pokerbots](https://github.com/AlexPha45/No-Limit-Pokerbots)
- Same team's iteration log: v5 replaced "full-tournament auction budgeting with a stack-aware survival horizon based on practice-table evidence"; v6 "scaled auction budgets with pot size"; v2 tried "more permissive auction choices" [1st-hand] — [AlexPha45/No-Limit-Pokerbots](https://github.com/AlexPha45/No-Limit-Pokerbots)
- Sequoia reportedly posted that bots bid an average of 28 chips for the flop in round 1 and 66 by the final round at the Boston regional (i.e. the field's bids more than doubled over the evening) [2nd-hand: search summary of Sequoia's X posts; original post not opened] — [Sequoia on X](https://x.com/sequoia)
- Bay Area regional variant (first-hand from a participant repo): three hole cards; after the flop every live player discards one card face down and exposes one retained card; the third card stays hidden; showdown uses the two retained cards plus board; engine action is `Action("select", cards=(discard_index, reveal_index))` [1st-hand] — [nnicholas-c/poker_sequoia](https://github.com/nnicholas-c/poker_sequoia)
- A practice bot for that variant ("SF Contender"): precomputed equity for all 169 two-card and 1,755 three-card classes; discard "keeps the pair with the highest equity"; own reveal aims to "reveal the least information" with some randomness; reads opponents' face-up reveals to narrow hidden cards; self-reported 36.4 points/table vs 12.5 par against weak open-source bots [1st-hand, but practice only, no official result] — [aniketxdey/pokerbots](https://github.com/aniketxdey/pokerbots)
- 2017 MIT winner precomputed discard decisions using poker-specific knowledge inside a CFR-trained bot [1st-hand] — [Fro116/Pokerbots](https://github.com/Fro116/Pokerbots)

### Inferences
- Auction value is a marginal-equity quantity, not raw hand strength: bid according to how much the prize changes your equity, then scale. The 1.8x figure is specific to a heads-up second-price auction for a private card; in a sealed-bid (likely first-price, multi-player) auction for public flop cards the multiplier would differ and must be re-tuned by simulation in the provided simulator.
- The reported rise in average bids (28 to 66) suggests fields initially under-bid and learn to bid more; a bot whose bid scale is a single tunable constant can track the field between rounds.
- In an ICM sit-and-go, auction chips are survival chips: both public Boston-variant designs cap auction spend relative to stack/pot rather than bidding raw EV.
- With an exposed card, each opponent's range collapses from 1,326 combos to at most ~50 (one known card + one unknown), so cheap exact enumeration against the exposed card becomes possible within tight time budgets.

### Gaps
- Exact auction rules of the Boston variant (first- vs second-price, who pays, how the five face-up cards map to the flop) were not found in any public source.
- No quantitative first-hand analysis of optimal expose choice (e.g. expose high card vs low card) was found.
- The 28/66 chip statistic is second-hand and needs verification against the original post.

## 3. ACPC and other contests: simple exploitative / rule-based entries and opponent modelling

### Takeaway
In ACPC, equilibrium-approximation bots dominated head-to-head (instant run-off), but total-bankroll scoring rewards exploiting weak opponents, and comparatively simple exploitative entries placed well in multi-player events; the most robust modelling method on record is "implicit modelling" — precompute a small portfolio of counter-strategies and use online results to pick among them — rather than fitting a detailed opponent model online.

### Cited Findings
- ACPC total-bankroll metric sums winnings over all matches and "favors agents that are more exploitative" [2nd-hand: search summary] — [AIPT Section 1.2: Background](https://aipokertutorial.com/history-of-solving-poker/)
- AKI-RealBot (TU Darmstadt) took 2nd in the 2008 ACPC 6-player limit event using a Monte Carlo decision-tree engine; its result was "mostly due to its superior ability to exploit weaker bots", and its opponent model targeted players who had lost money over the previous 500 hands [2nd-hand: search summary of the authors' paper] — [An Exploitative Monte-Carlo Poker Agent (Springer)](https://link.springer.com/chapter/10.1007/978-3-642-04617-9_9)
- Baby Tartanian8 (CMU) won the total-bankroll category and placed third in bankroll instant run-off in the same ACPC year; extra tie-break matches erroneously reused the same card sequence, biasing results [2nd-hand] — [HPCwire](https://www.hpcwire.com/off-the-wire/cmus-baby-tartanian8-pokerbot-sweeps-annual-competition/)
- Analysis of ACPC no-limit agents found successful bots "extremely exploitable", in some cases more than always folding [2nd-hand: search summary] — [Equilibrium Approximation Quality of Current No-Limit Poker Bots (arXiv 1612.07547)](https://arxiv.org/pdf/1612.07547)
- Implicit modelling (Bard, Johanson, Burch, Bowling, AAMAS 2013): instead of estimating an opponent model then computing a response, precompute a portfolio of responses and use online data to estimate each response's utility; authors claim the agent would have won the 2011 ACPC heads-up limit opponent-exploitation event [1st-hand paper, via search summary] — [Online Implicit Agent Modelling](https://webdocs.cs.ualberta.ca/~bowling/publications/b2hd-13aamas-implicitmodelling.html)
- Bard's 2016 PhD thesis extends this end-to-end (building the portfolio by clustering strategies) and concludes implicit modelling is effective for online real-time adaptation; a later paper notes such portfolios are often hand-crafted and the clustering needs a dataset of opponent strategies [2nd-hand summary] — [Bard PhD thesis](https://www.cs.ualberta.ca/~games/poker/publications/bard.phd.pdf); [arXiv 2511.18658](https://arxiv.org/pdf/2511.18658)
- Frequency-counting in practice: 2013 MIT runner-up tracked opponent statistics and adjusted aggression/looseness [1st-hand] — [jlrubin](https://www.mit.edu/~jlrubin/projects/pokerbots); a 2026 tournament bot keeps "per-seat Bayesian counters", steals from seats observed folding too often and avoids bluffing callers [1st-hand] — [Markus112105/pokerbot](https://github.com/Markus112105/pokerbot)
- Field-level (not per-opponent) exploitation: the same author deliberately tightened calling ranges vs Nash, measured by CFR+ best response to cost ~0.2 bb/hand against a perfect shover, "worth paying only against fields that shove less than Nash" [1st-hand] — [Markus112105/pokerbot](https://github.com/Markus112105/pokerbot)
- Boston regional team structured its bot as two switchable engines, "Level 1 (Mathematical)" lookup/ICM and "Level 2 (Exploitative)" with per-table opponent tracking and targeted steals, selected by a build-time flag [1st-hand] — [AlexPha45/No-Limit-Pokerbots](https://github.com/AlexPha45/No-Limit-Pokerbots)

### Inferences
- When bot state resets every table, opponents are anonymous, and tables last a median ~140 hands, within-table per-seat modelling has little data; the higher-leverage adaptation is between rounds: use the hand histories to estimate field-wide frequencies (fold-to-steal, shove/call ranges, bid sizes) and pick among a few prebuilt parameter sets — an offline version of implicit modelling.
- Total-bankroll-style scoring (average points over many tables against a mixed field) rewards exploiting the weakest bots more than being unexploitable.

### Gaps
- No ACPC result was found for a purely rule-based (no search, no solver) entry; ACPC results pages themselves were not retrieved.
- No public write-ups found for Kaggle/hackathon/AAAI-student poker events with comparable formats.
- Explicit Bayesian opponent models and archetype clustering (e.g. Southey et al., "Bayes' Bluff") were not retrieved in this pass.

## 4. Common failure modes

### Takeaway
The failure modes reported first-hand are overwhelmingly operational: timeouts from decision-time Monte Carlo, illegal raise sizes, crashes on unexpected state, and a specific "limping from the big blind" logic bug; each converts to an automatic check/fold and silently bleeds points.

### Cited Findings
- No Limit rules: any error or timeout makes the bot fold (or check if available); 1 ms per decision; bot state resets each table [1st-hand organiser] — [Official rules](https://pokerbot.sequoiacap.com/rules.html)
- A `raise_to` outside `[min_amount, max_amount]` counts as a failed decision and the platform plays check/fold; importing `poker_engine` or `pokerkit` in `agent.py` is rejected by `poker-agent check`; there is a 100 ms per-table time bank that never refills; team targets p99.9 "well under 1 ms" [1st-hand participant] — [nnicholas-c/poker_sequoia](https://github.com/nnicholas-c/poker_sequoia)
- "Many Monte Carlo bots exceed 1 ms and auto-check or fold"; Python timing noise is significant (leave a core free); hold'em-only bots "often error or fold in other variants" [1st-hand] — [aniketxdey/pokerbots](https://github.com/aniketxdey/pokerbots)
- Logic bug at Boston: the big blind's legal "call" option in an unopened pot caused playable hands to limp instead of raise; needed two fix iterations (v3, v4) [1st-hand] — [AlexPha45/No-Limit-Pokerbots](https://github.com/AlexPha45/No-Limit-Pokerbots)
- Mitigations used: legal-action guard that clamps raise sizes plus a cheap fallback action if state handling fails; equity code falls back to a heuristic on error; result was zero recorded automatic actions over 144,206 hands [1st-hand] — [AlexPha45/No-Limit-Pokerbots](https://github.com/AlexPha45/No-Limit-Pokerbots)
- Mitigations used: load all tables at import, decisions are lookups only, no clock reads in decisions, GC deferred to between tables; measured p99 0.13 ms on the slowest path (Apple silicon); "reliability matters more than cleverness" under a 1 ms limit [1st-hand] — [Markus112105/pokerbot](https://github.com/Markus112105/pokerbot)
- Per-table state stored as a CRC-checked struct; parse failure resets to a fresh record rather than crashing [1st-hand] — [nnicholas-c/poker_sequoia](https://github.com/nnicholas-c/poker_sequoia)
- Over-fitting to own baselines: author states beating self-written baselines is "the weakest kind of evidence"; margin over a tight-passive field was only 3.73 vs 3.47 points [1st-hand] — [Markus112105/pokerbot](https://github.com/Markus112105/pokerbot)
- Off-tree actions (opponent bet sizes outside the abstraction) required explicit handling in the 2017 MIT winner [1st-hand] — [Fro116/Pokerbots](https://github.com/Fro116/Pokerbots)
- Heuristic that ignores future streets undervalues draws; ad-hoc draw boost did not help [1st-hand] — [gtowizard-ai/mitpoker-2024](https://github.com/gtowizard-ai/mitpoker-2024)
- Evaluation error at ACPC: tie-break matches reused the same card sequence, biasing results [2nd-hand] — [HPCwire](https://www.hpcwire.com/off-the-wire/cmus-baby-tartanian8-pokerbot-sweeps-annual-competition/)

### Inferences
- A wrapper of "validate action, clamp raise, try/except to check-or-fold" plus a pre-upload legality check is the cheapest points-per-minute investment in a 60-minute build.
- Simulator-vs-live mismatch is mainly a timing issue (local laptop vs event sandbox); budget for at least a 3-5x safety margin under 1 ms.

### Gaps
- No public data on what fraction of the field timed out or crashed at the regionals.

## 5. Sequoia / Citadel Securities / OpenAI "No Limit" 2026: public information on regionals

### Takeaway
Official rules and three participant repos are public, but as of 12 Nov 2026 I found no winner write-up, no field-tendency analysis from organisers beyond one bidding statistic, and no "Kingmaker" prize write-up; the only side prizes surfaced are "mystery prizes" named Empty Bluffer, the Shover, and Calling Station (Bay Area).

### Cited Findings
- Format: teams of 1-2; 60-minute build; six scored tournaments T1-T6 starting 20 minutes apart, each 10,000 iterations of eight-bot sit-and-gos with random table assignment; final score = T1x1 + T2x2 + ... + T6x6; one submission per five minutes, active bot frozen at each tournament start [1st-hand organiser] — [Official rules](https://pokerbot.sequoiacap.com/rules.html)
- Table structure: 2,000 starting chips, blinds 10/20 rising every 25 hands, table ends at one winner or 200 hands, with remaining points split by ICM at the cap; point distribution varies by variant and is announced at build start; empty seats filled with copies of submitted bots that earn no points [1st-hand organiser] — [Official rules](https://pokerbot.sequoiacap.com/rules.html)
- Prizes: top 5 teams per regional get $5,000 and advance, up to five wildcards; finals $100k/$50k/$25k; rules page lists no side prizes [1st-hand organiser] — [Official rules](https://pokerbot.sequoiacap.com/rules.html)
- Schedule: Menlo Park 6 Nov, Cambridge 9 Nov, Pittsburgh 12 Nov, San Francisco final 15 Nov 2026; starter kit has agent template, local simulator, ICM calculator [2nd-hand press, consistent with rules] — [Zeniteq](https://www.zeniteq.com/sequoia-and-openai-open-a-100k-pokerbot-tournament-6aycef)
- Bay Area variant: three hole cards, discard one face down and expose one after the flop; mystery prizes "Empty Bluffer, the Shover, and Calling Station" [1st-hand participant] — [nnicholas-c/poker_sequoia](https://github.com/nnicholas-c/poker_sequoia)
- Boston: a team reports being "1 of 231 teams from 6000+ global applicants" at Harvard; variant was eight-player NLHE with a five-card flop auction; payouts in their evaluation 50/30/20 for 1st/2nd/3rd [1st-hand participant] — [AlexPha45/No-Limit-Pokerbots](https://github.com/AlexPha45/No-Limit-Pokerbots); Sequoia reportedly cited 270 teams / 330+ students / 30 universities for Boston and ~150 teams for the first regional [2nd-hand search summary; conflicts with the 231 figure] — [Sequoia on X](https://x.com/sequoia)
- Boston team's result over one observed round (1,021 tables, 144,206 hands): 1st 2.15%, 2nd 14.50%, 3rd 13.32%, no payout 70.03%; mean 8.09 points/table (par is 12.5 with 100 points over 8 seats); median table length 142 hands [1st-hand] — [AlexPha45/No-Limit-Pokerbots](https://github.com/AlexPha45/No-Limit-Pokerbots); par figure from [nnicholas-c/poker_sequoia](https://github.com/nnicholas-c/poker_sequoia)
- That team's eight versions moved from conservative lookup/ICM, to aggressive thresholds, to bug-fix, to auction re-budgeting, to wider opens and button steals, ending with a "HAIL_MARY" version adding postflop equity estimation, c-betting and chip-EV call checks [1st-hand] — [AlexPha45/No-Limit-Pokerbots](https://github.com/AlexPha45/No-Limit-Pokerbots)
- Another payout structure appears in a practice repo (10/7/5/3/2/1/0/0), showing points can be flatter than 50/30/20 depending on variant [1st-hand, practice] — [Markus112105/pokerbot](https://github.com/Markus112105/pokerbot)
- Sequoia's public messaging: "You don't need to be a poker pro... The starter kit handles the rules and the ICM math" [1st-hand organiser, via search result title] — [Sequoia on X](https://x.com/sequoia/status/2117313159342268468)

### Inferences
- A below-par score (8.09 vs 12.5) with only 2.15% first places but 14.5% seconds suggests a survival-oriented bot that reaches the money yet lacks chips to win; with a top-heavy 50/30/20 payout, chip accumulation (steals, value betting) matters, not just survival. Under a flatter payout the opposite holds, so the announced point table should drive the tight/aggressive setting.
- The 1x-6x weighting means 71% of the final score (15/21) comes from T4-T6: shipping a safe bot early and improving it with hand-history evidence is worth more than a perfect T1 bot.
- The mystery-prize names (bluffer, shover, calling station) imply organisers compute per-bot behavioural stats; a "Kingmaker" prize would be consistent with this, but nothing public confirms it.

### Gaps
- No public "Kingmaker" prize write-up (LinkedIn or elsewhere) was found; LinkedIn and X content was not directly retrievable (X returned HTTP 402), so posts may exist behind login.
- No regional winner identities or winning-strategy write-ups found. twinbrian/pokerbots (possibly relevant) returned 404.
- The `prep/` exploit notes and `arena/LEAGUE.md` in nnicholas-c/poker_sequoia, and `performance/evaluation-summary.md` in AlexPha45's repo, were not opened and may contain field-tendency detail.
- Whether hand histories of opponents are given to teams after each round is not stated in the official rules page (it only says logs are retained for disputes/analysis); the starter kit does include a hand-history reader per nnicholas-c's repo.

## 6. How teams evaluate candidate bots quickly and reliably

### Takeaway
Practitioners use same-seed paired (duplicate-style) table runs against a zoo of baseline bots, adopt a change only if it beats the incumbent by about 2 standard errors, and keep a frozen-version internal league; the research literature offers AIVAT (85% lower standard deviation, 44x fewer hands) but it requires known strategies and value estimates and is not practical to build in an evening.

### Cited Findings
- AIVAT (Burch et al., AAAI 2018) cut the standard deviation of a hold'em man-machine match by 85%, needing 44x fewer games for the same statistical conclusion; it corrects for chance events and for the actions of players with known strategy [1st-hand paper] — [AAAI](https://ojs.aaai.org/index.php/AAAI/article/view/11481)
- Duplicate matches (replaying the same cards with seats swapped) were used in man-vs-machine events, but the number of deals needed for one sample grows factorially with the number of agents [1st-hand paper, via summary] — [AAMAS13 baseline (U Alberta)](https://www.cs.ualberta.ca/~games/poker/publications/AAMAS13-baseline.pdf)
- A 2026 preprint claims GTO Wizard's AIVAT implementation gives ~30x variance reduction over raw duplicate outcomes [unverified, 2nd-hand] — [arXiv 2605.30094](https://arxiv.org/pdf/2605.30094)
- Paired same-seed testing in practice: 1,000-table paired runs, change adopted only if improvement exceeds ~2 standard errors; one change was rejected by this rule; every run's seed recorded [1st-hand] — [Markus112105/pokerbot](https://github.com/Markus112105/pokerbot)
- Sample-size rule of thumb for this format: standard error is roughly 20/sqrt(iterations) points per table; 100-500 tables ranks clearly different bots; `eval_bot.py`/`sim.abtest` compare bots in the same seats on the same deals; "one change at a time", and "no change" is a normal A/B outcome [1st-hand] — [aniketxdey/pokerbots](https://github.com/aniketxdey/pokerbots)
- Compute cost: one 8-bot table takes about 0.3-0.6 s CPU under hard 1 ms mode [1st-hand] — [aniketxdey/pokerbots](https://github.com/aniketxdey/pokerbots)
- Internal league at the Bay Area regional: auto-discovers `bots/*/agent.py`, blocks known tactical failures, freezes source by hash, plays balanced eight-seat pairings (e.g. 4 copies of A vs 4 of B over 400 tables with seat rotation), reports points with confidence intervals and median bust hand; a separate upload smoke test runs heads-up vs `check_or_fold` with 1 ms and zero time bank for 300 tables; `--focus` re-tests only the changed version [1st-hand] — [nnicholas-c/poker_sequoia](https://github.com/nnicholas-c/poker_sequoia)
- Opponent zoo: 42 ported open-source bots plus Elo (K=32), percentile finish and normalised score with 95% CI tracked per version [1st-hand] — [aniketxdey/pokerbots](https://github.com/aniketxdey/pokerbots); six scripted baselines (always-call, random, loose-aggressive, always-raise, naive push/fold, tight-passive) each tested as 7 copies vs hero over 1,000 tables [1st-hand] — [Markus112105/pokerbot](https://github.com/Markus112105/pokerbot)
- Constant tuning by simulation sweep: GTO Wizard chose its 1.8 bid multiplier by running bots with multipliers 0.5-2.5 against each other [1st-hand] — [gtowizard-ai/mitpoker-2024](https://github.com/gtowizard-ai/mitpoker-2024)
- Correctness tests used alongside strength tests: chip conservation after every hand, payout sums, ICM vs exhaustive enumeration, evaluator cross-check (47 tests, ~2 s) [1st-hand] — [Markus112105/pokerbot](https://github.com/Markus112105/pokerbot)

### Inferences
- With SE of about 20/sqrt(N), detecting a 1-point/table improvement at 2 SE needs roughly 1,600 unpaired tables (about 8-16 CPU-minutes at 0.3-0.6 s/table); pairing seeds and seats reduces this substantially, which is what makes A/B testing feasible inside a 20-minute round gap.
- The most useful zoo for this event is last round's field reconstructed from hand histories (frequencies fitted to a parameterised baseline), since self-written baselines are acknowledged as weak evidence.
- A practical ship rule seen across repos: (1) pass legality/timing smoke test, (2) beat the incumbent in paired 4v4 seats by about 2 SE, otherwise keep the incumbent.

### Gaps
- No first-hand account of anyone using AIVAT/DIVAT/MIVAT or all-in equity adjustment inside a student competition was found; DIVAT/MIVAT papers were not retrieved.
- No published numbers on how well local-simulator rankings predicted live regional scores.

# SNG tournament theory for a bot: ICM, push/fold Nash charts, short-stack multi-player play

Source-quality note for the writer: primary/solid sources here are Wikipedia (ICM), HoldemResources.net (HU Nash chart, the site of the HRC author), the Ganzfried & Sandholm AAMAS 2008 paper, ICMIZER's own blog (FGS), and PokerStrategy.com's SNG lessons. DeucesCracked blog posts are low-authority (no method stated, internally inconsistent) and are marked as such. All published charts assume standard no-limit hold'em (52-card deck, 2 hole cards, standard hand ranks, SB/BB, usually 9-10 handed); any rule variant (different deck, hole-card count, ante structure, forced bets) invalidates the specific hand ranges, though the ICM maths and the method carry over unchanged.

## 1. What is ICM (Malmuth-Harville), how is it computed, how expensive for 8 players, approximations, weaknesses, alternatives (FGS)

### Takeaway
ICM converts chip stacks into expected payout: P(1st) = chip share, then recursively remove the winner and repeat for lower places. With only 3 paid places it is a closed-form triple sum (trivially cheap for 8 players); its known flaws are that it ignores blinds, position and skill, which FGS partially fixes at much higher compute cost.

### Cited Findings
- ICM "approximates a player's overall equity in an incomplete tournament"; first developed by Harville (1973, horse racing), independently rediscovered for poker by Malmuth (1987). — [Wikipedia: Independent Chip Model](https://en.wikipedia.org/wiki/Independent_Chip_Model)
- Formula: with x_i = chip fraction, P(i 1st) = x_i; P(i 2nd | k 1st) = x_i / (1 − x_k); in general P(i takes place j | earlier places taken by m_1..m_{j−1}) = x_i / (1 − Σ x_m). Equity = payout-weighted sum over finishing orders. — [Wikipedia: Independent Chip Model](https://en.wikipedia.org/wiki/Independent_Chip_Model)
- Explicit 3-payout form as printed in the academic literature: U_i = P1·(s_i/S) + P2·Σ_{j≠i} (s_j/S)·(s_i/(S−s_j)) + P3·Σ_{j≠i} Σ_{k≠i,j} (s_j/S)·(s_k/(S−s_j))·(s_i/(S−s_j−s_k)). The paper says "all of the popular tournament software tools" use ICM. — [Ganzfried & Sandholm, AAMAS 2008](https://aamas.csc.liv.ac.uk/Proceedings/aamas08/proceedings/pdf/paper/AAMAS08_0313.pdf)
- Worked example (Wikipedia): chip shares 50/30/20, payouts 70/30/0 give equities of about 45 / 32 / 22 (i.e. the chip leader's chips are worth about 90% of face, the shorter stacks about 110%). (I re-derived: 45.18 / 32.25 / 22.57, sums to 100.) — [Wikipedia: Independent Chip Model](https://en.wikipedia.org/wiki/Independent_Chip_Model)
- Classic illustration of chips != money: stacks 5000 / 4900 / 100, payouts 50/30/20, big stack jams. The 4900 stack facing a guaranteed coin-flip has EV about $40 by folding vs $35 by calling, so folding a 50/50 gains $5 of a $100 pool. — [Ganzfried & Sandholm, AAMAS 2008](https://aamas.csc.liv.ac.uk/Proceedings/aamas08/proceedings/pdf/paper/AAMAS08_0313.pdf)
- Cost: full enumeration covers n! finishing orders and "becomes computationally intractable as the number of players increases"; Monte Carlo or numerical integration are suggested for large fields. — [Wikipedia: Independent Chip Model](https://en.wikipedia.org/wiki/Independent_Chip_Model)
- An open C++ library (with Boost Python bindings) computes ICM exactly or by Monte-Carlo for larger fields. — [PittsCraft/mtt-icm](https://github.com/PittsCraft/mtt-icm)
- Weakness, skill: ICM assumes "all players have equal skill, so current stack sizes entirely determine the probability distribution." — [Wikipedia: Independent Chip Model](https://en.wikipedia.org/wiki/Independent_Chip_Model)
- Weakness, accuracy vs. random-walk (gambler's ruin) model: with 3+ players ICM gives "misleading probabilities, but adequately approximate[s] the expected payout" (Diaconis & Ethier). In 3-player comparison tables the largest absolute ICM-vs-exact placement probability gap was 0.0360 with a 1.42% relative equity difference. ICM and gambler's ruin coincide only for 2 players. — [Wikipedia: Independent Chip Model](https://en.wikipedia.org/wiki/Independent_Chip_Model); see also [Diaconis & Ethier, arXiv 2011.07610](https://arxiv.org/pdf/2011.07610)
- Weakness, blinds/position (per ICMIZER): ICM ignores (a) the sizes of BB/SB/ante, (b) each player's position relative to the blinds, (c) that the blinds move round the table. — [ICMIZER: How FGS works](https://icmizer.com/en/blog/how-fgs-future-game-simulation-calculator-works)
- FGS (Future Game Simulation): keeps ICM's outcome tree, but values each outcome by rotating seats to next hand, solving Nash ranges for that next hand (including posting blinds) and using the post-hand expected value ("EV Flow") as the outcome's equity. Depth n recurses: "for FGS depth 2, a FGS depth 1 calculation is done for every end node". — [ICMIZER: How FGS works](https://icmizer.com/en/blog/how-fgs-future-game-simulation-calculator-works); [PokerStrategy forum, HRC support thread](https://www.pokerstrategy.com/forum/poker-tools-1361/official-support-thread-holdemresources-calculator-213128/paged/24/)
- FGS effect size (ICMIZER example, UTG with 2 blinds behind): under ICM the SB pushes about 39% and UTG only about 6%; under FGS the SB pushes about 12% and UTG about 45% - the ranges "effectively swapped". FGS also gives much wider button shoves because being in the BB next hand has lower value. — [ICMIZER: How FGS works](https://icmizer.com/en/blog/how-fgs-future-game-simulation-calculator-works)
- FGS is much more expensive than ICM (a Nash solve per outcome). — [ICMIZER: How FGS works](https://icmizer.com/en/blog/how-fgs-future-game-simulation-calculator-works)
- Other alternative equity models named in tooling/literature: Weitzman model (offered in HRC alongside ICM and FGS), Ben Roberts model (ICMIZER), Dependent Chip Model (2021 arXiv). — [PokerStrategy: HRC tool page](https://www.pokerstrategy.com/poker-software-tools/holdem-resources-calculator/); [ICMIZER blog](https://www.icmizer.com/en/blog/new-icm-model-in-icm-calculator/); [arXiv 2102.07738](https://arxiv.org/pdf/2102.07738)

### Inferences
- Cost for this format (my arithmetic, not sourced): with 3 paid places and 8 players, all 8 equities need at most 8·7·6 = 336 ordered (1st,2nd,3rd) triples, each a few multiplies/divides - microseconds in compiled code, tens of microseconds in vectorised Python. Fits a 1 ms budget even if called several times per decision (fold / win / lose outcomes). If a table pays all 8 places, 8! = 40,320 orders is still feasible offline, and a subset DP (probability that a given set of players occupies the top k places; 2^8 = 256 subsets) makes it cheap at runtime.
- Precomputation trick: ICM is scale-invariant in chips (depends only on chip fractions), so stacks can be normalised and bucketed. A push/fold decision only needs 3 ICM evaluations (fold, call-and-win, call-and-lose), so direct computation is likely simpler and safer than a lookup table.
- Because payouts "may vary per table", compute ICM from the actual payout vector at runtime rather than baking 50/30/20 into tables.
- The 250-hand cap scored by ICM means ICM is literally the terminal utility in this format, which makes ICM a better-justified model here than in real SNGs (the "ignores future play" criticism weakens as the cap approaches). Near the cap, blind/position effects (the FGS critique) matter less than exact ICM value.
- A cheap FGS-like correction without solving: subtract the blinds the player must post in the next orbit from their stack before the ICM call. This is my heuristic, not a sourced method.

### Gaps
- No timing benchmarks for 8-player ICM were found in sources; the cost estimate above is my own arithmetic.
- I could not extract the results section of Ganzfried & Sandholm (how far the true 3-player equilibrium values deviate from ICM); the text I extracted was truncated before it.
- Details of the Weitzman, Roberts and Dependent Chip models were not retrieved.

## 2. Nash push/fold charts: heads-up and multi-player with ICM; stack depths where push/fold is near-optimal; concrete ranges

### Takeaway
Heads-up jam/fold is provably near-optimal at short stacks (loses at most about 1.4% of tournament equity at 600-BB/8000-chip depth, about 13 BB total) and is conventionally used up to about 10 BB effective, never above 20 BB. Free heads-up Nash charts give a per-hand "max stack in BB" threshold that maps directly to a 169-entry lookup table; multi-player ICM ranges must be solved per stack/payout configuration and are far tighter for callers on the bubble.

### Cited Findings
- Near-optimality proof (Miltersen & Sorensen result as restated): heads-up with SB 300 / BB 600 and 8000 total chips, restricting one player to jam/fold costs little: V1 + V2 >= 0.986 for any stack split (winner payoff 1), i.e. a jam/fold player gives up at most about 1.4% of equity. — [Ganzfried & Sandholm, AAMAS 2008](https://aamas.csc.liv.ac.uk/Proceedings/aamas08/proceedings/pdf/paper/AAMAS08_0313.pdf)
- Why jam beats small raises when short: with 1000 chips at 100/200, a min-raise to 400 that gets re-jammed leaves a call of 600 into 1700, needing only 26.1% equity, so the raiser is committed anyway; jamming also wins the blinds more often. — [Ganzfried & Sandholm, AAMAS 2008](https://aamas.csc.liv.ac.uk/Proceedings/aamas08/proceedings/pdf/paper/AAMAS08_0313.pdf)
- HoldemResources guidance: "Playing push-or-fold is typically only recommended up to around 10bb"; "Using push-or-fold for >20bb is almost certainly a bad idea." — [HoldemResources HU Nash charts](https://www.holdemresources.net/hune)
- Chart definition: SB may only jam or fold; BB may call or fold; effective stack = the smaller stack before posting blinds; each cell = the highest effective stack (BB) at which the hand is a push/call. Mixed strategies and small gaps are simplified away. Unsimplified strategies for 1-200 BB in 0.05 BB steps are downloadable from the site; a 10%-ante chart also exists. — [HoldemResources HU Nash charts](https://www.holdemresources.net/hune)
- HU Nash thresholds, no ante (max effective stack in BB; "20+" = at all depths to 20). CAVEAT: read from flattened page text by an automated extractor - verify against the live chart or the downloadable data before use. — [HoldemResources HU Nash charts](https://www.holdemresources.net/hune)

| Hand | SB push up to | BB call up to |
|---|---|---|
| 33+ | 20+ | 20+ |
| 22 | 20+ | 15.0 |
| All suited aces, A5o+ | 20+ | 20+ |
| A4o / A3o / A2o | 20+ | 18.3 / 16.6 / 15.8 |
| K9s | 20+ | 20+ |
| K9o | 20+ | 17.1 |
| K3s / K2s | 19.9 / 19.3 | 11.4 / 10.7 |
| K2o | 11.6 | 8.1 |
| Q9s / Q9o | 20+ / 20+ | 16.1 / 11.7 |
| Q4s / Q3s / Q2s | 16.3 / 13.5 / 12.7 | 8.4 / 7.8 / 7.2 |
| Q2o | 7.0 | 5.6 |
| J9s / J9o | 20+ / 20+ | 13.4 / 9.5 |
| J6s / J2s | 18.6 / 8.5 | 7.0 / 5.6 |
| J2o | 4.6 | 4.2 |
| T9s / T9o | 20+ / 20+ | 11.5 / 8.4 |
| T5s / T2s | 11.9 / 6.5 | 5.2 / 4.5 |
| 98s | 20+ | 8.2 |
| 87s / 76s / 65s / 54s | 20+ each | 4.7 / 5.4 / 4.9 / 4.6 |
| 64s | 16.3 | 4.3 |
| 74s / 73s / 72s | 13.9 / 2.5 / 2.1 | 4.1 / 3.6 / 3.3 |
| 42s / 32s | 1.8 / 1.7 | 3.4 / 3.3 |
| 72o / 42o / 32o | 1.6 / 1.4 / 1.4 | 2.6 / 2.7 / 2.6 |

- Non-monotonic "gap" hands (pusher): 63s pushes at 5.1-7.1 BB and below 2.3 BB; 53s at 3.8-12.9 BB and below 2.4 BB; 43s at 4.9-10.0 BB and below 2.2 BB. So a single threshold per hand is not exactly right for a few suited connectors. — [HoldemResources HU Nash charts](https://www.holdemresources.net/hune)
- HU Nash range width vs. effective stack (no ante; push% / call%): 2 BB 94.6/96.4; 3 BB 84.6/96.4; 4 BB 78.3/82.2; 5 BB 74.1/68.6; 6 BB 70.1/59.6; 7 BB 66.2/50.8; 8 BB 62.6/48.4; 9 BB 58.7/42.7; 10 BB 56.6/38.5; 12 BB 51.4/33.0; 15 BB 45.7/28.4; 20 BB 40.9/21.7. With a 10%-of-BB ante: 10 BB 60.8/43.0; 15 BB 49.0/30.6; 20 BB 44.5/23.8. Computed with the HoldemResources calculator; other tools differ by about 0.5%. — [PokerStrategy: Nash Ranges for Push-or-Fold](https://www.pokerstrategy.com/strategy/sit-and-go/1779/)
- HU Nash ranges depend only on effective stack, not on the bigger stack's size (HU ICM = chip EV). — [PokerStrategy: Nash Ranges for Push-or-Fold](https://www.pokerstrategy.com/strategy/sit-and-go/1779/)
- Multi-player ICM examples (same lesson; position labels in the source were garbled in extraction, so treat mapping as approximate): 3-handed off the bubble at 200/400 with BU 3200, SB/BB 5000, push ranges in the 20-35% region and calls 10-32%; add a 1800-chip CO to create a bubble and ranges shift to roughly BU push 25%, SB push 7%, BB calls as tight as 1.4-3.2%, with one spot becoming a 100% (any-two) push. — [PokerStrategy: Nash Ranges for Push-or-Fold](https://www.pokerstrategy.com/strategy/sit-and-go/1779/)
- Multi-player chip-EV shove ranges, 9-handed, no ante, versus Nash callers (LOW-AUTHORITY blog, no solver cited, and its headline percentages conflict with its own lists - use as a sanity check only):
  - 10 BB: UTG/UTG+1 88+, ATo+, KJs+ (~7%); MP/HJ 66+, A8o+, A5s-A2s, KTo+, QJs (~14%); CO 44+, A2o+, K9o+, Q9o+, J9o+, T9s (~25%); BU 22+, A2o+, K6o+, Q9o+, J9o+, T8s+, 98s (~40%); SB 22+, A2o+, K7o+, Q9o+, J9o+, T8s+, 87s (~45%).
  - 15 BB: UTG ~5% (99+, AJs+, AQo+, KQs); MP/HJ ~9%; CO ~16%; BU ~28% (33+, A2s+, A6o+, K7s+, K9o+, Q9s+, JTs); SB ~38%.
  — [DeucesCracked: Push or Fold 2026](https://www.deucescracked.com/blog/push-or-fold-master-short-stack-tournament-poker-2026)
- Same blog's thresholds: push/fold "becomes relevant around 15bb", fully active under 12 BB, and below 8 BB nearly every hand is push-or-fold; a 1 BB big-blind ante widens shoves by 20-30% (button at 10 BB from ~40% to ~55%). — [DeucesCracked: Push or Fold 2026](https://www.deucescracked.com/blog/push-or-fold-master-short-stack-tournament-poker-2026)
- Ante effect from a second source: a 12 BB cutoff shoves about 22% with no ante vs about 33% with a 12.5% ante. — [Pokerskill push/fold charts](https://www.pokerskill.com/charts/push-fold/)
- Multi-player equilibrium computation: Ganzfried & Sandholm solve 3-player jam/fold SNG endgames (13,500 chips, SB 300 / BB 600, 50/30/20 payouts, stacks in multiples of 300 giving 946 states) with fictitious play per state inside an outer value-iteration loop, initialised from ICM. Strategy spaces: 169 info sets for the button, 2x169 for SB, 3x169 for BB. Fictitious play is not guaranteed to converge with 3 players, but if it converges the result is a Nash equilibrium. — [Ganzfried & Sandholm, AAMAS 2008](https://aamas.csc.liv.ac.uk/Proceedings/aamas08/proceedings/pdf/paper/AAMAS08_0313.pdf)
- The same paper notes there is no general strength-ranking of hands valid across stack vectors with 3+ players, i.e. ranges are not simply "top X%" of one fixed ordering. — [Ganzfried & Sandholm, AAMAS 2008](https://aamas.csc.liv.ac.uk/Proceedings/aamas08/proceedings/pdf/paper/AAMAS08_0313.pdf)
- Commercial solver authors note that an exact multi-way equilibrium often does not exist/cannot be found and tools return an approximation. — [ICMIZER: Nash calculator blog](https://icmizer.com/en/blog/nash-calculator-and-nash-equilibrium-strategy-in-poker)

### Inferences
- Bot table design: store, per (position, players-left) a 169-entry array of "max shove stack in BB" and, per (caller position, shover position), a 169-entry "max call stack in BB"; decision = one array lookup plus a compare. The HU chart above is exactly this format. Handle the 63s/53s/43s gaps with a second interval or ignore them (tiny EV).
- Rule of thumb consistent across sources: pure push/fold at <= 10 BB effective; mixed zone 10-15 BB (shove-or-fold is acceptable for a simple bot, especially from late position/SB); above ~15-20 BB open-jamming is too costly and a small-raise/fold strategy is needed.
- Multi-way ranges 8-handed: the 9-handed list can be used by dropping one early seat (8-handed UTG is roughly 9-handed UTG+1). Fewer players behind means wider shoves; the HU SB numbers (56.6% at 10 BB) are the upper bound for the SB when only the BB remains.
- A answer to "button, 10 BB, 8-handed": roughly the top 30-40% of hands in chip-EV terms with no ante (any pair, any ace, K6o+/most suited kings, Q9o+, J9o+, suited connectors down to 98s) - but this rests on one low-authority source and should be regenerated with a solver.

### Gaps
- I did not obtain a verified solver-generated multi-player (8- or 9-handed) Nash chart with ICM; all multi-player hand lists above are from a low-authority blog. The earlier search snippet for the same blog gave "about 28%" for a 10 BB button (which the page itself lists for 15 BB), and an unvetted calculator page gave 42.5% - so the 10 BB button figure is uncertain within roughly 28-43%.
- The full HU chart (all 169 hands) was only partially extracted; the downloadable raw data on holdemresources.net was not fetched.
- Miltersen & Sorensen's original paper was not read directly (cited via Ganzfried & Sandholm).
- Sklansky-Chubukov numbers (the stack below which a hand can profitably jam face-up from the SB) were not retrieved; they are a more conservative, exploit-proof alternative to the Nash chart.
- None of these ranges are validated for non-standard rules.

## 3. Bubble factor / risk premium: how much tighter to call near the bubble; top-heavy vs flat payouts

### Takeaway
Bubble factor = ($EV lost if you lose the all-in) / ($EV gained if you win it); break-even calling equity rises from the chip-EV figure to BF/(1+BF), and the "risk premium" is that extra equity. In SNGs risk premiums of roughly 5-25 percentage points are typical on the bubble, largest when a big stack faces another big stack that covers it, smallest against short stacks.

### Cited Findings
- Bubble factor typically lies between 1.0 and 3.0. — [PokerStrategy glossary: bubble factor](https://www.pokerstrategy.com/nl/glossary/bubble-factor_2045/)
- Published SNG risk-premium table (bubble-style 5-player spot; row = player risking chips, column = opponent): — [PokerStrategy SNG lesson](https://www.pokerstrategy.com/strategy/sit-and-go/2354/1/)

| Risk premium of row vs column | EP | CO | BU | SB | BB |
|---|---|---|---|---|---|
| EP (2000 chips) | - | 6.8% | 10.0% | 11.6% | 12.8% |
| CO (3000) | 5.4% | - | 14.4% | 16.3% | 17.9% |
| BU (5000) | 4.7% | 8.0% | - | 21.2% | 23.1% |
| SB (7000) | 3.8% | 6.2% | 12.9% | - | 25.9% |
| BB (10000) | 2.9% | 4.6% | 8.7% | 14.6% | - |

- Reading the table: risk premium is small against stacks you cover by a lot (2.9-5.4% vs the 2000 stack) and peaks when a large stack faces an even larger one (SB 7000 vs BB 10000: 25.9%). The short stack's own premium is modest (6.8-12.8%). — [PokerStrategy SNG lesson](https://www.pokerstrategy.com/strategy/sit-and-go/2354/1/)
- Extreme bubble example: a caller whose chance of cashing is 85% after folding and about 99% after doubling needs about 86% showdown equity to call. "Medium and large stacks should almost never call." — [PokerStrategy SNG lesson](https://www.pokerstrategy.com/strategy/sit-and-go/2354/1/)
- Risk premium "largely depends on the payout structure." — [PokerStrategy SNG lesson (via search summary)](https://www.pokerstrategy.com/strategy/sit-and-go/2380/1/)
- Bad calls hurt the caller AND the shover; the uninvolved players gain equity. So a shover must account for opponents' real (not ideal) calling ranges. — [PokerStrategy SNG lesson](https://www.pokerstrategy.com/strategy/sit-and-go/2354/1/)
- Re-shoving range should often be wider than open-shoving range (same risk, more dead money). — [PokerStrategy SNG lesson](https://www.pokerstrategy.com/strategy/sit-and-go/2354/1/)
- Single-table SNG payouts concentrate money in few places, so bubble ICM pressure is more severe than in large-field MTTs. — [DeucesCracked bubble guide](https://www.deucescracked.com/blog/poker-bubble-strategy-tournament-guide) (low-authority)
- Rule-of-thumb magnitudes (low-authority): tighten calling ranges about 30% on the bubble; versus a 40% button shove call from the BB with the top 24-28%. — [DeucesCracked: Push or Fold 2026](https://www.deucescracked.com/blog/push-or-fold-master-short-stack-tournament-poker-2026)
- Nash example showing the size of the bubble effect: adding a fourth short stack to a 3-handed spot dropped BB call ranges from about 10-32% to about 1.4-3.2%. — [PokerStrategy: Nash Ranges for Push-or-Fold](https://www.pokerstrategy.com/strategy/sit-and-go/1779/)

### Inferences
- Closed-form for the bot (standard definition; I found it stated only on an unvetted calculator page, but it follows directly from EV algebra): BF = (ICM_fold − ICM_lose) / (ICM_win − ICM_fold); required equity = BF / (1 + BF); risk premium = required equity − chip-EV required equity. BF = 2 means 66.7% needed instead of 50%. Three ICM evaluations give an exact answer at runtime, so no bubble-factor table is needed.
- Then: call iff equity(hand vs. opponent's assumed shove range) > required equity. Hand-vs-range equity must be precomputed (169 hands x a ladder of "top X%" ranges, about 169x20 floats).
- Payout shape: winner-take-all gives BF = 1 everywhere (ICM = chip EV); flatter payouts (e.g. 50/30/20, or more places paid) raise BF, most just before the money. Heads-up BF = 1 for any payout. With "payouts may vary per table", the bot should compute BF from the actual payout vector.
- In this format, the first 5 eliminations (8 to 3 players) pay nothing under 50/30/20, so ICM pressure peaks at 4 players left, is moderate at 5-6, and is mild 8-handed. After the bubble (3 left) pressure drops but does not vanish (30 vs 20 jump); HU it is zero.
- The hand cap adds a twist: if the cap is close and players are scored by ICM, survival with a stack has direct value even outside the top 3, so risk premiums near the cap behave like a satellite/flat structure for whoever would be "in the money" by ICM share.

### Gaps
- "Kill Everyone"'s bubble-factor tables (the original source of the term) could not be retrieved online; no primary citation for the BF formula was found.
- The stack/payout context of the PokerStrategy risk-premium table (exact payouts, players left) was not stated in the extracted text; 50/30/20 is assumed but unverified.
- No sourced numeric comparison of risk premiums across payout structures (e.g. 65/35 vs 50/30/20 vs flat) was found.

## 4. How fast does a 2,000-chip, 20-hand-level structure reach push/fold depth; early-stage vs late-stage advice

### Takeaway
Standard SNG doctrine is tight early (chips won are worth less than chips lost under ICM, and blinds are tiny relative to stacks) and aggressive open-shoving late once stacks fall to roughly 10-15 BB. No source describes this exact structure; when push/fold begins depends on the event's blind schedule, which must be read from the rules.

### Cited Findings
- "Common strategy when blinds become sufficiently high relative to stack sizes is to either go all-in or fold preflop." Typical SNG parameters cited: blinds rise every five or ten minutes, 50/30/20 payouts; typical 3-handed endgame of a 9-player 1500-chip SNG is 13,500 chips at SB 300 / BB 600 (average stack 7.5 BB). — [Ganzfried & Sandholm, AAMAS 2008](https://aamas.csc.liv.ac.uk/Proceedings/aamas08/proceedings/pdf/paper/AAMAS08_0313.pdf)
- ICM basis for early tightness: the chip leader's chips are worth less than face value and short stacks' more (50/30/20 chip example: about 90% vs 110%), so doubling up less than doubles equity. — [Wikipedia: Independent Chip Model](https://en.wikipedia.org/wiki/Independent_Chip_Model)
- Push/fold "becomes relevant around 15bb", is fully active under 12 BB; under 8 BB nearly everything is push-or-fold; at 12 BB "a min-raise almost never beats a shove". — [DeucesCracked: Push or Fold 2026](https://www.deucescracked.com/blog/push-or-fold-master-short-stack-tournament-poker-2026) (low-authority); consistent with HoldemResources' "up to around 10bb" — [HoldemResources](https://www.holdemresources.net/hune)
- Against unknown opponents: push about Nash, call tighter than Nash until the opponent is shown to shove at least Nash-wide. — [PokerStrategy: Nash Ranges for Push-or-Fold](https://www.pokerstrategy.com/strategy/sit-and-go/1779/)
- FGS-based correction to pure ICM tightness: when blinds are large relative to stacks, about-to-be-blinded players should shove much wider than ICM says (UTG 6% under ICM vs 45% under FGS in ICMIZER's example). — [ICMIZER: How FGS works](https://icmizer.com/en/blog/how-fgs-future-game-simulation-calculator-works)

### Inferences
- Arithmetic for this format (mine): 8 x 2000 = 16,000 chips in play. Starting stack is 10 BB when BB = 200, 15 BB when BB = 133, 20 BB when BB = 100. With 250 hands and 20-hand levels there are at most 13 levels (12.5). If blinds start at e.g. 10/20 (100 BB) and rise about 1.5x per level, BB reaches 200 at about level 7 (hand ~120-140); if they double every level, at level 4-5 (hand ~70-90). The real schedule must be plugged in; this is illustrative only.
- As players bust, average stack = 16,000 / players-left; at 4 left the average is 4,000, so push/fold depth (<= 10 BB average) arrives when BB >= 400. The bot should key on effective stack in BB each hand, not on level number.
- Each orbit costs 1.5 BB (no ante) per 8 hands 8-handed, i.e. about 3.75 BB per 20-hand level at constant blinds - blinding off is slow early, fast late. Fold-heavy early play costs little; e.g. at 10/20 a full level of folding costs about 75 chips (3.75% of stack).
- Because the cap forces ICM scoring at hand 250, a bot ahead in chips near the cap should avoid marginal all-ins (it is effectively "in the money" by ICM), while a bot behind must gamble before the cap; time-to-cap is an extra input real SNG advice does not cover.
- Early game with deep stacks cannot be handled by push/fold tables; a simple tight open-raise/fold rule set with premium-only stack-offs is the standard recommendation and fits a 1 ms budget.

### Gaps
- The event's actual blind schedule (starting blinds, multipliers, antes) is unknown to me; no source covers a 2,000-chip/20-hand-level/250-hand-cap format.
- I did not retrieve Moshman's "Sit 'n Go Strategy" or Sklansky's tournament-book early-stage guidance directly; the "tight early, aggressive late" doctrine is supported here only by ICM logic and the secondary sources above.
- No sourced turbo/hyper-turbo level-by-level structure sheet was fetched for comparison.

## 5. Exploiting opponents who call too tight or too loose; how shoving ranges shift

### Takeaway
Versus over-folders, shove wider than Nash (up to any two cards); versus over-callers, drop the weakest shoves and keep value hands. The adjustment is asymmetric under ICM: loose calls hurt the shover too, so err toward tighter shoves when unsure, and extend ranges less on the bubble.

### Cited Findings
- Explicit adjustment rules: villain calls too loosely -> remove the weakest Nash-range shoves; calls too tightly -> add weaker hands beyond Nash; villain shoves too tightly -> fold the weakest Nash calls; shoves too loosely -> add calls beyond Nash. On the bubble, "restrict your ranges more and extend them less". — [PokerStrategy: Nash Ranges for Push-or-Fold](https://www.pokerstrategy.com/strategy/sit-and-go/1779/)
- Quantified example: if the BB calls about 40% of hands, the SB should push only its top ~20% (vs a much wider Nash shove). — [PokerStrategy SNG lesson](https://www.pokerstrategy.com/strategy/sit-and-go/2354/1/)
- "The more willing opponents are to call all-ins, the tighter you should play"; many players cannot fold the top of their range, so estimate real calling ranges before shoving. — [PokerStrategy SNG lesson](https://www.pokerstrategy.com/strategy/sit-and-go/2354/1/)
- In an ICM Nash bubble spot, a covering stack's correct shove can be 100% of hands when callers' correct calling range is only a few percent. — [PokerStrategy: Nash Ranges for Push-or-Fold](https://www.pokerstrategy.com/strategy/sit-and-go/1779/)
- Low-authority heuristics: shove about 20% wider against tight disciplined regulars; tighten sharply and shove for value only against calling stations; shove wider at a player who "wants to ladder"; push wider at a nit folding ~80%. Calling heuristic: discard the bottom 30-40% of the villain's apparent shove range and call with what beats the rest. — [DeucesCracked: Push or Fold 2026](https://www.deucescracked.com/blog/push-or-fold-master-short-stack-tournament-poker-2026)
- Glossary caveat: chip-EV Nash charts mislead under ICM because a covering chip leader's calling range changes the correct shove. — [Pokerskill glossary: Nash push/fold](https://www.pokerskill.com/poker-glossary/nash-push-fold/)

### Inferences
- Closed-form exploit rule for the bot: shove EV ($) = f·ICM(steal) + (1−f)·[e·ICM(win) + (1−e)·ICM(lose)], where f = product over remaining players of (1 − their observed call frequency) and e = equity vs. the calling range; shove iff this exceeds ICM(fold). With a per-opponent call-frequency counter and a precomputed hand-vs-top-X% equity table, this is a few dozen arithmetic operations - compatible with 1 ms and adapts automatically to tight/loose callers.
- Hand-type shift: against tight callers the marginal extra shoves are any-two (fold equity dominates); against loose callers prefer hands with high showdown equity vs wide ranges (aces, kings, pairs) and drop low suited connectors, which rely on fold equity.
- Opponent bots in a competition are likely to be either very tight (default fold) or naively loose; tracking fold-to-shove per seat over the first levels is cheap and probably the highest-value adaptive statistic.
- Use Nash as the prior and shift proportionally to sample size (e.g. Bayesian blend of observed call rate with Nash call rate) to avoid over-adjusting on few observations.

### Gaps
- No rigorous quantified study of exploitative shove-range shifts (EV gained per % of opponent deviation) was found; figures above are single examples or low-authority heuristics.
- No source addressed exploiting bot opponents specifically.

## 6. Tools, datasets, and open code for charts; what is freely reproducible

### Takeaway
The standard tools (HoldemResources Calculator, ICMIZER, SNG Wizard) are commercial; the only freely available authoritative chart found is HoldemResources' heads-up Nash table (with downloadable raw data). Multi-player ICM push/fold charts are reproducible in code via fictitious play over 169 hand classes with ICM payoffs, but I found no well-known ready-made open Python solver.

### Cited Findings
- HoldemResources Calculator (HRC): Nash approximations for push/fold and raise/reraise play; equity models ICM, Weitzman, FGS; Windows/Mac/Linux; free two-week trial; commercial. — [PokerStrategy: HRC tool page](https://www.pokerstrategy.com/poker-software-tools/holdem-resources-calculator/)
- HoldemResources.net publishes free HU Nash push/fold charts (no-ante and 10% ante) and offers the unsimplified solution for 1-200 BB in 0.05 BB steps as a download; the solution was "independently calculated and published in 2007 as part of a coding experiment." — [HoldemResources HU Nash charts](https://www.holdemresources.net/hune)
- ICMIZER: commercial Nash/ICM/FGS calculator; its author notes the solver returns the closest approximation to a Nash equilibrium. — [ICMIZER: Nash calculator blog](https://icmizer.com/en/blog/nash-calculator-and-nash-equilibrium-strategy-in-poker)
- Published HU Nash push%/call% tables by effective stack 1-20 BB (with and without ante, with full hand lists on the page). — [PokerStrategy: Nash Ranges for Push-or-Fold](https://www.pokerstrategy.com/strategy/sit-and-go/1779/)
- Open code found: PittsCraft/mtt-icm (C++ ICM, exact or Monte-Carlo, Python bindings via Boost); rt500/Heads-Up-Push-or-Fold (GitHub repo, HU push/fold; contents not inspected); girving/poker (exact win-probability calculator in C++/OpenCL plus Python Nash analysis of a simplified hold'em game). — [mtt-icm](https://github.com/PittsCraft/mtt-icm); [Heads-Up-Push-or-Fold](https://www.github.com/rt500/Heads-Up-Push-or-Fold); [girving/poker](https://www.github.com/girving/poker)
- General-purpose game solvers (Nashpy for 2-player games, Gambit) exist but are not poker-specific. — [Nashpy](https://summary.ecosyste.ms/projects/358745); [Gambit docs](https://gambitproject.readthedocs.io/en/stable/algorithms.html)
- Reproducible academic recipe: fictitious play on the extensive form with 169 hand classes per decision point (button 169 info sets, SB 2x169, BB 3x169), ICM-initialised state values, outer value iteration over stack states. — [Ganzfried & Sandholm, AAMAS 2008](https://aamas.csc.liv.ac.uk/Proceedings/aamas08/proceedings/pdf/paper/AAMAS08_0313.pdf)
- A recent paper claims near-exact ICM placement probabilities for thousands of players (Inariba, 2026, cited by Wikipedia) - irrelevant at 8 players but shows exact ICM is cheap at this size. — [Wikipedia: Independent Chip Model](https://en.wikipedia.org/wiki/Independent_Chip_Model)

### Inferences
- Practical reproduction path (offline, no time limit): (1) build the 169x169 preflop all-in equity matrix (enumeration or Monte Carlo with a hand evaluator such as eval7; under a rule variant, regenerate this matrix with the variant's rules - this is the only variant-dependent piece); (2) for each (players-left, position, stack-bucket, payout) spot, run fictitious play where each player's strategy is a 169-bit shove/call mask and payoffs are ICM equities; (3) export per-hand "max stack BB" thresholds. Limiting to one caller per pot (the common simplification) keeps it small; multi-way all-ins need 3-way equities.
- HU is exactly solvable (2-player zero-sum; fictitious play provably converges) and can be validated against the HoldemResources chart - a good unit test for a home-made solver before trusting its multi-player output.
- For the 1 ms runtime: ship the 169x169 (or 169 x range-ladder) equity table, the threshold charts, and a direct ICM function; no solver at runtime.
- Charts generated for standard hold'em should not be reused under variant rules; the solver recipe should be.

### Gaps
- eval7's range utilities (e.g. its HandRange parser and equity functions) were not researched in this pass; no source is cited for them here.
- SNG Wizard documentation was not retrieved (the product appears in searches only as a legacy tool).
- I did not inspect the contents/licence of the GitHub repos listed, and found no maintained open-source Python multi-player ICM push/fold Nash solver; one may exist under names my searches did not hit.
- "Kill Everyone", "Mathematics of Poker", Moshman and Sklansky were not accessed directly; nothing here is cited to them.

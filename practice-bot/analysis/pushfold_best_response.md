# Push/fold best-response tables for all-in play

Standard two-card hold'em, 8-max sit-and-go, payouts 50/30/20, no ante. All stacks in big blinds (BB).
Machine-readable: `tables/pushfold_br.json` (tables, per-hand masks, equity-vs-range lookups) and `tables/hu169.json` (equity matrix).
Scripts: `analysis/pushfold/` (`gen_ranks.py`, `build_matrix.py`, `solve.py`, `mc_check.py`, `gen_report.py`).

## Headline findings

1. **Bug in `_allin_ev` (bot/agent.py), calling branch.** When the all-in we face is larger than our stack, the bot credits a win with the *whole* pot, including the part of the shove we cannot match. In `sim/simulator.py`, `state.pot = sum(contrib)` (uncalled chips included) and `to_call` is capped at our stack, so the win branch `ev(stack + pot + extra, vstack - extra)` over-pays. Example (4 left; we are big blind with 100 posted + 500 behind; a 5,000 stack shoves; small blind folds): the bot values a win at a 5,650 stack, the truth is 1,250; it thinks it needs **13%** equity to call, the truth is **44%**. Every short-stack call against a covering shover is affected. Fix: `uncalled = max(0, top_bet - my_bet - stack)`; win branch becomes `ev(stack + pot - uncalled + extra, vstack + uncalled - extra)`. Fold and lose branches are correct. The first-in shove accounting (steal, called-and-win, called-and-lose, covering a shorter caller) checks out by hand. Unverified: that the tournament engine defines `pot` the way the local simulator does.
2. **A fixed discount on win-rate-vs-random is the wrong structure.** The true gap between "win rate vs random" and "win rate vs a top-20% range" runs from about 0 (AA) and 0.03 (AKo) to 0.16 (A2o) and 0.22 (K9o); the average over all hands is 0.14, not 0.10. Marginal shoving hands are exactly the dominated ones with the biggest gap, so the bot's formula shoves roughly twice too wide from middle position against a field that calls top 20% (e.g. 8 players, 10 BB, 3 left to act: 25% vs the correct 11%; 6 BB: 42% vs 22%). Replace with a lookup of equity vs range (`eq_vs_calling_range` in the JSON: 8 range widths x 169 classes).
3. **The right shoving range is a cliff, not a slope, in the fold probability.** While the steal alone pays, any two cards is correct; just past that point the range collapses to a value range (top 10-25% chip-EV, 5-20% under ICM) and then barely moves (it even widens slightly as callers get looser). The cliff is 5-10 points of per-opponent fold probability wide. So the measurement that matters is which side of the cliff the field is on for each (stack, players-behind) cell, not a precise global average.
4. **ICM risk premium when calling** (extra equity over pot odds, nearly independent of stack depth): 8 players equal +5.8 points; 6 players +8.6; 4 players (bubble) +16 to +18; 3 players +8; 5 players as short stack +6.4, as big stack +5.1.

## Method and assumptions

**Equity matrix (verified).** 120,000 random boards; on each board every pair of non-overlapping two-card hands is compared (eval7), aggregated to 169 x 169 classes. This equals sampling non-overlapping concrete combos then a board, so card removal is exact. Empirical standard error from 12 independent sub-chunks: median 0.12 points, max 0.26 points per entry (target was 0.5-0.7). `hu169.json` also stores `pair_counts` (number of non-overlapping combo pairs between classes), needed for card-removal-correct range arithmetic.

| check | matrix | known |
|---|---|---|
| AA vs KK | 81.97% | ~82% |
| AKs vs QQ | 45.95% | ~46% |
| AKo vs 22 | 47.32% | 47-48% |
| 72o vs AA | 11.88% | ~12% |

**Solver check (verified).** Heads-up chip-EV push/fold Nash at 10 BB by fictitious play (4,000 iterations, residual exploitability 0.00007 BB): **SB shoves 58.6%, BB calls 37.6%** (published: about 57-58% / 37-38%).

**Hand ranking.** "Top x%" always means ranked by equity against one random hand, computed from the matrix with card removal (`rank_order` in the JSON; its equities match bot/equity2.json's one-opponent column to a mean 0.6 points, max 2.1, i.e. within that file's sampling noise; note the bot's own percentile `p` is ranked by equity vs 3 opponents, a slightly different order, so use the JSON masks by class name). The boundary class is included fractionally. Real opponents' ranges need not have this shape (many bots over-weight pairs and aces); that is an assumption.

**First-in shove model.** We shove effective stack S with n players left to act; each calls with their top c%. For our hand class i:
- P(a given opponent calls) = sum_j q_j N_ij / (combos_i x 1225) (card removal for our own two cards; q = range weights, N = pair counts);
- equity when called = sum_j q_j N_ij E_ij / sum_j q_j N_ij;
- EV(shove) = (1-p)^n V_steal + sum_k (1-p)^(k-1) p [eq V_win,k + (1-eq) V_lose,k]; shove if > V_fold.
- Positions: n=1 means we are the small blind; n>=2 means we posted nothing and the last two to act are the blinds. Dead money in a called pot depends on who calls.
- If we fold, the big blind is assumed to collect the blinds.
- **Multiple callers: at most one caller is modelled** - the first player holding a hand in range calls and everyone after folds. Opponents' hands are treated as independent given ours (no "bunching" from earlier folds). Both approximations are quantified below.
- V is our chip count (chip-EV) or Malmuth-Harville ICM points on 50/30/20 (busting pays 20 with 3 left, else 0). A tie is counted as half win, half loss.
- ICM configurations: all opponents have equal stacks. "Equal": everyone has S. "Short": we have S, each of 4 opponents has 2.25 S (we are half the average). "Big": each of 4 opponents has S, we have 2.67 S (double the average); S is always the effective stack.
- The table reports the % of hands with EV(shove) > EV(fold) and the profitable hand with the smallest margin. The profitable set is not exactly a "top x%" prefix (suited connectors and small pairs beat weak aces against tight callers); the JSON gives the exact per-class mask plus `prefix_pct` (the widest top-x% that is entirely profitable).

**Calling model.** We are the big blind (1 BB posted) facing a first-in all-in for effective stack S from a top-s% range, shover in a non-blind seat, small blind folded (0.5 dead). Required equity = (V_fold - V_lose) / (V_win - V_lose); chip-EV version = (S-1)/(2S+0.5). If we have posted nothing the chip requirement is S/(2S+1.5); if the small blind is the shover it is (S-1)/(2S). Nobody is assumed to act behind us.

**Not modelled / could not check:** antes; the variant announced tonight; opponents' range *shape*; ICM ignores blind pressure, position and the 250-hand cap (a 4 BB stack is worth less than ICM says, so true ranges at 4-6 BB are somewhat wider than the ICM tables); unequal opponent stacks beyond the two 5-player cases; overcalls (bounded below).

## Independent Monte Carlo checks (step 4)

`mc_check.py` deals real cards with eval7, applies the ranges, and scores chips or ICM with its own brute-force code (no equity matrix, separate ICM routine). 600,000 deals per hand for shoves, 400,000 for the call. Values are EV(commit) - EV(fold); chip spots in BB, ICM spots in points. "Table model" = opponents dealt independently, first caller only (what the table computes). "Real deal" = all hands from one deck. "True multi-way" = everyone in range calls, pot split properly, simultaneous busts share the place prizes.

| spot | hand | table | MC, table model | MC, real deal, first caller only | MC, true multi-way |
|---|---|---|---|---|---|
| Shove, chip-EV, 10 BB, n=1, c=35 | QQ | +2.628 | +2.614 +/- 0.007 | +2.627 +/- 0.007 | (same spot) |
| | 94s (marginal) | +0.011 | +0.018 +/- 0.008 | +0.018 +/- 0.008 | |
| | 74o | -0.147 | -0.158 +/- 0.008 | -0.157 +/- 0.008 | |
| Shove, ICM bubble (4 equal), 8 BB, n=3, c=20 | QQ | +2.479 | +2.495 +/- 0.016 | +2.401 +/- 0.016 | +2.546 +/- 0.016 |
| | 99 (marginal) | +0.008 | +0.027 +/- 0.018 | -0.090 +/- 0.018 | +0.047 +/- 0.018 |
| | 74o | -5.251 | -5.229 +/- 0.019 | -5.367 +/- 0.020 | -4.848 +/- 0.019 |
| Shove, chip-EV, 10 BB, n=5, c=20 | QQ | +3.594 | +3.589 +/- 0.010 | +3.534 +/- 0.011 | +3.914 +/- 0.014 |
| | 33 (marginal) | +0.021 | +0.035 +/- 0.011 | -0.071 +/- 0.012 | -0.278 +/- 0.014 |
| | 74o | -1.989 | -1.999 +/- 0.011 | -2.159 +/- 0.011 | -2.177 +/- 0.012 |
| Call, ICM 6 equal, 10 BB, s=20 | QQ | +4.822 | +4.845 +/- 0.021 | | |
| | 88 (marginal) | +0.284 | +0.299 +/- 0.023 | | |
| | 74o | -6.456 | -6.455 +/- 0.021 | | |

- **Arithmetic verified:** all 12 table values agree with the Monte Carlo of the table's own model within 2 standard errors (largest deviation 1.9).
- **Approximation error quantified:** bunching (earlier folders hold weak cards, so later players call a little more often) costs about 0.05-0.15 BB or 0.1 points. Overcalls help premium hands (+0.3 BB for QQ with 5 behind) and hurt marginal ones (33 with 5 behind is really -0.28 BB, table says +0.02). On the bubble the two effects roughly cancel because an overcall can bust someone else (99 is a marginal shove in both the table and the true simulation).
- **Size of the resulting range error:** demanding +0.3 BB instead of 0 moves the chip-EV 10 BB ranges from 14.8% to 12.1% (n=5, c=20) and 21.6% to 15.7% (n=3, c=20). So treat the tables with 3+ players behind and c >= 20 as 2-5 points too wide at the bottom; with c <= 10 or n <= 2 the error is negligible.
- **c = 100 with n >= 2 is outside the one-caller model** (everyone calls). The exact multi-way chip-EV answer from bot/equity2.json is given under the chip-EV table: about 42-44% rather than 58-60%.

## Advice for the bot (step 5)

Notation: c_k = measured probability that opponent k (or the field at that stack depth and seat) calls a first-in shove; s = measured probability that an opponent open-shoves first-in in that situation; `eqr[x][hand]` = equity of our hand against a top-x% range (JSON `eq_vs_calling_range[x].eq_called`, x in 5, 10, 15, 20, 25, 35, 50, 100; interpolate).

| constant | now | what the maths says |
|---|---|---|
| `fold_to_shove` | 0.80 / 0.85 per opponent | 1 - c, with c measured per stack-depth bucket and ideally separately for the big blind (it gets a discount and calls wider). All-fold probability = product over players behind of (1 - c_k x r(hand)), where r is the card-removal factor `call_prob[hand] / (x/100)` from the JSON: about 0.80 holding AA, 0.86 AK, 0.94 A2, 1.05 for 72o and 1.08 for 22 against a top-20% caller. The `** behind` structure is right; bunching adds very roughly 1 point of total call probability with 3 behind (inferred from one simulated spot). |
| `called_discount` | 0.10 for every hand | Not a constant: discount(hand, c) = eq_vs_random - eqr[c][hand]. Against top 20%: AA -0.00, AKo 0.03, 22 0.07, 72o 0.07, 87s 0.11, A2o 0.16, T7o 0.16, K9o 0.22. Against top 10%: mean 0.18, up to 0.29. Use `eqr[c_measured][hand]` directly as the win rate when called. |
| `call_discount` | 0.08 for every hand | Same table with x = the shover's measured range width s: win rate = `eqr[s][hand]`. For hands that actually call, 0.08 is too harsh for AA-QQ/AK (true 0.00-0.03 against top 20%) and too kind for weak aces/kings (0.16-0.22). Against a top-50% shover the discount averages 0.08 (max 0.13); against top 35% it averages 0.10 (max 0.17). |
| `icm_margin` | 0.2 / 0.0 points | With measured inputs the correct margin is 0; ICM already contains the risk premium (the tables above). A small positive margin is a hedge against input error: 0.2 points removes 1-4 range points in most cells but far more where the EV curve is flat near the cliff (6 players, 10 BB, small blind vs top-20% callers: 90% -> 66%). Suggest 0.1 points (about the size of the multi-way/bunching error) for shoves with 3+ players behind, 0 otherwise. |
| `shove_max` | 0.55 / 0.75 | The best response is any two cards in many cells (e.g. small blind up to 10 BB against a big blind calling top 20% or tighter, even under ICM with 8 players, and 90% with 6 players; 3 left to act at 4-8 BB chip-EV, 4-6 BB under 8-player ICM, when each calls top 10%). A cap of 0.55 leaves that on the table. Once c is measured, drop the cap to 1.0 for cells measured to be on the "everyone folds" side of the cliff; keep a cap (0.55-0.75) only as a guard while c is still a guess, because guessing fold 80% when the truth is 65% turns a 100% range into a 30% one. |

**Is the current structure adequate?** No. Keep the ICM framing of `_allin_ev` (fold / steal / win / lose terminal values - it is correct apart from the uncalled-chips bug), but feed it (a) a per-hand all-fold probability from measured c with card removal and (b) equity vs the measured range from the matrix. Both are table lookups (a 169-entry row per range bucket), well under 1 ms. Better still for first-in shoves: precompute the profitable-hand masks (as in `pushfold_br.json`, `shove[...].mask` in `rank_order`) for the measured c and look the decision up by (ICM bucket, stack bucket, players behind).

**How precisely must the field be measured (3c)?** Near the cliff the range moves 40-80 points per 10 points of fold probability; away from it, under 10 points per 10 (often 2-5, sometimes negative). Cliff locations (per-opponent calling range c at which any-two-cards stops being right), chip-EV: small blind 10 BB between c=25 and 45; 2 behind 10 BB c=10-20; 3 behind 10 BB c=5-15; 5 behind 6 BB c=5-15; 7 behind only at 4-6 BB with c<=5-10. Under ICM the cliffs sit 5-10 points of c tighter, and on the bubble much tighter (small blind 10 BB: c=10-20). Rule of thumb for any-two-cards, chip-EV: shove everything iff all-fold probability F > L / (1.5 + L), where L = S - eq_worst x (2S + dead) is the average loss when called (BB); otherwise shove only hands with eqr[c][hand] x (2S + dead) roughly above S, i.e. a value range. Aim to know c to within +/-5 points per (stack bucket, players-behind) cell; a few hundred observed shove-and-fold-to-BB events per cell is enough (standard error 2-3 points at n=300).

**Other observations**
- Shoving range is non-monotonic in c: once past the cliff, looser callers *widen* our value range (chip-EV 10 BB, 5 behind: 13% at c=10, 15% at c=20, 23% at c=35). The bot should never tighten because "the field calls a lot" beyond the value range.
- On the 4-player bubble with equal stacks the calling requirement is 53-62% equity; against a 100% shover at 10 BB only the top 13% of hands call. If the field does not respect this (calls wide on the bubble), our bubble shoves must be value-only (5-7% with 2-3 behind).
- Measuring from hand histories: c from "first-in all-in, did seat k call" events (showdowns reveal the calling hands, giving the range shape too); s from "folded to this seat with <= X BB, did it shove".

## Tables

### 3(a) First-in shove: % of hands that are profitable shoves, and the most marginal profitable hand

Rows: players left to act (n) and each opponent's calling range (top c%). Columns: effective stack in BB.


**Chip-EV (no ICM)**

| n | c% | 4 BB | 6 BB | 8 BB | 10 BB | 12 BB | 15 BB |
|---|---|---|---|---|---|---|---|
| 1 | 5 | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o |
| 1 | 10 | 100 72o | 100 72o | 100 72o | 100 72o | 100 72o | 100 72o |
| 1 | 20 | 100 72o | 100 72o | 100 72o | 100 72o | 100 72o | 88 63o |
| 1 | 35 | 100 72o | 100 72o | 94 93o | 65 94s | 47 K3o | 34 T8s |
| 1 | 100 | 70 75s | 64 J4o | 60 J5o | 58 96s | 57 87s | 53 J4s |
| 2 | 5 | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o |
| 2 | 10 | 100 72o | 100 72o | 100 72o | 100 72o | 100 72o | 66 Q5o |
| 2 | 20 | 100 72o | 99 32o | 62 65o | 35 65s | 27 K8s | 22 A4o |
| 2 | 35 | 70 92s | 37 97s | 30 K8o | 28 K7s | 26 K9o | 25 A2o |
| 2 | 100 | 68 85s | 63 T6o | 59 T5s | 58 J6o | 57 87s | 53 J4s |
| 3 | 5 | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o | 87 84o |
| 3 | 10 | 100 72o | 100 72o | 98 62o | 63 K3o | 36 Q5s | 17 KJo |
| 3 | 20 | 98 83o | 43 98o | 27 K8s | 22 A4o | 19 A7o | 15 A4s |
| 3 | 35 | 40 65s | 29 Q9s | 27 QJo | 25 QTs | 24 A3o | 22 A4o |
| 3 | 100 | 76 92s | 68 85s | 64 J4o | 60 T4s | 59 T5s | 58 J6o |
| 5 | 5 | 100 62o | 100 62o | 97 42o | 66 J5o | 40 K7o | 19 A2s |
| 5 | 10 | 100 72o | 58 76o | 25 87s | 13 33 | 8 66 | 8 ATs |
| 5 | 20 | 35 96s | 22 A3o | 18 KTs | 15 33 | 13 44 | 12 KQo |
| 5 | 35 | 31 T9s | 27 QJo | 25 QTs | 23 A4o | 21 K9s | 20 KTo |
| 5 | 100 | 76 92s | 68 85s | 64 J4o | 60 T4s | 59 T5s | 58 J6o |
| 7 | 5 | 100 62o | 91 64o | 45 44 | 21 J8s | 13 K9s | 7 QJs |
| 7 | 10 | 66 K2o | 19 A2s | 10 55 | 8 KQs | 7 77 | 7 AJo |
| 7 | 20 | 26 T9s | 18 KJo | 14 33 | 12 KJs | 11 55 | 11 A9o |
| 7 | 35 | 29 K6s | 25 K8s | 24 A3o | 22 22 | 21 A5o | 19 33 |
| 7 | 100 | 76 92s | 68 85s | 64 J4o | 60 T4s | 59 T5s | 58 J6o |

**ICM, 8 players, equal stacks**

| n | c% | 4 BB | 6 BB | 8 BB | 10 BB | 12 BB | 15 BB |
|---|---|---|---|---|---|---|---|
| 1 | 5 | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o |
| 1 | 10 | 100 72o | 100 72o | 100 72o | 100 72o | 100 72o | 100 72o |
| 1 | 20 | 100 72o | 100 72o | 100 72o | 100 72o | 80 J4o | 39 Q5s |
| 1 | 35 | 100 32o | 94 52o | 51 64s | 34 K2s | 28 QTo | 25 QTs |
| 1 | 100 | 51 J7o | 44 J8o | 39 Q5s | 39 K2s | 37 33 | 35 K3s |
| 2 | 5 | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o |
| 2 | 10 | 100 72o | 100 72o | 100 72o | 92 93o | 55 J7o | 24 JTo |
| 2 | 20 | 100 72o | 50 87o | 26 T9s | 19 QJs | 15 A4s | 12 KQo |
| 2 | 35 | 34 Q8s | 25 QTs | 21 K9s | 17 A3s | 15 A7o | 14 55 |
| 2 | 100 | 46 Q3s | 40 J7s | 39 K2s | 37 33 | 35 K3s | 33 Q7s |
| 3 | 5 | 100 62o | 100 62o | 100 62o | 100 62o | 89 92o | 46 55 |
| 3 | 10 | 100 72o | 100 72o | 50 64s | 20 QJo | 10 A9s | 8 ATs |
| 3 | 20 | 43 85s | 22 A4o | 15 A6s | 11 A9o | 10 66 | 9 A9s |
| 3 | 35 | 25 K8s | 19 A6o | 15 A7o | 14 A6s | 13 KQo | 11 A7s |
| 3 | 100 | 53 J4s | 46 Q3s | 41 K4o | 39 Q5s | 39 K2s | 37 33 |
| 5 | 5 | 100 62o | 100 62o | 62 65s | 27 A7o | 14 Q9s | 6 KQs |
| 5 | 10 | 72 Q3o | 17 A6s | 8 KQs | 7 AJo | 6 88 | 5 AJs |
| 5 | 20 | 19 A7o | 11 A9o | 9 KQs | 9 A9s | 8 ATo | 8 ATo |
| 5 | 35 | 20 A5o | 14 A5s | 14 55 | 11 A7s | 11 66 | 11 66 |
| 5 | 100 | 53 J4s | 46 Q3s | 41 K4o | 39 Q5s | 39 K2s | 37 33 |
| 7 | 5 | 100 62o | 46 55 | 17 A5s | 7 QJs | 5 AQo | 4 AQs |
| 7 | 10 | 20 A9o | 8 ATs | 7 AJo | 6 88 | 5 99 | 5 99 |
| 7 | 20 | 12 KJs | 9 KQs | 8 77 | 8 ATo | 7 88 | 7 88 |
| 7 | 35 | 17 A3s | 14 A6s | 11 KJs | 11 66 | 11 66 | 11 66 |
| 7 | 100 | 53 J4s | 46 Q3s | 41 K4o | 39 Q5s | 39 K2s | 37 33 |

**ICM, 6 players, equal stacks**

| n | c% | 4 BB | 6 BB | 8 BB | 10 BB | 12 BB | 15 BB |
|---|---|---|---|---|---|---|---|
| 1 | 5 | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o |
| 1 | 10 | 100 72o | 100 72o | 100 72o | 100 72o | 100 72o | 100 72o |
| 1 | 20 | 100 72o | 100 72o | 100 72o | 90 T2o | 54 97o | 28 K7s |
| 1 | 35 | 100 32o | 74 83s | 37 Q9o | 28 JTs | 25 QTs | 20 A5o |
| 1 | 100 | 41 K4o | 34 K6o | 32 JTo | 28 A3o | 26 K6s | 26 K6s |
| 2 | 5 | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o |
| 2 | 10 | 100 72o | 100 72o | 100 72o | 66 92s | 31 Q6s | 12 A8s |
| 2 | 20 | 94 73o | 32 JTo | 20 A5o | 14 A8o | 11 A9o | 9 A9s |
| 2 | 35 | 28 JTs | 20 A5o | 14 A5s | 13 KQo | 11 66 | 10 KQs |
| 2 | 100 | 35 K3s | 30 Q9o | 28 K8o | 26 K6s | 26 A4o | 25 44 |
| 3 | 5 | 100 62o | 100 62o | 100 62o | 97 42o | 67 J4o | 30 A5o |
| 3 | 10 | 100 72o | 79 54o | 27 87s | 11 KQo | 8 ATs | 7 AJo |
| 3 | 20 | 28 K7s | 15 44 | 11 A9o | 9 A9s | 8 ATo | 7 88 |
| 3 | 35 | 20 A5o | 14 A6s | 11 A7s | 10 KQs | 9 77 | 9 77 |
| 3 | 100 | 40 J7s | 35 J8s | 32 JTo | 29 J9s | 28 K8o | 26 K6s |
| 5 | 5 | 100 62o | 91 64o | 40 Q2s | 16 J9s | 8 AJo | 4 99 |
| 5 | 10 | 41 98o | 9 66 | 7 AJo | 6 88 | 5 99 | 5 AQo |
| 5 | 20 | 13 A7s | 9 A9s | 8 ATo | 7 88 | 7 ATs | 6 AJo |
| 5 | 35 | 14 A6s | 11 66 | 9 A8s | 9 77 | 9 77 | 8 A9s |
| 5 | 100 | 40 J7s | 35 J8s | 32 JTo | 29 J9s | 28 K8o | 26 K6s |

**ICM, 4 players equal (bubble)**

| n | c% | 4 BB | 6 BB | 8 BB | 10 BB | 12 BB | 15 BB |
|---|---|---|---|---|---|---|---|
| 1 | 5 | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o |
| 1 | 10 | 100 32o | 100 32o | 100 32o | 100 72o | 100 72o | 76 42s |
| 1 | 20 | 100 32o | 100 72o | 60 J7o | 27 K8s | 18 44 | 11 66 |
| 1 | 35 | 79 J4o | 28 QTo | 20 A5o | 13 A6s | 10 KQs | 8 A9s |
| 1 | 100 | 16 A5s | 10 KTs | 10 ATo | 8 66 | 8 AJo | 7 AQo |
| 2 | 5 | 100 62o | 100 62o | 100 62o | 100 62o | 89 92o | 40 Q3s |
| 2 | 10 | 100 32o | 91 93o | 30 A3o | 10 66 | 7 ATs | 5 AJs |
| 2 | 20 | 25 JTs | 11 66 | 8 ATo | 7 ATs | 6 99 | 5 AJs |
| 2 | 35 | 11 A7s | 8 A9s | 7 AJo | 7 AJo | 5 99 | 5 AJs |
| 2 | 100 | 10 ATo | 8 AJo | 7 AQo | 7 AQo | 7 AQo | 6 ATs |
| 3 | 5 | 100 62o | 100 62o | 79 85o | 34 A2o | 13 QJo | 5 AJs |
| 3 | 10 | 71 82s | 12 QTs | 7 88 | 5 AJs | 5 AQo | 4 AQs |
| 3 | 20 | 9 A8s | 7 ATs | 6 99 | 5 AJs | 5 AQo | 4 TT |
| 3 | 35 | 8 88 | 7 AJo | 5 99 | 5 AJs | 5 AQo | 4 AQs |
| 3 | 100 | 11 KQo | 10 ATo | 8 66 | 7 AQo | 7 AQo | 7 AQo |

**ICM, 3 players equal**

| n | c% | 4 BB | 6 BB | 8 BB | 10 BB | 12 BB | 15 BB |
|---|---|---|---|---|---|---|---|
| 1 | 5 | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o |
| 1 | 10 | 100 72o | 100 72o | 100 72o | 100 72o | 100 72o | 100 72o |
| 1 | 20 | 100 72o | 100 72o | 100 72o | 94 73o | 56 K3o | 28 98s |
| 1 | 35 | 100 32o | 78 64o | 38 Q7s | 29 Q9s | 25 K8s | 21 K9s |
| 1 | 100 | 45 K3o | 38 J9o | 33 Q7s | 33 A2o | 32 JTo | 29 J9s |
| 2 | 5 | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o |
| 2 | 10 | 100 72o | 100 72o | 100 72o | 67 73s | 36 J9o | 13 55 |
| 2 | 20 | 94 73o | 33 K4s | 21 A6o | 14 A6s | 12 KQo | 9 KQs |
| 2 | 35 | 28 JTs | 21 K9s | 17 KJo | 14 55 | 11 KJs | 11 66 |
| 2 | 100 | 37 33 | 33 K4s | 32 JTo | 29 J9s | 28 K8o | 26 K6s |

**ICM, 5 players, we are short (half average; others 2.25x our stack)**

| n | c% | 4 BB | 6 BB | 8 BB | 10 BB | 12 BB | 15 BB |
|---|---|---|---|---|---|---|---|
| 1 | 5 | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o |
| 1 | 10 | 100 72o | 100 72o | 100 72o | 100 72o | 100 72o | 100 72o |
| 1 | 20 | 100 72o | 100 72o | 100 72o | 100 72o | 75 J5o | 35 J7s |
| 1 | 35 | 100 32o | 91 T2o | 47 54s | 32 K7o | 28 JTs | 25 22 |
| 1 | 100 | 49 Q5o | 41 K4o | 39 K2s | 35 K3s | 34 T9s | 33 K4s |
| 2 | 5 | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o |
| 2 | 10 | 100 72o | 100 72o | 100 72o | 87 53o | 50 64s | 20 QJo |
| 2 | 20 | 100 72o | 45 J5s | 25 JTs | 19 22 | 14 A5s | 11 A9o |
| 2 | 35 | 31 J9s | 25 22 | 19 A6o | 17 KJo | 14 A6s | 13 KQo |
| 2 | 100 | 44 J8o | 39 K2s | 35 K3s | 34 K6o | 33 K4s | 33 K4s |
| 3 | 5 | 100 62o | 100 62o | 100 62o | 100 62o | 84 65o | 42 98o |
| 3 | 10 | 100 72o | 97 42o | 46 K7o | 18 A3s | 10 KJs | 8 ATs |
| 3 | 20 | 39 J9o | 21 A6o | 14 A8o | 11 A9o | 9 KQs | 9 A9s |
| 3 | 35 | 25 QTs | 18 A2s | 14 A5s | 13 KQo | 11 A7s | 11 66 |
| 3 | 100 | 51 J7o | 44 J8o | 39 Q5s | 38 J9o | 35 K3s | 34 K6o |

**ICM, 5 players, we are big (double average = 2.67x each opponent); S = opponents' stack**

| n | c% | 4 BB | 6 BB | 8 BB | 10 BB | 12 BB | 15 BB |
|---|---|---|---|---|---|---|---|
| 1 | 5 | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o |
| 1 | 10 | 100 72o | 100 72o | 100 72o | 100 72o | 100 72o | 100 72o |
| 1 | 20 | 100 72o | 100 72o | 100 72o | 100 72o | 84 J3o | 43 85s |
| 1 | 35 | 100 32o | 98 62o | 54 J4s | 34 T8s | 29 Q9s | 26 K9o |
| 1 | 100 | 53 J4s | 46 Q3s | 41 K4o | 39 Q5s | 39 K2s | 37 33 |
| 2 | 5 | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o | 100 62o |
| 2 | 10 | 100 72o | 100 72o | 100 72o | 96 52o | 61 94s | 26 87s |
| 2 | 20 | 100 72o | 58 63s | 28 K7s | 21 A6o | 17 33 | 13 A7s |
| 2 | 35 | 37 87s | 27 QJo | 22 QJs | 19 A6o | 17 KJo | 14 KTs |
| 2 | 100 | 51 J7o | 44 J8o | 40 J7s | 39 K2s | 39 K2s | 37 33 |
| 3 | 5 | 100 62o | 100 62o | 100 62o | 100 62o | 92 43o | 53 K2o |
| 3 | 10 | 100 72o | 100 72o | 57 53s | 25 A8o | 13 44 | 8 KQs |
| 3 | 20 | 55 T4s | 25 JTs | 17 KJo | 13 A7s | 11 A9o | 9 KQs |
| 3 | 35 | 28 JTs | 22 A4o | 17 A3s | 14 A5s | 14 A6s | 12 A8o |
| 3 | 100 | 59 J2s | 50 T8o | 46 Q6o | 42 Q4s | 40 J7s | 39 K2s |

**Chip-EV, c = 100 (everyone calls): exact multi-way answer from bot/equity2.json vs the one-caller table**

| n | exact multi-way shove % (any S) | one-caller table at 10 BB |
|---|---|---|
| 1 | 59 | 58 |
| 2 | 44 | 58 |
| 3 | 44 | 60 |
| 5 | 42 | 60 |
| 7 | 42 | 60 |

### 3(b) Calling an all-in (we are the big blind; shover is a non-blind seat, small blind folded)

need = equity required to call. premium = ICM need minus chip-EV need. Then: % of hands that are profitable calls vs a shover on top s%, with the most marginal calling hand.


**Chip-EV (no ICM)**

| S (BB) | chip need | need | premium | s=5 | s=10 | s=20 | s=35 | s=60 | s=100 |
|---|---|---|---|---|---|---|---|---|---|
| 4 | 35.3% | 35.3% | +0.0 | 7.7 KTs | 14.9 K9s | 35.7 75s | 54.8 T5s | 76.2 J3o | 94.6 32s |
| 6 | 40.0% | 40.0% | +0.0 | 4.2 AQs | 8.3 ATs | 18.9 QJs | 31.2 K4s | 51.4 J5s | 81.3 73s |
| 8 | 42.4% | 42.4% | +0.0 | 3.5 AKo | 7.2 AJo | 16.1 A3s | 27.6 K7s | 44.5 Q3s | 74.7 T3o |
| 10 | 43.9% | 43.9% | +0.0 | 3.5 AKo | 5.9 AJs | 13.6 33 | 25.2 K8s | 42.4 J9o | 69.5 T5o |
| 12 | 44.9% | 44.9% | +0.0 | 2.6 AKs | 5.9 AJs | 12.8 44 | 24.9 QTs | 39.1 T9s | 66.2 87o |
| 15 | 45.9% | 45.9% | +0.0 | 2.6 AKs | 5.6 88 | 11.2 A9o | 22.8 A4o | 36.7 Q7s | 63.5 J4o |

**ICM, 8 players, equal stacks**

| S (BB) | chip need | need | premium | s=5 | s=10 | s=20 | s=35 | s=60 | s=100 |
|---|---|---|---|---|---|---|---|---|---|
| 4 | 35.3% | 41.1% | +5.8 | 4.2 AQs | 7.2 AJo | 18.6 A7o | 29.1 K6s | 48.1 T7s | 78.6 54s |
| 6 | 40.0% | 45.8% | +5.8 | 2.6 AKs | 5.6 88 | 11.2 A9o | 22.8 A4o | 36.7 Q7s | 63.5 J4o |
| 8 | 42.4% | 48.2% | +5.8 | 2.3 TT | 5.1 AQo | 9.2 66 | 17.3 A3s | 31.8 K4s | 53.2 J4s |
| 10 | 43.9% | 49.7% | +5.8 | 1.8 JJ | 4.2 99 | 8.4 77 | 14.5 A5s | 29.3 K8o | 51.4 J7o |
| 12 | 44.9% | 50.6% | +5.8 | 1.8 JJ | 3.8 AQs | 8.0 ATo | 13.6 KQo | 26.4 A2o | 46.5 T7s |
| 15 | 45.9% | 51.6% | +5.7 | 1.8 JJ | 3.8 AQs | 7.1 88 | 11.3 KJs | 24.3 QJo | 41.9 Q4s |

**ICM, 6 players, equal stacks**

| S (BB) | chip need | need | premium | s=5 | s=10 | s=20 | s=35 | s=60 | s=100 |
|---|---|---|---|---|---|---|---|---|---|
| 4 | 35.3% | 44.1% | +8.8 | 3.5 AKo | 5.9 AJs | 13.1 A7s | 24.9 QTs | 40.6 Q5s | 69.5 T5o |
| 6 | 40.0% | 48.8% | +8.8 | 1.8 JJ | 5.1 AQo | 8.7 A9s | 17.0 KJo | 30.8 K7o | 53.2 J4s |
| 8 | 42.4% | 51.1% | +8.6 | 1.8 JJ | 3.8 AQs | 7.1 88 | 13.6 KQo | 25.5 A3o | 45.6 Q6o |
| 10 | 43.9% | 52.5% | +8.6 | 1.8 JJ | 3.5 TT | 7.1 88 | 10.7 66 | 21.6 K8s | 39.2 Q5s |
| 12 | 44.9% | 53.4% | +8.5 | 1.8 JJ | 3.5 TT | 7.1 88 | 10.7 66 | 18.7 A2s | 36.8 33 |
| 15 | 45.9% | 54.4% | +8.5 | 1.8 JJ | 3.5 TT | 6.3 AJo | 8.7 77 | 17.8 A4s | 33.0 K4s |

**ICM, 4 players equal (bubble)**

| S (BB) | chip need | need | premium | s=5 | s=10 | s=20 | s=35 | s=60 | s=100 |
|---|---|---|---|---|---|---|---|---|---|
| 4 | 35.3% | 53.2% | +17.9 | 1.8 JJ | 3.5 TT | 7.1 88 | 10.7 66 | 19.6 A6o | 38.6 K5o |
| 6 | 40.0% | 57.2% | +17.2 | 1.4 QQ | 2.1 AKs | 4.7 AQo | 8.0 ATo | 12.5 66 | 24.7 A2s |
| 8 | 42.4% | 59.2% | +16.8 | 1.4 QQ | 1.8 JJ | 3.8 AQs | 6.6 AJo | 9.0 77 | 17.2 QTs |
| 10 | 43.9% | 60.4% | +16.5 | 1.4 QQ | 1.4 QQ | 3.0 AKo | 5.4 99 | 7.4 KQs | 13.4 KJo |
| 12 | 44.9% | 61.2% | +16.3 | 1.4 QQ | 1.4 QQ | 3.0 AKo | 5.0 AJs | 7.1 AJo | 11.3 KQo |
| 15 | 45.9% | 62.0% | +16.1 | 1.4 QQ | 1.4 QQ | 3.0 AKo | 4.7 AQo | 6.2 ATs | 9.8 KJs |

**ICM, 3 players equal**

| S (BB) | chip need | need | premium | s=5 | s=10 | s=20 | s=35 | s=60 | s=100 |
|---|---|---|---|---|---|---|---|---|---|
| 4 | 35.3% | 44.0% | +8.8 | 3.5 AKo | 5.9 AJs | 13.6 33 | 24.9 QTs | 41.5 K2o | 69.5 T5o |
| 6 | 40.0% | 48.3% | +8.3 | 2.3 TT | 5.1 AQo | 9.2 66 | 17.3 A3s | 31.8 K4s | 53.2 J4s |
| 8 | 42.4% | 50.5% | +8.1 | 1.8 JJ | 3.8 AQs | 8.4 77 | 13.6 KQo | 28.1 33 | 46.8 J6s |
| 10 | 43.9% | 51.8% | +7.9 | 1.8 JJ | 3.5 TT | 7.1 88 | 11.0 A7s | 24.3 QJo | 41.9 Q4s |
| 12 | 44.9% | 52.7% | +7.8 | 1.8 JJ | 3.5 TT | 7.1 88 | 10.7 66 | 21.6 K8s | 39.2 Q5s |
| 15 | 45.9% | 53.5% | +7.6 | 1.8 JJ | 3.5 TT | 6.6 ATs | 10.3 KQs | 18.7 A2s | 36.8 33 |

**ICM, 5 players, we are short (half average; others 2.25x our stack)**

| S (BB) | chip need | need | premium | s=5 | s=10 | s=20 | s=35 | s=60 | s=100 |
|---|---|---|---|---|---|---|---|---|---|
| 4 | 35.3% | 41.7% | +6.4 | 4.2 AQs | 7.2 AJo | 17.6 KJo | 28.8 Q9s | 47.8 J8o | 76.2 74s |
| 6 | 40.0% | 46.4% | +6.4 | 2.6 AKs | 5.6 88 | 10.3 55 | 21.9 QJs | 35.4 JTo | 61.4 97o |
| 8 | 42.4% | 48.8% | +6.4 | 1.8 JJ | 5.1 AQo | 8.7 A9s | 17.0 KJo | 30.8 K7o | 53.2 J4s |
| 10 | 43.9% | 50.3% | +6.4 | 1.8 JJ | 4.2 99 | 8.4 77 | 13.9 A6s | 28.4 K6s | 48.1 22 |
| 12 | 44.9% | 51.2% | +6.3 | 1.8 JJ | 3.8 AQs | 7.1 88 | 12.7 A8o | 25.5 A3o | 44.6 K3o |
| 15 | 45.9% | 52.2% | +6.3 | 1.8 JJ | 3.5 TT | 7.1 88 | 10.7 66 | 22.5 K9o | 40.7 K4o |

**ICM, 5 players, we are big (double average = 2.67x each opponent); S = opponents' stack**

| S (BB) | chip need | need | premium | s=5 | s=10 | s=20 | s=35 | s=60 | s=100 |
|---|---|---|---|---|---|---|---|---|---|
| 4 | 35.3% | 40.5% | +5.2 | 4.2 AQs | 7.7 66 | 18.9 QJs | 30.6 T9s | 49.9 97s | 80.7 75o |
| 6 | 40.0% | 45.2% | +5.2 | 2.6 AKs | 5.9 AJs | 12.1 KQo | 23.7 A3o | 38.8 Q6s | 64.4 76s |
| 8 | 42.4% | 47.6% | +5.2 | 2.3 TT | 5.1 AQo | 9.5 KQs | 18.1 33 | 33.0 K3s | 57.5 J6o |
| 10 | 43.9% | 49.0% | +5.1 | 1.8 JJ | 5.1 AQo | 8.7 A9s | 16.1 A4s | 29.9 K5s | 52.6 Q4o |
| 12 | 44.9% | 50.0% | +5.1 | 1.8 JJ | 4.2 99 | 8.4 77 | 13.9 A6s | 29.3 K8o | 49.3 Q5o |
| 15 | 45.9% | 51.0% | +5.1 | 1.8 JJ | 3.8 AQs | 8.0 ATo | 13.6 KQo | 25.5 A3o | 45.6 Q6o |

Small blind shoves into our big blind (no dead money), need / premium:

| config | 4 BB | 6 BB | 8 BB | 10 BB | 12 BB | 15 BB |
|---|---|---|---|---|---|---|
| chipEV | 37.5% / +0.0 | 41.7% / +0.0 | 43.8% / +0.0 | 45.0% / +0.0 | 45.8% / +0.0 | 46.7% / +0.0 |
| icm4_eq | 53.9% / +16.4 | 57.9% / +16.2 | 59.8% / +16.0 | 60.9% / +15.9 | 61.6% / +15.8 | 62.4% / +15.7 |
| icm3_eq | 45.1% / +7.6 | 49.2% / +7.6 | 51.2% / +7.5 | 52.4% / +7.4 | 53.2% / +7.4 | 54.0% / +7.4 |

### 3(c) Sensitivity: shove-range % as each opponent's calling range c varies (fold probability = 1 - c/100)


**Chip-EV (no ICM)** — shove % at each c, then slope = range points lost per 10 points of fold probability (c 10->20, 20->35)

| S | n | c=5 | c=10 | c=15 | c=20 | c=25 | c=30 | c=35 | c=45 | c=55 | slope 10-20 | slope 20-35 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6 | 1 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 91 | 66 | 0.0 | 0.0 |
| 6 | 2 | 100 | 100 | 100 | 99 | 68 | 44 | 37 | 37 | 39 | 0.9 | 41.2 |
| 6 | 3 | 100 | 100 | 84 | 43 | 32 | 29 | 29 | 32 | 37 | 57.0 | 9.3 |
| 6 | 5 | 100 | 58 | 27 | 22 | 25 | 25 | 27 | 31 | 37 | 35.6 | -3.0 |
| 6 | 7 | 91 | 19 | 16 | 18 | 20 | 23 | 25 | 30 | 37 | 1.6 | -5.1 |
| 10 | 1 | 100 | 100 | 100 | 100 | 100 | 86 | 65 | 46 | 44 | 0.0 | 23.1 |
| 10 | 2 | 100 | 100 | 71 | 35 | 27 | 27 | 28 | 30 | 33 | 65.2 | 4.8 |
| 10 | 3 | 100 | 63 | 28 | 22 | 22 | 24 | 25 | 28 | 32 | 41.3 | -2.2 |
| 10 | 5 | 66 | 13 | 13 | 15 | 18 | 19 | 23 | 27 | 32 | -1.5 | -5.3 |
| 10 | 7 | 21 | 8 | 10 | 12 | 15 | 18 | 22 | 27 | 32 | -4.6 | -6.3 |
| 15 | 1 | 100 | 100 | 100 | 88 | 57 | 40 | 34 | 35 | 37 | 11.8 | 35.8 |
| 15 | 2 | 100 | 66 | 28 | 22 | 22 | 23 | 25 | 27 | 31 | 44.6 | -2.0 |
| 15 | 3 | 87 | 17 | 14 | 15 | 18 | 19 | 22 | 27 | 30 | 1.6 | -4.6 |
| 15 | 5 | 19 | 8 | 10 | 12 | 14 | 16 | 20 | 26 | 30 | -4.6 | -5.2 |
| 15 | 7 | 7 | 7 | 9 | 11 | 13 | 16 | 19 | 26 | 30 | -3.9 | -5.5 |

**ICM, 8 players, equal stacks** — shove % at each c, then slope = range points lost per 10 points of fold probability (c 10->20, 20->35)

| S | n | c=5 | c=10 | c=15 | c=20 | c=25 | c=30 | c=35 | c=45 | c=55 | slope 10-20 | slope 20-35 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6 | 1 | 100 | 100 | 100 | 100 | 100 | 100 | 94 | 54 | 44 | 0.0 | 4.2 |
| 6 | 2 | 100 | 100 | 100 | 50 | 30 | 26 | 25 | 26 | 26 | 50.1 | 16.7 |
| 6 | 3 | 100 | 100 | 32 | 22 | 18 | 19 | 19 | 22 | 24 | 78.4 | 2.0 |
| 6 | 5 | 100 | 17 | 11 | 11 | 12 | 14 | 14 | 20 | 23 | 6.6 | -2.5 |
| 6 | 7 | 46 | 8 | 8 | 9 | 11 | 12 | 14 | 19 | 23 | -1.5 | -3.3 |
| 10 | 1 | 100 | 100 | 100 | 100 | 72 | 43 | 34 | 32 | 32 | 0.0 | 44.1 |
| 10 | 2 | 100 | 92 | 28 | 19 | 18 | 16 | 17 | 18 | 21 | 73.0 | 1.1 |
| 10 | 3 | 100 | 20 | 12 | 11 | 11 | 13 | 14 | 17 | 20 | 9.1 | -2.1 |
| 10 | 5 | 27 | 7 | 8 | 9 | 9 | 11 | 11 | 15 | 19 | -1.9 | -1.5 |
| 10 | 7 | 7 | 6 | 7 | 8 | 9 | 10 | 11 | 15 | 19 | -2.1 | -1.8 |
| 15 | 1 | 100 | 100 | 90 | 39 | 27 | 25 | 25 | 26 | 26 | 60.6 | 9.7 |
| 15 | 2 | 100 | 24 | 12 | 12 | 11 | 12 | 14 | 16 | 18 | 12.7 | -1.3 |
| 15 | 3 | 46 | 8 | 8 | 9 | 9 | 11 | 11 | 15 | 18 | -1.2 | -1.5 |
| 15 | 5 | 6 | 5 | 7 | 8 | 9 | 9 | 11 | 13 | 18 | -2.6 | -1.8 |
| 15 | 7 | 4 | 5 | 5 | 7 | 8 | 9 | 11 | 13 | 18 | -2.0 | -2.4 |

**ICM, 4 players equal (bubble)** — shove % at each c, then slope = range points lost per 10 points of fold probability (c 10->20, 20->35)

| S | n | c=5 | c=10 | c=15 | c=20 | c=25 | c=30 | c=35 | c=45 | c=55 | slope 10-20 | slope 20-35 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6 | 1 | 100 | 100 | 100 | 100 | 72 | 35 | 28 | 24 | 18 | 0.0 | 47.7 |
| 6 | 2 | 100 | 91 | 19 | 11 | 9 | 8 | 8 | 7 | 7 | 80.3 | 1.6 |
| 6 | 3 | 100 | 12 | 7 | 7 | 7 | 7 | 7 | 6 | 6 | 5.3 | 0.0 |
| 10 | 1 | 100 | 100 | 80 | 27 | 20 | 15 | 13 | 12 | 11 | 73.3 | 8.9 |
| 10 | 2 | 100 | 10 | 7 | 7 | 7 | 7 | 7 | 5 | 5 | 3.2 | 0.0 |
| 10 | 3 | 34 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 0.4 | 0.0 |
| 15 | 1 | 100 | 76 | 16 | 11 | 10 | 8 | 8 | 8 | 7 | 65.2 | 1.6 |
| 15 | 2 | 40 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 0.4 | 0.0 |
| 15 | 3 | 5 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 0.0 | 0.0 |

### Equity when called vs equity against a random hand (the bot's `called_discount` / `call_discount`)

discount = (win rate vs random) - (win rate vs a top-c% range). The bot assumes 0.10 (shoving) / 0.08 (calling) for every hand.

| range top c% | mean (all hands) | min | max | AA | AKo | A2o | K9o | 22 | 87s | T7o | 72o |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 5 | 0.229 | 0.033 | 0.366 | 0.033 | 0.207 | 0.278 | 0.286 | 0.232 | 0.207 | 0.236 | 0.175 |
| 10 | 0.181 | 0.006 | 0.289 | 0.006 | 0.095 | 0.255 | 0.260 | 0.126 | 0.137 | 0.186 | 0.103 |
| 15 | 0.155 | 0.000 | 0.252 | 0.000 | 0.051 | 0.194 | 0.252 | 0.092 | 0.117 | 0.163 | 0.081 |
| 20 | 0.138 | -0.004 | 0.224 | -0.004 | 0.026 | 0.161 | 0.222 | 0.068 | 0.111 | 0.159 | 0.071 |
| 25 | 0.125 | -0.005 | 0.205 | -0.005 | 0.015 | 0.138 | 0.195 | 0.057 | 0.098 | 0.148 | 0.063 |
| 35 | 0.104 | -0.006 | 0.173 | -0.006 | -0.001 | 0.098 | 0.141 | 0.039 | 0.087 | 0.134 | 0.054 |
| 50 | 0.078 | -0.004 | 0.131 | -0.004 | -0.004 | 0.058 | 0.079 | 0.026 | 0.076 | 0.118 | 0.047 |
| 100 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |

### What the bot's current formula does vs the best response (same field: each opponent folds 80%, i.e. calls top 20%)

Bot formula re-implemented here: all-fold probability 0.80^n, win rate when called = (vs random) - 0.10, one caller (the big blind), icm_margin as given, shove_max ignored.

| config | S | n | correct shove % | bot formula, margin 0 | bot formula, margin 0.2 pts | correct with margin 0.2 |
|---|---|---|---|---|---|---|
| icm8_eq | 6 | 1 | 100 | 100 | 100 | 100 |
| icm8_eq | 6 | 3 | 22 | 42 | 37 | 19 |
| icm8_eq | 6 | 7 | 9 | 12 | 10 | 9 |
| icm8_eq | 10 | 1 | 100 | 98 | 87 | 86 |
| icm8_eq | 10 | 3 | 11 | 25 | 18 | 10 |
| icm8_eq | 10 | 7 | 8 | 10 | 7 | 7 |
| icm6_eq | 6 | 1 | 100 | 100 | 100 | 100 |
| icm6_eq | 6 | 3 | 15 | 32 | 26 | 13 |
| icm6_eq | 10 | 1 | 90 | 90 | 79 | 66 |
| icm6_eq | 10 | 3 | 9 | 14 | 10 | 8 |
| icm4_eq | 6 | 1 | 100 | 100 | 99 | 100 |
| icm4_eq | 6 | 3 | 7 | 7 | 4 | 7 |
| icm4_eq | 10 | 1 | 27 | 53 | 46 | 22 |
| icm4_eq | 10 | 3 | 5 | 3 | 3 | 5 |
| icm3_eq | 6 | 1 | 100 | 100 | 100 | 100 |
| icm3_eq | 10 | 1 | 94 | 90 | 78 | 63 |

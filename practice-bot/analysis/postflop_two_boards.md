# Post-flop strength on two boards: how good is the 0-4 score, and a cheap replacement

Scope: the Pittsburgh variant (three hole cards, two boards, discard one hole card after the turn, each board pays
half). Everything here is **showdown share against random hands that never fold**; see "Limits" at the end for what
that does to the numbers. Nothing in `bot/agent.py` was changed.

## Summary

- The current total score (0-4) ranks hands only roughly. On a fresh sample its correlation with true pot share is
  0.59-0.69 on flop and turn (0.61-0.75 on the river), falling as opponents are added. Inside one score the share
  spread is wide: on the turn heads-up, score 2 covers 0.34-0.64 (10th-90th percentile) and score 4 covers 0.46-0.85.
- Of the hands the current rule bets (score 3 or 4), 16-33% have less than a fair share 1/(N+1) even against random
  hands (table E).
- The replacement `postflop_share` (bucket lookup per board, averaged over boards) reaches correlation 0.88-0.91 and
  cuts mean absolute error from 0.08-0.13 to 0.04-0.07 (table B). It is calibrated within about 0.01 in the middle
  bins and over-predicts by 0.02-0.07 above 0.75 on flop and turn, up to 0.13 three-handed on few hands (table B2).
- Cost: about 4 microseconds per `postflop_share` call for both boards (Python 3.12, this machine), against a
  40 microsecond target.

Where the current score is most wrong (tables C1-C3; shares heads-up unless marked):

| what the score does | measured |
|---|---|
| Low pair = top pair = overpair (all score 1) | chance to win the board on the flop: low pair 0.46, second pair 0.58, top pair 0.65-0.68, overpair 0.68. Three-handed: 0.18 vs 0.34-0.38 |
| One pair on one board, nothing on the other: always "call under 15% pot" | flop share 0.38 with a low pair, 0.53 with top pair; turn 0.32 vs 0.50 |
| Pair on both boards (score 2) regardless of rank | flop: low/second pair on both 0.49 (three-handed 0.20, below fair); top pair or overpair on both 0.70, scoop 47% -- better than the average score-4 hand (0.65) |
| Draws count as nothing (score 0) | flop, board win chance: no draw 0.31, gutshot 0.36, open-ended or flush draw 0.46, combo draw 0.54. Three-handed 0.10 / 0.16 / 0.27 / 0.35. On the turn the gain is small heads-up (0.23 -> 0.29) |
| One pair on a paired board counts as "two pair" (score 2) | it wins like the pair it is; score-4 hands without a straight or better on either board average 0.62-0.65, three-handed 0.33-0.38 |
| Strong on one board, dead on the other (score 2) | share 0.53-0.56 and only 12% chance of winning nothing: a fine hand to call with, but it scoops only 18-23% (4-6% three-handed), so it should not build a big pot multiway |
| Three hole cards counted together | `category(hole + board)` uses all three hole cards; K-K-7 on 7-5-3 is scored two pair, but only two cards are kept (really an overpair) |
| Number of opponents ignored | score 3 on the turn: share 0.59 heads-up, 0.31 three-handed |

## Method

1. Reference (`analysis/postflop/sim.py`, eval7): deal our hand and two boards at the flop, turn or river; 200
   rollouts per situation; three opponents with random three-card hands (the first N are used for N = 1, 2, 3, so the
   three results share rollouts). After the turn cards every player, including us, keeps the two cards that
   maximise the bot's own `_keep_value` summed over both boards (made-hand rank plus flush-draw and straight-draw
   bonuses). Each board pays half; ties split. Recorded: share, scoop (win both outright), neither (lose both).
   River situations start from a turn deal with our discard already made. 143,134 situations in total.
2. The bot's score was recomputed with verbatim copies of `category` / `_has_straight` (`bothelpers.py`).
3. New feature, per board, from the best two-card keep (so three hole cards never combine illegally):
   - made bucket (12): nothing / overcard only / low pair or underpair / second pair / top pair low kicker /
     top pair J+ kicker / overpair / two pair with both hole cards / trips or set / straight / flush / full house+;
   - draw bucket (4, flop and turn only): none / gutshot / open-ended or flush draw / flush + straight draw;
   - texture (3): plain / board paired / board has three of a suit and we have no flush.
   The table maps street x bucket to the chance of winning that board against 1, 2, 3 random hands
   (3 x 144 x 3 numbers, shrunk towards the parent bucket when a cell is thin). Because each board pays half, the
   predicted share is simply the mean of the two board values; no cross-board term is fitted.
4. Fit on seeds 1, 2, 4, 5 (95,322 situations); all accuracy numbers are on seeds 3, 6 (47,812 situations) that
   the table never saw (`analysis/postflop/fit.py`).

## Recommended thresholds (`postflop_plan` in `postflop_patch.py`)

Let `s = postflop_share(hole, boards, n_opp)`, `fair = 1/(n_opp+1)`, and `pot` include the bet we face.

| situation | rule | heads-up | 2 opponents | 3 opponents |
|---|---|---|---|---|
| checked to, bet about 2/3 pot | s >= fair + 0.12 | 0.62 | 0.45 | 0.37 |
| checked to, bet about 1/2 pot | s >= fair + 0.04 | 0.54 | 0.37 | 0.29 |
| facing a bet, raise | s >= fair + 0.25 and s >= call threshold + 0.10 | 0.75 | 0.58 | 0.50 |
| facing a bet b (fraction of the pot before it), call | s >= b/(1+2b) + 0.10 + 0.10*min(b,1) + 0.03*(n_opp-1) | 1/3 pot: 0.33; 1/2: 0.40; 2/3: 0.45; pot: 0.53 | add 0.03 | add 0.06 |
| otherwise | check or fold | | | |

Why these margins: section D gives our share when the one opponent is not random. With a predicted share of
0.55-0.65 we have 0.60 against a random hand, 0.51 against the better half of hands and 0.44 against the best 28%.
So a bet that gets called by the better half needs about 0.60 to be for value (hence fair + 0.12), and a raise that
is only continued against by the best quarter needs about 0.75. For calls, a bettor in the best 28% costs us
0.15-0.18 of share in the middle of the range and one in the best 16% about 0.20; the margin 0.13 (small bet) to
0.20 (pot-sized bet) is that drop. The multiway add-on (0.03 per extra opponent) and the multiway bet thresholds are
judgement: section D was only measured heads-up.

The numbers below are generated by `analysis/postflop/fit.py`.

Train situations: 95322 (seeds (1, 2, 4, 5)). Test situations: 47812 (seeds (3, 6)). 200 rollouts each.

## A. Share by the bot's current total score (all 143134 situations)

| street | N | score | n | mean share | sd | 10th-90th pct | scoop | neither |
|---|---|---|---|---|---|---|---|---|
| flop | 1 | 0 | 9841 | 0.358 | 0.082 | 0.25-0.46 | 0.120 | 0.396 |
| flop | 1 | 1 | 14510 | 0.466 | 0.085 | 0.36-0.58 | 0.186 | 0.254 |
| flop | 1 | 2 | 13249 | 0.548 | 0.102 | 0.41-0.68 | 0.263 | 0.170 |
| flop | 1 | 3 | 7801 | 0.613 | 0.120 | 0.44-0.76 | 0.355 | 0.133 |
| flop | 1 | 4 | 2313 | 0.663 | 0.133 | 0.48-0.83 | 0.426 | 0.105 |
| flop | 2 | 0 | 9841 | 0.209 | 0.068 | 0.13-0.30 | 0.038 | 0.600 |
| flop | 2 | 1 | 14510 | 0.295 | 0.080 | 0.20-0.41 | 0.068 | 0.462 |
| flop | 2 | 2 | 13249 | 0.377 | 0.109 | 0.23-0.52 | 0.112 | 0.346 |
| flop | 2 | 3 | 7801 | 0.439 | 0.135 | 0.25-0.61 | 0.171 | 0.287 |
| flop | 2 | 4 | 2313 | 0.497 | 0.159 | 0.27-0.70 | 0.234 | 0.237 |
| flop | 3 | 0 | 9841 | 0.149 | 0.061 | 0.08-0.23 | 0.018 | 0.698 |
| flop | 3 | 1 | 14510 | 0.213 | 0.071 | 0.13-0.31 | 0.034 | 0.587 |
| flop | 3 | 2 | 13249 | 0.286 | 0.106 | 0.15-0.43 | 0.059 | 0.468 |
| flop | 3 | 3 | 7801 | 0.340 | 0.132 | 0.16-0.51 | 0.095 | 0.403 |
| flop | 3 | 4 | 2313 | 0.399 | 0.162 | 0.17-0.61 | 0.145 | 0.340 |
| turn | 1 | 0 | 5183 | 0.275 | 0.091 | 0.15-0.40 | 0.078 | 0.515 |
| turn | 1 | 1 | 9384 | 0.397 | 0.103 | 0.27-0.54 | 0.135 | 0.335 |
| turn | 1 | 2 | 14817 | 0.498 | 0.113 | 0.34-0.64 | 0.194 | 0.200 |
| turn | 1 | 3 | 11259 | 0.589 | 0.135 | 0.41-0.77 | 0.321 | 0.146 |
| turn | 1 | 4 | 7067 | 0.661 | 0.148 | 0.46-0.85 | 0.418 | 0.103 |
| turn | 2 | 0 | 5183 | 0.139 | 0.058 | 0.07-0.22 | 0.018 | 0.721 |
| turn | 2 | 1 | 9384 | 0.225 | 0.088 | 0.12-0.35 | 0.040 | 0.574 |
| turn | 2 | 2 | 14817 | 0.334 | 0.122 | 0.17-0.49 | 0.071 | 0.386 |
| turn | 2 | 3 | 11259 | 0.408 | 0.152 | 0.20-0.61 | 0.142 | 0.315 |
| turn | 2 | 4 | 7067 | 0.494 | 0.177 | 0.24-0.72 | 0.226 | 0.233 |
| turn | 3 | 0 | 5183 | 0.094 | 0.048 | 0.04-0.16 | 0.008 | 0.803 |
| turn | 3 | 1 | 9384 | 0.149 | 0.072 | 0.07-0.25 | 0.017 | 0.701 |
| turn | 3 | 2 | 14817 | 0.251 | 0.124 | 0.10-0.43 | 0.035 | 0.510 |
| turn | 3 | 3 | 11259 | 0.309 | 0.150 | 0.11-0.51 | 0.074 | 0.439 |
| turn | 3 | 4 | 7067 | 0.395 | 0.182 | 0.14-0.63 | 0.138 | 0.337 |
| river | 1 | 0 | 3869 | 0.172 | 0.117 | 0.03-0.33 | 0.039 | 0.668 |
| river | 1 | 1 | 6151 | 0.327 | 0.132 | 0.17-0.50 | 0.085 | 0.425 |
| river | 1 | 2 | 17624 | 0.463 | 0.128 | 0.28-0.61 | 0.128 | 0.205 |
| river | 1 | 3 | 10791 | 0.595 | 0.146 | 0.39-0.78 | 0.331 | 0.144 |
| river | 1 | 4 | 9275 | 0.714 | 0.151 | 0.51-0.90 | 0.496 | 0.077 |
| river | 2 | 0 | 3869 | 0.048 | 0.067 | 0.00-0.12 | 0.004 | 0.879 |
| river | 2 | 1 | 6151 | 0.148 | 0.105 | 0.04-0.29 | 0.015 | 0.702 |
| river | 2 | 2 | 17624 | 0.310 | 0.146 | 0.10-0.49 | 0.031 | 0.391 |
| river | 2 | 3 | 10791 | 0.401 | 0.174 | 0.15-0.62 | 0.134 | 0.324 |
| river | 2 | 4 | 9275 | 0.545 | 0.203 | 0.26-0.81 | 0.284 | 0.196 |
| river | 3 | 0 | 3869 | 0.019 | 0.046 | 0.00-0.05 | 0.001 | 0.941 |
| river | 3 | 1 | 6151 | 0.078 | 0.078 | 0.01-0.19 | 0.004 | 0.834 |
| river | 3 | 2 | 17624 | 0.238 | 0.155 | 0.04-0.46 | 0.010 | 0.509 |
| river | 3 | 3 | 10791 | 0.295 | 0.175 | 0.06-0.52 | 0.062 | 0.456 |
| river | 3 | 4 | 9275 | 0.437 | 0.219 | 0.13-0.73 | 0.179 | 0.299 |

## B. Accuracy on the fresh (test) sample

`score->mean` is the best the 0-4 score can do: predict the train-sample mean share of its score. `new` is postflop_share.

| street | N | n | corr(score, share) | corr(new, share) | MAE score->mean | MAE new | RMSE score->mean | RMSE new | sd of share |
|---|---|---|---|---|---|---|---|---|---|
| flop | 1 | 15938 | 0.680 | 0.885 | 0.079 | 0.051 | 0.098 | 0.063 | 0.135 |
| flop | 2 | 15938 | 0.643 | 0.894 | 0.080 | 0.047 | 0.102 | 0.060 | 0.133 |
| flop | 3 | 15938 | 0.601 | 0.894 | 0.075 | 0.042 | 0.097 | 0.055 | 0.122 |
| turn | 1 | 15937 | 0.692 | 0.877 | 0.096 | 0.063 | 0.120 | 0.081 | 0.167 |
| turn | 2 | 15937 | 0.646 | 0.892 | 0.101 | 0.057 | 0.129 | 0.077 | 0.169 |
| turn | 3 | 15937 | 0.592 | 0.889 | 0.099 | 0.052 | 0.127 | 0.073 | 0.158 |
| river | 1 | 15937 | 0.750 | 0.912 | 0.111 | 0.066 | 0.138 | 0.085 | 0.208 |
| river | 2 | 15937 | 0.678 | 0.910 | 0.126 | 0.066 | 0.157 | 0.089 | 0.214 |
| river | 3 | 15937 | 0.605 | 0.894 | 0.128 | 0.064 | 0.161 | 0.091 | 0.204 |

Monte Carlo noise in each reference share (200 rollouts) is about 0.02-0.03, a floor on any MAE here.

### B2. Calibration of postflop_share on the test sample, by predicted-share bin

| street | N | predicted bin | n | mean predicted | mean true | MAE | scoop | neither |
|---|---|---|---|---|---|---|---|---|
| flop | 1 | 0.15-0.25 | 22 | 0.229 | 0.217 | 0.032 | 0.040 | 0.575 |
| flop | 1 | 0.25-0.35 | 1878 | 0.311 | 0.320 | 0.047 | 0.095 | 0.446 |
| flop | 1 | 0.35-0.45 | 4146 | 0.402 | 0.405 | 0.048 | 0.141 | 0.328 |
| flop | 1 | 0.45-0.55 | 4609 | 0.501 | 0.502 | 0.052 | 0.217 | 0.213 |
| flop | 1 | 0.55-0.65 | 2959 | 0.595 | 0.591 | 0.050 | 0.305 | 0.129 |
| flop | 1 | 0.65-0.75 | 1811 | 0.688 | 0.677 | 0.055 | 0.421 | 0.071 |
| flop | 1 | 0.75-0.85 | 466 | 0.781 | 0.758 | 0.056 | 0.543 | 0.034 |
| flop | 1 | 0.85-1.00 | 47 | 0.884 | 0.832 | 0.060 | 0.673 | 0.016 |
| flop | 3 | 0.00-0.15 | 3130 | 0.117 | 0.125 | 0.026 | 0.012 | 0.743 |
| flop | 3 | 0.15-0.25 | 6231 | 0.201 | 0.201 | 0.038 | 0.030 | 0.608 |
| flop | 3 | 0.25-0.35 | 3559 | 0.295 | 0.295 | 0.049 | 0.064 | 0.458 |
| flop | 3 | 0.35-0.45 | 1930 | 0.396 | 0.391 | 0.055 | 0.104 | 0.307 |
| flop | 3 | 0.45-0.55 | 853 | 0.498 | 0.475 | 0.058 | 0.150 | 0.191 |
| flop | 3 | 0.55-0.65 | 186 | 0.581 | 0.548 | 0.075 | 0.236 | 0.139 |
| flop | 3 | 0.65-0.75 | 41 | 0.709 | 0.635 | 0.091 | 0.364 | 0.096 |
| turn | 1 | 0.15-0.25 | 718 | 0.219 | 0.223 | 0.060 | 0.054 | 0.592 |
| turn | 1 | 0.25-0.35 | 2369 | 0.304 | 0.315 | 0.060 | 0.087 | 0.449 |
| turn | 1 | 0.35-0.45 | 3379 | 0.407 | 0.409 | 0.059 | 0.144 | 0.323 |
| turn | 1 | 0.45-0.55 | 3634 | 0.503 | 0.505 | 0.062 | 0.200 | 0.190 |
| turn | 1 | 0.55-0.65 | 2819 | 0.600 | 0.598 | 0.060 | 0.295 | 0.105 |
| turn | 1 | 0.65-0.75 | 2049 | 0.694 | 0.683 | 0.073 | 0.423 | 0.063 |
| turn | 1 | 0.75-0.85 | 772 | 0.790 | 0.764 | 0.076 | 0.548 | 0.030 |
| turn | 1 | 0.85-1.00 | 197 | 0.880 | 0.812 | 0.106 | 0.626 | 0.020 |
| turn | 3 | 0.00-0.15 | 5226 | 0.100 | 0.104 | 0.030 | 0.009 | 0.784 |
| turn | 3 | 0.15-0.25 | 3905 | 0.197 | 0.200 | 0.049 | 0.029 | 0.609 |
| turn | 3 | 0.25-0.35 | 2533 | 0.295 | 0.298 | 0.062 | 0.056 | 0.445 |
| turn | 3 | 0.35-0.45 | 2508 | 0.398 | 0.397 | 0.067 | 0.081 | 0.261 |
| turn | 3 | 0.45-0.55 | 1232 | 0.492 | 0.479 | 0.081 | 0.150 | 0.175 |
| turn | 3 | 0.55-0.65 | 324 | 0.591 | 0.558 | 0.109 | 0.253 | 0.125 |
| turn | 3 | 0.65-0.75 | 160 | 0.694 | 0.625 | 0.130 | 0.345 | 0.098 |
| turn | 3 | 0.75-0.85 | 49 | 0.767 | 0.637 | 0.199 | 0.361 | 0.091 |
| river | 1 | 0.00-0.15 | 655 | 0.118 | 0.109 | 0.061 | 0.023 | 0.781 |
| river | 1 | 0.15-0.25 | 1100 | 0.214 | 0.217 | 0.063 | 0.037 | 0.589 |
| river | 1 | 0.25-0.35 | 1411 | 0.291 | 0.287 | 0.066 | 0.056 | 0.472 |
| river | 1 | 0.35-0.45 | 2920 | 0.398 | 0.394 | 0.074 | 0.120 | 0.328 |
| river | 1 | 0.45-0.55 | 3841 | 0.500 | 0.502 | 0.062 | 0.142 | 0.142 |
| river | 1 | 0.55-0.65 | 2591 | 0.606 | 0.609 | 0.068 | 0.313 | 0.100 |
| river | 1 | 0.65-0.75 | 1678 | 0.696 | 0.701 | 0.067 | 0.455 | 0.059 |
| river | 1 | 0.75-0.85 | 1238 | 0.790 | 0.799 | 0.064 | 0.614 | 0.024 |
| river | 1 | 0.85-1.00 | 503 | 0.882 | 0.870 | 0.067 | 0.733 | 0.012 |
| river | 3 | 0.00-0.15 | 5733 | 0.060 | 0.057 | 0.029 | 0.003 | 0.874 |
| river | 3 | 0.15-0.25 | 2398 | 0.193 | 0.195 | 0.061 | 0.018 | 0.609 |
| river | 3 | 0.25-0.35 | 2524 | 0.297 | 0.296 | 0.080 | 0.034 | 0.418 |
| river | 3 | 0.35-0.45 | 3386 | 0.395 | 0.400 | 0.088 | 0.051 | 0.223 |
| river | 3 | 0.45-0.55 | 904 | 0.496 | 0.515 | 0.101 | 0.198 | 0.158 |
| river | 3 | 0.55-0.65 | 542 | 0.590 | 0.596 | 0.113 | 0.307 | 0.111 |
| river | 3 | 0.65-0.75 | 310 | 0.695 | 0.681 | 0.124 | 0.430 | 0.074 |
| river | 3 | 0.75-0.85 | 140 | 0.773 | 0.714 | 0.158 | 0.463 | 0.060 |

### B3. MAE inside each bot-score bucket (test sample, N=1 and N=3)

| street | N | score | n | mean true | MAE score->mean | MAE new |
|---|---|---|---|---|---|---|
| flop | 1 | 0 | 3303 | 0.357 | 0.066 | 0.052 |
| flop | 1 | 1 | 4894 | 0.467 | 0.070 | 0.046 |
| flop | 1 | 2 | 4395 | 0.547 | 0.083 | 0.050 |
| flop | 1 | 3 | 2609 | 0.616 | 0.096 | 0.058 |
| flop | 1 | 4 | 737 | 0.666 | 0.104 | 0.060 |
| flop | 3 | 0 | 3303 | 0.149 | 0.048 | 0.030 |
| flop | 3 | 1 | 4894 | 0.214 | 0.058 | 0.036 |
| flop | 3 | 2 | 4395 | 0.286 | 0.088 | 0.045 |
| flop | 3 | 3 | 2609 | 0.342 | 0.108 | 0.056 |
| flop | 3 | 4 | 737 | 0.401 | 0.126 | 0.067 |
| turn | 1 | 0 | 1789 | 0.278 | 0.076 | 0.066 |
| turn | 1 | 1 | 3119 | 0.396 | 0.084 | 0.057 |
| turn | 1 | 2 | 4924 | 0.497 | 0.088 | 0.056 |
| turn | 1 | 3 | 3738 | 0.590 | 0.111 | 0.070 |
| turn | 1 | 4 | 2367 | 0.663 | 0.120 | 0.074 |
| turn | 3 | 0 | 1789 | 0.095 | 0.038 | 0.027 |
| turn | 3 | 1 | 3119 | 0.149 | 0.058 | 0.036 |
| turn | 3 | 2 | 4924 | 0.251 | 0.103 | 0.050 |
| turn | 3 | 3 | 3738 | 0.312 | 0.126 | 0.063 |
| turn | 3 | 4 | 2367 | 0.399 | 0.146 | 0.082 |
| river | 1 | 0 | 1306 | 0.172 | 0.097 | 0.070 |
| river | 1 | 1 | 2082 | 0.327 | 0.110 | 0.066 |
| river | 1 | 2 | 5840 | 0.462 | 0.102 | 0.064 |
| river | 1 | 3 | 3609 | 0.594 | 0.122 | 0.070 |
| river | 1 | 4 | 3100 | 0.718 | 0.121 | 0.066 |
| river | 3 | 0 | 1306 | 0.020 | 0.025 | 0.017 |
| river | 3 | 1 | 2082 | 0.078 | 0.061 | 0.032 |
| river | 3 | 2 | 5840 | 0.237 | 0.134 | 0.063 |
| river | 3 | 3 | 3609 | 0.294 | 0.152 | 0.075 |
| river | 3 | 4 | 3100 | 0.442 | 0.177 | 0.096 |

## C. Where the 0-4 score is wrong (all situations)

### C1. Per-board chance to win that board, by made-hand bucket (draws and textures pooled)

| bucket | bot's board score | flop N=1 | flop N=3 | turn N=1 | turn N=3 | river N=1 | river N=3 |
|---|---|---|---|---|---|---|---|
| 0 nothing | 0 | 0.315 (n=13091) | 0.129 (n=13091) | 0.236 (n=11096) | 0.079 (n=11096) | 0.123 (n=12072) | 0.006 (n=12072) |
| 1 overcard only | 0 | 0.381 (n=14385) | 0.163 (n=14385) | 0.297 (n=9414) | 0.100 (n=9414) | 0.221 (n=5945) | 0.019 (n=5945) |
| 2 low pair | 1 (2 if board paired) | 0.457 (n=10064) | 0.177 (n=10064) | 0.418 (n=14029) | 0.121 (n=14029) | 0.394 (n=15202) | 0.070 (n=15202) |
| 3 second pair | 1 (2 if board paired) | 0.577 (n=9402) | 0.257 (n=9402) | 0.567 (n=7626) | 0.224 (n=7626) | 0.588 (n=5833) | 0.210 (n=5833) |
| 4 top pair, low kicker | 1 (2 if board paired) | 0.648 (n=3640) | 0.337 (n=3640) | 0.633 (n=2954) | 0.303 (n=2954) | 0.672 (n=2987) | 0.310 (n=2987) |
| 5 top pair, J+ kicker | 1 (2 if board paired) | 0.684 (n=3698) | 0.377 (n=3698) | 0.672 (n=3124) | 0.346 (n=3124) | 0.697 (n=1703) | 0.352 (n=1703) |
| 6 overpair | 1 (2 if board paired) | 0.682 (n=2438) | 0.366 (n=2438) | 0.681 (n=1817) | 0.358 (n=1817) | 0.692 (n=1362) | 0.349 (n=1362) |
| 7 two pair | 2 | 0.754 (n=3218) | 0.490 (n=3218) | 0.732 (n=5483) | 0.445 (n=5483) | 0.745 (n=5139) | 0.446 (n=5139) |
| 8 trips/set | 2 | 0.877 (n=2317) | 0.708 (n=2317) | 0.854 (n=3001) | 0.661 (n=3001) | 0.846 (n=3145) | 0.629 (n=3145) |
| 9 straight | 2 | 0.850 (n=688) | 0.653 (n=688) | 0.844 (n=2374) | 0.646 (n=2374) | 0.865 (n=3890) | 0.670 (n=3890) |
| 10 flush | 2 | 0.898 (n=303) | 0.746 (n=303) | 0.874 (n=1383) | 0.698 (n=1383) | 0.869 (n=3139) | 0.688 (n=3139) |
| 11 full house+ | 2 | 0.948 (n=308) | 0.876 (n=308) | 0.923 (n=1245) | 0.820 (n=1245) | 0.910 (n=3129) | 0.786 (n=3129) |

### C2. Value of a draw on a board where the bot scores 0 (made bucket 0 or 1), chance to win that board

| draw | flop N=1 | flop N=3 | turn N=1 | turn N=3 |
|---|---|---|---|---|
| no draw | 0.306 (n=16090) | 0.097 (n=16090) | 0.232 (n=7029) | 0.040 (n=7029) |
| gutshot | 0.361 (n=5993) | 0.162 (n=5993) | 0.242 (n=5930) | 0.073 (n=5930) |
| open-ended or flush draw | 0.458 (n=4766) | 0.269 (n=4766) | 0.294 (n=5785) | 0.131 (n=5785) |
| flush + straight draw | 0.539 (n=627) | 0.350 (n=627) | 0.362 (n=1766) | 0.196 (n=1766) |

### C3. Same total score, different hands (flop and turn, share of pot)

| street | N | bot score | make-up | n | mean share | scoop | neither |
|---|---|---|---|---|---|---|---|
| flop | 1 | 0 | flush + straight draw | 382 | 0.433 | 0.163 | 0.296 |
| flop | 1 | 0 | gutshot only | 3111 | 0.352 | 0.115 | 0.403 |
| flop | 1 | 0 | no pair, no draw | 3529 | 0.326 | 0.105 | 0.444 |
| flop | 1 | 0 | open-ended or flush draw | 2819 | 0.395 | 0.139 | 0.343 |
| flop | 1 | 1 | low pair, other board dead | 3447 | 0.382 | 0.117 | 0.350 |
| flop | 1 | 1 | low pair, other board dead + strong draw | 1333 | 0.445 | 0.169 | 0.278 |
| flop | 1 | 1 | second pair, other dead | 3414 | 0.450 | 0.170 | 0.269 |
| flop | 1 | 1 | second pair, other dead + strong draw | 1430 | 0.493 | 0.213 | 0.229 |
| flop | 1 | 1 | top pair, other dead | 3583 | 0.528 | 0.235 | 0.178 |
| flop | 1 | 1 | top pair, other dead + strong draw | 1303 | 0.546 | 0.260 | 0.171 |
| flop | 1 | 2 | low/second pair on both | 3804 | 0.492 | 0.234 | 0.251 |
| flop | 1 | 2 | top pair/overpair on both | 1093 | 0.699 | 0.471 | 0.076 |
| flop | 1 | 2 | two pair+ on one board, dead on other | 4460 | 0.562 | 0.230 | 0.112 |
| flop | 1 | 4 | no straight-or-better on either (two pair, trips, or one pair + paired board) | 1965 | 0.649 | 0.411 | 0.118 |
| flop | 1 | 4 | straight or better on both | 16 | 0.830 | 0.658 | 0.014 |
| flop | 3 | 0 | flush + straight draw | 382 | 0.235 | 0.038 | 0.551 |
| flop | 3 | 0 | gutshot only | 3111 | 0.142 | 0.016 | 0.707 |
| flop | 3 | 0 | no pair, no draw | 3529 | 0.108 | 0.011 | 0.777 |
| flop | 3 | 0 | open-ended or flush draw | 2819 | 0.198 | 0.027 | 0.610 |
| flop | 3 | 1 | low pair, other board dead | 3447 | 0.147 | 0.015 | 0.700 |
| flop | 3 | 1 | low pair, other board dead + strong draw | 1333 | 0.223 | 0.037 | 0.570 |
| flop | 3 | 1 | second pair, other dead | 3414 | 0.188 | 0.025 | 0.629 |
| flop | 3 | 1 | second pair, other dead + strong draw | 1430 | 0.249 | 0.047 | 0.529 |
| flop | 3 | 1 | top pair, other dead | 3583 | 0.253 | 0.042 | 0.516 |
| flop | 3 | 1 | top pair, other dead + strong draw | 1303 | 0.295 | 0.066 | 0.458 |
| flop | 3 | 2 | low/second pair on both | 3804 | 0.198 | 0.036 | 0.626 |
| flop | 3 | 2 | top pair/overpair on both | 1093 | 0.392 | 0.141 | 0.346 |
| flop | 3 | 2 | two pair+ on one board, dead on other | 4460 | 0.358 | 0.061 | 0.325 |
| flop | 3 | 4 | no straight-or-better on either (two pair, trips, or one pair + paired board) | 1965 | 0.376 | 0.132 | 0.373 |
| flop | 3 | 4 | straight or better on both | 16 | 0.671 | 0.411 | 0.071 |
| turn | 1 | 0 | flush + straight draw | 773 | 0.310 | 0.091 | 0.464 |
| turn | 1 | 0 | gutshot only | 1621 | 0.257 | 0.071 | 0.542 |
| turn | 1 | 0 | no pair, no draw | 648 | 0.261 | 0.079 | 0.538 |
| turn | 1 | 0 | open-ended or flush draw | 2141 | 0.280 | 0.077 | 0.505 |
| turn | 1 | 1 | low pair, other board dead | 2167 | 0.318 | 0.083 | 0.440 |
| turn | 1 | 1 | low pair, other board dead + strong draw | 2464 | 0.346 | 0.100 | 0.403 |
| turn | 1 | 1 | second pair, other dead | 1062 | 0.423 | 0.148 | 0.298 |
| turn | 1 | 1 | second pair, other dead + strong draw | 1275 | 0.422 | 0.153 | 0.305 |
| turn | 1 | 1 | top pair, other dead | 1190 | 0.499 | 0.197 | 0.196 |
| turn | 1 | 1 | top pair, other dead + strong draw | 1183 | 0.494 | 0.203 | 0.213 |
| turn | 1 | 2 | low/second pair on both | 2974 | 0.457 | 0.207 | 0.293 |
| turn | 1 | 2 | top pair/overpair on both | 473 | 0.693 | 0.470 | 0.086 |
| turn | 1 | 2 | two pair+ on one board, dead on other | 6897 | 0.526 | 0.176 | 0.127 |
| turn | 1 | 4 | no straight-or-better on either (two pair, trips, or one pair + paired board) | 4516 | 0.624 | 0.382 | 0.137 |
| turn | 1 | 4 | straight or better on both | 312 | 0.790 | 0.578 | 0.023 |
| turn | 3 | 0 | flush + straight draw | 773 | 0.137 | 0.014 | 0.727 |
| turn | 3 | 0 | gutshot only | 1621 | 0.073 | 0.005 | 0.842 |
| turn | 3 | 0 | no pair, no draw | 648 | 0.051 | 0.003 | 0.882 |
| turn | 3 | 0 | open-ended or flush draw | 2141 | 0.108 | 0.009 | 0.776 |
| turn | 3 | 1 | low pair, other board dead | 2167 | 0.084 | 0.005 | 0.821 |
| turn | 3 | 1 | low pair, other board dead + strong draw | 2464 | 0.130 | 0.013 | 0.737 |
| turn | 3 | 1 | second pair, other dead | 1062 | 0.144 | 0.013 | 0.708 |
| turn | 3 | 1 | second pair, other dead + strong draw | 1275 | 0.173 | 0.024 | 0.661 |
| turn | 3 | 1 | top pair, other dead | 1190 | 0.211 | 0.024 | 0.582 |
| turn | 3 | 1 | top pair, other dead + strong draw | 1183 | 0.227 | 0.036 | 0.564 |
| turn | 3 | 2 | low/second pair on both | 2974 | 0.146 | 0.023 | 0.716 |
| turn | 3 | 2 | top pair/overpair on both | 473 | 0.369 | 0.131 | 0.385 |
| turn | 3 | 2 | two pair+ on one board, dead on other | 6897 | 0.329 | 0.037 | 0.353 |
| turn | 3 | 4 | no straight-or-better on either (two pair, trips, or one pair + paired board) | 4516 | 0.334 | 0.106 | 0.430 |
| turn | 3 | 4 | straight or better on both | 312 | 0.600 | 0.305 | 0.106 |

## D. Share against a stronger-than-random opponent (N=1, test sample)

Opponent strength = its keep-value at the turn (hand type 0-8 plus rank fraction plus draw bonus, summed over the two boards). 
Columns: our share when the single opponent's value is at least T; the header gives how often a random hand reaches T.


flop: random opponent reaches T=2/3/4/5 in 85% / 52% / 28% / 16% of deals

| predicted bin | n | vs random | vs T>=2 | vs T>=3 | vs T>=4 | vs T>=5 |
|---|---|---|---|---|---|---|
| 0.15-0.25 | 22 | 0.217 | 0.201 | 0.164 | 0.146 | 0.147 |
| 0.25-0.35 | 1878 | 0.320 | 0.284 | 0.235 | 0.205 | 0.190 |
| 0.35-0.45 | 4146 | 0.405 | 0.374 | 0.324 | 0.282 | 0.261 |
| 0.45-0.55 | 4609 | 0.502 | 0.469 | 0.411 | 0.353 | 0.323 |
| 0.55-0.65 | 2959 | 0.591 | 0.563 | 0.509 | 0.443 | 0.407 |
| 0.65-0.75 | 1811 | 0.677 | 0.648 | 0.585 | 0.502 | 0.460 |
| 0.75-0.85 | 466 | 0.758 | 0.739 | 0.686 | 0.602 | 0.557 |
| 0.85-1.00 | 47 | 0.832 | 0.818 | 0.782 | 0.726 | 0.672 |

turn: random opponent reaches T=2/3/4/5 in 85% / 52% / 28% / 16% of deals

| predicted bin | n | vs random | vs T>=2 | vs T>=3 | vs T>=4 | vs T>=5 |
|---|---|---|---|---|---|---|
| 0.15-0.25 | 718 | 0.223 | 0.193 | 0.158 | 0.136 | 0.123 |
| 0.25-0.35 | 2369 | 0.315 | 0.286 | 0.246 | 0.214 | 0.196 |
| 0.35-0.45 | 3379 | 0.409 | 0.371 | 0.312 | 0.264 | 0.242 |
| 0.45-0.55 | 3634 | 0.505 | 0.475 | 0.416 | 0.349 | 0.313 |
| 0.55-0.65 | 2819 | 0.598 | 0.568 | 0.509 | 0.445 | 0.409 |
| 0.65-0.75 | 2049 | 0.683 | 0.655 | 0.590 | 0.501 | 0.459 |
| 0.75-0.85 | 772 | 0.764 | 0.745 | 0.693 | 0.621 | 0.571 |
| 0.85-1.00 | 197 | 0.812 | 0.799 | 0.759 | 0.699 | 0.645 |

river: random opponent reaches T=2/3/4/5 in 85% / 52% / 28% / 16% of deals

| predicted bin | n | vs random | vs T>=2 | vs T>=3 | vs T>=4 | vs T>=5 |
|---|---|---|---|---|---|---|
| 0.00-0.15 | 655 | 0.109 | 0.085 | 0.065 | 0.064 | 0.064 |
| 0.15-0.25 | 1100 | 0.217 | 0.181 | 0.138 | 0.122 | 0.117 |
| 0.25-0.35 | 1411 | 0.287 | 0.254 | 0.205 | 0.168 | 0.158 |
| 0.35-0.45 | 2920 | 0.394 | 0.353 | 0.291 | 0.234 | 0.214 |
| 0.45-0.55 | 3841 | 0.502 | 0.476 | 0.430 | 0.378 | 0.343 |
| 0.55-0.65 | 2591 | 0.609 | 0.573 | 0.501 | 0.427 | 0.387 |
| 0.65-0.75 | 1678 | 0.701 | 0.669 | 0.592 | 0.499 | 0.455 |
| 0.75-0.85 | 1238 | 0.799 | 0.779 | 0.715 | 0.617 | 0.553 |
| 0.85-1.00 | 503 | 0.870 | 0.858 | 0.814 | 0.745 | 0.690 |

## E. How often each rule puts money in badly or folds a good hand (test sample, share vs random hands)

`old bets` = score >= 3; `new bets` = predicted share >= 1/(N+1) + 0.12. `old gives up` = score <= 1; `new gives up` = predicted share < 1/(N+1) - 0.05.

| street | N | old bets: % of hands | of those, true share < 1/(N+1) | new bets: % of hands | of those, true share < 1/(N+1) | old gives up: % | of those, true share >= 1/(N+1)+0.05 | new gives up: % | of those, true share >= 1/(N+1)+0.05 |
|---|---|---|---|---|---|---|---|---|---|
| flop | 1 | 21% | 16% | 19% | 1% | 51% | 11% | 38% | 1% |
| flop | 2 | 21% | 21% | 19% | 1% | 51% | 9% | 39% | 1% |
| flop | 3 | 21% | 25% | 17% | 1% | 51% | 8% | 38% | 0% |
| turn | 1 | 38% | 21% | 24% | 4% | 31% | 5% | 41% | 2% |
| turn | 2 | 38% | 26% | 25% | 4% | 31% | 3% | 43% | 1% |
| turn | 3 | 38% | 31% | 24% | 5% | 31% | 2% | 46% | 1% |
| river | 1 | 42% | 18% | 28% | 3% | 21% | 3% | 38% | 3% |
| river | 2 | 42% | 26% | 26% | 6% | 21% | 2% | 43% | 2% |
| river | 3 | 42% | 33% | 29% | 9% | 21% | 1% | 46% | 2% |

## Limits and what is not verified

- **Opponents are random hands that never fold.** Every share in sections A-C and E, and the table inside
  `postflop_patch.py`, is against random three-card hands taken to showdown. A real opponent who bets, calls or
  raises holds better than random, so every share is too high for us once money goes in. Section D measures the size
  of that for one opponent: against the better half of hands a middling share drops by about 0.09, against the best
  ~28% by about 0.15-0.18, against the best ~16% by about 0.20. The margins in `postflop_plan` come from those drops.
  Which slice a real bettor is in is a guess; multiway drops were not measured.
- Numbers affected by this: all "mean share" columns, the fair-share comparisons in section E, and the thresholds.
  Not affected: the ranking of hands (top pair above bottom pair, draws above nothing), which is what the
  correlation measures, although the ranking against strong ranges will differ somewhat (draws and sets hold up
  better than one pair).
- Share is showdown share with no further betting. It ignores chips won or lost on later streets, fold equity,
  position, stack depth and tournament-points (ICM) effects. A draw's share is only realised if it gets to showdown.
- The discard rule used for all players is the bot's own (`_keep_value` logic re-implemented with eval7). Opponents
  with a different discard rule change the numbers slightly.
- The feature takes the best made bucket and the best draw bucket over the three two-card keeps, per board
  independently. A hand that needs different cards on each board (for example A-A-K with an ace on one board and a
  pair of kings on the other) is rated as if it kept both; on the turn this overstates it. It shows up as the
  over-prediction in the top predicted bins of table B2 (turn heads-up: predicted 0.88, true 0.81).
- N above 3 is not simulated; `postflop_share` extrapolates geometrically from N=2 to N=3 values. Unverified.
- Kicker is only used for top pair (J or better). Flush rank (nut or not), set versus trips, and straight draws on
  paired or three-suited boards are folded into coarse buckets; cells with few samples are shrunk to their parent
  (made bucket + draw, then made bucket), shrink weight 20 samples.
- Each reference share is a 200-rollout estimate (noise about 0.02-0.03); part of every MAE is that noise.
- `postflop_plan` thresholds were derived on paper from pot odds plus the section D drops. They were NOT tested in
  play against the tournament field or in the local simulator, and the patch is not wired into `bot/agent.py`.
- Timing was measured on this machine with Python 3.12 while other jobs were running; the tournament machine may differ.

## Files

- `analysis/postflop_patch.py` -- `board_strength`, `postflop_share`, `postflop_plan`, table, test and timing
  (`python analysis/postflop_patch.py`). Measured: about 4 microseconds per `postflop_share` call (both boards),
  slowest single call about 6 microseconds; importing the module (straight table + lookup table) takes about 20 ms, once. Isolated calls occasionally spiked to 20-40 microseconds while other jobs were running.
- `analysis/postflop/sim.py` (reference Monte Carlo), `fit.py` (fit + tables + writes the patch),
  `patch_template.py`, `bothelpers.py`, `check.py` (bucket vs eval7 on 40,000 river hands: no disagreements),
  `sim_1..6.jsonl` (raw situations), `results.md`, `table.json`.

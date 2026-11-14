# Post-flop strength on two boards: how good is the 0-4 score, and a cheap replacement

Scope: the Pittsburgh variant (three hole cards, two boards, discard one hole card after the turn, each board pays
half). Everything here is **showdown share against random hands that never fold**; see "Limits" at the end for what
that does to the numbers. Nothing in `bot/agent.py` was changed.

## Summary

- The current total score (0-4) ranks hands only roughly. On a fresh sample its correlation with true pot share is
  0.60-0.69 on flop and turn (0.61-0.75 on the river), falling as opponents are added. Inside one score the share
  spread is wide: on the turn heads-up, score 2 covers 0.34-0.64 (10th-90th percentile) and score 4 covers 0.46-0.85.
- Of the hands the current rule bets (score 3 or 4), 16-33% have less than a fair share 1/(N+1) even against random
  hands (table E).
- The replacement `postflop_share` (bucket lookup per board, averaged over boards) reaches correlation 0.88-0.91 and
  cuts mean absolute error from 0.08-0.13 to 0.04-0.07 (table B). It is calibrated within about 0.01 in the middle
  bins and over-predicts by 0.03-0.06 above 0.75 (table B2).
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


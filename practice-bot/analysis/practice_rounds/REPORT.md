# Practice rounds: what the hand histories show

my teammate's session, build machine, 2026-11-12. All numbers come from code (`analyze.py`,
`short_stack_calls.py`), not from reading logs. Downloads are in `~/work/histories/` (not in
git: 44 MB per round); every hand row in `out/*_hands.csv` there is tagged with round and bot.

Download route: `GET <site>/api/teams/<team>/tournaments/<tournament>/hands` (tournament IDs
from `/api/competitions/<competition>/tournaments`).

## Practice 1, bot v6 (upload 46df30b4)

| Measure | Value | From |
|---|---|---|
| Points per table | 17.54 ± 0.39, rank 17 of 82 active teams (median 14.2, best 23.7) | 2,500 scored tables |
| Finish places 1-8 | 19.8%, 16.6%, 13.4%, 9.4%, 8.2%, 9.9%, 10.7%, 12.0% | same |
| Failed decisions | 0 of 386,694 (site health) and 0 in the file | all tables |

Per-hand sections use the first 94 tables (10,111 hands dealt to us).

**Where chips and points go.** Folding before the flop costs 1,182 points over the sample
(7,116 hands); pots won without a showdown bring back 1,637; showdowns +136; folding after
the flop −217. By blind level the bot is flat or ahead at every level except 250 (−63 points,
976 hands), which is inside the noise.

**Largest recurring losing lines** (points, 10,111 hands):

| Line | Hands | Points per hand | Total |
|---|---|---|---|
| Fold to a raise, 10 big blinds or less | 427 | −0.83 | −356 |
| Fold to a raise, 10-20 big blinds | 665 | −0.45 | −299 |
| Fold to a raise, 20-40 big blinds | 896 | −0.23 | −207 |
| Open shove at 10 or less, called (showdown) | 126 | −1.03 | −130 |
| Open raise then fold before the flop, 20-40 | 113 | −1.04 | −118 |

The shove and open-raise lines are net winners once the uncontested pots are added (open
shove at 10 or less: +236 over 324 hands). The fold-to-raise lines have no winning side.

**Discards** (932 replayed, 200 samples each, opponents weighted towards hands that fit
the boards): v6's discard is the simulation's best keep in 85% of hands. The best keep
(picked on half the samples, scored on the other half) gains +0.009 ± 0.001 of the pot,
0.015 big blinds per hand dealt. The table method in `../dbp_discard` gains +0.003 ± 0.0015
over v6. The engine default (lowest card) is 0.039 worse than v6. The discard is not where
the points are.

## The one change: put chips in more often when short and facing a raise

All 2,500 tables, hands where we held 12 big blinds or less and faced a raise, grouped by
our starting hand (top x% by v6's own table):

| Facing | Hand | Folded | Went in | Points when in | Points when folded |
|---|---|---|---|---|---|
| all-in | top 5-10% | 203 | 267 | +0.49 ± 0.38 | −0.62 ± 0.10 |
| all-in | 10-15% | 280 | 178 | +0.67 ± 0.42 | −0.54 ± 0.11 |
| all-in | 15-20% | 338 | 168 | +0.05 ± 0.46 | −0.78 ± 0.06 |
| all-in | 20-30% | 763 | 267 | −0.23 ± 0.33 | −0.82 ± 0.05 |
| all-in | 30-50% | 1,724 | 292 | −0.47 ± 0.26 | −0.87 ± 0.03 |
| raise | 5-10% | 266 | 135 | +1.07 ± 0.35 | −0.39 ± 0.06 |
| raise | 10-15% | 335 | 76 | +0.48 ± 0.40 | −0.31 ± 0.06 |
| raise | 15-20% | 347 | 57 | +0.58 ± 0.57 | −0.45 ± 0.05 |

In every row going in did better than folding, and the bot folds 43% of its top 5-10% hands
to an all-in. In this variant the bot has no range table for three cards, so it uses
`eq - call_discount` with `call_discount = 0.14`, a hold'em figure. Two boards pull win
rates towards 50%, so that discount is too large here.

**Recommendation:** lower `call_discount` (all styles) from 0.14 to about 0.08. It is one
`Style` constant, no new logic.

Size, if the gaps above held for the hands now folded: about 1,770 folds in the top 5-20%
at roughly +1 point each over 2,500 tables, or +0.7 points per table. That is an upper
estimate.

## What is not established

- The fold and go-in groups differ in more than cards (the bot goes in when the price is
  better), so the gap overstates what the marginal hand would earn. This is a pointer from
  one round, not a measured gain.
- No local test can confirm it: the lab's opponents are not this field. Validate on a
  practice round: upload the change before the final practice round and compare points per
  table and the same table with v6's 17.54 ± 0.39 (a 1-point gain is about 1.8 standard
  errors at 2,500 tables per round, so one round can support it but not prove it).
- The final practice round is kept out of all analysis here as the validation set.
- Opponent holdings in the discard replay are simulated, not observed.

## Rerun for a new round

    python3.12 analyze.py ~/work/histories/FILE.jsonl.gz --round practice2 --bot v6 \
        --csv ~/work/histories/out/practice2_v6_hands.csv --json practice2_v6.json
    ~/work/starter-kit/.venv/bin/python short_stack_calls.py ~/work/histories/FILE.jsonl.gz ~/work/bots/v6 12

---

# Practice 2, bot v7 (upload c88d7763), added 18:50

Same code, same settings (`--hands 10000 --sims 200`); placement from all 5,000 scored tables.

| Measure | Practice 1, v6 | Practice 2, v7 |
|---|---|---|
| Points per table | 17.54 ± 0.39 (2,500 tables) | 16.22 ± 0.27 (5,000 tables) |
| Rank among active teams | 17 of 82 | 28 of 100 |
| Field median / best | 14.2 / 23.7 | 13.5 / 23.3 |
| Places 1, 2, 3 | 19.8%, 16.6%, 13.4% | 17.5%, 15.8%, 13.7% |
| Failed decisions | 0 of 386,694 | 0 of 470,379 |

v7 scored 1.32 points lower than v6 (standard error of the difference 0.47, about 2.8). The
two rounds had different fields (18 more teams in practice 2), so this is not a paired test
and does not prove v7 is the weaker bot. It is evidence against v7 being better.

**v7's three styles** (by seat number modulo 3, all 5,000 tables): baseline 15.83 ± 0.43,
aggressive 16.38 ± 0.45, wide 16.56 ± 0.56. All within noise of each other.

**By preflop line, 10,000-hand samples** (points per hand; share of hands):

| Line | Practice 1, v6 | Practice 2, v7 |
|---|---|---|
| Open raise | +0.28 (20.4%) | +0.24 (22.1%) |
| Open shove | +0.69 (4.0%) | +0.25 (4.1%) |
| Re-raise | +1.17 (1.0%) | +0.67 (2.6%) |
| Call a raise | +0.47 (2.0%) | +0.23 (0.9%) |
| Call an all-in | +1.70 (0.6%) | +1.68 (0.2%) |
| Fold to a raise | −0.26 (36.7%) | −0.19 (36.6%) |

v7 re-raises 2.6 times as often and each re-raise earns less, but the line's total went up
(+123 to +173 points per 10,000 hands). v7 calls raises and all-ins less than half as often
as v6 did; those were profitable lines in both rounds.

**By street and blind level:** as in practice 1, uncontested pots carry the result (+1,541
points), folds before the flop cost 901 and folds after the flop 289. Level 1 (big blind 20)
was v7's best level (+222 points); nothing else stands out of the noise.

**Largest losing lines:** fold to a raise at 10-20 big blinds (−270 over 637 hands), open
shove at 10 or less when called (−206 over 121), fold to a raise at 10 or less (−189 over 299).

**Discards:** 1,066 replayed. Best keep in 83% of hands; possible gain +0.0096 ± 0.0012 of
the pot (0.047 big blinds per hand dealt). Table method +0.004 ± 0.0014 over v7's. Same
conclusion as practice 1.

## The short-stack call table repeated

12 big blinds or less, facing a raise, all 5,000 tables:

| Facing | Hand | Folded | Went in | Points when in | Points when folded |
|---|---|---|---|---|---|
| all-in | top 5-10% | 347 | 405 | +0.62 ± 0.30 | −0.72 ± 0.09 |
| all-in | 10-15% | 480 | 251 | +1.10 ± 0.37 | −0.63 ± 0.07 |
| all-in | 15-20% | 560 | 216 | +0.49 ± 0.38 | −0.73 ± 0.05 |
| all-in | 20-30% | 1,355 | 243 | +0.56 ± 0.33 | −0.78 ± 0.03 |
| all-in | 30-50% | 2,825 | 302 | −0.15 ± 0.25 | −0.77 ± 0.02 |
| raise | 5-10% | 484 | 205 | +1.19 ± 0.25 | −0.43 ± 0.04 |

Same sign in every row as practice 1, on a different field and twice the sample. `call_discount`
is still 0.14 in v7. The recommendation stands and is now supported by two rounds: lower
`call_discount` to about 0.08. The selection caveat is unchanged (hands the bot chose to
play were in better spots), so the size remains an upper estimate of about 0.7 points per table.

## Open question for the owner of the bot

v6 or v7 for round 1. The only evidence is unpaired: v6 17.54 ± 0.39, v7 16.22 ± 0.27 on a
larger field. A paired local test does not settle it either, because local opponents are not
this field. Practice 3 onwards has not been looked at and stays the validation set.

---

# Paired test and upload, 19:14

**Uploaded: `bot-v6-cd08.zip` (30d2fa12), active at 19:13:55.** It is the uploaded v6 zip with
one change: facing an all-in with 12 big blinds or less, the win-rate discount is 0.08
instead of 0.14 (`SHORT_CALL_BB`, `SHORT_CALL_DISCOUNT` in `agent.py`). Nothing else differs.

Paired test (`paired.py`, `summary.py`): the same tables played twice, once with v6 in the
hero seat and once with the candidate; seed, seats and the seven opponents identical
(two v6, two v7, v5, a maniac, a calling station). 1,519 paired tables.

| | v6 | v6 + discount 0.08 |
|---|---|---|
| Points per table | 15.49 | 16.53 |
| Short all-in spots: went in | 24.9% | 44.6% |
| Finishes 5th-8th | 34.2% | 35.0% |
| Exceptions / illegal actions | 0 / 0 | 0 / 0 |
| Decisions over 1 ms (loaded machine) | 701 | 709 |

Paired difference **+1.04 ± 0.32 points per table (3.2 standard errors)**. Busting rose
0.8 points of share while points rose, so the gain comes from more wins and seconds. An
earlier run on a slightly different base (the v6 folder, not the uploaded zip) gave +1.40 ±
0.37 on 1,005 tables. The opponents are local bots, not the real field.

Not uploaded: aggressive-only and wide-only versions, 312 paired tables each against the
candidate: +0.45 ± 1.03 and +0.99 ± 1.05, inside the noise.

Practice 3 (v6, 10,000 tables): 14.94 ± 0.18, rank 38 of 105. Practice 4 (v8): 12.78 ± 0.37,
rank 56 of 107. The short-stack call table repeats in practice 3 (going in beat folding in
every bucket above the top 15%).

---

# Round 1 (bot v6-cd08) and the field, 19:30

Round 1 (weight 1x, 20,000 tables): **13.07 ± 0.24**, rank 54 of 109, median 13.0, best 21.0.
Places 1-8: 11.3, 15.3, 14.1, 12.0, 11.8, 11.4, 11.6, 12.5%. 0 missed decisions of 2,654,285.
First 500 tables of the supplied file (477 scored): 12.91 ± 0.79, the same as the full round.

What the field does (`field.py`, `profile.py`; preflop habits by team, round 1 first 500 tables / practice 3):

| | Top quartile | Others | Us (v6 / v6-cd08) |
|---|---|---|---|
| Fold to a raise | 77% / 77% | 80% / 78% | 90% / 91% |
| Re-raise when facing a raise | 8.4% / 8.6% | 6.4% / 6.5% | 3.7% / 3.6% |
| All-in per hand | 6.9% / 8.0% | 5.3% / 4.8% | 4.6% / 5.2% |
| Open raise when first in | 38% / 38% | 31% / 28% | 40% / 42% |

Across other teams, points correlate with all-in rate (+0.77 in practice 3), open rate (+0.66)
and calling (-0.37). We open as often as the leaders; we fold to raises and shove less.

Tests before the 19:35 snapshot (paired, same tables, matched opponents):
- short-call discount 0.08 at <= 12 big blinds (the active bot): +1.04 ± 0.32, 1,519 tables.
- same rule widened to 20 big blinds: -1.0 ± 0.9 at 69 tables (stopped); round 1 shows going
  in at 12-20 big blinds against all-ins lost points in small samples. Not adopted.
- re-raise shares raised to 0.07/0.10/0.12: -0.30 ± 0.71 at 800 tables, busts up 4.8 points.
  Not adopted.

Nothing new uploaded after 30d2fa12 (v6-cd08).

# Theory + reading the crowd: decomposition, mixtures, drift, experiments, side prizes

Scripts and their saved outputs are in `analysis/theory/` (`decomp.py`, `mixture.py`, `forecast.py`,
`experiments.py`, and `*_out.txt`). All standard-library Python, single core.
Each section separates **Verified** (checked numerically here), **Assumed** (model inputs) and
**Not checked**.

Important limit on everything measured from the local history: it is 500 tables of our bot against
4 `min_raiser` and 3 `check_or_fold` dummies. The identities hold on any file; the leak-report
numbers describe that dummy field only.

---

## 1. Score decomposition

### Claim
For our seat `s` at one table with hands `h = 1..H`:

    points = equity_before[1][s] + sum over h of (equity_after[h][s] - equity_before[h][s])

Derivation: `equity_before[h+1] = equity_after[h]` (equity depends only on the stacks and the places
already locked in), so the sum telescopes to `equity_after[H][s]`, which is the final award.

### Verified (`decomp.py`, all 500 tables, 52,289 hands)

| Check | Result |
|---|---|
| max abs(final points - (start + sum of changes)), our seat | 0.000000 |
| max abs(equity_before[h+1] - equity_after[h]), all seats | 0.000000 |
| max abs(sum of the 8 equities - 100) per hand | 0.0002 (4-decimal rounding) |
| max abs(change) for our seat after we bust | 0.000000 |
| final `equity_after` is exactly a 50/30/20/0 vector | 494 of 500; the other 6 are ties (two seats bust on the same hand and split a place: 25/25 or 10/10) |

Mean 15.02 points per table, sd 21.3, standard error 0.95.

### Splitting the total
Give every hand in which we still have chips one label per dimension; the cell value is the sum of
our equity changes in those hands divided by the number of tables. Cells of one dimension add up
exactly to (mean points - 12.5). Standard error of a cell: take the cell's sum per table (0 if the
table has no such hand), then sd over tables / sqrt(tables). Tables are independent, hands are not,
so this is the correct error.

Worked leak report (points per table; z = value / se):

| What we did | hands | pts/table | se | z | pts/hand |
|---|---|---|---|---|---|
| raised, then folded | 2,054 | -2.36 | 0.16 | -15.1 | -0.574 |
| folded after posting a blind | 9,944 | -2.09 | 0.17 | -12.7 | -0.105 |
| called, then folded | 403 | -0.57 | 0.06 | -9.8 | -0.701 |
| checked only | 110 | -0.00 | 0.00 | | |
| called (not folded) | 205 | +0.06 | 0.02 | +2.6 | +0.147 |
| no decision (walk) | 3,020 | +0.76 | 0.09 | +8.0 | +0.125 |
| all-in | 1,165 | +0.77 | 0.83 | +0.9 | +0.330 |
| raised (not folded, not all-in) | 2,432 | +1.84 | 0.23 | +8.2 | +0.379 |
| folded, no blind posted | 13,266 | +4.11 | 0.18 | +23.5 | +0.155 |
| **total** | 32,599 | **+2.52** | | | (+12.5 = 15.02) |

| Stack depth | hands | pts/table | se |
|---|---|---|---|
| under 6 bb | 423 | -0.26 | 0.14 |
| 6-12 bb | 1,041 | -0.58 | 0.21 |
| 12-25 bb | 2,541 | -0.42 | 0.20 |
| 25-50 bb | 5,804 | -0.35 | 0.33 |
| 50 bb+ | 22,790 | +4.12 | 0.82 |

| Big blind | 20 | 40 | 60 | 100 | 160 | 250 | 400 | 600+ |
|---|---|---|---|---|---|---|---|---|
| pts/table | +3.07 | -0.40 | -0.25 | -0.37 | +0.16 | +0.08 | +0.12 | +0.11 |
| se | 0.55 | 0.42 | 0.34 | 0.30 | 0.23 | 0.10 | 0.06 | 0.03 |

| Players left | 8 | 6-7 | 5 | 4 | 3 | 2 |
|---|---|---|---|---|---|---|
| pts/table | +2.74 | +0.15 | -1.34 | +1.01 | +0.06 | -0.11 |
| se | 0.17 | 0.05 | 0.84 | 0.14 | 0.06 | 0.07 |

Two-way cells (action x depth) are printed by the script; the worst are "raised, then folded" at
50bb+ (-0.95), 25-50bb (-0.71), 12-25bb (-0.66), and all-in at 6-12bb (-0.51, se 0.20).

Reading of this example: the whole surplus over par arrives at the first blind level, with 8 players,
on hands we fold (+2.7 points per table at 8 players, z = 16). That is consistent with the dummies
knocking each other out on hand 1 (in the tables inspected by hand, three or four `min_raiser` seats
go all-in and bystanders move from 12.5 to 15.9), which lifts every bystander's equity. From the 40 blind level onward we are
slightly below zero at every stack depth under 50 bb. The largest action leak is "raised, then
folded": 2,054 hands at -0.57 points each.

### What it can and cannot tell us
- **It is exact accounting, not cause.** A cell's value mixes (a) our decision, (b) the cards, and
  (c) what others did to each other. "Folded, no blind" is +4.1 here although folding wins nothing.
- **Action cells are selected by the outcome.** "Raised, then folded" is negative by construction and
  "raised" positive. Judge them together (all hands where we raised first: -2.36 + 1.84 + part of
  all-in), or compare the same cell between two bot versions on the same deals.
- **Cells defined before we act are safe to compare** (blind level, stack depth, players left,
  position). Use those to locate a leak, then action cells to describe it.
- **Luck versus skill inside a cell is not separated.** Only the standard error protects us, and with
  about 30 cells in a report, 1.4 will show abs(z) >= 2 by chance (section 4).
- **All-in luck dominates the noise.** All-in hands are 3.6% of our hands but carry 91% of the sum of
  squared equity changes; the all-in cell's se (0.83) is nearly the whole table se (0.95). The
  decomposition does not remove it. Removing it needs the expected equity change over run-outs given
  the cards at the moment of the all-in (shown hands are in the file). Not built: the discard step of
  this variant makes the run-out expectation non-trivial. Upper bound on the benefit: per-table sd
  from about 21 down to about 6 (sqrt of the remaining 9%), i.e. up to 10x fewer tables for the same
  precision. Unverified.

---

## 2. Population averages versus mixtures

### Formal statement
Opponent type `T` is drawn from the field with weights `pi(T)`. For one action `a` of ours answered
once by that opponent with outcome `o` and payoff `u(a,o)`:

    EV(a) = sum_T pi(T) sum_o P_T(o|a) u(a,o) = sum_o [ sum_T pi(T) P_T(o|a) ] u(a,o) = sum_o Pbar(o|a) u(a,o)

So before we have seen anything, only the population-average response curve `Pbar` matters, and the
best action against the mixture is the best action against the average. The same holds for several
opponents who each respond once, because seats are drawn (almost) independently: P(all fold) is the
product of averages.

It stops being true when the payoff is not linear in one seat's response probabilities:
1. **Same seat answers twice in a hand** (folds to the raise, then to the follow-up bet):
   the chance is E[f1 f2], not E[f1] E[f2]. In the toy field below E[f^2] = 0.409 against
   (E f)^2 = 0.328, a 25% error.
2. **Same seat over many hands**: after `n` observed answers the relevant curve is the posterior
   E[f | data], which differs by seat.
3. **Selection during the table** (not checked numerically): survivors late in a table are not a
   random draw from the field. Measure response curves per stage (blind level or players left),
   never one pooled number.

### Worked model (`mixture.py`, exact enumeration)
**Assumed field** for "folds when we try to steal": 15% always-folders (f = 0.97), 15% never-folders
(f = 0.05), 70% intermediate with f ~ Beta(6,4) (mean 0.60, sd 0.15). Field mean m = 0.573,
sd 0.284. **Assumed steal spot**: one opponent left, we win P = 1.5 bb if they fold and lose C bb on
average if they do not, C uniform on 0..6 over our hands. EV = f P - (1-f) C is linear in f, so with
any information the best rule is exactly:

    steal iff  E[f | observed]  >  C / (P + C)

Beta prior fitted to the field by moments: strength K = m(1-m)/v - 1 = 2.04 (a = K m, b = K (1-m)).
Per-seat estimate after F folds in N observed answers: `f_hat = (K m + F) / (K + N)`.

**Verified** results, gain over the field-average rule in bb per steal spot
(field-average rule earns 0.144; knowing the true f earns 0.378, so the ceiling is 0.234):

| observed answers n | exact posterior | Beta K=2 | Beta K=4 | Beta K=8 | Beta K=16 |
|---|---|---|---|---|---|
| 1 | 0.066 | 0.066 | 0.054 | 0.035 | 0.020 |
| 2 | 0.106 | 0.103 | 0.091 | 0.061 | 0.037 |
| 4 | 0.160 | 0.158 | 0.150 | 0.103 | 0.065 |
| 8 | 0.188 | 0.184 | 0.186 | 0.168 | 0.108 |
| 12 | 0.202 | 0.197 | 0.200 | 0.195 | 0.144 |
| 20 | 0.213 | 0.210 | 0.211 | 0.212 | 0.195 |

Monte Carlo check with realised payoffs (400,000 spots, n = 8, K = 2): gain 0.184, matching 0.184.
The simple Beta rule captures 97% or more of the exact mixture posterior, so the bot does not need to
model types explicitly.

How many answers to tell types apart (posterior probability of the type after a run of identical
answers):

| n in a row | 2 | 4 | 6 | 8 | 10 | 15 |
|---|---|---|---|---|---|---|
| P(never-folder) after n non-folds | 0.52 | 0.78 | 0.90 | 0.95 | 0.98 | 0.99 |
| P(always-folder) after n folds | 0.35 | 0.52 | 0.66 | 0.76 | 0.83 | 0.92 |

Callers are identified in about 6 answers, folders need about 15, because ordinary players also fold
most of the time (each fold is weak evidence: likelihood ratio 0.97/0.60 = 1.6, each non-fold against
a caller is 0.95/0.40 = 2.4).

Robustness, **verified**: in a field with little spread (everyone Beta(12,8), sd 0.107, true K = 20)
the possible gain is only 0.003 to 0.025 bb, and a prior that is too weak loses: K = 2 costs 0.136 bb
per spot at n = 2 and 0.03 at n = 8. K = 8 is safe in both fields (worst -0.002 in the uniform field;
+0.10 at n = 4 and +0.17 at n = 8 in the mixed field).

### Rule for the bot (per-seat counters, reset each table)
- Counters per seat and per situation (start with one: faced a pre-flop raise as the player who must
  answer): `N` answers seen, `F` folds. Count answers to anyone's raise, not only ours.
- `f_hat = (K*m + F) / (K + N)`, with `m` the field's measured fold rate for that stage.
- `K = clip( m(1-m)/v - 1, 4, 20 )`, where `v` is the between-team variance of that rate from the
  history: variance of team rates minus the mean of p(1-p)/n over teams. **Default K = 8** until
  measured.
- Use `f_hat` wherever the bot now uses the field constant (for several players behind, multiply
  their `f_hat`). Steal iff the product exceeds C/(P+C).
- Optional hard tags as a cheap fallback: "caller" if N >= 6 and F/N <= 0.25 (catches 97% of
  never-folders, mislabels 8% of ordinary seats); "folder" if N >= 10 and F/N >= 0.9 (catches 97%,
  mislabels 12%). At N = 4 the caller tag mislabels 22% of ordinary seats, so do not tag earlier.

**Not checked:** how many answers per seat a real table supplies (my guess is 6 to 10 per 20 hands),
the real field's spread, and the conversion to points. Rough size if 30% of the field is extreme:
0.15 to 0.2 bb per steal spot, about 0.1 point per spot at the 100 blind level; close to zero in a
uniform field. The K formula tells us which case we are in as soon as the first history arrives.

---

## 3. Projection under lag and drift

### Estimator
Snapshots `y_t` (measured rate at practice run or round `t`, from `n_t` observations). To forecast
round `r` we have `t <= r-2`.

    level  L = (n_eff * ybar + k * p0) / (n_eff + k)       ybar = recency-weighted mean (weights 1,2,3,...)
                                                           p0 = theory prior, k = p0(1-p0)/tau^2
    trend  b = least-squares slope over the last 4 snapshots (at most)
    forecast  yhat_r = L + phi * b * (r - t_last)          phi = 0.5

`tau` is how far off we think theory may be; tau = 0.07 gives k = 50 observations. With thousands of
observations L is simply the last measured value.

### Monte Carlo (`forecast.py`; 8,000 runs per scenario)
**Assumed:** two practice snapshots then rounds 1-6; truth = path + field wobble (sd 3 or 6 chips,
independent per snapshot); measurement noise sd 1. Error = root mean square error against the true
value of the forecast round, rounds 2-6, weighted by round weight. Units: chips (bid example).

| Rule | A: 28->66 linear | A': same, wobble 6 | B: no drift | B': no drift, wobble 6 | G: flat in practice, then 28->66 | C: 28->66 fast early | D: 28->66 slow early | E: step 28->55 at round 3 | F: random walk | mean | worst ratio to best |
|---|---|---|---|---|---|---|---|---|---|---|---|
| last value | 15.8 | 17.4 | 4.4 | 8.6 | 15.3 | 15.2 | 17.8 | 16.5 | 7.2 | 13.1 | 2.40 |
| mean of all | 29.2 | 29.7 | 3.4 | 6.8 | 24.2 | 25.7 | 23.2 | 21.9 | 8.8 | 19.2 | 4.42 |
| linear trend, all points | 6.6 | 12.7 | 6.6 | 12.7 | 13.0 | 15.8 | 17.7 | 18.1 | 9.8 | 12.6 | 1.92 |
| linear trend, last 3 | 8.1 | 15.6 | 8.1 | 15.6 | 11.0 | 19.4 | 13.5 | 27.3 | 10.5 | 14.4 | 2.37 |
| **shrunk trend, phi 0.5, level = last** | 9.5 | 13.2 | 5.6 | 10.9 | 12.1 | 14.7 | 15.7 | 18.4 | 7.9 | **12.0** | 1.64 |
| shrunk trend, phi 0.5, level half-smoothed | 9.4 | 13.0 | 5.4 | 10.5 | 12.5 | 15.2 | 16.2 | 18.2 | 8.0 | 12.0 | **1.59** |
| shrunk trend, phi 0.75 | 7.3 | 12.6 | 6.2 | 12.1 | 11.5 | 16.7 | 15.3 | 20.1 | 8.8 | 12.3 | 1.82 |
| adaptive phi = max(0, 1 - se^2/b^2) | 7.2 | 13.5 | 5.7 | 11.1 | 11.4 | 18.6 | 15.1 | 20.6 | 9.0 | 12.5 | 1.68 |

**Verified in this model:** last-value is 40% worse than the shrunk trend when the 28->66 drift is
real (15.8 against 9.5) and only 1.2 chips better when there is no drift (4.4 against 5.6). The full
linear trend is best under clean linear drift (6.6) but pays 50% more than last-value when there is
none, and is worst when the drift saturates or jumps. Half the trend is the minimax choice: lowest
mean error and lowest worst-case ratio.

Probability with few observations (truth = prior 0.55 off by sd 0.07, drift sd 0.015 per round,
three snapshots, forecast two rounds ahead), root mean square error:

| observations per snapshot | last value | level shrunk to prior (k=50) | shrunk level + shrunk trend | raw level + half trend |
|---|---|---|---|---|
| 20 | 0.114 | **0.070** | 0.096 | 0.146 |
| 60 | 0.070 | **0.057** | 0.066 | 0.085 |
| 150 | 0.050 | **0.049** | 0.050 | 0.057 |
| 500 | 0.037 | 0.043 | 0.037 | **0.035** |
| 2,000 | 0.032 | 0.041 | 0.027 | **0.025** |
| 20,000 | 0.030 | 0.040 | 0.021 | **0.021** |

### Recommended rule
- Under 150 observations per snapshot: shrunk level only (k = 50), no trend.
- 500 or more: last measured value plus **half** the fitted slope times the lead (2 rounds),
  slope over the last 4 snapshots at most. Between 150 and 500 either is within 0.002.
- Never extrapolate more than half the slope, and never beyond the range theory allows (clip
  probabilities to 0.02..0.98).
- For round 1 and 2 only practice snapshots exist: use the last practice value; add the half trend
  only if two practice snapshots with 500+ observations agree on direction.

**Assumed, not checked:** that practice-to-round drift behaves like round-to-round drift, the wobble
sizes, and that drift is smooth. Real multi-round data from this event would replace all of that.

---

## 4. Experiment design

### Minimum detectable difference (**verified arithmetic**, sd 22, equal split)
se(difference) = 22 * sqrt(2k/N). "Detectable" = 2 se (which gives only 50% power; 80% power needs
2.8 se).

| Tables | Arms | Tables per arm | se of difference | 2 se | 2.8 se |
|---|---|---|---|---|---|
| 1,000 | 2 | 500 | 1.39 | 2.78 | 3.90 |
| 1,000 | 3 | 333 | 1.70 | 3.41 | 4.77 |
| 1,000 | 4 | 250 | 1.97 | 3.94 | 5.51 |
| 5,000 | 2 | 2,500 | 0.62 | 1.24 | 1.74 |
| 5,000 | 3 | 1,666 | 0.76 | 1.52 | 2.13 |
| 5,000 | 4 | 1,250 | 0.88 | 1.76 | 2.46 |
| 10,000 | 2 | 5,000 | 0.44 | 0.88 | 1.23 |
| 10,000 | 3 | 3,333 | 0.54 | 1.08 | 1.51 |
| 10,000 | 4 | 2,500 | 0.62 | 1.24 | 1.74 |

Unequal splits of 5,000: 80/20 gives se 0.78, 90/10 gives 1.04. One practice run cannot see anything
under about 3 points. A scored round with two arms sees 1.2 points; gaps of 0.5 are never "proven"
in one round. Our own final weighted score has se 0.14 points.

### Explore or exploit (`experiments.py`, 20,000 runs per cell)
**Assumed:** arms differ by a constant gap all evening; 2,000 practice tables split equally before
round 1; 5,000 tables per round; round r's data usable from round r+2; "leader" = highest pooled mean.
Entry = expected shortfall of the final weighted score, in points per table, against always playing
the best arm.

Two arms, either equally likely to be the better one:

| Schedule | gap 0.5 | gap 1 | gap 2 | mean |
|---|---|---|---|---|
| no test, keep the incumbent | 0.251 | 0.505 | 1.001 | 0.586 |
| practice only, pick leader, never revisit | 0.154 | 0.153 | 0.042 | 0.116 |
| practice, then 100% leader, re-pick as data lands | 0.111 | 0.078 | 0.009 | 0.066 |
| **practice + round 1 equal split, then leader** | 0.072 | 0.048 | 0.052 | **0.057** |
| practice + rounds 1-2 equal split, then leader | 0.076 | 0.077 | 0.143 | 0.099 |
| leader 80% / test 20% every round | 0.142 | 0.219 | 0.404 | 0.255 |
| leader 90% / test 10% every round | 0.115 | 0.134 | 0.205 | 0.151 |
| leader 90/10 rounds 1-4, 100% rounds 5-6 | 0.096 | 0.081 | 0.100 | 0.093 |
| taper: equal, 70/30, 85/15, 90/10, 100, 100 | 0.086 | 0.103 | 0.187 | 0.125 |
| adaptive: 70/30 until 2 se clear, 100% in rounds 5-6 | 0.098 | 0.096 | 0.053 | 0.082 |
| rounds 1-2 equal, then incumbent unless challenger 2 se ahead | 0.198 | 0.182 | 0.148 | 0.176 |

Analytic check of the "practice only" row: gap * Phi(-gap/0.984) = 0.153, 0.155, 0.042. Matches.

Sensitivities (mean over the three gaps): three arms: round-1 split 0.109, practice only 0.247,
rounds 1-2 split 0.154. Practice field differs from the scored field (extra error sd 1 point per arm):
round-1 split 0.082, practice only 0.242, rounds 1-2 split 0.107. 10,000 tables per round: round-1
split 0.047. Challenger better only 30% of the time: same ranking; the 2-se gate improves to 0.139
but still loses to following the leader (0.057).

Why: round 1 weighs 1/21, so an equal split there costs gap/42 (0.024 per point of gap) and buys
2,500 tables per arm, more than all of practice, in the real field. Tests in rounds 5 and 6 are pure
cost: their data arrives after the last snapshot. A standing 20% test arm costs 0.2 x gap every round
for information we mostly cannot use.

### Recommended schedule
1. **Practice:** every run carries the arms in equal shares (2 arms; 3 only if the third is a real
   candidate).
2. **Round 1:** equal split.
3. **Round 2:** practice leader gets 100% if it is 2 se clear, otherwise 70/30 (round 1 data is not
   in yet).
4. **Round 3 onward:** 100% to the leader on pooled practice + round 1 data; re-pick at round 4 when
   round 2 data lands.
5. **Rounds 5-6:** never test.
6. **A new idea arriving for round 3 or 4:** at most a 20% arm, and only round 3 has much payoff
   (it can shape rounds 5-6, weight 11/21; a round-4 test shapes round 6 only, 6/21). Arithmetic
   only, not simulated: with a challenger that is better 30% of the time by gap g, a 20% arm in
   round 3 nets about +0.09 g.

### Multiple comparisons and ship rule
**Verified by simulation** for arms that are truly identical: the chance that some challenger shows
2 se above the incumbent is 2.3% with 2 arms, 4.1% with 3, 5.8% with 4, 8.4% with 6. The top arm's
mean overstates the truth by 0.56 / 0.85 / 1.03 / 1.27 standard errors of one arm mean for
2 / 3 / 4 / 6 arms (winner's curse: expect the winner to do worse next round than it looked).
A leak report with 30 cells shows 1.4 cells at abs(z) >= 2 by chance.

Ship rule:
- **Moving the bulk between arms already running live:** follow the leader, no significance
  threshold (costs are symmetric; a 2-se gate loses 0.08 to 0.12 points). Hysteresis: do not flip
  for a lead under 1 se.
- **Saying "X is better" in a report, or dropping an arm:** z >= 2.0 with 2 arms, 2.3 with 3,
  2.4 with 4.
- **New code:** the runbook rule stands (local paired test over 2 se on the same deals, zero failed
  decisions). It then enters live as an arm under the schedule above, never as 100%.
- **Leak-report cell as the reason for a change:** require abs(z) >= 3, or the same sign in two
  independent histories.

**Not checked:** whether table IDs are spread evenly enough for a hash split to be balanced, and
whether arm gaps stay constant as the field drifts (if they do not, older data should be
down-weighted; the schedule's order of preference should not change).

---

## 5. Side-prize economics

### Model
    chase iff   V * P_win  >  lambda * cost

- `V` = prize value (reported about $300, winner takes all).
- `cost` = (points per table lost while chasing) x (weight of the rounds affected).
- `lambda` = dollars per weighted main-event point at our position on the leaderboard.
- `P_win` depends on the counting rule (unknown) and on who else chases.

Cost with the reported test (18.4 down to 12.5, a 5.9 point drop; 3.7 against 0.7 awards per table):

| Dedicated chase from round | weight | weighted points lost | total awards, in units of one round's tables |
|---|---|---|---|
| 1 (whole evening) | 1.000 | 5.90 | 22.2 |
| 4 | 0.714 | 4.21 | 13.2 |
| 5 | 0.524 | 3.09 | 10.2 |
| 6 only | 0.286 | 1.69 | 7.2 |
| never | 0 | 0 | 4.2 |

Even "round 6 only" costs 1.69 weighted points, 12 times the standard error of our final score
(0.14). It is a deliberate fall down the table, not noise.

Break-even lambda at V = $300: round 6 only: $178 per point at P_win = 1, $89 at 0.5, $44 at 0.25,
$18 at 0.1. From round 5: $97 / $49 / $24 / $10.

P_win:
- If awards are **counted over all rounds**, a round-6 switch totals 7.2 against 22.2 for a team that
  chased all evening, and 10.2 if we start in round 5. We win only if nobody chased earlier:
  need `6 * c_lead < c_ded * (7 - s) + c_now * (s - 1)` where c_lead is the current leader's awards
  per table, c_ded and c_now our dedicated and normal rates, s the switch round.
- If counted **per round or on the last round**, a late switch competes on equal terms:
  P_win is about 1/(m+1) with m other dedicated chasers of similar strength.
- **Buying just enough:** with arms, chase on a fraction x of tables. Awards and cost are both linear
  in x, so take the smallest x that clears the leader with a 20% margin:
  `x = (1.2 * c_lead - c_now) / (c_ded - c_now)`, cost = x * 5.9 * weight. If x > 1 the prize is out
  of reach.

### Decision rule
1. **In contention for the top five** (gap to 5th place smaller than what the rounds we can still
   change could close: their weight x about 3 points per table, i.e. 11/21 x 3 = 1.6 weighted points
   when deciding for round 5, 6/21 x 3 = 0.9 when deciding for round 6):
   no dedicated chasing. lambda is far above $178 per point, since a top-five place carries a share
   of $5,000 plus a finals place. Allow only tie-break chasing: when two actions are within the
   bot's own noise in expected value, take the counted one, and only if a local paired test shows
   the cost under 0.05 points per table.
2. **Out of contention** (further behind 5th than those limits, on the latest data in hand):
   lambda is about zero. Chase the single prize with the highest V * P_win in rounds 5-6, or round 6
   only if counting is not cumulative, using the smallest x that clears the leader.
3. **Borderline:** chase only if V * P_win > (drop in our chance of a top-five place) x (what a
   top-five place is worth to us). With the cost at 12 standard errors of our score, that drop is
   close to our whole remaining chance, so in practice this means do not.
4. Never chase two prizes with one bot; the costs add and the reported test shows the score falling
   to par.

### What must be read
From the rules: the exact counted behaviour for each prize; counted over which rounds (all, scored
only, per round, last round); count or rate, and any minimum number of tables; tie handling; whether
one team can win several; the real prize values; whether other teams' scores are visible during the
evening (without that, "in contention" cannot be judged and rule 1 applies by default).

From round-1 data (the analyser already tallies `prize_<name>` events per team): for each prize, the
top team's awards per table (c_lead), how many teams sit above 3x the median (m), our own rate
(c_now); from a local paired test, our dedicated arm's rate (c_ded) and its score drop (replace the
5.9).

Worked example from the local history: `prize_the_shover` 2.10 awards per table for our bot against
0.29 for `min_raiser` seats; `prize_the_empty_bluffer` 0 for us against 0.11. Our normal style may
already rate high on an all-in prize. Dummy field only.

**Assumed, not checked:** every number in this section except the arithmetic. The 5.9 drop and the
3.7/0.7 rates are one team's report from another regional; the prize values and the counting window
are unconfirmed; lambda is a judgement.

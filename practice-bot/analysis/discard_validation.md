# Discard rule validation (Pittsburgh variant)

Run 12 Nov, 18:33-18:45. Code and raw output: `analysis/discard/` (`sim.py`, `analyze.py`, `gen_patch.py`, `analyze.out`, `gen_patch.out`, `*.pkl`). Proposed replacement: `analysis/discard_patch.py`. `bot/agent.py` was not edited.

## Verdict

- The current rule is sound: it loses 0.6-1.0% of the pot per discard against the reference, versus 4.6-5.6% for "discard the lowest card".
- The patch (a win-chance table for the made hand plus re-fitted draw bonuses) gains +0.61 +-0.06% of the pot per discard against one opponent and +0.20 +-0.05% against two, on fresh situations. Against four opponents it is level with the current rule (-0.04 +-0.06%).
- It is faster than the current rule: 22.8 microseconds per whole discard decision versus 31.3.
- It has not been run inside the engine. Only `_keep_value` changes; `_discard` is copied verbatim.

## Method (measured)

**Situation.** Three random hole cards and two random four-card boards from one deck. N opponents each get three random cards from the remaining 41.

**Reference value of a keep.** Our expected share of the pot at showdown: half for each board won, ties split. For each sampled set of opponent hands, every possible river on each board is enumerated exactly (41 - 3N cards per board; the two boards' shares add, so the rivers need not be paired). Opponent hands are sampled, the same samples for all three keeps.

| N opponents | Situations | Opponent samples per situation | Standard error of a keep-vs-keep difference | Top-two gap larger than 2 standard errors |
|---|---|---|---|---|
| 1 | 6,000 | 300 | 0.97% of pot | 78% of situations |
| 2 | 6,000 | 240 | 0.89% of pot | 77% |
| 4 | 3,000 | 120 | 0.94% of pot | 68% |

**Opponent discards.** Main model: every opponent uses the bot's current rule (code taken from `bot/agent.py` at run time). Sensitivity model: opponents discard at random.

**Regret.** Reference-best share minus the share of the keep the rule picked, in percent of the pot, averaged over all situations. Two estimates are given because the "best" keep is itself estimated:
- naive: best picked and valued on the same samples (slightly too high);
- split: best picked on one half of the samples, valued on the other (slightly too low).
The two differ by about 0.03, so the noise in the reference does not change any conclusion. Differences between two rules ("gain") are unbiased and carry their own standard error across situations.

## Current rule and baselines (all situations, opponents use the bot's rule)

Regret in percent of the pot, naive / split, +- one standard error.

| Rule | N=1 (6,000) | N=2 (6,000) | N=4 (3,000) |
|---|---|---|---|
| Current rule | 0.97 / 0.94 +-0.04 | 0.60 / 0.57 +-0.03 | 0.58 / 0.55 +-0.04 |
| Discard the lowest card | 5.59 / 5.57 +-0.12 | 5.12 / 5.10 +-0.12 | 4.63 / 4.60 +-0.16 |
| Keep the two highest (lowest card, last one if tied) | 5.62 / 5.60 +-0.12 | 5.11 / 5.09 +-0.12 | 4.58 / 4.54 +-0.16 |
| Discard the first card (position 0) | 10.41 / 10.39 +-0.16 | 9.49 / 9.46 +-0.16 | 7.26 / 7.22 +-0.19 |

| Current rule | N=1 | N=2 | N=4 |
|---|---|---|---|
| Picks the reference-best keep | 83.2% | 85.6% | 80.9% |
| Average loss when it does not | 5.8% of pot | 4.2% | 3.0% |

"Discard the lowest card" and "keep the two highest cards" are the same rule except for which of two equal-ranked cards goes, so they are reported as the two tie-break variants. "Discard the first card" is included in case the engine's default is positional; I did not check what the engine actually does.

With opponents discarding at random, the current rule's regret is 1.47 +-0.06 (N=1), 0.90 +-0.04 (N=2), 0.67 +-0.04 (N=4); the baselines stay at 5.2-5.7.

## Where the current rule loses (share of its total regret)

| Error type | N=1 | N=2 | N=4 |
|---|---|---|---|
| Same made-hand types, different draws (draw mis-valued) | 41% | 27% | 19% |
| Kept a draw over a higher made hand | 25% | 27% | 13% |
| Kept a made hand when the best keep had more draw | 12% | 20% | 42% |
| Higher type total, wrong anyway (type scale, rank within type) | 7% | 10% | 9% |
| Same type total, split differently across the boards | 6% | 7% | 8% |
| Bigger hand on one board over strength on the other | 5% | 6% | 2% |
| Same types and draws, rank or kicker choice | 3% | 3% | 5% |
| Near ties (reference gap under 0.5% of pot) | 0.4% | 0.9% | 1.4% |

What matters:
- Draw valuation is the main error. Heads-up the rule over-values draws (it treats any flush draw as worth about as much as making a pair, and gives gutshots weight). Against four opponents the error reverses: it under-values draws.
- One-board versus two-board strength is a small item (5-8%); a both-boards bonus fitted to zero.
- Near ties are 2-4% of situations but cost nothing.

## Candidates (fitted on one half, reported on a FRESH half)

Fit: coordinate search maximising reference share on a training pool (N=1: 3,000; N=2: 3,000; N=4: 1,500). Fresh: N=1: 3,000; N=2: 3,000 (separate run); N=4: 1,500. Gain = percent of pot gained over the current rule on the fresh half, +- standard error. Regret is naive, fresh half.

| Candidate | N=1 regret | N=1 gain | N=2 regret | N=2 gain | N=4 regret | N=4 gain |
|---|---|---|---|---|---|---|
| A. Current (0.20 / 0.17 / 0.09) | 0.97 | 0 | 0.58 | 0 | 0.62 | 0 |
| B. Same form, re-fitted weights (0.12 / 0.12 / 0) | 0.63 | +0.34 +-0.05 | 0.56 | +0.03 +-0.04 | 0.70 | -0.08 +-0.04 |
| C. B + flush draw scaled by our card's rank (0.12 / 0.10 / 0) | 0.61 | +0.37 +-0.05 | 0.55 | +0.03 +-0.03 | 0.64 | -0.02 +-0.04 |
| D. Made hand valued by win chance (table), draws as a share of the gain | 0.37 | +0.60 +-0.06 | 0.40 | +0.19 +-0.05 | 0.69 | -0.07 +-0.06 |
| **E. D + flush draw scaled by our card's rank (the patch)** | 0.36 | +0.61 +-0.06 | 0.38 | +0.20 +-0.05 | 0.66 | -0.04 +-0.06 |

Extra features that did not help: counting only straight outs that need our cards (not chosen by the fit), and a bonus on the weaker of the two boards (fitted weight 0).

Sensitivity, opponents discarding at random, fresh: patch gain +0.88 +-0.07 (N=1), +0.51 +-0.06 (N=2), +0.20 +-0.06 (N=4).

**Per-opponent-count weights (measured, not in the patch).** Fitting E separately for each N and testing on that N's fresh half gives +0.64 +-0.06 (N=1), +0.24 +-0.04 (N=2), +0.30 +-0.05 (N=4). The N=4 fit raises the table to the power 2 and uses weights flush 0.20, open-ended 0.15, gutshot 0.05, rank scaling 0.5. This would fix the four-opponent case but needs the live opponent count inside `_discard`, which I could not wire or test in the time.

## The patch

`analysis/discard_patch.py`:
- `_DT`: 144 numbers, the chance one opponent's final hand is weaker than a hand of a given type and top rank (index = type x 16 + top rank). Built from 3,000 random double boards x 10 opponents x all rivers.
- `_keep_value` = table value of the hand as it stands, plus
  - flush draw: 0.025 x our highest card in the suit (0-12) x (table value of that flush - current value);
  - two or more ranks completing a straight: 0.05 x (table value of a ten-high straight - current value);
  - gutshots: nothing.
- `_keep_value_raw`: the old function, used when `eval7` is missing.
- `_discard`: unchanged, copied verbatim.

Checks made:
- The patch file's `_keep_value` picks the same card as the analysed rule E in 15,000 of 15,000 situations.
- Timing in this machine's CPython 3.12, 4,000 situations, best of 5 passes: 22.8 microseconds per whole discard decision (six `_keep_value` calls, 3.8 each), versus 31.3 for the current rule. The slowest single timed decision was 141 microseconds for the patch and 132 for the current rule; both are one-off timer outliers in a 2,000-call pass, not typical cost.

## Limits and assumptions

- Value is showdown pot share only. There is no betting after the discard in the model and every opponent reaches showdown.
- Hands and boards are uniformly random. Real hands that reach the turn are stronger than random, for us and for opponents; the regret numbers are for random hands.
- Opponents are modelled two ways only (the bot's own rule, random). Real opponents are unknown.
- N=4 uses 3,000 situations (1,500 fresh), half the size of N=1 and N=2. N=3 and N above 4 were not run.
- The table in the patch was built with opponents using the old rule.
- Not verified: the patch inside the engine or with a real `state` object; the project's test suite with the patch applied; timing on the build machine.

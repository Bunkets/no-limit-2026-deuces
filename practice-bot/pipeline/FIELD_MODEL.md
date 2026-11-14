# field.json: schema version 1

Written by `pipeline/field_model.py` from one or more hand-history downloads.
One JSON object, about 15 KB plus about 200 bytes per opponent team. Everything
below is measured over **field seats only**: filler seats and our own seat are
excluded as actors. Our own behaviour is under `ours`.

    python3 pipeline/field_model.py HISTORY.jsonl.gz [MORE.jsonl.gz ...] --out field.json --bot-dir bot

A sample from a real-engine run is at `analysis/data/field_sample.json`.

## Conventions

- **Rate object**: `{"p": 0.8379, "num": 4652, "den": 5552}`. `p = num/den`, rounded to
  4 places, and `null` when `den` is 0. Every probability in the file is a rate object.
  Always check `den` before using `p` (suggested minimum: 300).
- **Summary object**: `{"n", "mean", "median", "q25", "q75"}`; the values are `null` when `n` is 0.
- **Bucket keys** are strings and always all present, in this order:
  - stack depth in big blinds: `"<=5"`, `"<=8"`, `"<=12"`, `"<=20"`, `">20"`
  - raise size in big blinds: `"<=2.2"`, `"<=3"`, `"<=4.5"`, `">4.5"`
  - bet as a share of the pot: `"<=0.4"`, `"<=0.75"`, `"<=1.2"`, `">1.2"`

  A value belongs to the first bucket whose limit it does not exceed. Stack depth is the
  player's `stacks_before` for the hand divided by that hand's big blind (before posting
  blinds or antes). The same lists are repeated in `meta`.
- **Percentile** = share of starting hands that are better: 0 is the best hand, 1 the worst.
  It is exactly `hand_strength(cards, n)[0]` in `bot/agent.py` (classes ordered by win rate
  against 3 random opponents, weighted by `weight`; checked equal on 6,000 random hands).
- **First-in**: the first voluntary action of the hand before the flop is this raise
  (everyone before folded; no limpers).
- **Clean response**: an opponent's first decision facing that raise while nobody has yet
  called or re-raised it. Once anyone calls or re-raises, later responders go to
  `after_caller` instead. This makes `p` the chance that the next opponent folds *given
  everyone before folded*, which is the number the bot's formula needs.

## Top-level keys

| Key | Content |
|---|---|
| `schema_version` | `1`. The reader should refuse other values. |
| `meta` | `sources` (file names), `tables`, `scored_tables` (tables where we were not a filler), `hands`, `teams` (number of opponent teams), `variant` (`{name: tables}`), `hole_cards_dealt` (size of our private hands), `generated_utc`, `us` (our team names), `equity_tables` (files used for percentiles), the three bucket lists, `excluded`. |
| `fold_to_shove` | See below. |
| `fold_to_open` | See below. |
| `call_range`, `shove_range` | See below. |
| `allin_outcomes` | Measured win rates in single-caller preflop all-in showdowns. See below. |
| `postflop` | Fold-to-bet by street and bet size. |
| `unranked_shown_hands` | Shown hands whose size has no equity table (skipped). |
| `ours` | The same sections with **our seat as the actor** (our folds, our shown hands, our results), plus `our_first_in_shoves`. |
| `by_team` | `{team name: {"fold_to_shove": rate, "fold_to_open": rate, "fold_to_bet": rate, "hands": n}}`, clean responses only. A key is absent when the team never faced that spot. |

### fold_to_shove

Chance that ONE opponent folds, facing a first-in all-in raise before the flop, clean
responses only. Shovers are every seat (ours, fillers and opponents); responders are field seats.

| Key | Meaning |
|---|---|
| `overall` | rate over all clean responses |
| `by_shover_stack_bb` | rate per stack bucket of the **shover** |
| `after_caller` | rate for responders who act after someone already called or re-raised |
| `vs_our_shoves` | clean responses to **our** shoves only |
| `all_fold_by_opponents_behind` | `{"1": rate, "2": rate, ...}`: share of first-in shoves (any shover) that **everyone** folded to, keyed by the number of opponents still in the hand with chips when the shove was made (same count as `behind` in the bot's `_scan`) |

**Using it in the bot.** `_allin_ev` is called with `fold_prob = st.fold_to_shove ** behind`.

1. Preferred: if `all_fold_by_opponents_behind[str(behind)]["den"] >= 200`, use its `p`
   directly as `fold_prob` (no power). In the sample the independence assumption is wrong
   in both directions: one opponent folds 84% of the time, but with 1 behind everyone folds
   80% (the big blind has a discount), with 2 behind 63% (0.84^2 = 70%), with 4 behind 65%
   (0.84^4 = 50%).
2. Otherwise per-opponent: take `by_shover_stack_bb[bucket of our stack in bb]` if its
   `den >= 300`, else `overall` if `den >= 300`, else keep the Style constant; then
   `fold_prob = p ** behind`.
3. To soften small samples: `p' = (num + 200 * style_default) / (den + 200)`.

Not covered: shoves over limpers (the bot treats a limped pot as unraised). They are not
first-in here and are not counted.

### fold_to_open

Same definitions for a first-in raise that is **not** all-in. `by_raise_size_bb` buckets the
raise total divided by the big blind. Also `overall`, `after_caller`, `vs_our_opens`.
`P(everyone folds to our open) ~ p ** behind` (independence not checked for opens).

### call_range and shove_range

Strength of hands seen at showdown after a preflop all-in.

- `call_range`: hands of players who **called** while facing an all-in raise before the flop.
  `overall` summary, and `by_effective_stack_bb` (smaller of caller's and shover's stack).
- `shove_range`: hands of **first-in shovers**. `overall`, `by_shover_stack_bb`, and
  `not_first_in` (all other all-in raises before the flop: re-shoves, shoves over limpers).
- Both carry `percentile` (definition text), `sample_bias` (text), `flags` (list of
  strings; empty when nothing is unusual), `shown_card_counts` (`{"2": n}`: hand sizes
  seen) and `kept_two_of_three_baseline` (summary or `null`).

Bias: only shown hands are in the sample. Callers of an all-in nearly always reach
showdown, so `call_range` is close to the true calling range. A shove is shown only when
called, so `shove_range` over-weights spots where calls are likely and contains no
uncalled shove.

Hand sizes: two shown cards are ranked with `equity2.json`, three with `equity3.json`;
any other size is skipped and counted in `unranked_shown_hands`. In `flop_discard_reveal`
players are dealt three cards and show the two they kept, **chosen after seeing the flop**.
That is flagged in `flags`, and `kept_two_of_three_baseline` gives the percentiles of the
best two of three random cards (mean 0.291, median 0.246). Read a range against that
baseline, not against 0.5: a median near 0.25 means "any hand", lower means selective.

### allin_outcomes: the win rate when called

`shover_when_called` and `caller`, each
`{"n", "wins", "win_rate", "mean_table_win_rate", "discount", "discount_se"}` over preflop
showdowns with exactly one first-in shover and one caller, both hands shown.
`win_rate` counts a split as half. `mean_table_win_rate` is the average, over those hands,
of the equity table's win rate against ONE random hand (the bot's `eq`).
`discount = mean_table_win_rate - win_rate`; `discount_se` is its standard error.

**Mapping to the bot** (`eq - st.called_discount` when we shove, `eq - st.call_discount`
when we call):

| Bot constant | First choice | Fallback | Last resort |
|---|---|---|---|
| `called_discount` | `ours.allin_outcomes.shover_when_called.discount` if `n >= 400` | `allin_outcomes.shover_when_called.discount` if `n >= 400` | `allin_outcomes.caller.mean_table_win_rate - 0.5` |
| `call_discount` | `ours.allin_outcomes.caller.discount` if `n >= 400` | `allin_outcomes.caller.discount` if `n >= 400` | `allin_outcomes.shover_when_called.mean_table_win_rate - 0.5` |

`ours` uses our three dealt cards and `equity3.json`, exactly the bot's `eq`, so it is the
right quantity but only for the range we currently shove. The field values use the two
kept cards and `equity2.json` (approximate in a three-card variant). Clamp the result to
0.00..0.25, and ignore a change smaller than two `discount_se`. The last-resort rule (the
caller's average strength above a coin flip) gave 0.083 on the sample against a measured
0.070 (field) and 0.098 (ours); it has been checked on that one sample only.

`call_range` itself is the supporting evidence: where `by_effective_stack_bb` shows a
lower mean percentile, callers are tighter and the true discount in that bucket is larger
than the overall figure. No per-bucket discount is computed (samples too small).

### postflop

`postflop.fold_to_bet.{flop,turn,river}` each hold `overall` (rate), `by_bet_to_pot`
(rate per bucket) and `after_call_or_raise` (rate). `all_streets` holds `overall` and
`by_bet_to_pot`. Counted: clean responses to the **opening bet** of a street (first chips
in on that street); bet size = bet divided by the pot before it. `postflop.strength` is
`null`: bettor strength at showdown needs variant-specific hand evaluation
(`strength_note`).

### ours

Same shapes as the field sections (`fold_to_shove`, `fold_to_open`, `call_range`,
`shove_range`, `allin_outcomes`, `postflop`) with our seat as the actor: for example
`ours.fold_to_shove.overall` is how often WE fold to a first-in shove. Extra:
`ours.our_first_in_shoves = {"all_fold_by_opponents_behind": {...},
"preflop_shoves_called": n, "preflop_shoves_uncalled": n}`.

## Reader checklist

1. Load at import time inside `try/except`; on any error keep the Style constants.
2. Require `schema_version == 1`.
3. Never use a `p` whose `den` (or a discount whose `n`) is below the minimum.
4. Read `flags` when the variant changes: percentiles from a different hand size are not
   comparable between rounds.

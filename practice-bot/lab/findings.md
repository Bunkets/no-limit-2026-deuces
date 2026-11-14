## Headline findings

1. **Existing styles.** Aggressive beats baseline in four of five assumed fields, by 2 to 3 points per
   table (F_early +2.94 ± 0.58, F_mid +2.14 ± 0.54, F_late +2.15 ± 0.50, F_tight +2.83 ± 1.09), and is
   level in F_wild (−0.39 ± 0.66). Same sign on both fresh seeds in every field.
2. **One set dominates.** The set searched in F_late (`best_late`) scored highest in all three main fields
   and F_tight, and tied for first in F_wild: 21.85 / 19.07 / 17.27 in F_early / F_mid / F_late against
   baseline's 16.70 / 14.99 / 13.72. It is the robust set on both criteria (round-weighted average 18.53,
   minimum 17.27). Both fresh seeds agree.
3. **Value of reading the crowd, at the level of one parameter set per round: about zero.** The sets
   searched for F_early and F_mid did not beat `best_late` in their own fields (own-set score minus robust
   score = −0.74, which means the one-pass search was too weak to find a field-specific edge, not that
   reading the crowd hurts). No candidate beat the robust set in any main field. The fields differ in how
   much we win, not in which settings win.
4. **Parameters that matter, same direction in every field:** `shove_max` up (0.55 to 0.80: +0.8 to +1.1),
   `call_discount` up (0.08 to 0.16: +0.9 to +1.6), `open_late` up (0.20 to 0.35: +0.5 to +1.2),
   `open_size_bb` not above 2.5. Moving the other way costs about as much. `fold_to_shove` 0.65 and
   `shove_max` 0.35 are clearly bad. `bet_pot`, `icm_margin`, `flat_call`, `threebet`, `medium_call_pot`:
   no reliable effect at this sample size. `stab_pot` changes sign between fields (+1.0 in F_late, −1.4 in
   F_mid at 0.66): unproven.
5. **The biggest lever found is opening far wider** (follow-up, `stage4`, paired against `best_late`,
   1,500 tables per field, two seeds shown):

   | Field | open_base/open_late 0.16/0.45 | 0.25/0.50 | 0.40/0.50 |
   |---|---|---|---|
   | F_early | +1.22, +0.67 | +2.46, +2.25 | **+4.33, +3.51** (± 1.2) |
   | F_mid | +0.70, +0.74 | +1.91, +1.35 | **+2.73, +2.83** (± 1.1) |
   | F_late | +0.37, +0.59 | +0.45, +1.53 | **+2.39, +2.13** (± 1.1) |

   This depends entirely on the zoo folding 88-96% of the time to an open-raise and almost never
   re-raising. It is the single most assumption-sensitive result here. Check it against the field's measured
   fold-to-raise before shipping: a 2 big blind open that wins 1.5 needs everyone left to fold about 57% of
   the time, before counting pots won after the flop.
6. **In-table adaptation (perfect-knowledge upper bound).** Opening any two cards when the seats left to act
   are known folders is worth **+7.5 ± 0.9** in F_early and **+3.4 ± 0.7** in F_late; about half of that is
   available without any knowledge by opening wider (point 5). Using each seat's true fold-to-all-in chance
   is worth nothing measurable (+0.2 ± 0.8, +0.0 ± 0.5). So the adaptation that pays is "raise the blinds of
   seats that fold"; per-seat shove tuning does not. "Never bluff a seat that never folds" could not be
   tested: the frozen bot has no bluffs after the flop to switch off.
7. **Variance.** Per-table SD is 18 to 22 points (about 20). See section (d) for places.

## What looked wrong or weak in the frozen bot

- `call_discount=0.08` is too low everywhere: the bot commits its stack against raisers too lightly. The
  grid stopped at 0.16, so the optimum may be higher still.
- `shove_max=0.55` binds: the all-in arithmetic wants to shove wider when short and the cap stops it.
- After opening and missing the flop the bot always check-folds (no continuation bet). Not a parameter,
  so untested, but generic bots here fold to bets often; likely the next thing to add.
- Position is only "table has shrunk" plus "on the button"; no cutoff or small-blind stealing.
- No failed decisions in roughly 600,000 tables.

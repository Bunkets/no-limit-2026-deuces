# Strategy: theory first, then the crowd

Written on competition day before the variant is known. Every number says where it came
from. "Lab" means the plain hold'em simulation against invented opponents (`lab/`); "real
engine" means the organisers' engine from the first regional's kit, with its three-card
variant, against our own earlier bots and two scripted bots. Neither is the real field.

## The idea

1. A table's score is exactly 12.5 plus the sum of our hand-by-hand changes in expected
   points (checked on 800 real-engine tables, discrepancy zero). So the score can be split
   by situation, and each situation improved separately.
2. Seats are random and anonymous, so before a table starts only the field's average
   behaviour matters. That behaviour is a handful of measurable curves: how often opponents
   fold to an all-in, how often to a raise, and what hands they shove and call with.
3. Given those curves, the best all-in play is a calculation, not a judgement. With no data
   we use theory defaults; each hand history replaces a default with a measurement.
4. Inside a table the average is no longer enough: we meet the same seats many times, so
   the bot keeps a record per seat and plays against the opponents actually present.
5. Real results overrule simulations. The bot carries several parameter sets ("styles") and
   assigns one per table, so every practice run and early round is also an experiment.

## What the bot does now (`bot/agent.py`, 47 KB with its data files)

| Piece | What it does | Evidence |
|---|---|---|
| Safety shell | Any error becomes check or fold; raises are clamped to the legal range | Zero failed decisions in every run, including 500 real-engine tables with real event objects |
| Speed | Lookups only | Build machine, idle: median 9 microseconds, slowest 128, over 300,000 decisions |
| Starting hands | Simulated win-rate tables for two and three hole cards | Matches reference values within 1 point |
| All-in decisions | Compares expected tournament points for folding and committing, on the table's own payouts | Formula checked against brute-force simulation by a separate analyst (12 of 12 values within 2 standard errors) |
| Win rate when chips go in | Looked up against the opponent's likely range, not a random hand (two-card hands) | A fixed discount was wrong by up to 22 points for hands like K9; it made the bot shove 25% of hands where 11% was right |
| Uncalled chips | Chips we cannot match are no longer counted as winnable | Bug found by the analyst: the bot thought it needed 17% to call where the truth is about 41% |
| Field model | Reads `field.json` (measured fold and range curves) when present | Extraction checked against bots with known behaviour (always-fold measured 100%, never-fold 0%) |
| Table reading | Records how each seat answers raises; opens more hands, up to any two cards, when the players left are likely to fold | Lab: +5 to +7 points per table in three modelled fields, +1 in a wild one. Real engine: see below |
| Three styles | `baseline`, `aggressive`, `wide` (opens 40-50% of hands), one per table | Lab: all three beat every earlier version in every field |

### Results for the current bot

Lab, 1,500 paired tables per field, points per table (margin about 1.1):

| Field (assumed mix) | v1 baseline | Best v1 set found | Current baseline | Current aggressive | Current wide |
|---|---|---|---|---|---|
| Early | 15.6 | 24.9 | 25.1 | 26.8 | 27.5 |
| Mid | 13.5 | 21.6 | 21.1 | 23.3 | 23.7 |
| Late | 13.7 | 19.8 | 21.2 | 22.5 | 22.1 |
| Wild (maniacs, callers, shovers) | 17.7 | 20.2 | 24.1 | 23.9 | 22.4 |

Real engine, 500 tables, four seats of the current bot against two seats each of its two
predecessors: 14.45 against 10.36 and 10.74. All four current seats scored above all four
others. The three styles were within noise of each other there (14.0, 14.6, 14.0; standard
error 1.5).

Caution: the lab's opponents fold to 88-96% of raises. The size of the gain depends on the
real field folding too. The bot only widens when a seat's record supports it, so the
downside against callers is limited, but the +5 to +7 is an upper-range estimate.

## The all-in mathematics, in short (`analysis/pushfold_best_response.md`)

- The right shoving range is a cliff. While everyone folds often enough, any two cards are
  profitable; past that point the range drops to a value range (10-25% of hands by chips,
  5-20% once tournament points are counted) and barely moves. Near the cliff a 10-point
  error in the fold rate moves the range by 40-80 points; elsewhere under 10. So the fold
  rate must be measured to about 5 points per stack size and number of players behind.
- Calling an all-in needs more than pot odds: about 6 extra points of win rate with eight
  equal stacks, 9 with six, 16-18 on the four-player bubble, 8 with three left.
- Folds to a shove are not independent across opponents. In test data one opponent folded
  84% of the time, but everyone folded 63% with two behind where independence predicts 70%.
  The bot uses the directly measured "everyone folds" rate when it has 200 or more samples.
- Limits: the tables model one caller; with three or more loose players behind they run 2-5
  points too wide. No ante assumed.

## Using crowd data through the night

Results arrive about one round late: practice runs inform rounds 1 and 2; round N informs
round N+2. The loop after every history:

```bash
# on the build machine, with the downloaded file
python3.12 ~/practice/pipeline/field_model.py ROUND.jsonl.gz --out field.json --bot-dir <bot folder>
python3.12 ~/practice/pipeline/analyse.py ROUND.jsonl.gz
```

1. **Health first.** Any failed decision is fixed alone.
2. **Rebuild `field.json`** and put it in the bot folder. That alone updates the fold rates
   and ranges the all-in logic uses. Pool the last two histories if the newest is small.
3. **Project forward, do not copy.** For a rate that is drifting, use last value plus half
   the recent slope times the number of rounds ahead (`analysis/decomposition_drift_experiments.md`:
   error 9.5 against 15.8 for last-value under a Boston-sized drift, and nearly as good when
   there is no drift). With under 150 observations, shrink toward the default and ignore trend.
4. **Read the per-style table.** Follow the leader: put the best style on every table.
5. **Read the leak report** (points by situation) and the traits table (which habits go with
   high scores across teams). Change one thing, test it paired, ship only past two standard errors.

### Experiment schedule (from simulation of the weighted rounds)

| When | What to run | Why |
|---|---|---|
| Practice runs | Three styles, equal split | Free. 1,000 tables separates styles about 3.4 points apart |
| Round 1 | Equal split | Weight 1 of 21. 5,000 tables separates about 1.5 points |
| Rounds 2-4 | The leader on all tables, or a 2-way split only if two are within noise | Follow-the-leader lost least (0.06 points) of the schedules tested |
| Rounds 5-6 | One style, no experiments | 11 of 21 of the score |

Three-way claims need about 2.3 standard errors, not 2.

### What to change for which finding

| Finding in the data | Change |
|---|---|
| Field folds to raises less than 60% | Drop the `wide` style; raise `steal_start` and `steal_full` |
| Field folds to raises more than 85% | `wide` on all tables; lower `steal_start` |
| Everyone-folds rate to shoves below the cliff for our stack sizes | Nothing to edit: `field.json` already tightens shoves |
| We bust early on called shoves | Check `caller_top` against the measured calling range; raise `icm_margin` |
| Many 4th-5th places, few wins | More opens (`open_base`, `open_late`), bigger value bets (`bet_pot`) |
| Opponents raise our blinds constantly | Known weakness: the bot folds to about 89% of raises. Lower `flat_call` threshold cost or re-raise more against frequent raisers |
| Side-prize chasers appear (shovers, callers) | Per-seat records already stop steals against callers; call shovers by the measured range |

## Side prizes

Chasing a prize with a dedicated bot costs main-event points (about 6 per table at an
earlier regional). Modelled cost of switching in round 6 only: 1.7 weighted points; from
round 5: 3.1. Rule: no dedicated chasing while a top-five finish is in reach. If it is not,
chase one prize, on the smallest share of tables that still beats the current leader. The
hand histories record prize awards per team, so the leader's rate is visible.
All inputs here are assumptions until the rules are read.

## At the announcement

1. The variant's own decision (a discard, a bid, a reveal) takes the automatic choice until
   written. Pricing it with computed values is the first job of the build hour.
2. If the variant keeps two hole cards, every table here applies. If it changes them, the
   range table does not; regenerate with `pipeline/equity_gen.py` (Mac: 53 seconds for
   three cards) and the bot falls back to a fixed discount until then.
3. If the variant is an auction, the field's bid distribution is exactly a curve of the
   kind above: measure it in the first practice run and bid against it.
4. Unknown until tomorrow: the tournament's table-ID format (needed to split results by
   style; the pipeline detects it from our own behaviour and says if it cannot).

## What is not established

- How the real field plays. Every opponent model here is invented or scripted.
- That the lab's gains transfer in size. The direction (more aggression, stealing from
  folders, tighter all-in calls) agrees with the earlier regionals' published statistics.
- Play after the flop is still simple rules: bet two pair or better, call small bets with a
  pair. No bluffing, no reading of bet sizes.
- The bot never defends its blinds lightly, so a field that steals as we do will take them.
- Multi-way all-ins are modelled as one opponent.

## Independent verification (`analysis/verification.md`)

A separate analyst re-derived the key results without using the original scripts.

| Claim | Verdict |
|---|---|
| Payout (ICM) calculation, both versions | Confirmed on 600 random cases, difference 2e-12 |
| Win-rate-against-a-range table | Confirmed on 59 entries by fresh simulation, largest difference 0.0014 |
| Heads-up equilibrium at 10 big blinds (shove 58.6%, call 37.6%) | Confirmed with an independent solver: 58.57% and 37.62% |
| All-in accounting | Confirmed exactly on 11 cases; wrong in two spots outside them (fixed below) |
| Field-model extraction | Confirmed: single-opponent fold rate identical (4,652 of 5,552) |
| Score decomposition | Confirmed on 500 tables, error 1.8e-15 |

Defects it found in the bot, and what was done:

| Defect | Status |
|---|---|
| Two bigger stacks all-in ahead: only one stack's unmatchable chips were removed (needed 23% to call where 40% is right) | Fixed; test added |
| First-in shove with less than a big blind ignored unmatchable chips | Fixed |
| Calling a smaller all-in shoved our whole stack into the players behind | Fixed: the bot now just calls |
| Measured "everyone folds" rate jumped between 3 and 4 opponents behind because of a sample-size cut-off | Fixed: each cell is blended with the per-opponent estimate; test added |
| Nobody left who can fold was treated as a certain steal | Fixed |
| Stack depth used chips behind where the field model uses the whole stack | Fixed |
| In the three-card practice variant the range table is never used, so the bot falls back to a fixed discount | By design; applies to any variant that changes the hole cards until a table is generated |

After the fixes, 400 real-engine tables: the fixed bot 13.5 points per table, the previous
build 13.1 (within noise), the build before the table-reading 9.8; zero failed decisions.
Timing on the idle build machine: slowest decision 128 microseconds over 300,000.
Not checked by anyone: behaviour against the real tournament's SDK and field.

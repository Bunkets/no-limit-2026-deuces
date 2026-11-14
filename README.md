# Deuces: a poker bot for No Limit 2026 (Pittsburgh regional)

Team Deuces' entry in the No Limit 2026 bot-building tournament, Pittsburgh regional,
12 November 2026. Two people, one evening, built with AI coding assistants. This repo is
the working record: the bots, the tools that analysed each round, the simulations, and the
notes written under the clock.

**Result: 66th of 112 teams** (weighted total 407.6; 5th place had 565.1, 1st had 598.3).
We scored at about the field median in every round and did not qualify for the finals.

## The game

- 8-player no-limit hold'em sit-and-go tables, 2,000 chips, blinds rising every 20 hands,
  250-hand cap. Points by finishing place: 50 / 30 / 20 for the top three, nothing below.
- The variant, announced at the start: **three hole cards, two boards, one discard after
  the turn**. Each board awards half the pot.
- One Python `act(state, memory)` call per decision, 1 ms limit, no state between calls
  except 64 KB of per-table memory. A failed decision is played as check or fold.
- 60-minute build with unscored practice runs, then six scored rounds 20 minutes apart,
  weighted 1, 2, 3, 5, 8, 13. Each bot played 20,000 tables per scored round.

## How each round went

| Round | Weight | Bot | Points per table | Rank | 5th place | Median |
|---|---|---|---|---|---|---|
| 1 | 1 | v6 with a looser short-stack call | 13.07 | 54 of 109 | 18.4 | 13.0 |
| 2 | 2 | same family (`cd08-base`) | 12.43 | 63 of 111 | 18.1 | 13.0 |
| 3 | 3 | baseline plus blind defence | 11.67 | 72 of 112 | 17.8 | 13.3 |
| 4 | 5 | leader profile (`final_bots/leader-split`, all seats) | 13.16 | 56 of 112 | 17.8 | 13.1 |
| 5 | 8 | leader arm vs bold arm, split by seat | 12.90 | 63 of 112 | 17.7 | 13.2 |
| 6 | 13 | leader clone v4 (`clone_bot`) | 12.75 | 66 of 112 | 17.9 | 13.7 |

Par is 12.5 points per table. Zero failed decisions in every round.

## What the bot does

- **Lookups only.** Every table is built at import; a decision takes about 10 microseconds.
- **Starting hands** are ranked by simulated win-rate tables for two and three hole cards,
  including the chance of winning only one of the two boards.
- **All-in decisions** compare expected tournament points (ICM on the table's payouts) for
  folding against committing.
- **The discard** keeps the two cards with the best made hand plus draws across both boards.
- **After the flop** each board is scored separately; only a hand strong on both boards
  plays for a whole stack.
- **Arms by seat.** The bot picks a parameter set from its seat number. Seats are random
  per table and recorded in the hand history, so one run compares arms on the same field.

## What worked

- **Reliability.** No failed decision in about 15 million live decisions.
- **The pipeline.** `pipeline/` turned a 300 MB round history into per-team behaviour,
  fold curves and a points-by-situation report in under a minute.
- **Seat-split experiments.** The only comparisons we could trust. Two clean results:
  - copying the top eight teams' action frequencies beat our previous bot by
    +1.87 points per table (5.2 standard errors, 5,000 tables per arm);
  - shoving over a single open raise with 8-40 big blinds added +0.77 (2.9 standard
    errors, about 10,000 tables per arm, in a scored round).
- **Independent verification.** A second pass re-derived the maths and found seven real
  defects in the all-in code before any of it was used live.

## What did not work

- **Local simulation as a guide.** Bots that beat their predecessors against our own
  earlier bots, or against invented opponents, did not improve against the real field.
  One such version (v8) scored 12.78 live after winning locally.
- **Comparing separate runs.** The field grew and changed between runs; the same bot went
  from rank 17 of 82 to rank 38 of 105. We lost about 40 minutes to this before switching
  to seat splits.
- **Changing several things at once.** v8 changed five; its result could not say which hurt.
- **The backbone.** Play after the flop stayed a 0-to-4 score per hand, with no real
  estimate of winning chances, no draws and no read on bet sizes. Frequency copying closed
  about 2 of the roughly 5 points between us and the top five; the rest needed a better
  model of the game, which we never built.
- **Two uploaders.** Uploads minutes before a snapshot replaced each other more than once.

## What the leaders did differently

Measured from round 2 (5,005 tables), the top eight teams against us:

- facing a raise they re-raised 17%, 27%, 45% and 70% of the time (8-handed down to
  heads-up) where we re-raised 3%; they almost never just called;
- they opened and shoved more as the table shrank;
- they bet about 80-100% of the pot after the flop where we bet 63%;
- they won 24% of their tables; we won 8%.

## Layout

| Path | What |
|---|---|
| `practice-bot/bot/` | The main bot line (v5 to v8b) and its data tables |
| `practice-bot/final_bots/` | Bots uploaded in the scored rounds, including the seat-split arms |
| `practice-bot/clone_bot/` | The leader-clone line that played round 6 |
| `practice-bot/pipeline/` | Hand-history analyser, field model, equity table generator, arms-by-seat report |
| `practice-bot/lab/`, `sim/` | Simulation lab and a stand-in simulator (plain hold'em) |
| `practice-bot/analysis/` | Analyses and reports written during the event |
| `practice-bot/tests/` | Legality, unit and timing tests with a stand-in SDK |
| `practice-bot/STRATEGY.md`, `RUNBOOK.md` | The plan and the checklists, written before the variant was known |
| `reports/`, `research_notes/` | Pre-event research on low-latency poker bots |
| `CLAUDE.md` | Working rules for AI sessions on this project |

Hand histories are not included: they are about 1 GB and contain other teams' play.
The organisers' starter kit is not included either.
Other teams' names are replaced with aliases (`Team-001` and so on) throughout, and this
public copy starts from a single commit; the working history is kept privately.

## Running it

```bash
cd practice-bot
python3 tests/test_bot.py                              # legality, unit checks, timing
python3 sim/simulator.py 2000                          # stand-in simulator, plain hold'em
python3 pipeline/analyse.py HISTORY.jsonl.gz           # per-team behaviour and our results
python3 pipeline/field_model.py HISTORY.jsonl.gz --out field.json --bot-dir bot
python3 pipeline/arms_by_seat.py HISTORY.jsonl.gz 2    # points per seat-split arm
```

The tests use `tests/fake_sdk.py` in place of the tournament SDK. The equity generator
needs `eval7`.

## If we did it again

1. Split by seat from the first practice run, one change per arm.
2. Profile the top teams in the first history, before tuning anything of our own.
3. Spend the build hour on a real estimate of winning chances after the flop.
4. One person uploads, and nothing goes up in the last two minutes before a snapshot.

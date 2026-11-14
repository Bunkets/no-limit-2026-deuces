# No Limit 2026 Pittsburgh: runbook

Team Deuces. Written the night before, so any session can pick up from here.
Anything marked UNCONFIRMED must be checked against the real kit tomorrow.

## Where things are

| What | Where |
|---|---|
| API key (owner-only file) | `~/.config/no-limit-2026/api-key` on the Mac |
| Build machine | `ssh no-limit-2026-build` (ubuntu@<build machine address>, 2 cores, Python 3.12) |
| Real kit tomorrow | `~/work/starter-kit` on the build machine (installed by `/no-limit-2026-setup`) |
| Practice kit (Bay Area, first regional) | `~/practice/poker_sequoia/kit` on the build machine |
| Our bot (upload folder) | `bot/` here: `agent.py`, `equity2.json`, `equity3.json`, `ranges2.json`, and `field.json` once measured; current copy on the machine at `~/practice/bot-v4` (older: `bot-v3`, `bot-v2`, `our-bot`) |
| Strategy and evidence | `STRATEGY.md`; session guide `../CLAUDE.md` |
| Field model from a history | `pipeline/field_model.py` (schema `pipeline/FIELD_MODEL.md`) |
| Simulation lab | `lab/` (`stage5_current.py` compares the current bot across modelled fields) |
| Git repo | this folder's parent; bare copy on the build machine at `~/repos/deuces-bot.git` |
| Legality and timing test | `tests/test_bot.py` (uses `tests/fake_sdk.py`) |
| Stand-in simulator | `sim/simulator.py` (plain hold'em only) |
| Hand-history analyser | `pipeline/analyse.py`; copy at `~/practice/pipeline` |
| Equity table generator | `pipeline/equity_gen.py`; needs eval7 |
| Table generation on the Mac | `.gen-env/bin/python pipeline/equity_gen.py ...` (8 cores, about 5x the build machine) |
| Research report | `../reports/Low latency poker bot edge.md` |

## Format facts (from the Pittsburgh format page)

- 8 players, 2,000 chips, blinds from 10/20 rising every 20 hands, 250-hand cap, points 50/30/20.
- 60-minute build after the announcement. Practice runs of about 1,000 tables every 10 minutes
  during the build; they do not count.
- Six scored rounds, 20 minutes apart, weights 1x to 6x (rounds 4-6 are 71% of the score).
  At least 5,000 tables per bot per round.
- Results normally arrive in the following 20-minute window: round N's data mostly shapes round N+2.
- Each round snapshots the active bot at its start. A passing upload becomes active automatically.
- 1 ms per decision, 100 ms bank per table, no bank in the upload test match.
- Side prizes are announced with the variant; their awards appear in hand histories as
  `prize_<name>` events (seen in the Bay Area kit; UNCONFIRMED for Pittsburgh).

## Timeline

| Minute | Main session | Helpers |
|---|---|---|
| 0-5 | Run `/no-limit-2026-setup` to install the kit; upload the kit's template bot unchanged | Helper A: rules and prizes |
| 5-15 | Read `RULES.md`, `README.md`, `AGENTS.md`; fix any name differences in `bot/agent.py`; run `poker-agent check` and a 50-table `play` | Helper B: variant tables on the Mac |
| 15-25 | Upload the ported bot (catches a practice run) | |
| 25-45 | Write the variant's own decision using Helper B's tables | Helper C: analyse the first practice history |
| 45-55 | Paired test against the previous upload; upload; confirm it shows Ready and active | |
| Each round | One change set at most; failed decisions are fixed first and alone | Helper C on each new history |

## Before every upload

1. `python3.12 tests/test_bot.py` on the build machine: PASS, nothing over 1 ms.
2. `poker-agent pack <bot folder> out.zip`: check passes.
3. `poker-agent play` 8 seats, at least 200 tables: zero failed decisions for our bot.
4. Upload-test conditions: heads-up against `examples/check_or_fold`, 1 ms, no bank.
   UNCONFIRMED flags; the Bay Area team used `--players 2 --bank 0 --hand-cap 20` on their own runner.
5. Only one person uploads. Confirm Ready and active on the team page.

## Ship rule (fixed in advance)

A strategy change ships only if, on the same seats and deals, it beats the current bot by
more than two standard errors, with zero failed decisions. Otherwise ship nothing.

## Helper briefs (paste as the task for a background agent)

### Helper A: rules and prizes (at the announcement)

Read `~/work/starter-kit/RULES.md`, `README.md` and `AGENTS.md` on `no-limit-2026-build`, and
the variant file under `sdk/engine/src/poker_engine/variants/`. Report, in this order:
(1) every way the variant differs from standard hold'em, with the exact action kinds, phases
and state fields a bot must handle; (2) the exact definition of each side prize and how it is
counted; (3) the blind schedule, antes, payouts and hand cap as coded; (4) anything in the
rules that a bot could get wrong and lose a decision. Quote file and line for each point.
Do not edit anything.

### Helper B: variant tables (after Helper A's first point)

Using `pipeline/equity_gen.py` with `.gen-env/bin/python` on the Mac, generate starting-hand
equity tables for the announced variant: choose `--hole` and `--use` to match it, opponents
1,2,3,5,7, at least 4,000 samples. If the variant needs something the generator cannot model
(board changes, exposed cards, an auction), say so and propose the smallest extension; do not
guess. Save to `tables/` and report the file, the class count, the time taken and three
sanity-check values. Do not edit `bot/`.

### Helper C: field analysis (each practice run and each round)

A hand-history file is at <path> on `no-limit-2026-build`. Run
`python3.12 ~/practice/pipeline/analyse.py <path> --json <out>` and report: our points and
finishing places; failed decisions; how we bust; the field's middle values for entering,
raising, folding to raises and folding to all-ins; the count of each bot type; the leaders
of each side prize; and the three biggest changes since the previous report. Add the
variant's own event kinds to the analyser only if asked. Do not edit `bot/`.

## Decision table after each report

| Finding | Change |
|---|---|
| Any failed decision | Fix it alone; no strategy change in the same upload |
| We bust early, mostly on shoves | Lower `fold_to_shove`, raise `icm_margin` |
| Field folds to all-ins more than assumed | Raise `fold_to_shove`, raise `shove_max` |
| Many middle finishes, few wins | Raise `open_base`/`open_late`; use the aggressive style everywhere |
| Raises get called too often | Lower opens; raise `bet_pot` for value |
| Nothing clear | Ship nothing |

## Known gaps in the bot

- `fold_to_shove`, `called_discount` and `call_discount` are guesses until measured.
- All-in maths models one opponent; several sometimes call.
- The variant's own decision takes the automatic choice until written.
- The analyser cannot yet split results by style (table ID mapping UNCONFIRMED).

## State of the machine tonight

- SSH login, file transfer and the alias all work; one SSH key (ours) is registered.
- Claude app is not connected to the machine; Codex is installed but not signed in.
- The site still returns 404 for the starter kit: variant not announced.

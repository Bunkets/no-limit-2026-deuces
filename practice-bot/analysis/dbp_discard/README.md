# Double-board pineapple: test harness and a second discard method

Written 2026-11-12 during the build hour by my teammate's session on the build machine.
The bot stays v6 (`bot/agent.py`); nothing here is imported by it.

## harness.py: real-engine test with failures split by cause

    ~/work/starter-kit/.venv/bin/python harness.py TABLES SEED BOTDIR [BOTDIR ...]

Give 2 to 10 bot folders (repeat a folder for more seats). Bots run in-process on the kit's
engine. Per folder it prints points per table, places 1-8, average final chips, decisions
over 1 ms, exceptions, illegal actions, decision times by phase (preflop, flop, turn, discard,
river) and interface checks (`state.variant["boards"]` shape, discard state, raise inside the
legal range, two cards on the river). A slow decision is counted but still applied, so the
points are not blurred by machine load. Timing is only meaningful on an idle machine.

## dbp.py, discard_table.json, calibrate.py: a table-based discard

`dbp.choose_discard(cards, board1, board2)` returns the index to discard. It looks up a win
chance for (two kept cards, one four-card board) from features (made hand, pair position,
flush draw, straight outs) and keeps the pair with the highest sum over the two boards.
Pure Python, no eval7. `calibrate.py calibrate 150000 11` rebuilds the table;
`calibrate.py test N SEED` compares discard rules on the same deals.

## Results (all from this machine, 2026-11-12)

| Test | Result | Source |
|---|---|---|
| Table discard minus engine default (discard lowest), heads-up showdown, no betting, 40,000 deals, seeds 777 and 9001 | +0.049 and +0.052 pot share (± 0.001) | calibrate.py |
| Table discard minus "best made hands, no draws", 60,000 deals, seeds 777 and 4242 | +0.002 and +0.003 (± 0.0006) | calibrate.py |
| v4 bot + this discard + both boards after the flop, against v6, 4 seats each, 200 tables, seed s7 | 13.12 against 11.88, standard error about 0.65 each: inside the noise | harness.py |
| Illegal actions, exceptions, interface checks, v4, v6 and the candidate | zero | harness.py |

## Not verified

- Timing. Every run was made while other matches were running (load 2.5 to 3.5 on 2 cores).
  Under that load about 3 in 1,000 decisions exceeded 1 ms for v6 and the candidate alike;
  the discard was the slowest path for both (v6 median 123 microseconds, table method 159).
  Rerun on an idle machine before trusting or dismissing this.
- This discard has not been tested inside v6, only inside a copy of v4.
- Calibration is heads-up with no betting; multi-way pots are not modelled.

Format note: the site's format page gives round weights 1, 2, 3, 5, 8, 13 (rounds 4 to 6 are
81% of the score), not 1x to 6x.

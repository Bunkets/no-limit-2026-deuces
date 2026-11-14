# Hand-history pipeline

Standard library only; tested with python3.12 on the build machine (`python3.12 -S`).
Files: `pipeline/analyse.py` (unchanged), `pipeline/field_model.py` (new),
`pipeline/FIELD_MODEL.md` (schema of field.json). Copies are in `~/practice/pipeline/`
on `no-limit-2026-build`.

## Commands

    # per-team rates, our places, bust causes, side prizes (existing report)
    python3.12 ~/practice/pipeline/analyse.py ROUND.jsonl.gz --json report.json

    # field model + leak report + traits + per-style split, one pass
    python3.12 ~/practice/pipeline/field_model.py ROUND.jsonl.gz --out field.json --bot-dir ~/practice/our-bot

    # several files pooled; only some reports; real-tournament table-ID format given by hand
    python3.12 ~/practice/pipeline/field_model.py R1.jsonl.gz R2.jsonl.gz --out field.json \
        --bot-dir ~/practice/our-bot --report field,leaks --table-id-format '{iteration}:{table}'

On the Mac: `python3 pipeline/field_model.py analysis/data/real_engine_mixed300.jsonl.gz --out field.json --bot-dir bot`.

Options: `--report field,leaks,traits,styles` (default all), `--min-hands N` (traits,
default 300), `--top N` (rows in long tables), `--equity-dir` (default: the bot folder),
`--sdk-stub` (stand-in SDK file; a built-in stand-in is used if none is found).

## What each report does

- **field** writes `field.json` (see FIELD_MODEL.md) and prints it: per-opponent fold
  to first-in shoves and opens, everyone-folds rate by players behind, hands shown after
  preflop all-ins, measured win rate when called, postflop fold-to-bet by size.
- **leaks**: our change in expected points per hand (`equity_after - equity_before`),
  totalled by what we did, our stack in big blinds, players remaining, blind level, and the
  most costly full cells. Checks start + changes = final points on every table.
- **traits**: each opponent team's points at our tables against six rates, with Pearson
  and rank correlations, a 95% range, the noise share, and a joint fit when there are at
  least 30 complete teams.
- **styles**: labels each table with `style_for(table_id)` from agent.py and compares
  points per style (unpaired, with standard errors).

## Table ID finding

`state.config.table_id` is a string set by whoever constructs the table
(`SitAndGo(table_id=...)`, `sdk/engine/src/poker_engine/table.py:128`). The only call in
the kit is local play, `sdk/agent-sdk/src/poker_agent_sdk/cli.py:115`:
`table_id=f"local-{number}"`, where `number` is the history's `iteration` and `table` is
always 0. The tournament runner is not in the kit, so the production format is unknown.

The analyser therefore checks the format against our own behaviour: the styles differ in
`push_fold_bb` (10 and 12), so a first-in raise with 10 to 12 big blinds is an all-in
under one style and a normal raise under the other. With `--table-id-format auto` it tries
11 candidate formats and accepts one only with 20+ such raises and 95% agreement; otherwise
it prints UNDETERMINED. Local files: `local-{iteration}` 100% (63/63 and 211/211); every
other candidate 50 to 61%. If the real format is none of the candidates, read one
`state.config.table_id` on the night and pass it as `--table-id-format`.

## Test results

Files: `analysis/data/real_engine_500.jsonl.gz` (us + 3 check_or_fold + 4 min_raiser) and
`analysis/data/real_engine_mixed300.jsonl.gz` (4 our-bot, 2 old-bot, check_or_fold,
min_raiser; 300 tables, 43,622 hands; made with the organisers' engine).

| Check | Expected | Got |
|---|---|---|
| check_or_fold folds to first-in opens | 100% | 60,604/60,604 (500 file); 11,968/11,968 (mixed) |
| check_or_fold folds to first-in shoves | 100% | 94/94; 563/563 |
| min_raiser folds to opens / shoves / bets | 0% | 0/3,146, 0/157, 0/290; 0/1,119, 0/28, 0/171 |
| min_raiser's shown hands (keeps its first two cards = random) | mean percentile 0.50 | 0.496 (n=2,366) |
| fold to first-in shove, recounted by a separate 30-line script | same | 4,652/5,552 both |
| percentile and win rate vs `agent.hand_strength` | identical | max difference 0 on 6,000 hands |
| start + sum of hand changes = final points | 0 | max 7e-15 on 800 tables |
| style labels vs behaviour | 100% | 63/63 and 211/211 |

Run time on the build machine: 500 tables (52,289 hands) 1.9 s; 300 mixed tables 1.7 s
(5 ms per table). Projected for 5,000 tables: 20 to 30 s, more if real tables run longer.

## Limits

- Field numbers from local files describe our own bots and scripted bots, not the real field.
- `shove_range` only contains called shoves; shown hands are the two cards kept after the
  flop, not the three dealt.
- Win-rate discounts need about 400 showdowns for a standard error of 0.025.
- Postflop bettor strength is not computed. Shoves over limpers are not counted as first-in.
- With late-game resampling enabled, the file shows one continuation only; per-hand equity
  still telescopes but final points are not the official ones.
- Traits: correlation only; in local files there are 7 "teams", so the numbers mean nothing.
- Style split is unpaired. In the mixed file all four of our copies at a table share the
  table's style, so that file's style gap is not a fair comparison.

# Independent verification (2026-11-12)

All checks re-derived with new scripts in `analysis/verify/` (none of the original analysis scripts were run,
except `pipeline/field_model.py`, which item 5 required). `bot/` was read only.

| # | Claim | Verdict | Evidence (my numbers) |
|---|---|---|---|
| 1 | `icm`, `icm_one` are Malmuth-Harville | CONFIRMED | 600 random stack sets, 2-8 players (incl. zero stacks, extreme ratios), payouts [50,30,20], [50,30,20,0,...] and truncated: max abs difference 2.1e-12 points for both functions |
| 2 | `bot/ranges2.json` equities | CONFIRMED (one caveat) | 59 entries by my own eval7 Monte Carlo. With the published rank order: 11 entries, max abs diff 0.0014, max z 1.3. With my own ranking: 48 entries, 46 within 2.4 SE; two x=20 entries off (AKs -0.0073, JJ -0.0046) purely because near-tied classes at the 20% boundary rank differently in my noisier ranking; same entries with their order: diff 0.0000. x=100 column vs my win rate against a random hand, all 169 classes: mean diff -0.0002, RMS 0.0025 (= my SE), max 0.0067 |
| 3 | HU chip-EV Nash at 10 BB = 58.6% / 37.6% | CONFIRMED | My fictitious-play solver on `hu169.json` (20,000 iterations): SB shoves 58.57%, BB calls 37.62%, exploitability 0.00002 / 0.00004 BB. Matrix entries by direct MC (300k each): AA v KK 0.8206 (table 0.8197), AKs v QQ 0.4618 (0.4595, 2.5 of my SE, within their stated SE), 72o v AA 0.1181 (0.1188), JTs v 22 0.5375 (0.5382), A5o v K9s 0.5575 (0.5586) |
| 4 | `_allin_ev` accounting, incl. `uncalled` | CONFIRMED for the four requested spots; WRONG in two spots outside them | (a) first-in 8 BB shove vs equal, shorter and bigger big blind, from button and small blind; (b) call vs a stack covering 6x, all-in or not; (c) call vs smaller all-in; (d) three 3-handed spots: ev_fold and ev_commit equal my exact side-pot model to 4 decimals in all 11 cases. Wrong: see defects D1, D2 |
| 5 | field_model.py extraction | CONFIRMED (definition difference explained) | Single-opponent clean fold rate: mine 4652/5552 = 0.8379, theirs identical (all four depth buckets identical too). All-fold with 2 behind: denominators identical (965); mine 623 = 64.56%, theirs 607 = 62.90% (+1.66 pp). All 16 hands: every opponent with chips folded but a blind was already all-in from posting, so the shove still went to showdown. field_model counts "won without showdown", which is what the bot's formula needs; with that rule I get 607/965 exactly |
| 6 | Score decomposition on real_engine_500 | CONFIRMED | 500 tables: max abs(first equity_before + sum of deltas - last equity_after) = 1.8e-15; equity_after always equals next hand's equity_before; mean final value 15.0200; mean points from my own bust-order placing 15.0200 (identical per table) |
| 7 | Preflop decision code review | DEFECTS FOUND | see below |

## Defects and hazards in `bot/agent.py` (line numbers as of this read)

- **D1 (L707, with L603/L636). Two or more covering all-ins ahead of us.** `uncalled = top - my_bet - stack` removes only one
  opponent's excess; the second opponent's excess stays in `pot` and is counted as winnable. Example (7 alive, we have 800,
  two players all-in for 5,000 each): function says win leaves us 6,650 chips, truth 2,450. ev_commit 9.93 vs true 5.69
  (fold 7.51); required equity 22.7% vs true 39.6% (17 points too loose). The bot calls where folding is right.
- **D2 (L678-680). First-in branch never passes `uncalled`.** Only matters when our stack is below the big blind
  (stack 60, blind 100): required equity 28.8% vs true 35.5% (6.7 points too loose); chip amounts are tiny.
- **D3 (L283-284, L333). Range table is dead code in the variant found in both data files.** `flop_discard_reveal` deals
  three hole cards; `eq_vs_range` returns the fallback for any hand that is not two cards, and `_apply_field` skips flagged
  call/shove ranges (`_F_CALLER`, `_F_SHOVER` stay empty). So `ranges2.json`, `caller_top`, `raiser_top`, `_SHOVER_DEFAULT`
  never affect a preflop decision there: the bot uses `eq - 0.14` (FIELD_MODEL.md reports measured discounts of 0.070 / 0.098).
- **D4 (L705-709). Evaluates a call, executes a shove.** Facing a smaller all-in (`vstack = 0`, so `extra = 0`) the EV risks
  only `to_call`, but the action is `_raise(1 << 60)`: with live players behind, the whole stack goes in.
- **D5 (L324, L357-362). Cliff at the 200-sample cut.** With the mixed300 field model loaded, fold_prob is 0.627 at 3 behind
  (measured) but 0.42-0.51 at 4 behind (`p1 ** 4`), while the measured value there is 0.645 (den 186, just under the cut).
- **D6 (L361-362).** `behind == 0` gives fold_prob = 1.0 (certain uncontested win) when the only opponents left are already all-in.
  Pot odds are large in these spots, so the practical effect is small.
- **D7 (L673).** Depth bucket uses chips behind after posting; field_model buckets by `stacks_before`. Blind seats near a bucket edge
  read the neighbouring bucket.

No unit errors found (percent vs fraction are consistent in `eq_vs_range`, `_apply_field`, `_fold_prob`), no reachable division by
zero, no missing-key path that escapes the `try/except` guards.

## Could not check

- Behaviour against the real `poker_agent_sdk` (only `tests/fake_sdk.py` is available): the non-betting phase fallback (L647),
  field names, and whether `pot` / `to_call` really follow the semantics stated in the task.
- `equity2.json` / `equity3.json` values and the three-card `eq` used in D3's fallback path.
- Multi-way all-ins beyond the one case in D1; ICM vs chip-EV solver configurations other than heads-up 10 BB.

## Files

`analysis/verify/`: `v1_icm.py`, `v2_ranges_mc.py` (+ `.json`, `.log`), `v2b_ranges_their_order.py` (+ `.json`), `v3_hu_nash.py`,
`v3_matrix_mc.py` (+ `.json`), `v4_allin.py` (+ `.json`), `v5_field_mine.py`, `v5_field_theirs.json` (field_model.py output),
`v6_decomp.py`, `v7_code_probes.py`, `common.py`.

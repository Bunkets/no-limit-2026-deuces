# Round 2 and the final bot (baseline + defend), 19:45

Uploaded: `bot-final-defend.zip` (2cc10efa), active. Code: `practice-bot/final_bots/baseline-defend/`.
It is v6-cd08 with (1) the baseline style on every table and (2) one change facing a raise
before the flop: with a stack of 20 big blinds or less it continues with the top 35% of hands
when the call costs at most 20% of the stack (20-30 big blinds: top 20%, cap 15%); the
previous values were top 10% and a 10% cap.

## Results
- Round 1 (weight 1x), v6-cd08 mixed styles: 13.07 +- 0.24, rank 54 of 109, 11.3% firsts.
- Round 2, baseline style only: 12.43 +- 0.23, rank 63 of 111, 7.9% firsts (first-place share fell 3.4 points).
  Open rate fell from 41% to 25.6% of first-in hands (first 800 tables).

## Biggest leak, confirmed in both rounds
Folding to a raise before the flop costs 8.1 points per table in round 1 (20,000 tables) and
9.6 in round 2 (first 800 tables): 45 hands a table at -0.13 to -0.56 points a hand. The
bot continues with only the top 10-15% of hands at 12-30 big blinds; the field folds 77% of the
time to raises and we fold 90%. In round 1, going in beat folding for the hands it did play
(for example vs a raise costing < 15% of stack at 12-20 big blinds: top 3% +2.5, 3-6% +1.4,
6-10% +0.7 points a hand over folding; selection bias applies).
Second: after we open and are re-raised we fold 3.2 hands a table for -2.8 points a table in
round 1 (1.5 hands, -1.7 in round 2). Not changed.

## Paired tests (local, matched tables; opponents are local bots)
| Candidate vs baseline-only bot | Tables | Difference | Busts (5th-8th) |
|---|---|---|---|
| defend d1 (35%/20% at <=20bb; 20%/15% at <=30bb), shipped | 527 | +1.77 +- 0.75 (2.4 standard errors) | 33.8% -> 33.0% |
| defend d2 (50%/25%; 30%/20%) | 527 | +1.10 +- 0.80 (1.4 standard errors) | 33.8% -> 36.6% |
Zero exceptions and illegal actions in either. d1 passes the 2-standard-error rule (it was
+1.12 +- 0.80 at 466 tables, so the estimate moves with the sample); d2 does not and raises busts.

Scripts: `decision_tables_pass1.py` (first decision by hand strength, stack, action),
`decision_tables_pass2_reopen.py` (second decision after we opened).

---

# Practice 5 (bot final-defend) and the short-stack fix, 19:51

Uploaded `bot-final-c1.zip` (5ff5fc84), active. Code: `final_bots/baseline-defend-shortfix/`.

Practice 5 (5,000 tables): 11.80 +- 0.45, rank 66 of 112 (round 2: 12.43, round 1: 13.07; field median 13.0-13.3 in all three).
First 800 tables: folding facing a raise cost 7.46 points a table (round 2: 9.57), but the points won
by continuing fell from +2.79 to +0.78, so the wider defence at 20 big blinds or less netted about zero.
New loss line: call a raise at <= 20 big blinds then fold the flop, -521 points over 319 hands.
Largest remaining loss: fold to a raise at <= 10 big blinds, -2,108 points (-2.7 a table).
At <= 12 big blinds facing a raise, going in beat folding for the top 30% of hands
(+0.13 to +1.4 a hand) and lost for hands below the top 45%.

Change (c1): at <= 12 big blinds facing ANY raise (before: only all-in), win-rate discount 0.05
(was 0.08 / 0.14) and no ICM margin (was 0.1). Paired test vs final-defend, 100 tables so far:
+3.90 +- 1.25 (3.1 standard errors), 0 exceptions, 0 illegal actions. Early sample; keep testing.
Also noted: first places were 11.3% in round 1 (mixed styles) vs 7.9% (round 2) and 7.5% (practice 5)
with baseline only; wide-style-everywhere tested +3.6 +- 3.2 at 61 tables (not shipped).


## Limits and what is not verified

- **Opponents are random hands that never fold.** Every share in sections A-C and E, and the table inside
  `postflop_patch.py`, is against random three-card hands taken to showdown. A real opponent who bets, calls or
  raises holds better than random, so every share is too high for us once money goes in. Section D measures the size
  of that for one opponent: against the better half of hands a middling share drops by about 0.09, against the best
  ~28% by about 0.15-0.18, against the best ~16% by about 0.20. The margins in `postflop_plan` come from those drops.
  Which slice a real bettor is in is a guess; multiway drops were not measured.
- Numbers affected by this: all "mean share" columns, the fair-share comparisons in section E, and the thresholds.
  Not affected: the ranking of hands (top pair above bottom pair, draws above nothing), which is what the
  correlation measures, although the ranking against strong ranges will differ somewhat (draws and sets hold up
  better than one pair).
- Share is showdown share with no further betting. It ignores chips won or lost on later streets, fold equity,
  position, stack depth and tournament-points (ICM) effects. A draw's share is only realised if it gets to showdown.
- The discard rule used for all players is the bot's own (`_keep_value` logic re-implemented with eval7). Opponents
  with a different discard rule change the numbers slightly.
- The feature takes the best made bucket and the best draw bucket over the three two-card keeps, per board
  independently. A hand that needs different cards on each board (for example A-A-K with an ace on one board and a
  pair of kings on the other) is rated as if it kept both; on the turn this overstates it. It shows up as the
  over-prediction in the top predicted bins of table B2 (predicted 0.88, true 0.82).
- N above 3 is not simulated; `postflop_share` extrapolates geometrically from N=2 to N=3 values. Unverified.
- Kicker is only used for top pair (J or better). Flush rank (nut or not), set versus trips, and straight draws on
  paired or three-suited boards are folded into coarse buckets; cells with few samples are shrunk to their parent
  (made bucket + draw, then made bucket), shrink weight 20 samples.
- Each reference share is a 200-rollout estimate (noise about 0.02-0.03); part of every MAE is that noise.
- `postflop_plan` thresholds were derived on paper from pot odds plus the section D drops. They were NOT tested in
  play against the tournament field or in the local simulator, and the patch is not wired into `bot/agent.py`.
- Timing was measured on this machine with Python 3.12 while other jobs were running; the tournament machine may differ.

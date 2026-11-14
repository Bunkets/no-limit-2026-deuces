# Leader clone (bot-leader-clone-v2.zip, d0e9ea8b)

Built from scratch (no earlier strategy code) to copy the top five teams of round 3
(Team-050, Pluto, Team-038, Team-022, Team-024) from their public
actions in hand histories (round 1, round 3 first 1,000 tables, practices 4 and 5; newer data
counts double). Reused as data only: `equity3.json` (3-card hand ranking) and `dbp.py` /
`discard_table.json` (discard; the leaders' discards are not visible in histories).

`extract.py` counts leader actions by situation: stack depth, players left, position, price of the
call (preflop); street, heads-up or not, size of the bet faced (postflop). `mktab.py` turns counts
into `clone.json`. The bot plays the top share of hands (by 3-card equity percentile preflop,
by made-hand strength across both boards postflop) that the leaders continue with in the same spot.
Two corrections after checking the clone's own frequencies against the leaders': after we open and
are re-raised, our hand is judged within our opening range; turn/river bet rates scaled up.

Frequencies, leaders vs clone (real engine, 150 tables, self-play seats): first-in fold/raise/shove at
<=8 BB 0.47/0.08/0.43 vs 0.48/0.04/0.41; facing a small raise 0.77 fold vs 0.76; flop bet when checked to
0.44 vs 0.44; turn 0.37 vs 0.41. Local paired test vs bot-final-c1 (old clone, before fixes, 224 tables):
+0.31 +- 1.77 points per table, more first places (67 vs 50) and more busts (45% vs 34%).
Local opponents are not the field. Tony's leader-profile seats scored +1.87 +- 0.35 over control in practice 6.
Speed: median 13 us preflop, 80 us discard, max 153 us. 0 exceptions, 0 illegal actions in local runs.

---

# v3, rebuilt 20:43 (bot-leader-clone-v3.zip, 6406dc58)

Why: practice 7 (real field, v2): 11.78 +- 0.34, rank 75 of 112; Pluto 18.83. On the first 500 tables the leaders
averaged 18.06 points a table to our 11.44, all of it in first-in spots (+6.12 vs +2.22), small raises faced
(+1.60 vs -1.33) and medium raises (+0.18 vs -0.43). The v2 table came mostly from older rounds and the leaders
had become more aggressive (<=8 bb first-in shove 57% vs our 40%; flop bet when checked to 56%, was 44%).
After a first-in raise at 12-50 bb the leaders win the blinds uncontested 53.5% of the time to our 45.3%, and fold
to a re-raise 17.2% to our 26.6%; once a flop is seen results are equal (-0.03 vs +0.02 a hand). Not explained:
why our raises meet more resistance. Raise size is the same (2.2 vs 2.25 bb).
v3: table rebuilt from the newest data only (practice 7 counts double, round 4 once; top six of those rounds:
Pluto, Team-024, Team-036, Team-050, Team-038, Team-022).
Self-play frequencies vs the leaders (150 tables): first-in <=8 bb fold/shove 0.41/0.55 vs 0.41/0.53;
facing a small raise fold 0.68 vs 0.68; opened then re-raised, fold 0.72 vs 0.70; flop bet 0.56 vs 0.56,
turn 0.42 vs 0.36, river 0.32 vs 0.26 (bet rates scaled up by 1.2 and 1.5). No real-field result yet.

---

# v4, 20:51 (bot-leader-clone-v4.zip, 762c5020)

Table rebuilt from the top five of round 5 only (Pluto 18.4, Team-024 18.2, Team-050 18.0, Team-006 17.9,
Team-036 17.7), counting round 5 (20,000 tables) double and practice 7 (10,000 tables) once. Our own tables
were not used. Round 5 ran a different bot of ours (not the clone). The file supplied for this step was practice 7
again (tournament 269048db), so round 5 was downloaded from the site instead.
Self-play frequencies vs the top five (120 tables): first-in <=8 bb fold/shove 0.46/0.47 vs 0.44/0.54; 20-30 bb 0.60/0.22/0.16
vs 0.62/0.22/0.15; facing a small raise fold 0.71 vs 0.73; opened then re-raised, fold 0.60 vs 0.64; flop bet 0.50 vs 0.51,
turn 0.43 vs 0.48, river 0.36 vs 0.38. Code unchanged from v3 except the table (clone.json). No real-field result yet.

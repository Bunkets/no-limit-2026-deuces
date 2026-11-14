"""Stage A (run with .gen-env python, needs eval7): for random 5-card boards,
write the eval7 rank of every one of the 1326 two-card hands (-1 if the hand
overlaps the board) as int32, 1326 per board.  usage: gen_ranks.py seed n out"""
import sys, random, itertools, array
import eval7
RANKS = "23456789TJQKA"; SUITS = "shdc"
NAMES = [r + s for r in RANKS for s in SUITS]
CARDS = [eval7.Card(n) for n in NAMES]
HANDS = list(itertools.combinations(range(52), 2))
HL = [[CARDS[a], CARDS[b]] for a, b in HANDS]
seed, n, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
rng = random.Random(seed)
ev = eval7.evaluate
with open(out, "wb") as f:
    for _ in range(n):
        b = rng.sample(range(52), 5)
        bs = set(b)
        bc = [CARDS[x] for x in b]
        row = array.array("i", [(-1 if (h[0] in bs or h[1] in bs) else ev(bc + hl))
                                for h, hl in zip(HANDS, HL)])
        row.tofile(f)

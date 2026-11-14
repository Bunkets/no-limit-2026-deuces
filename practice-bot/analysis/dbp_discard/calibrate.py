"""Calibrate and test the double-board pineapple discard (heads-up showdowns, no betting).

  python3.12 calibrate.py calibrate N SEED   -> writes discard_table.json
  python3.12 calibrate.py test N SEED        -> paired comparison of discard policies
  python3.12 calibrate.py time               -> decision timing

Calibration: both players discard with the current table (first pass: category
defaults), and each (kept cards, board) bucket records how often it won that
board at showdown. Two passes.
"""
import json
import os
import random
import sys
import time

import dbp

DECK = [r + s for r in dbp.RANKS for s in "shdc"]
HERE = os.path.dirname(os.path.abspath(__file__))


def deal(rng):
    d = rng.sample(DECK, 16)
    return d[0:3], d[3:6], d[6:10], d[10:14], d[14], d[15]


def share(k1, k2, b1, b2, r1, r2):
    """Hero's pot share with kept cards k1 against k2."""
    s = 0.0
    for b, r in ((b1, r1), (b2, r2)):
        full = tuple(b) + (r,)
        x = dbp.rank(tuple(k1) + full)
        y = dbp.rank(tuple(k2) + full)
        s += 0.5 if x > y else (0.25 if x == y else 0.0)
    return s


def kept(cards, discard):
    return [c for i, c in enumerate(cards) if i != discard]


def pol_table(cards, b1, b2):
    return dbp.choose_discard(cards, b1, b2)


def pol_last(cards, b1, b2):
    return 2


def pol_preflop(cards, b1, b2):
    """Keep the two highest ranks (pair first)."""
    best, bi = -1, 2
    for i, j, k in dbp.KEEPS:
        a, b = dbp.RV[cards[i][0]], dbp.RV[cards[j][0]]
        v = (100 if a == b else 0) + a + b
        if v > best:
            best, bi = v, k
    return bi


def pol_made(cards, b1, b2):
    """Keep the pair with the best current made hands (sum of categories), no draws."""
    best, bi = None, 2
    for i, j, k in dbp.KEEPS:
        h = (cards[i], cards[j])
        v = dbp.rank(h + tuple(b1)) , dbp.rank(h + tuple(b2))
        v = (v[0][0] + v[1][0], max(v), min(v))
        if best is None or v > best:
            best, bi = v, k
    return bi


def pol_oracle(cards, b1, b2):
    return None


def calibrate(n, seed):
    for p in range(2):
        rng = random.Random(seed + p)
        num, den = {}, {}
        for _ in range(n):
            h1, h2, b1, b2, r1, r2 = deal(rng)
            ks = [kept(h, dbp.choose_discard(h, b1, b2)) for h in (h1, h2)]
            for b, r in ((b1, r1), (b2, r2)):
                info = dbp.board_info(b)
                full = tuple(b) + (r,)
                v = [dbp.rank(tuple(k) + full) for k in ks]
                for me in (0, 1):
                    key = dbp.features(ks[me][0], ks[me][1], b, info)
                    w = 1.0 if v[me] > v[1 - me] else (0.5 if v[me] == v[1 - me] else 0.0)
                    num[key] = num.get(key, 0.0) + w
                    den[key] = den.get(key, 0) + 1
        win = {k: num[k] / den[k] for k in den if den[k] >= 30}
        dbp.TABLE.clear()
        dbp.TABLE.update(win)
        print("pass", p, "buckets", len(win), "of", len(den), "samples", sum(den.values()))
    with open(os.path.join(HERE, "discard_table.json"), "w") as f:
        json.dump({"meta": {"deals": n, "seed": seed, "passes": 2, "opponents": 1,
                            "note": "P(win one board at showdown), heads-up, both discard by this table"},
                   "win": {str(k): round(v, 4) for k, v in sorted(win.items())},
                   "n": {str(k): den[k] for k in sorted(win)}}, f)


def test(n, seed):
    """Hero's policy varies; the opponent always uses the table. Same deals for all."""
    rng = random.Random(seed)
    pols = (("table", pol_table), ("discard last card", pol_last),
            ("keep two highest ranks", pol_preflop), ("best made hands, no draws", pol_made))
    tot = {name: 0.0 for name, _ in pols}
    dsum = {name: 0.0 for name, _ in pols}
    dsq = {name: 0.0 for name, _ in pols}
    best_tot = 0.0
    for _ in range(n):
        h1, h2, b1, b2, r1, r2 = deal(rng)
        k2 = kept(h2, pol_table(h2, b1, b2))
        res = {}
        for name, f in pols:
            res[name] = share(kept(h1, f(h1, b1, b2)), k2, b1, b2, r1, r2)
            tot[name] += res[name]
        best_tot += max(share(kept(h1, k), k2, b1, b2, r1, r2) for k in range(3))
        for name, _ in pols:
            d = res["table"] - res[name]
            dsum[name] += d
            dsq[name] += d * d
    print("deals", n, "seed", seed, "(heads-up showdown, opponent uses the table)")
    for name, _ in pols:
        m = dsum[name] / n
        se = ((dsq[name] / n - m * m) / n) ** 0.5
        print("  %-28s pot share %.4f   table minus this: %+.4f +- %.4f" % (name, tot[name] / n, m, se))
    print("  %-28s pot share %.4f   (knows the rivers and the opponent: upper bound)" % ("hindsight", best_tot / n))


def timing():
    rng = random.Random(1)
    cases = [deal(rng) for _ in range(20000)]
    ts = []
    for h1, _h2, b1, b2, _r1, _r2 in cases:
        t = time.perf_counter_ns()
        dbp.choose_discard(h1, b1, b2)
        ts.append(time.perf_counter_ns() - t)
    ts.sort()
    print("discard decision, microseconds: median %.1f  99%% %.1f  99.9%% %.1f  max %.1f" % (
        ts[len(ts) // 2] / 1e3, ts[int(len(ts) * .99)] / 1e3, ts[int(len(ts) * .999)] / 1e3, ts[-1] / 1e3))


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "calibrate":
        calibrate(int(sys.argv[2]), int(sys.argv[3]))
    elif cmd == "test":
        test(int(sys.argv[2]), int(sys.argv[3]))
    else:
        timing()

#!/usr/bin/env python3
"""Score decomposition and leak report from a hand-history file.

    python3 decomp.py path/to/hands.jsonl.gz

Checks: final points = equity_before(hand 1) + sum of (equity_after - equity_before),
then splits our total by situation. Standard library only.
"""
import gzip, json, sys, math
from collections import defaultdict

def read(path):
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt", encoding="utf-8") as f:
        hdr = json.loads(f.readline())
        for line in f:
            if not line.strip():
                continue
            pub = json.loads(line)
            priv = json.loads(f.readline())["you"]
            yield hdr, pub, priv

def my_action(hand, me):
    """What our seat did in this hand: returns (action label, posted blind?)."""
    rem = hand["stacks_before"][me]
    bet = 0
    street = 0
    raised = called = checked = folded = allin = False
    blind = False
    for ev in hand["events"]:
        k = ev.get("kind")
        if k == "board":
            street += 1
            bet = 0
            continue
        if ev.get("seat") != me:
            continue
        a = ev.get("amount") or 0
        if k == "ante":
            rem -= a
        elif k == "blind":
            rem -= a; bet += a; blind = True
        elif k == "call":
            rem -= a; bet += a; called = True
        elif k == "raise":
            rem -= a - bet; bet = a; raised = True
        elif k == "check":
            checked = True
        elif k == "fold":
            folded = True
        if k in ("call", "raise") and rem <= 0:
            allin = True
    if allin:
        act = "all-in"
    elif raised:
        act = "raised, then folded" if folded else "raised"
    elif called:
        act = "called, then folded" if folded else "called"
    elif folded:
        act = "folded (posted blind)" if blind else "folded (no blind)"
    elif checked:
        act = "checked only"
    else:
        act = "no decision (walk / blind all-in)"
    return act

def depth_bin(bb):
    for hi, lab in ((6, "<6bb"), (12, "6-12bb"), (25, "12-25bb"), (50, "25-50bb")):
        if bb < hi:
            return lab
    return "50bb+"

def main(path):
    T = 0
    max_disc = 0.0          # final vs e0 + sum of deltas, our seat
    max_gap = 0.0           # equity_before[k+1] vs equity_after[k], all seats
    max_sum = 0.0           # |sum of equities - sum of payouts|
    post_bust = 0.0         # max |delta| for our seat after we bust
    nonfinal_ok = 0; finished = 0
    points = []
    cells = {d: defaultdict(lambda: defaultdict(float)) for d in
             ("action", "blind level (bb)", "stack depth", "players left", "action x depth")}
    counts = {d: defaultdict(int) for d in cells}
    sq = defaultdict(float)
    tot_sq = 0.0
    for hdr, pub, priv in read(path):
        me = priv["seat"]
        hands = pub["hands"]
        if not hands:
            continue
        t = T; T += 1
        e0 = hands[0]["equity_before"][me]
        s = 0.0
        prev = None
        for h in hands:
            eb, ea = h["equity_before"], h["equity_after"]
            if prev is not None:
                max_gap = max(max_gap, max(abs(x - y) for x, y in zip(prev, eb)))
            prev = ea
            max_sum = max(max_sum, abs(sum(ea) - sum(pub["payouts"])))
            d = ea[me] - eb[me]
            s += d
            if h["stacks_before"][me] <= 0:
                post_bust = max(post_bust, abs(d))
                continue
            bb = h["blinds"][1]
            keys = {
                "action": my_action(h, me),
                "blind level (bb)": "%5d" % bb,
                "stack depth": depth_bin(h["stacks_before"][me] / bb),
                "players left": "%d" % sum(1 for x in h["stacks_before"] if x > 0),
            }
            keys["action x depth"] = keys["action"] + " | " + keys["stack depth"]
            for dim, key in keys.items():
                cells[dim][key][t] += d
                counts[dim][key] += 1
            sq[keys["action"]] += d * d
            tot_sq += d * d
        final = hands[-1]["equity_after"][me]
        points.append(final)
        max_disc = max(max_disc, abs(final - (e0 + s)))
        alive = sum(1 for x in hands[-1]["stacks_after"] if x > 0)
        if alive == 1:
            finished += 1
            if all(min(abs(v - p) for p in [0] + pub["payouts"]) < 1e-9 for v in hands[-1]["equity_after"]):
                nonfinal_ok += 1
    mean = sum(points) / T
    sd = math.sqrt(sum((p - mean) ** 2 for p in points) / (T - 1))
    print("tables %d   mean points %.3f   sd per table %.2f   se %.3f" % (T, mean, sd, sd / math.sqrt(T)))
    print("CHECK 1  max |final - (e0 + sum of deltas)|, our seat      : %.6f" % max_disc)
    print("CHECK 2  max |equity_before[k+1] - equity_after[k]|, all seats: %.6f" % max_gap)
    print("CHECK 3  max |sum of equities - sum of payouts| per hand     : %.6f" % max_sum)
    print("CHECK 4  max |delta| for our seat in hands after our bust    : %.6f" % post_bust)
    print("CHECK 5  tables played to one survivor: %d; final equity_after is exactly the payout vector in %d" % (finished, nonfinal_ok))
    for dim in cells:
        print("\n== by %s ==" % dim)
        print("%-44s %7s %9s %9s %7s %9s" % ("cell", "hands", "pts/tbl", "se", "z", "pts/hand"))
        rows = []
        for key, per in cells[dim].items():
            tot = sum(per.values())
            m = tot / T
            ss = sum(v * v for v in per.values())
            var = (ss - T * m * m) / (T - 1)       # tables without the cell count as 0
            se = math.sqrt(max(var, 0) / T)
            rows.append((key, counts[dim][key], m, se, m / se if se > 0 else 0.0, tot / counts[dim][key]))
        if dim == "action x depth":
            rows.sort(key=lambda r: r[2])
            rows = rows[:6] + [("...",) + (0,) * 5] + rows[-6:]
        elif dim in ("blind level (bb)", "players left"):
            rows.sort(key=lambda r: float(r[0]))
        else:
            rows.sort(key=lambda r: r[2])
        tot = 0.0
        for r in rows:
            if r[0] == "...":
                print("   ..."); continue
            print("%-44s %7d %+9.3f %9.3f %+7.1f %+9.4f" % r)
        tot = sum(sum(per.values()) for per in cells[dim].values()) / T
        print("%-44s %7s %+9.3f   (+ 12.5 start = %.3f)" % ("TOTAL", "", tot, tot + 12.5))
    print("\n== share of sum of squared per-hand equity changes (a noise proxy) by action ==")
    for k, v in sorted(sq.items(), key=lambda kv: -kv[1]):
        print("%-44s %5.1f%%   hands %d" % (k, 100 * v / tot_sq, counts["action"][k]))

if __name__ == "__main__":
    main(sys.argv[1])

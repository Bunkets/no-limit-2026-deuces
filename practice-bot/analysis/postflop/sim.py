"""Monte Carlo reference for two-board, three-hole-card showdown share.
usage: sim.py SEED SECONDS OUTFILE ROLLOUTS
Every player stays to showdown with a random hand; each discards after the turn
using the bot's own keep rule (made hand + flush/straight draw bonus, summed over boards)."""
import sys, time, random, json, eval7
seed = int(sys.argv[1]); tlimit = float(sys.argv[2]); out = sys.argv[3]; R = int(sys.argv[4])
rnd = random.Random(seed)
RANKS = "23456789TJQKA"; SUITS = "cdhs"
STR = [r + s for r in RANKS for s in SUITS]          # index = rank*4 + suit
E7 = [eval7.Card(s) for s in STR]
ev = eval7.evaluate
def _st(m):
    e = (m << 1) | (m >> 12)
    return e & (e >> 1) & (e >> 2) & (e >> 3) & (e >> 4)
OUTS = []
for m in range(8192):
    if _st(m): OUTS.append(0)
    else: OUTS.append(sum(1 for r in range(13) if not (m >> r) & 1 and _st(m | (1 << r))))
KEEPS = ((0, 1), (0, 2), (1, 2))
def prep(b):
    sc = [0, 0, 0, 0]; mask = 0
    for c in b:
        sc[c & 3] += 1; mask |= 1 << (c >> 2)
    return ([E7[c] for c in b], sc, mask)
def keep(h, p1, p2):
    """return (kept pair, value) maximising the bot's _keep_value summed over both boards"""
    bv = -1.0; bk = None
    for i, j in KEEPS:
        a = h[i]; b = h[j]; v = 0.0
        for be, sc, mask in (p1, p2):
            s = ev([E7[a], E7[b]] + be); cat = s >> 24
            v += s / 16777216.0
            if cat < 5:
                sa = a & 3; sb = b & 3
                if sc[sa] + 1 + (sa == sb) == 4 or sc[sb] + 1 + (sa == sb) == 4:
                    v += 0.20 * (5 - cat)
            if cat < 4:
                o = OUTS[mask | (1 << (a >> 2)) | (1 << (b >> 2))]
                if o >= 2: v += 0.17 * (4 - cat)
                elif o == 1: v += 0.09 * (4 - cat)
        if v > bv: bv = v; bk = (a, b)
    return bk, bv
TH = (2.0, 3.0, 4.0, 5.0)
def situation(street):
    deck = list(range(52)); rnd.shuffle(deck)
    hole = deck[:3]; nb = 3 if street == 0 else 4
    b1 = deck[3:3 + nb]; b2 = deck[3 + nb:3 + 2 * nb]; used = 3 + 2 * nb
    tb1 = b1; tb2 = b2
    my = None
    if street >= 1:
        p1 = prep(b1); p2 = prep(b2)
        my, _ = keep(hole, p1, p2)
    if street == 2:
        hole = list(my); b1 = b1 + [deck[used]]; b2 = b2 + [deck[used + 1]]; used += 2
    rem = deck[used:]
    extra = (4, 2, 0)[street]
    acc = [[0.0] * 5 for _ in range(3)]
    cs = [0.0] * 4; cn = [0] * 4
    for _ in range(R):
        s = rnd.sample(rem, 9 + extra)
        if street == 0:
            t1 = b1 + [s[9]]; t2 = b2 + [s[10]]
            p1 = prep(t1); p2 = prep(t2)
            mine, _ = keep(hole, p1, p2)
            f1 = p1[0] + [E7[s[11]]]; f2 = p2[0] + [E7[s[12]]]
        elif street == 1:
            mine = my
            f1 = p1[0] + [E7[s[9]]]; f2 = p2[0] + [E7[s[10]]]
        else:
            mine = my
            f1 = [E7[c] for c in b1]; f2 = [E7[c] for c in b2]
        me = [E7[mine[0]], E7[mine[1]]]
        m1 = ev(me + f1); m2 = ev(me + f2)
        mx1 = mx2 = -1; t1n = t2n = 0
        for n in range(3):
            k, val = keep(s[3 * n:3 * n + 3], p1, p2)
            oc = [E7[k[0]], E7[k[1]]]
            o1 = ev(oc + f1); o2 = ev(oc + f2)
            if o1 > mx1: mx1 = o1; t1n = 1
            elif o1 == mx1: t1n += 1
            if o2 > mx2: mx2 = o2; t2n = 1
            elif o2 == mx2: t2n += 1
            w1 = 1.0 if m1 > mx1 else (1.0 / (1 + t1n) if m1 == mx1 else 0.0)
            w2 = 1.0 if m2 > mx2 else (1.0 / (1 + t2n) if m2 == mx2 else 0.0)
            a = acc[n]
            a[0] += 0.5 * (w1 + w2)
            if w1 == 1.0 and w2 == 1.0: a[1] += 1
            if w1 == 0.0 and w2 == 0.0: a[2] += 1
            a[3] += w1; a[4] += w2
            if n == 0:
                sh = 0.5 * (w1 + w2)
                for ti in range(4):
                    if val >= TH[ti]: cs[ti] += sh; cn[ti] += 1
    res = [[round(x / R, 4) for x in a] for a in acc]
    return [street, [STR[c] for c in hole], [STR[c] for c in b1], [STR[c] for c in b2], res,
            [round(x, 3) for x in cs], cn]
t0 = time.time(); n = 0
with open(out, "w") as f:
    while time.time() - t0 < tlimit:
        f.write(json.dumps(situation(n % 3)) + "\n"); n += 1
print(seed, n, "situations", round(time.time() - t0, 1), "s")

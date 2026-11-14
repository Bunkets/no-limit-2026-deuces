"""Independent MC check of bot/ranges2.json. Own ranking (eq vs random), own range sampling."""
import json, random, sys, os, math, itertools
import eval7
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
R = "AKQJT98765432"
random.seed(20261112)
DECK = [eval7.Card(r + s) for r in R for s in "shdc"]
EV = eval7.evaluate
def classes():
    out = []
    for i, a in enumerate(R):
        for j, b in enumerate(R):
            if i == j: out.append(a + b + "/ab")
            elif i < j: out.append(a + b + "/aa"); out.append(a + b + "/ab")
    return out
def combos(cls):
    a, b, kind = cls[0], cls[1], cls[3:]
    res = []
    if a == b:
        for s1, s2 in itertools.combinations("shdc", 2): res.append((a + s1, b + s2))
    elif kind == "aa":
        for s in "shdc": res.append((a + s, b + s))
    else:
        for s1 in "shdc":
            for s2 in "shdc":
                if s1 != s2: res.append((a + s1, b + s2))
    return res
CARD = {str(c): c for c in DECK}
def rep(cls):
    c = combos(cls)[0]; return CARD[c[0]], CARD[c[1]]
def vs_random(cls, n):
    h1, h2 = rep(cls); rest = [c for c in DECK if c is not h1 and c is not h2]
    w = 0.0
    for _ in range(n):
        s = random.sample(rest, 7)
        b = s[2:]
        a = EV([h1, h2] + b); o = EV(s)
        w += 1.0 if a > o else (0.5 if a == o else 0.0)
    return w / n
def vs_range(cls, wts, n):
    """wts: dict class->weight in [0,1]"""
    h1, h2 = rep(cls); rest = [c for c in DECK if c is not h1 and c is not h2]
    pool, pw = [], []
    for k, wt in wts.items():
        if wt <= 0: continue
        for c in combos(k):
            c1, c2 = CARD[c[0]], CARD[c[1]]
            if c1 is h1 or c1 is h2 or c2 is h1 or c2 is h2: continue
            pool.append((c1, c2)); pw.append(wt)
    opp = random.choices(pool, weights=pw, k=n)
    w = 0.0; w2 = 0.0
    for o1, o2 in opp:
        s = random.sample(rest, 7)
        b = [c for c in s if c is not o1 and c is not o2][:5]
        a = EV([h1, h2] + b); o = EV([o1, o2] + b)
        x = 1.0 if a > o else (0.5 if a == o else 0.0)
        w += x; w2 += x * x
    m = w / n
    return m, math.sqrt(max(w2 / n - m * m, 0) / n)
N_RANK = int(sys.argv[1]) if len(sys.argv) > 1 else 40000
N_ENT = int(sys.argv[2]) if len(sys.argv) > 2 else 150000
CL = classes()
eqr = {c: vs_random(c, N_RANK) for c in CL}
order = sorted(CL, key=lambda c: -eqr[c])
ncomb = {c: len(combos(c)) for c in CL}
def top_range(x):
    need = 1326 * x / 100.0; w = {}
    for c in order:
        if need <= 0: break
        t = min(ncomb[c], need); w[c] = t / ncomb[c]; need -= t
    return w
tab = json.load(open(os.path.join(ROOT, "bot", "ranges2.json")))
grid = tab["grid"]
# x=100 column vs my eq-vs-random for ALL classes
d100 = [tab["eq"][c][grid.index(100)] - eqr[c] for c in CL]
se_rank = 0.5 / math.sqrt(N_RANK)
out = {"x100_all_classes": {"n_per_class": N_RANK, "approx_se": round(se_rank, 4),
       "mean_diff": sum(d100) / len(d100), "max_abs_diff": max(abs(d) for d in d100),
       "rms_diff": math.sqrt(sum(d * d for d in d100) / len(d100))}}
print(json.dumps(out), flush=True)
try:
    ro = json.load(open(os.path.join(ROOT, "tables", "pushfold_br.json")))["rank_order"]
    pos = {c: i for i, c in enumerate(ro)}
    print("max rank displacement mine vs theirs:", max(abs(pos[c] - i) for i, c in enumerate(order)), flush=True)
except Exception as e: print("rank cmp failed", e)
hands = ["AA/ab", "JJ/ab", "AK/aa", "AQ/ab", "77/ab", "KT/aa", "QJ/ab", "A5/ab", "T6/ab", "54/aa", "32/ab", "72/ab"]
rows = []
for h in hands:
    for x in (5, 20, 50, 100):
        m, se = vs_range(h, top_range(x), N_ENT)
        t = tab["eq"][h][grid.index(x)]
        rows.append({"hand": h, "x": x, "table": t, "mc": round(m, 4), "se": round(se, 4), "diff": round(t - m, 4), "z": round((t - m) / se, 2)})
        print(rows[-1], flush=True)
out["entries"] = rows
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "v2_ranges_mc.json"), "w"), indent=1)

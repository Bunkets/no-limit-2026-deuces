"""Direct MC of three hu169 matrix entries (class vs class, non-overlapping combos, ties half)."""
import json, random, os, math, itertools, eval7
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
random.seed(777)
DECK = [eval7.Card(r + s) for r in "AKQJT98765432" for s in "shdc"]
CARD = {str(c): c for c in DECK}; EV = eval7.evaluate
def combos(cls):
    a, b, kind = cls[0], cls[1], cls[3:]
    if a == b: return [(CARD[a + s1], CARD[b + s2]) for s1, s2 in itertools.combinations("shdc", 2)]
    if kind == "aa": return [(CARD[a + s], CARD[b + s]) for s in "shdc"]
    return [(CARD[a + s1], CARD[b + s2]) for s1 in "shdc" for s2 in "shdc" if s1 != s2]
h = json.load(open(os.path.join(ROOT, "tables", "hu169.json")))
idx = {c: i for i, c in enumerate(h["classes"])}
N = 300000; res = []
for a, b in (("AA/ab", "KK/ab"), ("AK/aa", "QQ/ab"), ("72/ab", "AA/ab"), ("JT/aa", "22/ab"), ("A5/ab", "K9/aa")):
    pairs = [(x, y) for x in combos(a) for y in combos(b) if len({x[0], x[1], y[0], y[1]}) == 4]
    w = w2 = 0.0
    for _ in range(N):
        (h1, h2), (o1, o2) = random.choice(pairs)
        bd = [c for c in random.sample(DECK, 9) if c is not h1 and c is not h2 and c is not o1 and c is not o2][:5]
        x = EV([h1, h2] + bd); y = EV([o1, o2] + bd)
        v = 1.0 if x > y else (0.5 if x == y else 0.0); w += v; w2 += v * v
    m = w / N; se = math.sqrt((w2 / N - m * m) / N); t = h["matrix"][idx[a]][idx[b]]
    r = {"a": a, "b": b, "matrix": t, "mc": round(m, 4), "se": round(se, 4), "diff": round(t - m, 4), "npairs": len(pairs), "pair_counts": h["pair_counts"][idx[a]][idx[b]],
         "sym_sum": round(t + h["matrix"][idx[b]][idx[a]], 4)}
    print(r, flush=True); res.append(r)
json.dump(res, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "v3_matrix_mc.json"), "w"), indent=1)

"""Same MC as v2 but using the analysts' published rank order (tables/pushfold_br.json rank_order),
to separate 'equity wrong' from 'ranking of near-tied classes differs'. Also checks intermediate grid points."""
import json, random, os, math, sys
sys.argv = sys.argv[:1] + ["1", "1"]
import importlib.util
here = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(here, "v2_ranges_mc.py")).read().split("N_RANK =")[0]
exec(src)
random.seed(99)
ro = json.load(open(os.path.join(ROOT, "tables", "pushfold_br.json")))["rank_order"]
ncomb = {c: len(combos(c)) for c in ro}
def top_range(x):
    need = 1326 * x / 100.0; w = {}
    for c in ro:
        if need <= 0: break
        t = min(ncomb[c], need); w[c] = t / ncomb[c]; need -= t
    return w
tab = json.load(open(os.path.join(ROOT, "bot", "ranges2.json"))); grid = tab["grid"]
rows = []
for h, x, n in (("AK/aa", 20, 400000), ("JJ/ab", 20, 400000), ("KT/aa", 20, 200000), ("QJ/ab", 20, 200000), ("77/ab", 50, 200000),
                ("A9/aa", 10, 200000), ("66/ab", 15, 200000), ("K7/ab", 25, 200000), ("98/aa", 35, 200000), ("Q4/ab", 10, 200000), ("AT/ab", 15, 200000)):
    m, se = vs_range(h, top_range(x), n); t = tab["eq"][h][grid.index(x)]
    rows.append({"hand": h, "x": x, "table": t, "mc": round(m, 4), "se": round(se, 4), "diff": round(t - m, 4), "z": round((t - m) / se, 2)})
    print(rows[-1], flush=True)
json.dump(rows, open(os.path.join(here, "v2b_ranges_their_order.json"), "w"), indent=1)

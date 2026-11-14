import ast, os, time, random, json
from analyze import *
from sim import ROOT, DECK
n1 = load("n1.pkl"); n2a = load("n2a.pkl"); n2b = load("n2b.pkl"); n4 = load("n4.pkl")
tr = {1: prep(n1, 0, 3000), 2: prep(n2a, 0, 3000), 4: prep(n4, 0, 1500)}
te = {1: prep(n1, 3000, 6000), 2: prep(n2b, 0, 3000), 4: prep(n4, 1500, 3000)}
T = make_T(build_hist())
E = {"mode": "pct", "wf": 0.15, "ws2": 0.05, "ws1": 0.0, "p": 1.0, "wr": 1.0, "wmin": 0}
cur = lambda s: s.cur
pg = [i * 0.05 for i in range(0, 21)]
print("== per-N refit of E (fit on that N's train half, reported on that N's fresh half)")
for N in (1, 2, 4):
    P = fit(tr[N], E, [("p", [0.5, 0.7, 1.0, 1.3, 1.6, 2.0, 2.5, 3.0]), ("wr", [0, .5, 1.0]), ("wf", pg), ("ws2", pg), ("ws1", pg)], T)[0]
    for mdl in (0, 1):
        g = paired(te[N], chooser(P, T), cur, mdl); st = stats(te[N], chooser(P, T), mdl)
        print(f"N={N} mdl={mdl} {json.dumps(P)} fresh regret naive={100*st['reg_naive'][0]:.3f} gain-vs-current={100*g[0]:+.3f}+-{100*g[1]:.3f}")
T144 = [0.0] * 144
for t in range(9):
    for r in range(16):
        T144[t * 16 + r] = round(T[t * 256 + r], 4)
src = open(os.path.join(ROOT, "bot", "agent.py")).read()
tree = ast.parse(src)
seg = {n.name: ast.get_source_segment(src, n) for n in tree.body if isinstance(n, ast.FunctionDef)}
rows = ",\n    ".join(", ".join(f"{x:.4f}" for x in T144[i:i + 16]) for i in range(0, 144, 16))
patch = '''"""Replacement for `_keep_value` in bot/agent.py (the discard rule). `_discard` is unchanged
and repeated here verbatim. See analysis/discard_validation.md for the measurements.

Uses the helpers the bot already has: category, _has_straight, _RV, _e7, _E7.
The old function is kept as `_keep_value_raw` and is used when eval7 is missing.
"""

# P(one opponent's final seven-card hand is weaker than a hand of this type and top rank),
# index = type * 16 + top-rank nibble of the eval7 score. Measured by simulation
# (3,000 random double boards x 10 opponents using the old discard rule x all rivers).
_DT = [
    ''' + rows + ''',
]
_DT_STRAIGHT = _DT[4 * 16 + 8]


''' + seg["_keep_value"].replace("def _keep_value(", "def _keep_value_raw(") + '''


def _keep_value(kept, board):
    """How good `kept` hole cards are on one board with one card to come:
    the chance the hand as it stands beats one opponent's final hand, plus a
    share of the gain from completing a flush (scaled by our card's rank in
    the suit) or an open-ended straight draw."""
    cards = kept + board
    if _e7 is None or not 5 <= len(cards) <= 7:
        return _keep_value_raw(kept, board)
    sc = _e7.evaluate([_E7[c] for c in cards])
    cat = sc >> 24
    base = _DT[(cat << 4) | ((sc >> 16) & 15)]
    v = base + sc * 1e-12
    if cat < 5:                                  # four to a flush using a kept card
        for k in kept:
            s = k[1]
            n = 0
            top = 0
            for c in cards:
                if c[1] == s:
                    n += 1
                    r = _RV[c[0]]
                    if r > top:
                        top = r
            if n == 4:
                g = _DT[80 + top] - base
                if g > 0.0:
                    mine = _RV[k[0]]
                    for c in kept:
                        if c[1] == s and _RV[c[0]] > mine:
                            mine = _RV[c[0]]
                    v += 0.025 * g * mine
                break
        if cat < 4:                              # two or more ranks complete a straight
            g = _DT_STRAIGHT - base
            if g > 0.0:
                present = [False] * 13
                for c in cards:
                    present[_RV[c[0]]] = True
                outs = 0
                for r in range(13):
                    if not present[r]:
                        present[r] = True
                        if _has_straight(present):
                            outs += 1
                            if outs == 2:
                                v += 0.05 * g
                                break
                        present[r] = False
    return v


''' + seg["_discard"] + "\n"
open(os.path.join(ROOT, "analysis", "discard_patch.py"), "w").write(patch)
ns = dict(NS); ns["category"] = category
code = patch.split(seg["_discard"])[0]
exec(compile(code, "discard_patch.py", "exec"), ns)
newkv = ns["_keep_value"]; oldkv = kv
al = tr[1] + tr[2] + tr[4] + te[1] + te[2] + te[4]
# rebuild chooser with the rounded table so the equivalence check is exact
T2 = [0.0] * 2304
for t in range(9):
    for r in range(16): T2[t * 256 + r] = T144[t * 16 + r]
chE = chooser(E, T2); diff = 0
for s in al:
    diff += bot_discard(s.hole, s.bA, s.bB, newkv) != chE(s)
print("patch vs analysed rule E (rounded table): differing choices =", diff, "of", len(al))
print("== FRESH results for the exact patch code")
for mdl in (0, 1):
    for N in (1, 2, 4):
        chp = lambda s: bot_discard(s.hole, s.bA, s.bB, newkv)
        st = stats(te[N], chp, mdl); g = paired(te[N], chp, cur, mdl)
        print(f"mdl={mdl} N={N} n={st['n']} patch agree={st['agree']:.3f} regret naive={100*st['reg_naive'][0]:.3f}+-{100*st['reg_naive'][1]:.3f} split={100*st['reg_split'][0]:.3f} gain-vs-current={100*g[0]:+.3f}+-{100*g[1]:.3f}")
sample = [(s.hole, s.bA, s.bB) for s in al[:4000]]
for name, f in (("current", oldkv), ("patch", newkv)):
    best = 1e9; worst = 0.0
    for rep in range(5):
        t = time.perf_counter()
        for h, a, b in sample: bot_discard(h, a, b, f)
        best = min(best, (time.perf_counter() - t) / len(sample))
    for h, a, b in sample[:2000]:
        t = time.perf_counter(); bot_discard(h, a, b, f); worst = max(worst, time.perf_counter() - t)
    print(f"timing {name}: whole discard decision (6 _keep_value calls) mean {1e6*best:.1f} us, slowest single decision {1e6*worst:.1f} us; per _keep_value call {1e6*best/6:.2f} us")

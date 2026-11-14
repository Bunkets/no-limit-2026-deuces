"""Fit the bucket table on the train seeds, score it and the bot's 0-4 score on the test seeds,
write results.md and ../postflop_patch.py."""
import json, glob, math, importlib.util, sys, os
from bothelpers import bot_score
spec = importlib.util.spec_from_file_location("pt", "patch_template.py"); pt = importlib.util.module_from_spec(spec); spec.loader.exec_module(pt)
bucket = pt._ps_bucket
TRAIN = (1, 2, 4, 5); TEST = (3, 6)
SN = ("flop", "turn", "river")
MN = ["nothing", "overcard only", "low pair", "second pair", "top pair, low kicker", "top pair, J+ kicker", "overpair",
      "two pair", "trips/set", "straight", "flush", "full house+"]
DN = ["no draw", "gutshot", "open-ended or flush draw", "flush + straight draw"]
def load(seeds):
    rows = []
    for s in seeds:
        fn = "sim_%d.jsonl" % s
        if not os.path.exists(fn): continue
        for line in open(fn):
            try: st, h, b1, b2, res, cs, cn = json.loads(line)
            except Exception: continue
            rows.append((st, h, b1, b2, res, cs, cn, bucket(h, b1), bucket(h, b2), bot_score(h, (b1, b2))))
    return rows
tr = load(TRAIN); te = load(TEST)
out = []
def P(*a): out.append(" ".join(str(x) for x in a))
P("Train situations: %d (seeds %s). Test situations: %d (seeds %s). 200 rollouts each.\n" % (len(tr), TRAIN, len(te), TEST))
# ---------------- fit: per street, per bucket, per N: mean board win fraction, shrunk to parents
K = 20.0
W = []
cellinfo = []
for st in range(3):
    cell = {}; md = {}; mm = {}; g = [0.0, 0.0, 0.0, 0]
    for r in tr:
        if r[0] != st: continue
        for bi, key in ((3, r[7]), (4, r[8])):
            w = [r[4][n][bi] for n in range(3)]
            for dct, k in ((cell, key), (md, key // 3), (mm, key // 12)):
                a = dct.setdefault(k, [0.0, 0.0, 0.0, 0])
                a[0] += w[0]; a[1] += w[1]; a[2] += w[2]; a[3] += 1
            g[0] += w[0]; g[1] += w[1]; g[2] += w[2]; g[3] += 1
    gm = [g[i] / g[3] for i in range(3)]
    def shr(a, parent):
        if a is None: return parent
        return [(a[i] + K * parent[i]) / (a[3] + K) for i in range(3)]
    tab = []
    lastm = gm
    for key in range(144):
        m = key // 12
        pm = shr(mm.get(m), None) if False else None
        if m in mm and mm[m][3] >= 5:
            vm = [mm[m][i] / mm[m][3] for i in range(3)]
        else:
            # unseen made bucket: borrow the nearest seen lower one
            mmm = m
            while mmm > 0 and not (mmm in mm and mm[mmm][3] >= 5): mmm -= 1
            vm = [mm[mmm][i] / mm[mmm][3] for i in range(3)] if mmm in mm else gm
        vmd = shr(md.get(key // 3), vm)
        v = shr(cell.get(key), vmd)
        tab.append(tuple(round(x, 3) for x in v))
    W.append(tab); cellinfo.append((cell, md, mm))
pt._PS_W = W
# ---------------- helpers
def stats(xs, ys):
    n = len(xs)
    if n < 3: return float("nan")
    mx = sum(xs) / n; my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs); syy = sum((y - my) ** 2 for y in ys)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    return sxy / math.sqrt(sxx * syy) if sxx > 0 and syy > 0 else float("nan")
def mean(v): return sum(v) / len(v) if v else float("nan")
def sd(v):
    if len(v) < 2: return float("nan")
    m = mean(v); return math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))
# ---------------- 1. bot score vs true share (all data pooled: train+test)
allr = tr + te
P("## A. Share by the bot's current total score (all %d situations)\n" % len(allr))
P("| street | N | score | n | mean share | sd | 10th-90th pct | scoop | neither |"); P("|---|---|---|---|---|---|---|---|---|")
for st in range(3):
    for n in range(3):
        for sc in range(5):
            v = sorted(r[4][n][0] for r in allr if r[0] == st and r[9] == sc)
            if len(v) < 20: continue
            sco = mean([r[4][n][1] for r in allr if r[0] == st and r[9] == sc]); nei = mean([r[4][n][2] for r in allr if r[0] == st and r[9] == sc])
            P("| %s | %d | %d | %d | %.3f | %.3f | %.2f-%.2f | %.3f | %.3f |" % (SN[st], n + 1, sc, len(v), mean(v), sd(v), v[len(v) // 10], v[len(v) * 9 // 10], sco, nei))
# ---------------- 2. accuracy on the fresh sample
P("\n## B. Accuracy on the fresh (test) sample\n")
P("`score->mean` is the best the 0-4 score can do: predict the train-sample mean share of its score. `new` is postflop_share.\n")
P("| street | N | n | corr(score, share) | corr(new, share) | MAE score->mean | MAE new | RMSE score->mean | RMSE new | sd of share |"); P("|---|---|---|---|---|---|---|---|---|---|")
for st in range(3):
    for n in range(3):
        mu = {}
        for sc in range(5):
            v = [r[4][n][0] for r in tr if r[0] == st and r[9] == sc]
            mu[sc] = mean(v) if v else 0.5
        rows = [r for r in te if r[0] == st]
        y = [r[4][n][0] for r in rows]
        ps = [mu[r[9]] for r in rows]
        pn = [pt.postflop_share(r[1], (r[2], r[3]), n + 1) for r in rows]
        sraw = [r[9] for r in rows]
        P("| %s | %d | %d | %.3f | %.3f | %.3f | %.3f | %.3f | %.3f | %.3f |" % (SN[st], n + 1, len(rows), stats(sraw, y), stats(pn, y),
          mean([abs(a - b) for a, b in zip(ps, y)]), mean([abs(a - b) for a, b in zip(pn, y)]),
          math.sqrt(mean([(a - b) ** 2 for a, b in zip(ps, y)])), math.sqrt(mean([(a - b) ** 2 for a, b in zip(pn, y)])), sd(y)))
P("\nMonte Carlo noise in each reference share (200 rollouts) is about 0.02-0.03, a floor on any MAE here.\n")
P("### B2. Calibration of postflop_share on the test sample, by predicted-share bin\n")
P("| street | N | predicted bin | n | mean predicted | mean true | MAE | scoop | neither |"); P("|---|---|---|---|---|---|---|---|---|")
BINS = [0, 0.15, 0.25, 0.35, 0.45, 0.55, 0.65, 0.75, 0.85, 1.01]
for st in range(3):
    for n in (0, 2):
        rows = [(pt.postflop_share(r[1], (r[2], r[3]), n + 1), r[4][n]) for r in te if r[0] == st]
        for lo, hi in zip(BINS, BINS[1:]):
            v = [x for x in rows if lo <= x[0] < hi]
            if len(v) < 15: continue
            P("| %s | %d | %.2f-%.2f | %d | %.3f | %.3f | %.3f | %.3f | %.3f |" % (SN[st], n + 1, lo, min(hi, 1.0), len(v), mean([x[0] for x in v]), mean([x[1][0] for x in v]),
              mean([abs(x[0] - x[1][0]) for x in v]), mean([x[1][1] for x in v]), mean([x[1][2] for x in v])))
P("\n### B3. MAE inside each bot-score bucket (test sample, N=1 and N=3)\n")
P("| street | N | score | n | mean true | MAE score->mean | MAE new |"); P("|---|---|---|---|---|---|---|")
for st in range(3):
    for n in (0, 2):
        for sc in range(5):
            trv = [r[4][n][0] for r in tr if r[0] == st and r[9] == sc]
            rows = [r for r in te if r[0] == st and r[9] == sc]
            if len(rows) < 15 or not trv: continue
            m0 = mean(trv)
            P("| %s | %d | %d | %d | %.3f | %.3f | %.3f |" % (SN[st], n + 1, sc, len(rows), mean([r[4][n][0] for r in rows]), mean([abs(r[4][n][0] - m0) for r in rows]),
              mean([abs(r[4][n][0] - pt.postflop_share(r[1], (r[2], r[3]), n + 1)) for r in rows])))
# ---------------- 3. where the score is wrong
P("\n## C. Where the 0-4 score is wrong (all situations)\n")
P("### C1. Per-board chance to win that board, by made-hand bucket (draws and textures pooled)\n")
P("| bucket | bot's board score | " + " | ".join("%s N=%d" % (SN[st], n + 1) for st in range(3) for n in (0, 2)) + " |"); P("|---|---|" + "---|" * 6)
BS = ["0", "0", "1 (2 if board paired)", "1 (2 if board paired)", "1 (2 if board paired)", "1 (2 if board paired)", "1 (2 if board paired)", "2", "2", "2", "2", "2"]
for m in range(12):
    cells = []
    for st in range(3):
        a = cellinfo[st][2].get(m)
        for n in (0, 2):
            cells.append("%.3f (n=%d)" % (a[n] / a[3], a[3]) if a and a[3] else "-")
    P("| %d %s | %s | %s |" % (m, MN[m], BS[m], " | ".join(cells)))
P("\n### C2. Value of a draw on a board where the bot scores 0 (made bucket 0 or 1), chance to win that board\n")
P("| draw | flop N=1 | flop N=3 | turn N=1 | turn N=3 |"); P("|---|---|---|---|---|")
for d in range(4):
    cells = []
    for st in (0, 1):
        for n in (0, 2):
            s = 0.0; c = 0
            for m in (0, 1):
                a = cellinfo[st][1].get(m * 4 + d)
                if a: s += a[n]; c += a[3]
            cells.append("%.3f (n=%d)" % (s / c, c) if c else "-")
    P("| %s | %s |" % (DN[d], " | ".join(cells)))
P("\n### C3. Same total score, different hands (flop and turn, share of pot)\n")
P("| street | N | bot score | make-up | n | mean share | scoop | neither |"); P("|---|---|---|---|---|---|---|---|")
def bsc(m, t):
    # bot's per-board score implied by our buckets (approximation used only for this split)
    return 2 if m >= 7 else (1 if m >= 2 else 0)
for st in (0, 1):
    for n in (0, 2):
        groups = {}
        for r in allr:
            if r[0] != st: continue
            m1 = r[7] // 12; m2 = r[8] // 12; d = max(r[7] // 3 % 4, r[8] // 3 % 4)
            sc = r[9]
            hi = max(m1, m2); lo = min(m1, m2)
            if sc == 0:
                lab = "0: no pair, no draw" if d == 0 else ("0: gutshot only" if d == 1 else ("0: open-ended or flush draw" if d == 2 else "0: flush + straight draw"))
            elif sc == 1:
                if lo >= 2: continue
                lab = "1: low pair, other board dead" if hi == 2 else ("1: second pair, other dead" if hi == 3 else ("1: top pair, other dead" if hi in (4, 5) else ("1: overpair, other dead" if hi == 6 else None)))
                if lab and d >= 2: lab += " + strong draw"
            elif sc == 2:
                if hi >= 7 and lo <= 1: lab = "2: two pair+ on one board, dead on other"
                elif 2 <= lo and hi <= 3: lab = "2: low/second pair on both"
                elif lo >= 4 and hi <= 6: lab = "2: top pair/overpair on both"
                else: lab = None
            elif sc == 4:
                lab = "4: straight or better on both" if lo >= 9 else ("4: no straight-or-better on either (two pair, trips, or one pair + paired board)" if hi <= 8 else None)
            else: lab = None
            if lab: groups.setdefault(lab, []).append(r[4][n])
        for lab in sorted(groups):
            v = groups[lab]
            if len(v) < 15: continue
            P("| %s | %d | %s | %s | %d | %.3f | %.3f | %.3f |" % (SN[st], n + 1, lab[0], lab[3:], len(v), mean([x[0] for x in v]), mean([x[1] for x in v]), mean([x[2] for x in v])))
# ---------------- 4. opponents that are not random
P("\n## D. Share against a stronger-than-random opponent (N=1, test sample)\n")
P("Opponent strength = its keep-value at the turn (hand type 0-8 plus rank fraction plus draw bonus, summed over the two boards). ")
P("Columns: our share when the single opponent's value is at least T; the header gives how often a random hand reaches T.\n")
TH = (2.0, 3.0, 4.0, 5.0)
for st in range(3):
    rows = [(pt.postflop_share(r[1], (r[2], r[3]), 1), r) for r in te if r[0] == st]
    fr = [sum(x[1][6][t] for x in rows) / (200.0 * len(rows)) for t in range(4)]
    P("\n%s: random opponent reaches T=2/3/4/5 in %.0f%% / %.0f%% / %.0f%% / %.0f%% of deals\n" % ((SN[st],) + tuple(100 * f for f in fr)))
    P("| predicted bin | n | vs random | vs T>=2 | vs T>=3 | vs T>=4 | vs T>=5 |"); P("|---|---|---|---|---|---|---|")
    for lo, hi in zip(BINS, BINS[1:]):
        v = [x for x in rows if lo <= x[0] < hi]
        if len(v) < 15: continue
        cols = []
        for t in range(4):
            s = sum(x[1][5][t] for x in v); c = sum(x[1][6][t] for x in v)
            cols.append("%.3f" % (s / c) if c else "-")
        P("| %.2f-%.2f | %d | %.3f | %s |" % (lo, min(hi, 1.0), len(v), mean([x[1][4][0][0] for x in v]), " | ".join(cols)))
P("\n## E. How often each rule puts money in badly or folds a good hand (test sample, share vs random hands)\n")
P("`old bets` = score >= 3; `new bets` = predicted share >= 1/(N+1) + 0.12. `old gives up` = score <= 1; `new gives up` = predicted share < 1/(N+1) - 0.05.\n")
P("| street | N | old bets: % of hands | of those, true share < 1/(N+1) | new bets: % of hands | of those, true share < 1/(N+1) | old gives up: % | of those, true share >= 1/(N+1)+0.05 | new gives up: % | of those, true share >= 1/(N+1)+0.05 |"); P("|---|---|---|---|---|---|---|---|---|---|")
for st in range(3):
    for n in range(3):
        fair = 1.0 / (n + 2)
        rows = [(r[9], pt.postflop_share(r[1], (r[2], r[3]), n + 1), r[4][n][0]) for r in te if r[0] == st]
        ob = [x for x in rows if x[0] >= 3]; nbt = [x for x in rows if x[1] >= fair + 0.12]
        og = [x for x in rows if x[0] <= 1]; ng = [x for x in rows if x[1] < fair - 0.05]
        def pc(a, f): return 100.0 * sum(1 for x in a if f(x)) / len(a) if a else float("nan")
        P("| %s | %d | %.0f%% | %.0f%% | %.0f%% | %.0f%% | %.0f%% | %.0f%% | %.0f%% | %.0f%% |" % (SN[st], n + 1, 100.0 * len(ob) / len(rows), pc(ob, lambda x: x[2] < fair),
          100.0 * len(nbt) / len(rows), pc(nbt, lambda x: x[2] < fair), 100.0 * len(og) / len(rows), pc(og, lambda x: x[2] >= fair + 0.05),
          100.0 * len(ng) / len(rows), pc(ng, lambda x: x[2] >= fair + 0.05)))
open("results.md", "w").write("\n".join(out) + "\n")
# ---------------- write the patch
src = open("patch_template.py").read()
lit = "_PS_W = (\n" + "".join("    (" + ", ".join("(%g, %g, %g)" % t for t in tab) + "),\n" for tab in W) + ")"
assert "_PS_W = None  # TABLE" in src
open("../postflop_patch.py", "w").write(src.replace("_PS_W = None  # TABLE", lit))
json.dump(W, open("table.json", "w"))
print("ok", len(tr), len(te))

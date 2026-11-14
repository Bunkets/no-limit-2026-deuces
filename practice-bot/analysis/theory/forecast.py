#!/usr/bin/env python3
"""Forecasting a field statistic two rounds ahead under drift: Monte Carlo comparison.

Snapshots: t = -1, 0 (two practice histories), then t = 1..6 (scored rounds).
The forecast for round r may use snapshots t <= r-2 only (results lag).
Truth_t = scenario path + field wobble (iid, sd W) ; measured = truth + measurement noise.
Error metric: RMSE of the forecast against the TRUTH of round r, rounds 2..6, weighted by r
(round 1 has one snapshot, so every rule gives the same answer there).
Standard library only; single core.
"""
import math, random

TS = [-1, 0, 1, 2, 3, 4, 5, 6]

def ols(ts, ys):
    n = len(ts)
    mt = sum(ts) / n; my = sum(ys) / n
    sxx = sum((t - mt) ** 2 for t in ts)
    b = sum((t - mt) * (y - my) for t, y in zip(ts, ys)) / sxx if sxx > 0 else 0.0
    a = my - b * mt
    res = [y - (a + b * t) for t, y in zip(ts, ys)]
    if n > 2:
        s2 = sum(e * e for e in res) / (n - 2)
        se_b = math.sqrt(s2 / sxx)
    else:
        se_b = None
    return a, b, se_b

def f_last(ts, ys, r):
    return ys[-1]

def f_mean(ts, ys, r):
    return sum(ys) / len(ys)

def f_lin_all(ts, ys, r):
    if len(ts) < 2: return ys[-1]
    a, b, _ = ols(ts, ys)
    return a + b * r

def f_lin3(ts, ys, r):
    if len(ts) < 2: return ys[-1]
    a, b, _ = ols(ts[-3:], ys[-3:])
    return a + b * r

def make_shrunk(phi, window=4, level_mix=0.0):
    def f(ts, ys, r):
        if len(ts) < 2: return ys[-1]
        a, b, _ = ols(ts[-window:], ys[-window:])
        level = (1 - level_mix) * ys[-1] + level_mix * (a + b * ts[-1])
        return level + phi * b * (r - ts[-1])
    return f

def f_adaptive(ts, ys, r):
    """Trend used in proportion to how clearly it stands out of the noise."""
    if len(ts) < 2: return ys[-1]
    a, b, se = ols(ts[-4:], ys[-4:])
    if se is None:
        phi = 0.5
    elif b == 0:
        phi = 0.0
    else:
        phi = max(0.0, 1.0 - (se * se) / (b * b))
    level = 0.5 * ys[-1] + 0.5 * (a + b * ts[-1])
    return level + phi * b * (r - ts[-1])

RULES = [
    ("last value", f_last),
    ("mean of all", f_mean),
    ("linear trend, all points", f_lin_all),
    ("linear trend, last 3", f_lin3),
    ("shrunk trend phi=0.5, level=last", make_shrunk(0.5)),
    ("shrunk trend phi=0.5, level=half smoothed", make_shrunk(0.5, level_mix=0.5)),
    ("shrunk trend phi=0.75, level=half smoothed", make_shrunk(0.75, level_mix=0.5)),
    ("adaptive phi=max(0,1-se^2/b^2)", f_adaptive),
]

def scen_linear(rng):   return [28 + 7.6 * (t - 1) for t in TS]
def scen_flat(rng):     return [45.0 for t in TS]
def scen_satur(rng):    return [66 - 38 * math.exp(-(max(t, 1) - 1) / 1.5) for t in TS]   # practice = round-1 level
def scen_lin_flatprac(rng): return [28 + 7.6 * (max(t, 1) - 1) for t in TS]            # practice = round-1 level
def scen_late(rng):     return [28 + 38 * max(0, t - 1) ** 2 / 25.0 for t in TS]   # slow start, accelerates
def scen_step(rng):     return [28.0 if t <= 2 else 55.0 for t in TS]
def scen_walk(rng):
    x = 45.0; out = []
    for t in TS:
        out.append(x); x += rng.gauss(0, 5)
    return out

SCEN = [
    ("A linear 28->66, wobble 3", scen_linear, 3.0),
    ("A' linear 28->66, wobble 6", scen_linear, 6.0),
    ("B no drift, wobble 3", scen_flat, 3.0),
    ("B' no drift, wobble 6", scen_flat, 6.0),
    ("G linear 28->66 from round 1, practice flat at 28", scen_lin_flatprac, 3.0),
    ("C saturating 28->66 (fast early)", scen_satur, 3.0),
    ("D accelerating 28->66 (slow early)", scen_late, 3.0),
    ("E step 28->55 at round 3", scen_step, 3.0),
    ("F random walk, step sd 5", scen_walk, 0.0),
]

def run(reps=8000, seed=11, meas_sd=1.0):
    rng = random.Random(seed)
    print("weighted RMSE (rounds 2..6, weights r); measurement noise sd %.1f; %d reps" % (meas_sd, reps))
    print("%-44s" % "rule" + "".join(" %6s" % s[0].split()[0] for s in SCEN) + "   mean  worst/best-in-col")
    res = {}
    for name, f in RULES:
        res[name] = []
    for sname, gen, wob in SCEN:
        se = {name: 0.0 for name, _ in RULES}
        wsum = 0.0
        for _ in range(reps):
            path = gen(rng)
            truth = [p + rng.gauss(0, wob) for p in path]
            meas = [x + rng.gauss(0, meas_sd) for x in truth]
            for r in range(2, 7):
                idx = [i for i, t in enumerate(TS) if t <= r - 2]
                ts = [TS[i] for i in idx]; ys = [meas[i] for i in idx]
                target = truth[TS.index(r)]
                for name, f in RULES:
                    se[name] += r * (f(ts, ys, r) - target) ** 2
                wsum += r
        for name, _ in RULES:
            res[name].append(math.sqrt(se[name] / wsum))
    best = [min(res[n][j] for n in res) for j in range(len(SCEN))]
    for name, _ in RULES:
        ratio = max(res[name][j] / best[j] for j in range(len(SCEN)))
        print("%-44s" % name + "".join(" %6.2f" % v for v in res[name]) + "  %5.2f  %5.2f" % (sum(res[name]) / len(SCEN), ratio))
    print("scenarios: " + "; ".join(s[0] for s in SCEN))

def prob_case(reps=20000, seed=5):
    """Level shrinkage for a probability measured on few observations.
    truth p ~ N(prior 0.55, 0.07) clipped; drift d per round ~ N(0, 0.015) ; forecast 2 rounds ahead
    from 3 snapshots of n observations each."""
    rng = random.Random(seed)
    p0 = 0.55
    print("\nprobability case: theory prior 0.55 (true rate differs by sd 0.07), drift per round sd 0.015, 3 snapshots, forecast 2 ahead")
    print("   n/snapshot | last value | pooled raw | level shrink k=50 | level shrink + 0.5*trend | raw + 0.5*trend | prior only")
    for n in (20, 60, 150, 500, 2000, 20000):
        e = [0.0] * 6
        for _ in range(reps):
            p = min(0.95, max(0.05, rng.gauss(p0, 0.07)))
            d = rng.gauss(0, 0.015)
            ts = [0, 1, 2]
            truth = [min(0.98, max(0.02, p + d * t)) for t in ts + [4]]
            ys = []
            for t in ts:
                q = truth[t]
                if n <= 2000:
                    k = sum(1 for _ in range(n) if rng.random() < q)
                else:
                    k = round(rng.gauss(n * q, math.sqrt(n * q * (1 - q))))
                ys.append(k / n)
            target = truth[3]
            last = ys[-1]
            pooled = sum(ys) / 3
            # level: recency-weighted pooled rate (weights 1,2,3), effective n ~ 2.57n/ (sum w)^2/sum w^2
            wts = [1, 2, 3]
            lev = sum(w * y for w, y in zip(wts, ys)) / 6
            neff = n * 36 / 14.0
            k0 = 50
            shr = (neff * lev + k0 * p0) / (neff + k0)
            a, b, se = ols(ts, ys)
            # trend shrunk by its own signal-to-noise: phi = max(0, 1 - se_b^2/b^2), capped at 0.5
            se_b = math.sqrt(max(1e-12, pooled * (1 - pooled) / n / 2.0))
            phi = 0.5 * max(0.0, 1 - se_b * se_b / (b * b)) if b != 0 else 0.0
            tbar = sum(w * t for w, t in zip(wts, ts)) / 6     # centre of the weighted level
            f4 = shr + phi * b * (4 - tbar)
            f5 = lev + 0.5 * b * (4 - tbar)
            for i, f in enumerate((last, pooled, shr, f4, f5, p0)):
                e[i] += (f - target) ** 2
        print("   %10d | %10.4f | %10.4f | %17.4f | %24.4f | %15.4f | %.4f" % ((n,) + tuple(math.sqrt(x / reps) for x in e)))

if __name__ == "__main__":
    run()
    prob_case()

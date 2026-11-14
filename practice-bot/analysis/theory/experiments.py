#!/usr/bin/env python3
"""Experiment design: detectable differences, explore/exploit schedules, multiple comparisons,
and the side-prize cost table.  Standard library only; single core.

    python3 experiments.py [path/to/hands.jsonl.gz]     # the path adds a prize-rate example
"""
import math, random, sys, gzip, json
from collections import Counter

SD = 22.0
WEIGHTS = {r: r / 21.0 for r in range(1, 7)}

def Phi(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))

def mde():
    print("== minimum detectable difference between two arms (points per table), per-table sd %.0f ==" % SD)
    print("equal split of N tables over k arms; se(diff) = sd*sqrt(2k/N); 2 se = 'detectable' (50%% power), 2.8 se = 80%% power")
    print("%8s %5s %10s %8s %8s %8s" % ("tables", "arms", "per arm", "se diff", "2 se", "2.8 se"))
    for N in (1000, 5000, 10000):
        for k in (2, 3, 4):
            se = SD * math.sqrt(2.0 * k / N)
            print("%8d %5d %10d %8.2f %8.2f %8.2f" % (N, k, N // k, se, 2 * se, 2.8 * se))
    print("unequal split 80/20 of 5000: se diff = %.2f ; 90/10: %.2f ; (50/50: %.2f)" % (
        SD * math.sqrt(1 / 4000 + 1 / 1000), SD * math.sqrt(1 / 4500 + 1 / 500), SD * math.sqrt(2 / 2500)))
    se6 = SD * math.sqrt(sum(w * w for w in WEIGHTS.values()) / 5000)
    print("se of our own final weighted score (5000 tables a round): %.3f points" % se6)

# ---------------------------------------------------------------- schedules
# A schedule is a function (round r, leader index, lead in se units, K) -> list of shares.
def eq(K): return [1.0 / K] * K
def only(i, K): return [1.0 if j == i else 0.0 for j in range(K)]
def lead_share(i, K, p):
    return [p if j == i else (1 - p) / (K - 1) for j in range(K)]

def s_incumbent(r, lead, z, K, zinc): return only(0, K)
def s_practice_commit(r, lead, z, K, zinc): return only(lead, K)       # leader on what is available
def s_practice_frozen(r, lead, z, K, zinc): return "FROZEN"              # practice leader, never revisited
def s_r1_equal(r, lead, z, K, zinc): return eq(K) if r == 1 else only(lead, K)
def s_r12_equal(r, lead, z, K, zinc): return eq(K) if r <= 2 else only(lead, K)
def s_8020_all(r, lead, z, K, zinc): return lead_share(lead, K, 0.8)
def s_9010_all(r, lead, z, K, zinc): return lead_share(lead, K, 0.9)
def s_8020_to4(r, lead, z, K, zinc): return lead_share(lead, K, 0.8) if r <= 4 else only(lead, K)
def s_9010_to4(r, lead, z, K, zinc): return lead_share(lead, K, 0.9) if r <= 4 else only(lead, K)
def s_taper(r, lead, z, K, zinc):
    p = {1: 1.0 / K, 2: 0.7, 3: 0.85, 4: 0.9}.get(r, 1.0)
    return lead_share(lead, K, max(p, 1.0 / K))
def s_adaptive(r, lead, z, K, zinc):
    """Leader gets everything once it is 2 se clear; otherwise 70/30 (rounds 1-4), never test in 5-6."""
    if r >= 5 or z >= 2.0: return only(lead, K)
    return lead_share(lead, K, 0.7)
def s_2se_gate(r, lead, z, K, zinc):
    """Equal split in rounds 1-2; afterwards the incumbent unless a challenger is 2 se ahead of it."""
    if r <= 2: return eq(K)
    return only(lead, K) if (lead != 0 and zinc >= 2.0) else only(0, K)

SCHEDULES = [
    ("no test: keep incumbent", s_incumbent),
    ("practice only, pick leader, frozen", s_practice_frozen),
    ("practice, 100% leader, re-pick as data lands", s_practice_commit),
    ("practice + R1 equal split, then leader", s_r1_equal),
    ("practice + R1-R2 equal split, then leader", s_r12_equal),
    ("leader 80% / rest 20% every round", s_8020_all),
    ("leader 90% / rest 10% every round", s_9010_all),
    ("leader 80/20 in R1-R4, 100% in R5-R6", s_8020_to4),
    ("leader 90/10 in R1-R4, 100% in R5-R6", s_9010_to4),
    ("taper: equal, 70/30, 85/15, 90/10, 100, 100", s_taper),
    ("adaptive: 70/30 until 2 se clear, 100% R5-6", s_adaptive),
    ("R1-R2 equal, then incumbent unless 2 se behind", s_2se_gate),
]

def simulate(K, gap, sched, reps, rng, n_prac=2000, n_round=5000, prac_bias=0.0, p_chal=None):
    """Expected shortfall of the final weighted score against always playing the best arm."""
    tot = 0.0
    for _ in range(reps):
        if p_chal is None:
            best = rng.randrange(K)
        else:
            best = (1 + rng.randrange(K - 1)) if rng.random() < p_chal else 0
        mu = [0.0 if j == best else -gap for j in range(K)]
        # practice: equal split, optional field-mismatch bias per arm
        s = [0.0] * K; n = [0.0] * K
        for j in range(K):
            m = n_prac / K
            s[j] += m * (mu[j] + (rng.gauss(0, prac_bias) if prac_bias else 0.0)) + rng.gauss(0, SD * math.sqrt(m))
            n[j] += m
        pending = {}                      # round -> (sums, counts) landing two rounds later
        frozen = None
        for r in range(1, 7):
            if r - 2 in pending:
                ds, dn = pending.pop(r - 2)
                for j in range(K):
                    s[j] += ds[j]; n[j] += dn[j]
            means = [s[j] / n[j] for j in range(K)]
            lead = max(range(K), key=lambda j: means[j])
            others = [j for j in range(K) if j != lead]
            ru = max(others, key=lambda j: means[j])
            z = (means[lead] - means[ru]) / (SD * math.sqrt(1 / n[lead] + 1 / n[ru]))
            zinc = (means[lead] - means[0]) / (SD * math.sqrt(1 / n[lead] + 1 / n[0])) if lead != 0 else 0.0
            sh = sched(r, lead, z, K, zinc)
            if sh == "FROZEN":
                if frozen is None: frozen = lead
                sh = only(frozen, K)
            tot += WEIGHTS[r] * sum(sh[j] * (0.0 - mu[j]) for j in range(K))
            ds = [0.0] * K; dn = [0.0] * K
            for j in range(K):
                m = sh[j] * n_round
                if m > 0:
                    ds[j] = m * mu[j] + rng.gauss(0, SD * math.sqrt(m)); dn[j] = m
            pending[r] = (ds, dn)
    return tot / reps

def schedules(reps=20000):
    rng = random.Random(3)
    for title, kw in (
        ("K=2 arms, symmetric prior, practice 2000 tables on the same field", dict(K=2)),
        ("K=3 arms, symmetric prior, practice 2000 tables", dict(K=3)),
        ("K=2, practice field differs (extra bias sd 1.0 point per arm in practice estimates)", dict(K=2, prac_bias=1.0)),
        ("K=2, sceptical prior: challenger is the better arm only 30% of the time", dict(K=2, p_chal=0.3)),
        ("K=2, 10000 tables per scored round", dict(K=2, n_round=10000)),
    ):
        print("\n== expected shortfall in final weighted score (points per table) vs always playing the best arm ==")
        print(title)
        print("%-48s %8s %8s %8s %8s" % ("schedule", "gap 0.5", "gap 1", "gap 2", "mean"))
        K = kw.pop("K")
        for name, f in SCHEDULES:
            vals = [simulate(K, g, f, reps, rng, **kw) for g in (0.5, 1.0, 2.0)]
            print("%-48s %8.3f %8.3f %8.3f %8.3f" % (name, vals[0], vals[1], vals[2], sum(vals) / 3))
    # analytic check of one cell
    se = SD * math.sqrt(2 / 1000.0)
    print("\nanalytic check, K=2 'practice only, frozen': shortfall = gap * Phi(-gap/se), se = %.3f:" % se,
          ", ".join("gap %.1f -> %.3f" % (g, g * Phi(-g / se)) for g in (0.5, 1.0, 2.0)))

def multiple(reps=200000):
    rng = random.Random(9)
    print("\n== multiple comparisons: k arms that are truly identical ==")
    print("%5s %38s %44s" % ("arms", "P(some challenger >= 2 se above arm 0)", "expected lead of the top arm over truth, in se of one arm mean"))
    for k in (2, 3, 4, 6):
        hit = 0; lead = 0.0
        for _ in range(reps):
            x = [rng.gauss(0, 1) for _ in range(k)]
            if max(x[1:]) - x[0] >= 2 * math.sqrt(2): hit += 1
            lead += max(x)
        print("%5d %38.3f %44.3f" % (k, hit / reps, lead / reps))
    print("Bonferroni z for one-sided 2.3%% family error with k-1 challengers: " +
          ", ".join("k=%d: %.2f" % (k, zq(0.02275 / (k - 1))) for k in (2, 3, 4, 6)))
    print("leak report with m independent cells, P(|z|>=2) = 0.0455 each: expected false alarms " +
          ", ".join("m=%d: %.1f" % (m, 0.0455 * m) for m in (10, 30, 60)))

def zq(p):
    lo, hi = 0.0, 8.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if 1 - Phi(mid) > p: lo = mid
        else: hi = mid
    return lo

def sideprize(path=None):
    print("\n== side prize: cost of a dedicated prize-chasing bot ==")
    drop = 18.4 - 12.5
    print("score drop per table while chasing (one team's test): %.1f points; awards per table 3.7 vs 0.7" % drop)
    print("%-22s %14s %22s %30s" % ("chase from round s", "weight lost", "weighted points lost", "awards (x one round's tables)"))
    for s in range(1, 7):
        w = sum(WEIGHTS[r] for r in range(s, 7))
        aw = 3.7 * (7 - s) + 0.7 * (s - 1)
        print("%-22d %14.3f %22.2f %30.1f" % (s, w, w * drop, aw))
    print("never chase: 0 weighted points lost, awards 4.2 ; full-evening chaser: 22.2")
    print("break-even: chase iff V*P_win > lam*cost.  With V=$300, lam = $ per weighted point:")
    for s in (6, 5, 4, 1):
        cost = sum(WEIGHTS[r] for r in range(s, 7)) * drop
        print("  from round %d (cost %.2f pts): need lam < %s" % (s, cost,
              ", ".join("$%.0f/pt at P_win=%.2f" % (300 * p / cost, p) for p in (1.0, 0.5, 0.25, 0.1))))
    if path:
        op = gzip.open if path.endswith(".gz") else open
        cnt = Counter(); tables = Counter(); me = None
        with op(path, "rt") as f:
            hdr = json.loads(f.readline()); me = hdr["you"]
            for line in f:
                pub = json.loads(line); f.readline()
                for sname in pub["seats"]:
                    tables[sname.split("#")[0]] += 1
                for h in pub["hands"]:
                    for ev in h["events"]:
                        k = ev.get("kind", "")
                        if k.startswith("prize_"):
                            cnt[(k, pub["seats"][ev["seat"]].split("#")[0])] += 1
        print("\nworked example, local history: awards per seat-table by bot type")
        for (k, who), c in sorted(cnt.items()):
            print("  %-28s %-16s %6d awards / %5d seat-tables = %.3f" % (k, who, c, tables[who], c / tables[who]))

if __name__ == "__main__":
    mde()
    schedules()
    multiple()
    sideprize(sys.argv[1] if len(sys.argv) > 1 else None)

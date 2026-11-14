#!/usr/bin/env python3
"""Population average versus mixture: when per-seat reads pay, and how fast.

Toy field for "fold when we try to steal the blinds":
    15% always-folders (f = 0.97), 15% never-folders (f = 0.05),
    70% intermediate, f ~ Beta(6, 4)  (mean 0.60, sd 0.15)
Steal spot: one opponent left; pot P = 1.5 bb if they fold; if they continue we
lose C bb on average, C ~ Uniform(0, 6) across our hands (known to us).
EV(steal) = f*P - (1-f)*C, linear in f, so the best policy with any information
is: steal iff E[f | what we saw] > C / (P + C).
Exact enumeration, plus a Monte Carlo check.  Standard library only.
"""
import math, random

P = 1.5
CMAX = 6.0
W = {"AF": 0.15, "NF": 0.15, "MID": 0.70}
F_AF, F_NF = 0.97, 0.05
A, B = 6.0, 4.0

def lbeta(a, b):
    return math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)

def lik(k, n, t):
    """P(k folds in n | type), without the binomial coefficient."""
    if t == "AF":
        return F_AF ** k * (1 - F_AF) ** (n - k)
    if t == "NF":
        return F_NF ** k * (1 - F_NF) ** (n - k)
    return math.exp(lbeta(A + k, B + n - k) - lbeta(A, B))

def post(k, n):
    """Posterior type weights and posterior mean fold probability."""
    w = {t: W[t] * lik(k, n, t) for t in W}
    z = sum(w.values())
    w = {t: v / z for t, v in w.items()}
    mu = w["AF"] * F_AF + w["NF"] * F_NF + w["MID"] * (A + k) / (A + B + n)
    return w, mu, z * math.comb(n, k)       # z*comb = marginal P(k | n)

def ev_given(est, mu):
    """EV per steal spot (bb) of 'steal iff est > C/(P+C)' when the true mean is mu."""
    if est >= 1:
        c = CMAX
    else:
        c = min(CMAX, P * est / (1 - est))
    return (mu * P * c - (1 - mu) * c * c / 2) / CMAX

M1 = W["AF"] * F_AF + W["NF"] * F_NF + W["MID"] * A / (A + B)
M2 = W["AF"] * F_AF ** 2 + W["NF"] * F_NF ** 2 + W["MID"] * (A * (A + 1)) / ((A + B) * (A + B + 1))
VAR = M2 - M1 ** 2
K_FIT = M1 * (1 - M1) / VAR - 1

def oracle():
    # known f for each seat: point types exact, MID by numeric integration
    tot = W["AF"] * ev_given(F_AF, F_AF) + W["NF"] * ev_given(F_NF, F_NF)
    N = 4000
    s = 0.0
    for i in range(N):
        f = (i + 0.5) / N
        dens = math.exp((A - 1) * math.log(f) + (B - 1) * math.log(1 - f) - lbeta(A, B))
        s += dens * ev_given(f, f) / N
    return tot + W["MID"] * s

def table(K_list, ns):
    print("field mean fold m = %.4f, variance %.4f (sd %.3f); method-of-moments Beta prior strength K = m(1-m)/v - 1 = %.2f"
          % (M1, VAR, math.sqrt(VAR), K_FIT))
    print("single response: E[f] = %.4f.  two responses from the SAME seat: E[f^2] = %.4f vs (E f)^2 = %.4f (ratio %.2f)"
          % (M1, M2, M1 * M1, M2 / (M1 * M1)))
    base = ev_given(M1, M1)
    orc = oracle()
    print("EV per steal spot, bb: field-average rule %.4f ; oracle (true f known) %.4f ; max gain %.4f"
          % (base, orc, orc - base))
    hdr = "  n | exact-post gain |" + "".join(" Beta K=%-4g|" % K for K in K_list)
    print("\ngain over the field-average rule, bb per steal spot, after n observed responses of that seat")
    print(hdr)
    out = {}
    for n in ns:
        g_exact = -base
        g = {K: -base for K in K_list}
        for k in range(n + 1):
            w, mu, pk = post(k, n)
            g_exact += pk * ev_given(mu, mu)
            for K in K_list:
                est = (K * M1 + k) / (K + n)
                g[K] += pk * ev_given(est, mu)
        out[n] = (g_exact, g)
        print("%3d | %15.4f |" % (n, g_exact) + "".join(" %+9.4f |" % g[K] for K in K_list))
    return out

def identify():
    print("\nposterior after a run of identical responses (the most likely data for the two extreme types)")
    print("  n | P(always-folder | n folds of n)  post mean f | P(never-folder | 0 folds of n)  post mean f")
    for n in (1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20):
        w1, mu1, _ = post(n, n)
        w0, mu0, _ = post(0, n)
        print("%3d | %28.3f  %11.3f | %28.3f  %11.3f" % (n, w1["AF"], mu1, w0["NF"], mu0))
    print("\nerror rates of the counter rule: folder if N>=6 and F>=N-0 (all folds) / F/N>=0.9 ; caller if N>=4 and F/N<=0.25")
    for n in (4, 6, 8, 10):
        row = []
        for t in ("AF", "NF", "MID"):
            pf = pc = 0.0
            for k in range(n + 1):
                p = lik(k, n, t) * math.comb(n, k)
                if n >= 6 and k / n >= 0.9:
                    pf += p
                if n >= 4 and k / n <= 0.25:
                    pc += p
            row.append("%s: tagged folder %.3f, tagged caller %.3f" % (t, pf, pc))
        print("  N=%2d  " % n + " | ".join(row))

def monte_carlo(n=8, K=2.0, reps=400000, seed=7):
    rng = random.Random(seed)
    base_est = M1
    s_base = s_beta = s_or = 0.0
    for _ in range(reps):
        u = rng.random()
        if u < W["AF"]:
            f = F_AF
        elif u < W["AF"] + W["NF"]:
            f = F_NF
        else:
            f = rng.betavariate(A, B)
        k = sum(1 for _ in range(n) if rng.random() < f)
        C = rng.random() * CMAX
        thr = C / (P + C)
        folds = rng.random() < f
        pay = P if folds else -C
        if base_est > thr:
            s_base += pay
        if (K * M1 + k) / (K + n) > thr:
            s_beta += pay
        if f > thr:
            s_or += pay
    print("\nMonte Carlo check (n=%d, K=%g, %d spots, realised payoffs): field-average %.4f, Beta rule %.4f (gain %+.4f), oracle %.4f"
          % (n, K, reps, s_base / reps, s_beta / reps, (s_beta - s_base) / reps, s_or / reps))

def homogeneous(K_list, ns):
    """Same exercise for a field with little spread: everyone f ~ Beta(12, 8)."""
    a, b = 12.0, 8.0
    m = a / (a + b)
    print("\nhomogeneous field f ~ Beta(12,8) (mean 0.60, sd 0.107, true K = 20): gain over field-average rule, bb per spot")
    print("  n | exact gain |" + "".join(" Beta K=%-4g|" % K for K in K_list))
    base = ev_given(m, m)
    for n in ns:
        ge = -base
        g = {K: -base for K in K_list}
        for k in range(n + 1):
            pk = math.comb(n, k) * math.exp(lbeta(a + k, b + n - k) - lbeta(a, b))
            mu = (a + k) / (a + b + n)
            ge += pk * ev_given(mu, mu)
            for K in K_list:
                g[K] += pk * ev_given((K * m + k) / (K + n), mu)
        print("%3d | %10.4f |" % (n, ge) + "".join(" %+9.4f |" % g[K] for K in K_list))

if __name__ == "__main__":
    Ks = [1, 2, 4, 8, 16]
    ns = [0, 1, 2, 3, 4, 6, 8, 12, 20, 40]
    table(Ks, ns)
    identify()
    monte_carlo()
    homogeneous(Ks, [2, 4, 8, 12, 20, 40])

"""Push/fold best-response tables from tables/hu169.json (run with a python that
has numpy).  Writes tables/pushfold_br.json and analysis/pushfold/checks.json.
All stacks are in big blinds.  See analysis/pushfold_best_response.md for the model."""
import json, os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = json.load(open(os.path.join(ROOT, "tables", "hu169.json")))
CLS = D["classes"]; NC = len(CLS)
W = np.array(D["combos"], float)            # combos per class
N = np.array(D["pair_counts"], float)       # non-overlapping combo pairs
E = np.array(D["matrix"])
EQR = (N * E).sum(1) / N.sum(1)             # equity vs one random hand (card removal exact)
RANK = np.argsort(-EQR, kind="stable")      # best first
CUM = np.cumsum(W[RANK]) / 1326.0
PAY = (50.0, 30.0, 20.0)

def top_range(x):
    """Weights (0..1 per class) for 'top x% of hands' in the EQR ranking; the
    boundary class is included fractionally."""
    q = np.zeros(NC); need = x / 100.0 * 1326.0
    for i in RANK:
        take = min(W[i], need)
        if take <= 0:
            break
        q[i] = take / W[i]; need -= take
    return q

def pct_of(i):
    """Share of hands at least as good as class i (its 'top-%')."""
    return float(CUM[list(RANK).index(i)]) * 100.0

def vs_range(q):
    """(prob. a given opponent holds a hand in q | our class), (our equity vs q)."""
    m = N * q
    tot = m.sum(1)
    return tot / (W * 1225.0), (m * E).sum(1) / np.maximum(tot, 1e-12)

def icm(hero, others, n_start):
    """Hero's expected points (Malmuth-Harville, payouts 50/30/20).  n_start =
    players alive before the hand; hero busting gets the n_start-th place prize."""
    if hero <= 1e-9:
        return PAY[n_start - 1] if n_start <= 3 else 0.0
    st = [hero] + [x for x in others if x > 1e-9]
    T = sum(st); n = len(st)
    ev = PAY[0] * st[0] / T
    if n < 2:
        return ev
    for j in range(1, n):
        pj = st[j] / T
        ev += PAY[1] * pj * st[0] / (T - st[j])
        if n >= 3:
            for k in range(1, n):
                if k != j:
                    ev += PAY[2] * pj * st[k] / (T - st[j]) * st[0] / (T - st[j] - st[k])
    return ev

def chips(hero, others, n_start):
    return hero

CONFIGS = {   # name: (players, hero stack / S, each opponent's stack / S)
    "chipEV":   (9, 1.0, 1.0),
    "icm8_eq":  (8, 1.0, 1.0),
    "icm6_eq":  (6, 1.0, 1.0),
    "icm4_eq":  (4, 1.0, 1.0),
    "icm3_eq":  (3, 1.0, 1.0),
    "icm5_short": (5, 1.0, 2.25),        # hero = half the average stack
    "icm5_big":   (5, 8.0 / 3.0, 1.0),   # hero = double the average stack
}

def shove_values(S, n, cfg):
    """Terminal values for a first-in shove with n players left to act.
    Returns V_fold, V_steal, [(V_win, V_lose) for each player left, in acting order]."""
    NP, hm, vm = CONFIGS[cfg]
    val = chips if cfg == "chipEV" else icm
    H, V = hm * S, vm * S
    eff = min(H, V)
    hero_sb = (n == 1)
    hp = 0.5 if hero_sb else 0.0
    n_other = NP - 1
    def table(hero, caller=None, caller_stack=None, bb_bonus=0.0):
        # stacks of the NP-1 opponents: BB, SB (if not hero), the rest
        o = []
        o.append(caller_stack if caller == "bb" else V - 1.0 + bb_bonus)
        if not hero_sb:
            o.append(caller_stack if caller == "sb" else V - 0.5)
        rest = n_other - len(o)
        if caller == "nb":
            o.append(caller_stack); rest -= 1
        o.extend([V] * rest)
        return val(hero, o, NP)
    v_fold = table(H - hp, bb_bonus=1.5)                 # the big blind collects the blinds
    v_steal = table(H - hp + 1.5)
    order = ["bb"] if hero_sb else ["nb"] * (n - 2) + ["sb", "bb"]
    wl = []
    for who in order:
        posted = {"nb": 0.0, "sb": 0.5, "bb": 1.0}[who]
        dead = 1.5 - hp - posted
        vw = table(H + eff + dead, who, V - eff)
        vl = table(H - eff, who, V + eff + dead)
        wl.append((vw, vl))
    return v_fold, v_steal, wl

def shove_ev(S, n, c, cfg):
    """Per-class EV(shove) - EV(fold).  Each opponent calls with their top c%.
    At most one caller is modelled: the first player in range calls, later ones fold."""
    q = top_range(c)
    p, eq = vs_range(q)
    v_fold, v_steal, wl = shove_values(S, n, cfg)
    ev = (1 - p) ** n * v_steal
    for k, (vw, vl) in enumerate(wl):
        ev = ev + (1 - p) ** k * p * (eq * vw + (1 - eq) * vl)
    return ev - v_fold

def summarize(margin):
    good = margin > 0
    pct = float((W * good).sum() / 1326.0 * 100)
    prof = [i for i in RANK if good[i]]
    weakest = sorted(prof, key=lambda i: margin[i])[:3]
    prefix = 0.0
    for i in RANK:
        if not good[i]:
            break
        prefix = pct_of(i)
    return {"pct": round(pct, 1), "prefix_pct": round(prefix, 1),
            "weakest": [CLS[i] for i in weakest],
            "mask": "".join("1" if good[i] else "0" for i in RANK)}

def call_values(S, cfg, shover="nb"):
    """We are the big blind facing a first-in all-in.  shover 'nb' = a non-blind seat
    (small blind folded, 0.5 dead); 'sb' = the small blind (no dead money)."""
    NP, hm, vm = CONFIGS[cfg]
    val = chips if cfg == "chipEV" else icm
    H, V = hm * S, vm * S
    eff = min(H, V)
    dead = 0.5 if shover == "nb" else 0.0
    extra = [V - 0.5] if shover == "nb" else []
    rest = [V] * (NP - 2 - len(extra))
    v_fold = val(H - 1.0, [V + 1.0 + dead] + extra + rest, NP)
    v_win = val(H + eff + dead, [V - eff] + extra + rest, NP)
    v_lose = val(H - eff, [V + eff + dead] + extra + rest, NP)
    return v_fold, v_win, v_lose

def call_spot(S, s, cfg, shover="nb"):
    v_fold, v_win, v_lose = call_values(S, cfg, shover)
    need = (v_fold - v_lose) / (v_win - v_lose)
    _, eq = vs_range(top_range(s))
    return need, eq - need, eq

def nash_hu(S=10.0, iters=4000):
    p = np.ones(NC); q = np.ones(NC)
    for t in range(iters):
        pc, eq = vs_range(q)
        brp = ((1 - pc) * (S + 1) + pc * eq * 2 * S > S - 0.5).astype(float)
        _, eqb = vs_range(p)
        brq = (eqb * 2 * S > S - 1).astype(float)
        a = 1.0 / (t + 2)
        p += a * (brp - p); q += a * (brq - q)
    # exploitability check: best-response gain of each side against the average
    pc, eq = vs_range(q)
    evs = (1 - pc) * (S + 1) + pc * eq * 2 * S
    sb_now = (W * (p * evs + (1 - p) * (S - 0.5))).sum() / 1326
    sb_br = (W * np.maximum(evs, S - 0.5)).sum() / 1326
    return p, q, sb_br - sb_now

if __name__ == "__main__":
    out = {"meta": {
        "units": "stacks in big blinds; ICM values in tournament points (payouts 50/30/20)",
        "ranking": "hands ranked by equity vs one random hand computed from hu169.json; 'rank_order' lists classes best first",
        "shove_model": "first-in shove; each of n players left calls with top c%; at most one caller (first in range), later players fold; opponents' stacks per 'configs'; effective stack = S",
        "call_model": "we are big blind (1 posted) facing a first-in all-in for effective stack S from a top-s% range; shover non-blind seat with small blind folded unless key ends _sb",
        "configs": {k: {"players": v[0], "hero_stack_x_S": v[1], "opp_stack_x_S": v[2]} for k, v in CONFIGS.items()},
        "mask": "one char per class in rank_order: 1 = profitable"},
        "rank_order": [CLS[i] for i in RANK],
        "eq_vs_random": {CLS[i]: round(float(EQR[i]), 4) for i in RANK},
        "top_pct": {CLS[i]: round(pct_of(i), 2) for i in RANK}}
    # ---- Nash check
    p, q, gap = nash_hu(10.0)
    out["nash_hu_10bb"] = {"sb_shove_pct": round(float((W * p).sum() / 13.26), 1),
                           "bb_call_pct": round(float((W * q).sum() / 13.26), 1),
                           "sb_exploitability_bb": round(float(gap), 5)}
    print("Nash HU 10bb:", out["nash_hu_10bb"])
    SS = [4, 6, 8, 10, 12, 15]; NN = [1, 2, 3, 5, 7]; CC = [5, 10, 20, 35, 100]
    shove = {}
    for cfg, (NP, _, _) in CONFIGS.items():
        for S in SS:
            for n in NN:
                if n > NP - 1:
                    continue
                for c in CC:
                    shove[f"{cfg}|S{S}|n{n}|c{c}"] = summarize(shove_ev(S, n, c, cfg))
    out["shove"] = shove
    # eq when called vs eq vs random: the 'called_discount' the maths implies
    disc = {}
    for c in [5, 10, 15, 20, 25, 35, 50, 100]:
        p_, eq = vs_range(top_range(c))
        d = EQR - eq
        disc[str(c)] = {"mean_all": round(float((W * d).sum() / 1326), 3),
                        "min": round(float(d.min()), 3), "max": round(float(d.max()), 3),
                        "examples": {k: round(float(d[CLS.index(k)]), 3) for k in
                                     ["AA/ab", "AK/ab", "A2/ab", "K9/ab", "22/ab", "87/aa", "T7/ab", "72/ab"]},
                        "eq_called": {CLS[i]: round(float(eq[i]), 4) for i in RANK},
                        "call_prob": {CLS[i]: round(float(p_[i]), 4) for i in RANK}}
    out["eq_vs_calling_range"] = disc
    # ---- calls
    call = {}
    for cfg in CONFIGS:
        for S in SS:
            for sh in ("nb", "sb"):
                if sh == "sb" and cfg not in ("chipEV", "icm3_eq", "icm4_eq"):
                    continue
                vf, vw, vl = call_values(S, cfg, sh)
                need = (vf - vl) / (vw - vl)
                cneed = (S - 1) / (2 * S + (0.5 if sh == "nb" else 0.0))
                if cfg == "icm5_big" or cfg == "icm5_short":
                    pass
                row = {"need_eq": round(need, 4), "chip_need_eq": round(cneed, 4),
                       "risk_premium": round(need - cneed, 4), "by_s": {}}
                for s in [5, 10, 20, 35, 60, 100]:
                    _, m, eq = call_spot(S, s, cfg, sh)
                    r = summarize(m)
                    row["by_s"][str(s)] = r
                call[f"{cfg}|S{S}" + ("_sb" if sh == "sb" else "")] = row
    out["call"] = call
    # ---- sensitivity: shove % on a fine grid of c
    sens = {}
    grid = [5, 10, 15, 20, 25, 30, 35, 45, 55]
    for cfg in ["chipEV", "icm8_eq", "icm4_eq"]:
        for S in SS:
            for n in NN:
                if n > CONFIGS[cfg][0] - 1:
                    continue
                sens[f"{cfg}|S{S}|n{n}"] = {str(c): round(float((W * (shove_ev(S, n, c, cfg) > 0)).sum() / 13.26), 1) for c in grid}
    out["sensitivity_shove_pct_by_c"] = sens
    json.dump(out, open(os.path.join(ROOT, "tables", "pushfold_br.json"), "w"), separators=(",", ":"))
    # ---- spots for the independent Monte Carlo check
    def pick(m):
        prof = [i for i in RANK if m[i] > 0]
        marg = min(prof, key=lambda i: m[i])
        return [RANK[2], marg, RANK[-20]]
    checks = {"rank_order": [CLS[i] for i in RANK], "combos": {CLS[i]: W[i] for i in range(NC)}, "spots": []}
    for kind, cfg, S, n, c in [("shove", "chipEV", 10, 1, 35), ("shove", "icm4_eq", 8, 3, 20), ("shove", "chipEV", 10, 5, 20)]:
        m = shove_ev(S, n, c, cfg)
        checks["spots"].append({"kind": kind, "cfg": cfg, "S": S, "n": n, "c": c,
                                "hands": {CLS[i]: float(m[i]) for i in pick(m)}})
    need, m, eq = call_spot(10, 20, "icm6_eq")
    vf, vw, vl = call_values(10, "icm6_eq")
    checks["spots"].append({"kind": "call", "cfg": "icm6_eq", "S": 10, "s": 20,
                            "hands": {CLS[i]: float((eq[i] * vw + (1 - eq[i]) * vl) - vf) for i in pick(m)}})
    json.dump(checks, open(os.path.join(ROOT, "analysis", "pushfold", "checks.json"), "w"), indent=1)

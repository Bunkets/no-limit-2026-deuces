"""Score discard rules against the reference; fit candidates on train, report on fresh."""
import pickle, math, json, sys, random
import eval7
from sim import NS, E7, _RV, bot_discard, kv
category = NS["category"]; _has_straight = NS["_has_straight"]; ev = eval7.evaluate

def load(fn):
    return pickle.load(open(fn, "rb"))
def feats(kept, board):
    cards = kept + board
    cat = category(cards)
    sc = ev([E7[c] for c in cards])
    fd = 0; fdtop = 0; fdmine = 0
    if cat < 5:
        for k in kept:
            ss = [c for c in cards if c[1] == k[1]]
            if len(ss) == 4:
                fd = 1
                fdtop = max(_RV[c[0]] for c in ss)
                fdmine = max(_RV[c[0]] for c in kept if c[1] == k[1])
                break
    outs = outsx = 0
    if cat < 4:
        present = [False] * 13; pb = [False] * 13
        for c in cards: present[_RV[c[0]]] = True
        for c in board: pb[_RV[c[0]]] = True
        for r in range(13):
            if not present[r]:
                present[r] = True
                if _has_straight(present):
                    outs += 1
                    was = pb[r]; pb[r] = True
                    if not _has_straight(pb): outsx += 1
                    pb[r] = was
                present[r] = False
    return (cat, sc, fd, fdtop, fdmine, outs, outsx)

class Sit: pass
def prep(d, lo, hi):
    out = []
    for (hole, bA, bB), v in list(zip(d["sits"], d["vals"]))[lo:hi]:
        s = Sit(); s.hole = hole; s.bA = bA; s.bB = bB; s.N = d["N"]
        # Vh[h][mdl][k] pot share ; Vb[mdl][b][k] per-board win share
        s.Vh = [[[0.5 * (v[h][m][0][k] + v[h][m][1][k]) for k in range(3)] for m in (0, 1)] for h in (0, 1)]
        s.V = [[0.5 * (s.Vh[0][m][k] + s.Vh[1][m][k]) for k in range(3)] for m in (0, 1)]
        s.Vb = [[[0.5 * (v[0][m][b][k] + v[1][m][b][k]) for k in range(3)] for b in (0, 1)] for m in (0, 1)]
        s.F = [[feats(hole[:k] + hole[k + 1:], b) for b in (bA, bB)] for k in range(3)]
        s.cur = bot_discard(hole, bA, bB)
        rk = [_RV[c[0]] for c in hole]
        s.low = rk.index(min(rk))          # discard lowest rank (first if tied)
        s.lowlast = max(range(3), key=lambda i: (-rk[i], i))  # lowest rank, last if tied
        s.first = 0
        out.append(s)
    return out

def amax(v):
    return 0 if (v[0] >= v[1] and v[0] >= v[2]) else (1 if v[1] >= v[2] else 2)
def stats(sits, choose, mdl=0):
    n = len(sits); agree = 0; rn = []; rs = []; val = []
    for s in sits:
        c = choose(s); V = s.V[mdl]; b = amax(V)
        agree += (c == b)
        rn.append(V[b] - V[c])
        r = 0.0
        for h in (0, 1):
            bh = amax(s.Vh[h][mdl]); o = s.Vh[1 - h][mdl]
            r += 0.5 * (o[bh] - o[c])
        rs.append(r); val.append(V[c])
    def ms(x):
        m = sum(x) / len(x); sd = math.sqrt(sum((a - m) ** 2 for a in x) / (len(x) - 1))
        return m, sd / math.sqrt(len(x))
    nd = n - agree
    return {"n": n, "agree": agree / n, "reg_naive": ms(rn), "reg_split": ms(rs),
            "reg_when_wrong": (sum(rn) / nd if nd else 0.0), "value": ms(val)}
def paired(sits, chA, chB, mdl=0):
    d = [s.V[mdl][chA(s)] - s.V[mdl][chB(s)] for s in sits]
    m = sum(d) / len(d); sd = math.sqrt(sum((a - m) ** 2 for a in d) / (len(d) - 1))
    return m, sd / math.sqrt(len(d))

def build_hist(S=3000, M=10, seed=777):
    """Distribution of one heuristic-discarding opponent's final hand (type*16 + top rank nibble)."""
    from sim import DECK
    rng = random.Random(seed); hist = [0] * 2304
    for _ in range(S):
        d = rng.sample(DECK, 8); bA = d[:4]; bB = d[4:]
        rem = [c for c in DECK if c not in d]
        for _ in range(M):
            oc = rng.sample(rem, 3)
            bi = bot_discard(oc, bA, bB)
            kept = [E7[c] for j, c in enumerate(oc) if j != bi]
            for b in (bA, bB):
                kb = kept + [E7[c] for c in b]
                for r in rem:
                    if r not in oc:
                        hist[ev(kb + [E7[r]]) >> 16] += 1
    return hist
# ---------------- candidate rule family
def make_T(hist):
    tot = float(sum(hist)); T = []; cum = 0
    for h in hist:
        T.append((cum + 0.5 * h) / tot); cum += h
    return T
def chooser(P, T=None):
    mode = P["mode"]; wf = P["wf"]; ws2 = P["ws2"]; ws1 = P["ws1"]; wr = P.get("wr", 0.0)
    ux = P.get("ux", 0); wmin = P.get("wmin", 0.0)
    if mode == "pct":
        p = P.get("p", 1.0); Tp = [t ** p for t in T]; TS = Tp[1024 + 8]
    def val(f):
        cat, sc, fd, fdtop, fdmine, outs, outsx = f
        if ux: outs = outsx
        if mode == "raw":
            v = sc / 16777216.0
            if fd: v += wf * (5 - cat) * (1.0 + wr * (fdmine - 6) / 6.0)
            if outs >= 2: v += ws2 * (4 - cat)
            elif outs == 1: v += ws1 * (4 - cat)
        else:
            v = Tp[sc >> 16]
            b = v
            v += sc * 1e-12
            if fd:
                g = Tp[1280 + fdtop] - b
                if g > 0: v += wf * g * (1.0 + wr * (fdmine - 6) / 6.0)
            if outs:
                g = TS - b
                if g > 0: v += (ws2 if outs >= 2 else ws1) * g
        return v
    def ch(s):
        best_i, best_v = 0, -1e9
        for k in range(3):
            a = val(s.F[k][0]); b = val(s.F[k][1])
            v = a + b + (wmin * (a if a < b else b) if wmin else 0.0)
            if v > best_v: best_i, best_v = k, v
        return best_i
    return ch
def score(sits, P, T):
    ch = chooser(P, T)
    return sum(s.V[0][ch(s)] for s in sits) / len(sits)
def fit(sits, P, grids, T, rounds=2):
    P = dict(P); best = score(sits, P, T)
    for _ in range(rounds):
        for name, grid in grids:
            for g in grid:
                Q = dict(P); Q[name] = g
                sc = score(sits, Q, T)
                if sc > best + 1e-9: best = sc; P = Q
    return P, best

if __name__ == "__main__":
    n1 = load("n1.pkl"); n2a = load("n2a.pkl"); n2b = load("n2b.pkl"); n4 = load("n4.pkl")
    tr = {1: prep(n1, 0, 3000), 2: prep(n2a, 0, 3000), 4: prep(n4, 0, 1500)}
    te = {1: prep(n1, 3000, 6000), 2: prep(n2b, 0, 3000), 4: prep(n4, 1500, 3000)}
    T = make_T(build_hist())
    res = {"T": T}
    # precision of the reference
    print("== reference precision (heuristic-opponent model)")
    for N in (1, 2, 4):
        al = tr[N] + te[N]; sq = 0.0; cnt = 0; same = 0; clear = 0
        for s in al:
            for a in range(3):
                for b in range(a + 1, 3):
                    d0 = s.Vh[0][0][a] - s.Vh[0][0][b]; d1 = s.Vh[1][0][a] - s.Vh[1][0][b]
                    sq += (d0 - d1) ** 2 / 4.0; cnt += 1
            same += amax(s.Vh[0][0]) == amax(s.Vh[1][0])
        se = math.sqrt(sq / cnt)
        for s in al:
            v = sorted(s.V[0]); clear += (v[2] - v[1]) > 2 * se
        print(f"N={N} sits={len(al)} rms SE of a keep-vs-keep pot-share difference={100*se:.3f}% of pot; halves agree on best={same/len(al):.3f}; top-two gap > 2SE in {clear/len(al):.3f}")
        res[f"prec{N}"] = (se, same / len(al), clear / len(al))
    cur = lambda s: s.cur
    base = {"current": cur, "discard lowest rank": lambda s: s.low, "discard lowest rank (last if tied)": lambda s: s.lowlast,
            "discard first card (index 0)": lambda s: s.first}
    print("== current rule and baselines, ALL situations (train+fresh)")
    for mdl, mn in ((0, "opp=heuristic"), (1, "opp=random discard")):
        for N in (1, 2, 4):
            al = tr[N] + te[N]
            for name, ch in base.items():
                st = stats(al, ch, mdl)
                print(f"{mn} N={N} n={st['n']} {name:36s} agree={st['agree']:.3f} regret naive={100*st['reg_naive'][0]:.3f}+-{100*st['reg_naive'][1]:.3f} split={100*st['reg_split'][0]:.3f}+-{100*st['reg_split'][1]:.3f} when-wrong={100*st['reg_when_wrong']:.2f}")
                res[f"base|{mdl}|{N}|{name}"] = st
    # fit candidates
    pool = tr[1] + tr[2] + tr[4]
    wgrid = [i * 0.02 for i in range(0, 26)]
    cands = {}
    P0 = {"mode": "raw", "wf": 0.20, "ws2": 0.17, "ws1": 0.09}
    cands["B raw refit 3 weights"] = fit(pool, P0, [("wf", wgrid), ("ws2", wgrid), ("ws1", wgrid)], T)[0]
    cands["C raw + own-straight outs + flush rank"] = fit(pool, cands["B raw refit 3 weights"], [("ux", [0, 1]), ("wr", [0, .25, .5, .75, 1.0]), ("wf", wgrid), ("ws2", wgrid), ("ws1", wgrid)], T)[0]
    cands["C2 = C + both-board term"] = fit(pool, cands["C raw + own-straight outs + flush rank"], [("wmin", [-.4, -.3, -.2, -.1, 0, .1, .2, .3, .4])], T)[0]
    pg = [i * 0.05 for i in range(0, 21)]
    P1 = {"mode": "pct", "wf": 0.2, "ws2": 0.17, "ws1": 0.09, "p": 1.0}
    cands["D pct table + 3 weights + power"] = fit(pool, P1, [("p", [0.5, 0.7, 1.0, 1.3, 1.6, 2.0, 2.5, 3.0]), ("wf", pg), ("ws2", pg), ("ws1", pg)], T, rounds=3)[0]
    cands["E = D + own-straight outs + flush rank + both-board"] = fit(pool, cands["D pct table + 3 weights + power"], [("ux", [0, 1]), ("wr", [0, .25, .5, .75, 1.0]), ("wmin", [-.4, -.3, -.2, -.1, 0, .1, .2, .3, .4]), ("p", [0.5, 0.7, 1.0, 1.3, 1.6, 2.0, 2.5, 3.0]), ("wf", pg), ("ws2", pg), ("ws1", pg)], T)[0]
    res["cands"] = cands
    print("== candidates: fitted on train pool (N=1:3000, N=2:3000, N=4:1500), reported on FRESH")
    for name, P in cands.items():
        print(name, json.dumps(P))
    for mdl, mn in ((0, "opp=heuristic"), (1, "opp=random discard")):
        for N in (1, 2, 4):
            for name, P in [("A current", None)] + list(cands.items()):
                ch = cur if P is None else chooser(P, T)
                st = stats(te[N], ch, mdl); g = paired(te[N], ch, cur, mdl)
                gt = paired(tr[N], ch, cur, mdl)
                print(f"{mn} N={N} n={st['n']} {name:52s} agree={st['agree']:.3f} regret naive={100*st['reg_naive'][0]:.3f}+-{100*st['reg_naive'][1]:.3f} split={100*st['reg_split'][0]:.3f} gain-vs-current fresh={100*g[0]:+.3f}+-{100*g[1]:.3f} (train {100*gt[0]:+.3f})")
                res[f"cand|{mdl}|{N}|{name}"] = (st, g, gt)
    # error breakdown for the current rule
    print("== error breakdown, current rule (all situations), share of total naive regret")
    for N in (1, 2, 4):
        al = tr[N] + te[N]; cl = {}; tot = 0.0
        for s in al:
            V = s.V[0]; b = amax(V); c = s.cur
            if b == c: continue
            reg = V[b] - V[c]; tot += reg
            Fc, Fb = s.F[c], s.F[b]
            mc = Fc[0][0] + Fc[1][0]; mb = Fb[0][0] + Fb[1][0]
            def dr(F): return sum(2 * f[2] + (2 if f[5] >= 2 else (1 if f[5] == 1 else 0)) for f in F)
            dc, db = dr(Fc), dr(Fb)
            if reg < 0.005: key = "0 near-tie (reference gap < 0.5% of pot)"
            elif mc > mb and db > dc: key = "1 kept made hand, best keep had more draw"
            elif mc < mb: key = "2 kept draw(s) over a higher made-type sum"
            elif mc == mb and dc != db: key = "3 same type sum, different draws (draw valuation)"
            elif mc == mb and Fc[0][0] == Fb[0][0]: key = "4 same types both boards, same draws: rank/kicker within type"
            elif mc == mb: key = "5 same type sum, split differently across boards"
            elif (Fc[0][0] - Fb[0][0]) * (Fc[1][0] - Fb[1][0]) < 0: key = "6 bigger type on one board over strength on the other"
            else: key = "7 higher type sum, no more draws for best keep (type scale / rank)"
            a = cl.setdefault(key, [0, 0.0]); a[0] += 1; a[1] += reg
        print(f"N={N} situations={len(al)} total naive regret={100*tot/len(al):.3f}% of pot")
        for k in sorted(cl):
            print(f"   {k:70s} count={cl[k][0]:5d} ({100*cl[k][0]/len(al):.1f}% of sits) regret share={100*cl[k][1]/tot:.1f}% mean={100*cl[k][1]/cl[k][0]:.2f}%")
        res[f"break{N}"] = cl
    json.dump(res, open("results.json", "w"), default=str)

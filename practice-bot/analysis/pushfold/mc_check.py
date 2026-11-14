"""Independent brute-force Monte Carlo of selected spots (run with .gen-env python).
Deals real cards, applies the ranges, computes chip / ICM results with its own
code (does not use the equity matrix or the solver).  usage: mc_check.py spot_index trials"""
import sys, json, os, random, itertools, math
import eval7
HERE = os.path.dirname(os.path.abspath(__file__))
CH = json.load(open(os.path.join(HERE, "checks.json")))
RANKS = "23456789TJQKA"; SUITS = "shdc"
CARDS = [eval7.Card(r + s) for r in RANKS for s in SUITS]
PAY = (50.0, 30.0, 20.0)

def class_of(a, b):
    ra, rb = a // 4, b // 4
    if ra < rb: ra, rb = rb, ra
    if ra == rb: return RANKS[ra] * 2 + "/ab"
    return RANKS[ra] + RANKS[rb] + ("/aa" if a % 4 == b % 4 else "/ab")

ALL = list(itertools.combinations(range(52), 2))
BYCLS = {}
for h in ALL:
    BYCLS.setdefault(class_of(*h), []).append(h)

def top_weights(x):
    need = x / 100.0 * 1326; q = {}
    for k in CH["rank_order"]:
        w = len(BYCLS[k]); take = min(w, need)
        q[k] = take / w if take > 0 else 0.0
        need -= take
    return q

_cache = {}
def icm_bf(hero, others):
    """Hero's points by brute force over finishing orders of the top three."""
    key = (round(hero, 6), tuple(sorted(round(x, 6) for x in others if x > 1e-9)))
    if key in _cache: return _cache[key]
    st = [hero] + list(key[1]); T = sum(st); ev = 0.0
    for order in itertools.permutations(range(len(st)), min(3, len(st))):
        if 0 not in order: continue
        pr = 1.0; left = T
        for i in order:
            pr *= st[i] / left; left -= st[i]
        ev += pr * PAY[order.index(0)]
    _cache[key] = ev
    return ev

def value(cfg, hero, others, n_players, busters=1):
    if cfg == "chipEV": return hero
    if hero <= 1e-9:
        places = range(n_players - busters + 1, n_players + 1)
        return sum(PAY[p - 1] if p <= 3 else 0.0 for p in places) / busters
    return icm_bf(hero, others)

def run_shove(spot, cls, trials, multi, rng, indep=False):
    cfg, S, n, c = spot["cfg"], float(spot["S"]), spot["n"], spot["c"]
    NP = 9 if cfg == "chipEV" else int(cfg[3])
    q = top_weights(c)
    hero_sb = n == 1
    hp = 0.5 if hero_sb else 0.0
    order = ["bb"] if hero_sb else ["nb"] * (n - 2) + ["sb", "bb"]
    posted = {"nb": 0.0, "sb": 0.5, "bb": 1.0}
    idle = NP - 1 - n                                 # already folded, full stacks
    v_fold = value(cfg, S - hp, [S - posted[w] + (1.5 if w == "bb" else 0) for w in order] + [S] * idle, NP)
    v_steal = value(cfg, S - hp + 1.5, [S - posted[w] for w in order] + [S] * idle, NP)
    tot = tot2 = 0.0
    combos = BYCLS[cls]
    for _ in range(trials):
        h = rng.choice(combos)
        deck = [x for x in range(52) if x != h[0] and x != h[1]]
        d = rng.sample(deck, 2 * n + 5)
        if indep:      # the table's model: every opponent's hand drawn independently (no bunching)
            for k in range(n):
                d[2 * k:2 * k + 2] = rng.sample(deck, 2)
        callers = []
        for k in range(n):
            a, b = d[2 * k], d[2 * k + 1]
            if rng.random() < q[class_of(a, b)]:
                callers.append(k)
                if not multi: break
        if not callers:
            v = v_steal
        else:
            if indep:
                k = callers[0]
                d[2 * n:] = rng.sample([x for x in deck if x != d[2 * k] and x != d[2 * k + 1]], 5)
            board = [CARDS[x] for x in d[2 * n:]]
            hv = eval7.evaluate(board + [CARDS[h[0]], CARDS[h[1]]])
            cv = [eval7.evaluate(board + [CARDS[d[2 * k]], CARDS[d[2 * k + 1]]]) for k in callers]
            best = max(hv, max(cv))
            nwin = (hv == best) + sum(1 for x in cv if x == best)
            pot = S * (1 + len(callers)) + sum(posted[order[k]] for k in range(n) if k not in callers)
            share = pot / nwin
            hero = share if hv == best else 0.0
            others = [S] * idle
            cset = dict(zip(callers, cv))
            for k in range(n):
                if k in cset: others.append(share if cset[k] == best else 0.0)
                else: others.append(S - posted[order[k]])
            busters = 1 + sum(1 for x in cv if x != best) if hero == 0.0 else 1
            v = value(cfg, hero, others, NP, busters)
        tot += v; tot2 += v * v
    m = tot / trials
    return m - v_fold, math.sqrt(max(tot2 / trials - m * m, 0) / trials)

def run_call(spot, cls, trials, rng):
    cfg, S, s = spot["cfg"], float(spot["S"]), spot["s"]
    NP = int(cfg[3]); q = top_weights(s)
    rest = [S - 0.5] + [S] * (NP - 3)
    v_fold = value(cfg, S - 1, [S + 1.5] + rest, NP)
    v_win = value(cfg, 2 * S + 0.5, rest, NP); v_lose = value(cfg, 0.0, [2 * S + 0.5] + rest, NP)
    v_tie = value(cfg, S + 0.25, [S + 0.25] + rest, NP)
    vill = [hh for hh in ALL if q[class_of(*hh)] > 0]
    wts = list(itertools.accumulate(q[class_of(*hh)] for hh in vill))
    tot = tot2 = 0.0; combos = BYCLS[cls]
    for _ in range(trials):
        h = rng.choice(combos)
        while True:
            v = rng.choices(vill, cum_weights=wts)[0]
            if v[0] not in h and v[1] not in h: break
        used = set(h) | set(v)
        board = [CARDS[x] for x in rng.sample([x for x in range(52) if x not in used], 5)]
        a = eval7.evaluate(board + [CARDS[h[0]], CARDS[h[1]]]); b = eval7.evaluate(board + [CARDS[v[0]], CARDS[v[1]]])
        x = v_win if a > b else v_lose if a < b else v_tie
        tot += x; tot2 += x * x
    m = tot / trials
    return m - v_fold, math.sqrt(max(tot2 / trials - m * m, 0) / trials)

if __name__ == "__main__":
    i, trials = int(sys.argv[1]), int(sys.argv[2])
    spot = CH["spots"][i]; rng = random.Random(1000 + i); res = []
    for cls, tab in spot["hands"].items():
        if spot["kind"] == "shove":
            a = run_shove(spot, cls, trials, False, rng); b = run_shove(spot, cls, trials, True, rng)
            z = run_shove(spot, cls, trials, False, rng, True)
            res.append({"hand": cls, "table": tab, "mc_table_model": z, "mc_first_caller_real_deal": a, "mc_true_multiway": b})
        else:
            res.append({"hand": cls, "table": tab, "mc": run_call(spot, cls, trials, rng)})
        print(json.dumps({k: v for k, v in spot.items() if k != "hands"}), json.dumps(res[-1]), flush=True)

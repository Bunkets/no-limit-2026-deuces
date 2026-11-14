"""Reference simulator for the Pittsburgh discard. Usage: sim.py N S M seed out.pkl"""
import sys, ast, random, pickle, time, os
import eval7
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RANKS = "23456789TJQKA"
_RV = {c: i for i, c in enumerate(RANKS)}
DECK = [r + s for r in RANKS for s in "cdhs"]
E7 = {c: eval7.Card(c) for c in DECK}
def load_bot_fns():
    src = open(os.path.join(ROOT, "bot", "agent.py")).read()
    tree = ast.parse(src)
    ns = {"_RV": _RV, "_e7": eval7, "_E7": E7}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in ("_has_straight", "category", "_keep_value"):
            exec(compile(ast.Module([node], []), "agent.py", "exec"), ns)
    return ns
NS = load_bot_fns()
kv = NS["_keep_value"]
ev = eval7.evaluate
def bot_discard(cards, bA, bB, kv=kv):
    best_i, best_v = 0, -1.0
    for i in range(3):
        kept = cards[:i] + cards[i + 1:]
        v = kv(kept, bA) + kv(kept, bB)
        if v > best_v:
            best_i, best_v = i, v
    return best_i
def run(N, S, M, seed):
    rng = random.Random(seed)
    sits = []; vals = []; hist = [[0] * 144, [0] * 144]
    r41 = range(41)
    for s in range(S):
        d = rng.sample(DECK, 11); hole = d[:3]; bA = d[3:7]; bB = d[7:11]
        used = set(d); rem = [c for c in DECK if c not in used]
        remE = [E7[c] for c in rem]
        bE = [[E7[c] for c in bA], [E7[c] for c in bB]]
        ours = [[None] * 3, [None] * 3]
        for b in (0, 1):
            for k in range(3):
                base = [E7[c] for j, c in enumerate(hole) if j != k] + bE[b]
                ours[b][k] = [ev(base + [r]) for r in remE]
        # acc[h][mdl][b][k]
        acc = [[[[0.0] * 3 for b in (0, 1)] for mdl in (0, 1)] for h in (0, 1)]
        for m in range(M):
            idx = rng.sample(r41, 3 * N)
            sidx = set(idx)
            vidx = [i for i in r41 if i not in sidx]
            nv = len(vidx)
            h = m & 1
            keptH = []; keptR = []
            for o in range(N):
                oc = [rem[i] for i in idx[3 * o:3 * o + 3]]
                bi = bot_discard(oc, bA, bB)
                keptH.append([E7[c] for j, c in enumerate(oc) if j != bi])
                ri = rng.randrange(3)
                keptR.append([E7[c] for j, c in enumerate(oc) if j != ri])
            for mdl, keptL in ((0, keptH), (1, keptR)):
                hh = hist[mdl]
                for b in (0, 1):
                    bb = bE[b]
                    o0, o1, o2 = ours[b]
                    a0 = a1 = a2 = 0.0
                    if N == 1:
                        kb = keptL[0] + bb
                        for i in vidx:
                            mx = ev(kb + [remE[i]])
                            hh[mx >> 20] += 1
                            x = o0[i]
                            if x > mx: a0 += 1.0
                            elif x == mx: a0 += 0.5
                            x = o1[i]
                            if x > mx: a1 += 1.0
                            elif x == mx: a1 += 0.5
                            x = o2[i]
                            if x > mx: a2 += 1.0
                            elif x == mx: a2 += 0.5
                    else:
                        kbs = [k + bb for k in keptL]
                        for i in vidx:
                            r = [remE[i]]
                            scs = [ev(kb + r) for kb in kbs]
                            mx = max(scs)
                            tie = 1.0 / (1 + scs.count(mx))
                            x = o0[i]
                            if x > mx: a0 += 1.0
                            elif x == mx: a0 += tie
                            x = o1[i]
                            if x > mx: a1 += 1.0
                            elif x == mx: a1 += tie
                            x = o2[i]
                            if x > mx: a2 += 1.0
                            elif x == mx: a2 += tie
                    t = acc[h][mdl][b]
                    t[0] += a0 / nv; t[1] += a1 / nv; t[2] += a2 / nv
        half = M / 2
        vals.append([[[[x / half for x in acc[h][mdl][b]] for b in (0, 1)] for mdl in (0, 1)] for h in (0, 1)])
        sits.append((hole, bA, bB))
    return sits, vals, hist
if __name__ == "__main__":
    N, S, M, seed = map(int, sys.argv[1:5])
    t = time.time()
    sits, vals, hist = run(N, S, M, seed)
    pickle.dump({"N": N, "M": M, "seed": seed, "sits": sits, "vals": vals, "hist": hist}, open(sys.argv[5], "wb"))
    print("done", N, S, M, round(time.time() - t, 1), "s")

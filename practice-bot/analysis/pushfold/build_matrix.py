"""Stage B (run with a python that has numpy): turn rank files from gen_ranks.py
into the 169x169 class-vs-class all-in equity matrix with exact card removal.
Every (hand a, hand b, board) triple with no shared card is weighted equally,
which is the same as: random non-overlapping combos, then a random board.
usage: build_matrix.py part out.npz ranks.bin   |   build_matrix.py merge out.json a.npz b.npz ..."""
import sys, json, itertools
import numpy as np
RANKS = "23456789TJQKA"; SUITS = "shdc"
HANDS = list(itertools.combinations(range(52), 2))

def class_of(a, b):
    ra, rb = a // 4, b // 4
    if ra < rb:
        ra, rb = rb, ra
    if ra == rb:
        return RANKS[ra] + RANKS[rb] + "/ab"
    return RANKS[ra] + RANKS[rb] + ("/aa" if a % 4 == b % 4 else "/ab")

# class order: pairs high->low, then suited, then offsuit (high card, kicker desc)
ORDER = ([RANKS[r] * 2 + "/ab" for r in range(12, -1, -1)]
         + [RANKS[h] + RANKS[l] + "/aa" for h in range(12, 0, -1) for l in range(h - 1, -1, -1)]
         + [RANKS[h] + RANKS[l] + "/ab" for h in range(12, 0, -1) for l in range(h - 1, -1, -1)])
CI = {k: i for i, k in enumerate(ORDER)}
HCLS = np.array([CI[class_of(a, b)] for a, b in HANDS])
NC = 169

def overlap_pairs():
    pa, pb = [], []
    by_card = [[] for _ in range(52)]
    for i, (a, b) in enumerate(HANDS):
        by_card[a].append(i); by_card[b].append(i)
    for i, (a, b) in enumerate(HANDS):
        for j in set(by_card[a]) | set(by_card[b]):
            pa.append(i); pb.append(j)
    return np.array(pa), np.array(pb)

def part(out, path):
    perm = np.argsort(HCLS, kind="stable")
    cls = HCLS[perm]
    starts = np.searchsorted(cls, np.arange(NC))
    inv = np.empty(1326, int); inv[perm] = np.arange(1326)
    pa, pb = overlap_pairs()
    pa, pb = inv[pa], inv[pb]                 # positions in class-sorted order
    pcls = cls[pa] * NC + cls[pb]
    raw = np.fromfile(path, dtype=np.int32).reshape(-1, 1326)[:, perm]
    K = 4                                     # sub-chunks, for an empirical standard error
    W = np.zeros((K, NC, NC)); C = np.zeros((K, NC, NC))
    for bi, r in enumerate(raw):
        k = bi * K // raw.shape[0]
        valid = r >= 0
        rr = r[valid]
        n = rr.size
        o = np.argsort(rr, kind="stable")
        sr = rr[o]
        O = np.zeros((n + 1, NC), dtype=np.float32)
        O[np.arange(1, n + 1), cls[valid][o]] = 1.0
        cum = np.cumsum(O, axis=0)
        lo = np.searchsorted(sr, r, "left"); hi = np.searchsorted(sr, r, "right")
        lo[~valid] = 0; hi[~valid] = 0
        score = 0.5 * (cum[lo] + cum[hi])     # wins + ties/2 of each hand vs each class
        S = np.add.reduceat(score, starts, axis=0).astype(np.float64)
        cnt = np.add.reduceat(valid.astype(np.float64), starts)
        m = valid[pa] & valid[pb]
        ra, rb = r[pa], r[pb]
        c = ((ra > rb) + 0.5 * (ra == rb)) * m
        W[k] += S - np.bincount(pcls, weights=c, minlength=NC * NC).reshape(NC, NC)
        C[k] += np.outer(cnt, cnt) - np.bincount(pcls, weights=m, minlength=NC * NC).reshape(NC, NC)
    np.savez(out, W=W, C=C, boards=raw.shape[0])

def merge(out, files):
    W = np.zeros((NC, NC)); C = np.zeros((NC, NC)); nb = 0
    parts = []
    for f in files:
        d = np.load(f); W += d["W"].sum(0); C += d["C"].sum(0); nb += int(d["boards"])
        parts.extend(d["W"][k] / d["C"][k] for k in range(d["W"].shape[0]))
    E = W / C
    # spread between independent parts -> empirical standard error of the merged entry
    se = np.std(np.array(parts), axis=0, ddof=1) / np.sqrt(len(parts))
    # exact count of non-overlapping combo pairs between classes
    N = np.zeros((NC, NC), int)
    for (a, b), ca in zip(HANDS, HCLS):
        for (c, d), cb in zip(HANDS, HCLS):
            if a != c and a != d and b != c and b != d:
                N[ca, cb] += 1
    combos = np.bincount(HCLS, minlength=NC)
    json.dump({"meta": {"boards": nb, "method": "random boards x all non-overlapping combo pairs; ties half",
                        "se_points_median": round(float(np.median(se)) * 100, 3),
                        "se_points_max": round(float(se.max()) * 100, 3),
                        "naming": "pipeline/equity_gen.class_key"},
               "classes": ORDER, "combos": combos.tolist(),
               "pair_counts": N.tolist(),
               "matrix": [[round(float(x), 4) for x in row] for row in E]},
              open(out, "w"), separators=(",", ":"))
    print("boards", nb, "SE median/max (points)", np.median(se) * 100, se.max() * 100)
    print("antisymmetry max err", np.abs(E + E.T - 1).max())
    for a, b in [("AA/ab", "KK/ab"), ("AK/aa", "QQ/ab"), ("AK/ab", "22/ab"), ("72/ab", "AA/ab"), ("AK/ab", "AK/aa"), ("JT/aa", "22/ab")]:
        print(a, "vs", b, round(E[CI[a], CI[b]], 4))

if __name__ == "__main__":
    if sys.argv[1] == "part":
        part(sys.argv[2], sys.argv[3])
    else:
        merge(sys.argv[2], sys.argv[3:])

"""Own HU chip-EV push/fold solver at S big blinds from tables/hu169.json. SB posts 0.5, BB 1.
Linear program-free: fictitious play on class strategies + exploitability report; also threshold/pure BR iteration."""
import json, os, sys, numpy as np, common
h = json.load(open(os.path.join(common.ROOT, "tables", "hu169.json")))
M = np.array(h["matrix"]); PC = np.array(h["pair_counts"], float); W = np.array(h["combos"], float)
assert abs(W.sum() - 1326) < 1e-9 and np.allclose(PC, PC.T) and np.allclose(M + M.T, 1.0, atol=2e-3)
S = float(sys.argv[1]) if len(sys.argv) > 1 else 10.0
# joint prob of (sb class i, bb class j)
J = PC / PC.sum()
def sb_gain(c):   # EV(shove)-EV(fold) per SB class, in bb, conditional on class (unnormalised by J row)
    # final stack: fold S-0.5; shove & bb folds S+1; called 2S*eq
    return (J * ((1 - c)[None, :] * (S + 1) + c[None, :] * (2 * S * M))).sum(1) - J.sum(1) * (S - 0.5)
def bb_gain(s):   # EV(call)-EV(fold) per BB class given shove: call 2S*eq_ji, fold S-1
    return (J.T * s[None, :] * (2 * S * M - (S - 1))).sum(1)
s = np.ones(169); c = np.ones(169) * 0.5
for t in range(1, 20001):
    bs = (sb_gain(c) > 0).astype(float); bc = (bb_gain(s) > 0).astype(float)
    s += (bs - s) / (t + 1); c += (bc - c) / (t + 1)
def value(s, c):  # SB EV in bb relative to stack S
    ev = J * (s[:, None] * ((1 - c)[None, :] * 1.0 + c[None, :] * (2 * S * M - S)) + (1 - s)[:, None] * (-0.5))
    return ev.sum()
v = value(s, c)
br_s = (sb_gain(c) > 0).astype(float); br_c = (bb_gain(s) > 0).astype(float)
expl_sb = value(br_s, c) - v; expl_bb = v - value(s, br_c)
print(f"S={S}: SB shove {100*(s*W).sum()/1326:.2f}%  BB call {100*(c*W).sum()/1326:.2f}%  game value SB {v:+.4f} bb  exploitability sb {expl_sb:.5f} bb {expl_bb:.5f}")
print(f"pure best responses at the end: shove {100*(br_s*W).sum()/1326:.2f}%  call {100*(br_c*W).sum()/1326:.2f}%")
mixed = [(h['classes'][i], round(float(s[i]), 2)) for i in range(169) if 0.02 < s[i] < 0.98]
print("mixed SB classes:", mixed, " mixed BB:", [(h['classes'][i], round(float(c[i]), 2)) for i in range(169) if 0.02 < c[i] < 0.98])

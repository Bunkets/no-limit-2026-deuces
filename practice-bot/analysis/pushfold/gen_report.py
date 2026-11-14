"""Builds the generated tables for analysis/pushfold_best_response.md (numpy python).
Prints markdown to stdout."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import solve as sv
ROOT = sv.ROOT
BR = json.load(open(os.path.join(ROOT, "tables", "pushfold_br.json")))
SS = [4, 6, 8, 10, 12, 15]; NN = [1, 2, 3, 5, 7]; CC = [5, 10, 20, 35, 100]
NAME = {"chipEV": "Chip-EV (no ICM)", "icm8_eq": "ICM, 8 players, equal stacks",
        "icm6_eq": "ICM, 6 players, equal stacks", "icm4_eq": "ICM, 4 players equal (bubble)",
        "icm3_eq": "ICM, 3 players equal", "icm5_short": "ICM, 5 players, we are short (half average; others 2.25x our stack)",
        "icm5_big": "ICM, 5 players, we are big (double average = 2.67x each opponent); S = opponents' stack"}
def h(k):
    r, s = k.split("/")
    return r if r[0] == r[1] else r + ("s" if s == "aa" else "o")
out = []
P = out.append
P("### 3(a) First-in shove: % of hands that are profitable shoves, and the most marginal profitable hand\n")
P("Rows: players left to act (n) and each opponent's calling range (top c%). Columns: effective stack in BB.\n")
for cfg in sv.CONFIGS:
    P(f"\n**{NAME[cfg]}**\n")
    P("| n | c% | " + " | ".join(f"{S} BB" for S in SS) + " |")
    P("|---|---|" + "---|" * len(SS))
    for n in NN:
        if n > sv.CONFIGS[cfg][0] - 1: continue
        for c in CC:
            cells = []
            for S in SS:
                v = BR["shove"][f"{cfg}|S{S}|n{n}|c{c}"]
                cells.append(f"{v['pct']:.0f} {h(v['weakest'][0])}" if v["weakest"] else "0")
            P(f"| {n} | {c} | " + " | ".join(cells) + " |")
# exact multiway for c=100, chip EV
EQ2 = json.load(open(os.path.join(ROOT, "bot", "equity2.json")))["classes"]
P("\n**Chip-EV, c = 100 (everyone calls): exact multi-way answer from bot/equity2.json vs the one-caller table**\n")
P("| n | exact multi-way shove % (any S) | one-caller table at 10 BB |")
P("|---|---|---|")
for n in NN:
    tot = 0
    for k, v in EQ2.items():
        if v["equity"][str(n)] * (n + 1) > 1.0 - (0.05 if n == 1 else 0):   # eq*(n+1)*S > S - posted, S=10
            tot += v["weight"]
    P(f"| {n} | {tot / 13.26:.0f} | {BR['shove'][f'chipEV|S10|n{n}|c100']['pct']:.0f} |")
P("\n### 3(b) Calling an all-in (we are the big blind; shover is a non-blind seat, small blind folded)\n")
P("need = equity required to call. premium = ICM need minus chip-EV need. Then: % of hands that are profitable calls vs a shover on top s%, with the most marginal calling hand.\n")
for cfg in sv.CONFIGS:
    P(f"\n**{NAME[cfg]}**\n")
    P("| S (BB) | chip need | need | premium | s=5 | s=10 | s=20 | s=35 | s=60 | s=100 |")
    P("|---|---|---|---|---|---|---|---|---|---|")
    for S in SS:
        r = BR["call"][f"{cfg}|S{S}"]
        cells = [f"{v['pct']:.1f} {h(v['weakest'][0])}" if v["weakest"] else "0" for v in r["by_s"].values()]
        P(f"| {S} | {r['chip_need_eq']*100:.1f}% | {r['need_eq']*100:.1f}% | {r['risk_premium']*100:+.1f} | " + " | ".join(cells) + " |")
P("\nSmall blind shoves into our big blind (no dead money), need / premium:\n")
P("| config | " + " | ".join(f"{S} BB" for S in SS) + " |"); P("|---|" + "---|" * len(SS))
for cfg in ("chipEV", "icm4_eq", "icm3_eq"):
    P(f"| {cfg} | " + " | ".join(f"{BR['call'][f'{cfg}|S{S}_sb']['need_eq']*100:.1f}% / {BR['call'][f'{cfg}|S{S}_sb']['risk_premium']*100:+.1f}" for S in SS) + " |")
P("\n### 3(c) Sensitivity: shove-range % as each opponent's calling range c varies (fold probability = 1 - c/100)\n")
grid = [5, 10, 15, 20, 25, 30, 35, 45, 55]
for cfg in ("chipEV", "icm8_eq", "icm4_eq"):
    P(f"\n**{NAME[cfg]}** — shove % at each c, then slope = range points lost per 10 points of fold probability (c 10->20, 20->35)\n")
    P("| S | n | " + " | ".join(f"c={c}" for c in grid) + " | slope 10-20 | slope 20-35 |")
    P("|---|---|" + "---|" * (len(grid) + 2))
    for S in (6, 10, 15):
        for n in NN:
            k = f"{cfg}|S{S}|n{n}"
            if k not in BR["sensitivity_shove_pct_by_c"]: continue
            r = BR["sensitivity_shove_pct_by_c"][k]
            P(f"| {S} | {n} | " + " | ".join(f"{r[str(c)]:.0f}" for c in grid)
              + f" | {(r['10'] - r['20']):.1f} | {(r['20'] - r['35']) / 1.5:.1f} |")
P("\n### Equity when called vs equity against a random hand (the bot's `called_discount` / `call_discount`)\n")
P("discount = (win rate vs random) - (win rate vs a top-c% range). The bot assumes 0.10 (shoving) / 0.08 (calling) for every hand.\n")
ex = ["AA/ab", "AK/ab", "A2/ab", "K9/ab", "22/ab", "87/aa", "T7/ab", "72/ab"]
P("| range top c% | mean (all hands) | min | max | " + " | ".join(h(e) for e in ex) + " |")
P("|---|---|---|---|" + "---|" * len(ex))
for c, v in BR["eq_vs_calling_range"].items():
    P(f"| {c} | {v['mean_all']:.3f} | {v['min']:.3f} | {v['max']:.3f} | " + " | ".join(f"{v['examples'][e]:.3f}" for e in ex) + " |")
# bot model vs correct
P("\n### What the bot's current formula does vs the best response (same field: each opponent folds 80%, i.e. calls top 20%)\n")
P("Bot formula re-implemented here: all-fold probability 0.80^n, win rate when called = (vs random) - 0.10, one caller (the big blind), icm_margin as given, shove_max ignored.\n")
P("| config | S | n | correct shove % | bot formula, margin 0 | bot formula, margin 0.2 pts | correct with margin 0.2 |")
P("|---|---|---|---|---|---|---|")
for cfg in ("icm8_eq", "icm6_eq", "icm4_eq", "icm3_eq"):
    for S in (6, 10):
        for n in (1, 3, 7):
            if n > sv.CONFIGS[cfg][0] - 1: continue
            m = sv.shove_ev(S, n, 20, cfg)
            vf, vs, wl = sv.shove_values(S, n, cfg)
            vw, vl = wl[-1]
            eqb = np.clip(sv.EQR - 0.10, 0, 1)
            f = 0.8 ** n
            mb = f * vs + (1 - f) * (eqb * vw + (1 - eqb) * vl) - vf
            pc = lambda x: float((sv.W * x).sum() / 13.26)
            P(f"| {cfg} | {S} | {n} | {pc(m > 0):.0f} | {pc(mb > 0):.0f} | {pc(mb > 0.2):.0f} | {pc(m > 0.2):.0f} |")
print("\n".join(out))

"""Minimal independent parser: fold-to-first-in-shove (clean responses) and all-fold share by opponents behind."""
import gzip, json, sys, os, collections, common
fn = sys.argv[1] if len(sys.argv) > 1 else os.path.join(common.ROOT, "analysis/data/real_engine_mixed300.jsonl.gz")
num = den = 0; allf = collections.Counter(); allf_noshow = collections.Counter(); blind_allin = collections.Counter(); alld = collections.Counter()
by_depth = collections.defaultdict(lambda: [0, 0]); shoves = 0; tables = hands = 0
odd = collections.Counter()
with gzip.open(fn, "rt") as f:
    you = json.loads(next(f))["you"]
    for line in f:
        t = json.loads(line)
        if "you" in t and "hands" not in t: continue
        tables += 1; seats = t["seats"]; fill = t.get("fillers") or [False] * len(seats)
        field = [seats[i] != you and not fill[i] for i in range(len(seats))]
        for h in t["hands"]:
            hands += 1; sb = h["stacks_before"]; N = len(sb)
            stack = list(sb); bet = [0] * N; folded = [False] * N
            shover = None; voluntary = False; clean = True; anyone_continued = False; behind = None; responded = set()
            for e in h["events"]:
                k = e["kind"]
                if k == "board": break
                if k not in ("blind", "ante", "fold", "check", "call", "raise"): 
                    if k not in ("win", "stack", "show", "select", "reveal"): odd[k] += 1
                    if k in ("win", "show"): break
                    continue
                s = e["seat"]
                if k in ("blind", "ante"):
                    stack[s] -= e["amount"]; bet[s] += e["amount"]; continue
                if shover is None:
                    if voluntary:           # somebody limped / raised small first: not a first-in spot
                        break
                    if k == "fold": folded[s] = True; continue
                    if k == "check": voluntary = True; continue
                    voluntary = True
                    if k == "raise":
                        add = e["amount"] - bet[s]
                        if add == stack[s]:          # whole stack in: first-in shove
                            shover = s; shoves += 1
                            behind = sum(1 for j in range(N) if j != s and sb[j] > 0 and not folded[j] and stack[j] > 0)
                            stack[s] = 0; bet[s] = e["amount"]
                            depth = sb[s] / h["blinds"][1]
                            continue
                    break
                else:
                    # responses to the shove
                    if s in responded: odd["second_response"] += 1
                    if clean and s not in responded and field[s]:
                        den += 1; num += (k == "fold")
                        dk = "<=5" if depth <= 5 else "<=8" if depth <= 8 else "<=12" if depth <= 12 else "<=20" if depth <= 20 else ">20"
                        by_depth[dk][1] += 1; by_depth[dk][0] += (k == "fold")
                    responded.add(s)
                    if k == "fold": folded[s] = True
                    else: clean = False; anyone_continued = True
            if shover is not None:
                alld[behind] += 1; allf[behind] += (not anyone_continued)
                shown = any(e["kind"] == "show" for e in h["events"])
                allf_noshow[behind] += (not anyone_continued and not shown)
                if not anyone_continued and shown:
                    # explanation check: an opponent was already all-in from posting a blind
                    blind_allin[behind] += any(j != shover and sb[j] > 0 and not folded[j] and stack[j] == 0 for j in range(N))
print(f"tables {tables} hands {hands} first-in shoves {shoves}")
print(f"single-opponent fold rate (clean): {num}/{den} = {num/den:.4f}")
for k in ("<=5", "<=8", "<=12", "<=20", ">20"):
    a, b = by_depth[k]; print(f"  shover depth {k}: {a}/{b} = {a/b if b else float('nan'):.4f}")
for b in sorted(alld): print(f"all-fold with {b} behind: {allf[b]}/{alld[b]} = {allf[b]/alld[b]:.4f}")
for b in sorted(alld): print(f"  variant 'all folded AND no showdown' with {b} behind: {allf_noshow[b]}/{alld[b]} = {allf_noshow[b]/alld[b]:.4f}; all-fold-but-showdown hands explained by a blind already all-in: {blind_allin[b]} of {allf[b]-allf_noshow[b]}")
print("odd:", dict(odd))
th = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "v5_field_theirs.json")))["fold_to_shove"]
print("theirs overall", th["overall"], " behind=2", th["all_fold_by_opponents_behind"]["2"])
print(f"diff overall {100*(num/den - th['overall']['p']):+.2f} pp; diff behind=2 {100*(allf[2]/alld[2] - th['all_fold_by_opponents_behind']['2']['p']):+.2f} pp")

#!/usr/bin/env python3
"""Points per arm when the bot picks its arm from our seat number.
    python3 arms_by_seat.py HISTORY.jsonl.gz [arms=2]
Arm = seat % arms (arm 0 = control). Reports points, margin and places."""
import gzip, json, math, sys
path = sys.argv[1]; arms = int(sys.argv[2]) if len(sys.argv) > 2 else 2
pts = [[] for _ in range(arms)]; places = [[0] * 8 for _ in range(arms)]; fails = [0] * arms
with gzip.open(path, "rt") as f:
    f.readline()
    for line in f:
        pub = json.loads(line); own = json.loads(f.readline())["you"]; me = own["seat"]
        if pub["fillers"][me] or not pub["hands"]: continue
        a = me % arms; last = pub["hands"][-1]
        pts[a].append(last["equity_after"][me]); fails[a] += len(own.get("automatic", ()))
        place = None
        for h in pub["hands"]:
            if h["stacks_before"][me] > 0 and h["stacks_after"][me] <= 0:
                place = 1 + sum(1 for x in h["stacks_after"] if x > 0); break
        if place is None:
            fin = last["stacks_after"]; place = 1 + sum(1 for x in fin if x > fin[me])
        places[a][min(place, 8) - 1] += 1
res = []
for a in range(arms):
    n = len(pts[a]); m = sum(pts[a]) / n; se = math.sqrt(sum((x - m) ** 2 for x in pts[a]) / (n - 1) / n)
    res.append((m, se, n)); t = sum(places[a])
    print(f"arm {a}: {n} tables  {m:6.2f} points per table (+/- {2*se:.2f})  failed decisions {fails[a]}  places "
          + " ".join(f"{i+1}:{100*c/t:.0f}%" for i, c in enumerate(places[a])))
for a in range(1, arms):
    d = res[a][0] - res[0][0]; se = math.sqrt(res[a][1] ** 2 + res[0][1] ** 2)
    print(f"arm {a} minus arm 0: {d:+.2f} points per table, {d/se:+.1f} standard errors")

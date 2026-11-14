import json
from collections import defaultdict
A = json.load(open("/home/ubuntu/work/clone/ex5_r5.json")); B = json.load(open("/home/ubuntu/work/clone/ex5_p7.json"))
WA, WB = 2.0, 1.0           # round 5 (newest) counts double; practice 7 once
ACTS = ("fold", "check", "call", "raise", "shove")
tab = {}
keys = set(A["counts"]) | set(B["counts"])
for k in keys:
    c = defaultdict(float)
    for src, w in ((A, WA), (B, WB)):
        for a, v in src["counts"].get(k, {}).items(): c[a] += w * v
    n = sum(c.values())
    if n < 40: continue
    tab[k] = [round(n, 1)] + [round(c[a] / n, 4) for a in ACTS]
size = {}
def med(xs): xs = sorted(xs); return xs[len(xs) // 2]
for k in set(A["sizes"]) | set(B["sizes"]):
    xs = A["sizes"].get(k, []) * 2 + B["sizes"].get(k, [])
    if len(xs) >= 20: size[k] = round(med(xs), 3)
json.dump({"tab": tab, "size": size}, open("/home/ubuntu/work/clone/bot/clone.json", "w"))
print("cells", len(tab), "sizes", size)
for k in ("0|F", "0|R0", "0|R1", "0|R2", "0|R3", "0|O0", "0|O1", "0|O2", "0|O3", "1|C", "2|C", "3|C", "1|B0", "1|B1", "1|B2", "2|B1", "3|B1"):
    v = tab.get(k)
    if v: print("%-6s n=%8.0f fold %.2f check %.2f call %.2f raise %.2f shove %.2f" % ((k, v[0]) + tuple(v[1:])))
for d in range(6):
    v = tab.get("0|%d|F" % d)
    if v: print("first-in, stack bucket %d: n=%7.0f fold %.2f check %.2f raise %.2f shove %.2f" % ((d, v[0]) + (v[1], v[2], v[4], v[5])))

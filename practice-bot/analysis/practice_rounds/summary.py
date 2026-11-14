import csv, sys, glob
rows = {}
for f in sys.argv[1:]:
    for r in csv.DictReader(open(f)):
        rows.setdefault(int(r["table"]), {})[r["arm"]] = r
pairs = [(v["A"], v["B"]) for v in rows.values() if "A" in v and "B" in v]
n = len(pairs)
d = [float(b["points"]) - float(a["points"]) for a, b in pairs]
m = sum(d) / n; se = (sum((x - m) ** 2 for x in d) / (n - 1) / n) ** 0.5
print("paired tables:", n, " tables where the result differed:", sum(1 for x in d if abs(x) > 1e-9))
for name, i in (("A (unchanged)", 0), ("B (candidate)", 1)):
    x = [p[i] for p in pairs]
    pts = sum(float(r["points"]) for r in x) / n
    places = [sum(1 for r in x if int(r["place"]) == k) for k in range(1, 9)]
    spots = sum(int(r["spots"]) for r in x); went = sum(int(r["went_in"]) for r in x)
    print("%s: points %.3f  places %s  bust before 4th (5th-8th): %.1f%%  short all-in spots %d, went in %d (%.1f%%)  over 1 ms %d  exceptions %d  illegal %d" % (
        name, pts, places, 100.0 * sum(places[4:]) / n, spots, went, 100.0 * went / max(1, spots),
        sum(int(r["slow"]) for r in x), sum(int(r["exceptions"]) for r in x), sum(int(r["illegal"]) for r in x)))
print("B minus A: %+.3f +- %.3f points per table (%.1f standard errors)" % (m, se, m / se if se else 0))

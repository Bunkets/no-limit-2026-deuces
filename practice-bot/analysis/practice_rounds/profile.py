import json, sys
d = json.load(open(sys.argv[1]))
rows = []
for k, v in d.items():
    if v.get("tables", 0) < 80 or v.get("dealt", 0) < 5000:
        continue
    g = lambda a, b: v.get(a, 0) / max(1, v.get(b, 0))
    rows.append(dict(team=k, tables=int(v["tables"]), pts=v["points"] / v["tables"], open=g("opens", "open_chances"),
                     ftr=g("fold_to_raise", "raise_faced"), rr=g("reraise", "raise_faced"), call=g("call_raise", "raise_faced"),
                     allin=g("allins", "dealt"), flop=g("flops", "dealt"), win=g("wins", "tables")))
rows.sort(key=lambda r: -r["pts"])
def pr(r): print("%-22s %6d %6.2f  open %4.0f%%  fold-to-raise %4.0f%%  re-raise %4.1f%%  call %4.1f%%  all-in/hand %4.1f%%  sees flop %4.1f%%  wins %4.1f%%" % (
    r["team"][:22], r["tables"], r["pts"], 100*r["open"], 100*r["ftr"], 100*r["rr"], 100*r["call"], 100*r["allin"], 100*r["flop"], 100*r["win"]))
print("teams with 80+ tables:", len(rows))
print("TOP 10"); [pr(r) for r in rows[:10]]
print("OURS"); [pr(r) for r in rows if r["team"] == "Deuces"]
n = len(rows)
def avg(sub, key): return sum(r[key] for r in sub) / len(sub)
for name, sub in (("top 10", rows[:10]), ("top quartile", rows[:n//4]), ("middle half", rows[n//4:3*n//4]), ("bottom quartile", rows[3*n//4:]), ("all others (not us)", [r for r in rows if r["team"] != "Deuces"])):
    print("%-20s pts %5.2f  open %4.0f%%  fold-to-raise %4.0f%%  re-raise %4.1f%%  call %4.1f%%  all-in/hand %4.1f%%  flop %4.1f%%" % (
        name, avg(sub, "pts"), 100*avg(sub, "open"), 100*avg(sub, "ftr"), 100*avg(sub, "rr"), 100*avg(sub, "call"), 100*avg(sub, "allin"), 100*avg(sub, "flop")))
def corr(key):
    xs = [r[key] for r in rows if r["team"] != "Deuces"]; ys = [r["pts"] for r in rows if r["team"] != "Deuces"]
    mx, my = sum(xs)/len(xs), sum(ys)/len(ys)
    sxy = sum((x-mx)*(y-my) for x, y in zip(xs, ys)); sx = sum((x-mx)**2 for x in xs)**.5; sy = sum((y-my)**2 for y in ys)**.5
    return sxy/(sx*sy)
print("correlation of each habit with team points (other teams): " + "  ".join("%s %+.2f" % (k, corr(k)) for k in ("open", "ftr", "rr", "call", "allin", "flop")))

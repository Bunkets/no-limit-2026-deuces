import gzip, json, sys
from collections import defaultdict
path = sys.argv[1]; maxt = int(sys.argv[2])
LEAD = {"Pluto", "Team-024", "Team-036", "Team-022", "Team-006", "Team-044"}
def dbk(x): return 0 if x <= 8 else 1 if x <= 12 else 2 if x <= 20 else 3 if x <= 30 else 4 if x <= 50 else 5
D = {"LEAD": defaultdict(lambda: [0, 0.0]), "US": defaultdict(lambda: [0, 0.0])}
T = {"LEAD": [0, 0.0], "US": [0, 0.0]}
HD = {"LEAD": 0, "US": 0}
with gzip.open(path, "rt") as g:
    hdr = json.loads(g.readline()); names = {e["entry_id"]: e["team_name"] for e in hdr["entries"]}
    n = 0
    while n < maxt:
        a = g.readline()
        if not a: break
        g.readline(); pub = json.loads(a); n += 1
        who = {}
        for s, ent in enumerate(pub["seats"]):
            if pub["fillers"][s]: continue
            nm = names.get(ent, "?")
            if nm in LEAD: who[s] = "LEAD"
            elif nm == "Deuces": who[s] = "US"
        for s, grp in who.items():
            if pub["hands"]: T[grp][0] += 1; T[grp][1] += pub["hands"][-1]["equity_after"][s]
        for h in pub["hands"]:
            sb = h["stacks_before"]; bb = h["blinds"][1] or 1
            for s, grp in who.items():
                if sb[s] <= 0: continue
                HD[grp] += 1
                bet = defaultdict(int); put = defaultdict(int); top = 0; act = None; opened = False
                for e in h["events"]:
                    k = e["kind"]; q = e.get("seat"); amt = e.get("amount", 0)
                    if k == "board": break
                    if k == "blind": bet[q] += amt; put[q] += amt; top = max(top, bet[q]); continue
                    if k not in ("fold", "call", "raise", "check"): continue
                    if q == s:
                        s0 = sb[s]; rem = s0 - put[s]; to_call = max(0, top - bet[s])
                        allin = (k == "raise" and put[s] + amt - bet[s] >= s0) or (k == "call" and put[s] + amt >= s0)
                        act = "fold" if k == "fold" else "check" if k == "check" else "call" if k == "call" else ("shove" if allin else "raise")
                        if top <= bb: sit = "F"
                        else:
                            f = to_call / max(1, rem); sit = ("O" if opened else "R") + str(0 if f < .10 else 1 if f < .25 else 2 if f < .60 else 3)
                        dp = h["equity_after"][s] - h["equity_before"][s]
                        r = D[grp][(sit, dbk(sb[s] / bb), act)]; r[0] += 1; r[1] += dp
                        break
                    if k == "raise": bet[q] = amt; put[q] += 0; top = max(top, amt)
                    elif k == "call": bet[q] += amt; put[q] += amt
                    # track puts for raises
                    if k == "raise": pass
print("tables read: %d   our seat-tables %d, leader seat-tables %d" % (n, T["US"][0], T["LEAD"][0]))
for g in ("LEAD", "US"): print("  %-5s points per table %.2f   hands %d" % (g, T[g][1] / max(1, T[g][0]), HD[g]))
acts = ("fold", "check", "call", "raise", "shove")
sits = ("F", "R0", "R1", "R2", "R3")
print("\n(a) ACTION SHARES  (fold/call/raise/shove)   leaders  vs  us ;   (b) mean points change per hand when taking that action")
for sit in sits:
    for d in range(6):
        row = []
        for g in ("LEAD", "US"):
            c = {a: D[g].get((sit, d, a), [0, 0.0]) for a in acts}
            tot = sum(v[0] for v in c.values())
            row.append((tot, c))
        if row[0][0] < 150 or row[1][0] < 150: continue
        out = "%-3s %-6s " % (sit, ("<=8", "8-12", "12-20", "20-30", "30-50", ">50")[d])
        for tot, c in row:
            out += "n=%5d %.2f/%.2f/%.2f/%.2f  " % (tot, c["fold"][0] / tot, c["call"][0] / tot, c["raise"][0] / tot, c["shove"][0] / tot)
        ev = ""
        for a in ("fold", "call", "raise", "shove"):
            l = D["LEAD"].get((sit, d, a), [0, 0]); u = D["US"].get((sit, d, a), [0, 0])
            ev += " %s %s/%s" % (a[:2], ("%+.2f" % (l[1] / l[0])) if l[0] >= 25 else " -  ", ("%+.2f" % (u[1] / u[0])) if u[0] >= 25 else " -  ")
        print(out + "| EV lead/us:" + ev)
# totals by sit and group: points per table
print("\n(c) TOTAL points per table by first-decision situation: leaders / us")
for sit in sits:
    r = []
    for g in ("LEAD", "US"):
        tot = sum(v[1] for (s_, d, a), v in D[g].items() if s_ == sit) / max(1, T[g][0]); cnt = sum(v[0] for (s_, d, a), v in D[g].items() if s_ == sit) / max(1, T[g][0])
        r.append((cnt, tot))
    print("  %-3s leaders %5.1f hands/table %+6.2f pts/table | us %5.1f hands/table %+6.2f pts/table" % (sit, r[0][0], r[0][1], r[1][0], r[1][1]))

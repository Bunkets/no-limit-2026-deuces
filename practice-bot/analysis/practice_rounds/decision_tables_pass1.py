"""One pass over a round file: per-table features (style inference) and a decision table.
python pass1.py FILE OUT_PREFIX BOTDIR [max_tables]"""
import gzip, json, sys, importlib.util, os, csv, pickle
from collections import defaultdict
path, out, botdir = sys.argv[1], sys.argv[2], sys.argv[3]
maxt = int(sys.argv[4]) if len(sys.argv) > 4 else 10**9
sys.path.insert(0, botdir)
spec = importlib.util.spec_from_file_location("botagent", os.path.join(botdir, "agent.py"))
bot = importlib.util.module_from_spec(spec); spec.loader.exec_module(bot)
PB = (0.03, 0.06, 0.10, 0.15, 0.20, 0.30, 0.45, 0.65, 1.01)
def pb(p):
    for i, e in enumerate(PB):
        if p < e: return i
    return len(PB) - 1
def db(x): return 0 if x <= 8 else 1 if x <= 12 else 2 if x <= 20 else 3 if x <= 30 else 4 if x <= 50 else 5
def ab(n): return 0 if n <= 2 else 1 if n <= 4 else 2 if n <= 6 else 3
agg = defaultdict(lambda: [0, 0.0, 0.0])
tabs = csv.writer(open(out + "_tables.csv", "w", newline=""))
tabs.writerow(["iteration", "table", "points", "place", "hands", "open_chances", "opens", "faced", "folded", "shoves"])
n = 0
with gzip.open(path, "rt") as g:
    hdr = json.loads(g.readline())
    while n < maxt:
        a = g.readline()
        if not a: break
        b = g.readline()
        pub = json.loads(a); you = json.loads(b)["you"]
        me = you["seat"]; hands = pub["hands"]
        if not hands or pub["fillers"][me]: continue
        n += 1
        oc = op = fc = fo = sh = 0
        for idx, h in enumerate(hands):
            sb = h["stacks_before"]; s0 = sb[me]
            if s0 <= 0 or len(you["cards"][idx]) != 3: continue
            bbv = h["blinds"][1] or 1
            raised = False; bet = defaultdict(int); put = defaultdict(int); act = None; faced_frac = 0.0; top = 0
            for e in h["events"]:
                k = e["kind"]; s = e.get("seat"); amt = e.get("amount", 0)
                if k == "board": break
                if k == "blind": bet[s] += amt; put[s] += amt; top = max(top, bet[s])
                elif k in ("fold", "check", "call", "raise"):
                    if s == me:
                        act = k
                        if k == "raise":
                            allin = (put[me] + amt - bet[me]) >= s0
                        elif k == "call":
                            allin = (put[me] + amt) >= s0
                        else: allin = False
                        faced_frac = (top - bet[me]) / s0 if s0 else 0
                        break
                    if k == "call": bet[s] += amt; put[s] += amt
                    elif k == "raise":
                        put[s] += amt - bet[s]; bet[s] = amt; top = max(top, amt); raised = True
            if act is None: continue
            alive = sum(1 for x in sb if x > 0)
            p, _eq = bot.hand_strength(tuple(you["cards"][idx]), 1)
            if not raised and top <= bbv:
                sit = "open"
                oc += 1
                if act == "raise": op += 1
                if allin: sh += 1
                key = ("open", db(s0 / bbv), ab(alive), pb(p), "shove" if allin else act)
            elif raised:
                sit = "vs_raise"
                fc += 1
                if act == "fold": fo += 1
                tc = 0 if faced_frac < 0.15 else 1 if faced_frac < 0.35 else 2 if faced_frac < 0.8 else 3
                key = ("vs_raise%d" % tc, db(s0 / bbv), ab(alive), pb(p), ("shove" if allin else act))
            else:
                continue
            r = agg[key]; r[0] += 1; r[1] += h["equity_after"][me] - h["equity_before"][me]
            r[2] += (h["stacks_after"][me] - s0) / bbv
        tabs.writerow([pub["iteration"], pub["table"], round(hands[-1]["equity_after"][me], 4), 0, len(hands), oc, op, fc, fo, sh])
pickle.dump(dict(agg), open(out + "_agg.pkl", "wb"))
print("tables", n)

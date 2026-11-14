"""Facing a raise before the flop with a short stack: what we did, by hand strength.

  ~/work/starter-kit/.venv/bin/python short_stack_calls.py FILE.jsonl.gz BOT_DIR [max_bb=12]

Uses every scored table in the file (this one question needs the sample). For each hand
where we faced a raise with at most max_bb big blinds, groups by our starting-hand
percentile (the bot's own hand_strength; 0 = best) and by whether the raise we faced was
an all-in, and reports how often we folded or put the chips in and the points change of
each. Folding and calling hands differ in more than the cards, so read the call-minus-fold
gap as a pointer, not as a measured gain.
"""
import importlib.util, os, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze

path, botdir = sys.argv[1], os.path.abspath(sys.argv[2])
max_bb = float(sys.argv[3]) if len(sys.argv) > 3 else 12
max_tables = int(sys.argv[4]) if len(sys.argv) > 4 else 0
min_bb = float(sys.argv[5]) if len(sys.argv) > 5 else 0
sys.path.insert(0, botdir)
spec = importlib.util.spec_from_file_location("botagent", os.path.join(botdir, "agent.py"))
bot = importlib.util.module_from_spec(spec); spec.loader.exec_module(bot)
EDGES = (0.05, 0.10, 0.15, 0.20, 0.30, 0.50, 1.01)
rows = defaultdict(lambda: {"fold": [], "in": []})
seen = 0
for header, pub, you in analyze.pairs(path):
    if max_tables and seen >= max_tables:
        break
    seen += 1
    me = you["seat"]
    if pub["fillers"][me]:
        continue
    for idx, h in enumerate(pub["hands"]):
        s0 = h["stacks_before"][me]
        bb = h["blinds"][1]
        if s0 <= min_bb * bb or s0 > max_bb * bb or len(you["cards"][idx]) != 3:
            continue
        # replay to our first preflop decision
        bet = defaultdict(int); put = defaultdict(int); raised = False; shove = False; act = None
        for e in h["events"]:
            k = e["kind"]; s = e.get("seat"); amt = e.get("amount", 0)
            if k == "board":
                break
            if k == "blind":
                bet[s] += amt; put[s] += amt
            elif s == me and k in ("fold", "call", "raise", "check"):
                act = k
                break
            elif k == "call":
                bet[s] += amt; put[s] += amt
            elif k == "raise":
                put[s] += amt - bet[s]; bet[s] = amt; raised = True
                if put[s] >= h["stacks_before"][s]:
                    shove = True
        if not raised or act not in ("fold", "call", "raise"):
            continue
        p, _eq = bot.hand_strength(tuple(you["cards"][idx]), 1)
        b = next(i for i, x in enumerate(EDGES) if p < x)
        dp = h["equity_after"][me] - h["equity_before"][me]
        rows[("all-in" if shove else "raise", b)]["fold" if act == "fold" else "in"].append(dp)
print("facing a raise with <= %g big blinds, all scored tables" % max_bb)
print("%-8s %-12s %7s %7s %6s %18s %18s" % ("facing", "hand top %", "folds", "go in", "in %", "points when in", "points when fold"))
lo = 0.0
for kind in ("all-in", "raise"):
    lo = 0.0
    for b, hi in enumerate(EDGES):
        r = rows[(kind, b)]
        mi, si = analyze.mean_se(r["in"]); mf, sf = analyze.mean_se(r["fold"])
        n = len(r["in"]) + len(r["fold"])
        if n:
            print("%-8s %3.0f-%-8.0f %7d %7d %5.0f%% %+9.2f +- %-5.2f %+9.2f +- %-5.2f" % (
                kind, lo * 100, min(hi, 1) * 100, len(r["fold"]), len(r["in"]), 100.0 * len(r["in"]) / n, mi, si, mf, sf))
        lo = hi

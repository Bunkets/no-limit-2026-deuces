"""Count what the leading teams do, by situation. python extract.py OUT.json FILE [FILE...]
Every decision by a leading team is recorded as (street, context...) -> action counts."""
import gzip, json, sys
from collections import defaultdict
import os
TOP = set(os.environ.get("TOPNAMES", "").split(",")) if os.environ.get("TOPNAMES") else {"Pluto", "Team-050", "Team-038", "Team-022", "Team-024"}
out = sys.argv[1]
C = defaultdict(lambda: defaultdict(int))
SZ = defaultdict(list)
def dbk(x): return 0 if x <= 8 else 1 if x <= 12 else 2 if x <= 20 else 3 if x <= 30 else 4 if x <= 50 else 5
def abk(n): return 0 if n <= 2 else 1 if n <= 4 else 2 if n <= 6 else 3
def costk(f): return 0 if f < 0.10 else 1 if f < 0.25 else 2 if f < 0.60 else 3
def pbk(r): return 0 if r < 0.4 else 1 if r < 0.8 else 2
for path in sys.argv[2:]:
    with gzip.open(path, "rt") as g:
        hdr = json.loads(g.readline()); names = {e["entry_id"]: e["team_name"] for e in hdr["entries"]}
        while True:
            a = g.readline()
            if not a: break
            g.readline()
            pub = json.loads(a)
            who = {}
            for s, ent in enumerate(pub["seats"]):
                nm = names.get(ent, "?")
                if nm in TOP and not pub["fillers"][s]: who[s] = nm
            if not who: continue
            for h in pub["hands"]:
                sb = h["stacks_before"]; bb = h["blinds"][1] or 1; n = len(sb)
                alive = [i for i in range(n) if sb[i] > 0]
                na = len(alive)
                btn = h["button"]
                order = [i for i in alive if i > btn] + [i for i in alive if i <= btn]   # SB first ... button last
                pos = {}
                for r, s in enumerate(order):
                    if na == 2: pos[s] = "SB" if s == btn else "BB"
                    elif r == 0: pos[s] = "SB"
                    elif r == 1: pos[s] = "BB"
                    elif r == na - 1: pos[s] = "BTN"
                    elif r == na - 2: pos[s] = "CO"
                    else: pos[s] = "EARLY"
                street = 0; bet = defaultdict(int); put = defaultdict(int); top = 0; folded = set(); acted = defaultdict(int)
                opened = set(); first_bet_street = None
                for e in h["events"]:
                    k = e["kind"]; s = e.get("seat"); amt = e.get("amount", 0)
                    if k == "blind": bet[s] += amt; put[s] += amt; top = max(top, bet[s]); continue
                    if k == "board":
                        if e["amount"] == 1:
                            street += 1; bet = defaultdict(int); top = 0
                        continue
                    if k not in ("fold", "call", "raise", "check"): continue
                    pot = sum(put.values())
                    if s in who:
                        s0 = sb[s]; rem = s0 - put[s]
                        to_call = max(0, top - bet[s])
                        allin = (k == "raise" and put[s] + (amt - bet[s]) >= s0) or (k == "call" and put[s] + amt >= s0)
                        act = "fold" if k == "fold" else "check" if k == "check" else ("call" if k == "call" else ("shove" if allin else "raise"))
                        if street == 0:
                            if top <= bb and (to_call == 0 or (bet[s] == bb)):
                                sit = "F"
                            elif top <= bb:
                                sit = "F"
                            else:
                                f = to_call / max(1, rem)
                                sit = ("O" if s in opened else "R") + str(costk(f))
                            key = "0|%d|%d|%s|%s" % (dbk(s0 / bb), abk(na), pos[s], sit)
                            C[key][act] += 1
                            C["0|%d|%s|%s" % (dbk(s0 / bb), pos[s], sit)][act] += 1
                            C["0|%d|%s" % (dbk(s0 / bb), sit)][act] += 1
                            C["0|%s" % sit][act] += 1
                            if act == "raise" and sit == "F": SZ["open|%d" % dbk(s0 / bb)].append((amt) / bb)
                            if act == "raise" and sit[0] in "RO": SZ["3b|%d" % costk(to_call / max(1, rem))].append(amt / max(1, top))
                        else:
                            inhand = len([i for i in alive if i not in folded])
                            hu = 1 if inhand <= 2 else 0
                            if to_call == 0:
                                sit = "C"
                                if act == "raise":
                                    add = amt - bet[s]; SZ["bet|%d" % street].append(add / max(1, pot))
                            else:
                                sit = "B%d" % pbk(to_call / max(1, pot))
                            sf = rem / max(1, pot)
                            key = "%d|%d|%s" % (street, hu, sit)
                            C[key][act] += 1
                            C["%d|%s" % (street, sit)][act] += 1
                    if k == "fold": folded.add(s)
                    elif k == "raise":
                        add = amt - bet[s]; put[s] += add; bet[s] = amt; top = max(top, amt)
                        if street == 0: opened.add(s)
                    elif k == "call": bet[s] += amt; put[s] += amt
json.dump({"counts": {k: dict(v) for k, v in C.items()}, "sizes": {k: sorted(v)[:: max(1, len(v) // 200)] for k, v in SZ.items()}}, open(out, "w"))
print("cells", len(C))

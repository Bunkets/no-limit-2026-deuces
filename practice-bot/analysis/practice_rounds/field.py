"""What every team at our tables does, from the public events of a participant hand history.

  python3.12 field.py FILE.jsonl.gz [max_tables] > out.json

Per team (names from the header): scored tables, points per table (final equity of its
seat), hands dealt in, preflop open-raise rate when first in, fold-to-raise rate, all-in
rate, and how often it takes a flop. Fillers are skipped. Points are the final equity of the
seat at the last hand of the table.
"""
import gzip, json, sys
from collections import defaultdict

def main():
    path = sys.argv[1]
    maxt = int(sys.argv[2]) if len(sys.argv) > 2 else 10**9
    T = defaultdict(lambda: defaultdict(float))
    with gzip.open(path, "rt") as g:
        hdr = json.loads(g.readline())
        names = {e["entry_id"]: e["team_name"] for e in hdr["entries"]}
        n = 0
        while n < maxt:
            a = g.readline()
            if not a:
                break
            g.readline()
            pub = json.loads(a)
            hands = pub["hands"]
            if not hands:
                continue
            n += 1
            seats = pub["seats"]
            for s, ent in enumerate(seats):
                if pub["fillers"][s]:
                    continue
                t = T[names.get(ent, ent)]
                t["tables"] += 1
                t["points"] += hands[-1]["equity_after"][s]
                if hands[-1]["stacks_after"][s] > 0 and sum(1 for x in hands[-1]["stacks_after"] if x > 0) == 1:
                    t["wins"] += 1
            for h in hands:
                sb = h["stacks_before"]
                bb = h["blinds"][1]
                raised = False
                acted = set()
                put = defaultdict(int)
                rb = defaultdict(int)
                pre = True
                sawflop = set()
                for e in h["events"]:
                    k = e["kind"]; s = e.get("seat"); amt = e.get("amount", 0)
                    if k == "board":
                        if pre:
                            pre = False
                            for q in range(len(sb)):
                                if sb[q] > 0 and q not in folded_pre:
                                    sawflop.add(q)
                        continue
                    if not pre:
                        break
                    if k == "blind":
                        rb[s] += amt; put[s] += amt
                        continue
                    if k not in ("fold", "call", "raise", "check"):
                        continue
                    if "folded_pre" not in dir():
                        pass
                    # state per hand
                    if s in acted:
                        # re-entry after a raise: not the first response; track only raises
                        pass
                    first = s not in acted
                    acted.add(s)
                    if pub["fillers"][s]:
                        if k == "raise":
                            raised = True
                        if k == "fold":
                            folded_pre.add(s)
                        if k == "raise":
                            put[s] += amt - rb[s]; rb[s] = amt
                        elif k == "call":
                            put[s] += amt; rb[s] += amt
                        continue
                    t = T[names.get(seats[s], seats[s])]
                    if first:
                        t["first_acts"] += 1
                        if not raised:
                            t["open_chances"] += 1
                            if k == "raise":
                                t["opens"] += 1
                        else:
                            t["raise_faced"] += 1
                            if k == "fold":
                                t["fold_to_raise"] += 1
                            elif k == "raise":
                                t["reraise"] += 1
                            elif k == "call":
                                t["call_raise"] += 1
                    if k == "raise":
                        put[s] += amt - rb[s]; rb[s] = amt
                        if put[s] >= sb[s]:
                            t["allins"] += 1
                            if sb[s] <= 15 * bb:
                                t["short_allins"] += 1
                        raised = True
                    elif k == "call":
                        put[s] += amt; rb[s] += amt
                    if k == "fold":
                        folded_pre.add(s)
                    t["pre_actions"] += 1
                else:
                    pass
                for q in sawflop:
                    if not pub["fillers"][q]:
                        T[names.get(seats[q], seats[q])]["flops"] += 1
                for q in range(len(sb)):
                    if sb[q] > 0 and not pub["fillers"][q]:
                        T[names.get(seats[q], seats[q])]["dealt"] += 1
                folded_pre.clear()
    json.dump({k: dict(v) for k, v in T.items()}, sys.stdout)

folded_pre = set()
main()

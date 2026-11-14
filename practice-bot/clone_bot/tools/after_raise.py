import gzip, json, sys
from collections import defaultdict
path = sys.argv[1]; maxt = int(sys.argv[2])
LEAD = {"Pluto", "Team-024", "Team-036", "Team-022", "Team-006", "Team-044"}
R = {g: defaultdict(float) for g in ("LEAD", "US")}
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
            nm = names.get(ent, "?"); who[s] = "LEAD" if nm in LEAD else ("US" if nm == "Deuces" else None)
        for h in pub["hands"]:
            sb = h["stacks_before"]; bb = h["blinds"][1] or 1
            for s, grp in who.items():
                if grp is None or sb[s] <= 0 or not (12 * bb <= sb[s] <= 50 * bb): continue
                bet = defaultdict(int); top = 0; first = None; flop = False; me_fold_pre = False; folded_post = False; faced_reraise = False; street = 0; my_bets_post = 0; my_acts_post = 0
                for e in h["events"]:
                    k = e["kind"]; q = e.get("seat"); amt = e.get("amount", 0)
                    if k == "blind": bet[q] += amt; top = max(top, bet[q]); continue
                    if k == "board":
                        if e["amount"] == 1:
                            street += 1; flop = True if street == 1 else flop; bet = defaultdict(int); top = 0
                        continue
                    if k not in ("fold", "call", "raise", "check"): continue
                    if street == 0:
                        if q == s and first is None:
                            first = k if top <= bb else "other"
                            if first != "raise": break
                        elif q == s and first == "raise" and k == "fold": me_fold_pre = True
                        elif q != s and first == "raise" and k == "raise": faced_reraise = True
                        if k == "raise": bet[q] = amt; top = max(top, amt)
                        elif k == "call": bet[q] += amt
                    else:
                        if q == s:
                            my_acts_post += 1
                            if k == "fold": folded_post = True
                            if k == "raise": my_bets_post += 1
                        if k == "raise": bet[q] = amt; top = max(top, amt)
                        elif k == "call": bet[q] += amt
                if first != "raise": continue
                dp = h["equity_after"][s] - h["equity_before"][s]; won = h["stacks_after"][s] > sb[s]
                r = R[grp]; r["n"] += 1; r["dp"] += dp
                if me_fold_pre: r["fold_to_reraise"] += 1; r["dp_fold_to_reraise"] += dp
                elif not flop: r["won_preflop"] += 1; r["dp_won_preflop"] += dp
                else:
                    r["flop"] += 1; r["dp_flop"] += dp; r["flop_win"] += won
                    if folded_post: r["post_fold"] += 1; r["dp_post_fold"] += dp
                    if my_bets_post: r["flop_bet"] += 1
print("hands where the first decision was a (non all-in) RAISE with 12-50 big blinds; groups: leaders (6 teams) / us")
for g in ("LEAD", "US"):
    r = R[g]; n = r["n"]
    print("\n%s: %d hands, mean points per hand %+.3f" % (g, n, r["dp"] / n))
    print("   everyone folds preflop (we win blinds): %4.1f%% of hands, %+.2f per hand" % (100 * r["won_preflop"] / n, r["dp_won_preflop"] / max(1, r["won_preflop"])))
    print("   we fold to a re-raise:                  %4.1f%% of hands, %+.2f per hand" % (100 * r["fold_to_reraise"] / n, r["dp_fold_to_reraise"] / max(1, r["fold_to_reraise"])))
    print("   see a flop:                              %4.1f%% of hands, %+.2f per hand; we win chips in %.0f%% of them; we bet/raise postflop in %.0f%%; we fold postflop in %.0f%% (%+.2f per hand)" % (
        100 * r["flop"] / n, r["dp_flop"] / max(1, r["flop"]), 100 * r["flop_win"] / max(1, r["flop"]), 100 * r["flop_bet"] / max(1, r["flop"]), 100 * r["post_fold"] / max(1, r["flop"]), r["dp_post_fold"] / max(1, r["post_fold"])))

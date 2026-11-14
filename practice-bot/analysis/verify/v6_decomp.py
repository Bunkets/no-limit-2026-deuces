import gzip, json, sys, os, common
fn = sys.argv[1] if len(sys.argv) > 1 else os.path.join(common.ROOT, "analysis/data/real_engine_500.jsonl.gz")
n = 0; worst = 0.0; tot = 0.0; pts = 0.0; bad_chain = 0; worst_chain = 0.0; first_not_125 = 0; icm_bad = 0.0; nonint = 0
with gzip.open(fn, "rt") as f:
    header = json.loads(next(f)); you = header["you"]
    while True:
        try: t = json.loads(next(f)); p = json.loads(next(f))["you"]
        except StopIteration: break
        seat = p["seat"]; assert t["seats"][seat] == you and (t["iteration"], t["table"]) == (p["iteration"], p["table"])
        H = t["hands"]
        s = H[0]["equity_before"][seat] + sum(h["equity_after"][seat] - h["equity_before"][seat] for h in H)
        fin = H[-1]["equity_after"][seat]
        worst = max(worst, abs(s - fin))
        for a, b in zip(H, H[1:]):
            d = abs(a["equity_after"][seat] - b["equity_before"][seat]); worst_chain = max(worst_chain, d); bad_chain += d > 1e-3
        if abs(H[0]["equity_before"][seat] - 12.5) > 1e-9: first_not_125 += 1
        # independent points: finishing place from bust order (stacks_after), ties by stacks_before
        pay = t["payouts"]; N = len(t["seats"]); bust = {}
        for h in H:
            out = [i for i in range(N) if h["stacks_before"][i] > 0 and h["stacks_after"][i] == 0]
            out.sort(key=lambda i: h["stacks_before"][i])
            for i in out: bust[i] = len(bust)
        alive = [i for i in range(N) if i not in bust]
        if seat in alive: place = 0 if len(alive) == 1 else None
        else: place = N - 1 - bust[seat]
        mypts = (pay[place] if place is not None and place < len(pay) else 0.0) if place is not None else fin
        if place is None: nonint += 1
        icm_bad = max(icm_bad, abs(mypts - fin))
        pts += mypts; tot += fin; n += 1
print(f"tables {n}  max|eq0+sum(delta) - final| = {worst:.2e}  max chain gap after->next before = {worst_chain:.2e} (gaps>1e-3: {bad_chain})")
print(f"first-hand equity_before != 12.5 on {first_not_125} tables; tables not played to one winner: {nonint}")
print(f"mean final equity_after = {tot/n:.4f}; mean points from my own bust-order placing = {pts/n:.4f}; max |final equity - my points| = {icm_bad:.3f}")

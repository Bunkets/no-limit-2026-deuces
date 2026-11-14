"""Analyse one downloaded round (participant hand-history file) with code.

  python3.12 analyze.py FILE.jsonl.gz --round practice1 --bot v6 [--hands 10000] [--sims 200]
                        [--csv hands.csv] [--json report.json] [--seed 1]

Every hand row is tagged with the round and bot version. Table results (points, places,
failures) use ALL scored tables in the file; the per-hand sections use the first whole
tables up to --hands hands (0 = all). The discard section replays each of our discards
offline: same three cards and boards, opponents' holdings sampled from the unseen cards
(weighted towards hands that fit the boards), both rivers dealt, all three keeps scored
on the same samples.

Standard library only, plus ../dbp_discard/dbp.py for hand ranking.
"""
import argparse
import csv
import gzip
import json
import os
import random
import sys
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dbp_discard"))
import dbp  # noqa: E402

DECK = [r + s for r in dbp.RANKS for s in "shdc"]
STREETS = ("preflop", "flop", "turn", "river")


def pairs(path):
    with gzip.open(path, "rt") as g:
        header = json.loads(g.readline())
        while True:
            a = g.readline()
            if not a:
                return
            b = g.readline()
            yield header, json.loads(a), json.loads(b)["you"]


def depth_bucket(x):
    return "<=10bb" if x <= 10 else "<=20bb" if x <= 20 else "<=40bb" if x <= 40 else ">40bb"


def replay(hand, me):
    """Our line in one hand, plus the state at our discard (if any)."""
    bb = hand["blinds"][1] or 1
    stack0 = hand["stacks_before"][me]
    street = 0
    round_bet = defaultdict(int)
    put = defaultdict(int)
    folded = set()
    boards = [[], []]
    raised_pre = False
    pre = None
    last = None
    my_fold_street = None
    shown = False
    disc = None
    n_dealt = sum(1 for s in hand["stacks_before"] if s > 0)
    for i, e in enumerate(hand["events"]):
        k = e["kind"]
        s = e.get("seat")
        amt = e.get("amount", 0)
        if k == "blind":
            round_bet[s] += amt
            put[s] += amt
        elif k == "board":
            b = amt - 1
            if b == 0 and boards[0]:
                street += 1
                round_bet.clear()
            elif b == 0:
                street = 1
                round_bet.clear()
            boards[b] = boards[b] + list(e["cards"])
        elif k == "call":
            round_bet[s] += amt
            put[s] += amt
        elif k == "raise":
            add = amt - round_bet[s]
            round_bet[s] = amt
            put[s] += add
        elif k == "fold":
            folded.add(s)
        elif k == "show":
            shown = True
        elif k == "discard" and s == me:
            disc = {"event_index": i, "boards": (tuple(boards[0]), tuple(boards[1])),
                    "pot": sum(put.values()),
                    "opps": sum(1 for q in range(len(hand["stacks_before"]))
                                if q != me and hand["stacks_before"][q] > 0 and q not in folded)}
        if s == me and k in ("fold", "check", "call", "raise"):
            allin = put[me] >= stack0
            if street == 0 and pre is None:
                if k == "fold":
                    pre = "fold to raise" if raised_pre else "fold unraised"
                elif k == "check":
                    pre = "check big blind"
                elif k == "call":
                    pre = ("call all-in" if allin else "call raise") if raised_pre else "limp"
                else:
                    if raised_pre:
                        pre = "re-shove" if allin else "re-raise"
                    else:
                        pre = "open shove" if allin else "open raise"
            last = (STREETS[street], k + (" all-in" if allin and k != "fold" else ""))
            if k == "fold":
                my_fold_street = STREETS[street]
        if k == "raise" and street == 0 and s != me:
            raised_pre = True
        elif k == "raise" and street == 0 and s == me:
            raised_pre = True
    if pre is None:
        pre = "no decision (all-in blind or walk)"
    if my_fold_street:
        end = "folded " + my_fold_street
    elif shown and me not in folded:
        end = "showdown"
    else:
        end = "won without showdown"
    return {"bb": bb, "depth": stack0 / bb, "pre": pre, "end": end, "last": last,
            "put": put[me], "players": n_dealt, "discard": disc}


def place_of(hands, me):
    n = len(hands[0]["stacks_before"])
    bust = {}
    for i, h in enumerate(hands):
        for s in range(n):
            if s not in bust and h["stacks_before"][s] > 0 and h["stacks_after"][s] == 0:
                bust[s] = (i, h["stacks_before"][s])
    final = hands[-1]["stacks_after"]
    if me not in bust:
        return 1 + sum(1 for s in range(n) if final[s] > final[me])
    mine = bust[me]
    return 1 + sum(1 for s in range(n) if s != me and (s not in bust or bust[s] > mine))


def opp_weight(cards, b1, b2):
    """Plausibility of an opponent holding at the turn: the best keep's summed win chance."""
    return max(dbp.keep_scores(cards, b1, b2))


def simulate_discard(cards, b1, b2, n_opp, sims, rng):
    """Pot share of each keep (index = discarded card), on the same samples.
    Returns (mean share per discard index over all samples, over first half, over second half)."""
    dead = set(cards) | set(b1) | set(b2)
    rest = [c for c in DECK if c not in dead]
    tot = [[0.0] * 3, [0.0] * 3]
    cnt = [0, 0]
    n_opp = max(1, min(n_opp, 4))
    keeps = [tuple(c for i, c in enumerate(cards) if i != d) for d in range(3)]
    done = 0
    tries = 0
    while done < sims and tries < sims * 40:
        tries += 1
        draw = rng.sample(rest, 3 * n_opp + 2)
        ok = True
        okeep = []
        for o in range(n_opp):
            oc = tuple(draw[3 * o:3 * o + 3])
            sc = dbp.keep_scores(oc, b1, b2)
            w = max(sc)
            # A player still in after two streets of betting rarely holds nothing: keep a
            # hand with probability rising with how well it fits the boards.
            if rng.random() > min(1.0, 0.15 + w * 0.85):
                ok = False
                break
            d = sc.index(w)
            i, j, _ = dbp.KEEPS[d]
            okeep.append((oc[i], oc[j]))
        if not ok:
            continue
        r1, r2 = draw[-2], draw[-1]
        half = done & 1
        cnt[half] += 1
        done += 1
        for b, r in ((b1, r1), (b2, r2)):
            full = tuple(b) + (r,)
            best = max(dbp.rank(k + full) for k in okeep)
            nbest = sum(1 for k in okeep if dbp.rank(k + full) == best)
            for d in range(3):
                x = dbp.rank(keeps[d] + full)
                if x > best:
                    tot[half][d] += 0.5
                elif x == best:
                    tot[half][d] += 0.5 / (nbest + 1)
    a = [t / max(1, cnt[0]) for t in tot[0]]
    b = [t / max(1, cnt[1]) for t in tot[1]]
    both = [(tot[0][d] + tot[1][d]) / max(1, cnt[0] + cnt[1]) for d in range(3)]
    return both, a, b


def mean_se(xs):
    n = len(xs)
    if n == 0:
        return 0.0, 0.0
    m = sum(xs) / n
    if n < 2:
        return m, 0.0
    return m, (sum((x - m) ** 2 for x in xs) / (n - 1) / n) ** 0.5


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--round", required=True)
    ap.add_argument("--bot", required=True)
    ap.add_argument("--hands", type=int, default=10000)
    ap.add_argument("--tables", type=int, default=0, help="read only the first N tables (0 = all)")
    ap.add_argument("--sims", type=int, default=200)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--csv")
    ap.add_argument("--json")
    a = ap.parse_args()
    rng = random.Random(a.seed)

    t_points, t_places, t_auto, t_dec = [], defaultdict(int), 0, 0
    n_tables = n_filler = 0
    hand_rows = []
    by_end = defaultdict(lambda: [0, 0.0, 0.0])
    by_level = defaultdict(lambda: [0, 0.0, 0.0])
    by_line = defaultdict(lambda: [0, 0.0, 0.0])
    discards = []
    sample_hands = sample_tables = 0
    writer = None
    fcsv = None
    if a.csv:
        fcsv = open(a.csv, "w", newline="")
        writer = csv.writer(fcsv)
        writer.writerow(["round", "bot", "iteration", "table", "hand", "big_blind", "players", "stack_bb",
                         "preflop_line", "ended", "last_street", "last_action", "chips_put_in",
                         "chip_change", "points_change", "automatic"])

    seen_tables = 0
    for header, pub, you in pairs(a.file):
        if a.tables and seen_tables >= a.tables:
            break
        seen_tables += 1
        me = you["seat"]
        hands = pub["hands"]
        if not hands:
            continue
        if pub["fillers"][me]:
            n_filler += 1
            continue
        n_tables += 1
        t_points.append(hands[-1]["equity_after"][me])
        t_places[place_of(hands, me)] += 1
        auto = {(h, i) for h, i in you.get("automatic", [])}
        t_auto += len(auto)
        if a.hands and sample_hands >= a.hands:
            continue
        sample_tables += 1
        priv = defaultdict(dict)
        for pe in you.get("private_events", []):
            priv[pe["hand"]][pe["kind"]] = pe["cards"]
        for idx, h in enumerate(hands):
            if h["stacks_before"][me] <= 0:
                continue
            sample_hands += 1
            r = replay(h, me)
            dc = h["stacks_after"][me] - h["stacks_before"][me]
            dp = h["equity_after"][me] - h["equity_before"][me]
            n_auto = sum(1 for (hn, _i) in auto if hn == h["hand"])
            for key, table in ((r["end"], by_end), (r["bb"], by_level),
                               ((r["pre"], depth_bucket(r["depth"]), r["end"]), by_line)):
                row = table[key]
                row[0] += 1
                row[1] += dc / r["bb"]
                row[2] += dp
            if writer:
                writer.writerow([a.round, a.bot, pub["iteration"], pub["table"], h["hand"], r["bb"], r["players"],
                                 round(r["depth"], 1), r["pre"], r["end"], r["last"][0] if r["last"] else "",
                                 r["last"][1] if r["last"] else "", r["put"], dc, round(dp, 4), n_auto])
            d = r["discard"]
            if d and "discarded" in priv[h["hand"]] and len(you["cards"][idx]) == 3:
                cards = tuple(you["cards"][idx])
                gone = priv[h["hand"]]["discarded"][0]
                if gone in cards and len(d["boards"][0]) == 4 and len(d["boards"][1]) == 4:
                    discards.append((cards, d["boards"], d["opps"], cards.index(gone), d["pot"], r["bb"]))

    # ---- discard replay
    dres = []
    for cards, (b1, b2), opps, chosen, pot, bb in discards:
        both, ha, hb = simulate_discard(cards, b1, b2, opps, a.sims, rng)
        best_a = max(range(3), key=lambda i: ha[i])           # pick on half A, score on half B
        table_pick = dbp.choose_discard(cards, b1, b2)
        lowest = min(range(3), key=lambda i: dbp.RV[cards[i][0]])
        dres.append({"chosen": both[chosen], "sim_best_gain": hb[best_a] - hb[chosen],
                     "agree": int(max(range(3), key=lambda i: both[i]) == chosen),
                     "table_gain": both[table_pick] - both[chosen], "table_same": int(table_pick == chosen),
                     "lowest_gain": both[lowest] - both[chosen], "pot_bb": pot / bb})

    out = []
    P = out.append
    n = len(t_points)
    m, se = mean_se(t_points)
    P("ROUND %s   BOT %s   file %s" % (a.round, a.bot, os.path.basename(a.file)))
    P("")
    P("1. Placement (all %d scored tables; %d filler tables left out)" % (n, n_filler))
    P("   points per table: %.2f +- %.2f (standard error); par is 12.5" % (m, se))
    P("   finish places 1-8 (%% of tables): %s" % "  ".join(
        "%d:%.1f%%" % (p, 100.0 * t_places[p] / max(1, n)) for p in range(1, 9)))
    P("   failed decisions played for us (timeouts, errors, illegal): %d" % t_auto)
    P("")
    P("Sections 2-5 use the first %d whole tables = %d hands we were dealt into." % (sample_tables, sample_hands))
    P("")
    P("2. Result by where the hand ended for us (big blinds and tournament points, totals)")
    P("   %-24s %7s %10s %9s %10s" % ("ended", "hands", "bb total", "bb/hand", "points"))
    for k, v in sorted(by_end.items(), key=lambda kv: kv[1][2]):
        P("   %-24s %7d %10.0f %9.2f %10.1f" % (k, v[0], v[1], v[1] / v[0], v[2]))
    P("")
    P("3. Result by blind level")
    P("   %-10s %7s %10s %9s %10s" % ("big blind", "hands", "bb total", "bb/hand", "points"))
    for k, v in sorted(by_level.items()):
        P("   %-10s %7d %10.0f %9.2f %10.1f" % (k, v[0], v[1], v[1] / v[0], v[2]))
    P("")
    P("4. Largest recurring losing lines (preflop line, stack, how it ended; by total points lost, 30+ hands)")
    P("   %-58s %6s %9s %9s %10s" % ("line", "hands", "bb/hand", "pts/hand", "points"))
    rows = [(k, v) for k, v in by_line.items() if v[0] >= 30]
    for k, v in sorted(rows, key=lambda kv: kv[1][2])[:10]:
        P("   %-58s %6d %9.2f %9.3f %10.1f" % (" | ".join(k), v[0], v[1] / v[0], v[2] / v[0], v[2]))
    P("   Largest winning lines, for scale:")
    for k, v in sorted(rows, key=lambda kv: -kv[1][2])[:5]:
        P("   %-58s %6d %9.2f %9.3f %10.1f" % (" | ".join(k), v[0], v[1] / v[0], v[2] / v[0], v[2]))
    P("")
    P("5. Discards: %d of our discards replayed, %d samples each" % (len(dres), a.sims))
    if dres:
        nd = len(dres)
        g, gse = mean_se([d["sim_best_gain"] for d in dres])
        t, tse = mean_se([d["table_gain"] for d in dres])
        lo, lose = mean_se([d["lowest_gain"] for d in dres])
        ch, _ = mean_se([d["chosen"] for d in dres])
        potw = sum(d["sim_best_gain"] * d["pot_bb"] for d in dres)
        P("   our chosen discard: average pot share %.3f; it is the simulation's best of the three in %.0f%% of hands"
          % (ch, 100.0 * sum(d["agree"] for d in dres) / nd))
        P("   simulation-best keep minus ours (picked on half the samples, scored on the other half): %+.4f +- %.4f pot share"
          % (g, gse))
        P("      = %.1f big blinds over these %d discards (pot-weighted), %.3f bb per hand dealt"
          % (potw, nd, potw / max(1, sample_hands)))
        P("   table method (dbp.py) minus ours: %+.4f +- %.4f; it picks the same card in %.0f%% of hands"
          % (t, tse, 100.0 * sum(d["table_same"] for d in dres) / nd))
        P("   engine default (lowest card) minus ours: %+.4f +- %.4f" % (lo, lose))
    text = "\n".join(out)
    print(text)
    if fcsv:
        fcsv.close()
    if a.json:
        with open(a.json, "w") as f:
            json.dump({"round": a.round, "bot": a.bot, "tables": n, "points": m, "se": se,
                       "places": {str(k): v for k, v in sorted(t_places.items())}, "automatic": t_auto,
                       "sample_hands": sample_hands,
                       "by_end": {k: v for k, v in by_end.items()},
                       "by_level": {str(k): v for k, v in by_level.items()},
                       "by_line": {" | ".join(k): v for k, v in by_line.items()},
                       "discards": dres}, f)


if __name__ == "__main__":
    main()

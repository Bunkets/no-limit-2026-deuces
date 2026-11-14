#!/usr/bin/env python3
"""Hand-history analyser for No Limit 2026 participant downloads.

    python3 analyse.py path/to/hands.jsonl.gz            # text report
    python3 analyse.py hands.jsonl.gz --json out.json    # also save the numbers
    python3 analyse.py hands.jsonl.gz --min-hands 50     # lower the sample filter

Standard library only. Streams the file one table at a time, so a full round
(hundreds of thousands of hands) does not need to fit in memory.

What it reports
  * Us: points per table, finishing places, failed decisions, how we bust.
  * Every named opponent: how often they enter pots, raise, fold to raises
    and all-ins, and what they do after the flop, plus their points at the
    tables we shared.
  * The field: the spread of each of those rates, and a count of bot types.

It only understands the betting events common to every variant (blind, ante,
check, call, fold, raise, board, show). Any other event kind is counted and
listed, never an error. Variant-specific statistics get added on the night.

Format reference: the starter kit's hand-history/README.md.
"""
import argparse
import gzip
import json
import sys
import time
from collections import Counter, defaultdict

BETTING = ("check", "call", "fold", "raise")

RATES = [  # (label, numerator, denominator, meaning)
    ("enter", "vpip", "hands", "hands where they put chips in before the flop by choice"),
    ("raise", "pfr", "hands", "hands where they raised before the flop"),
    ("limp", "limp", "hands", "hands where their first move was just calling the blind"),
    ("fold>raise", "fold_raise_pre", "face_raise_pre", "folds when facing a raise before the flop"),
    ("allin", "allin_pre", "hands", "hands where they were all-in before the flop"),
    ("fold>allin", "fold_allin", "face_allin", "folds when facing an all-in"),
    ("bet", "post_bet", "post_open", "bets when nobody has bet, after the flop"),
    ("fold>bet", "post_fold", "post_face", "folds when facing a bet, after the flop"),
    ("showdown", "showdowns", "saw_flop", "hands reaching showdown, of those that saw a flop"),
]


def read_history(path):
    """Yields ("header", header) once, then ("table", public, private) pairs."""
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as src:
        first = src.readline()
        if not first:
            raise ValueError("empty file")
        yield "header", json.loads(first), None
        for line in src:
            if not line.strip():
                continue
            public = json.loads(line)
            private_line = src.readline()
            if not private_line:
                raise ValueError("file ends after a table without its private line")
            yield "table", public, json.loads(private_line)["you"]


def replay_hand(hand, teams, stats, sink, other_kinds, me):
    """Walks one hand's events and updates per-team counters.
    Returns facts about our own seat in this hand."""
    before = hand["stacks_before"]
    n = len(before)
    remaining = list(before)
    bets = [0] * n
    current = 0
    raises = 0
    last_raise_allin = False
    street = 0                      # 0 = before the first board card
    folded = set()
    entered = set()
    raised_pre = set()
    acted_pre = set()
    allin_pre = set()
    shown = set()
    mine = {"voluntary": False, "allin_street": None, "allin_kind": None}

    def T(seat):
        team = teams[seat]
        return stats[team] if team is not None else sink

    for seat in range(n):
        if before[seat] > 0:
            T(seat)["hands"] += 1

    for ev in hand["events"]:
        kind = ev.get("kind")
        seat = ev.get("seat")
        amount = ev.get("amount") or 0
        if kind == "ante" and seat is not None:
            remaining[seat] -= amount
        elif kind == "blind" and seat is not None:
            remaining[seat] -= amount
            bets[seat] += amount
            if bets[seat] > current:
                current = bets[seat]
        elif kind == "board":
            street += 1
            if street == 1:
                for s in range(n):
                    if before[s] > 0 and s not in folded:
                        T(s)["saw_flop"] += 1
            bets = [0] * n
            current = 0
            raises = 0
            last_raise_allin = False
        elif kind in BETTING and seat is not None:
            t = T(seat)
            facing = current > bets[seat]
            if last_raise_allin and facing:
                t["face_allin"] += 1
                if kind == "fold":
                    t["fold_allin"] += 1
            if street == 0:
                first_action = seat not in acted_pre
                acted_pre.add(seat)
                if raises >= 1 and facing:
                    t["face_raise_pre"] += 1
                    if kind == "fold":
                        t["fold_raise_pre"] += 1
                if kind in ("call", "raise") and seat not in entered:
                    entered.add(seat)
                    t["vpip"] += 1
                    if kind == "call" and raises == 0 and first_action:
                        t["limp"] += 1
                if kind == "raise" and seat not in raised_pre:
                    raised_pre.add(seat)
                    t["pfr"] += 1
            elif facing:
                t["post_face"] += 1
                if kind == "fold":
                    t["post_fold"] += 1
            else:
                t["post_open"] += 1
                if kind == "raise":
                    t["post_bet"] += 1

            if kind == "fold":
                folded.add(seat)
            elif kind == "call":
                remaining[seat] -= amount
                bets[seat] += amount
            elif kind == "raise":
                remaining[seat] -= amount - bets[seat]
                bets[seat] = amount
                current = amount
                raises += 1
                last_raise_allin = remaining[seat] <= 0
            if kind in ("call", "raise"):
                if seat == me:
                    mine["voluntary"] = True
                if remaining[seat] <= 0:
                    if street == 0 and seat not in allin_pre:
                        allin_pre.add(seat)
                        t["allin_pre"] += 1
                    if seat == me and mine["allin_street"] is None:
                        mine["allin_street"] = street
                        mine["allin_kind"] = kind
        elif kind == "show" and seat is not None:
            if seat not in shown:
                shown.add(seat)
                T(seat)["showdowns"] += 1
        elif isinstance(kind, str) and kind.startswith("prize_") and seat is not None:
            T(seat)["prize:" + kind[6:]] += 1      # a side-prize award to this seat
        elif kind not in ("win", "stack"):
            other_kinds[kind] += 1
    return mine


def pct(num, den):
    return 100.0 * num / den if den else None


def fmt(x, width=6):
    return (f"{x:{width}.1f}" if x is not None else " " * (width - 1) + "-")


def quantile(sorted_xs, q):
    if not sorted_xs:
        return None
    i = q * (len(sorted_xs) - 1)
    lo = int(i)
    hi = min(lo + 1, len(sorted_xs) - 1)
    return sorted_xs[lo] + (sorted_xs[hi] - sorted_xs[lo]) * (i - lo)


def classify(r):
    """One rough label per bot from its rates (percentages, may be None)."""
    enter, raise_, allin = r.get("enter"), r.get("raise"), r.get("allin")
    fold_bet, fold_raise = r.get("fold>bet"), r.get("fold>raise")
    if enter is not None and enter < 3:
        return "inactive (checks or folds almost always; possibly broken)"
    if allin is not None and allin > 15:
        return "shover (all-in before the flop on over 15% of hands)"
    if raise_ is not None and raise_ > 40:
        return "maniac (raises over 40% of hands)"
    if fold_bet is not None and fold_bet < 20 and enter is not None and enter > 30:
        return "calling station (rarely folds to a bet)"
    if enter is not None and enter < 15:
        return "tight (enters under 15% of pots)"
    if fold_raise is not None and fold_raise > 85:
        return "over-folder (folds to over 85% of raises)"
    return "regular"


def main():
    ap = argparse.ArgumentParser(description="Analyse a No Limit 2026 hand-history download.")
    ap.add_argument("path")
    ap.add_argument("--json", help="also write the numbers to this file")
    ap.add_argument("--min-hands", type=int, default=300,
                    help="ignore opponents seen for fewer hands than this (default 300)")
    ap.add_argument("--top", type=int, default=12, help="opponents to list (default 12)")
    args = ap.parse_args()

    t0 = time.time()
    stats = defaultdict(Counter)
    sink = Counter()                  # filler seats: counted nowhere
    other_kinds = Counter()
    names = {}
    you = None
    ours = Counter()
    places = Counter()
    busts = Counter()
    bust_hands = []
    points = []
    hands_total = 0
    variants = Counter()
    payouts_seen = Counter()

    for kind, public, own in read_history(args.path):
        if kind == "header":
            you = public["you"]
            names = {e["entry_id"]: e["team_name"] for e in public["entries"]}
            continue
        seats = public["seats"]
        fillers = public.get("fillers") or [False] * len(seats)
        teams = [None if fillers[i] else seats[i] for i in range(len(seats))]
        me = own["seat"]
        scored = not fillers[me]
        hands = public["hands"]
        variants[public.get("variant", "unknown")] += 1
        payouts_seen[tuple(public.get("payouts", ()))] += 1
        hands_total += len(hands)
        ours["tables"] += 1
        ours["failed_decisions"] += len(own.get("automatic", ()))
        if own.get("automatic"):
            ours["tables_with_failures"] += 1
        if not hands:
            continue

        bust_at = None
        for hand in hands:
            mine = replay_hand(hand, teams, stats, sink, other_kinds, me)
            if bust_at is None and hand["stacks_before"][me] > 0 and hand["stacks_after"][me] <= 0:
                bust_at = hand
                if mine["allin_street"] == 0:
                    cause = ("shoved before the flop and lost" if mine["allin_kind"] == "raise"
                             else "called an all-in before the flop and lost")
                elif mine["allin_street"] is not None or mine["voluntary"]:
                    cause = "lost the stack after the flop"
                else:
                    cause = "blinded out (forced bets only)"
                if scored:
                    busts[cause] += 1

        last = hands[-1]
        final = last["stacks_after"]
        equity = last.get("equity_after")
        for seat, team in enumerate(teams):
            if team is None:
                continue
            stats[team]["tables"] += 1
            if equity:
                stats[team]["points"] += equity[seat]
            if final[seat] > 0 and sum(1 for x in final if x > 0) == 1:
                stats[team]["wins"] += 1
        if not scored:
            ours["filler_tables"] += 1
            continue
        if equity:
            points.append(equity[me])
        if bust_at is not None:
            places[1 + sum(1 for x in bust_at["stacks_after"] if x > 0)] += 1
            bust_hands.append(bust_at["hand"])
        else:
            places[1 + sum(1 for x in final if x > final[me])] += 1
            ours["survived_to_end"] += 1

    # ------------------------------------------------------------ report
    out = []
    P = out.append
    my_name = names.get(you, "us")
    n_tables = ours["tables"]
    P(f"Hand-history report for {my_name}")
    P(f"  {n_tables:,} tables, {hands_total:,} hands, read in {time.time() - t0:.1f}s")
    P("  variant: " + ", ".join(f"{v} ({c})" for v, c in variants.most_common()))
    P("  payouts: " + "; ".join(f"{list(p)} on {c} tables" for p, c in payouts_seen.most_common(3)))
    if ours["filler_tables"]:
        P(f"  {ours['filler_tables']} tables where we were a non-scoring filler are excluded below")

    P("\nOUR RESULTS")
    if points:
        mean = sum(points) / len(points)
        var = sum((x - mean) ** 2 for x in points) / max(1, len(points) - 1)
        par = sum(max(payouts_seen, key=payouts_seen.get, default=())) / 8 if payouts_seen else 0
        P(f"  points per table: {mean:.2f} (+/- {2 * (var / len(points)) ** 0.5:.2f}); par is {par:.1f}")
    P(f"  failed decisions: {ours['failed_decisions']} "
      f"(on {ours['tables_with_failures']} tables)")
    scored_tables = sum(places.values())
    if scored_tables:
        P("  finishing place: " + "  ".join(
            f"{p}:{100 * places[p] / scored_tables:.0f}%" for p in sorted(places)))
        P(f"  survived to the end of the table: {100 * ours['survived_to_end'] / scored_tables:.0f}%")
    if bust_hands:
        bust_hands.sort()
        P(f"  bust hand: median {bust_hands[len(bust_hands) // 2]}, "
          f"earliest {bust_hands[0]}, latest {bust_hands[-1]}")
        total = sum(busts.values())
        for cause, c in busts.most_common():
            P(f"    {100 * c / total:4.0f}%  {cause}")

    rows = {}
    for team, s in stats.items():
        r = {label: pct(s[num], s[den]) for label, num, den, _ in RATES}
        r["hands"] = s["hands"]
        r["tables"] = s["tables"]
        r["points"] = s["points"] / s["tables"] if s["tables"] else None
        r["wins"] = pct(s["wins"], s["tables"])
        r["type"] = classify(r)
        rows[team] = r

    labels = [label for label, *_ in RATES]
    header = f"  {'team':24s} {'tables':>6s} {'points':>6s} {'won%':>6s} " + " ".join(
        f"{lb:>10s}" for lb in labels)

    def line(team):
        r = rows[team]
        return (f"  {names.get(team, team)[:24]:24s} {r['tables']:6d} {fmt(r['points'])} "
                f"{fmt(r['wins'])} " + " ".join(fmt(r[lb], 10) for lb in labels))

    P("\nOUR OWN RATES (percent)")
    P(header)
    if you in rows:
        P(line(you))
        P(f"  type by the same rules used for opponents: {rows[you]['type']}")

    field = [t for t in rows if t != you and rows[t]["hands"] >= args.min_hands]
    skipped = len([t for t in rows if t != you]) - len(field)
    P(f"\nTHE FIELD: {len(field)} opponents with at least {args.min_hands} hands"
      + (f" ({skipped} with fewer are left out)" if skipped else ""))
    if field:
        P(f"  {'rate':12s} {'low 20%':>8s} {'middle':>8s} {'high 20%':>8s}   meaning")
        for label, _n, _d, meaning in RATES:
            xs = sorted(rows[t][label] for t in field if rows[t][label] is not None)
            P(f"  {label:12s} {fmt(quantile(xs, 0.2), 8)} {fmt(quantile(xs, 0.5), 8)} "
              f"{fmt(quantile(xs, 0.8), 8)}   {meaning}")
        types = Counter(rows[t]["type"] for t in field)
        P("\n  bot types:")
        for name, c in types.most_common():
            P(f"    {c:4d} ({100 * c / len(field):3.0f}%)  {name}")
        ranked = sorted(field, key=lambda t: -(rows[t]["points"] or 0))
        P(f"\n  strongest {min(args.top, len(ranked))} at our tables (percent rates)")
        P(header)
        for t in ranked[:args.top]:
            P(line(t))
        if len(ranked) > args.top:
            P(f"\n  weakest {min(5, len(ranked) - args.top)}")
            for t in ranked[-min(5, len(ranked) - args.top):]:
                P(line(t))

    prize_kinds = sorted({k for s in stats.values() for k in s if k.startswith("prize:")})
    if prize_kinds:
        P("\nSIDE-PRIZE AWARDS (events recorded in the history, per table played)")
        for pk in prize_kinds:
            per = {t: s[pk] / s["tables"] for t, s in stats.items() if s["tables"] and s[pk]}
            mine_rate = stats[you][pk] / stats[you]["tables"] if stats[you]["tables"] else 0
            leaders = sorted(per, key=per.get, reverse=True)[:5]
            P(f"  {pk[6:]}: us {mine_rate:.2f} per table; leaders: " + ", ".join(
                f"{names.get(t, t)[:20]} {per[t]:.2f}" for t in leaders))

    if other_kinds:
        P("\nEVENT KINDS NOT ANALYSED (variant-specific or informational)")
        P("  " + ", ".join(f"{k} x{c:,}" for k, c in other_kinds.most_common()))

    print("\n".join(out))
    if args.json:
        with open(args.json, "w") as f:
            json.dump({
                "you": you, "tables": n_tables, "hands": hands_total,
                "our_points": points and sum(points) / len(points),
                "failed_decisions": ours["failed_decisions"],
                "places": dict(places), "busts": dict(busts),
                "teams": {names.get(t, t): r for t, r in rows.items()},
                "other_event_kinds": dict(other_kinds),
            }, f, indent=1)
        print(f"\nnumbers saved to {args.json}")


if __name__ == "__main__":
    sys.exit(main())

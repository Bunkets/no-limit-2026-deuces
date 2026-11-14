#!/usr/bin/env python3
"""Field model and leak reports from No Limit 2026 hand histories.

    python3 field_model.py HISTORY [HISTORY ...] --out field.json
    python3 field_model.py HISTORY --bot-dir ../bot --report leaks,styles

One streaming pass over one or more participant downloads. Standard library
only. It produces

  field.json   measured population behaviour for the bot (schema: FIELD_MODEL.md)
  field        text summary of that file
  leaks        our per-hand tournament-points change, split by stage, stack,
               players left and what we did
  traits       each opponent team's points at our tables against its rates
  styles       our points per bot style (needs --bot-dir, the folder of agent.py)

Reuses the reader and the per-team counters of analyse.py (same folder).
"""
import argparse
import gzip  # noqa: F401  (analyse.read_history uses it; kept for clarity)
import itertools
import json
import math
import os
import sys
import time
import types
import zlib
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analyse  # noqa: E402

SCHEMA_VERSION = 1
STACK_EDGES = (5, 8, 12, 20)             # big blinds
OPEN_EDGES = (2.2, 3, 4.5)               # raise total in big blinds
POT_EDGES = (0.4, 0.75, 1.2)             # bet as a share of the pot before it
LEAK_STACK_EDGES = (5, 8, 12, 20, 40)
STREETS = {1: "flop", 2: "turn", 3: "river"}
TRAITS = ("enter", "raise", "fold>raise", "allin", "bet", "fold>bet")
TABLE_ID_CANDIDATES = (
    "seat",                      # style chosen from our seat number (bot v7 onward)
    "local-{iteration}", "{iteration}", "{table}", "{iteration}:{table}",
    "{iteration}-{table}", "{iteration}_{table}", "{iteration}/{table}",
    "{tournament_id}:{iteration}:{table}", "{tournament_id}-{iteration}-{table}",
    "{tournament_id}/{iteration}/{table}", "{tournament_id}:{table}",
)
RANKS = "23456789TJQKA"


def bucket(x, edges):
    for e in edges:
        if x <= e + 1e-9:
            return f"<={e:g}"
    return f">{edges[-1]:g}"


def bucket_labels(edges):
    return [f"<={e:g}" for e in edges] + [f">{edges[-1]:g}"]


# ------------------------------------------------------------ hand strength
def class_key(cards):
    """Same naming as equity_gen.class_key (copied: that module needs eval7)."""
    order = sorted(cards, key=lambda c: -RANKS.index(c[0]))
    ranks = [c[0] for c in order]
    best = None
    for perm in itertools.permutations(order):
        if [c[0] for c in perm] != ranks:
            continue
        seen = {}
        pattern = tuple(seen.setdefault(c[1], len(seen)) for c in perm)
        if best is None or pattern < best:
            best = pattern
    return "".join(ranks) + "/" + "".join("abcd"[i] for i in best)


class Strength:
    """Percentile ("share of starting hands that are better", 0 = best) and win
    rate against one random hand, from the bot's equity tables. The ranking is
    the bot's own: classes ordered by win rate against 3 random opponents."""

    def __init__(self, equity_dir):
        self.tables = {}
        self.files = {}
        self.cache = {}
        for hole in (2, 3):
            path = os.path.join(equity_dir, f"equity{hole}.json") if equity_dir else None
            if not path or not os.path.isfile(path):
                continue
            with open(path) as f:
                data = json.load(f)
            classes = data["classes"]
            opps = sorted(int(k) for k in next(iter(classes.values()))["equity"])
            ref = str(3 if 3 in opps else opps[0])
            one = str(1 if 1 in opps else opps[0])
            total = float(sum(v["weight"] for v in classes.values()))
            info, seen = {}, 0
            for key, v in sorted(classes.items(), key=lambda kv: -kv[1]["equity"][ref]):
                info[key] = (seen / total, v["equity"][one])
                seen += v["weight"]
            self.tables[hole] = info
            self.files[str(hole)] = os.path.abspath(path)

    def look(self, cards):
        """(percentile, win rate vs one random hand) or None when not rankable."""
        key = tuple(sorted(cards))
        hit = self.cache.get(key)
        if hit is None:
            table = self.tables.get(len(key))
            hit = table.get(class_key(key), False) if table else False
            self.cache[key] = hit
        return hit or None

    def best_two_of_three_baseline(self):
        """Percentiles (two-card table) of the best two of three random cards:
        what a 'kept two of three' sample looks like with no selection at all."""
        if 2 not in self.tables:
            return None
        deck = [r + s for r in RANKS for s in "shdc"]
        xs = []
        for combo in itertools.combinations(deck, 3):
            xs.append(min(self.look(pair)[0] for pair in itertools.combinations(combo, 2)))
        return summary(xs)


def summary(xs):
    if not xs:
        return {"n": 0, "mean": None, "median": None, "q25": None, "q75": None}
    s = sorted(xs)
    return {"n": len(s), "mean": round(sum(s) / len(s), 4),
            "median": round(analyse.quantile(s, 0.5), 4),
            "q25": round(analyse.quantile(s, 0.25), 4),
            "q75": round(analyse.quantile(s, 0.75), 4)}


def rate(pair):
    num, den = pair
    return {"p": round(num / den, 4) if den else None, "num": num, "den": den}


def rates(table, labels=None):
    keys = labels if labels is not None else sorted(table)
    return {k: rate(table.get(k, (0, 0))) for k in keys}


# ----------------------------------------------------------------- collector
class Side:
    """Counters for one population (the field, or us)."""

    def __init__(self):
        z = lambda: [0, 0]                                   # noqa: E731
        self.shove = defaultdict(z)          # stack bucket -> [folds, clean responses]
        self.shove_after = [0, 0]            # responses after someone already called
        self.open = defaultdict(z)           # raise-size bucket -> [folds, clean responses]
        self.open_after = [0, 0]
        self.vs_us_shove = [0, 0]            # field side only: responses to OUR shoves
        self.vs_us_open = [0, 0]
        self.post = defaultdict(z)           # (street, pot bucket) -> [folds, clean responses]
        self.post_after = defaultdict(z)     # street -> [folds, responses after a call/raise]
        self.call_pct = defaultdict(list)    # stack bucket -> percentiles of calling hands
        self.shove_pct = defaultdict(list)   # stack bucket -> percentiles, first-in shoves
        self.reshove_pct = []                # other preflop all-in raises
        self.shown_sizes = Counter()
        self.unranked = 0
        self.shover_res = [0, 0.0, 0.0]      # n, wins (ties half), sum of table win rate
        self.caller_res = [0, 0.0, 0.0]


class Collector:
    def __init__(self, strength):
        self.strength = strength
        self.field = Side()
        self.us = Side()
        self.by_team = defaultdict(lambda: defaultdict(lambda: [0, 0]))
        self.all_fold = defaultdict(lambda: [0, 0])      # opponents behind -> [all folded, shoves]
        self.all_fold_us = defaultdict(lambda: [0, 0])
        self.our_shoves = Counter()

    # -- one hand ---------------------------------------------------------
    def hand(self, hand, me, is_field, team_of, my_cards):
        """Replays one hand. Returns facts about our seat for the leak report."""
        before = hand["stacks_before"]
        n = len(before)
        bb = hand["blinds"][1] or 1
        remaining = list(before)
        bets = [0] * n
        current = 0
        pot = 0
        street = 0
        raises = 0
        voluntary = 0
        folded = set()
        first = None             # the first-in raise, if the first voluntary action was a raise
        bet = None               # the opening bet of the current postflop street
        allin_raiser = None      # seat of the last raise if it was all-in
        shovers, callers, shows = {}, {}, {}
        boards_after_my_allin = 0
        mine = {"posted": False, "first": None, "allin": None, "allin_kind": None,
                "folded_pre": False, "saw_flop": False, "acted": False,
                "open": None, "showed": False}

        for ev in hand["events"]:
            kind = ev.get("kind")
            seat = ev.get("seat")
            amount = ev.get("amount") or 0
            if kind == "ante" and seat is not None:
                remaining[seat] -= amount
                pot += amount
            elif kind == "blind" and seat is not None:
                remaining[seat] -= amount
                bets[seat] += amount
                pot += amount
                if bets[seat] > current:
                    current = bets[seat]
                if seat == me:
                    mine["posted"] = True
            elif kind == "board":
                street += 1
                if street == 1 and before[me] > 0 and me not in folded:
                    mine["saw_flop"] = True
                if mine["allin"] is not None:
                    boards_after_my_allin += 1
                bets = [0] * n
                current = 0
                raises = 0
                bet = None
                allin_raiser = None
            elif kind in analyse.BETTING and seat is not None:
                facing = current > bets[seat]
                side = self.field if is_field[seat] else (self.us if seat == me else None)
                if street == 0:
                    if first is not None and facing and seat != first["seat"] \
                            and seat not in first["seen"]:
                        first["seen"].add(seat)
                        folds = 1 if kind == "fold" else 0
                        if side is not None:
                            what = "shove" if first["allin"] else "open"
                            if first["clean"]:
                                cell = getattr(side, what)[first["bucket"]]
                                if is_field[seat]:
                                    t = self.by_team[team_of[seat]]["fold_to_" + what]
                                    t[0] += folds
                                    t[1] += 1
                                    if first["seat"] == me:
                                        v = getattr(side, "vs_us_" + what)
                                        v[0] += folds
                                        v[1] += 1
                            else:
                                cell = getattr(side, what + "_after")
                            cell[0] += folds
                            cell[1] += 1
                        if not folds:
                            first["clean"] = False
                            first["all_folded"] = False
                    if kind == "raise":
                        allin = remaining[seat] - (amount - bets[seat]) <= 0
                        if first is None and voluntary == 0:
                            behind = sum(1 for s in range(n) if s != seat and before[s] > 0
                                         and s not in folded and remaining[s] > 0)
                            first = {"seat": seat, "allin": allin, "clean": True,
                                     "seen": set(), "behind": behind, "all_folded": True,
                                     "bucket": bucket(before[seat] / bb, STACK_EDGES) if allin
                                     else bucket(amount / bb, OPEN_EDGES)}
                        if allin and seat not in shovers:
                            shovers[seat] = (first is not None and first["seat"] == seat
                                             and not first["seen"],
                                             bucket(before[seat] / bb, STACK_EDGES))
                        if seat == me and raises == 0 and mine["first"] is None:
                            mine["open"] = (remaining[seat] / bb, allin)
                    elif kind == "call" and allin_raiser is not None and facing \
                            and seat not in callers:
                        eff = min(before[seat], before[allin_raiser]) / bb
                        callers[seat] = bucket(eff, STACK_EDGES)
                    if kind in ("call", "raise"):
                        if seat == me and mine["first"] is None:
                            mine["first"] = ("call" if kind == "call" else
                                             "raise_first_in" if raises == 0 else "reraise")
                        voluntary += 1
                else:
                    if bet is not None and facing and seat != bet["seat"] \
                            and seat not in bet["seen"]:
                        bet["seen"].add(seat)
                        folds = 1 if kind == "fold" else 0
                        if side is not None:
                            if bet["clean"]:
                                cell = side.post[(street, bet["bucket"])]
                                if is_field[seat]:
                                    t = self.by_team[team_of[seat]]["fold_to_bet"]
                                    t[0] += folds
                                    t[1] += 1
                            else:
                                cell = side.post_after[street]
                            cell[0] += folds
                            cell[1] += 1
                        if not folds:
                            bet["clean"] = False
                    if kind == "raise" and current == 0 and pot > 0:
                        bet = {"seat": seat, "clean": True, "seen": set(),
                               "bucket": bucket(amount / pot, POT_EDGES)}

                if seat == me:
                    mine["acted"] = True
                if kind == "fold":
                    folded.add(seat)
                    if seat == me and street == 0:
                        mine["folded_pre"] = True
                elif kind == "call":
                    remaining[seat] -= amount
                    bets[seat] += amount
                    pot += amount
                elif kind == "raise":
                    add = amount - bets[seat]
                    remaining[seat] -= add
                    pot += add
                    bets[seat] = amount
                    current = amount
                    raises += 1
                    allin_raiser = seat if remaining[seat] <= 0 else None
                if seat == me and kind in ("call", "raise") and remaining[seat] <= 0 \
                        and mine["allin"] is None:
                    mine["allin"] = street
                    mine["allin_kind"] = kind
            elif kind == "show" and seat is not None:
                shows[seat] = ev.get("cards") or []
                if seat == me:
                    mine["showed"] = True

        # first-in shoves: did everyone fold?
        if first is not None and first["allin"]:
            won = 1 if first["all_folded"] and not shows else 0
            for target in (self.all_fold,) + ((self.all_fold_us,) if first["seat"] == me else ()):
                cell = target[first["behind"]]
                cell[0] += won
                cell[1] += 1

        # preflop all-in showdowns: which hands shoved, which called
        duel = len(shovers) == 1 and len(callers) == 1
        for seat, (first_in, bkt) in shovers.items():
            side = self.field if is_field[seat] else (self.us if seat == me else None)
            cards = my_cards if seat == me and my_cards else shows.get(seat)
            if side is None or seat not in shows or not cards:
                continue
            side.shown_sizes[len(cards)] += 1
            info = self.strength.look(cards)
            if info is None:
                side.unranked += 1
                continue
            if first_in:
                side.shove_pct[bkt].append(info[0])
            else:
                side.reshove_pct.append(info[0])
            if duel and first_in:
                other = next(iter(callers))
                self._result(side.shover_res, hand, seat, other, info[1])
        for seat, bkt in callers.items():
            side = self.field if is_field[seat] else (self.us if seat == me else None)
            cards = my_cards if seat == me and my_cards else shows.get(seat)
            if side is None or seat not in shows or not cards:
                continue
            side.shown_sizes[len(cards)] += 1
            info = self.strength.look(cards)
            if info is None:
                side.unranked += 1
                continue
            side.call_pct[bkt].append(info[0])
            if duel:
                other = next(iter(shovers))
                self._result(side.caller_res, hand, seat, other, info[1])

        mine["allin_contested"] = bool(mine["showed"] or boards_after_my_allin)
        return mine

    @staticmethod
    def _result(res, hand, seat, other, table_eq):
        a = hand["stacks_after"][seat] - hand["stacks_before"][seat]
        b = hand["stacks_after"][other] - hand["stacks_before"][other]
        res[0] += 1
        res[1] += 1.0 if (a > 0 and b < 0) else 0.0 if (a < 0 and b > 0) else 0.5
        res[2] += table_eq

    # -- output -----------------------------------------------------------
    def side_json(self, side, stack_labels):
        def res(r):
            n, wins, eq = r
            if not n:
                return {"n": 0, "win_rate": None, "wins": 0, "mean_table_win_rate": None,
                        "discount": None, "discount_se": None}
            wr = wins / n
            return {"n": n, "wins": round(wins, 1), "win_rate": round(wr, 4),
                    "mean_table_win_rate": round(eq / n, 4),
                    "discount": round(eq / n - wr, 4),
                    "discount_se": round(math.sqrt(max(wr * (1 - wr), 1e-9) / n), 4)}

        def tot(table):
            return [sum(v[0] for v in table.values()), sum(v[1] for v in table.values())]

        post = {}
        for s, name in STREETS.items():
            cells = {b: side.post.get((s, b), (0, 0)) for b in bucket_labels(POT_EDGES)}
            post[name] = {"overall": rate(tot(cells)), "by_bet_to_pot": rates(cells, bucket_labels(POT_EDGES)),
                          "after_call_or_raise": rate(side.post_after.get(s, (0, 0)))}
        post["all_streets"] = {
            "overall": rate(tot(side.post)),
            "by_bet_to_pot": {b: rate(tot({k: v for k, v in side.post.items() if k[1] == b}))
                              for b in bucket_labels(POT_EDGES)}}
        allp = [x for v in side.call_pct.values() for x in v]
        alls = [x for v in side.shove_pct.values() for x in v]
        return {
            "fold_to_shove": {"overall": rate(tot(side.shove)),
                              "by_shover_stack_bb": rates(side.shove, stack_labels),
                              "after_caller": rate(side.shove_after)},
            "fold_to_open": {"overall": rate(tot(side.open)),
                             "by_raise_size_bb": rates(side.open, bucket_labels(OPEN_EDGES)),
                             "after_caller": rate(side.open_after)},
            "call_range": {"overall": summary(allp),
                           "by_effective_stack_bb": {b: summary(side.call_pct.get(b, []))
                                                     for b in stack_labels}},
            "shove_range": {"overall": summary(alls),
                            "by_shover_stack_bb": {b: summary(side.shove_pct.get(b, []))
                                                   for b in stack_labels},
                            "not_first_in": summary(side.reshove_pct)},
            "allin_outcomes": {"shover_when_called": res(side.shover_res),
                               "caller": res(side.caller_res)},
            "postflop": {"fold_to_bet": post},
            "shown_card_counts": {str(k): v for k, v in sorted(side.shown_sizes.items())},
            "unranked_shown_hands": side.unranked,
        }


# -------------------------------------------------------------------- stats
def mean_se(xs):
    n = len(xs)
    if not n:
        return None, None
    m = sum(xs) / n
    if n < 2:
        return m, None
    return m, math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1) / n)


def pearson(xs, ys):
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx <= 0 or syy <= 0:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / math.sqrt(sxx * syy)


def ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    out = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + j) / 2.0
        i = j + 1
    return out


def solve(a, b):
    """Gaussian elimination for a small square system; None if singular."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        if abs(m[p][c]) < 1e-12:
            return None
        m[c], m[p] = m[p], m[c]
        for r in range(n):
            if r != c:
                f = m[r][c] / m[c][c]
                for k in range(c, n + 1):
                    m[r][k] -= f * m[c][k]
    return [m[i][n] / m[i][i] for i in range(n)]


# ------------------------------------------------------------- bot styles
def load_agent(bot_dir, sdk_stub):
    """Imports agent.py from bot_dir. Uses the real poker_agent_sdk if present,
    else the stand-in file, else a minimal built-in stand-in."""
    if "poker_agent_sdk" not in sys.modules:
        try:
            import poker_agent_sdk  # noqa: F401
        except Exception:
            stub = None
            for cand in (sdk_stub, os.path.join(HERE, "..", "tests", "fake_sdk.py"),
                         os.path.join(HERE, "..", "our-bot-tests", "fake_sdk.py")):
                if cand and os.path.isfile(cand):
                    import importlib.util
                    spec = importlib.util.spec_from_file_location("poker_agent_sdk", cand)
                    stub = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(stub)
                    break
            if stub is None:
                stub = types.ModuleType("poker_agent_sdk")

                class Action:
                    def __init__(self, kind=None, amount=None, cards=()):
                        self.kind, self.amount, self.cards = kind, amount, cards
                    fold = classmethod(lambda c: c("fold"))
                    check = classmethod(lambda c: c("check"))
                    call = classmethod(lambda c: c("call"))
                    raise_to = classmethod(lambda c, t: c("raise", t))
                stub.Action = Action
                stub.Agent = type("Agent", (), {})
            sys.modules["poker_agent_sdk"] = stub
    import importlib.util
    spec = importlib.util.spec_from_file_location("bot_agent", os.path.join(bot_dir, "agent.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def table_id(fmt, tournament_id, iteration, table):
    return fmt.format(tournament_id=tournament_id, iteration=iteration, table=table)


# --------------------------------------------------------------------- main
def run(args):
    t0 = time.time()
    equity_dir = args.equity_dir
    if not equity_dir:
        for cand in (args.bot_dir, os.path.join(HERE, "..", "bot"),
                     os.path.join(HERE, "..", "our-bot")):
            if cand and os.path.isfile(os.path.join(cand, "equity2.json")):
                equity_dir = cand
                break
    strength = Strength(equity_dir)
    col = Collector(strength)

    stats = defaultdict(Counter)          # team name -> analyse.py counters
    sink = Counter()
    other_kinds = Counter()
    variants = Counter()
    our_names = set()
    tables = scored = hands_total = failed = 0
    hole_sizes = Counter()
    # leaks
    leak_dims = {d: defaultdict(lambda: [0, 0.0]) for d in ("stage", "stack_bb", "players", "action")}
    leak_cross = defaultdict(lambda: [0, 0.0])
    max_gap = max_identity = 0.0
    start_eq = []
    points = []
    no_equity_tables = 0
    # styles
    table_rows = []                       # (tournament_id, iteration, table, points, [(stack_bb, allin)])

    for path in args.paths:
        names, you, tid = {}, None, ""
        for kind, public, own in analyse.read_history(path):
            if kind == "header":
                you = public["you"]
                tid = public.get("tournament_id", "")
                names = {e["entry_id"]: e["team_name"] for e in public["entries"]}
                our_names.add(names.get(you, you))
                continue
            seats = public["seats"]
            n = len(seats)
            fillers = public.get("fillers") or [False] * n
            me = own["seat"]
            team_of = [names.get(s, s) for s in seats]
            is_field = [not fillers[i] and seats[i] != you and i != me for i in range(n)]
            teams = [None if fillers[i] else team_of[i] for i in range(n)]
            is_scored = not fillers[me]
            hands = public["hands"]
            tables += 1
            variants[public.get("variant", "unknown")] += 1
            hands_total += len(hands)
            failed += len(own.get("automatic", ()))
            if not hands:
                continue
            cards = own.get("cards") or []
            opens = []
            total = 0.0
            prev_after = None
            has_eq = "equity_before" in hands[0] and "equity_after" in hands[-1]
            for i, hand in enumerate(hands):
                analyse.replay_hand(hand, teams, stats, sink, other_kinds, me)
                my_cards = cards[i] if i < len(cards) else None
                if my_cards:
                    hole_sizes[len(my_cards)] += 1
                mine = col.hand(hand, me, is_field, team_of, my_cards)
                if not is_scored:
                    continue
                if mine["open"] is not None:
                    opens.append(mine["open"])
                eb, ea = hand.get("equity_before"), hand.get("equity_after")
                if eb is None or ea is None:
                    has_eq = False
                    continue
                if prev_after is not None:
                    max_gap = max(max_gap, abs(eb[me] - prev_after))
                prev_after = ea[me]
                if hand["stacks_before"][me] <= 0:
                    continue
                delta = ea[me] - eb[me]
                total += delta
                bb = hand["blinds"][1] or 1
                alive = sum(1 for x in hand["stacks_before"] if x > 0)
                if mine["allin"] == 0:
                    if mine["allin_kind"] == "call":
                        action = "all-in pre: we called"
                    elif mine["allin_contested"]:
                        action = "all-in pre: shoved, called"
                    else:
                        action = "all-in pre: shoved, uncalled"
                    if mine["allin_kind"] == "raise":
                        col.our_shoves["called" if mine["allin_contested"] else "uncalled"] += 1
                elif mine["saw_flop"]:
                    action = "played postflop" + (" (all-in)" if mine["allin"] is not None else "")
                elif mine["first"] == "raise_first_in":
                    action = "raised first in, no flop"
                elif mine["first"] == "call":
                    action = "called, no flop"
                elif mine["first"] == "reraise":
                    action = "re-raised, no flop"
                elif mine["folded_pre"]:
                    action = "folded preflop" + (" (posted blind)" if mine["posted"] else "")
                else:
                    action = "no decision (walk, or forced all-in)"
                keys = {"stage": f"bb {bb}", "stack_bb": bucket(hand["stacks_before"][me] / bb, LEAK_STACK_EDGES),
                        "players": str(alive), "action": action}
                for d, k in keys.items():
                    c = leak_dims[d][k]
                    c[0] += 1
                    c[1] += delta
                c = leak_cross[(keys["stage"], keys["stack_bb"], keys["players"], action)]
                c[0] += 1
                c[1] += delta

            last = hands[-1]
            final_eq = last.get("equity_after")
            for seat in range(n):
                if teams[seat] is None:
                    continue
                s = stats[teams[seat]]
                s["tables"] += 1
                if final_eq:
                    s["points"] += final_eq[seat]
                    s["points_sq"] += final_eq[seat] ** 2
            if not is_scored:
                continue
            scored += 1
            if has_eq:
                start = hands[0]["equity_before"][me]
                start_eq.append(start)
                points.append(final_eq[me])
                max_identity = max(max_identity, abs(start + total - final_eq[me]))
                table_rows.append((tid, public.get("iteration"), public.get("table"),
                                   final_eq[me], opens, me))
            else:
                no_equity_tables += 1

    read_seconds = time.time() - t0
    out = []
    P = out.append
    want = set(args.report.split(",")) if args.report != "all" else {"field", "leaks", "traits", "styles"}
    stack_labels = bucket_labels(STACK_EDGES)
    P(f"{tables:,} tables ({scored:,} scored for us), {hands_total:,} hands from {len(args.paths)} file(s); "
      f"us = {', '.join(sorted(our_names))}; failed decisions {failed}")

    # ---------------------------------------------------------- field.json
    field_names = sorted(t for t in stats if t not in our_names)
    hole = hole_sizes.most_common(1)[0][0] if hole_sizes else None
    F = col.side_json(col.field, stack_labels)
    shown = set(int(k) for k in F["shown_card_counts"])
    flags = []
    if hole is not None and shown and shown != {hole}:
        flags.append(f"players are dealt {hole} cards but showdowns reveal {sorted(shown)}: shown hands are "
                     f"the cards KEPT after the variant's discard, ranked with the {sorted(shown)}-card table")
    if not strength.tables:
        flags.append("no equity tables found: call_range and shove_range are empty (pass --equity-dir)")
    if F["unranked_shown_hands"]:
        flags.append(f"{F['unranked_shown_hands']} shown hands had a size with no equity table and were skipped")
    baseline = strength.best_two_of_three_baseline() if (hole == 3 and 2 in shown) else None
    range_note = (
        "Sample = hands shown at showdown after a preflop all-in. Callers of an all-in almost always "
        "reach showdown, so call_range is close to unbiased. Shoves are only shown when called: "
        "shove_range over-represents spots where calls are likely (short stacks, many players behind) "
        "and misses every uncalled shove; within a spot it is unbiased only if callers cannot read the "
        "shover's hand.")
    if baseline:
        range_note += (" Shown hands are the best/kept two of three cards (chosen after the flop), so "
                       "percentiles look stronger than a two-card deal: compare with "
                       "kept_two_of_three_baseline, not with 0.5.")
    us_json = col.side_json(col.us, stack_labels)
    us_json["fold_to_shove"]["note"] = "OUR folds when facing a first-in shove"
    us_json["our_first_in_shoves"] = {
        "all_fold_by_opponents_behind": {str(k): rate(v) for k, v in sorted(col.all_fold_us.items())},
        "preflop_shoves_called": col.our_shoves["called"],
        "preflop_shoves_uncalled": col.our_shoves["uncalled"]}
    F["fold_to_shove"]["vs_our_shoves"] = rate(col.field.vs_us_shove)
    F["fold_to_open"]["vs_our_opens"] = rate(col.field.vs_us_open)
    F["fold_to_shove"]["all_fold_by_opponents_behind"] = {
        str(k): rate(v) for k, v in sorted(col.all_fold.items())}
    for key in ("call_range", "shove_range"):
        F[key]["percentile"] = "share of starting hands that are better (0 = best hand, 1 = worst)"
        F[key]["sample_bias"] = range_note
        F[key]["flags"] = flags
        F[key]["kept_two_of_three_baseline"] = baseline
        F[key]["shown_card_counts"] = F["shown_card_counts"]
    F["postflop"]["strength"] = None
    F["postflop"]["strength_note"] = ("bettor hand strength at showdown is not computed: it needs "
                                      "variant-specific hand evaluation")
    del F["shown_card_counts"]
    doc = {
        "schema_version": SCHEMA_VERSION,
        "meta": {
            "sources": [os.path.basename(p) for p in args.paths],
            "tables": tables, "scored_tables": scored, "hands": hands_total,
            "teams": len(field_names), "variant": dict(variants),
            "hole_cards_dealt": hole,
            "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "us": sorted(our_names),
            "equity_tables": {k: os.path.basename(v) for k, v in strength.files.items()},
            "stack_buckets_bb": stack_labels, "open_size_buckets_bb": bucket_labels(OPEN_EDGES),
            "bet_to_pot_buckets": bucket_labels(POT_EDGES),
            "excluded": "filler seats and our own seat are excluded from every field statistic",
        },
    }
    doc.update(F)
    doc["ours"] = us_json
    doc["by_team"] = {
        t: dict({k: rate(v) for k, v in sorted(col.by_team[t].items())}, hands=stats[t]["hands"])
        for t in field_names}
    if args.out:
        with open(args.out, "w") as f:
            json.dump(doc, f, indent=1)

    def show(r):
        return f"{100 * r['p']:5.1f}% ({r['num']}/{r['den']})" if r["p"] is not None else "    -  (0/0)"

    if "field" in want:
        P("\nFIELD MODEL (fillers and our own seat excluded)")
        fs = doc["fold_to_shove"]
        P(f"  one opponent folds to a first-in all-in: {show(fs['overall'])}; "
          f"against OUR shoves {show(fs['vs_our_shoves'])}; after someone called {show(fs['after_caller'])}")
        for b in stack_labels:
            P(f"    shover stack {b:>5s} bb: {show(fs['by_shover_stack_bb'][b])}")
        P("    everyone folded, by opponents left to act: " + "  ".join(
            f"{k}:{show(v).strip()}" for k, v in fs["all_fold_by_opponents_behind"].items()))
        fo = doc["fold_to_open"]
        P(f"  one opponent folds to a first-in raise (not all-in): {show(fo['overall'])}; "
          f"against OUR opens {show(fo['vs_our_opens'])}")
        for b in bucket_labels(OPEN_EDGES):
            P(f"    raise to {b:>5s} bb: {show(fo['by_raise_size_bb'][b])}")
        for key, label, sub in (("call_range", "hands that CALLED a preflop all-in", "by_effective_stack_bb"),
                                ("shove_range", "hands that SHOVED first in (shown when called)", "by_shover_stack_bb")):
            r = doc[key]
            o = r["overall"]
            P(f"  {label}: n={o['n']}, percentile mean {o['mean']}, median {o['median']}, "
              f"quartiles {o['q25']}..{o['q75']}")
            for b in stack_labels:
                s = r[sub][b]
                if s["n"]:
                    P(f"    {b:>5s} bb: n={s['n']:5d} mean {s['mean']:.3f} median {s['median']:.3f} "
                      f"({s['q25']:.3f}..{s['q75']:.3f})")
        if baseline:
            P(f"    baseline, best two of three random cards: mean {baseline['mean']}, "
              f"median {baseline['median']}")
        for f_ in flags:
            P(f"    FLAG: {f_}")
        ao = doc["allin_outcomes"]
        for k, label in (("shover_when_called", "first-in shover, called by one player"),
                         ("caller", "the single caller of an all-in")):
            r = ao[k]
            if r["n"]:
                P(f"  {label}: won {100 * r['win_rate']:.1f}% of {r['n']}; table win rate vs a random "
                  f"hand {100 * r['mean_table_win_rate']:.1f}% -> discount {r['discount']:+.3f} "
                  f"(+/- {r['discount_se']:.3f})")
        ro = us_json["allin_outcomes"]["shover_when_called"]
        if ro["n"]:
            P(f"  OUR first-in shoves called by one player: won {100 * ro['win_rate']:.1f}% of {ro['n']}; "
              f"table win rate {100 * ro['mean_table_win_rate']:.1f}% -> called_discount "
              f"{ro['discount']:+.3f} (+/- {ro['discount_se']:.3f})")
        rc = us_json["allin_outcomes"]["caller"]
        if rc["n"]:
            P(f"  OUR calls of an all-in (one shover): won {100 * rc['win_rate']:.1f}% of {rc['n']}; "
              f"table win rate {100 * rc['mean_table_win_rate']:.1f}% -> call_discount "
              f"{rc['discount']:+.3f} (+/- {rc['discount_se']:.3f})")
        P("  fold to an opening bet after the flop, by bet size as a share of the pot")
        for name in ("flop", "turn", "river", "all_streets"):
            r = doc["postflop"]["fold_to_bet"][name]
            P(f"    {name:11s} {show(r['overall'])}  " + "  ".join(
                f"{b}: {show(r['by_bet_to_pot'][b]).strip()}" for b in bucket_labels(POT_EDGES)))
        if args.out:
            P(f"  written to {args.out}")

    # ---------------------------------------------------------------- leaks
    if "leaks" in want:
        P("\nLEAK REPORT: our change in expected tournament points, hand by hand")
        if not points:
            P("  no equity_before/equity_after in these files: nothing to report")
        else:
            m, se = mean_se(points)
            sm = sum(start_eq) / len(start_eq)
            P(f"  {len(points):,} scored tables; points per table {m:.3f} (+/- {2 * (se or 0):.3f}, two "
              f"standard errors); starting equity {sm:.3f}; net change per table {m - sm:+.3f}")
            P(f"  identity check (start + sum of hand changes = final points): max discrepancy "
              f"{max_identity:.2e} points on any table; largest jump between one hand's equity_after "
              f"and the next hand's equity_before {max_gap:.2e}")
            if no_equity_tables:
                P(f"  {no_equity_tables} tables without equity fields were skipped")
            nt = len(points)

            def tab(title, cells, limit=None):
                P(f"\n  by {title}")
                P(f"    {'cell':46s} {'hands':>8s} {'total pts':>10s} {'pts/table':>10s} {'pts/hand':>9s}")
                rows = sorted(cells.items(), key=lambda kv: kv[1][1])
                for k, (c, tot) in rows[:limit]:
                    name = k if isinstance(k, str) else " | ".join(k)
                    P(f"    {name[:46]:46s} {c:8d} {tot:10.1f} {tot / nt:10.3f} {tot / c:9.4f}")
            tab("what we did (worst first)", leak_dims["action"])
            tab("our stack in big blinds", leak_dims["stack_bb"])
            tab("players remaining", leak_dims["players"])
            tab("stage (big blind)", leak_dims["stage"])
            tab(f"stage | stack bb | players | action: the {args.top} most costly cells",
                leak_cross, args.top)
            P("  Folding costs blinds by design; compare a cell with its neighbours, not with zero.")

    # --------------------------------------------------------------- traits
    if "traits" in want:
        P("\nTRAITS VERSUS POINTS (opponent teams, at tables we shared)")
        rows = []
        for t in field_names:
            s = stats[t]
            if s["hands"] < args.min_hands or not s["tables"]:
                continue
            r = {lb: analyse.pct(s[num], s[den]) for lb, num, den, _ in analyse.RATES}
            nt_ = s["tables"]
            mean = s["points"] / nt_
            var = max(0.0, s["points_sq"] / nt_ - mean * mean) * (nt_ / (nt_ - 1) if nt_ > 1 else 1)
            rows.append((t, nt_, s["hands"], mean, math.sqrt(var / nt_), r))
        skipped = len(field_names) - len(rows)
        P(f"  {len(rows)} teams with at least {args.min_hands} hands ({skipped} left out)")
        if rows:
            P(f"    {'team':24s} {'tables':>6s} {'points':>7s} {'+/-2se':>7s} " +
              " ".join(f"{t:>10s}" for t in TRAITS))
            ranked = sorted(rows, key=lambda r: -r[3])
            listed = ranked if len(ranked) <= 2 * args.top else ranked[:args.top] + ranked[-args.top:]
            for t, nt_, _h, mean, se, r in listed:
                P(f"    {t[:24]:24s} {nt_:6d} {mean:7.2f} {2 * se:7.2f} " +
                  " ".join(analyse.fmt(r[k], 10) for k in TRAITS))
            if len(listed) < len(ranked):
                P(f"    (top and bottom {args.top} shown)")
            ys_all = [r[3] for r in rows]
            n = len(rows)
            if n >= 3:
                my_ = sum(ys_all) / n
                between = sum((y - my_) ** 2 for y in ys_all) / (n - 1)
                noise = sum(r[4] ** 2 for r in rows) / n
                rel = max(0.0, 1 - noise / between) if between > 0 else 0.0
                P(f"\n  spread of team points: sd {math.sqrt(between):.2f}; typical sampling error of one "
                  f"team's points: {math.sqrt(noise):.2f}; share of the spread that is real: about {100 * rel:.0f}%")
                P(f"    {'trait':12s} {'teams':>5s} {'pearson r':>10s} {'95% range':>16s} {'rank corr':>10s} "
                  f"{'pts per +10 pct-pts':>20s}")
                for k in TRAITS:
                    pairs = [(r[5][k], r[3]) for r in rows if r[5][k] is not None]
                    xs = [p[0] for p in pairs]
                    ys = [p[1] for p in pairs]
                    r_ = pearson(xs, ys)
                    if r_ is None:
                        P(f"    {k:12s} {len(pairs):5d} {'-':>10s}")
                        continue
                    rho = pearson(ranks(xs), ranks(ys))
                    if len(pairs) > 3 and abs(r_) < 0.999999:
                        z = math.atanh(r_)
                        h = 1.96 / math.sqrt(len(pairs) - 3)
                        ci = f"{math.tanh(z - h):+.2f}..{math.tanh(z + h):+.2f}"
                    else:
                        ci = "n/a"
                    mx = sum(xs) / len(xs)
                    sxx = sum((x - mx) ** 2 for x in xs)
                    slope = sum((x - mx) * (y - sum(ys) / len(ys)) for x, y in zip(xs, ys)) / sxx
                    P(f"    {k:12s} {len(pairs):5d} {r_:+10.2f} {ci:>16s} "
                      f"{(rho if rho is not None else float('nan')):+10.2f} {10 * slope:+20.2f}")
                full = [r for r in rows if all(r[5][k] is not None for k in TRAITS)]
                if len(full) >= 5 * len(TRAITS):
                    cols = []
                    for k in TRAITS:
                        xs = [r[5][k] for r in full]
                        m_ = sum(xs) / len(xs)
                        sd = math.sqrt(sum((x - m_) ** 2 for x in xs) / len(xs)) or 1.0
                        cols.append([(x - m_) / sd for x in xs])
                    ys = [r[3] for r in full]
                    ym = sum(ys) / len(ys)
                    X = [[1.0] + [c[i] for c in cols] for i in range(len(full))]
                    k_ = len(TRAITS) + 1
                    A = [[sum(X[i][a] * X[i][b] for i in range(len(full))) for b in range(k_)] for a in range(k_)]
                    B = [sum(X[i][a] * ys[i] for i in range(len(full))) for a in range(k_)]
                    beta = solve(A, B)
                    if beta:
                        res = sum((ys[i] - sum(beta[a] * X[i][a] for a in range(k_))) ** 2
                                  for i in range(len(full)))
                        tot = sum((y - ym) ** 2 for y in ys)
                        P(f"  all six together ({len(full)} teams, least squares, points per one standard "
                          f"deviation of each trait; R^2 {1 - res / tot if tot else 0:.2f}):")
                        P("    " + "  ".join(f"{k} {b:+.2f}" for k, b in zip(TRAITS, beta[1:])))
                else:
                    P(f"  joint regression skipped: {len(full)} complete teams is fewer than "
                      f"{5 * len(TRAITS)} (5 per trait)")
                if n < 30:
                    P(f"  CAUTION: only {n} teams. The 95% ranges above are wide; treat every number here "
                      f"as a hint at most.")
            else:
                P("  fewer than 3 teams: no correlations")
            P("  These are correlations across teams at OUR tables, not causes: traits travel together "
              "(a bot that raises more also bets more), points include luck, and six traits tested at once "
              "will throw up a 'significant' one by chance about one time in four.")

    # --------------------------------------------------------------- styles
    if "styles" in want:
        P("\nPOINTS PER STYLE")
        agent = None
        if not args.bot_dir:
            P("  skipped: pass --bot-dir (the folder holding agent.py)")
        else:
            try:
                agent = load_agent(args.bot_dir, args.sdk_stub)
            except Exception as e:                       # report, never crash the other reports
                P(f"  could not import agent.py from {args.bot_dir}: {type(e).__name__}: {e}")
        if agent is not None and table_rows:
            styles = list(agent.STYLES)
            cut = sorted({getattr(s, "push_fold_bb", None) for s in styles} - {None})

            def label(fmt, row):
                if fmt == "seat":
                    return agent.STYLES[row[5] % len(agent.STYLES)]
                return agent.style_for(table_id(fmt, row[0], row[1], row[2]))

            def agreement(fmt):
                """Our first-in raises where the styles disagree on shove-or-open:
                how often did we do what the labelled style does?"""
                ok = n_ = 0
                for row in table_rows:
                    st = None
                    for stack_bb, allin in row[4]:
                        if len(cut) < 2 or not (cut[0] < stack_bb <= cut[-1]):
                            continue
                        st = st or label(fmt, row)
                        n_ += 1
                        ok += 1 if allin == (stack_bb <= st.push_fold_bb) else 0
                return ok, n_

            fmts = TABLE_ID_CANDIDATES if args.table_id_format == "auto" else (args.table_id_format,)
            scores = []
            for fmt in fmts:
                try:
                    ok, n_ = agreement(fmt)
                except Exception:
                    continue
                scores.append((ok / n_ if n_ else 0.0, n_, ok, fmt))
            if len(cut) < 2:
                P("  the styles share one push_fold_bb, so behaviour cannot confirm the table-ID format")
            P("  behaviour check: first-in raises with a stack between the styles' all-in limits "
              f"({cut[0] if cut else '?'} to {cut[-1] if cut else '?'} bb), share matching the labelled style")
            for share, n_, ok, fmt in sorted(scores, reverse=True)[:6]:
                P(f"    {fmt:42s} {100 * share:5.1f}% ({ok}/{n_})")
            best = max(scores) if scores else None
            chosen = None
            if args.table_id_format != "auto":
                chosen = args.table_id_format
                if best and best[1] >= 20 and best[0] < 0.95:
                    P("  WARNING: behaviour does not match this format; the split below is probably wrong")
            elif best and best[1] >= 20 and best[0] >= 0.95:
                chosen = best[3]
                ties = [s[3] for s in scores if s[0] == best[0] and s[3] != chosen]
                if ties:
                    labels_a = [label(chosen, r).name for r in table_rows]
                    same = [f for f in ties if [label(f, r).name for r in table_rows] == labels_a]
                    if len(same) != len(ties):
                        P(f"  note: other formats fit equally well but label tables differently: "
                          f"{[f for f in ties if f not in same]}")
            else:
                P("  UNDETERMINED: no candidate table-ID format reproduces our behaviour (need 20+ "
                  "checks and 95% agreement). Pass --table-id-format with the real format "
                  "(fields: {tournament_id} {iteration} {table}).")
            if chosen:
                P(f"  table ID format used: {chosen!r}")
                groups = defaultdict(list)
                for row in table_rows:
                    groups[label(chosen, row).name].append(row[3])
                res = {}
                for s in styles:
                    xs = groups.get(s.name, [])
                    m, se = mean_se(xs)
                    res[s.name] = (m, se, len(xs))
                    if xs:
                        P(f"    {s.name:14s} {len(xs):6d} tables  {m:7.3f} points per table "
                          f"(standard error {se if se is not None else float('nan'):.3f})")
                    else:
                        P(f"    {s.name:14s}      0 tables")
                done = [k for k, v in res.items() if v[2] > 1]
                for a, b in itertools.combinations(done, 2):
                    d = res[a][0] - res[b][0]
                    se = math.sqrt(res[a][1] ** 2 + res[b][1] ** 2)
                    P(f"    {a} minus {b}: {d:+.3f} points per table, standard error {se:.3f} "
                      f"({d / se if se else 0:+.1f} standard errors; unpaired, different tables and deals)")
                P("  Unpaired: the styles played different tables. Believe a gap only beyond two standard errors.")
        elif agent is not None:
            P("  no scored tables with equity fields")

    if other_kinds:
        P("\nevent kinds not analysed: " + ", ".join(f"{k} x{c:,}" for k, c in other_kinds.most_common()))
    P(f"\nrun time {time.time() - t0:.1f}s ({read_seconds:.1f}s reading and replaying; "
      f"{1000 * read_seconds / max(1, tables):.1f} ms per table)")
    print("\n".join(out))
    return doc


def main():
    ap = argparse.ArgumentParser(description="Field model and leak reports from hand histories.")
    ap.add_argument("paths", nargs="+", help="hand-history files (.jsonl or .jsonl.gz)")
    ap.add_argument("--out", help="write the field model here (field.json)")
    ap.add_argument("--report", default="all",
                    help="comma list of field,leaks,traits,styles (default all)")
    ap.add_argument("--bot-dir", help="folder holding agent.py (for the per-style split and equity tables)")
    ap.add_argument("--equity-dir", help="folder holding equity2.json/equity3.json (default: the bot folder)")
    ap.add_argument("--sdk-stub", help="stand-in poker_agent_sdk file if the real one is not installed")
    ap.add_argument("--table-id-format", default="auto",
                    help="how state.config.table_id is built, e.g. 'local-{iteration}'; "
                         "'auto' tries known candidates and checks them against our behaviour")
    ap.add_argument("--min-hands", type=int, default=300, help="traits: ignore teams with fewer hands")
    ap.add_argument("--top", type=int, default=15, help="rows in the long tables")
    run(ap.parse_args())


if __name__ == "__main__":
    sys.exit(main())

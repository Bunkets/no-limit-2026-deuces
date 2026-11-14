"""Lab arena: plain hold'em sit-and-go tables with one hero and seven opponents
drawn at random from a weighted mixture ("field").

Generalised from sim/simulator.py (same betting, side-pot and ICM code). Added:
  * any hero (our bot with any parameter set, or a zoo bot) against a field;
  * COMMON RANDOM NUMBERS: table `t` of seed `S` always has the same opponent
    draw, seats, button, hole cards per seat, board and opponent coin flips,
    whatever the hero does, so hero configurations are compared as paired
    differences on identical tables;
  * an action feed: state.events = events since that seat's previous decision,
    each with .kind/.seat/.amount (kinds: hand, blind, fold, check, call,
    raise, board);
  * optional per-type statistics (enter %, raise %, fold-to-raise %, all-in %);
  * multiprocessing, never more than MAX_WORKERS (4) processes.
Chip conservation is asserted on every table.
"""
import math
import os
import random
import sys
import time
from collections import namedtuple
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import zoo  # noqa: E402  (sets up the stand-in SDK and the frozen bot)
from zoo import agent, fake_sdk  # noqa: E402
from fake_sdk import Action, Config, Legal, Seat, State  # noqa: E402

MAX_WORKERS = 4
PLAYERS = 8
START_STACK = 2000
HANDS_PER_LEVEL = 20
HAND_CAP = 250
PAYOUTS = [50, 30, 20, 0, 0, 0, 0, 0]
BLINDS = [(10, 20), (20, 40), (30, 60), (50, 100), (80, 160), (125, 250), (200, 400),
          (300, 600), (500, 1000), (800, 1600), (1200, 2400), (2000, 4000)]
DECK = [r + s for r in "23456789TJQKA" for s in "shdc"]
_RV = {c: i for i, c in enumerate("23456789TJQKA")}
Event = namedtuple("Event", "kind seat amount")
_CONFIG = Config("lab")


# ------------------------------------------------------------ hand ranking
def _straight_high(present):
    for hi in range(12, 3, -1):
        if (present[hi] and present[hi - 1] and present[hi - 2]
                and present[hi - 3] and present[hi - 4]):
            return hi
    if present[12] and present[0] and present[1] and present[2] and present[3]:
        return 3
    return -1


def rank7(cards):
    counts = [0] * 13
    suits = {}
    for c in cards:
        r = _RV[c[0]]
        counts[r] += 1
        suits.setdefault(c[1], []).append(r)
    flush = None
    for ranks in suits.values():
        if len(ranks) >= 5:
            flush = sorted(ranks, reverse=True)
            present = [False] * 13
            for r in ranks:
                present[r] = True
            sf = _straight_high(present)
            if sf >= 0:
                return (8, sf)
    quads = [r for r in range(12, -1, -1) if counts[r] == 4]
    trips = [r for r in range(12, -1, -1) if counts[r] == 3]
    pairs = [r for r in range(12, -1, -1) if counts[r] == 2]
    if quads:
        q = quads[0]
        return (7, q, max(r for r in range(13) if counts[r] and r != q))
    if trips and (len(trips) > 1 or pairs):
        second = max(trips[1] if len(trips) > 1 else -1, pairs[0] if pairs else -1)
        return (6, trips[0], second)
    if flush:
        return (5, *flush[:5])
    st = _straight_high([n > 0 for n in counts])
    if st >= 0:
        return (4, st)
    singles = [r for r in range(12, -1, -1) if counts[r] == 1]
    if trips:
        return (3, trips[0], *singles[:2])
    if len(pairs) >= 2:
        rest = singles + pairs[2:]
        return (2, pairs[0], pairs[1], max(rest))
    if pairs:
        return (1, pairs[0], *singles[:3])
    return (0, *singles[:5])


# ----------------------------------------------------------------- one table
def play_table(seed, t, field_names, field_weights, zoo_bots, hero, stats=None,
               hero_label="hero"):
    """Plays table `t` of stream `seed`. Returns (hero points, hero place
    [1-8, or 0 if alive at the hand cap], hands played, hero failed decisions,
    labels by seat, points by seat)."""
    n = PLAYERS
    rng = random.Random(seed * 1_000_003 + t)
    opp = rng.choices(field_names, field_weights, k=n - 1)
    hero_seat = rng.randrange(n)
    labels = opp[:hero_seat] + [hero_label] + opp[hero_seat:]
    bots = [zoo_bots[lb] if i != hero_seat else hero for i, lb in enumerate(labels)]
    stacks = [START_STACK] * n
    alive = [True] * n
    memory = [b""] * n
    points = [0.0] * n
    place = [0] * n
    fails = [0] * n
    next_place = n
    button = rng.randrange(n)
    hand = 0
    T = _TableCtx(bots, labels, stacks, alive, memory, fails, stats)

    while hand < HAND_CAP and sum(alive) > 1:
        level = min(hand // HANDS_PER_LEVEL, len(BLINDS) - 1)
        sb, bb = BLINDS[level]
        button = (button + 1) % n
        while not alive[button]:
            button = (button + 1) % n
        before = stacks[:]
        # Fixed randomness per hand, independent of who is still in: seat i
        # always gets cards 2i and 2i+1 of the sample, the board is the last 5.
        deal = rng.sample(DECK, 2 * n + 5)
        u0 = rng.random()
        _play_hand(T, deal, u0, button, sb, bb, hand)
        hand += 1
        for i in sorted((i for i in range(n) if alive[i] and stacks[i] == 0),
                        key=lambda i: before[i]):
            alive[i] = False
            points[i] = PAYOUTS[next_place - 1]
            place[i] = next_place
            next_place -= 1

    assert sum(stacks) == n * START_STACK, "chips were created or lost"
    left = [i for i in range(n) if alive[i]]
    if len(left) == 1:
        points[left[0]] = PAYOUTS[0]
        place[left[0]] = 1
    else:                                     # hand cap: ICM split of what is left
        for i, e in zip(left, agent.icm([stacks[i] for i in left], PAYOUTS[:len(left)])):
            points[i] = e
    return points[hero_seat], place[hero_seat], hand, fails[hero_seat], labels, points


class _TableCtx:
    __slots__ = ("bots", "labels", "stacks", "alive", "memory", "fails", "stats",
                 "seat_objs", "log", "cursor")

    def __init__(self, bots, labels, stacks, alive, memory, fails, stats):
        self.bots = bots
        self.labels = labels
        self.stacks = stacks
        self.alive = alive
        self.memory = memory
        self.fails = fails
        self.stats = stats
        self.seat_objs = [Seat(i, START_STACK, 0, "active") for i in range(len(bots))]
        self.log = []
        self.cursor = [0] * len(bots)


def _play_hand(T, deal, u0, button, sb, bb, hand):
    bots, stacks, alive, memory, fails = T.bots, T.stacks, T.alive, T.memory, T.fails
    seat_objs, log, cursor, stats = T.seat_objs, T.log, T.cursor, T.stats
    n = len(stacks)
    seats = [(button + k) % n for k in range(1, n + 1) if alive[(button + k) % n]]
    hole = {s: (deal[2 * s], deal[2 * s + 1]) for s in seats}
    board_cards = deal[2 * n:]
    contrib = dict.fromkeys(seats, 0)
    bets = dict.fromkeys(seats, 0)
    folded = set()
    board = []
    asks = [0] * n
    n_alive = len(seats)
    log.append(Event("hand", button, hand))
    if stats is not None:
        st_vpip, st_pfr, st_faced, st_foldr, st_allin = set(), set(), set(), set(), set()

    def pay(s, amount):
        a = min(amount, stacks[s])
        stacks[s] -= a
        bets[s] += a
        contrib[s] += a

    def ask(s, legal, to_call):
        for i in range(n):
            so = seat_objs[i]
            so.stack = stacks[i]
            so.bet = bets.get(i, 0)
            so.status = ("busted" if not alive[i] else "folded" if i in folded
                         else "all_in" if stacks[i] == 0 else "active")
        u = (u0 + 0.381966 * s + 0.6180339887 * asks[s]) % 1.0
        asks[s] += 1
        events = tuple(log[cursor[s]:])
        cursor[s] = len(log)
        state = State(
            seat=s, cards=hole[s], board=tuple(board), pot=sum(contrib.values()),
            to_call=to_call, legal_actions=legal, history=(), phase="betting",
            events=events, seats=seat_objs, button=button, blinds=(sb, bb),
            hand_number=hand, players_remaining=n_alive, bust_order=(),
            variant={}, config=_CONFIG, time_bank_ms=100, u=u, lab_types=T.labels)
        try:
            action, mem = bots[s].act(state, memory[s])
            la = state.can(action.kind)
            ok = la is not None and (
                action.kind != "raise"
                or (isinstance(action.amount, int)
                    and la.min_amount <= action.amount <= la.max_amount))
            if ok:
                memory[s] = mem
                return action
        except Exception:
            pass
        fails[s] += 1                         # the engine's fallback: check, else fold
        return Action.check() if state.can("check") else Action.fold()

    def betting(order, current, min_raise, preflop=False):
        acted = set()
        while True:
            moved = False
            for s in order:
                if s in folded or stacks[s] == 0:
                    continue
                if len(contrib) - len(folded) <= 1:
                    return
                owed = current - bets[s]
                if s in acted and owed <= 0:
                    continue
                to_call = min(max(owed, 0), stacks[s])
                legal = ([Legal("check")] if to_call == 0
                         else [Legal("fold"), Legal("call", to_call, to_call)])
                if stacks[s] > owed and any(
                        x != s and x not in folded and stacks[x] > 0 for x in order):
                    top = bets[s] + stacks[s]
                    legal.append(Legal("raise", min(current + min_raise, top), top))
                action = ask(s, legal, to_call)
                acted.add(s)
                moved = True
                kind = action.kind
                if stats is not None and preflop:
                    raised = current > bb
                    if raised:
                        st_faced.add(s)
                        if kind == "fold":
                            st_foldr.add(s)
                    if kind == "call" or kind == "raise":
                        st_vpip.add(s)
                        if kind == "raise":
                            st_pfr.add(s)
                if kind == "fold":
                    folded.add(s)
                    log.append(Event("fold", s, 0))
                elif kind == "call":
                    pay(s, to_call)
                    log.append(Event("call", s, to_call))
                elif kind == "raise":
                    size = action.amount - current
                    if size >= min_raise:
                        min_raise = size
                    pay(s, action.amount - bets[s])
                    current = action.amount
                    acted = {s}
                    log.append(Event("raise", s, action.amount))
                else:
                    log.append(Event("check", s, 0))
                if stats is not None and preflop and stacks[s] == 0 and kind in ("call", "raise"):
                    st_allin.add(s)
            if not moved:
                return

    if len(seats) == 2:                       # heads-up: the button is the small blind
        sb_seat, bb_seat = seats[1], seats[0]
    else:
        sb_seat, bb_seat = seats[0], seats[1]
    pay(sb_seat, sb)
    pay(bb_seat, bb)
    log.append(Event("blind", sb_seat, bets[sb_seat]))
    log.append(Event("blind", bb_seat, bets[bb_seat]))
    k = seats.index(bb_seat)
    betting(seats[k + 1:] + seats[:k + 1], bb, bb, True)
    if stats is not None:
        for s in seats:
            row = stats.setdefault(T.labels[s], [0, 0, 0, 0, 0, 0])
            row[0] += 1
            row[1] += s in st_vpip
            row[2] += s in st_pfr
            row[3] += s in st_faced
            row[4] += s in st_foldr
            row[5] += s in st_allin

    dealt = 0
    for deal_n in (3, 1, 1):
        if len(seats) - len(folded) <= 1:
            break
        board.extend(board_cards[dealt:dealt + deal_n])
        dealt += deal_n
        log.append(Event("board", -1, len(board)))
        for s in seats:
            bets[s] = 0
        if sum(1 for s in seats if s not in folded and stacks[s] > 0) >= 2:
            betting(seats, 0, bb)

    live = [s for s in seats if s not in folded]
    if len(live) == 1:
        stacks[live[0]] += sum(contrib.values())
        return
    strength = {s: rank7(hole[s] + tuple(board)) for s in live}
    prev = 0
    for lvl in sorted({contrib[s] for s in live}):   # main pot, then side pots
        pot = sum(min(c, lvl) - min(c, prev) for c in contrib.values())
        eligible = [s for s in live if contrib[s] >= lvl]
        best = max(strength[s] for s in eligible)
        winners = [s for s in eligible if strength[s] == best]
        share, extra = divmod(pot, len(winners))
        for w in winners:
            stacks[w] += share
        stacks[winners[0]] += extra
        prev = lvl
    stacks[winners[0]] += sum(c - min(c, prev) for c in contrib.values())


# -------------------------------------------------------------------- runner
_ZOO = None


def make_hero(spec):
    """spec: {"zoo": name} for a zoo bot, {"cls": dotted name, "params": {...}}
    for a class in a lab module, or a dict of Style parameters for our bot."""
    if "zoo" in spec:
        return _ZOO[spec["zoo"]]
    if "cls" in spec:
        mod, _, name = spec["cls"].rpartition(".")
        return getattr(__import__(mod), name)(spec.get("params", {}))
    return zoo.ParamAgent(spec)


def _job(job):
    global _ZOO
    field, seed, t0, t1, specs, want_stats = job
    if _ZOO is None:
        _ZOO = zoo.make_zoo()
    names = list(field)
    weights = [field[k] for k in names]
    heroes = [make_hero(s) for s in specs]
    pts = [[] for _ in specs]
    places = [[] for _ in specs]
    fails = [0] * len(specs)
    hands = 0
    stats = {} if want_stats else None
    by_type = {}
    for t in range(t0, t1):
        for k, hero in enumerate(heroes):
            p, pl, h, f, labels, points = play_table(
                seed, t, names, weights, _ZOO, hero, stats if k == 0 else None)
            pts[k].append(p)
            places[k].append(pl)
            fails[k] += f
            hands += h
            if want_stats and k == 0:
                for lb, x in zip(labels, points):
                    row = by_type.setdefault(lb, [0, 0.0])
                    row[0] += 1
                    row[1] += x
    return t0, pts, places, fails, hands, stats, by_type


_POOL = None


def pool():
    global _POOL
    if _POOL is None:
        _POOL = Pool(MAX_WORKERS)
    return _POOL


def run(field, specs, tables, seed, want_stats=False, chunk=25):
    """Plays `tables` tables of stream `seed` for every hero spec, on identical
    tables. Returns a dict with per-table points and places per spec."""
    t0 = time.time()
    jobs = [(field, seed, a, min(a + chunk, tables), specs, want_stats)
            for a in range(0, tables, chunk)]
    parts = sorted(pool().imap_unordered(_job, jobs), key=lambda r: r[0])
    pts = [[] for _ in specs]
    places = [[] for _ in specs]
    fails = [0] * len(specs)
    hands = 0
    stats, by_type = {}, {}
    for _a, p, pl, f, h, st, bt in parts:
        for k in range(len(specs)):
            pts[k] += p[k]
            places[k] += pl[k]
            fails[k] += f[k]
        hands += h
        for lb, row in (st or {}).items():
            acc = stats.setdefault(lb, [0] * 6)
            for i in range(6):
                acc[i] += row[i]
        for lb, row in bt.items():
            acc = by_type.setdefault(lb, [0, 0.0])
            acc[0] += row[0]
            acc[1] += row[1]
    secs = time.time() - t0
    return dict(points=pts, places=places, fails=fails, hands=hands, stats=stats,
                by_type=by_type, seconds=secs,
                tables_per_second=tables * len(specs) / secs if secs else 0.0)


def mean_se(xs):
    n = len(xs)
    m = sum(xs) / n
    if n < 2:
        return m, 0.0, 0.0
    var = sum((x - m) ** 2 for x in xs) / (n - 1)
    return m, math.sqrt(var / n), math.sqrt(var)


def paired(a, b):
    """Mean, standard error of (a - b) per table."""
    m, se, _ = mean_se([x - y for x, y in zip(a, b)])
    return m, se


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 400
    r = run(zoo.FIELDS["F_early"], [zoo.BASELINE, zoo.AGGRESSIVE], n, seed=1, want_stats=True)
    for name, xs in zip(("baseline", "aggressive"), r["points"]):
        m, se, sd = mean_se(xs)
        print(f"{name:11s} {m:6.2f} +/- {1.96 * se:.2f}  (sd {sd:.1f}) fails {r['fails']}")
    d, se = paired(r["points"][1], r["points"][0])
    print(f"aggressive - baseline: {d:+.2f} +/- {1.96 * se:.2f}")
    print(f"{r['tables_per_second']:.0f} tables/s on {MAX_WORKERS} processes; "
          f"{r['hands'] / (2 * n):.0f} hands per table")
    print("type          seats  points  enter%  raise%  fold-to-raise%  all-in%")
    for lb, (cnt, tot) in sorted(r["by_type"].items()):
        h, v, pf, fa, fo, ai = r["stats"][lb]
        print(f"{lb:16s}{cnt:5d} {tot / cnt:6.2f}  {100 * v / h:5.1f}  {100 * pf / h:5.1f}  "
              f"{100 * fo / max(1, fa):9.1f}  {100 * ai / h:9.1f}")

"""Stand-in sit-and-go simulator for the practice bot.

Plays plain no-limit hold'em, 8 players, with the table settings from the
tournament's format page (2,000 chips, blinds from 10/20 rising every 20 hands,
250-hand cap, 50/30/20 points, ICM split at the cap).

It is NOT the tournament engine. Known differences:
  * standard hold'em only, no variant rule;
  * the blind schedule after 10/20 is a guess;
  * opponents are simple scripted bots, not the real field;
  * bots receive no event feed (state.events is empty).
Use it to catch bugs and see how the styles behave, not to predict scores.

Run from the practice-bot folder:
    python3 sim/simulator.py            # 2,000 tables per line-up
    python3 sim/simulator.py 500        # fewer tables, faster
"""
import math
import os
import random
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tests"))
import fake_sdk  # noqa: E402

sys.modules["poker_agent_sdk"] = fake_sdk
sys.path.insert(0, os.path.join(HERE, "..", "bot"))
import agent  # noqa: E402
from fake_sdk import Action, Config, Legal, Seat, State  # noqa: E402

PLAYERS = 8
START_STACK = 2000
HANDS_PER_LEVEL = 20
HAND_CAP = 250
PAYOUTS = [50, 30, 20, 0, 0, 0, 0, 0]
# Default schedule from the first regional's starter kit README. Pittsburgh's
# may differ: the real bot reads blinds from the state, never from this list.
BLINDS = [(10, 20), (20, 40), (30, 60), (50, 100), (80, 160), (125, 250), (200, 400),
          (300, 600), (500, 1000), (800, 1600), (1200, 2400), (2000, 4000)]

DECK = [r + s for r in "23456789TJQKA" for s in "shdc"]
_RV = {c: i for i, c in enumerate("23456789TJQKA")}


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
    """Comparable strength of the best five-card hand among 5-7 cards."""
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


# -------------------------------------------------------- scripted opponents
class CheckOrFold(fake_sdk.Agent):
    def act(self, state, memory):
        if state.can("check"):
            return Action.check(), memory
        return Action.fold(), memory


class MinRaiser(fake_sdk.Agent):
    def act(self, state, memory):
        la = state.can("raise")
        if la:
            return Action.raise_to(la.min_amount), memory
        if state.can("call"):
            return Action.call(), memory
        return Action.check(), memory


class CallingStation(fake_sdk.Agent):
    def act(self, state, memory):
        if state.can("check"):
            return Action.check(), memory
        return Action.call(), memory


def _table_id_for(style_name):
    i = 0
    while agent.style_for(f"sim-{i}").name != style_name:
        i += 1
    return f"sim-{i}"


_OURS = agent.Agent()
BOTS = {  # label -> (bot, table ID it is shown)
    "baseline": (_OURS, _table_id_for("baseline")),
    "aggressive": (_OURS, _table_id_for("aggressive")),
    "check_or_fold": (CheckOrFold(), "sim"),
    "min_raiser": (MinRaiser(), "sim"),
    "calling_station": (CallingStation(), "sim"),
}

LINEUPS = {
    "head to head (4 baseline, 4 aggressive)":
        ["baseline"] * 4 + ["aggressive"] * 4,
    "against scripted bots (1 baseline, 1 aggressive, 2 of each scripted bot)":
        ["baseline", "aggressive"] + ["check_or_fold"] * 2 + ["min_raiser"] * 2
        + ["calling_station"] * 2,
}


# ----------------------------------------------------------------- one table
def play_table(rng, labels):
    n = PLAYERS
    labels = labels[:]
    rng.shuffle(labels)                       # random seats
    bots = [BOTS[lb][0] for lb in labels]
    configs = [Config(BOTS[lb][1]) for lb in labels]
    stacks = [START_STACK] * n
    alive = [True] * n
    memory = [b""] * n
    points = [0.0] * n
    fails = [0] * n
    next_place = n
    button = rng.randrange(n)
    hand = 0

    while hand < HAND_CAP and sum(alive) > 1:
        level = min(hand // HANDS_PER_LEVEL, len(BLINDS) - 1)
        sb, bb = BLINDS[level]
        button = (button + 1) % n
        while not alive[button]:
            button = (button + 1) % n
        before = stacks[:]
        _play_hand(rng, bots, configs, stacks, alive, memory, fails, button, sb, bb, hand)
        hand += 1
        # More chips at the start of the hand places higher.
        for i in sorted((i for i in range(n) if alive[i] and stacks[i] == 0),
                        key=lambda i: before[i]):
            alive[i] = False
            points[i] = PAYOUTS[next_place - 1]
            next_place -= 1

    assert sum(stacks) == n * START_STACK, "chips were created or lost"
    left = [i for i in range(n) if alive[i]]
    if len(left) == 1:
        points[left[0]] = PAYOUTS[0]
    else:                                     # hand cap: ICM split of what is left
        for i, e in zip(left, agent.icm([stacks[i] for i in left], PAYOUTS[:len(left)])):
            points[i] = e
    return labels, points, fails, hand


def _play_hand(rng, bots, configs, stacks, alive, memory, fails, button, sb, bb, hand):
    n = len(stacks)
    seats = [(button + k) % n for k in range(1, n + 1) if alive[(button + k) % n]]
    deck = DECK[:]
    rng.shuffle(deck)
    hole = {s: (deck.pop(), deck.pop()) for s in seats}
    contrib = dict.fromkeys(seats, 0)
    bets = dict.fromkeys(seats, 0)
    folded = set()
    board = []

    def pay(s, amount):
        a = min(amount, stacks[s])
        stacks[s] -= a
        bets[s] += a
        contrib[s] += a

    def ask(s, legal, to_call):
        seat_objs = [
            Seat(i, stacks[i], bets.get(i, 0),
                 "busted" if not alive[i] else "folded" if i in folded
                 else "all_in" if stacks[i] == 0 else "active")
            for i in range(n)]
        state = State(
            seat=s, cards=hole[s], board=tuple(board), pot=sum(contrib.values()),
            to_call=to_call, legal_actions=legal, history=(), phase="betting",
            events=(), seats=seat_objs, button=button, blinds=(sb, bb),
            hand_number=hand, players_remaining=sum(alive), bust_order=(),
            variant={}, config=configs[s], time_bank_ms=100)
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

    def betting(order, current, min_raise):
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
                if action.kind == "fold":
                    folded.add(s)
                elif action.kind == "call":
                    pay(s, to_call)
                elif action.kind == "raise":
                    size = action.amount - current
                    if size >= min_raise:
                        min_raise = size
                    pay(s, action.amount - bets[s])
                    current = action.amount
                    acted = {s}
            if not moved:
                return

    if len(seats) == 2:                       # heads-up: the button is the small blind
        sb_seat, bb_seat = seats[1], seats[0]
    else:
        sb_seat, bb_seat = seats[0], seats[1]
    pay(sb_seat, sb)
    pay(bb_seat, bb)
    k = seats.index(bb_seat)
    betting(seats[k + 1:] + seats[:k + 1], bb, bb)

    for deal in (3, 1, 1):
        if len(seats) - len(folded) <= 1:
            break
        for _ in range(deal):
            board.append(deck.pop())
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
    # Dead money: a player who folded after putting in more than any remaining
    # player (possible when a blind is posted all-in for less). It goes to the
    # winner of the last pot.
    stacks[winners[0]] += sum(c - min(c, prev) for c in contrib.values())


# -------------------------------------------------------------------- runner
def _chunk(job):
    name, seed, tables = job
    rng = random.Random(seed)
    rows = []          # per table: {label: mean points of that label's seats}
    fails = {}
    hands = capped = 0
    for _ in range(tables):
        labels, points, f, played = play_table(rng, LINEUPS[name])
        per = {}
        for lb, p, x in zip(labels, points, f):
            per.setdefault(lb, []).append(p)
            fails[lb] = fails.get(lb, 0) + x
        rows.append({lb: sum(v) / len(v) for lb, v in per.items()})
        hands += played
        capped += played >= HAND_CAP
    return rows, fails, hands, capped


def main():
    tables = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    workers = max(1, (os.cpu_count() or 2) - 1)
    per_job = max(1, tables // (workers * 4))
    print(f"Stand-in simulator: plain hold'em, {tables:,} tables per line-up. "
          f"Par is {sum(PAYOUTS) / PLAYERS} points per table.\n")
    with Pool(workers) as pool:
        for name in LINEUPS:
            t0 = time.time()
            jobs = [(name, 1000 + i, per_job) for i in range(math.ceil(tables / per_job))]
            rows, fails, hands, capped = [], {}, 0, 0
            for r, f, h, c in pool.imap_unordered(_chunk, jobs):
                rows += r
                hands += h
                capped += c
                for lb, x in f.items():
                    fails[lb] = fails.get(lb, 0) + x
            n = len(rows)
            print(f"{name}")
            print(f"  {n:,} tables in {time.time() - t0:.0f}s; average {hands / n:.0f} hands "
                  f"per table; {capped / n:.0%} reached the {HAND_CAP}-hand cap")
            for lb in sorted(rows[0], key=lambda lb: -sum(r[lb] for r in rows)):
                xs = [r[lb] for r in rows]
                mean = sum(xs) / n
                se = math.sqrt(sum((x - mean) ** 2 for x in xs) / (n - 1) / n)
                print(f"  {lb:16s} {mean:6.2f} points per table (+/- {2 * se:.2f}), "
                      f"failed decisions {fails.get(lb, 0)}")
            if "baseline" in rows[0] and "aggressive" in rows[0]:
                ds = [r["aggressive"] - r["baseline"] for r in rows]
                mean = sum(ds) / n
                se = math.sqrt(sum((d - mean) ** 2 for d in ds) / (n - 1) / n)
                verdict = ("clear" if abs(mean) > 2 * se else "within noise")
                print(f"  aggressive minus baseline: {mean:+.2f} (+/- {2 * se:.2f}) -> {verdict}")
            print()


if __name__ == "__main__":
    main()

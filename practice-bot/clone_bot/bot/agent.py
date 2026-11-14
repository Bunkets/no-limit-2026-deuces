"""Frequency-matched clone of the leading teams (Pluto, Team-050, Team-038,
Team-022, Team-024), built from their public actions in hand histories.

Preflop: our hand's percentile among all 3-card hands (equity3.json) is compared with the share of
hands the leaders continue with in the same situation (stack depth, players left, position,
price). Postflop: the same with a made-hand strength percentile across both boards.
Discard: dbp.py (a table-based choice; the leaders' discards are not visible in histories).
Every path falls back to check/fold; nothing here raises.
"""
import os

for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMBA_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import bisect
import gc
import itertools
import json

import poker_agent_sdk as sdk

import dbp

Action = sdk.Action
HERE = os.path.dirname(os.path.abspath(__file__))
RANKS = "23456789TJQKA"
_RV = {c: i for i, c in enumerate(RANKS)}
_DECK = [r + s for r in RANKS for s in "shdc"]
MINN = 120.0


def _load(name):
    with open(os.path.join(HERE, name)) as f:
        return json.load(f)


# ------------------------------------------------ preflop hand percentile (3 hole cards)
def _class_key(cards):
    order = sorted(cards, key=lambda c: -_RV[c[0]])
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


_PRE = {}
try:
    _d = _load("equity3.json")
    _cl = _d["classes"]
    _tot = float(sum(v["weight"] for v in _cl.values()))
    _info = {}
    _seen = 0.0
    for _k, _v in sorted(_cl.items(), key=lambda kv: -kv[1]["equity"]["3"]):
        _info[_k] = _seen / _tot
        _seen += _v["weight"]
    for _c in itertools.combinations(_DECK, 3):
        _PRE[tuple(sorted(_c))] = _info[_class_key(_c)]
except Exception:
    _PRE = {}

# ------------------------------------------------ situation tables measured from the leaders
TAB = {}
SIZE = {}
QT = {}
try:
    _t = _load("clone.json")
    TAB = _t["tab"]
    SIZE = _t["size"]
    QT = _load("strength_q.json")
except Exception:
    pass


def _val(rk):
    v = rk[0] * 1e8
    m = 15 ** 4
    for x in rk[1:6]:
        v += x * m
        m //= 15
    return v


def _strength(cards, boards):
    best = -1.0
    keeps = ((0, 1), (0, 2), (1, 2)) if len(cards) == 3 else ((0, 1),)
    for i, j in keeps:
        a, b = cards[i], cards[j]
        tot = 0.0
        for bd in boards:
            tot += _val(dbp.rank((a, b) + tuple(bd)))
        if tot > best:
            best = tot
    return best


def _better_share(street, s):
    arr = QT.get(str(street))
    if not arr:
        return 0.5
    i = bisect.bisect_right(arr, s)
    return 1.0 - i / float(len(arr))


# ------------------------------------------------ legal-action helpers
def _can(state, kind):
    try:
        return state.can(kind)
    except Exception:
        return None


def _fallback(state):
    if _can(state, "check") is not None:
        return Action.check()
    if _can(state, "fold") is not None:
        return Action.fold()
    first = state.legal_actions[0]
    return Action(first.kind, first.min_amount)


def _passive(state, call):
    if _can(state, "check") is not None:
        return Action.check()
    if call and _can(state, "call") is not None:
        return Action.call()
    return _fallback(state)


def _raise(state, total, call_ok=True):
    la = _can(state, "raise")
    if la is None:
        return _passive(state, call_ok)
    t = int(total)
    lo, hi = int(la.min_amount), int(la.max_amount)
    if t < lo:
        t = lo
    if t > hi:
        t = hi
    return Action.raise_to(t)


def _bb(state):
    try:
        return max(1, int(state.blinds.big_blind))
    except Exception:
        return 20


def _lookup(keys):
    for k in keys:
        v = TAB.get(k)
        if v is not None and v[0] >= MINN:
            return v
    return None


def _dbk(x):
    return 0 if x <= 8 else 1 if x <= 12 else 2 if x <= 20 else 3 if x <= 30 else 4 if x <= 50 else 5


def _abk(n):
    return 0 if n <= 2 else 1 if n <= 4 else 2 if n <= 6 else 3


def _median(name, default):
    v = SIZE.get(name)
    return v if v else default


def _decide_from(p, probs, state, size_fn, can_check):
    """probs = [n, fold, check, call, raise, shove]. p = share of hands that are better (0 = best)."""
    ps, pr, pc = probs[5], probs[4], probs[3]
    if p < ps:
        return "shove"
    if p < ps + pr:
        return "raise"
    if p < ps + pr + pc:
        return "call"
    return "pass"


# ------------------------------------------------ preflop
def _preflop(state):
    cards = tuple(state.cards)
    bb = _bb(state)
    me = state.seat
    my_stack = my_bet = 0
    top = 0
    alive = []
    for s in state.seats:
        if s.status != "busted":
            alive.append(s.seat)
        if s.seat == me:
            my_stack, my_bet = s.stack, s.bet
        elif s.bet > top:
            top = s.bet
    T = max(top, my_bet)
    s0 = my_stack + my_bet
    na = len(alive)
    btn = state.button
    order = [i for i in alive if i > btn] + [i for i in alive if i <= btn]
    pos = "EARLY"
    try:
        r = order.index(me)
        if na == 2:
            pos = "SB" if me == btn else "BB"
        elif r == 0:
            pos = "SB"
        elif r == 1:
            pos = "BB"
        elif r == na - 1:
            pos = "BTN"
        elif r == na - 2:
            pos = "CO"
    except ValueError:
        pass
    d = _dbk(s0 / float(bb))
    to_call = state.to_call
    if T <= bb:
        sit = "F"
        cost = 0
    else:
        f = to_call / float(max(1, my_stack))
        cost = 0 if f < 0.10 else 1 if f < 0.25 else 2 if f < 0.60 else 3
        sit = ("O" if my_bet > bb else "R") + str(cost)
    keys = ("0|%d|%d|%s|%s" % (d, _abk(na), pos, sit), "0|%d|%s|%s" % (d, pos, sit),
            "0|%d|%s" % (d, sit), "0|%s" % sit)
    probs = _lookup(keys)
    p = _PRE.get(tuple(sorted(cards)))
    if probs is None or p is None:
        return _passive(state, False)
    if sit[0] == "O":
        # We already raised, so our hand is from the top of our opening range, not a random hand:
        # measure it against that range (the leaders fold ~70% of their opens to a re-raise).
        fp = _lookup(("0|%d|%d|%s|F" % (d, _abk(na), pos), "0|%d|%s|F" % (d, pos), "0|%d|F" % d, "0|F"))
        if fp is not None:
            p = min(1.0, p / max(0.05, 1.25 * (fp[4] + fp[5])))
    act = _decide_from(p, probs, state, None, to_call == 0)
    if act == "shove":
        return _raise(state, 1 << 60)
    if act == "raise":
        if sit == "F":
            size = _median("open|%d" % d, 2.5) * bb
            return _raise(state, max(size, T + bb))
        ratio = _median("3b|%d" % cost, 2.7)
        return _raise(state, max(ratio * T, T + bb))
    if act == "call":
        return _passive(state, True)
    return _passive(state, False)


# ------------------------------------------------ postflop
def _postflop(state):
    cards = tuple(state.cards)
    boards = state.variant.get("boards") or (state.board,)
    n = len(boards[0])
    street = 1 if n == 3 else 2 if n == 4 else 3
    me = state.seat
    opp = 0
    my_bet = 0
    for s in state.seats:
        if s.seat == me:
            my_bet = s.bet
        elif s.status not in ("folded", "busted"):
            opp += 1
    hu = 1 if opp <= 1 else 0
    pot = max(1, state.pot)
    to_call = state.to_call
    if to_call == 0:
        sit = "C"
    else:
        r = to_call / float(pot)
        sit = "B%d" % (0 if r < 0.4 else 1 if r < 0.8 else 2)
    probs = _lookup(("%d|%d|%s" % (street, hu, sit), "%d|%s" % (street, sit)))
    if probs is None:
        return _passive(state, False)
    q = _better_share(street, _strength(cards, boards))
    if to_call == 0 and street > 1:
        q = q / (1.2 if street == 2 else 1.5)      # our hands are stronger by the turn and river: match the bet rate
    act = _decide_from(q, probs, state, None, to_call == 0)
    if act == "shove":
        return _raise(state, 1 << 60)
    if act == "raise":
        if to_call == 0:
            ratio = _median("bet|%d" % street, 0.6)
            return _raise(state, my_bet + ratio * pot)
        return _raise(state, my_bet + to_call + 0.75 * (pot + to_call))
    if act == "call":
        return _passive(state, True)
    return _passive(state, False)


def _discard(state):
    boards = state.variant.get("boards")
    i = dbp.choose_discard(tuple(state.cards), tuple(boards[0]), tuple(boards[1]))
    return Action("discard", cards=(i,))


class Agent(sdk.Agent):
    def act(self, state, memory):
        try:
            phase = getattr(state, "phase", "betting")
            if phase == "discard":
                return _discard(state), memory
            if phase != "betting":
                return _fallback(state), memory
            if len(state.board) == 0:
                return _preflop(state), memory
            return _postflop(state), memory
        except Exception:
            try:
                return _fallback(state), memory
            except Exception:
                return Action.fold(), memory


# warm-up: touch every path once, then freeze the collector
try:
    _strength(("As", "Ks", "Qh"), (("Ah", "9s", "6s", "2d"), ("Qd", "Jc", "8h", "3c")))
    dbp.choose_discard(("As", "Ks", "Qh"), ("Ah", "9s", "6s", "2d"), ("Qd", "Jc", "8h", "3c"))
except Exception:
    pass
gc.collect()
gc.freeze()

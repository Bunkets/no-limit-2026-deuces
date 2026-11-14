"""Practice bot shell for No Limit 2026.

Written BEFORE the starter kit was released, against the API described on the
tournament's getting-started page. Expect to adjust names once the real kit and
RULES.md are out; everything that depends on a guess is marked GUESS.

Design rules (all from the event's published limits):
  * act() never raises: any error falls back to check, else fold, else the
    first legal action at its minimum amount.
  * Every action is built from what state.can()/state.legal_actions offers.
    Raise totals are ints clamped into [min_amount, max_amount].
  * No work at decision time beyond lookups: tables are built at import.
  * Nothing is kept on self or in globals between calls; per-table state
    travels in the `memory` bytes with a fixed binary layout.
"""
import os

# One thread everywhere, set before any numeric library is imported.
for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
           "NUMBA_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_v, "1")

import gc
import itertools
import json
import struct
import zlib

import poker_agent_sdk as sdk

Action = sdk.Action

# GUESS: action kind names. The page lists event kinds fold/check/call/raise.
K_FOLD, K_CHECK, K_CALL, K_RAISE = "fold", "check", "call", "raise"

RANKS = "23456789TJQKA"
_RV = {c: i for i, c in enumerate(RANKS)}

# ---------------------------------------------------------------- tunables
# Two playing styles live in one bot. Each table is assigned one style from
# its table ID, for the whole table, so a round's hand histories show which
# style scored more against the real field. Fractions are "top X of starting
# hands" (0.10 = best 10%).
class Style:
    __slots__ = ("name", "push_fold_bb", "shove_max", "fold_to_shove", "called_discount",
                 "call_discount", "icm_margin",
                 "open_base", "open_late", "open_size_bb", "threebet", "flat_call",
                 "flat_max_stack", "bet_pot", "medium_call_pot", "stab_pot")

    def __init__(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)


# All-in decisions compare expected tournament points (ICM on the table's
# payouts) for folding against committing the stack. Their inputs:
#   fold_to_shove    assumed chance that EACH remaining opponent folds to our shove
#   called_discount  how much worse our win rate is when a shove gets called
#   call_discount    how much worse our win rate is against a raiser's hand
#                    than against a random hand
#   icm_margin       points of advantage required before committing
#   shove_max        never open-shove a hand outside this share, whatever the maths says
# The first three are guesses until measured from the field's hand histories.
STYLES = (
    Style(
        name="baseline",
        push_fold_bb=10,       # at or below this many big blinds: all-in or fold
        shove_max=0.55,
        fold_to_shove=0.80,
        called_discount=0.10,
        call_discount=0.08,
        icm_margin=0.2,
        open_base=0.10,        # deep stack, nobody raised: open-raise this share...
        open_late=0.20,        # ...plus up to this much more as the table shrinks
        open_size_bb=2.5,      # open-raise size in big blinds
        threebet=0.03,         # deep, facing a raise: re-raise with this share
        flat_call=0.10,        # deep, facing a raise: call with this share...
        flat_max_stack=0.10,   # ...if the call costs at most this share of our stack
        bet_pot=0.66,          # postflop value bet as a share of the pot
        medium_call_pot=0.34,  # one-pair hands call bets up to this share of the pot
        stab_pot=0.0,          # one-pair hands bet this share when checked to (0 = never)
    ),
    Style(
        name="aggressive",     # bets that the field folds too much
        push_fold_bb=12,
        shove_max=0.75,
        fold_to_shove=0.85,
        called_discount=0.10,
        call_discount=0.08,
        icm_margin=0.0,
        open_base=0.16,
        open_late=0.30,
        open_size_bb=2.5,
        threebet=0.05,
        flat_call=0.10,
        flat_max_stack=0.10,
        bet_pot=0.75,
        medium_call_pot=0.34,
        stab_pot=0.5,
    ),
)


def style_for(table_id):
    """Same table ID -> same style, in every process and on every run.
    (Python's built-in hash() is randomised per process, so it is not used.)
    Use this same function on hand histories to label each table's style."""
    try:
        return STYLES[zlib.crc32(str(table_id).encode()) % len(STYLES)]
    except Exception:
        return STYLES[0]


# ------------------------------------------------- preflop strength table
def _chen(hi, lo, suited):
    """Chen formula: a standard quick score for a two-card starting hand."""
    base = {12: 10.0, 11: 8.0, 10: 7.0, 9: 6.0}.get(hi, (hi + 2) / 2.0)
    if hi == lo:
        return max(base * 2, 5.0)
    s = base + (2.0 if suited else 0.0)
    gap = hi - lo - 1
    s -= (0, 1, 2, 4)[gap] if gap < 4 else 5
    if gap <= 1 and hi < 10:
        s += 1
    return s


def _build_pct():
    """table[(hi*13+lo)*2+suited] = share of all starting hands that are better."""
    rows = []
    for hi in range(13):
        for lo in range(hi + 1):
            if hi == lo:
                rows.append((_chen(hi, lo, False), 6, hi, lo, 0))
            else:
                rows.append((_chen(hi, lo, True), 4, hi, lo, 1))
                rows.append((_chen(hi, lo, False), 12, hi, lo, 0))
    rows.sort(key=lambda r: -r[0])
    table = [1.0] * (13 * 13 * 2)
    seen = 0
    for _score, weight, hi, lo, s in rows:
        table[(hi * 13 + lo) * 2 + s] = seen / 1326.0
        seen += weight
    return table


_PCT = _build_pct()


def preflop_pct(cards):
    """0.0 = best starting hand, 1.0 = worst. With more than two hole cards
    (some variants), uses the best two-card pairing among them."""
    best = 1.0
    n = len(cards)
    for i in range(n):
        ci = cards[i]
        for j in range(i + 1, n):
            cj = cards[j]
            a = _RV[ci[0]]
            b = _RV[cj[0]]
            if a < b:
                a, b = b, a
            p = _PCT[(a * 13 + b) * 2 + (1 if (a != b and ci[1] == cj[1]) else 0)]
            if p < best:
                best = p
    return best


# ------------------------------------------------ simulated equity tables
# Optional data files next to agent.py, written by pipeline/equity_gen.py:
#   equity2.json  two hole cards (standard hold'em)
#   equity3.json  three hole cards of which two play
# Each gives, per class of starting hand, the simulated win rate against 1..7
# random opponents. Without a file for the number of cards we hold, the bot
# falls back to the formula above.
_DECK = [r + s for r in RANKS for s in "shdc"]
_HANDS = {}   # hole cards -> (opponent counts, {sorted cards: (share better, win rates)})


def _class_key(cards):
    """Same naming as pipeline/equity_gen.py: ranks high to low, then the suit
    pattern with suits relabelled in order of appearance."""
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


def _load_equity(path):
    with open(path) as f:
        data = json.load(f)
    hole = int(data["meta"]["hole"])
    classes = data["classes"]
    opps = sorted(int(k) for k in next(iter(classes.values()))["equity"])
    ref = str(3 if 3 in opps else opps[0])
    total = float(sum(v["weight"] for v in classes.values()))
    info = {}
    seen = 0
    for key, v in sorted(classes.items(), key=lambda kv: -kv[1]["equity"][ref]):
        info[key] = (seen / total, tuple(v["equity"][str(n)] for n in opps))
        seen += v["weight"]
    table = {}
    for combo in itertools.combinations(_DECK, hole):
        table[tuple(sorted(combo))] = info[_class_key(combo)]
    _HANDS[hole] = (opps, table)


for _name in ("equity2.json", "equity3.json"):
    try:
        _load_equity(os.path.join(os.path.dirname(os.path.abspath(__file__)), _name))
    except Exception:
        pass          # no table for that hand size: the formula is used instead


def hand_strength(cards, n_opp):
    """Returns (share of starting hands that are better, win rate against
    n_opp random hands) for our hole cards."""
    t = _HANDS.get(len(cards))
    if t is not None:
        info = t[1].get(tuple(sorted(cards)))
        if info is not None:
            opps = t[0]
            i = 0
            last = len(opps) - 1
            while i < last and opps[i] < n_opp:
                i += 1
            return info[0], info[1][i]
    p = preflop_pct(cards)                    # formula fallback, rough win rates
    eq = 0.85 - 0.55 * p
    if n_opp > 1:
        eq = eq ** (0.75 * n_opp + 0.25)
    return p, eq


# ---------------------------------------------------- made-hand category
def _has_straight(present):
    run = 1 if present[12] else 0          # ace plays low
    for r in range(13):
        if present[r]:
            run += 1
            if run >= 5:
                return True
        else:
            run = 0
    return False


def category(cards):
    """Best made-hand category from any number of cards:
    0 high card, 1 pair, 2 two pair, 3 trips, 4 straight, 5 flush,
    6 full house, 7 quads, 8 straight flush."""
    counts = [0] * 13
    by_suit = {}
    for c in cards:
        r = _RV[c[0]]
        counts[r] += 1
        by_suit.setdefault(c[1], []).append(r)
    flush = False
    for ranks in by_suit.values():
        if len(ranks) >= 5:
            flush = True
            present = [False] * 13
            for r in ranks:
                present[r] = True
            if _has_straight(present):
                return 8
    pairs = trips = 0
    for n in counts:
        if n == 4:
            return 7
        if n == 3:
            trips += 1
        elif n == 2:
            pairs += 1
    if trips >= 2 or (trips and pairs):
        return 6
    if flush:
        return 5
    if _has_straight([n > 0 for n in counts]):
        return 4
    if trips:
        return 3
    if pairs >= 2:
        return 2
    return 1 if pairs else 0


# ------------------------------------------------------------------- ICM
def icm(stacks, payouts):
    """Independent Chip Model: expected payout for each stack.
    Not wired into decisions yet; use it for all-in calls once the variant's
    equities are known. 8 players x 3 paid places is ~336 terms."""
    n = len(stacks)
    eq = [0.0] * n
    places = len(payouts)
    while places and not payouts[places - 1]:
        places -= 1

    def rec(alive, total, prob, place):
        if place >= places or total <= 0:
            return
        pay = payouts[place]
        for k, i in enumerate(alive):
            s = stacks[i]
            if s <= 0:
                continue
            p = prob * s / total
            eq[i] += p * pay
            rec(alive[:k] + alive[k + 1:], total - s, p, place + 1)

    rec(tuple(range(n)), float(sum(s for s in stacks if s > 0)), 1.0, 0)
    return eq


def icm_one(stacks, i, payouts):
    """Expected payout of player i only: the fast version used in decisions.
    Exact for the first three paid places; any further places are approximated."""
    s = stacks[i]
    places = len(payouts)
    if s <= 0 or places == 0:
        return 0.0
    total = 0.0
    for x in stacks:
        if x > 0:
            total += x
    p1 = s / total
    ev = p1 * payouts[0]
    if places == 1:
        return ev
    third = places >= 3
    p2 = p3 = 0.0
    for j, sj in enumerate(stacks):
        if j == i or sj <= 0:
            continue
        rest = total - sj
        if rest <= 0:
            continue
        pj = sj / total
        p2 += pj * s / rest
        if third:
            for k, sk in enumerate(stacks):
                if k == i or k == j or sk <= 0:
                    continue
                rest2 = rest - sk
                if rest2 > 0:
                    p3 += pj * (sk / rest) * s / rest2
    ev += p2 * payouts[1]
    if third:
        ev += p3 * payouts[2]
        if places > 3:
            tail = sum(payouts[3:])
            if tail:
                left = 1.0 - p1 - p2 - p3
                if left > 0:
                    ev += left * tail / (places - 3)
    return ev


# ------------------------------------------------------- legal-action layer
def _can(state, kind):
    try:
        return state.can(kind)
    except Exception:
        return None


def _fallback(state):
    """The same choice the engine makes for a failed decision, but made by us
    so it is never counted as a failure."""
    if _can(state, K_CHECK) is not None:
        return Action.check()
    if _can(state, K_FOLD) is not None:
        return Action.fold()
    first = state.legal_actions[0]
    return Action(first.kind, first.min_amount)


def _passive(state, want_call):
    if _can(state, K_CHECK) is not None:
        return Action.check()
    if want_call and _can(state, K_CALL) is not None:
        return Action.call()
    return _fallback(state)


def _raise(state, total):
    """Raise to `total` (whole bet this betting round), clamped to the legal
    range. If raising is not offered, call or check instead."""
    la = _can(state, K_RAISE)
    if la is None:
        return _passive(state, True)
    lo = int(la.min_amount)
    hi = int(la.max_amount)
    t = int(total)
    if t < lo:
        t = lo
    if t > hi:
        t = hi
    return Action.raise_to(t)


# ----------------------------------------------------------- state helpers
def _big_blind(state):
    # GUESS: shape of state.blinds. Accepts a number, a pair, a dict or an object.
    b = getattr(state, "blinds", None)
    try:
        if isinstance(b, dict):
            vals = [v for v in b.values() if isinstance(v, (int, float))]
        elif isinstance(b, (list, tuple)):
            vals = [v for v in b if isinstance(v, (int, float))]
        elif isinstance(b, (int, float)):
            vals = [b]
        else:
            vals = [getattr(b, n) for n in ("big_blind", "bb", "big")
                    if isinstance(getattr(b, n, None), (int, float))]
        m = max(vals) if vals else 0
    except Exception:
        m = 0
    return m if m > 0 else 20


def _table(state):
    """Returns (my stack, my bet this round, players still in the tournament)."""
    me = state.seat
    stack = bet = 0
    alive = 0
    for s in state.seats:
        if s.status != "busted":
            alive += 1
        if s.seat == me:
            stack = s.stack
            bet = s.bet
    return stack, bet, alive


def _scan(state):
    """Other players' chips, for all-in decisions. Returns:
      n_top    how many others have matched the highest bet (the hands we face)
      behind   how many others are still in the hand with chips left
      vstack   chips behind of the main opponent (highest bet, then biggest stack)
      others   stacks of every other player still in the tournament
      n_alive  players still in the tournament, including us"""
    me = state.seat
    top = -1
    n_top = behind = 0
    vstack = 0
    vseat = None
    n_alive = 0
    rows = []
    for s in state.seats:
        status = s.status
        if status == "busted":
            continue
        n_alive += 1
        if s.seat == me:
            continue
        rows.append(s)
        if status == "folded":
            continue
        if s.stack > 0:
            behind += 1
        b = s.bet
        if b > top:
            top = b
            n_top = 1
            vseat = s.seat
            vstack = s.stack
        elif b == top:
            n_top += 1
            if s.stack > vstack:
                vseat = s.seat
                vstack = s.stack
    others = [s.stack for s in rows if s.seat != vseat and s.stack > 0]
    return n_top, behind, vstack, others, n_alive


def _allin_ev(payouts, n_alive, stack, to_call, pot, vstack, others, eq, fold_prob):
    """Expected tournament points for (folding, putting our whole stack in).
    Models one opponent: the one with the most chips committed. `eq` is our
    chance of winning if the chips go in; `fold_prob` is the chance everyone
    folds to our shove (0 when we are calling)."""
    if to_call > stack:
        to_call = stack
    extra = stack - to_call                  # what we raise on top of the call...
    if extra > vstack:
        extra = vstack                       # ...that the opponent can still match
    if eq < 0.0:
        eq = 0.0
    elif eq > 1.0:
        eq = 1.0
    bust = payouts[n_alive - 1] if 0 < n_alive <= len(payouts) else 0.0

    def ev(mine, theirs):
        if mine <= 0:
            return bust
        stacks = [mine]
        if theirs > 0:
            stacks.append(theirs)
        stacks.extend(others)
        return icm_one(stacks, 0, payouts[:len(stacks)])

    commit = (eq * ev(stack + pot + extra, vstack - extra)
              + (1.0 - eq) * ev(stack - to_call - extra, vstack + pot + to_call + extra))
    if fold_prob > 0:
        commit = fold_prob * ev(stack + pot, vstack) + (1.0 - fold_prob) * commit
    return ev(stack, vstack + pot), commit


# ---------------------------------------------------------------- strategy
def _decide(state, st):
    # A variant may add phases (discard, auction...). Until there is real
    # logic for them, take the automatic choice.
    if getattr(state, "phase", "betting") != "betting":
        return _fallback(state)

    cards = state.cards
    board = state.board or ()
    bb = _big_blind(state)
    stack, my_bet, alive = _table(state)
    to_call = state.to_call
    pot = state.pot

    if len(board) == 0:
        late = (8 - alive) / 6.0                 # 0 at a full table, 1 heads-up
        if late < 0.0:
            late = 0.0
        if state.button == state.seat:
            late += 0.3
        if late > 1.0:
            late = 1.0
        unraised = to_call + my_bet <= bb
        short = stack <= st.push_fold_bb * bb
        payouts = state.config.payouts

        if unraised:
            p, eq = hand_strength(cards, 1)
            if short:                            # first in and short: all-in or fold
                if p < st.shove_max:
                    n_top, behind, vstack, others, n_alive = _scan(state)
                    ev_fold, ev_in = _allin_ev(
                        payouts, n_alive, stack, to_call, pot, vstack, others,
                        eq - st.called_discount, st.fold_to_shove ** behind)
                    if ev_in > ev_fold + st.icm_margin:
                        return _raise(state, 1 << 60)
                return _passive(state, False)
            if p < st.open_base + st.open_late * late:   # deep: raise or fold, no limping
                return _raise(state, st.open_size_bb * bb)
            return _passive(state, False)

        # Facing a raise.
        n_top, behind, vstack, others, n_alive = _scan(state)
        p, eq = hand_strength(cards, n_top if n_top > 0 else 1)
        reraise_to = my_bet + 3 * to_call
        # Calling this much, or re-raising to this much, is an all-in in practice:
        # decide it on tournament points, not on hand rank alone.
        committing = (short or to_call >= 0.35 * stack
                      or (p < st.threebet and reraise_to - my_bet >= 0.4 * stack))
        if committing:
            ev_fold, ev_in = _allin_ev(
                payouts, n_alive, stack, to_call, pot, vstack, others,
                eq - st.call_discount, 0.0)
            if ev_in > ev_fold + st.icm_margin:
                return _raise(state, 1 << 60)
            return _passive(state, False)
        if p < st.threebet:
            return _raise(state, reraise_to)
        if p < st.flat_call and to_call <= st.flat_max_stack * stack:
            return _passive(state, True)
        return _passive(state, False)

    # Postflop: how much do our hole cards improve on the board alone?
    mine = category(list(cards) + list(board))
    shared = category(board)
    if mine >= 2 and mine > shared:              # two pair or better, using our cards
        return _raise(state, my_bet + to_call + st.bet_pot * (pot + to_call))
    if mine > shared:                            # one pair using our cards
        if to_call == 0 and st.stab_pot > 0:
            return _raise(state, my_bet + st.stab_pot * pot)
        if to_call <= st.medium_call_pot * pot:
            return _passive(state, True)
        return _passive(state, False)
    return _passive(state, False)


# ------------------------------------------------------------------ memory
_MEM = struct.Struct("<BI")     # layout version, decisions made at this table
_MEM_VERSION = 1


def _load(memory):
    try:
        if memory and len(memory) == _MEM.size:
            version, decisions = _MEM.unpack(memory)
            if version == _MEM_VERSION:
                return decisions
    except Exception:
        pass
    return 0


class Agent(sdk.Agent):
    def act(self, state, memory):
        try:
            decisions = _load(memory)
            action = _decide(state, style_for(state.config.table_id))
            return action, _MEM.pack(_MEM_VERSION, (decisions + 1) & 0xFFFFFFFF)
        except Exception:
            keep = memory if isinstance(memory, (bytes, bytearray)) else b""
            try:
                return _fallback(state), keep
            except Exception:
                return Action.fold(), keep


# ------------------------------------------------- import-time warm-up
# Runs once before the host forks its copies: touch every code path, then
# freeze the garbage collector so no full collection lands inside a decision.
preflop_pct(("As", "Kd", "7c"))
category(("As", "Kd", "7c", "7h", "2s", "9s", "Ts"))
icm([2000] * 8, [50, 30, 20])
icm_one([2000] * 8, 0, [50, 30, 20, 0, 0, 0, 0, 0])
hand_strength(("As", "Kd"), 3)
hand_strength(("As", "Kd", "7c"), 3)
_allin_ev([50, 30, 20], 8, 400, 200, 330, 1800, [2000] * 6, 0.5, 0.3)
style_for("warm-up")
gc.collect()
gc.freeze()

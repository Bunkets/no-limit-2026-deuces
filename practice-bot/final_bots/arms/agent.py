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
    __slots__ = ("name", "push_fold_bb", "shove_max", "shove_max_measured", "fold_to_shove",
                 "caller_top", "raiser_top", "called_discount", "call_discount", "icm_margin",
                 "fold_to_open", "steal_start", "steal_full",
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
#   shove_max_measured  the same cap once field.json supplies a measured fold rate
#   caller_top       assumed range of a player who calls our shove: their best x% of hands
#   raiser_top       assumed range of a player whose big (not all-in) raise we face
# With two hole cards the win rate when the chips go in is looked up against the
# opponent's range (ranges2.json); the two discounts are only the fallback for
# other hand sizes. A field.json next to this file replaces the guesses with
# rates measured from hand histories (pipeline/field_model.py).
STYLES = (
    Style(
        name="baseline",
        push_fold_bb=10,       # at or below this many big blinds: all-in or fold
        shove_max=0.55,
        shove_max_measured=0.90,
        fold_to_shove=0.80,
        caller_top=20.0,
        raiser_top=12.0,
        called_discount=0.14,
        call_discount=0.14,
        icm_margin=0.1,
        # Stealing: the bot estimates the chance that everyone left folds to a
        # raise from each seat's record at this table (starting from
        # fold_to_open and updated as seats fold or do not). At steal_start it
        # begins opening more hands; at steal_full it opens any two cards.
        fold_to_open=0.75,
        steal_start=0.62,
        steal_full=0.82,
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
        shove_max_measured=1.0,
        fold_to_shove=0.85,
        caller_top=15.0,
        raiser_top=12.0,
        called_discount=0.14,
        call_discount=0.14,
        icm_margin=0.0,
        fold_to_open=0.78,
        steal_start=0.55,
        steal_full=0.75,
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


def _derive(base, name, **changes):
    kw = {k: getattr(base, k) for k in Style.__slots__}
    kw.update(changes)
    kw["name"] = name
    return Style(**kw)


# Third arm: the simulation lab's biggest lever, opening far more hands. It
# only pays if the real field folds to raises as often as the lab's invented
# opponents did, which is exactly what running it as an arm will measure.
STYLES = STYLES + (
    _derive(STYLES[1], "wide", open_base=0.40, open_late=0.50, open_size_bb=2.0,
            push_fold_bb=14, shove_max=0.80, steal_start=0.50, steal_full=0.70),
)


def style_for(table_id):
    return STYLES[0]   # baseline only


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
try:                                    # exact hand ranks for the discard; optional
    import eval7 as _e7
    _E7 = {n: _e7.Card(n) for n in _DECK}
except Exception:
    _e7 = None
    _E7 = {}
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
        halves = None
        if "scoop" in v and "zero" in v:     # several boards: chance of winning only part
            halves = tuple(max(0.0, 1.0 - v["scoop"][str(n)] - v["zero"][str(n)]) for n in opps)
        info[key] = (seen / total, tuple(v["equity"][str(n)] for n in opps), halves)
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


def split_prob(cards, n_opp):
    """Chance that an all-in ends with us winning only part of the pot (one
    board of two). 0 when the table has no such figure (single-board games)."""
    t = _HANDS.get(len(cards))
    if t is not None:
        info = t[1].get(tuple(sorted(cards)))
        if info is not None and info[2] is not None:
            opps = t[0]
            i = 0
            last = len(opps) - 1
            while i < last and opps[i] < n_opp:
                i += 1
            return info[2][i]
    return 0.0


# ------------------------------------------- win rate against a range of hands
# ranges2.json: for each two-card class, the win rate against ONE opponent who
# holds their best x% of starting hands, for x in the file's grid. This is what
# matters when chips go in: a caller or shover does not hold a random hand.
_RANGE_GRID = ()
_VS_RANGE = {}


def _load_ranges(path):
    with open(path) as f:
        data = json.load(f)
    grid = tuple(float(x) for x in data["grid"])
    eq = data["eq"]
    table = {}
    for combo in itertools.combinations(_DECK, 2):
        table[tuple(sorted(combo))] = tuple(eq[_class_key(combo)])
    return grid, table


try:
    _RANGE_GRID, _VS_RANGE = _load_ranges(
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "ranges2.json"))
except Exception:
    pass


def eq_vs_range(cards, top_pct, fallback):
    """Win rate against one opponent holding their best `top_pct` percent of
    hands. Returns `fallback` when there is no table for this many hole cards."""
    if len(cards) != 2:
        return fallback
    row = _VS_RANGE.get(tuple(sorted(cards)))
    if row is None:
        return fallback
    g = _RANGE_GRID
    if top_pct <= g[0]:
        return row[0]
    for i in range(1, len(g)):
        if top_pct <= g[i]:
            lo = g[i - 1]
            return row[i - 1] + (row[i] - row[i - 1]) * (top_pct - lo) / (g[i] - lo)
    return row[-1]


# ------------------------------------------------ measured field behaviour
# field.json (optional, schema in pipeline/FIELD_MODEL.md) holds rates measured
# from hand histories. Only well-sampled numbers are used; everything else
# keeps the Style defaults.
_DEPTH_KEYS = ((5, "<=5"), (8, "<=8"), (12, "<=12"), (20, "<=20"))
_SHOVER_DEFAULT = {"<=5": 60.0, "<=8": 45.0, "<=12": 30.0, "<=20": 18.0, ">20": 8.0}
_F_ALLFOLD = {}     # opponents behind -> chance everyone folds to a first-in shove
_F_FOLD1 = {}       # shover's stack bucket (or "overall") -> chance ONE opponent folds
_F_CALLER = {}      # stack bucket -> callers' range, as their best x% of hands
_F_SHOVER = {}      # stack bucket -> shovers' range, as their best x% of hands
_F_OPEN = []        # [chance ONE opponent folds to a first-in raise], when measured
_STEAL_K = 8.0      # weight of the field-wide rate against a seat's own record


def _depth_key(big_blinds):
    for limit, key in _DEPTH_KEYS:
        if big_blinds <= limit:
            return key
    return ">20"


def _apply_field(d, prior=0.80, prior_weight=200):
    """Loads a field model. Raises on a bad file; the caller ignores it then."""
    if d.get("schema_version") != 1:
        raise ValueError("unknown field.json schema")
    allfold, fold1, caller, shover = {}, {}, {}, {}
    fts = d.get("fold_to_shove") or {}
    for k, r in (fts.get("all_fold_by_opponents_behind") or {}).items():
        if r and r.get("den", 0) >= 30:
            allfold[int(k)] = (float(r["num"]), float(r["den"]))
    rows = dict(fts.get("by_shover_stack_bb") or {})
    rows["overall"] = fts.get("overall")
    for k, r in rows.items():
        if r and r.get("den", 0) >= 300:      # soften small samples toward the prior
            fold1[k] = (r["num"] + prior_weight * prior) / (r["den"] + prior_weight)
    for src, dst, by in ((d.get("call_range"), caller, "by_effective_stack_bb"),
                         (d.get("shove_range"), shover, "by_shover_stack_bb")):
        if not src or src.get("flags"):       # flagged (e.g. kept two of three cards): skip
            continue
        for k, s in (src.get(by) or {}).items():
            if s and s.get("n", 0) >= 100 and s.get("median") is not None:
                # a range of "best x%" has median percentile x/2
                dst[k] = min(100.0, max(3.0, 200.0 * s["median"]))
    _F_ALLFOLD.clear(); _F_ALLFOLD.update(allfold)
    _F_FOLD1.clear(); _F_FOLD1.update(fold1)
    _F_CALLER.clear(); _F_CALLER.update(caller)
    _F_SHOVER.clear(); _F_SHOVER.update(shover)
    del _F_OPEN[:]
    r = (d.get("fold_to_open") or {}).get("overall")
    if r and r.get("den", 0) >= 300 and r.get("p") is not None:
        _F_OPEN.append(float(r["p"]))


try:
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "field.json")) as _f:
        _apply_field(json.load(_f))
except Exception:
    pass          # no field model yet: Style defaults apply


def _fold_prob(st, behind, depth_key):
    """(chance everyone folds to our first-in shove, whether it was measured)."""
    if behind <= 0:
        return 0.0, False                     # nobody left who can fold (e.g. a blind is all-in)
    p1 = _F_FOLD1.get(depth_key)
    if p1 is None:
        p1 = _F_FOLD1.get("overall")
    measured = p1 is not None
    power = (p1 if measured else st.fold_to_shove) ** behind
    row = _F_ALLFOLD.get(behind)
    if row is None:
        return power, measured
    # Direct "everyone folded" rate for this many opponents, pulled toward the
    # per-opponent estimate when the sample is small (weight of 100 shoves).
    return (row[0] + 100.0 * power) / (row[1] + 100.0), True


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


def _scan(state, cap=1 << 60):
    """Other players' chips, for all-in decisions. `cap` is our stack plus our bet.
    Returns:
      n_top    how many others have matched the highest bet (the hands we face)
      behind   how many others are still in the hand with chips left
      vstack   chips behind of the main opponent (highest bet, then biggest stack)
      others   stacks of every other player still in the tournament
      n_alive  players still in the tournament, including us
      top      the highest bet among the others
      excess   chips the others have bet beyond `cap`: they sit in the pot but we
               cannot win them (summed over every opponent, not just the main one)"""
    me = state.seat
    top = -1
    n_top = behind = 0
    excess = 0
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
        if b > cap:
            excess += b - cap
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
    return n_top, behind, vstack, others, n_alive, (top if top > 0 else 0), excess


def _allin_ev(payouts, n_alive, stack, to_call, pot, vstack, others, eq, fold_prob,
              uncalled=0, half=0.0):
    """Expected tournament points for (folding, putting our whole stack in).
    Models one opponent: the one with the most chips committed. `eq` is our
    chance of winning if the chips go in; `fold_prob` is the chance everyone
    folds to our shove (0 when we are calling). `uncalled` is the part of the
    opponent's bet we cannot match: it sits in `pot` but goes back to them."""
    if to_call > stack:
        to_call = stack
    if uncalled < 0:
        uncalled = 0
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

    # `half` is the chance of a split result (we win one board of two): each
    # side then takes half of the contested pot. `eq` is our average pot share,
    # so the chance of winning everything is eq - half/2.
    if half > 0.0:
        if half > 2.0 * eq:
            half = 2.0 * eq
        if half > 2.0 * (1.0 - eq):
            half = 2.0 * (1.0 - eq)
    else:
        half = 0.0
    win_all = eq - half / 2.0
    commit = (win_all * ev(stack + pot - uncalled + extra, vstack + uncalled - extra)
              + (1.0 - win_all - half) * ev(stack - to_call - extra, vstack + pot + to_call + extra))
    if half > 0.0:
        contested = (pot - uncalled + to_call + 2 * extra) / 2.0
        commit += half * ev(stack - to_call - extra + contested,
                            vstack + uncalled - extra + contested)
    if fold_prob > 0:
        commit = fold_prob * ev(stack + pot, vstack) + (1.0 - fold_prob) * commit
    return ev(stack, vstack + pot), commit


# ------------------------------------------------- two boards and the discard
def _boards(state, first):
    """Both boards when the variant has them, else just the usual one."""
    try:
        v = state.variant
        bs = v.get("boards") if v else None
        if bs:
            return [tuple(b) for b in bs]
    except Exception:
        pass
    return [tuple(first)] if first else []


def _keep_value(kept, board):
    """How good `kept` hole cards are on one board with one card to come:
    the made hand (0 = high card ... 8 = straight flush, plus a fraction for
    rank within the type) plus the chance-weighted value of flush and straight
    draws."""
    cards = kept + board
    cat = category(cards)
    if _e7 is not None and 5 <= len(cards) <= 7:
        v = _e7.evaluate([_E7[c] for c in cards]) / 16777216.0
    else:
        v = cat + max(_RV[c[0]] for c in kept) / 100.0
    if cat < 5:                                  # four to a flush using a kept card
        for k in kept:
            n = 0
            for c in cards:
                if c[1] == k[1]:
                    n += 1
            if n == 4:
                v += 0.20 * (5 - cat)
                break
    if cat < 4:                                  # ranks that would complete a straight
        present = [False] * 13
        for c in cards:
            present[_RV[c[0]]] = True
        outs = 0
        for r in range(13):
            if not present[r]:
                present[r] = True
                if _has_straight(present):
                    outs += 1
                present[r] = False
        if outs >= 2:
            v += 0.17 * (4 - cat)
        elif outs == 1:
            v += 0.09 * (4 - cat)
    return v


def _discard(state):
    """Throw away the hole card whose removal leaves the best two cards
    across both boards (each board is half the pot)."""
    if _can(state, "discard") is None:
        return _fallback(state)
    cards = list(state.cards)
    n = len(cards)
    if n < 2:
        return _fallback(state)
    boards = [list(b) for b in _boards(state, state.board or ()) if len(b) >= 3]
    best_i, best_v = 0, -1.0
    for i in range(n):
        kept = cards[:i] + cards[i + 1:]
        if boards:
            v = 0.0
            for b in boards:
                v += _keep_value(kept, b)
        else:
            v = sum(_RV[c[0]] for c in kept)
        if v > best_v:
            best_i, best_v = i, v
    return Action("discard", cards=(best_i,))


# Facing an all-in with at most SHORT_CALL_BB big blinds: win-rate discount used
# instead of the style's call_discount (0.14, a hold'em figure).
SHORT_CALL_BB = 12
SHORT_CALL_DISCOUNT = 0.05


# ---------------------------------------------------------------- strategy
def _decide(state, st, obs=None):
    # A variant may add phases (discard, auction...). Until there is real
    # logic for them, take the automatic choice.
    phase = getattr(state, "phase", "betting")
    if phase == "discard":
        return _discard(state)
    if phase != "betting":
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

        lead = (st is LEADER or st is LEADER_PLUS or st is LEADER_MAX)
        li = _lidx(alive)
        plus = st is LEADER_PLUS or st is LEADER_MAX
        mx = st is LEADER_MAX
        if lead and unraised:
            p, eq = hand_strength(cards, 1)
            if stack <= (LP_OPEN_SHOVE_BB[li] if plus else 12) * bb:   # short: shove or fold at the leaders' rate
                if p < (LM_SHOVE if mx else L_SHOVE)[li]:
                    return _raise(state, 1 << 60)
                return _passive(state, False)
        if unraised:
            p, eq = hand_strength(cards, 1)
            if short:                            # first in and short: all-in or fold
                n_top, behind, vstack, others, n_alive, top, excess = _scan(state, stack + my_bet)
                depth = _depth_key((stack + my_bet) / bb)
                fold_prob, measured = _fold_prob(st, behind, depth)
                if p < (st.shove_max_measured if measured else st.shove_max):
                    eq_called = eq_vs_range(cards, _F_CALLER.get(depth, st.caller_top),
                                            eq - st.called_discount)
                    ev_fold, ev_in = _allin_ev(
                        payouts, n_alive, stack, to_call, pot, vstack, others,
                        eq_called, fold_prob, excess, split_prob(cards, 1))
                    if ev_in > ev_fold + st.icm_margin:
                        return _raise(state, 1 << 60)
                return _passive(state, False)
            limit = st.open_base + st.open_late * late   # deep: raise or fold, no limping
            size = st.open_size_bb
            if st.steal_full > 0:
                # Chance that every opponent still in the hand folds to a raise,
                # from each seat's record at this table.
                m = _F_OPEN[0] if _F_OPEN else st.fold_to_open
                everyone = 1.0
                me = state.seat
                for s in state.seats:
                    if s.seat != me and s.status == "active":
                        folds = opps = 0
                        if obs is not None and type(s.seat) is int and 0 <= s.seat < 8:
                            opps = obs[2 * s.seat]
                            folds = obs[2 * s.seat + 1]
                        everyone *= (_STEAL_K * m + folds) / (_STEAL_K + opps)
                if everyone >= st.steal_full:
                    limit = 1.0
                    size = 2.0
                elif everyone > st.steal_start:
                    wider = (everyone - st.steal_start) / (st.steal_full - st.steal_start)
                    if wider > limit:
                        limit = wider
                        size = 2.0
            if lead and limit < L_OPEN[li]:
                limit = L_OPEN[li]
            if p < limit:
                return _raise(state, size * bb)
            return _passive(state, False)

        # Facing a raise.
        if lead:
            n_top, behind, vstack, others, n_alive, top, excess = _scan(state, stack + my_bet)
            p, eq = hand_strength(cards, 1)
            is_short = stack + my_bet <= 12 * bb
            deep = (stack + my_bet) > 25 * bb
            if vstack <= 0 or to_call >= 0.5 * stack:        # an all-in, or as good as one
                limit = (L_CALL_AI_SHORT if is_short else L_CALL_AI_DEEP)[li]
                if deep and limit > L_DEEP_CALL[li]:
                    limit = L_DEEP_CALL[li]          # deep stack: only the very best hands call it off
                if p < limit:
                    if vstack <= 0 and to_call < stack:
                        return _passive(state, True)
                    return _raise(state, 1 << 60)
                return _passive(state, False)
            total_bb = (stack + my_bet) / bb
            if (plus and my_bet <= bb and top <= 4.5 * bb and 8 < total_bb <= 40
                    and p < ((LM_RS_MID if mx else LP_RS_MID) if total_bb <= 25
                             else (LM_RS_DEEP if mx else LP_RS_DEEP))[li]):
                return _raise(state, 1 << 60)    # one ordinary open raise ahead of us: shove
            if is_short:
                if p < L_RESHOVE[li]:
                    return _raise(state, 1 << 60)
                return _passive(state, False)
            limit = L_RERAISE[li]
            if my_bet > 2 * bb:                  # we already raised and were re-raised:
                limit *= 0.35                    # only the top of our range goes on
                if deep and limit > L_DEEP_CALL[li]:
                    limit = L_DEEP_CALL[li]
            if p < limit:
                target = my_bet + 3 * to_call
                if target - my_bet >= 0.4 * stack:
                    return _raise(state, 1 << 60)
                return _raise(state, target)
            return _passive(state, False)
        n_top, behind, vstack, others, n_alive, top, excess = _scan(state, stack + my_bet)
        p, eq = hand_strength(cards, n_top if n_top > 0 else 1)
        reraise_to = my_bet + 3 * to_call
        # Calling this much, or re-raising to this much, is an all-in in practice:
        # decide it on tournament points, not on hand rank alone.
        committing = (short or to_call >= 0.35 * stack
                      or (p < st.threebet and reraise_to - my_bet >= 0.4 * stack))
        if committing:
            disc = st.call_discount
            margin = st.icm_margin
            if stack + my_bet <= SHORT_CALL_BB * bb:
                disc = SHORT_CALL_DISCOUNT       # short, facing any raise (practice 5: biggest leak)
                margin = 0.0
            eq_in = eq - disc                    # several opponents, or no range table
            if n_top <= 1:
                if vstack <= 0:                  # they are all-in: use a shover's range
                    vkey = _depth_key(top / bb)
                    their_top = _F_SHOVER.get(vkey, _SHOVER_DEFAULT[vkey])
                else:
                    their_top = st.raiser_top
                eq_in = eq_vs_range(cards, their_top, eq_in)
            ev_fold, ev_in = _allin_ev(
                payouts, n_alive, stack, to_call, pot, vstack, others,
                eq_in, 0.0, excess, split_prob(cards, n_top if n_top > 0 else 1))
            if ev_in > ev_fold + margin:
                if vstack <= 0 and to_call < stack:
                    return _passive(state, True)   # they are all-in for less: just call
                return _raise(state, 1 << 60)
            return _passive(state, False)
        if p < st.threebet:
            return _raise(state, reraise_to)
        fc, cap = st.flat_call, st.flat_max_stack
        if bb > 0 and stack <= 20 * bb:          # short: defend the blinds more (round 1 data)
            fc, cap = 0.35, 0.2
        elif bb > 0 and stack <= 30 * bb:
            fc, cap = 0.2, 0.15
        if p < fc and to_call <= cap * stack:
            return _passive(state, True)
        return _passive(state, False)

    # Postflop. Each board awards half the pot. Score each board by how much
    # our hole cards improve on it: 2 = two pair or better, 1 = one pair, 0 = nothing.
    hole = list(cards)
    total = 0
    for b in _boards(state, board):
        if b:
            mine = category(hole + list(b))
            if mine > category(b):
                total += 2 if mine >= 2 else 1
    if (st is LEADER or st is LEADER_PLUS or st is LEADER_MAX):
        if to_call == 0:
            if total >= 2 or (total == 1 and alive <= 3):
                return _raise(state, my_bet + L_BET_POT * pot)
            return _passive(state, False)
        if total >= 4:                           # strong on both boards: raise
            return _raise(state, my_bet + to_call + L_BET_POT * (pot + to_call))
        if total == 3 and to_call <= pot and not (to_call > 0.4 * stack and stack > 25 * bb):
            return _passive(state, True)         # (never call off a deep stack with a one-board hand)
        if total == 2 and to_call <= 0.5 * pot:
            return _passive(state, True)
        if total == 1 and to_call <= 0.15 * pot:
            return _passive(state, True)
        return _passive(state, False)
    if total >= 3:                               # strong on one board, at least a pair on the other
        return _raise(state, my_bet + to_call + st.bet_pot * (pot + to_call))
    if total == 2:                               # strong on one board, or a pair on both
        if to_call == 0 and st.stab_pot > 0:
            return _raise(state, my_bet + st.stab_pot * pot)
        if to_call <= st.medium_call_pot * pot:
            return _passive(state, True)
        return _passive(state, False)
    if total == 1 and to_call <= 0.15 * pot:     # one pair on one board: half the pot at best
        return _passive(state, True)
    return _passive(state, False)


# ------------------------------------------------------------------ memory
# Fixed 39-byte record per table: layout version, decisions made, flags
# (bit 0: the current hand is still before the flop; bit 1: someone has raised
# in it), a bitmask of seats already counted this hand, then for each of 8
# seats: times it faced a raise before the flop, and times it folded to one.
_MEM = struct.Struct("<BIBB16H")
_MEM_VERSION = 2
_MEM_NEW = (0, 1, 0) + (0,) * 16


def _load(memory):
    """Returns [decisions, flags, mask, 16 counters]; a fresh record on any problem."""
    try:
        if memory and len(memory) == _MEM.size:
            rec = _MEM.unpack(memory)
            if rec[0] == _MEM_VERSION:
                return list(rec[1:])
    except Exception:
        pass
    return list(_MEM_NEW)


def _observe(state, rec):
    """Updates per-seat records from the events since our last turn here."""
    flags = rec[1]
    preflop = flags & 1
    raised = flags & 2
    mask = rec[2]
    me = state.seat
    for ev in state.events:
        kind = ev.kind
        if kind == "hand":
            preflop, raised, mask = 1, 0, 0
        elif kind == "board":
            preflop = 0
        elif preflop and (kind == "fold" or kind == "call" or kind == "raise"):
            s = ev.seat
            if raised and s != me and type(s) is int and 0 <= s < 8 and not (mask >> s) & 1:
                mask |= 1 << s                    # first answer to a raise this hand
                i = 3 + 2 * s
                if rec[i] < 60000:
                    rec[i] += 1
                    if kind == "fold":
                        rec[i + 1] += 1
            if kind == "raise":
                raised = 2
    rec[1] = preflop | raised
    rec[2] = mask


def act_with_style(state, memory, st):
    """One decision with a given style. Never raises."""
    try:
        rec = _load(memory)
        try:
            _observe(state, rec)
        except Exception:
            rec = list(_MEM_NEW)                  # unreadable events: start the record again
        action = _decide(state, st, rec[3:])
        rec[0] = (rec[0] + 1) & 0xFFFFFFFF
        return action, _MEM.pack(_MEM_VERSION, *rec)
    except Exception:
        keep = memory if isinstance(memory, (bytes, bytearray)) else b""
        try:
            return _fallback(state), keep
        except Exception:
            return Action.fold(), keep


# ---------------------------------------------------------------- leader arm
# Rates measured on the top 8 teams in round 2 (5,005 tables), by players left
# in the tournament: index 0 = 6-8 players, 1 = 4-5, 2 = three, 3 = heads-up.
# Shares are "best x of starting hands". The leaders re-raise or fold; they
# almost never just call a raise.
L_OPEN = (0.25, 0.45, 0.67, 0.85)        # open-raise when first in, deep stack
L_SHOVE = (0.28, 0.38, 0.53, 0.77)       # open-shove when first in, 12 big blinds or less
L_RERAISE = (0.17, 0.27, 0.45, 0.70)     # re-raise a raise, deep stack
L_RESHOVE = (0.21, 0.21, 0.32, 0.55)     # shove over a raise, 12 big blinds or less
L_CALL_AI_DEEP = (0.06, 0.12, 0.25, 0.40)    # call an all-in, deep (6-8 and 4-5 kept below the
L_CALL_AI_SHORT = (0.14, 0.19, 0.31, 0.54)   # leaders' 14%/20%: our deep calls lost points)
L_BET_POT = 0.80                         # their bets average 80-100% of the pot
LEADER = _derive(STYLES[0], "leader")
# Leader-plus: the top 8 shove all-in over a raise 2-6 times as often as the
# leader arm and earn +0.5 to +0.7 points a hand doing it (practice, 10,000
# tables). So with a medium stack: shove over raises, and open-shove, more.
LEADER_PLUS = _derive(STYLES[0], "leader_plus")
# Measured on the whole field (practice at 20:06, 6,000 tables): shoving all-in
# over ONE open raise earns the shover +0.7 to +1.1 tournament points with 8-25
# big blinds and +0.4 to +0.6 with 25-40, because everyone folds 52-78% of the
# time. The opener's fold does not depend on our cards, so the range is wide.
LP_RS_MID = (0.30, 0.45, 0.55, 0.65)     # re-shove share with 8-25 big blinds
LP_RS_DEEP = (0.18, 0.30, 0.40, 0.45)    # re-shove share with 25-40 big blinds
LP_OPEN_SHOVE_BB = (15, 20, 20, 20)      # open-shove (not small raise) up to this many big blinds
LEADER_MAX = _derive(STYLES[0], "leader_max")
LM_RS_MID = (0.42, 0.60, 0.72, 0.82)     # the bold arm's re-shove shares, about 1.3x
LM_RS_DEEP = (0.25, 0.40, 0.52, 0.58)
LM_SHOVE = (0.36, 0.50, 0.68, 0.90)      # open-shove share when short (leader: 28/38/53/77%)
L_DEEP_CALL = (0.015, 0.04, 0.10, 0.20)  # over 25 big blinds: call or re-shove an all-in with this share
ARMS = (LEADER, LEADER_PLUS, LEADER_MAX)
ARM_EVEN, ARM_ODD = 1, 2                 # which arm plays even seats and odd seats


def _lidx(alive):
    return 3 if alive <= 2 else 2 if alive == 3 else 1 if alive <= 5 else 0


def style_of(state):
    """Control on even seats, leader profile on odd seats. Seats are random
    each table and are recorded in the hand history, so one run compares both."""
    try:
        seat = state.seat
        if type(seat) is int and seat % 2 == 1:
            return ARMS[ARM_ODD]
    except Exception:
        pass
    return ARMS[ARM_EVEN]


class Agent(sdk.Agent):
    def act(self, state, memory):
        return act_with_style(state, memory, style_of(state))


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
eq_vs_range(("As", "Kd"), 22.0, 0.5)
_keep_value(["As", "Kd"], ["Qs", "Js", "2d", "7s"])
_fold_prob(STYLES[0], 3, _depth_key(7.5))
style_for("warm-up")
gc.collect()
gc.freeze()

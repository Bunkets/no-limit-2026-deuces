"""Opponent zoo for the lab arena: small scripted bots that imitate what
one-prompt AI-written poker bots tend to look like. Every number here is an
ASSUMPTION, not a measurement of the real field.

Bots take their randomness from `state.u` (a uniform number the arena supplies,
identical across paired runs) so that comparisons use common random numbers.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tests"))
import fake_sdk  # noqa: E402

sys.modules["poker_agent_sdk"] = fake_sdk
sys.path.insert(0, os.path.join(HERE, "bot_v1"))      # the FROZEN copy of our bot
import agent  # noqa: E402
from fake_sdk import Action  # noqa: E402

_RV = agent._RV
preflop_pct = agent.preflop_pct
category = agent.category


# ------------------------------------------------------------- our own bot
BASELINE = {k: getattr(agent.STYLES[0], k) for k in agent.Style.__slots__ if k != "name"}
AGGRESSIVE = {k: getattr(agent.STYLES[1], k) for k in agent.Style.__slots__ if k != "name"}
PARAMS = tuple(BASELINE)


class ParamAgent(fake_sdk.Agent):
    """Our frozen bot with an arbitrary Style: same decision function and the
    same never-raise safety wrapper as agent.Agent.act."""

    def __init__(self, params, name="custom"):
        full = dict(BASELINE)
        full.update(params)
        self.style = agent.Style(name=name, **full)

    def act(self, state, memory):
        try:
            return agent._decide(state, self.style), memory
        except Exception:
            try:
                return agent._fallback(state), memory
            except Exception:
                return Action.fold(), memory


# ---------------------------------------------------------------- helpers
def _raise_to(state, total):
    la = state.can("raise")
    if la is None:
        if state.can("call"):
            return Action.call()
        return Action.check() if state.can("check") else Action.fold()
    t = int(total)
    if t < la.min_amount:
        t = la.min_amount
    if t > la.max_amount:
        t = la.max_amount
    return Action.raise_to(t)


def _give_up(state):
    return Action.check() if state.can("check") else Action.fold()


def _premium(cards):
    """QQ+ or AK."""
    a, b = _RV[cards[0][0]], _RV[cards[1][0]]
    if a == b:
        return a >= 10
    return a + b == 23


def _behind_button(state):
    """Seats still in the tournament between me and the button, counting the
    button: 0 = I am the button, 1 = cutoff."""
    seats = state.seats
    n = len(seats)
    i = state.seat
    btn = state.button
    k = 0
    for _ in range(n):
        if i == btn:
            break
        i = (i + 1) % n
        if seats[i].status != "busted":
            k += 1
    return k


def _postflop_strength(cards, board):
    """3 strong (two pair or better using our cards), 2 top pair or overpair,
    1 weaker pair, 0 nothing. Second value: True with a flush draw."""
    mine = category(list(cards) + list(board))
    shared = category(board)
    draw = False
    if len(board) < 5:
        s0, s1 = cards[0][1], cards[1][1]
        n0 = sum(1 for c in board if c[1] == s0) + 1 + (s1 == s0)
        n1 = sum(1 for c in board if c[1] == s1) + 1 + (s1 == s0)
        draw = n0 == 4 or n1 == 4
    if mine <= shared:
        return 0, draw
    if mine >= 2:
        return 3, draw
    top = max(_RV[c[0]] for c in board)
    a, b = _RV[cards[0][0]], _RV[cards[1][0]]
    if a == b:
        return (2 if a > top else 1), draw
    paired = a if any(_RV[c[0]] == a for c in board) else b
    return (2 if paired == top else 1), draw


# ---------------------------------------------------------- scripted family
DEFAULTS = dict(
    open_early=0.19, open_late=0.19, open_size=3.0, limp=0.05,
    threebet=0.025, call_raise=0.10, call_raise_bb=6.0, big_bb=12.0,
    call_allin=0.02, call_allin_short=0.04,
    pf_bb=10.0, shove=0.22, shove_late=0.22,
    cbet=0.70, barrel=0.10, bluff=0.03,
    value_bet=0.70, tp_bet=0.55, tp_bet_freq=0.8,
    call_top=0.80, call_weak=0.35, call_draw=0.40, floatp=0.0,
    raise_strong=0.6, bluff_raise=0.0,
)


class Scripted(fake_sdk.Agent):
    """One parameterised rule-based player; the named zoo bots are settings of it.

    Shares are "top X of starting hands" by the Chen formula (what most
    AI-written bots reach for). Postflop it bets by made-hand strength, calls
    by bet size relative to the pot, and bluffs only as the knobs allow."""

    def __init__(self, name, **p):
        self.name = name
        self.p = dict(DEFAULTS)
        self.p.update(p)

    def act(self, state, memory):
        try:
            return self._act(state, memory)
        except Exception:
            return _give_up(state), memory

    def _act(self, state, memory):
        P = self.p
        cards = state.cards
        board = state.board
        bb = state.blinds[1]
        my = state.seats[state.seat]
        stack = my.stack
        my_bet = my.bet
        to_call = state.to_call
        pot = state.pot
        u = state.u
        hand = state.hand_number & 0xFF
        flag = memory[1] if (len(memory) == 2 and memory[0] == hand) else 0

        if not board:
            p = preflop_pct(cards)
            prem = _premium(cards)
            nbb = stack / bb
            unraised = to_call + my_bet <= bb
            k = _behind_button(state)
            late = k <= 1 or (pot <= bb + bb // 2 + 1)        # button, cutoff, or folded to a blind
            if unraised:
                if nbb <= P["pf_bb"]:
                    lim = P["shove_late"] if late else P["shove"]
                    if nbb <= 5:
                        lim *= 1.5
                    if p < lim:
                        return _raise_to(state, 1 << 60), bytes((hand, 1))
                    return _give_up(state), memory
                lim = P["open_late"] if late else P["open_early"]
                if p < lim:
                    extra = max(0, pot - bb - bb // 2)        # a little more over limpers
                    return _raise_to(state, P["open_size"] * bb + extra), bytes((hand, 1))
                if p < lim + P["limp"] and to_call > 0:
                    return Action.call(), memory
                return _give_up(state), memory
            # Facing a raise.
            if to_call >= 0.4 * stack or to_call >= P["big_bb"] * bb or nbb <= P["pf_bb"]:
                lim = P["call_allin_short"] if to_call <= 8 * bb else P["call_allin"]
                if prem or p < lim:
                    if nbb <= P["pf_bb"] or to_call >= 0.4 * stack:
                        return _raise_to(state, 1 << 60), bytes((hand, 1))
                    return Action.call(), memory
                return _give_up(state), memory
            if prem or p < P["threebet"]:
                return _raise_to(state, 3 * (my_bet + to_call)), bytes((hand, 1))
            if p < P["call_raise"] and to_call <= P["call_raise_bb"] * bb:
                return Action.call(), memory
            return _give_up(state), memory

        # ---- postflop
        s, draw = _postflop_strength(cards, board)
        street = len(board) - 2                               # 1 flop, 2 turn, 3 river
        if to_call == 0:
            if s == 3:
                return _raise_to(state, my_bet + P["value_bet"] * pot), bytes((hand, street + 1))
            if s == 2 and u < P["tp_bet_freq"]:
                return _raise_to(state, my_bet + P["tp_bet"] * pot), bytes((hand, street + 1))
            if s <= 1:
                if flag == street:                            # we bet or raised the street before
                    freq = P["cbet"] if street == 1 else P["barrel"]
                else:
                    freq = P["bluff"]
                if u < freq:
                    return _raise_to(state, my_bet + 0.66 * pot), bytes((hand, street + 1))
            return Action.check(), memory
        frac = to_call / max(1, pot - to_call)                # bet as a share of the pot before it
        if s == 3:
            if u < P["raise_strong"]:
                return (_raise_to(state, my_bet + to_call + P["value_bet"] * (pot + to_call)),
                        bytes((hand, street + 1)))
            return Action.call(), memory
        if s == 2 and frac <= P["call_top"]:
            return Action.call(), memory
        if s == 1 and frac <= P["call_weak"]:
            return Action.call(), memory
        if draw and frac <= P["call_draw"]:
            return Action.call(), memory
        if u < P["bluff_raise"]:
            return _raise_to(state, my_bet + to_call + 0.8 * (pot + to_call)), bytes((hand, street + 1))
        if frac <= 0.5 and (u * 7.31) % 1.0 < P["floatp"]:
            return Action.call(), memory
        return Action.fold(), memory


class Inactive(fake_sdk.Agent):
    """Stands in for bots that crash or time out: the engine checks or folds for them."""
    name = "inactive"

    def act(self, state, memory):
        return _give_up(state), memory


class Shover(fake_sdk.Agent):
    """All-in before the flop with a wide range (a side-prize chaser)."""

    def __init__(self, name="shover", shove=0.45, call=0.20):
        self.name = name
        self.shove = shove
        self.call = call

    def act(self, state, memory):
        try:
            if not state.board:
                p = preflop_pct(state.cards)
                bb = state.blinds[1]
                unraised = state.to_call + state.seats[state.seat].bet <= bb
                if p < (self.shove if unraised else self.call):
                    return _raise_to(state, 1 << 60), memory
                return _give_up(state), memory
            s, _ = _postflop_strength(state.cards, state.board)
            if s >= 2:
                return _raise_to(state, 1 << 60), memory
            return _give_up(state), memory
        except Exception:
            return _give_up(state), memory


def make_zoo():
    return {
        "inactive": Inactive(),
        "nit": Scripted(
            "nit", open_early=0.06, open_late=0.06, limp=0.08, threebet=0.012,
            call_raise=0.03, call_raise_bb=4, call_allin=0.0, call_allin_short=0.0,
            pf_bb=8, shove=0.08, shove_late=0.10, cbet=0.5, barrel=0.0, bluff=0.0,
            call_top=0.5, call_weak=0.2, call_draw=0.25, raise_strong=0.5),
        "generic_ai": Scripted("generic_ai"),
        "tag_plus": Scripted(
            "tag_plus", open_early=0.13, open_late=0.34, open_size=2.5, limp=0.0,
            threebet=0.04, call_raise=0.10, call_allin=0.05, call_allin_short=0.14,
            pf_bb=12, shove=0.25, shove_late=0.50, cbet=0.75, barrel=0.30, bluff=0.08,
            call_top=1.0, call_weak=0.40, call_draw=0.45, raise_strong=0.7),
        "maniac": Scripted(
            "maniac", open_early=0.48, open_late=0.60, open_size=3.5, limp=0.15,
            threebet=0.15, call_raise=0.35, call_raise_bb=12, big_bb=20,
            call_allin=0.12, call_allin_short=0.30, pf_bb=12, shove=0.55, shove_late=0.70,
            cbet=0.9, barrel=0.6, bluff=0.4, value_bet=0.9, tp_bet=0.8, tp_bet_freq=1.0,
            call_top=1.5, call_weak=0.7, call_draw=0.8, floatp=0.25, raise_strong=0.8,
            bluff_raise=0.10),
        "station": Scripted(
            "station", open_early=0.05, open_late=0.05, limp=0.60, threebet=0.015,
            call_raise=0.50, call_raise_bb=15, big_bb=25, call_allin=0.15,
            call_allin_short=0.35, pf_bb=5, shove=0.10, shove_late=0.10, cbet=0.1,
            barrel=0.0, bluff=0.0, value_bet=0.4, tp_bet=0.35, tp_bet_freq=0.4,
            call_top=5.0, call_weak=2.0, call_draw=1.5, floatp=0.35, raise_strong=0.25),
        "shover": Shover(),
        "ours_baseline": ParamAgent(BASELINE, "baseline"),
        "ours_aggressive": ParamAgent(AGGRESSIVE, "aggressive"),
    }


# ------------------------------------------------------------------ fields
# ASSUMPTIONS about what the field looks like in each phase of the event.
FIELDS = {
    "F_early": dict(inactive=0.10, nit=0.20, generic_ai=0.35, tag_plus=0.10, maniac=0.08,
                    station=0.09, shover=0.03, ours_baseline=0.025, ours_aggressive=0.025),
    "F_mid": dict(inactive=0.05, nit=0.12, generic_ai=0.33, tag_plus=0.20, maniac=0.12,
                  station=0.08, shover=0.04, ours_baseline=0.03, ours_aggressive=0.03),
    "F_late": dict(inactive=0.03, nit=0.07, generic_ai=0.25, tag_plus=0.22, maniac=0.14,
                   station=0.11, shover=0.08, ours_baseline=0.05, ours_aggressive=0.05),
    "F_tight": dict(inactive=0.05, nit=0.45, generic_ai=0.40, tag_plus=0.10),
    "F_wild": dict(maniac=0.40, station=0.30, shover=0.20, generic_ai=0.10),
}

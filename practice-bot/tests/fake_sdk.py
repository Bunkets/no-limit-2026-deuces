"""Stand-in for poker_agent_sdk, built from the getting-started page.

Only for local tests before the real starter kit exists. It is NOT the real
SDK: names and shapes here are guesses and must be rechecked against the kit.
"""
import random


class Action:
    __slots__ = ("kind", "amount", "cards")

    def __init__(self, kind, amount=None, cards=()):
        self.kind = kind
        self.amount = amount
        self.cards = cards

    @classmethod
    def fold(cls):
        return cls("fold")

    @classmethod
    def check(cls):
        return cls("check")

    @classmethod
    def call(cls):
        return cls("call")

    @classmethod
    def raise_to(cls, total):
        return cls("raise", total)

    def __repr__(self):
        return f"Action({self.kind!r}, {self.amount!r})"


class Agent:
    def act(self, state, memory):
        raise NotImplementedError


class Legal:
    __slots__ = ("kind", "min_amount", "max_amount")

    def __init__(self, kind, min_amount=0, max_amount=0):
        self.kind = kind
        self.min_amount = min_amount
        self.max_amount = max_amount


class Seat:
    __slots__ = ("seat", "stack", "bet", "status", "shown_cards")

    def __init__(self, seat, stack, bet, status):
        self.seat = seat
        self.stack = stack
        self.bet = bet
        self.status = status
        self.shown_cards = ()


class Config:
    def __init__(self, table_id="t-0"):
        self.table_id = table_id
        self.payouts = [50, 30, 20, 0, 0, 0, 0, 0]
        self.players = 8
        self.starting_stack = 2000
        self.decision_ms = 1
        self.time_bank_ms = 100
        self.memory_bytes = 65536


class State:
    def __init__(self, **kw):
        self.__dict__.update(kw)

    def can(self, kind):
        for la in self.legal_actions:
            if la.kind == kind:
                return la
        return None


DECK = [r + s for r in "23456789TJQKA" for s in "shdc"]


def random_state(rng, hole_cards=2):
    deck = DECK[:]
    rng.shuffle(deck)
    cards = tuple(deck[:hole_cards])
    board = tuple(deck[hole_cards:hole_cards + rng.choice((0, 0, 0, 3, 4, 5))])
    bb = rng.choice((20, 40, 80, 160, 300, 600))
    me = rng.randrange(8)
    seats = []
    for i in range(8):
        status = rng.choice(("active", "active", "active", "folded", "all_in", "busted"))
        stack = 0 if status in ("busted", "all_in") else rng.randrange(1, 16000)
        seats.append(Seat(i, stack, 0, status))
    mine = seats[me]
    mine.status = "active"
    mine.stack = rng.choice((rng.randrange(1, 3 * bb), rng.randrange(1, 12 * bb),
                             rng.randrange(1, 16000)))
    mine.bet = rng.choice((0, 0, bb // 2, bb))
    pot = rng.randrange(bb, 20 * bb)
    facing = rng.random() < 0.6
    to_call = min(mine.stack, rng.choice((bb, 2 * bb, 5 * bb, 9000))) if facing else 0
    legal = []
    if to_call == 0:
        legal.append(Legal("check"))
    else:
        legal.append(Legal("fold"))
        legal.append(Legal("call", to_call, to_call))
    if mine.stack > to_call and rng.random() < 0.85:
        top = mine.bet + mine.stack
        low = min(top, mine.bet + to_call + bb)
        legal.append(Legal("raise", low, top))
    return State(
        seat=me, cards=cards, board=board, pot=pot, to_call=to_call,
        legal_actions=legal, history=(), phase="betting", events=(),
        seats=seats, button=rng.randrange(8), blinds=(bb // 2, bb),
        blind_level=1, hands_until_next_level=5, hand_number=1,
        players_remaining=sum(s.status != "busted" for s in seats),
        bust_order=(), variant={}, config=Config(f"table-{rng.randrange(10**9)}"), time_bank_ms=100,
    )


def odd_states(rng):
    """States a rule variant or a bug could produce."""
    s = random_state(rng)
    s.phase = "auction"
    s.legal_actions = [Legal("bid", 0, 2)]
    yield "variant phase, only an unknown action", s

    s = random_state(rng, hole_cards=3)
    deck = [c for c in DECK if c not in s.cards]
    rng.shuffle(deck)
    s.phase = "discard"
    s.legal_actions = [Legal("discard")]
    s.board = tuple(deck[:4])
    s.variant = {"boards": [list(deck[:4]), list(deck[4:8])]}
    yield "discard phase, two boards", s

    s = random_state(rng, hole_cards=3)
    s.phase = "discard"
    s.legal_actions = [Legal("discard")]
    s.variant = None
    s.board = ()
    yield "discard phase, no boards visible", s

    s = random_state(rng, hole_cards=3)
    deck = [c for c in DECK if c not in s.cards]
    rng.shuffle(deck)
    s.board = tuple(deck[:3])
    s.variant = {"boards": [list(deck[:3]), list(deck[3:6])]}
    yield "betting with two boards", s

    s = random_state(rng, hole_cards=3)
    yield "three hole cards", s

    s = random_state(rng)
    s.blinds = None
    yield "blinds missing", s

    s = random_state(rng)
    s.blinds = {"small": 10, "big": 20}
    yield "blinds as a dict", s

    s = random_state(rng)
    s.cards = ()
    yield "no hole cards", s

    s = random_state(rng)
    s.cards = ("Xx", "??")
    yield "unreadable cards", s

    s = random_state(rng)
    s.seats = []
    yield "empty seat list", s

    s = random_state(rng)
    s.legal_actions = [Legal("fold"), Legal("call", 50, 50)]
    s.to_call = 50
    yield "raise not offered", s

    s = random_state(rng)
    del s.pot
    yield "pot attribute missing", s

    s = random_state(rng)
    del s.config.table_id
    yield "table ID missing", s

    s = random_state(rng)
    s.config.table_id = 123456789
    yield "table ID is a number", s

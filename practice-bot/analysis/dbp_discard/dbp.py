"""Double-board pineapple: the discard decision, in pure Python lookups.

Variant (Pittsburgh): three hole cards, two boards. After turn betting each
player discards one card; the same two kept cards play on both boards; each
board pays half the pot.

Expected pot share of a keep = (P(win board 1) + P(win board 2)) / 2, so the
best keep maximises the SUM of the two win chances. Each win chance is looked
up from features of (two kept cards + the board's four cards) in a table
calibrated by simulation (calibrate.py writes discard_table.json).

Cards are two-character strings, rank then suit, e.g. "As", "Td".
Nothing here imports the SDK: agent.py calls choose_discard().
"""
import json
import os

RANKS = "23456789TJQKA"
RV = {c: i for i, c in enumerate(RANKS)}


def _straight_high(mask):
    """Highest straight in a 13-bit rank mask (bit 12 = ace), or -1."""
    m = mask | ((mask >> 12) & 1) << 13          # not used; ace-low handled below
    for hi in range(12, 3, -1):
        if (mask >> (hi - 4)) & 0x1F == 0x1F:
            return hi
    if mask & 0x100F == 0x100F:                  # A 2 3 4 5
        return 3
    return -1


def rank(cards):
    """Comparable value of the best five-card hand from 4 to 7 cards.
    (category, tiebreak...): 0 high card .. 8 straight flush."""
    counts = [0] * 13
    suits = {}
    mask = 0
    for c in cards:
        r = RV[c[0]]
        counts[r] += 1
        mask |= 1 << r
        s = c[1]
        if s in suits:
            suits[s].append(r)
        else:
            suits[s] = [r]
    for rs in suits.values():
        if len(rs) >= 5:
            fm = 0
            for r in rs:
                fm |= 1 << r
            sh = _straight_high(fm)
            if sh >= 0:
                return (8, sh)
            rs.sort(reverse=True)
            flush = (5,) + tuple(rs[:5])
            break
    else:
        flush = None
    quads = -1
    trips = []
    pairs = []
    singles = []
    for r in range(12, -1, -1):
        n = counts[r]
        if n == 4:
            quads = r
        elif n == 3:
            trips.append(r)
        elif n == 2:
            pairs.append(r)
        elif n == 1:
            singles.append(r)
    if quads >= 0:
        k = max([r for r in range(13) if counts[r] and r != quads] or [-1])
        return (7, quads, k)
    if trips and (len(trips) > 1 or pairs):
        second = trips[1] if len(trips) > 1 else -1
        if pairs and pairs[0] > second:
            second = pairs[0]
        return (6, trips[0], second)
    if flush:
        return flush
    sh = _straight_high(mask)
    if sh >= 0:
        return (4, sh)
    if trips:
        return (3, trips[0]) + tuple(singles[:2])
    if len(pairs) >= 2:
        rest = singles[:1]
        if len(pairs) > 2 and (not rest or pairs[2] > rest[0]):
            rest = [pairs[2]]
        return (2, pairs[0], pairs[1]) + tuple(rest)
    if pairs:
        return (1, pairs[0]) + tuple(singles[:3])
    return (0,) + tuple(singles[:5])


def board_info(board):
    """Per-board values that do not depend on the kept cards."""
    return rank(board)[0], sorted((RV[c[0]] for c in board), reverse=True)


def features(a, b, board, binfo):
    """Bucket key for two kept cards on one four-card board."""
    cards = (a, b) + tuple(board)
    rk = rank(cards)
    cat = rk[0]
    bcat, branks = binfo
    improved = cat > bcat
    sub = 0
    if improved and cat == 1:
        pr = rk[1]
        for r in branks:
            if r > pr:
                sub += 1
        if sub > 3:
            sub = 3
    elif not improved:
        hi = max(RV[a[0]], RV[b[0]])
        sub = 0 if hi == 12 else (1 if hi >= 10 else 2)
    fd = 0
    if cat < 5:
        sa, sb = a[1], b[1]
        na = nb = 0
        for c in cards:
            if c[1] == sa:
                na += 1
            if c[1] == sb:
                nb += 1
        if na == 4 or nb == 4:
            fd = 1
    sd = 0
    if cat < 4:
        mask = 0
        for c in cards:
            mask |= 1 << RV[c[0]]
        for r in range(13):
            if not (mask >> r) & 1 and _straight_high(mask | (1 << r)) >= 0:
                sd += 1
                if sd == 2:
                    break
    return cat * 1000 + (100 if improved else 0) + sub * 10 + fd * 3 + sd


# Rough win chance by category, used for buckets the table has not seen.
_CAT_DEFAULT = (0.12, 0.45, 0.70, 0.82, 0.88, 0.92, 0.96, 0.99, 1.0)
TABLE = {}


def load_table(path=None):
    if path is None:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "discard_table.json")
    with open(path) as f:
        d = json.load(f)
    TABLE.clear()
    TABLE.update({int(k): float(v) for k, v in d["win"].items()})


try:
    load_table()
except Exception:
    pass


def win_chance(key):
    v = TABLE.get(key)
    if v is None:
        v = _CAT_DEFAULT[key // 1000]
    return v


KEEPS = ((0, 1, 2), (0, 2, 1), (1, 2, 0))      # (keep i, keep j, discard k)


def keep_scores(cards, board1, board2):
    """Sum of the two boards' win chances for each of the three keeps."""
    i1 = board_info(board1)
    i2 = board_info(board2)
    out = []
    for i, j, _k in KEEPS:
        a, b = cards[i], cards[j]
        out.append(win_chance(features(a, b, board1, i1)) +
                   win_chance(features(a, b, board2, i2)))
    return out


def choose_discard(cards, board1, board2):
    """Index (0-2) of the card to discard. Never raises: 2 on any problem
    (the last-dealt card, the engine's usual default)."""
    try:
        s = keep_scores(cards, board1, board2)
        best = 0
        if s[1] > s[best]:
            best = 1
        if s[2] > s[best]:
            best = 2
        return KEEPS[best][2]
    except Exception:
        return 2

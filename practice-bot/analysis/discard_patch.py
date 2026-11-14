"""Replacement for `_keep_value` in bot/agent.py (the discard rule). `_discard` is unchanged
and repeated here verbatim. See analysis/discard_validation.md for the measurements.

Uses the helpers the bot already has: category, _has_straight, _RV, _e7, _E7.
The old function is kept as `_keep_value_raw` and is used when eval7 is missing.
"""

# P(one opponent's final seven-card hand is weaker than a hand of this type and top rank),
# index = type * 16 + top-rank nibble of the eval7 score. Measured by simulation
# (3,000 random double boards x 10 opponents using the old discard rule x all rivers).
_DT = [
    0.0000, 0.0000, 0.0000, 0.0000, 0.0000, 0.0000, 0.0000, 0.0001, 0.0007, 0.0034, 0.0116, 0.0320, 0.0767, 0.1069, 0.1069, 0.1069,
    0.1206, 0.1488, 0.1782, 0.2068, 0.2345, 0.2629, 0.2922, 0.3216, 0.3502, 0.3791, 0.4089, 0.4395, 0.4706, 0.4860, 0.4860, 0.4860,
    0.4860, 0.4876, 0.4926, 0.5009, 0.5127, 0.5285, 0.5479, 0.5708, 0.5976, 0.6288, 0.6646, 0.7053, 0.7521, 0.7769, 0.7769, 0.7769,
    0.7793, 0.7839, 0.7886, 0.7933, 0.7979, 0.8026, 0.8076, 0.8123, 0.8169, 0.8214, 0.8263, 0.8312, 0.8361, 0.8387, 0.8387, 0.8387,
    0.8387, 0.8387, 0.8387, 0.8417, 0.8476, 0.8538, 0.8602, 0.8664, 0.8726, 0.8792, 0.8859, 0.8921, 0.8987, 0.9024, 0.9024, 0.9024,
    0.9024, 0.9024, 0.9024, 0.9024, 0.9024, 0.9025, 0.9029, 0.9037, 0.9057, 0.9092, 0.9154, 0.9251, 0.9408, 0.9507, 0.9507, 0.9507,
    0.9523, 0.9556, 0.9589, 0.9623, 0.9658, 0.9692, 0.9727, 0.9763, 0.9798, 0.9833, 0.9870, 0.9906, 0.9944, 0.9964, 0.9964, 0.9964,
    0.9965, 0.9968, 0.9970, 0.9972, 0.9975, 0.9977, 0.9979, 0.9981, 0.9983, 0.9985, 0.9988, 0.9991, 0.9993, 0.9994, 0.9994, 0.9994,
    0.9994, 0.9994, 0.9994, 0.9995, 0.9995, 0.9996, 0.9996, 0.9997, 0.9997, 0.9998, 0.9999, 0.9999, 1.0000, 1.0000, 1.0000, 1.0000,
]
_DT_STRAIGHT = _DT[4 * 16 + 8]


def _keep_value_raw(kept, board):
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


def _keep_value(kept, board):
    """How good `kept` hole cards are on one board with one card to come:
    the chance the hand as it stands beats one opponent's final hand, plus a
    share of the gain from completing a flush (scaled by our card's rank in
    the suit) or an open-ended straight draw."""
    cards = kept + board
    if _e7 is None or not 5 <= len(cards) <= 7:
        return _keep_value_raw(kept, board)
    sc = _e7.evaluate([_E7[c] for c in cards])
    cat = sc >> 24
    base = _DT[(cat << 4) | ((sc >> 16) & 15)]
    v = base + sc * 1e-12
    if cat < 5:                                  # four to a flush using a kept card
        for k in kept:
            s = k[1]
            n = 0
            top = 0
            for c in cards:
                if c[1] == s:
                    n += 1
                    r = _RV[c[0]]
                    if r > top:
                        top = r
            if n == 4:
                g = _DT[80 + top] - base
                if g > 0.0:
                    mine = _RV[k[0]]
                    for c in kept:
                        if c[1] == s and _RV[c[0]] > mine:
                            mine = _RV[c[0]]
                    v += 0.025 * g * mine
                break
        if cat < 4:                              # two or more ranks complete a straight
            g = _DT_STRAIGHT - base
            if g > 0.0:
                present = [False] * 13
                for c in cards:
                    present[_RV[c[0]]] = True
                outs = 0
                for r in range(13):
                    if not present[r]:
                        present[r] = True
                        if _has_straight(present):
                            outs += 1
                            if outs == 2:
                                v += 0.05 * g
                                break
                        present[r] = False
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

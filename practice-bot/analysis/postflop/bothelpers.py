"""verbatim copies of the bot's helpers (bot/agent.py cannot be imported here: it needs the SDK)"""
RANKS = "23456789TJQKA"
_RV = {c: i for i, c in enumerate(RANKS)}
def _has_straight(present):
    run = 1 if present[12] else 0
    for r in range(13):
        if present[r]:
            run += 1
            if run >= 5:
                return True
        else:
            run = 0
    return False
def category(cards):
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
def bot_score(hole, boards):
    total = 0
    for b in boards:
        mine = category(list(hole) + list(b))
        if mine > category(b):
            total += 2 if mine >= 2 else 1
    return total

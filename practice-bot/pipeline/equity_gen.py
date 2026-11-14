#!/usr/bin/env python3
"""Starting-hand equity table generator.

Estimates, by simulation, how often each class of starting hand wins at
showdown against N random opponents. The rules are settings, so the same
script covers standard hold'em and variants that change the hole cards:

    # standard hold'em: 2 hole cards, 169 classes
    python equity_gen.py --hole 2 --use 2 --out holdem2.json

    # 3 hole cards of which 2 play (e.g. a discard variant), 1,755 classes
    python equity_gen.py --hole 3 --use 2 --samples 2000 --opponents 1,3,7 --out three.json

Needs eval7 (in the starter kit's requirements). Run it with the kit's
Python on the build machine. It runs offline; the bot only loads the result.

Limits to know about
  * Opponents hold random hands. Real opponents who bet hold better ones,
    so treat these as rankings and starting points, not exact win rates.
  * With --use smaller than --hole, every player is assumed to keep their
    best cards knowing the whole board. A variant that makes players choose
    earlier (say, on the flop) gives slightly lower real equities.
  * Anything the variant adds beyond hole cards (auctions, extra boards,
    exposed cards) is not modelled here.
"""
import argparse
import itertools
import json
import os
import random
import time
from multiprocessing import Pool

import eval7

RANKS = "23456789TJQKA"
SUITS = "shdc"
NAMES = [r + s for r in RANKS for s in SUITS]
CARD = {n: eval7.Card(n) for n in NAMES}


def class_key(cards):
    """Canonical name for a set of hole cards: ranks high to low, then a suit
    pattern in which suits are relabelled a, b, c in order of appearance.
    'AK/aa' is ace-king suited, 'AK/ab' offsuit, 'AA/ab' a pair."""
    order = sorted(cards, key=lambda c: -RANKS.index(c[0]))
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


def enumerate_classes(hole):
    """Returns {key: [representative cards, number of combinations]}."""
    classes = {}
    for combo in itertools.combinations(NAMES, hole):
        key = class_key(combo)
        if key in classes:
            classes[key][1] += 1
        else:
            classes[key] = [combo, 1]
    return classes


def _score(hole_cards, board, picks):
    if picks is None:
        return eval7.evaluate(hole_cards + board)
    best = 0
    for pick in picks:
        s = eval7.evaluate([hole_cards[i] for i in pick] + board)
        if s > best:
            best = s
    return best


def _best_keep(hole_cards, boards, picks):
    """The kept cards a player uses on EVERY board (a discard variant): the
    pick with the highest total strength across the boards. A heuristic."""
    best, best_pick = -1, picks[0]
    for pick in picks:
        kept = [hole_cards[i] for i in pick]
        total = 0
        for b in boards:
            total += eval7.evaluate(kept + b)
        if total > best:
            best, best_pick = total, pick
    return [hole_cards[i] for i in best_pick]


def run_class_boards(job):
    """Several boards, the pot split equally between them. Records the average
    pot share, the chance of winning every board outright (scoop) and the
    chance of winning nothing."""
    key, rep, opponents, samples, use, seed, boards_n, keep = job
    rng = random.Random(seed)
    hero = [CARD[c] for c in rep]
    rest = [CARD[n] for n in NAMES if n not in rep]
    h = len(hero)
    picks = None if use >= h else list(itertools.combinations(range(h), use))
    eq, scoop, zero = {}, {}, {}
    for n in opponents:
        share_sum = 0.0
        scoops = zeros = 0
        need = 5 * boards_n + n * h
        for _ in range(samples):
            draw = rng.sample(rest, need)
            boards = [draw[5 * b:5 * b + 5] for b in range(boards_n)]
            hands = [hero] + [draw[5 * boards_n + i * h:5 * boards_n + (i + 1) * h] for i in range(n)]
            if picks is not None and keep == "same":
                hands = [_best_keep(x, boards, picks) for x in hands]
                use_picks = None
            else:
                use_picks = picks
            total = 0.0
            won_all = True
            for b in boards:
                mine = _score(hands[0], b, use_picks)
                ties = 0
                lost = False
                for other in hands[1:]:
                    theirs = _score(other, b, use_picks)
                    if theirs > mine:
                        lost = True
                        break
                    if theirs == mine:
                        ties += 1
                if lost:
                    won_all = False
                else:
                    total += 1.0 / (1 + ties)
                    if ties:
                        won_all = False
            share_sum += total / boards_n
            if won_all:
                scoops += 1
            elif total == 0.0:
                zeros += 1
        eq[str(n)] = round(share_sum / samples, 4)
        scoop[str(n)] = round(scoops / samples, 4)
        zero[str(n)] = round(zeros / samples, 4)
    return key, {"equity": eq, "scoop": scoop, "zero": zero}


def run_class(job):
    key, rep, opponents, samples, use, seed = job
    rng = random.Random(seed)
    hero = [CARD[c] for c in rep]
    rest = [CARD[n] for n in NAMES if n not in rep]
    h = len(hero)
    picks = None if use >= h else list(itertools.combinations(range(h), use))
    result = {}
    for n in opponents:
        won = 0.0
        need = 5 + n * h
        for _ in range(samples):
            draw = rng.sample(rest, need)
            board = draw[:5]
            mine = _score(hero, board, picks)
            ties = 0
            for i in range(n):
                theirs = _score(draw[5 + i * h:5 + (i + 1) * h], board, picks)
                if theirs > mine:
                    break
                if theirs == mine:
                    ties += 1
            else:
                won += 1.0 / (1 + ties)
        result[str(n)] = round(won / samples, 4)
    return key, result


def main():
    ap = argparse.ArgumentParser(description="Generate a starting-hand equity table.")
    ap.add_argument("--hole", type=int, default=2, help="hole cards dealt (default 2)")
    ap.add_argument("--use", type=int, default=2, help="hole cards that play (default 2)")
    ap.add_argument("--opponents", default="1,2,3,5,7", help="opponent counts, comma-separated")
    ap.add_argument("--samples", type=int, default=5000, help="deals per class and opponent count")
    ap.add_argument("--boards", type=int, default=1,
                    help="community boards, pot split equally between them (default 1)")
    ap.add_argument("--keep", choices=("each", "same"), default="each",
                    help="with --use below --hole and several boards: 'each' = best cards "
                         "chosen separately per board; 'same' = one kept set for all boards")
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    if args.use + 5 > 7 or (args.use >= args.hole and args.hole + 5 > 7):
        ap.error("eval7 ranks at most 7 cards: --use must be 2 or less")
    opponents = [int(x) for x in args.opponents.split(",")]
    if 5 * args.boards + max(opponents) * args.hole > 52 - args.hole:
        ap.error("not enough cards in the deck for that many opponents")

    t0 = time.time()
    classes = enumerate_classes(args.hole)
    print(f"{len(classes):,} classes of {args.hole}-card starting hands "
          f"({sum(c[1] for c in classes.values()):,} combinations)")
    multi = args.boards > 1
    jobs = [(key, rep, opponents, args.samples, args.use, args.seed + i)
            + ((args.boards, args.keep) if multi else ())
            for i, (key, (rep, _w)) in enumerate(sorted(classes.items()))]
    table = {}
    with Pool(args.workers) as pool:
        worker = run_class_boards if multi else run_class
        for done, (key, eq) in enumerate(pool.imap_unordered(worker, jobs, chunksize=8), 1):
            table[key] = dict(eq, weight=classes[key][1]) if multi else {"weight": classes[key][1], "equity": eq}
            if done % 400 == 0:
                print(f"  {done:,} of {len(jobs):,} classes, {time.time() - t0:.0f}s")
    seconds = time.time() - t0
    margin = 100 * 2 * (0.25 / args.samples) ** 0.5
    with open(args.out, "w") as f:
        json.dump({"meta": {"hole": args.hole, "use": args.use, "opponents": opponents,
                            "samples": args.samples, "seed": args.seed,
                            "boards": args.boards, "keep": args.keep,
                            "margin_points": round(margin, 2), "seconds": round(seconds, 1)},
                   "classes": table}, f, separators=(",", ":"))
    print(f"wrote {args.out}: {len(table):,} classes x {len(opponents)} opponent counts, "
          f"{args.samples:,} deals each, {seconds:.0f}s; each value is within about "
          f"+/- {margin:.1f} points")

    first = str(opponents[0])
    ranked = sorted(table, key=lambda k: -table[k]["equity"][first])
    show = ranked[:5] + ranked[-3:]
    print(f"best and worst against {first} opponent(s): " + ", ".join(
        f"{k} {100 * table[k]['equity'][first]:.1f}%" for k in show))


if __name__ == "__main__":
    main()

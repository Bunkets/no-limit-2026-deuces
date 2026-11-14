"""Legality, crash and timing checks for bot/agent.py.

Run:  python3 tests/test_bot.py            (from the practice-bot folder)

Uses tests/fake_sdk.py in place of the real poker_agent_sdk. Once the starter
kit is installed, the kit's own `poker-agent check` and `poker-agent play`
are the authority; this stays useful for the timing numbers.
"""
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fake_sdk  # noqa: E402

sys.modules["poker_agent_sdk"] = fake_sdk
sys.path.insert(0, os.path.join(HERE, "..", "bot"))
import agent  # noqa: E402

N_RANDOM = 100_000
BUDGET_NS = 1_000_000  # 1 ms


def illegal(state, action):
    """Returns a reason string if the action is not legal, else None."""
    if not isinstance(action, fake_sdk.Action):
        return f"not an Action: {action!r}"
    la = state.can(action.kind)
    if la is None:
        return f"{action.kind} not offered"
    if action.kind == "discard":
        c = action.cards
        if not (isinstance(c, tuple) and len(c) == 1 and type(c[0]) is int
                and 0 <= c[0] < len(state.cards)):
            return f"bad discard {c!r}"
        return None
    if action.kind == "raise" or action.kind not in ("fold", "check", "call"):
        a = action.amount
        if not isinstance(a, int) or isinstance(a, bool):
            return f"amount is not an int: {a!r}"
        if not la.min_amount <= a <= la.max_amount:
            return f"amount {a} outside {la.min_amount}..{la.max_amount}"
    return None


def main():
    rng = random.Random(2026)
    bot = agent.Agent()
    failures = []

    # 1. Unit checks on the lookup pieces.
    assert agent.preflop_pct(("As", "Ah")) == 0.0, "AA should be the best hand"
    assert agent.preflop_pct(("7c", "2d")) > 0.9, "72o should be near the bottom"
    assert agent.category(("As", "Ks", "Qs", "Js", "Ts")) == 8
    assert agent.category(("As", "Ad", "Ac", "Kd", "Kh", "2s", "3s")) == 6
    assert agent.category(("5s", "4d", "3c", "2d", "Ah")) == 4
    assert agent.category(("9s", "9d", "3c", "2d", "Ah")) == 1
    eq = agent.icm([2000] * 8, [50, 30, 20])
    assert all(abs(e - 12.5) < 1e-9 for e in eq), eq
    eq = agent.icm([5000, 4900, 100], [50, 30, 20])
    assert abs(sum(eq) - 100) < 1e-9 and eq[0] > eq[1] > eq[2], eq
    for _ in range(200):                      # fast ICM agrees with the full one
        k = rng.randrange(2, 9)
        stacks = [rng.randrange(1, 9000) for _ in range(k)]
        pay = [50, 30, 20][:k]
        full = agent.icm(stacks, pay)
        for i in range(k):
            assert abs(agent.icm_one(stacks, i, pay) - full[i]) < 1e-6, (stacks, i)
    print("equity tables loaded for hole-card counts:", sorted(agent._HANDS) or "none")
    if 2 in agent._HANDS:
        p, eq = agent.hand_strength(("As", "Ah"), 1)
        assert p == 0.0 and 0.83 < eq < 0.87, (p, eq)
        p, eq = agent.hand_strength(("7c", "2d"), 1)
        assert p > 0.9 and 0.30 < eq < 0.38, (p, eq)
    if 3 in agent._HANDS:
        share = sum(agent.hand_strength(c, 3)[0] < 0.10
                    for c in __import__("itertools").combinations(fake_sdk.DECK, 3)) / 22100
        assert 0.08 < share < 0.12, f"top 10% of three-card hands covers {share:.1%}"
    # Calling an all-in as an underdog on the bubble must look worse than folding.
    ev_fold, ev_in = agent._allin_ev([50, 30, 20], 4, 3000, 3000, 3400, 0, [4000, 6000], 0.45, 0.0)
    assert ev_fold > ev_in, (ev_fold, ev_in)
    # Facing an all-in bigger than our stack: chips we cannot match are not winnable.
    # Four left, we have 500 behind with 200 posted; a 5,000 stack shoves.
    def need(uncalled):
        lo, hi = 0.0, 1.0
        for _ in range(40):
            mid = (lo + hi) / 2
            f, c = agent._allin_ev([50, 30, 20], 4, 500, 500, 5300, 0, [3000, 3000], mid, 0.0, uncalled)
            lo, hi = (mid, hi) if c < f else (lo, mid)
        return hi
    assert need(4300) > need(0) + 0.15, (need(4300), need(0))
    print(f"all-in call, uncalled chips handled: needs {need(4300):.0%} to call "
          f"(the old accounting said {need(0):.0%})")
    # Two boards: a split result returns about what we put in, so a 50% share
    # with frequent splits needs less than a 50% all-or-nothing gamble.
    a = agent._allin_ev([50, 30, 20], 4, 2000, 2000, 2300, 0, [3000, 3000], 0.5, 0.0, 0, 0.0)
    b = agent._allin_ev([50, 30, 20], 4, 2000, 2000, 2300, 0, [3000, 3000], 0.5, 0.0, 0, 0.5)
    assert b[1] > a[1] and abs(a[0] - b[0]) < 1e-9, (a, b)
    print(f"split results: all-in worth {a[1]:.2f} points all-or-nothing, {b[1]:.2f} with half the outcomes split")
    if agent._VS_RANGE:
        assert abs(agent.eq_vs_range(("As", "Ah"), 100, 0) - 0.852) < 0.01
        assert agent.eq_vs_range(("Kd", "9s"), 20, 0) < agent.eq_vs_range(("Kd", "9s"), 100, 0) - 0.15
        assert agent.eq_vs_range(("Kd", "9s", "2c"), 20, 0.33) == 0.33
        print("range table loaded: K9o wins "
              f"{agent.eq_vs_range(('Kd', '9s'), 20, 0):.0%} against a top-20% hand, "
              f"{agent.eq_vs_range(('Kd', '9s'), 100, 0):.0%} against a random one")
    sample = os.path.join(HERE, "..", "analysis", "data", "field_sample.json")
    if os.path.exists(sample):
        import json
        saved = [dict(x) for x in (agent._F_ALLFOLD, agent._F_FOLD1, agent._F_CALLER, agent._F_SHOVER)]
        agent._apply_field(json.load(open(sample)))
        p, measured = agent._fold_prob(agent.STYLES[0], 2, "<=8")
        assert measured and 0.0 < p < 1.0, (p, measured)
        p3 = agent._fold_prob(agent.STYLES[0], 3, "<=8")[0]
        p4 = agent._fold_prob(agent.STYLES[0], 4, "<=8")[0]
        assert abs(p3 - p4) < 0.12, f"all-fold rate jumps between 3 and 4 behind: {p3:.2f} vs {p4:.2f}"
        assert agent._fold_prob(agent.STYLES[0], 0, "<=8")[0] == 0.0
        print(f"field model read: everyone folds to a shove with 2 behind {p:.0%} of the time")
        try:
            agent._apply_field({"schema_version": 99})
            raise SystemExit("bad schema was accepted")
        except ValueError:
            pass
        for store, old in zip((agent._F_ALLFOLD, agent._F_FOLD1, agent._F_CALLER, agent._F_SHOVER), saved):
            store.clear()
            store.update(old)
    # Two bigger stacks all-in ahead of us: both their excesses are unwinnable.
    S = fake_sdk.Seat
    st2 = fake_sdk.State(seat=0, seats=[S(0, 500, 200, "active"), S(1, 0, 5000, "all_in"),
                                        S(2, 0, 4000, "all_in"), S(3, 3000, 0, "folded")])
    assert agent._scan(st2, 700)[6] == 4300 + 3300, agent._scan(st2, 700)
    # Per-seat records: seat 3 folds to a raise twice, seat 5 calls once.
    E = __import__("collections").namedtuple("E", "kind seat amount")
    rec = list(agent._MEM_NEW)
    feed = [E("hand", None, 1), E("raise", 1, 60), E("fold", 3, 0), E("call", 5, 60), E("board", None, 0),
            E("fold", 5, 0), E("hand", None, 2), E("fold", 2, 0), E("raise", 1, 60), E("fold", 3, 0)]
    agent._observe(fake_sdk.State(seat=0, events=feed), rec)
    obs = rec[3:]
    assert (obs[6], obs[7]) == (2, 2) and (obs[10], obs[11]) == (1, 0) and obs[4] == 0, obs
    print("per-seat records: ok")
    # Discard: keep the cards that work on both boards.
    def disc(cards, b1, b2):
        st = fake_sdk.State(cards=tuple(cards), board=tuple(b1), phase="discard",
                            variant={"boards": [list(b1), list(b2)]},
                            legal_actions=[fake_sdk.Legal("discard")])
        return cards[agent._discard(st).cards[0]]
    assert disc(["As", "Ah", "7c"], ["Ad", "Kc", "2s", "9h"], ["Qd", "Jc", "3s", "4h"]) == "7c"
    assert disc(["7c", "As", "Ah"], ["Ad", "Kc", "2s", "9h"], ["Qd", "Jc", "3s", "4h"]) == "7c"
    assert disc(["Ks", "Qs", "2d"], ["As", "7s", "9h", "3c"], ["Kd", "Qh", "5c", "8d"]) == "2d"
    assert disc(["9c", "9d", "As"], ["9h", "4s", "2d", "Kc"], ["Ah", "Ad", "7c", "3s"]) == "As"   # trip nines + two pair beats trip aces + one pair
    print("discard choices: ok (exact ranks via eval7)" if agent._e7 else
          "discard choices: ok (eval7 not installed here: category fallback)")
    assert agent.style_for("table-42") is agent.style_for("table-42")
    assert agent.style_for(None) in agent.STYLES
    print("unit checks: ok")

    # 2. Odd states: must not raise, and must be legal when anything is offered.
    for name, state in fake_sdk.odd_states(rng):
        for memory in (b"", b"\x00", b"garbage" * 100, None):
            try:
                action, mem = bot.act(state, memory)
            except Exception as e:  # act() must never raise
                failures.append(f"{name}: raised {e!r}")
                continue
            why = illegal(state, action)
            if why:
                failures.append(f"{name}: {why}")
            if not isinstance(mem, (bytes, bytearray)):
                failures.append(f"{name}: memory is {type(mem).__name__}")
    print("odd states: checked")

    # 3. Random states: legality plus timing, with memory carried call to call.
    states = [random_state for random_state in
              (fake_sdk.random_state(rng, rng.choice((2, 2, 3))) for _ in range(N_RANDOM))]
    # The 100,000 prepared states are test baggage the real bot never holds.
    # Freeze them so Python's garbage collector does not scan them mid-decision
    # and charge that pause to the bot.
    import gc
    gc.collect()
    gc.freeze()
    kinds = {}
    by_style = {}
    times = []
    memory = b""
    clock = time.perf_counter_ns
    for state in states:
        t0 = clock()
        action, memory = bot.act(state, memory)
        times.append(clock() - t0)
        why = illegal(state, action)
        if why:
            failures.append(f"random: {why} for {action!r}")
        kinds[action.kind] = kinds.get(action.kind, 0) + 1
        mix = by_style.setdefault(agent.style_of(state).name, {})
        mix[action.kind] = mix.get(action.kind, 0) + 1
    if len(memory) > 65536:
        failures.append(f"memory grew to {len(memory)} bytes")
    if len(by_style) != len(agent.STYLES):
        failures.append(f"styles used: {sorted(by_style)}; expected {len(agent.STYLES)}")

    times.sort()
    n = len(times)
    us = lambda ns: ns / 1000.0
    print(f"random states: {n:,} decisions")
    print("  actions: " + ", ".join(f"{k} {v / n:.1%}" for k, v in sorted(kinds.items())))
    for name, mix in sorted(by_style.items()):
        total = sum(mix.values())
        print(f"  {name}: {total / n:.1%} of tables; "
              + ", ".join(f"{k} {v / total:.1%}" for k, v in sorted(mix.items())))
    print(f"  time per decision (microseconds): median {us(times[n // 2]):.1f}, "
          f"99% {us(times[int(n * 0.99)]):.1f}, 99.9% {us(times[int(n * 0.999)]):.1f}, "
          f"max {us(times[-1]):.1f}")
    over = sum(t > BUDGET_NS for t in times)
    print(f"  over the 1 ms budget: {over} of {n:,}")

    if failures:
        print(f"\nFAILED: {len(failures)} problem(s)")
        for f in failures[:20]:
            print("  -", f)
        return 1
    if over:
        print("\nLEGAL but SLOW: some decisions exceeded 1 ms on this machine")
        return 2
    print("\nPASS: every action legal, no exceptions, all decisions under 1 ms")
    return 0


if __name__ == "__main__":
    sys.exit(main())

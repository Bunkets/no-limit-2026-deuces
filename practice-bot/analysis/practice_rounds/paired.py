"""Paired test: the same tables (seed, seats, opponents) played twice, once with bot A in
the hero seat and once with bot B. Everything else is identical, so the per-table
difference isolates the change.

  ~/work/starter-kit/.venv/bin/python paired.py OUT.csv SEED FIRST LAST BOT_A BOT_B OPP [OPP x6]

Writes one row per table: points, place, hero decisions over 1 ms / exceptions / illegal
actions, and short-stack spots (12 big blinds or less, facing an all-in before the flop):
how many, and how many we put chips in.
"""
import asyncio, csv, gc, importlib.util, os, sys, time
from poker_agent_protocol.runner import Reply, BotError
from poker_engine.scoring import table_places, table_points
from poker_engine.seating import seat_iteration
from poker_engine.table import SitAndGo, TableRules
from poker_engine.variant import load_variant
import poker_engine.play as play


def load(folder, n):
    folder = os.path.abspath(folder)
    sys.path.insert(0, folder)
    sys.modules.pop("dbp", None)
    spec = importlib.util.spec_from_file_location("agent_%d" % n, os.path.join(folder, "agent.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sys.path.remove(folder)
    return mod.Agent()


class Seat:
    def __init__(self, agent, rec=None):
        self.agent, self.rec = agent, rec

    async def act(self, state, memory):
        rec = self.rec
        spot = False
        if rec is not None and state.phase == "betting" and not state.board and state.to_call > 0:
            bb = state.blinds.big_blind if hasattr(state.blinds, "big_blind") else max(state.blinds)
            mine = next(s for s in state.seats if s.seat == state.seat)
            if mine.stack + mine.bet <= 12 * bb and any(
                    s.seat != state.seat and s.status != "folded" and s.status != "busted"
                    and s.stack == 0 and s.bet > 0 for s in state.seats):
                spot = True
        gc.disable()
        t = time.perf_counter_ns()
        try:
            action, mem = self.agent.act(state, memory)
        except Exception as e:
            gc.enable()
            if rec is not None:
                rec["exc"] += 1
            raise BotError(str(e))
        dt = time.perf_counter_ns() - t
        gc.enable()
        if rec is not None:
            if dt > 1_000_000:
                rec["slow"] += 1
            if spot:
                rec["spots"] += 1
                if action.kind in ("call", "raise"):
                    rec["in"] += 1
        return Reply(action, mem, 0.0)


async def main():
    out, seed, first, last = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    dirs = sys.argv[5:]
    assert len(dirs) == 9
    agents = [load(d, i) for i, d in enumerate(dirs)]
    labels = ["hero"] + ["opp%d" % i for i in range(7)]
    rules = TableRules(variant="double_board_turn_discard", players=8, decision_ms=1.0, hand_cap=250)
    variant = load_variant(rules.variant)
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["table", "arm", "points", "place", "final_chips", "hands", "slow", "exceptions", "illegal", "spots", "went_in"])
        for n in range(first, last):
            seating = seat_iteration(labels, seed=seed, iteration=n, table_size=8)[0]
            for arm in (0, 1):
                rec = {"slow": 0, "exc": 0, "spots": 0, "in": 0}
                bots, hero_seat = [], None
                for i, s in enumerate(seating):
                    if s.entry == "hero":
                        hero_seat = i
                        bots.append(Seat(agents[arm], rec))
                    else:
                        bots.append(Seat(agents[2 + int(s.entry[3:])]))
                table = SitAndGo(rules=rules, variant=variant, table_id="local-%d" % n, seed="%s:%d" % (seed, n))
                res = await play.play_table(table, bots)
                pts = table_points(res, table.payouts)[hero_seat]
                w.writerow([n, "AB"[arm], round(pts, 4), table_places(res)[hero_seat], res.final_stacks[hero_seat],
                            res.hands_played, rec["slow"], rec["exc"], res.failures[hero_seat] - rec["exc"], rec["spots"], rec["in"]])
            f.flush()

asyncio.run(main())

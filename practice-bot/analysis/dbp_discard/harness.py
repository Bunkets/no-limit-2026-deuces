"""Local test harness: real engine, bots called in-process, every decision timed.

  ~/work/starter-kit/.venv/bin/python harness.py TABLES SEED BOTDIR [BOTDIR ...]   (2-10 dirs, repeat for seats)

Reports per bot folder: average tournament points, finish places, average final chips,
and failures split into over-1-ms decisions, exceptions and illegal actions, plus decision
times by phase. Unlike `poker-agent play`, a slow decision is still applied, so the
strategy result is not blurred by this machine's load; slow decisions are counted instead.
Single process: run it on an otherwise idle machine for timing claims.
"""
import asyncio, gc, importlib.util, sys, time, os
from collections import Counter, defaultdict
from poker_agent_protocol.runner import Reply, BotError
from poker_engine.scoring import table_places, table_points
from poker_engine.seating import seat_iteration
from poker_engine.table import SitAndGo, TableRules
from poker_engine.variant import DEFAULT_VARIANT, load_variant
import poker_engine.play as play

LIMIT_NS = 1_000_000
stats = defaultdict(lambda: {"slow": 0, "exc": 0, "times": defaultdict(list), "checks": Counter()})


def load(folder, n):
    folder = os.path.abspath(folder)
    sys.path.insert(0, folder)
    for m in ("dbp",):
        sys.modules.pop(m, None)             # each folder gets its own helper modules
    spec = importlib.util.spec_from_file_location("agent_%d" % n, os.path.join(folder, "agent.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sys.path.remove(folder)
    return mod.Agent()


class InProcess:
    def __init__(self, label, agent):
        self.label, self.agent = label, agent

    async def act(self, state, memory):
        st = stats[self.label]
        phase = state.phase
        if phase == "betting":
            phase = ("preflop", "", "", "flop", "turn", "river")[len(state.board)] if len(state.board) in (0, 3, 4, 5) else "betting"
        # interface checks against the real engine
        b = state.variant.get("boards")
        if not (isinstance(b, (list, tuple)) and len(b) == 2 and tuple(b[0]) == tuple(state.board)):
            st["checks"]["boards shape unexpected"] += 1
        if state.phase == "discard":
            if len(state.cards) != 3 or len(b[0]) != 4 or len(b[1]) != 4:
                st["checks"]["discard state unexpected"] += 1
            if [l.kind for l in state.legal_actions] != ["discard"]:
                st["checks"]["discard legal actions unexpected"] += 1
        elif len(state.board) == 5 and len(state.cards) != 2:
            st["checks"]["river with 3 cards"] += 1
        # The engine shares this process; keep ITS garbage collection out of the bot's time.
        gc.disable()
        t = time.perf_counter_ns()
        try:
            action, mem = self.agent.act(state, memory)
        except Exception as e:
            gc.enable()
            st["exc"] += 1
            raise BotError(str(e))
        dt = time.perf_counter_ns() - t
        gc.enable()
        st["times"][phase].append(dt)
        if dt > LIMIT_NS:
            st["slow"] += 1
        if action.kind == "raise":
            la = state.can("raise")
            if la is None or not (la.min_amount <= action.amount <= la.max_amount):
                st["checks"]["raise outside legal range"] += 1
        return Reply(action, mem, 0.0)


async def main():
    tables, seed, dirs = int(sys.argv[1]), sys.argv[2], sys.argv[3:]
    agents = {d: load(d, i) for i, d in enumerate(dict.fromkeys(dirs))}
    labels = ["%s#%d" % (os.path.basename(os.path.abspath(d)), i) for i, d in enumerate(dirs)]
    group = {l: os.path.basename(os.path.abspath(d)) for l, d in zip(labels, dirs)}
    rules = TableRules(variant="double_board_turn_discard", players=len(dirs), decision_ms=1.0, hand_cap=250)
    variant = load_variant(rules.variant)
    pts, places, chips, illegal, decisions = defaultdict(list), defaultdict(Counter), defaultdict(list), Counter(), Counter()
    for n in range(tables):
        seating = seat_iteration(labels, seed=seed, iteration=n, table_size=len(dirs))[0]
        table = SitAndGo(rules=rules, variant=variant, table_id="local-%d" % n, seed="%s:%d" % (seed, n))
        bots = [InProcess(group[s.entry], agents[dirs[labels.index(s.entry)]]) for s in seating]
        before = {g: stats[g]["exc"] for g in set(group.values())}
        res = await play.play_table(table, bots)
        for seat, (a, (v, pl)) in enumerate(zip(seating, zip(table_points(res, table.payouts), table_places(res)))):
            g = group[a.entry]
            pts[g].append(v); places[g][pl] += 1; chips[g].append(res.final_stacks[seat])
            illegal[g] += res.failures[seat]; decisions[g] += res.decisions[seat]
    print("tables %d  seed %s  variant %s  seats %s" % (tables, seed, rules.variant, dict(Counter(group.values()))))
    for g in sorted(pts):
        st = stats[g]; x = pts[g]; n = len(x); m = sum(x) / n
        sd = (sum((v - m) ** 2 for v in x) / max(1, n - 1)) ** 0.5
        ill = illegal[g] - st["exc"]
        print("\n%s: %d seat-tables, %d decisions" % (g, n, decisions[g]))
        print("  points per table %.2f +- %.2f (standard error; seats at one table are not independent)" % (m, sd / n ** 0.5))
        print("  places 1-8: %s" % [places[g][i] for i in range(1, len(dirs) + 1)])
        print("  average final chips %.0f   (wins: %d)" % (sum(chips[g]) / n, places[g][1]))
        print("  FAILURES  over 1 ms: %d   exceptions: %d   illegal actions: %d" % (st["slow"], st["exc"], ill))
        for ph in ("preflop", "flop", "turn", "discard", "river"):
            ts = sorted(st["times"].get(ph, []))
            if ts:
                print("  %-8s n=%-7d microseconds: median %.0f  99%% %.0f  99.9%% %.0f  max %.0f" % (
                    ph, len(ts), ts[len(ts) // 2] / 1e3, ts[int(len(ts) * .99)] / 1e3, ts[min(len(ts) - 1, int(len(ts) * .999))] / 1e3, ts[-1] / 1e3))
        print("  interface checks failed: %s" % (dict(st["checks"]) or "none"))

asyncio.run(main())

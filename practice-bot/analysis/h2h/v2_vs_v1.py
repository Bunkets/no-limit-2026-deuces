"""Plain hold'em head-to-head: current bot (bot/) against the frozen v1 (lab/bot_v1)."""
import importlib.util, math, os, random, sys
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, os.path.join(ROOT, "sim"))
import simulator as S          # registers the fake SDK and imports bot/agent.py

spec = importlib.util.spec_from_file_location("agent_v1", os.path.join(ROOT, "lab", "bot_v1", "agent.py"))
v1 = importlib.util.module_from_spec(spec); spec.loader.exec_module(v1)
_V1 = v1.Agent()
def _tid(mod, name):
    i = 0
    while mod.style_for(f"sim-{i}").name != name: i += 1
    return f"sim-{i}"
for name in ("baseline", "aggressive"):
    S.BOTS[f"v2_{name}"] = (S.BOTS[name][0], S.BOTS[name][1])
    S.BOTS[f"v1_{name}"] = (_V1, _tid(v1, name))
S.LINEUPS.clear()
S.LINEUPS["baseline: 4 v2 against 4 v1"] = ["v2_baseline"] * 4 + ["v1_baseline"] * 4
S.LINEUPS["aggressive: 4 v2 against 4 v1"] = ["v2_aggressive"] * 4 + ["v1_aggressive"] * 4
S.LINEUPS["v2 baseline, v2 aggressive, v1 baseline, v1 aggressive (2 each)"] = (
    ["v2_baseline"] * 2 + ["v2_aggressive"] * 2 + ["v1_baseline"] * 2 + ["v1_aggressive"] * 2)
S.LINEUPS["scripted field: 1 each of four ours + 2 check_or_fold, 1 min_raiser, 1 station"] = (
    ["v2_baseline", "v2_aggressive", "v1_baseline", "v1_aggressive",
     "check_or_fold", "check_or_fold", "min_raiser", "calling_station"])

def chunk(job):
    return S._chunk(job)

if __name__ == "__main__":
    tables = int(sys.argv[1]) if len(sys.argv) > 1 else 4000
    with Pool(3) as pool:
        for name in S.LINEUPS:
            jobs = [(name, 7000 + i, 100) for i in range(tables // 100)]
            rows, fails = [], {}
            for r, f, h, c in pool.imap_unordered(chunk, jobs):
                rows += r
                for k, x in f.items(): fails[k] = fails.get(k, 0) + x
            n = len(rows); print(name, f"({n} tables)")
            for lb in sorted(rows[0], key=lambda lb: -sum(r[lb] for r in rows)):
                xs = [r[lb] for r in rows]; m = sum(xs) / n
                se = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1) / n)
                print(f"  {lb:16s} {m:6.2f} +/- {2*se:.2f}  failed {fails.get(lb, 0)}")

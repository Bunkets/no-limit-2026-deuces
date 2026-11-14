import random, json, sys
sys.path.insert(0, "/home/ubuntu/work/clone/bot")
import dbp
import importlib.util
spec = importlib.util.spec_from_file_location("clagent", "/home/ubuntu/work/clone/bot/agent.py")
# strength function without loading the agent's SDK: re-define here identically
def _val(rk):
    v = rk[0] * 1e8; m = 15 ** 4
    for x in rk[1:6]:
        v += x * m; m //= 15
    return v
def strength(cards, boards):
    best = -1.0
    for i, j in ((0, 1), (0, 2), (1, 2)):
        tot = 0.0
        for bd in boards: tot += _val(dbp.rank((cards[i], cards[j]) + tuple(bd)))
        if tot > best: best = tot
    return best
DECK = [r + s for r in dbp.RANKS for s in "shdc"]
rng = random.Random(7)
out = {}
for street, n in ((1, 3), (2, 4), (3, 5)):
    xs = []
    for _ in range(6000):
        d = rng.sample(DECK, 3 + 2 * n)
        xs.append(strength(d[:3], (d[3:3 + n], d[3 + n:3 + 2 * n])))
    xs.sort()
    out[str(street)] = [xs[int(i * (len(xs) - 1) / 400)] for i in range(401)]
json.dump(out, open("/home/ubuntu/work/clone/bot/strength_q.json", "w"))
print("ok")

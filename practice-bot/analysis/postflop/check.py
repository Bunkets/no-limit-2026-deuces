"""consistency of the bucket with eval7 on the river (2 hole cards) + independent timing"""
import random, timeit, importlib.util, eval7
spec = importlib.util.spec_from_file_location("pp", "../postflop_patch.py"); pp = importlib.util.module_from_spec(spec); spec.loader.exec_module(pp)
rnd = random.Random(11); deck = [r + s for r in "23456789TJQKA" for s in "cdhs"]
bad = 0; n = 0; need = {7: 2, 8: 3, 9: 4, 10: 5, 11: 6}
miss = 0
for _ in range(40000):
    d = rnd.sample(deck, 7); h = d[:2]; b = d[2:]
    m = pp._ps_bucket(h, b) // 12
    t = eval7.evaluate([eval7.Card(c) for c in d]) >> 24
    tb = eval7.evaluate([eval7.Card(c) for c in b]) >> 24
    n += 1
    if m in need and t < need[m]: bad += 1
    if t > tb and t >= 2 and m < 2: miss += 1        # eval7 says we improved the board to two pair+ but bucket says nothing
    if t == tb and t <= 1 and m >= 7: bad += 1
print("river cases", n, "bucket claims more than eval7:", bad, "| eval7 improved to two pair+ but bucket < pair:", miss)
cases = []
for _ in range(3000):
    d = rnd.sample(deck, 11); cases.append((d[:3], (d[3:7], d[7:11])))
def run():
    f = pp.postflop_share
    for h, bb in cases: f(h, bb, 3)
print("timeit turn, both boards: %.2f us per call" % (min(timeit.repeat(run, number=1, repeat=7)) / len(cases) * 1e6))

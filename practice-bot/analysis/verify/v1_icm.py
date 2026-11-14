import random, common
agent = common.load_agent()
random.seed(1)
P = [50, 30, 20]
worst_one = worst_all = 0.0; n = 0
for trial in range(600):
    k = random.randint(2, 8)
    mode = random.random()
    if mode < 0.6: st = [random.randint(1, 8000) for _ in range(k)]
    elif mode < 0.8: st = [random.choice([1, 20, 16000, 2000, 5]) for _ in range(k)]
    else:
        st = [random.randint(0, 4000) for _ in range(k)]   # allow zero stacks
        if sum(st) == 0: st[0] = 5
    ref = common.mh(st, P)
    for pay in (P, P + [0] * (8 - 3), P[:k]):
        a = agent.icm(st, pay); m = common.mh(st, pay)
        worst_all = max(worst_all, max(abs(x - y) for x, y in zip(a, m)))
        for i in range(k):
            worst_one = max(worst_one, abs(agent.icm_one(st, i, pay) - m[i]))
    assert abs(sum(ref) - sum(P[:sum(1 for s in st if s > 0)])) < 1e-9
    n += 1
print("trials", n, "max |icm - mine|", worst_all, "max |icm_one - mine|", worst_one)
print("example 8x2000:", agent.icm_one([2000]*8, 0, P), common.mh([2000]*8, P)[0])
print("example [5000,3000,1000,500]:", [round(agent.icm_one([5000,3000,1000,500], i, P),4) for i in range(4)], [round(x,4) for x in common.mh([5000,3000,1000,500], P)])

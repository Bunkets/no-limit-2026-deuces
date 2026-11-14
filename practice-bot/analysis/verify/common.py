import os, sys
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
def load_agent():
    sys.path.insert(0, os.path.join(ROOT, "tests"))
    import fake_sdk
    sys.modules["poker_agent_sdk"] = fake_sdk
    sys.path.insert(0, os.path.join(ROOT, "bot"))
    sys.dont_write_bytecode = True
    import agent
    return agent
def mh(stacks, payouts):
    """Malmuth-Harville by brute-force enumeration of finishing orders of the top len(payouts) places."""
    import itertools
    n = len(stacks); out = [0.0] * n
    live = [i for i in range(n) if stacks[i] > 0]
    k = min(len(payouts), len(live))
    for perm in itertools.permutations(live, k):
        p = 1.0; rem = float(sum(stacks[i] for i in live))
        for i in perm:
            p *= stacks[i] / rem; rem -= stacks[i]
        for place, i in enumerate(perm):
            out[i] += p * payouts[place]
    return out

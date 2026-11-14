"""Exact chip model of heads-up all-in spots vs agent._allin_ev.
A table is a list of players: dict(name, behind, bet, live). Hero commits everything; listed callers call
(all-in or matching); everybody else folds. Side pots resolved exactly. ICM by brute-force Malmuth-Harville."""
import common, json
agent = common.load_agent()
PAY = [50, 30, 20]

def points(final, hero, n_alive):
    """final: stacks after the hand of all players alive before the hand. Returns hero's expected points."""
    if final[hero] <= 0:
        return PAY[n_alive - 1] if n_alive <= len(PAY) else 0.0   # (sole buster in all scenarios here)
    live = [i for i, s in enumerate(final) if s > 0]
    st = [final[i] for i in live]
    return common.mh(st, PAY[:len(st)])[live.index(hero)]

def showdown(players, hero, callers, winner_rank):
    """Hero and callers go to showdown; winner_rank = list of player indices best hand first."""
    contrib = [p["bet"] for p in players]; behind = [p["behind"] for p in players]
    H = contrib[hero] + behind[hero]
    top = max(contrib)
    target = max(H, top)                      # hero is all-in; callers match the highest bet as far as they can
    contrib[hero] = H; behind[hero] = 0
    for c in callers:
        add = min(behind[c], max(0, target - contrib[c])); contrib[c] += add; behind[c] -= add
    inhand = [hero] + list(callers)
    # refund any unmatched excess of the largest contributor among the in-hand players
    srt = sorted(inhand, key=lambda i: -contrib[i])
    second = contrib[srt[1]] if len(srt) > 1 else 0
    big = srt[0]
    dead_max = max([contrib[i] for i in range(len(players)) if i not in inhand] or [0])
    cap = max(second, dead_max)
    if contrib[big] > cap:
        behind[big] += contrib[big] - cap; contrib[big] = cap
    # side pots
    levels = sorted(set(contrib[i] for i in inhand))
    prev = 0
    for lv in levels:
        pot = sum(min(c, lv) - min(c, prev) for c in contrib)
        elig = [i for i in inhand if contrib[i] >= lv]
        w = next(i for i in winner_rank if i in elig)
        behind[w] += pot; prev = lv
    left = sum(max(0, c - prev) for c in contrib)     # dead chips above the top level (none in these spots)
    assert left == 0, left
    return behind

def fold_result(players, hero, winner):
    behind = [p["behind"] for p in players]
    behind[winner] += sum(p["bet"] for p in players)
    return behind

def run(name, players, hero, villain, eq, fold_prob=0.0, pass_uncalled=True, callers=None, eq_split=None, note=""):
    n_alive = len(players); callers = callers or [villain]
    tot0 = sum(p["behind"] + p["bet"] for p in players)
    f = fold_result(players, hero, villain)
    if len(callers) == 1:
        w = showdown(players, hero, callers, [hero, villain]); l = showdown(players, hero, callers, [villain, hero])
        for x in (f, w, l): assert sum(x) == tot0
        Wp, Lp, Fp = points(w, hero, n_alive), points(l, hero, n_alive), points(f, hero, n_alive)
        commit = eq * Wp + (1 - eq) * Lp
    else:   # two callers: hero wins everything he can with prob eq; else the best villain hand is callers[0]/[1] 50:50
        w = showdown(players, hero, callers, [hero] + callers)
        l1 = showdown(players, hero, callers, callers + [hero]); l2 = showdown(players, hero, callers, callers[::-1] + [hero])
        Wp, Fp = points(w, hero, n_alive), points(f, hero, n_alive)
        Lp = 0.5 * (points(l1, hero, n_alive) + points(l2, hero, n_alive))
        commit = eq * Wp + (1 - eq) * Lp
    if fold_prob > 0:
        a = [p["behind"] for p in players]; a[hero] += sum(p["bet"] for p in players)
        commit = fold_prob * points(a, hero, n_alive) + (1 - fold_prob) * commit
    # inputs the bot would build from the engine state
    pot = sum(p["bet"] for p in players); top = max(p["bet"] for i, p in enumerate(players) if i != hero)
    my_bet = players[hero]["bet"]; stack = players[hero]["behind"]; to_call = top - my_bet
    vstack = players[villain]["behind"]
    others = [p["behind"] for i, p in enumerate(players) if i not in (hero, villain) and p["behind"] > 0]
    unc = (top - my_bet - stack) if pass_uncalled else 0
    bf, bc = agent._allin_ev(PAY, n_alive, stack, to_call, pot, vstack, others, eq, fold_prob, unc)
    # required equity (fold_prob = 0 part): eq* with eq*W+(1-eq)*L = F
    need_true = (Fp - Lp) / (Wp - Lp) if Wp != Lp else float("nan")
    _, w_b = agent._allin_ev(PAY, n_alive, stack, to_call, pot, vstack, others, 1.0, 0.0, unc)
    _, l_b = agent._allin_ev(PAY, n_alive, stack, to_call, pot, vstack, others, 0.0, 0.0, unc)
    need_bot = (bf - l_b) / (w_b - l_b) if w_b != l_b else float("nan")
    r = dict(case=name, hero_final_win=w[hero], hero_final_lose=(l if len(callers) == 1 else l1)[hero],
             my_fold=round(Fp, 4), bot_fold=round(bf, 4), my_commit=round(commit, 4), bot_commit=round(bc, 4),
             d_fold=round(bf - Fp, 4), d_commit=round(bc - commit, 4),
             need_eq_true=round(need_true, 4), need_eq_bot=round(need_bot, 4), need_eq_err=round(need_bot - need_true, 4), note=note)
    print(json.dumps(r)); return r

def P(behind, bet=0): return {"behind": behind, "bet": bet}
R = []
# (a) first-in shove 8bb (bb=100) from the button, big blind has the same 800 stack; 8 players
R.append(run("a: first-in 8bb shove, BB equal stack calls", [P(800), P(1950, 50), P(700, 100), P(2500), P(1700), P(3000), P(2200), P(3000)], 0, 2, 0.42, 0.62))
R.append(run("a2: same from the small blind", [P(750, 50), P(700, 100), P(1950), P(2500), P(1700), P(3000), P(2200), P(3050)], 0, 1, 0.42, 0.62))
R.append(run("a3: first-in 8bb shove, BB shorter (400 total)", [P(800), P(1950, 50), P(300, 100), P(2500), P(1700), P(3000), P(2600), P(3000)], 0, 2, 0.42, 0.62))
R.append(run("a4: first-in 8bb shove, BB bigger (2100 total)", [P(800), P(1950, 50), P(2000, 100), P(2500), P(1700), P(3000), P(900), P(3000)], 0, 2, 0.42, 0.62))
# (b) we are BB with 800 total; button is all-in for 5000 (covers us 6x)
R.append(run("b: call all-in from stack covering us 6x", [P(700, 100), P(0, 5000), P(1950, 50), P(2500), P(1700), P(1000), P(1000), P(1950)], 0, 1, 0.45))
R.append(run("b2: same but uncalled NOT passed (old behaviour)", [P(700, 100), P(0, 5000), P(1950, 50), P(2500), P(1700), P(1000), P(1000), P(1950)], 0, 1, 0.45, pass_uncalled=False))
R.append(run("b3: big non-all-in raise (to 3000, 2000 behind) covering us", [P(700, 100), P(2000, 3000), P(1950, 50), P(2500), P(1700), P(1000), P(1000), P(1950)], 0, 1, 0.45))
# (c) we are BB with 2000 total; button all-in for 500
R.append(run("c: call all-in from a smaller stack", [P(1900, 100), P(0, 500), P(1950, 50), P(2500), P(1700), P(3000), P(2000), P(2300)], 0, 1, 0.45))
# (d) three-handed; bust pays 20
R.append(run("d: 3-handed, we (BB, 700 total) call covering SB shove", [P(600, 100), P(0, 9300), P(6000)], 0, 1, 0.45))
R.append(run("d2: 3-handed, first-in shove from button, BB covers", [P(1200), P(5950, 50), P(8700, 100)], 0, 2, 0.40, 0.55))
R.append(run("d3: 3-handed, we cover the all-in SB (winning busts him)", [P(7900, 100), P(0, 2000), P(6000)], 0, 1, 0.45))
# extra: beyond the one-opponent model
R.append(run("e: first-in shove with LESS than the big blind (stack 60, BB 100)", [P(60), P(1950, 50), P(1900, 100), P(2500), P(1700), P(3000), P(2740), P(2000)], 0, 2, 0.35, 0.0, pass_uncalled=False,
             note="first-in branch never passes uncalled"))
R.append(run("f: TWO covering all-ins ahead (5000 each), we have 800", [P(700, 100), P(0, 5000), P(0, 5000), P(1950, 50), P(1200), P(1000), P(1000)], 0, 1, 0.30, callers=[1, 2],
             note="n_top=2: second player's excess is counted as winnable"))
json.dump(R, open(common.os.path.join(common.os.path.dirname(common.os.path.abspath(__file__)), "v4_allin.json"), "w"), indent=1)

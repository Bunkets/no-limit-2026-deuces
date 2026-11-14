"""Stage 2: build each field's "best" set from the stage-1 sensitivity (take
every one-parameter move whose paired gain had z > Z_MIN), then evaluate
baseline, aggressive and the three best sets in all five fields on FRESH seeds
(two independent seeds, reported separately and pooled).
Usage: python3 stage2_cross.py [tables per seed, main fields] [stage-1 seed]"""
import json, os, sys
import arena, zoo

Z_MIN = 1.5
SEEDS = (101, 202)
WEIGHTS = {"F_early": 3 / 21, "F_mid": 7 / 21, "F_late": 11 / 21}   # rounds 1-2, 3-4, 5-6


def best_sets(stage1):
    sets, picks = {}, {}
    for fname, fd in stage1["fields"].items():
        best = {}
        for row in fd["rows"][1:]:
            z = row["diff"] / row["diff_se"] if row["diff_se"] else 0.0
            if z > Z_MIN and z > best.get(row["param"], (0, 0, 0))[1]:
                best[row["param"]] = (row["value"], z, row["diff"])
        sets[fname] = dict(zoo.BASELINE, **{k: v[0] for k, v in best.items()})
        picks[fname] = {k: {"value": v[0], "z": v[1], "stage1_gain": v[2]} for k, v in best.items()}
    return sets, picks


if __name__ == "__main__":
    n_main = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
    s1seed = int(sys.argv[2]) if len(sys.argv) > 2 else 11
    res = os.path.join(arena.HERE, "results")
    stage1 = json.load(open(os.path.join(res, f"stage1_sensitivity_seed{s1seed}.json")))
    sets, picks = best_sets(stage1)
    names = ["baseline", "aggressive", "best_early", "best_mid", "best_late"]
    specs = [zoo.BASELINE, zoo.AGGRESSIVE, sets["F_early"], sets["F_mid"], sets["F_late"]]
    out = {"sets": dict(zip(names, specs)), "picks": picks, "seeds": SEEDS, "fields": {}}
    for fname in ("F_early", "F_mid", "F_late", "F_tight", "F_wild"):
        n = n_main if fname in WEIGHTS else n_main // 3
        pts = [[] for _ in names]
        places = [[] for _ in names]
        per_seed = {}
        tps = fails = 0
        for seed in SEEDS:
            r = arena.run(zoo.FIELDS[fname], specs, n, seed)
            tps = r["tables_per_second"]
            fails += sum(r["fails"])
            per_seed[seed] = {}
            for k, nm in enumerate(names):
                pts[k] += r["points"][k]
                places[k] += r["places"][k]
                m, se, sd = arena.mean_se(r["points"][k])
                d, dse = arena.paired(r["points"][k], r["points"][0])
                per_seed[seed][nm] = {"mean": m, "se": se, "diff_vs_baseline": d, "diff_se": dse}
        fd = {"tables": 2 * n, "per_seed": per_seed, "pooled": {}, "tables_per_second": tps, "fails": fails}
        print(f"\n{fname}: {2*n} tables pooled over seeds {SEEDS}; {tps:.0f} tables/s; fails {fails}", flush=True)
        for k, nm in enumerate(names):
            m, se, sd = arena.mean_se(pts[k])
            d, dse = arena.paired(pts[k], pts[0])
            dist = [places[k].count(p) / len(places[k]) for p in range(9)]
            fd["pooled"][nm] = {"mean": m, "se": se, "sd": sd, "diff_vs_baseline": d, "diff_se": dse,
                                "place_share": dist}
            ps = "  ".join(f"s{s}: {per_seed[s][nm]['mean']:.2f} ({per_seed[s][nm]['diff_vs_baseline']:+.2f})" for s in SEEDS)
            print(f"  {nm:11s} {m:6.2f} +/- {1.96*se:.2f} sd {sd:.1f}  vs baseline {d:+.2f} +/- {1.96*dse:.2f} | {ps}", flush=True)
        d, dse = arena.paired(pts[1], pts[0])
        fd["aggressive_minus_baseline"] = {"diff": d, "se": dse}
        fd["pairwise"] = {a: {b: arena.paired(pts[i], pts[j]) for j, b in enumerate(names)} for i, a in enumerate(names)}
        out["fields"][fname] = fd
        json.dump(out, open(os.path.join(res, "stage2_cross.json"), "w"), indent=1)
    # Robust set and the value of reading the crowd (main fields only).
    main = list(WEIGHTS)
    score = {nm: {f: out["fields"][f]["pooled"][nm]["mean"] for f in main} for nm in names}
    wavg = {nm: sum(WEIGHTS[f] * score[nm][f] for f in main) for nm in names}
    mins = {nm: min(score[nm].values()) for nm in names}
    own = {"F_early": "best_early", "F_mid": "best_mid", "F_late": "best_late"}
    own_w = sum(WEIGHTS[f] * score[own[f]][f] for f in main)
    col_max = sum(WEIGHTS[f] * max(score[nm][f] for nm in names) for f in main)
    rob = max(names, key=lambda nm: wavg[nm])
    out["summary"] = {"weighted_avg": wavg, "min": mins, "robust_by_weighted_avg": rob,
                      "robust_by_min": max(names, key=lambda nm: mins[nm]),
                      "own_best_weighted": own_w, "column_max_weighted": col_max,
                      "value_of_crowd_reading_own_sets": own_w - wavg[rob],
                      "value_of_crowd_reading_column_max": col_max - wavg[rob]}
    json.dump(out, open(os.path.join(res, "stage2_cross.json"), "w"), indent=1)
    print("\nSUMMARY", json.dumps(out["summary"], indent=1))
    print("PICKS", json.dumps(picks, indent=1))

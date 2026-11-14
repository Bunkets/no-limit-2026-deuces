"""Stage 3 (experiment e): perfect-knowledge upper bound for two simple adaptations.
Usage: python3 stage3_oracle.py [tables] [seed]"""
import json, os, sys
import arena, zoo

if __name__ == "__main__":
    tables = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 303
    res = os.path.join(arena.HERE, "results")
    try:
        base = json.load(open(os.path.join(res, "stage2_cross.json")))["sets"]
    except Exception:
        base = {}
    out = {"tables": tables, "seed": seed, "fields": {}}
    for fname, key in (("F_early", "best_early"), ("F_late", "best_late")):
        b = base.get(key, zoo.BASELINE)
        names = ["plain", "oracle_steal", "oracle_shove", "oracle_both"]
        specs = [b,
                 {"cls": "oracle.OracleAgent", "params": dict(b, _shove=False)},
                 {"cls": "oracle.OracleAgent", "params": dict(b, _steal=False)},
                 {"cls": "oracle.OracleAgent", "params": dict(b)}]
        r = arena.run(zoo.FIELDS[fname], specs, tables, seed)
        print(f"\n{fname} (base set: {key}); fails {r['fails']}")
        rows = {}
        for nm, xs in zip(names, r["points"]):
            m, se, sd = arena.mean_se(xs)
            d, dse = arena.paired(xs, r["points"][0])
            rows[nm] = {"mean": m, "se": se, "diff": d, "diff_se": dse}
            print(f"  {nm:13s} {m:6.2f} +/- {1.96*se:.2f}   vs plain {d:+.2f} +/- {1.96*dse:.2f}", flush=True)
        out["fields"][fname] = rows
        json.dump(out, open(os.path.join(res, f"stage3_oracle_seed{seed}.json"), "w"), indent=1)

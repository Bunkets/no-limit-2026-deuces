"""Stage 4: follow-up prompted by the oracle result. Does opening wider than the
stage-1 grid help WITHOUT knowing opponent types? Paired against best_late.
Usage: python3 stage4_wide_open.py [tables] [seed]"""
import json, os, sys
import arena, zoo

if __name__ == "__main__":
    tables = int(sys.argv[1]) if len(sys.argv) > 1 else 1500
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 404
    res = os.path.join(arena.HERE, "results")
    b = json.load(open(os.path.join(res, "stage2_cross.json")))["sets"]["best_late"]
    variants = {"best_late": {}, "open .16/.45": dict(open_base=0.16, open_late=0.45),
                "open .25/.50": dict(open_base=0.25, open_late=0.50),
                "open .40/.50": dict(open_base=0.40, open_late=0.50)}
    out = {"tables": tables, "seed": seed, "fields": {}}
    for fname in ("F_early", "F_mid", "F_late"):
        r = arena.run(zoo.FIELDS[fname], [dict(b, **v) for v in variants.values()], tables, seed)
        print(f"\n{fname}; fails {r['fails']}")
        rows = {}
        for nm, xs in zip(variants, r["points"]):
            m, se, sd = arena.mean_se(xs)
            d, dse = arena.paired(xs, r["points"][0])
            rows[nm] = {"mean": m, "se": se, "diff": d, "diff_se": dse}
            print(f"  {nm:13s} {m:6.2f} +/- {1.96*se:.2f}   vs best_late {d:+.2f} +/- {1.96*dse:.2f}", flush=True)
        out["fields"][fname] = rows
        json.dump(out, open(os.path.join(res, f"stage4_wide_open_seed{seed}.json"), "w"), indent=1)

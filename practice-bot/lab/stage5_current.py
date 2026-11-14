"""Stage 5: the current bot (range tables, bug fix, in-table stealing) against
the frozen v1 and the lab's best v1 sets, paired on identical tables."""
import json, os, sys
import arena, zoo

if __name__ == "__main__":
    tables = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 606
    res = os.path.join(arena.HERE, "results")
    bl = json.load(open(os.path.join(res, "stage2_cross.json")))["sets"]["best_late"]
    H = "hero_cur.Hero"
    specs = {
        "v1 baseline": {},
        "v1 aggressive": dict(zoo.AGGRESSIVE),
        "v1 best_late": dict(bl),
        "v1 best_late_wide": dict(bl, open_base=0.40, open_late=0.50),
        "cur baseline": {"cls": H, "params": {"base": "baseline"}},
        "cur aggressive": {"cls": H, "params": {"base": "aggressive"}},
        "cur wide": {"cls": H, "params": {"base": "wide"}},
        "cur baseline, no steal": {"cls": H, "params": {"base": "baseline", "steal_full": 0}},
        "cur aggressive, no steal": {"cls": H, "params": {"base": "aggressive", "steal_full": 0}},
        "cur wide, no steal": {"cls": H, "params": {"base": "wide", "steal_full": 0}},
    }
    out = {"tables": tables, "seed": seed, "fields": {}}
    for fname in ("F_early", "F_mid", "F_late", "F_wild"):
        r = arena.run(zoo.FIELDS[fname], list(specs.values()), tables, seed)
        print(f"\n{fname}; failed decisions {r['fails']}; {r['tables_per_second']:.0f} tables/s")
        rows = {}
        for nm, xs in zip(specs, r["points"]):
            m, se, sd = arena.mean_se(xs)
            d, dse = arena.paired(xs, r["points"][0])
            rows[nm] = {"mean": m, "se": se, "diff_vs_v1_baseline": d, "diff_se": dse}
            print(f"  {nm:26s} {m:6.2f} +/- {1.96*se:.2f}   vs v1 baseline {d:+.2f} +/- {1.96*dse:.2f}", flush=True)
        out["fields"][fname] = rows
        json.dump(out, open(os.path.join(res, f"stage5_current_seed{seed}.json"), "w"), indent=1)

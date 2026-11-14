"""Stage 1: one-at-a-time sensitivity of every key parameter around the
baseline style, paired on identical tables, in F_early, F_mid and F_late.
Usage: python3 stage1_sensitivity.py [tables] [seed]"""
import json, os, sys
import arena, zoo

GRID = {
    "push_fold_bb": (8, 14), "shove_max": (0.35, 0.80), "fold_to_shove": (0.65, 0.90),
    "called_discount": (0.04, 0.18), "call_discount": (0.02, 0.16), "icm_margin": (0.0, 0.6),
    "open_base": (0.06, 0.16), "open_late": (0.10, 0.35), "open_size_bb": (2.0, 3.0),
    "threebet": (0.015, 0.06), "flat_call": (0.05, 0.18), "flat_max_stack": (0.05, 0.20),
    "bet_pot": (0.5, 1.0), "medium_call_pot": (0.20, 0.60), "stab_pot": (0.33, 0.66),
}

if __name__ == "__main__":
    tables = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 11
    variants = [("baseline", None, None)] + [(f"{k}={v}", k, v) for k, vs in GRID.items() for v in vs]
    specs = [dict(zoo.BASELINE, **({k: v} if k else {})) for _n, k, v in variants]
    out = {"tables": tables, "seed": seed, "baseline": zoo.BASELINE, "fields": {}}
    for fname in ("F_early", "F_late", "F_mid"):
        r = arena.run(zoo.FIELDS[fname], specs, tables, seed)
        base = r["points"][0]
        m, se, sd = arena.mean_se(base)
        rows = [{"variant": "baseline", "mean": m, "se": se, "sd": sd}]
        print(f"\n{fname}: baseline {m:.2f} +/- {1.96*se:.2f} (sd {sd:.1f}); {r['tables_per_second']:.0f} tables/s; fails {sum(r['fails'])}", flush=True)
        for (name, k, v), xs in zip(variants[1:], r["points"][1:]):
            d, dse = arena.paired(xs, base)
            rows.append({"variant": name, "param": k, "value": v, "mean": sum(xs)/len(xs), "diff": d, "diff_se": dse})
            print(f"  {name:22s} {d:+6.2f} +/- {1.96*dse:.2f}  z={d/dse if dse else 0:+.1f}", flush=True)
        out["fields"][fname] = {"rows": rows, "tables_per_second": r["tables_per_second"], "fails": sum(r["fails"])}
        json.dump(out, open(os.path.join(arena.HERE, "results", f"stage1_sensitivity_seed{seed}.json"), "w"), indent=1)

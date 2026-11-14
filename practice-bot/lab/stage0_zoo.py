"""Stage 0: measured behaviour of every zoo bot in a mixed field (F_mid), hero = baseline.
Usage: python3 stage0_zoo.py [tables] [seed]"""
import json, os, sys
import arena, zoo

if __name__ == "__main__":
    tables = int(sys.argv[1]) if len(sys.argv) > 1 else 1500
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 7
    r = arena.run(zoo.FIELDS["F_mid"], [zoo.BASELINE], tables, seed, want_stats=True)
    out = {"field": "F_mid", "tables": tables, "seed": seed, "tables_per_second": r["tables_per_second"],
           "hands_per_table": r["hands"] / tables, "types": {}}
    print("type          seats  points  enter%  raise%  fold-to-raise%  all-in%")
    for lb, (cnt, tot) in sorted(r["by_type"].items()):
        h, v, pf, fa, fo, ai = r["stats"][lb]
        out["types"][lb] = dict(seats=cnt, points=tot / cnt, enter=v / h, raise_=pf / h,
                                fold_to_raise=fo / max(1, fa), all_in=ai / h)
        print(f"{lb:16s}{cnt:5d} {tot / cnt:6.2f}  {100 * v / h:5.1f}  {100 * pf / h:5.1f}  "
              f"{100 * fo / max(1, fa):9.1f}  {100 * ai / h:9.1f}")
    json.dump(out, open(os.path.join(arena.HERE, "results", "stage0_zoo.json"), "w"), indent=1)

"""Stage one round's submission files for the fork commit: drop the left-out
locations (and, optionally, horizons), keeping every other row byte for byte
in its original order and text.

Usage:
    python -I stage.py <in_dir> <out_dir> <round> <Model>=<fips,...>[:h=<h,...>] [...]
e.g.
    python -I stage.py in stage 2026-12-05 OracleSIHRS=72,15,22 GroundHogCGR=72,15,53,12,06,22,30,32:h=0,1

<in_dir> holds <round>-NAU_PyBNF-<Model>.csv; the result is written to
<out_dir>/NAU_PyBNF-<Model>/<round>-NAU_PyBNF-<Model>.csv (the hub's layout, so the
hub check reads the folder name). ":h=0,1" keeps only those horizons.
"""
import sys
from pathlib import Path


def main(argv):
    src, dst, rnd = Path(argv[0]), Path(argv[1]), argv[2]
    for a in argv[3:]:
        m, _, spec = a.partition("=")
        locs, _, hpart = spec.partition(":h=")
        drop = {x.strip().zfill(2) if x.strip().isdigit() else x.strip() for x in locs.split(",") if x.strip()}
        keep_h = {x.strip() for x in hpart.split(",") if x.strip()} if hpart else None
        name = f"{rnd}-NAU_PyBNF-{m}.csv"
        lines = (src / name).read_text(encoding="utf-8").splitlines(keepends=True)
        head = lines[0].rstrip("\r\n").split(",")
        li, hi = head.index("location"), head.index("horizon")
        kept = [lines[0]]
        for ln in lines[1:]:
            f = ln.split(",")
            if f[li].strip('"') in drop:
                continue
            if keep_h is not None and f[hi].strip('"') not in keep_h:
                continue
            kept.append(ln)
        out = dst / f"NAU_PyBNF-{m}"
        out.mkdir(parents=True, exist_ok=True)
        (out / name).write_text("".join(kept), encoding="utf-8", newline="")
        body = [ln.split(",") for ln in kept[1:]]
        print(f"{name}: dropped {sorted(drop)}" + (f", horizons kept {sorted(keep_h)}" if keep_h else "")
              + f"; {len(kept) - 1} rows, {len({f[li] for f in body})} locations, "
              f"horizons {sorted({f[hi] for f in body})}")


if __name__ == "__main__":
    main(sys.argv[1:])

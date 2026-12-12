"""The Groundhog identity check (PREREG.txt, THE CODE): G, L05 and L1
replayed on this screen's code against the base screen's own runs of the
same arms (docs/team/model-groundhog-base-screen-2026-12, code c0490d24,
whose G equalled the shipped record).

    identity.py <out_root> <base_run_root>

<out_root> and <base_run_root> each hold <data>/<arm>/<season>/
forecasts.json.gz and meta.json (groundhog_arm.py, run_arm.py). Passes
when all of these hold:
- every one of the 12 pairs (G, L05, L1 on the three R seasons and on N)
  is in both folders, and every stored quantile of every location, week
  and horizon equals the base screen's exactly;
- LB05 and LB1 are run for every R season and N, their meta.json records
  their knobs and a one-sided stage weight ("stage_side": "below") in the
  form, and their forecasts differ from L05's and L1's in each.
Writes <out_root>/identity.json (the result; score.py refuses without a
pass) and exits 1 on a failure.
"""
import gzip
import json
import sys
from pathlib import Path

CHECK = ("G", "L05", "L1")
ONE_SIDED = {"LB05": ("L05", {"groundhog.stage_sd": 0.5, "groundhog.stage_side": "below"}),
             "LB1": ("L1", {"groundhog.stage_sd": 1.0, "groundhog.stage_side": "below"})}
DATA = {"R": ("2023-24", "2024-25", "2025-26"), "N": ("2026-27",)}


def _forecasts(p: Path) -> dict:
    with gzip.open(p, "rt", encoding="utf-8") as f:
        return json.load(f)["forecasts"]


def main(out_root: str, base_root: str) -> int:
    out, base = Path(out_root), Path(base_root)
    rows, bad = [], []
    for data, seasons in DATA.items():
        for s in seasons:
            for arm in CHECK:
                a = out / data / arm / s / "forecasts.json.gz"
                b = base / data / arm / s / "forecasts.json.gz"
                if not (a.is_file() and b.is_file()):
                    bad.append(f"{data} {arm} {s}: missing ({'ours' if not a.is_file() else 'base'})")
                    continue
                A, B = _forecasts(a), _forecasts(b)
                n = sum(len(lv) for w in B.values() for hq in w.values() for lv in hq.values())
                same = A == B
                rows.append({"data": data, "arm": arm, "season": s, "weeks": len(B),
                             "quantiles": n, "identical": same})
                print(f"{data} {arm} {s}: {len(B)} weeks, {n:,} quantiles, "
                      f"{'identical' if same else 'DIFFERENT'}")
                if not same:
                    bad.append(f"{data} {arm} {s}: differs from the base screen")
            for arm, (two, knobs) in ONE_SIDED.items():
                d = out / data / arm / s
                if not ((d / "forecasts.json.gz").is_file() and (d / "meta.json").is_file()):
                    bad.append(f"{data} {arm} {s}: not run")
                    continue
                meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
                form = json.dumps(meta.get("form"))
                ok_meta = meta.get("knobs") == knobs and '"stage_side": "below"' in form
                t = out / data / two / s / "forecasts.json.gz"
                differs = t.is_file() and _forecasts(d / "forecasts.json.gz") != _forecasts(t)
                rows.append({"data": data, "arm": arm, "season": s, "knobs_and_form": ok_meta,
                             f"differs_from_{two}": differs})
                print(f"{data} {arm} {s}: knobs and form {'as set' if ok_meta else 'WRONG'}, "
                      f"{'differs from' if differs else 'SAME AS'} {two}")
                if not (ok_meta and differs):
                    bad.append(f"{data} {arm} {s}: knobs/form {ok_meta}, differs {differs}")
    passed = not bad
    (out / "identity.json").write_text(json.dumps(
        {"passed": passed, "problems": bad, "rows": rows}, indent=1) + "\n", encoding="utf-8")
    print(f"compared {len(rows)}; problems {len(bad)}: {'PASS' if passed else 'FAIL'}")
    for b in bad:
        print("  " + b)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))

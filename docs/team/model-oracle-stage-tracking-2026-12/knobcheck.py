"""The check before oracle.stage_sd goes to main: on this checkout's code,
one round's kept filter samples rebuilt (track.py's build_arms) with the
knob off must equal the round's own Oracle file row for row, and with the
knob set as the console sets it (app.core.knobs.parse and write_extra on
the run's own knob record) must equal the tracked S1 and S05 rows.

    knobcheck.py <run folder> <tracked round folder>

<run folder> is a console run folder (track.py's inbox layout);
<tracked round folder> is data/rounds/<round>/ with forecasts.csv.gz.
Prints each comparison and exits 1 on any difference.
"""
from __future__ import annotations

import copy
import dataclasses
import importlib.util
import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("track", HERE / "track.py")
T = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(T)


def console_extra(extra: dict, sd: float) -> tuple:
    """The run's extra with oracle.stage_sd set the console's way: the
    run's own knob record plus the knob, parsed and written as a console
    run writes it. Returns (extra, the record)."""
    from app.core import knobs as K
    e = copy.deepcopy(extra or {})
    nd = dict(e.get(K.RECORD_KEY) or {})
    nd["oracle.stage_sd"] = sd
    nd = K.non_default(K.parse(nd, engine="pf"))
    K.write_extra(nd, e)
    return e, dict(e[K.RECORD_KEY])


def rows_of(arms: dict, arm: str) -> pd.DataFrame:
    return T._frame(arms[arm]["rows"]).sort_values(["location", "horizon", "level"]) \
        .reset_index(drop=True)


def compare(a: pd.DataFrame, b: pd.DataFrame) -> tuple:
    m = a.merge(b, on=["location", "horizon", "level"], how="outer",
                suffixes=("_a", "_b"), indicator=True)
    both = m[m._merge == "both"]
    return (len(m), int((m._merge != "both").sum()),
            int((both.value_a != both.value_b).sum()))


def main(run: str, tracked: str) -> int:
    from app.core import knobs as K
    T.check_knobs()
    folder, rec = Path(run), Path(tracked)
    inp = T.read_round(folder)
    if "refused" in inp:
        sys.exit(f"{folder.name}: {inp['refused']}")
    spec = inp["spec"]
    base_rec = dict((spec.extra or {}).get(K.RECORD_KEY) or {})
    print(f"code {T._commit(T.REPO, 'app', 'flubnf')}; run {folder.name}; as-of {inp['asof']}")
    print(f"the run's own knobs: {json.dumps(base_rec, sort_keys=True)}")
    bad = 0

    # 1. the knob off: the run's spec as it ran
    arms = T.build_arms(inp)
    ident = T.identity(arms, inp)
    print(f"knob off (the run's spec): {ident['rows']:,} rows against the run's Oracle "
          f"file, {ident['missing']} missing, {ident['differing']} differing, bank "
          f"{'same' if ident['bank_run'] == ident['bank_rebuilt'] else 'DIFFERENT'}")
    bad += not ident["passed"]

    # 2. the knob set the console's way, against the tracked arms
    F = pd.read_csv(rec / "forecasts.csv.gz", dtype={"location": str})
    for arm, sd in (("S1", 1.0), ("S05", 0.5)):
        e, r = console_extra(spec.extra, sd)
        spec2 = dataclasses.replace(spec, extra=e)
        inp2 = dict(inp, spec=spec2)
        built = T.build_arms(inp2, {"O": {}})
        mine = rows_of(built, "O")
        theirs = F[F.arm == arm][["location", "horizon", "level", "value"]] \
            .sort_values(["location", "horizon", "level"]).reset_index(drop=True)
        n, unmatched, diff = compare(mine, theirs)
        recorded = K.record_of(spec2)
        print(f"oracle.stage_sd {sd:g} set as the console sets it: {n:,} rows against the "
              f"tracked {arm}, {unmatched} unmatched, {diff} differing; the run's record "
              f"would read oracle.stage_sd = {recorded.get('oracle.stage_sd')}, "
              f"oracle.stage_side = {recorded.get('oracle.stage_side', 'both (default)')}")
        bad += bool(unmatched or diff)
    print("PASS" if not bad else f"FAIL ({bad})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))

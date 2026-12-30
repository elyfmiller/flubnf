"""scripts/capped_scores.py: a stored replay scored with the upper-tail cap
applied afterwards, and the same method checked on a run's own files."""
import csv
import json
import os
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.core import data as core_data                       # noqa: E402
from app.core import missing as MS                           # noqa: E402
from app.core import retro, scoring                          # noqa: E402
from app.core import retro_store as RS                       # noqa: E402
from flubnf import tailcap as tc                             # noqa: E402
from scripts import capped_scores as C                       # noqa: E402

from test_cap_level_fitted_weeks import (                    # noqa: E402,F401
    CAP, SET_ASIDE, _run, console, engines, hubfiles)
from test_fitted_weeks_readers import seen                   # noqa: E402,F401,F811
from test_filter_member import season                        # noqa: E402,F401
from test_written_scores import truth                        # noqa: E402,F401

KEY = ["model", "location", "horizon"]


def _tree(root) -> dict:
    return {str(p.relative_to(root)): (p.stat().st_mtime_ns, p.stat().st_size)
            for p in sorted(root.rglob("*"))}


@pytest.fixture
def stored(season, tmp_path, monkeypatch):                   # noqa: F811
    """The one-week season with the week's vintage: Ohio's level is 6 (its
    newest week 9), Utah's 8."""
    root, name, wd = season
    asof = wd.name
    days = [f"{pd.Timestamp(asof) - pd.Timedelta(weeks=k):%Y-%m-%d}"
            for k in (3, 2, 1, 0)]
    f = tmp_path / "vintage.csv"
    f.write_text("date,location,location_name,value\n" + "".join(
        f"{d},{fips},{loc},{v}\n" for loc, fips, vals in (
            ("Ohio", "39", (50, 4, 5, 9)), ("Utah", "49", (50, 7, 8, 9)))
        for d, v in zip(days, vals)))
    monkeypatch.setattr(core_data, "vintage_path", lambda d: f)
    return root, name, wd


def _cap(**kw) -> dict:
    return {"n": 10.0, "mode": "clip", "level": "mean", "floor": 0.0, **kw}


def _by(df, form):
    return df[df["form"] == form].set_index(KEY).sort_index()


def test_a_replay_is_scored_three_ways_on_the_same_cells(stored):
    root, name, wd = stored
    page = retro.score_season(root, name).set_index(KEY).sort_index()
    df = C.score_replay(root, _cap())
    assert set(df["model"]) == {"pf", RS.FILTER_MEMBER, "analogue"}
    assert set(df["asof"]) == {wd.name}
    # "as replayed" is the season page's own score, cell by cell
    was = _by(df, "replayed")
    assert list(was.index) == list(page.index)
    assert was["wis"].tolist() == pytest.approx(page["wis"].tolist())
    assert was["base_wis"].tolist() == pytest.approx(page["base_wis"].tolist())
    # "capped" is WIS over the values the cap leaves, worked out here: the
    # filter's levels above its median of 100 are over 60 and over 80, so
    # they come down to the median itself
    actual, names = scoring.load_truth()
    q = RS.filter_quantiles(wd)
    for loc in ("Ohio", "Utah"):
        for h in range(4):
            y = actual[(names[loc], pd.Timestamp(wd.name)
                        + pd.Timedelta(weeks=h + 1))]
            whole = {lv: float(round(v)) for lv, v in q[loc][str(h)].items()}
            left = {lv: min(v, 100.0) for lv, v in whole.items()}
            for form, want in (("whole", whole), ("capped", left)):
                assert _by(df, form).loc[(RS.FILTER_MEMBER, loc, h), "wis"] \
                    == pytest.approx(scoring.cell_metrics(want, y)["wis"])


def test_the_level_reads_the_weeks_the_model_had(stored):
    root, _name, wd = stored
    names = ["Ohio", "Utah"]
    both = C.had(root, wd.name, {}, names)
    assert both["pf"] == both["analogue"] == {"Ohio": [50.0, 4.0, 5.0, 9.0],
                                              "Utah": [50.0, 7.0, 8.0, 9.0]}
    # a week a missing-data rule set aside for one model leaves its level
    flags = {"data_flags": {wd.name: {"analogue": [
        {"location": "Ohio", "week": wd.name, "value": 9.0,
         "rule": "partial week"}]}}}
    one = C.had(root, wd.name, flags, names)
    assert one["analogue"]["Ohio"] == [50.0, 4.0, 5.0]
    assert one["pf"] == both["pf"] and one["analogue"]["Utah"] == both["pf"]["Utah"]
    # and so does the newest week of a replay that left it out
    (wd / "manifest.json").write_text(json.dumps({"drop_same_day": True}))
    assert C.had(root, wd.name, {}, names)["pf"]["Ohio"] == [50.0, 4.0, 5.0]
    # the zero-anchor note sets no week aside
    note = {"data_flags": {wd.name: {"analogue": [
        {"location": "Ohio", "week": wd.name, "value": 9.0,
         "rule": f"{MS.ZERO_ANCHOR_NOTE} level"}]}}}
    (wd / "manifest.json").unlink()
    assert C.had(root, wd.name, note, names) == both


def test_each_model_is_capped_on_its_own_level(stored, monkeypatch):
    root, _name, _wd = stored
    seen = []
    real = tc.cap_rows

    def spy(rows, limits, mode, floor):
        seen.append((dict(limits), mode, floor))
        return real(rows, limits, mode=mode, floor=floor)
    monkeypatch.setattr(C.tailcap, "cap_rows", spy)
    C.score_replay(root, _cap(level="larger_groundhog", mode="shrink", floor=0.35))
    mean, larger = {"39": 60.0, "49": 80.0}, {"39": 90.0, "49": 90.0}
    assert sorted(s[0]["39"] for s in seen) == [60.0, 60.0, 90.0]
    assert all(s[0] in (mean, larger) and s[1:] == ("shrink", 0.35) for s in seen)


def test_the_season_folder_is_left_as_it_was(stored, tmp_path, capsys):
    """No quantiles file is written where a week has none, and the CSV of
    cells cannot be put inside."""
    root, _name, wd = stored
    (wd / RS.QUANTILES_NAME).unlink(missing_ok=True)
    before = _tree(root)
    out = tmp_path / "cells.csv"
    assert C.main(["replay", str(root), "--cells", str(out)]) == 0
    assert _tree(root) == before
    cells = pd.read_csv(out)
    assert set(cells["form"]) == set(C.FORMS) and len(cells) == 3 * 3 * 8
    text = capsys.readouterr().out
    assert "cap 10 times the level (mean), clip" in text
    assert text.count("as replayed") == text.count("capped  ") == 3
    for bad in (["replay", str(root), "--cells", str(root / "x.csv")],
                ["replay", str(root), "--cap", "0"]):
        with pytest.raises(SystemExit) as e:
            C.main(bad)
        assert e.value.code == 2
    assert C.main(["replay", str(tmp_path / "nothing")]) == 2
    assert _tree(root) == before


# --------------------------------------------------------- runs' own files

def _folder(out) -> Path:
    return Path(next(iter(out["submissions"].values()))).parents[2]


@pytest.mark.parametrize("choice, knobs", [
    (None, CAP), (SET_ASIDE, CAP), (None, {"output.tail_cap": 0.0}),
    (None, {**CAP, "output.tail_mode": "shrink", "output.tail_floor": 0.35}),
])
def test_a_runs_file_is_reproduced_from_its_kept_forecast(
        seen, truth, capsys, choice, knobs):                 # noqa: F811
    seen["set_ohio"](5.0)
    _, out = _run(choice, knobs=knobs)
    folder = _folder(out)
    before = _tree(folder)
    assert C.main(["runs", str(folder)]) == 0
    line = capsys.readouterr().out
    assert "all 184 values as in the file" in line
    assert ("no cap" in line) == (not knobs["output.tail_cap"])
    # the scores are the run's own record of its file
    assert f"the file {out['pf_relwis_written']:.3f} (8 cells)" in line
    assert f"capped here {out['pf_relwis_written']:.3f}" in line
    assert _tree(folder) == before


def test_a_file_that_differs_fails_the_check(seen, truth, capsys):  # noqa: F811
    seen["set_ohio"](5.0)
    _, out = _run()
    folder = _folder(out)
    f = next(f for k, f in out["submissions"].items() if "Oracle" in k)
    with open(f, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    row = next(r for r in rows if r["output_type"] == "quantile"
               and r["output_type_id"] == "0.99")
    row["value"] = str(int(float(row["value"])) + 2)
    with open(f, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    assert C.main(["runs", str(folder)]) == 1
    assert "1 of 184 values differ from the file" in capsys.readouterr().out


def test_one_admission_off_is_the_reports_rounding_only_beside_a_half(
        tmp_path, monkeypatch, truth):                       # noqa: F811
    """The report keeps four decimals: 7.49999 is there as 7.5, which rounds
    to 8 where the file has 7."""
    from app.core import submit
    from test_oracle_step import ASOF, FIPS
    kept = {"39": {float(lv): 7.0 + i for i, lv in enumerate(submit.QUANTILES)}}
    monkeypatch.setattr(C, "run_forecast", lambda folder: (
        "pf", ASOF, {"Ohio": {"0": kept["39"]}}, {"Ohio": [5.0]}))
    lv = float(submit.QUANTILES[3])
    theirs = submit.rows_from_quantiles({"0": {**kept["39"], lv: 9.0}}, "39", ASOF)
    monkeypatch.setattr(C, "written", lambda folder, m: (Path("f.csv"), theirs))
    names = dict(FIPS)
    line, same = C.check_run(tmp_path, truth, names)
    assert same is False and "1 of 23 values differ" in line
    kept["39"][lv] = 9.5                                     # may be 9.49999
    line, same = C.check_run(tmp_path, truth, names)
    assert same is True and "22 of 23 values as in the file, 1 one admission off" in line
    kept["39"][lv] = 10.5                                    # rounds to 10
    theirs[3]["value"] = 8
    line, same = C.check_run(tmp_path, truth, names)
    assert same is False


def test_what_the_check_cannot_repeat_is_said(seen, truth, tmp_path, capsys):  # noqa: F811
    seen["set_ohio"](5.0)
    _, out = _run(knobs={**CAP, "output.tail_hist": 1.0})
    assert C.main(["runs", str(_folder(out)), str(tmp_path / "none")]) == 2
    text = capsys.readouterr().out
    assert "used the historical ceiling, which this script does not apply" in text
    assert "none: its report's inputs cannot be read" in text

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
    # and so does the newest week of a replay that left it out, by the
    # replay's own record (a pruned week has no manifest)
    assert not (wd / "manifest.json").exists()
    left = {"settings": {"drop_same_day": True}}
    assert C.had(root, wd.name, left, names)["pf"]["Ohio"] == [50.0, 4.0, 5.0]
    # the zero-anchor note sets no week aside
    note = {"data_flags": {wd.name: {"analogue": [
        {"location": "Ohio", "week": wd.name, "value": 9.0,
         "rule": f"{MS.ZERO_ANCHOR_NOTE} level"}]}}}
    assert C.had(root, wd.name, note, names) == both


def test_each_model_is_capped_on_its_own_level(stored, monkeypatch):
    root, _name, _wd = stored
    given = []
    real = tc.cap_rows

    def spy(rows, limits, mode, floor):
        given.append((dict(limits), mode, floor))
        return real(rows, limits, mode=mode, floor=floor)
    monkeypatch.setattr(C.tailcap, "cap_rows", spy)
    C.score_replay(root, _cap(level="larger_groundhog", mode="shrink", floor=0.35))
    mean, larger = {"39": 60.0, "49": 80.0}, {"39": 90.0, "49": 90.0}
    assert sorted(s[0]["39"] for s in given) == [60.0, 60.0, 90.0]
    assert all(s[0] in (mean, larger) and s[1:] == ("shrink", 0.35) for s in given)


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


def test_the_options_reach_the_cap_and_the_words(stored, monkeypatch, capsys):
    root, _name, wd = stored
    asked = []
    monkeypatch.setattr(C, "score_replay", lambda root, cap: (
        asked.append(cap), pd.DataFrame())[1])
    C.main(["replay", str(root)])
    C.main(["replay", str(root), "--cap", "12", "--mode", "shrink",
            "--level", "larger", "--floor", "0.35"])
    # the clip form has no exponent to hold up
    C.main(["replay", str(root), "--floor", "0.35"])
    assert asked == [_cap(), _cap(n=12.0, mode="shrink", level="larger",
                                  floor=0.35), _cap()]
    monkeypatch.undo()


def test_the_printed_figures_are_the_pooled_ones(stored, monkeypatch, capsys):
    """The national row is scored but is not in a pooled figure; each model
    has its page's name; the stored figure stands beside the new one only
    where the two differ."""
    root, name, wd = stored
    real = C.score_replay

    def with_us(root, cap):
        df = real(root, cap)
        us = df[df["location"] == "Ohio"].assign(location="US", wis=9999.0)
        return pd.concat([df, us], ignore_index=True)
    monkeypatch.setattr(C, "score_replay", with_us)
    df = real(root, _cap())
    assert C.main(["replay", str(root)]) == 0
    text = capsys.readouterr().out
    for m, title in C.names_for_root(root).items():
        one = df[df["model"] == m]
        if not len(one):
            continue
        part = text.split(f"\n{title}: 1 weeks, {wd.name} to {wd.name}, "
                          "8 cells", 1)[1].split("\n\n", 1)[0]
        for form, words in (("replayed", "as replayed"),
                            ("whole", "in whole admissions"),
                            ("capped", "capped")):
            f = one[one["form"] == form]
            rel = f["wis"].sum() / f["base_wis"].sum()
            line = next(x for x in part.splitlines()
                        if x.strip().startswith(words))
            assert f"relWIS {rel:.4f} " in line
    # scored as it stands now: nothing to add
    retro.finalize_season(root, name, force=True)
    monkeypatch.setattr(C, "score_replay", real)
    C.main(["replay", str(root)])
    assert "in scores.json" not in capsys.readouterr().out
    # scored on another truth
    old = pd.read_json(root / "scores.json")
    old.assign(wis=old["wis"] * 2).to_json(root / "scores.json",
                                           orient="records")
    C.main(["replay", str(root)])
    assert capsys.readouterr().out.count("in scores.json") == 3


def test_an_old_quantiles_file_is_not_trusted(stored):
    """Older than the week's samples: read from the samples, as the page
    does, and left alone."""
    root, _name, wd = stored
    RS.week_member_quantiles(root, wd.name)
    sf, samples = wd / RS.QUANTILES_NAME, RS.samples_file(wd)
    want = C.week_quantiles(root, wd.name)
    raw = json.loads(sf.read_text())
    one = next(iter(raw["pf"]["Ohio"].values()))
    one.update({k: 1.0 for k in one})
    sf.write_text(json.dumps(raw))
    assert C.week_quantiles(root, wd.name) != want           # current: read
    t = samples.stat().st_mtime - 10
    os.utime(sf, (t, t))
    assert C.week_quantiles(root, wd.name) == want
    assert json.loads(sf.read_text()) == raw
    # one from before the filter was scored lacks it: read from the week
    del raw[RS.FILTER_MEMBER]
    sf.write_text(json.dumps(raw))
    assert C.week_quantiles(root, wd.name) == want


# --------------------------------------------------------- runs' own files

def _folder(out) -> Path:
    return Path(next(iter(out["submissions"].values()))).parents[2]


@pytest.mark.parametrize("choice, knobs", [
    (None, CAP), (SET_ASIDE, CAP), (None, {"output.tail_cap": 0.0}),
    (None, {**CAP, "output.tail_mode": "shrink", "output.tail_floor": 0.35}),
    (None, {**CAP, "output.tail_mode": "shrink", "output.tail_floor": 0.0}),
    (None, {**CAP, "output.tail_level": "larger"}),
])
def test_a_runs_file_is_reproduced_from_its_kept_forecast(
        seen, truth, capsys, choice, knobs):  # noqa: F811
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
    assert same is True
    assert "22 of 23 values as in the file, and 1 too once a value" in line
    # the half explains its own value, not another one beside it
    theirs[8]["value"] += 1
    line, same = C.check_run(tmp_path, truth, names)
    assert same is False and "2 of 23 values differ" in line
    theirs[8]["value"] -= 1
    kept["39"][lv] = 10.5                                    # rounds to 10
    theirs[3]["value"] = 8
    line, same = C.check_run(tmp_path, truth, names)
    assert same is False
    theirs[3]["value"] = 11                                  # may be 10.50001
    line, same = C.check_run(tmp_path, truth, names)
    assert same is True and "and 1 too" in line
    # a location with more halves than are tried both ways is not let through
    monkeypatch.setattr(C, "HALVES_MAX", 0)
    line, same = C.check_run(tmp_path, truth, names)
    assert same is False


def test_what_the_check_cannot_repeat_is_said(seen, truth, tmp_path, capsys):  # noqa: F811
    seen["set_ohio"](5.0)
    _, out = _run(knobs={**CAP, "output.tail_hist": 1.0})
    assert C.main(["runs", str(_folder(out)), str(tmp_path / "none")]) == 2
    text = capsys.readouterr().out
    assert "used the historical ceiling, which this script does not apply" in text
    assert "none: its report's inputs cannot be read" in text


def test_a_run_is_checked_with_its_own_cap(seen, truth, monkeypatch):  # noqa: F811
    """Its number, form, smallest exponent and level, as its record has
    them, whether or not they move this file."""
    seen["set_ohio"](5.0)
    _, out = _run(knobs={"output.tail_cap": 7.0, "output.tail_mode": "shrink",
                         "output.tail_floor": 0.35,
                         "output.tail_level": "larger"})
    given = []
    real = C.capped_rows
    monkeypatch.setattr(C, "capped_rows", lambda *a: (
        given.append(a[-2:]), real(*a))[1])
    _line, same = C.check_run(_folder(out), *scoring.load_truth())
    assert same is True
    assert given == [({"n": 7.0, "mode": "shrink", "floor": 0.35}, "larger")]


def test_a_run_with_horizon_minus_one_rows_is_not_checked(
        seen, truth, monkeypatch, capsys):  # noqa: F811
    seen["set_ohio"](5.0)
    _, out = _run()
    real = C.written

    def with_past(folder, model):
        f, rows = real(folder, model)
        return f, rows + [{**rows[0], "horizon": "-1"}]
    monkeypatch.setattr(C, "written", with_past)
    assert C.main(["runs", str(_folder(out))]) == 2
    assert "capped its horizon -1 rows too" in capsys.readouterr().out


def test_figures_on_different_cells_say_so(stored, monkeypatch, capsys):
    root, _name, _wd = stored
    C.replay(root, _cap(), None)
    says = "not on the same cells"
    assert says not in capsys.readouterr().out
    whole = C.score_replay(root, _cap())
    lost = (whole["form"] == "replayed") & (whole["horizon"] == 3) \
        & (whole["model"] == "pf")
    monkeypatch.setattr(C, "score_replay", lambda r, cap: whole[~lost])
    C.replay(root, _cap(), None)
    assert capsys.readouterr().out.count(says) == 1

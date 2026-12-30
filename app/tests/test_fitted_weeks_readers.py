"""What is worked out beside a forecast reads the weeks that forecast was
fitted to (app/core/fitted.py): the historical ceiling, the output floor's
rate, the weekly report's and Home's change categories, and the replays. The
upper-tail cap's level is in test_cap_level_fitted_weeks.py.

A state's newest week of 5 after 80 is set aside in the Data issues box, or
the run drops its newest week: the models forecast from the week before, so
a category measured from 5 would call a level forecast a large increase. A
run with nothing left out writes what it wrote before."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import app.core.floor as floor_mod                           # noqa: E402
import flubnf.tailcap as tc                                  # noqa: E402
from app.core import fitted                                  # noqa: E402
from app.core import missing as MS                           # noqa: E402
from app.core import report_grid, retro                      # noqa: E402
from app.core.runs import RunSpec                            # noqa: E402
from app.ui import pipeline as ui_pipeline                   # noqa: E402
from app.ui.routes import home                               # noqa: E402

from test_cap_level_fitted_weeks import (                    # noqa: E402,F401
    FIPS, SET_ASIDE, _files, _reported, _run, engines)
from test_oracle_step import ASOF, console, hubfiles         # noqa: E402,F401

ROWS = [["2097-12-21", 60.0], ["2097-12-28", 80.0], [ASOF, 5.0]]
BEFORE = "2097-12-28"
#: the console fixture replaces it
WRITE_REPORT = ui_pipeline._write_weekly_report


# ------------------------------------------------------------------ helpers

def test_the_newest_week_used_is_named_when_a_newer_one_was_left_out():
    assert fitted.latest(ROWS) == (5.0, "")
    assert fitted.latest(ROWS, [ASOF]) == (
        80.0, "(Dec 28, the newest week used)")
    # an older week left out changes neither the value nor the words
    assert fitted.latest(ROWS, ["2097-12-21"]) == (5.0, "")
    assert fitted.latest(ROWS, [w for w, _ in ROWS]) == (None, "")
    assert fitted.latest([], [ASOF]) == (None, "")


def test_a_run_stored_before_the_key_left_no_week_out():
    for res in ({}, None, {fitted.KEY: None}, {fitted.KEY: {"pf": []}}):
        assert fitted.left_out(res, "pf") == {}
    assert fitted.left_out({fitted.KEY: {"pf": {"Ohio": [ASOF]}}}, "pf") == {
        "Ohio": [ASOF]}


CELLS = [{"location": "Ohio", "replicate": 0, "data_flags": [
    {"week": ASOF, "value": 5.0, "rule": MS.SET_ASIDE_RULE}]},
    {"location": "Utah", "replicate": 0}]


def test_the_floors_weeks_are_the_filters(tmp_path):
    obs = {"Ohio": ROWS, "Utah": ROWS}
    f = tmp_path / "cells.json"
    f.write_text(json.dumps(CELLS))
    want = {"Ohio": [60.0, 80.0], "Utah": [60.0, 80.0, 5.0]}
    assert fitted.filter_values(obs, 0, CELLS) == want
    assert fitted.filter_values(obs, 0, f) == want
    # a set-aside names the newest week left after the trim
    assert fitted.filter_values(obs, 1, []) == {
        "Ohio": [60.0, 80.0], "Utah": [60.0, 80.0]}
    # no record: only weeks_to_drop leaves a week out, and nothing raises
    for bad in (tmp_path / "none.json", tmp_path):
        assert fitted.filter_values(obs, 0, bad) == {
            "Ohio": [60.0, 80.0, 5.0], "Utah": [60.0, 80.0, 5.0]}
    f.write_text("{")
    assert fitted.filter_values(obs, 1, f)["Ohio"] == [60.0, 80.0]


# ---------------------------------------------------------- the console's run

@pytest.fixture
def seen(engines, monkeypatch):
    """The run's floor and ceiling calls: {"floor": {location: recent},
    "hist": [limits]}, the filter's rows first."""
    got = {"floor": {}, "hist": []}
    real_floor, real_clip = floor_mod.floor_samples, tc.clip_rows_by_horizon

    def floor_spy(samples, location, date, recent=None, **kw):
        got["floor"][location] = list(recent)
        return real_floor(samples, location, date, recent=recent, **kw)

    def clip_spy(rows, limits):
        got["hist"].append(limits)
        return real_clip(rows, limits)
    monkeypatch.setattr(floor_mod, "floor_samples", floor_spy)
    monkeypatch.setattr(tc, "clip_rows_by_horizon", clip_spy)
    monkeypatch.setattr(ui_pipeline, "_write_weekly_report", WRITE_REPORT)
    monkeypatch.setattr(tc, "history_ratios", lambda series, asof, level:
                        {h: 3.0 for h in range(4)})
    return {**engines, **got}


HIST = {"output.tail_hist": 0.95}


def _workroot() -> Path:
    from app.core.runs import APP_STATE, Ledger
    return APP_STATE / "workroots" / Ledger().rows(1)[0]["run_id"]


def test_the_ceiling_and_the_floor_read_the_weeks_fitted(seen):
    vf = seen["set_ohio"](5.0)
    _, out = _run(SET_ASIDE, knobs=HIST)
    ohio, utah = _reported(vf, "Ohio"), _reported(vf, "Utah")
    assert ohio[-1] == 5.0
    assert seen["floor"] == {"Ohio": ohio[:-1], "Utah": utah}
    for limits in seen["hist"]:
        assert limits[FIPS["Ohio"]][0] == 3.0 * tc.recent_level(ohio[:-1])
        assert limits[FIPS["Utah"]][0] == 3.0 * tc.recent_level(utah)
    assert len(seen["hist"]) == 2
    assert out["tail_hist"]["level_left_out"] == {
        "pf": {"Ohio": [ASOF]}, "analogue": {"Ohio": [ASOF]}}


def test_each_members_ceiling_reads_its_own_weeks(seen):
    """Only the Groundhog was told to leave the week out."""
    vf = seen["set_ohio"](0.0)
    _run(None, knobs={**HIST, MS.ZERO_ANCHOR_KEY: "level"})
    ohio = _reported(vf, "Ohio")
    # a zero-anchor rule leaves no week out of either
    for limits in seen["hist"]:
        assert limits[FIPS["Ohio"]][0] == 3.0 * tc.recent_level(ohio)


def test_results_and_report_name_the_weeks_left_out(seen):
    seen["set_ohio"](5.0)
    _, out = _run(SET_ASIDE, knobs={})
    w = _workroot()
    res = json.loads((w / "results.json").read_text())
    assert res[fitted.KEY] == {"pf": {"Ohio": [ASOF]},
                               "analogue": {"Ohio": [ASOF]}}
    # every reported week is still stored, and drawn
    assert res["observed"]["Ohio"][-1] == [ASOF, 5.0]
    was = res["observed"]["Ohio"][-2][1]
    assert not out.get("report_error"), out.get("report_error")
    bundle = json.loads((w / "report_inputs.json").read_text())
    panels = {p["name"]: p for p in bundle["grid"]["panels"]}
    assert panels["Ohio"]["left_out"] == {
        "pf": [ASOF], "analogue": [ASOF]}
    assert panels["Ohio"]["observed"][-1][1] == 5.0
    assert "left_out" not in panels["Utah"]
    for cards in bundle["cards_by_model"].values():
        hover = cards["OH"]["hover_html"]
        assert f"latest: {was:,.0f} (Dec 28, the newest week used)<br>" \
            in hover, hover
        assert "newest week used" not in cards["UT"]["hover_html"]
    # Home, from the same results file without the report's cards
    cards, _ = home._outlook_cards(res)
    hover = cards[FIPS["Ohio"]]["hover_html"]
    assert f"current: {was:.0f} (Dec 28, the newest week used)<br>" in hover
    assert "newest week used" not in cards[FIPS["Utah"]]["hover_html"]


def test_a_dropped_week_moves_every_states_category(seen):
    vf = seen["set_ohio"](5.0)
    _, out = _run(None, weeks_to_drop=1, knobs={})
    assert seen["floor"] == {n: _reported(vf, n)[:-1]
                             for n in ("Ohio", "Utah")}
    res = json.loads((_workroot() / "results.json").read_text())
    assert res[fitted.KEY]["pf"] == {"Ohio": [ASOF], "Utah": [ASOF]}
    cards, _ = home._outlook_cards(res)
    # measured from 5 the forecast is a large increase for certain
    from5, _ = home._outlook_cards({k: v for k, v in res.items()
                                    if k != fitted.KEY})
    assert from5[FIPS["Ohio"]]["probs"] != cards[FIPS["Ohio"]]["probs"]
    assert all("newest week used" in cards[FIPS[n]]["hover_html"]
               for n in ("Ohio", "Utah"))


def test_a_run_with_nothing_left_out_writes_no_key(seen):
    seen["set_ohio"](70.0)
    _, out = _run(None, knobs=HIST)
    w = _workroot()
    assert fitted.KEY not in json.loads((w / "results.json").read_text())
    assert "level_left_out" not in out["tail_hist"]
    text = (w / "report_inputs.json").read_text()
    assert "left_out" not in text and "newest week used" not in text


# ------------------------------------------------------------- the panel's words

def test_the_panel_says_the_latest_week_was_not_used():
    p = {"observed": ROWS, "models": {"pf": {}, "analogue": {}}}
    assert ">latest 5</span>" in report_grid._latest(p)
    both = report_grid._latest({**p, "left_out": {"pf": [ASOF],
                                                  "analogue": [ASOF]}})
    assert ">latest 5, not used</span>" in both
    one = report_grid._latest({**p, "left_out": {"analogue": [ASOF]}})
    assert ">latest 5, not used by Groundhog</span>" in one
    # an older week left out says nothing of the latest
    assert ">latest 5</span>" in report_grid._latest(
        {**p, "left_out": {"pf": [BEFORE]}})


# ----------------------------------------------------------------- the replays

def test_a_replayed_weeks_floor_reads_what_a_runs_floor_reads(
        hubfiles, monkeypatch):                                # noqa: F811
    import flubnf.settings as fs
    from app.core import data as data_mod
    monkeypatch.setattr(fs, "LOCATIONS", hubfiles["locations"])
    monkeypatch.setattr(data_mod, "spec_source",
                        lambda spec: (hubfiles["vintage"], "vintage"))
    whole = _reported(hubfiles["vintage"], "Ohio")
    spec = RunSpec(engine="pf", forecast_date=ASOF, locations=["Ohio"])
    assert retro._floor_recent(spec, ["Ohio"], False)["Ohio"] == whole
    assert retro._floor_recent(spec, ["Ohio"], False, CELLS)["Ohio"] \
        == whole[:-1]
    one = RunSpec(engine="pf", forecast_date=ASOF, locations=["Ohio"],
                  weeks_to_drop=1)
    assert retro._floor_recent(one, ["Ohio"], False)["Ohio"] == whole[:-1]


def test_a_stored_weeks_floor_is_told_the_filters_cells(
        hubfiles, tmp_path, monkeypatch):                      # noqa: F811
    from test_oracle_step import _samples, _stub_retro
    _stub_retro(monkeypatch, _samples(("Ohio",)))
    told = []
    real = retro._floor_recent
    monkeypatch.setattr(retro, "_floor_recent", lambda spec, locs, same, cells:
                        told.append(cells) or real(spec, locs, same, cells))
    retro.run_week(tmp_path / "2097-98", "2097-98", ASOF, ["Ohio"], width=1,
                   extra={"oracle": "none"})
    assert [c["location"] for c in told[0]] == ["Ohio"]


# ------------------------------------------------------------- your own data

@pytest.fixture
def own(tmp_path, monkeypatch):
    """A dataset, a filter whose cells set the first group's newest week
    aside, and the weeks each floor call was given."""
    import app.core.engines.pf as pf_engine
    from app.core import datasets as D
    from test_custom_run import _fake_pf, grouped_bytes
    monkeypatch.setattr(D, "ROOT", tmp_path / "datasets")
    ds = D.ingest(grouped_bytes(), "wave", kind="count")
    _fake_pf(monkeypatch, ds.groups)
    seen, flagged = [], {"on": True}

    def prepare(spec, w):
        cells = []
        for g in ds.groups:
            s = ds.series(g)
            weeks = [d for d in s["dates"] if d <= spec.forecast_date]
            weeks = weeks[:len(weeks) - int(spec.weeks_to_drop or 0)]
            cells.append({"location": g, "replicate": 0, **(
                {"data_flags": [{"week": weeks[-1], "value": 1.0,
                                 "rule": "trailing zero"}]}
                if flagged["on"] and g == ds.groups[0] else {})})
        Path(w).mkdir(parents=True, exist_ok=True)
        (Path(w) / "cells.json").write_text(json.dumps(cells))
        return cells
    monkeypatch.setattr(pf_engine, "prepare", prepare)
    # the run folders, which a run's worker makes
    for name in ("w", "w1", "w2"):
        (tmp_path / name).mkdir()
    real = floor_mod.floor_samples

    def spy(samples, location, date, recent=None, **kw):
        seen.append((location, date, list(recent)))
        return real(samples, location, date, recent=recent, **kw)
    monkeypatch.setattr(floor_mod, "floor_samples", spy)
    return ds, seen, flagged


RULE = {"knobs": {"data.trailing_zero": "missing"}}


def _series(ds, g, asof) -> list:
    s = ds.series(g)
    return [float(v) for d, v in zip(s["dates"], s["values"]) if d <= asof]


def test_an_own_data_run_reads_the_weeks_fitted_too(own, tmp_path):
    from app.core import custom_run as CR
    from test_custom_run import FD, spec_for
    ds, seen, flagged = own
    first, second = ds.groups[:2]
    out, _ = CR.run(spec_for(ds, engine="all", extra=dict(RULE)), ds,
                    tmp_path / "w", pf_state="ready")
    got = {g: r for g, _, r in seen}
    a, b = _series(ds, first, FD), _series(ds, second, FD)
    assert got[first] == a[:-1][-len(got[first]):]
    assert got[second] == b[-len(got[second]):]
    res = json.loads((tmp_path / "w" / "results.json").read_text())
    assert res[fitted.KEY]["pf"] == {first: [FD]}
    assert res["observed"][first][-1][0] == FD
    # one week dropped: every group's, by both models
    seen.clear()
    flagged["on"] = False
    CR.run(spec_for(ds, engine="all", weeks_to_drop=1), ds, tmp_path / "w1",
           pf_state="ready")
    got = {g: r for g, _, r in seen}
    assert got[second] == b[:-1][-len(got[second]):]
    res = json.loads((tmp_path / "w1" / "results.json").read_text())
    assert res[fitted.KEY] == {m: {g: [FD] for g in ds.groups}
                               for m in ("pf", "analogue")}
    # nothing left out: no key
    CR.run(spec_for(ds, engine="all"), ds, tmp_path / "w2", pf_state="ready")
    assert fitted.KEY not in json.loads(
        (tmp_path / "w2" / "results.json").read_text())


def test_an_own_data_replay_floors_a_week_as_its_run_does(own, tmp_path):
    from app.core import custom_retro as RT
    from app.core import custom_run as CR
    from test_custom_run import FD, spec_for
    ds, seen, _ = own
    for kw in ({"extra": dict(RULE)}, {"weeks_to_drop": 1}):
        seen.clear()
        CR.run(spec_for(ds, engine="all", **kw), ds,
               tmp_path / ("w" if "extra" in kw else "w1"), pf_state="ready")
        run = sorted(seen)
        seen.clear()
        RT.run(ds, [FD], ds.groups, engine="all", pf_state="ready",
               out_dir=tmp_path / f"replay{len(run)}{'extra' in kw}", **kw)
        assert sorted(seen) == run and len(run) == len(ds.groups)

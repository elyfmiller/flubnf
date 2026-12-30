"""What is worked out beside a forecast reads the weeks that forecast was
fitted to (app/core/fitted.py): the historical ceiling, the output floor's
rate, the weekly report's and Home's change categories, and the replays. The
upper-tail cap's level is in test_cap_level_fitted_weeks.py.

A state's newest week of 5 after 80 is set aside in the Data issues box, or
the run drops its newest week: the models forecast from the week before, so
a category measured from 5 would call a level forecast a large increase. A
run with nothing left out writes what it wrote before."""
import json
import re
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
from app.ui.routes import forecast as ui_forecast            # noqa: E402
from app.ui.routes import home                               # noqa: E402

from test_cap_level_fitted_weeks import (                    # noqa: E402,F401
    FIPS, SET_ASIDE, _files, _reported, _run, engines)
from test_oracle_step import ASOF, console, hubfiles         # noqa: E402,F401

ROWS = [["2097-12-21", 60.0], ["2097-12-28", 80.0], [ASOF, 5.0]]
BEFORE = "2097-12-28"
#: the console fixture replaces it
WRITE_REPORT = ui_pipeline._write_weekly_report


# ------------------------------------------------------------------ helpers

def test_a_change_is_measured_from_the_newest_week_used():
    now = fitted.basis(ROWS, (), ASOF)
    assert (now.value, now.weeks, now.horizon) == (5.0, 1, 0)
    assert now.words == "latest: 5"
    one = fitted.basis(ROWS, [ASOF], ASOF)
    assert (one.value, one.weeks, one.horizon) == (80.0, 2, 1)
    assert one.words == ("newest week used: 80 (Dec 28)<br>"
                         "change over 2 weeks")
    # an older week left out changes nothing
    assert fitted.basis(ROWS, ["2097-12-21"], ASOF) == now
    # a week never reported lengthens the change as one left out does
    assert fitted.basis(ROWS[:2], (), ASOF) == one
    # past the hub's longest change, that one's cuts
    far = fitted.basis([["2097-11-23", 40.0]], (), ASOF)
    assert (far.weeks, far.horizon) == (7, 3)
    for rows in ([], ROWS):
        assert fitted.basis(rows, [w for w, _ in ROWS], ASOF).value is None
    assert fitted.basis(ROWS, (), None).behind == 0


def test_the_line_under_a_map_names_the_longer_changes():
    short = {"pf": "Oracle SIHRS", "analogue": "Groundhog"}
    P = {"stable": 1.0}
    ohio, utah = {"name": "Ohio", "probs": P}, {"name": "Utah", "probs": P}
    two = {"weeks": 2, "since": BEFORE}
    note = fitted.span_note
    assert note({"pf": {"OH": ohio, "UT": utah}}, short) == ""
    assert note({}, short) == note({"pf": None}, short) == ""
    # a card with no category measures nothing
    assert note({"pf": {"OH": {"name": "Ohio", **two}, "UT": utah}},
                short) == ""
    some = note({"pf": {"OH": {**ohio, **two}, "UT": utah},
                 "analogue": {"OH": {**ohio, **two}, "UT": utah}}, short)
    assert some.endswith("not reported: Ohio (2 weeks).")
    one = note({"pf": {"OH": ohio, "UT": utah},
                "analogue": {"OH": {**ohio, **two}, "UT": utah}}, short)
    assert one.endswith(": Ohio (2 weeks, Groundhog).")
    every = {"OH": {**ohio, **two}, "UT": {**utah, **two}}
    assert note({"pf": every, "analogue": every}, short).startswith(
        "Changes here are over 2 weeks: ")
    # every state of one model only: each is named
    assert "Utah (2 weeks, Groundhog)" in note(
        {"pf": {"OH": ohio, "UT": utah}, "analogue": every}, short)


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
    monkeypatch.setattr(tc, "history_ratios", RATIOS)
    return {**engines, **got}


HIST = {"output.tail_hist": 0.95}


def RATIOS(series, asof, level, horizons=range(4)):
    """3 at horizon 0 from the as-of week, one more a horizon; 10 times
    that from any other week."""
    far = 1.0 if str(asof) == ASOF else 10.0
    return {h: far * (3.0 + h) for h in horizons}


def _outcome() -> dict:
    from app.core.runs import Ledger
    return json.loads(Ledger().rows(1)[0]["outcome"])


def _workroot() -> Path:
    from app.core.runs import APP_STATE, Ledger
    return APP_STATE / "workroots" / Ledger().rows(1)[0]["run_id"]


def test_the_ceiling_and_the_floor_read_the_weeks_fitted(seen):
    vf = seen["set_ohio"](5.0)
    _, out = _run(SET_ASIDE, knobs=HIST)
    ohio, utah = _reported(vf, "Ohio"), _reported(vf, "Utah")
    assert ohio[-1] == 5.0
    assert seen["floor"] == {"Ohio": ohio[:-1], "Utah": utah}
    # Ohio's level ends a week early, so each of its horizons reads the
    # growth from that week to its own target: one horizon further
    for limits in seen["hist"]:
        assert limits[FIPS["Ohio"]] == {
            h: 10.0 * (4.0 + h) * tc.recent_level(ohio[:-1])
            for h in range(4)}
        assert limits[FIPS["Utah"]] == {
            h: (3.0 + h) * tc.recent_level(utah) for h in range(4)}
    assert len(seen["hist"]) == 2
    rec = out["tail_hist"]
    assert rec["level_left_out"] == {
        "pf": {"Ohio": [ASOF]}, "analogue": {"Ohio": [ASOF]}}
    assert rec["ratios"] == {str(h): 3.0 + h for h in range(4)}
    assert rec["weeks_behind"] == {"pf": {"Ohio": 1}, "analogue": {"Ohio": 1}}
    assert rec["ratios_behind"] == {
        "1": {str(h): 10.0 * (4.0 + h) for h in range(4)}}


def test_a_level_that_ends_early_meets_historys_growth_from_that_week():
    """Two states that doubled every week of the season before."""
    from datetime import date, timedelta
    first = date(2096, 12, 1)
    series = {f: [((first + timedelta(days=7 * i)).isoformat(), base * 2.0 ** i)
                  for i in range(14)] for f, base in (("39", 20.0), ("49", 30.0))}
    asof = "2097-12-28"
    now = tc.ratios_behind(series, asof)
    assert now == tc.history_ratios(series, asof)
    late = tc.ratios_behind(series, asof, 2)
    # the mean of three doubling weeks, then h + 1 doublings; two more from
    # a level that ends two weeks early
    recent = (1 + 0.5 + 0.25) / 3
    for h in range(4):
        assert now[h] == pytest.approx(2.0 ** (h + 1) / recent)
        assert late[h] == pytest.approx(2.0 ** (h + 3) / recent)


def test_each_members_ceiling_reads_its_own_weeks(seen):
    """Only the Groundhog was told to leave the week out."""
    vf = seen["set_ohio"](0.0)
    _run(None, knobs={**HIST, MS.ZERO_ANCHOR_KEY: "level"})
    ohio = _reported(vf, "Ohio")
    # a zero-anchor rule leaves no week out of either
    for limits in seen["hist"]:
        assert limits[FIPS["Ohio"]][0] == 3.0 * tc.recent_level(ohio)
    assert "weeks_behind" not in _outcome()["tail_hist"]


def test_a_week_never_reported_is_a_week_behind_too(seen):
    """Ohio's newest week is blank in the file and nobody chose anything: its
    level ends a week early all the same, so the ceiling reads history from
    that week, and its change spans two weeks."""
    vf = seen["set_ohio"]("")
    _, out = _run(None, knobs=HIST)
    ohio, utah = _reported(vf, "Ohio"), _reported(vf, "Utah")
    assert len(ohio) == len(utah) - 1
    for limits in seen["hist"]:
        assert limits[FIPS["Ohio"]] == {
            h: 10.0 * (4.0 + h) * tc.recent_level(ohio) for h in range(4)}
        assert limits[FIPS["Utah"]][0] == 3.0 * tc.recent_level(utah)
    assert out["tail_hist"]["weeks_behind"] == {
        "pf": {"Ohio": 1}, "analogue": {"Ohio": 1}}
    # no model left a reported week out
    assert "level_left_out" not in out["tail_hist"]
    res = json.loads((_workroot() / "results.json").read_text())
    assert fitted.KEY not in res
    cards, _ = home._outlook_cards(res)
    assert cards[FIPS["Ohio"]]["weeks"] == 2
    assert "weeks" not in cards[FIPS["Utah"]]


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
        assert _words(was) in hover, hover
        assert (cards["OH"]["weeks"], cards["OH"]["since"]) == (2, BEFORE)
        assert "newest week used" not in cards["UT"]["hover_html"]
        assert "weeks" not in cards["UT"]
    page = (w / "report.html").read_text()
    assert ('id="map-span">Changes over more than one week, because the '
            "newest week was left out of the fit or not reported: Ohio "
            "(2 weeks).</p>") in page
    assert page.count("Change over 2 weeks, from Dec 28, the newest week "
                      "used.</p>") == 1
    # Home, from the same results file without the report's cards
    cards, _ = home._outlook_cards(res)
    assert _words(was) in cards[FIPS["Ohio"]]["hover_html"]
    assert cards[FIPS["Ohio"]]["weeks"] == 2
    assert "newest week used" not in cards[FIPS["Utah"]]["hover_html"]
    # and its map's own line
    block = home._outlook_block_cached.__wrapped__(w.name, 0.0, True)
    assert block["span"].endswith("not reported: Ohio (2 weeks).")


def _words(n: float) -> str:
    return (f"<br>newest week used: {n:,.0f} (Dec 28)<br>"
            "change over 2 weeks<br>")


def _most(probs) -> str:
    return max(probs, key=probs.get)


def test_a_two_week_change_meets_the_two_week_cuts(tmp_path, monkeypatch):
    """1,000 on Dec 28, the as-of week left out, 1,322 forecast for Ohio's
    11.8 million: past the one-week cut for a large increase (201), under
    the two-week one (354). The states' cards, the nation's, the category
    bars and Home."""
    import flubnf.settings as fs
    import pandas as pd
    from app.core import categorical as cat
    from app.core import horizons as hz
    monkeypatch.setattr(ui_pipeline.state.data_mod, "vintages", lambda: [])
    pop = 11_800_000
    locs = pd.DataFrame({"location": ["39", "49", "US"],
                         "abbreviation": ["OH", "UT", "US"],
                         "location_name": ["Ohio", "Utah", "US"],
                         "population": [pop, pop, pop]})
    monkeypatch.setattr(fs, "load_locations", lambda: locs)
    q1 = {0.1: 1310.0, 0.25: 1315.0, 0.5: 1322.0, 0.75: 1330.0, 0.9: 1340.0}
    an_q = {n: {h: dict(q1) for h in hz.HORIZONS} for n in ("Ohio", "US")}
    draws = {h: [1318.0, 1322.0, 1326.0] * 20 for h in
             (hz.ORIGIN, *hz.HORIZONS)}
    obs = {n: [["2097-12-21", 900.0], [BEFORE, 1000.0], [ASOF, 5.0]]
           for n in ("Ohio", "Utah", "US")}
    assert _most(cat.probs_from_quantiles(q1, 1000.0, pop, 0)) == \
        "large_increase"
    spec = RunSpec(engine="all", forecast_date=ASOF,
                   locations=["Ohio", "Utah", "US"])
    out: dict = {}
    (tmp_path / "cells.json").write_text("[]")
    WRITE_REPORT(spec, tmp_path, {"Utah": draws}, obs, pd.DataFrame(), locs,
                 {"Ohio": "39", "Utah": "49", "US": "US"}, 1.0, out,
                 an_q=an_q, left_out={m: {n: [ASOF] for n in obs}
                                      for m in ("pf", "analogue")})
    assert not out.get("report_error"), out
    b = json.loads((tmp_path / "report_inputs.json").read_text())
    ohio = b["cards_by_model"]["analogue"]["OH"]
    assert ohio["probs"]["increase"] == pytest.approx(1.0)
    assert _most(b["cards_by_model"]["pf"]["UT"]["probs"]) == "increase"
    us = b["national_map_cards"]["analogue"]
    assert _most(us["probs"]) == "increase" and us["weeks"] == 2
    assert _words(1000) in us["hover_html"]
    for key in ("OH", "UT", "US"):
        d = b["details"][key]
        assert _most(d["cat_probs"]) == "increase", key
        assert (d["weeks"], d["since"]) == (2, BEFORE)
    # Home, without the report's cards
    cards, _ = home._outlook_cards({
        "forecast_date": ASOF, "observed": obs, hz.CONVENTION_KEY: "canonical",
        "models": {"analogue": {"Ohio": {h: {str(k): v for k, v in q1.items()}
                                         for h in hz.HORIZONS}}},
        fitted.KEY: {"analogue": {"Ohio": [ASOF]}}})
    assert _most(cards["39"]["probs"]) == "increase"


def test_a_dropped_week_moves_every_states_category(seen):
    vf = seen["set_ohio"](5.0)
    _, out = _run(None, weeks_to_drop=1, knobs={})
    assert seen["floor"] == {n: _reported(vf, n)[:-1]
                             for n in ("Ohio", "Utah")}
    res = json.loads((_workroot() / "results.json").read_text())
    assert res[fitted.KEY]["pf"] == {"Ohio": [ASOF], "Utah": [ASOF]}
    cards, _ = home._outlook_cards(res)
    # measured from 5 the same forecast is a large increase
    from5, _ = home._outlook_cards({k: v for k, v in res.items()
                                    if k != fitted.KEY})
    ohio = FIPS["Ohio"]
    assert _most(from5[ohio]["probs"]) == "large_increase"
    assert _most(cards[ohio]["probs"]) == "decrease"
    assert all(cards[FIPS[n]]["weeks"] == 2 for n in ("Ohio", "Utah"))
    # every state alike: the map says it once
    assert home._outlook_block_cached.__wrapped__(
        _workroot().name, 0.0, True)["span"].startswith(
            "Changes here are over 2 weeks: ")


def test_the_two_strain_member_reads_its_own_fits(seen, monkeypatch):
    """The research member's floor and its record of the weeks left out come
    from its own cells."""
    import flubnf.settings as fs
    from app.core.runs import Ledger
    vf = seen["set_ohio"](5.0)
    monkeypatch.setattr(fs, "engine_public", lambda: False)
    extra = ui_forecast._run_extra(2, "vintage")
    extra["members"] = 3
    extra[MS.CHOICES_KEY] = {"states": {"Ohio": SET_ASIDE}}
    floors = []
    real = floor_mod.floor_samples
    monkeypatch.setattr(floor_mod, "floor_samples", lambda s, loc, d,
                        recent=None, **kw: floors.append((loc, list(recent)))
                        or real(s, loc, d, recent=recent, **kw))
    ui_pipeline._run_all(RunSpec(engine="all", forecast_date=ASOF,
                                 locations=["Ohio", "Utah"], extra=extra))
    out = json.loads(Ledger().rows(1)[0]["outcome"])
    assert "pf2s_error" not in out, out
    res = json.loads((_workroot() / "results.json").read_text())
    assert "pf2s" in res["models"], out
    assert res[fitted.KEY]["pf2s"] == {"Ohio": [ASOF]}
    ohio = _reported(vf, "Ohio")
    # the filter's floor, then the two-strain member's
    assert [r for loc, r in floors if loc == "Ohio"] == [ohio[:-1]] * 2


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
    assert ">latest 5, left out</span>" in both
    one = report_grid._latest({**p, "left_out": {"analogue": [ASOF]}})
    assert ">latest 5, left out by Groundhog</span>" in one
    # an older week left out says nothing of the latest
    assert ">latest 5</span>" in report_grid._latest(
        {**p, "left_out": {"pf": [BEFORE]}})


def test_a_panel_measures_from_the_weeks_each_model_used():
    q = [[40.0, 50.0, 60.0, 70.0, 900.0]] * 4
    times = ["2098-01-11", "2098-01-18", "2098-01-25", "2098-02-01"]
    fan = {"times": times, "q": q}
    p = {"key": "OH", "name": "Ohio", "observed": ROWS, "last_season": [],
         "models": {"pf": fan, "analogue": fan},
         "left_out": {"analogue": [ASOF]}}
    # 60 is over the 5 one model used and under the 80 the other did
    assert report_grid.flags(p) == [
        ("falls", "4-week-ahead median below the latest count (Groundhog)")]
    # the level each tail figure is a multiple of: (60 + 80) / 2 without 5
    got = report_grid.tail_ratios(p)
    assert got["pf"][0] == pytest.approx(900 / (145 / 3))
    assert got["analogue"][0] == pytest.approx(900 / 70)
    svg, _ = report_grid.panel_svg(p, 0, {})
    starts = dict(re.findall(
        r'class="g-med" data-s="(\w+)" points="([\d.]+),', svg))
    dots = re.findall(r'class="g-dot" data-s="obs" cx="([\d.]+)"', svg)
    assert (starts["pf"], starts["analogue"]) == (dots[-1], dots[-2])
    # the spoken summary
    assert ("latest 5 admissions in the week ending Jan 4, left out by "
            "Groundhog.") in report_grid.panel_label(p)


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

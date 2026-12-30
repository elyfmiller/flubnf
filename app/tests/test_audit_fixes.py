"""Pins for the 2026-08-26 audit's confirmed defects (a regression here
reopens a published finding)."""
import json

import numpy as np
import pandas as pd


def test_floor_adaptive_branch_ignores_anchored_origin():
    # Dead week: the origin is anchored (nonzero, under hz.ORIGIN), every
    # FORECAST horizon is flat zero, recent background sporadic. The adaptive
    # branch must fire; the origin's mass once vetoed it (medians stayed 0).
    from app.core import horizons as hz
    from app.core.floor import floor_samples
    samples = {hz.ORIGIN: [2.0] * 200,
               **{h: [0.0] * 200 for h in hz.HORIZONS}}
    out = floor_samples(samples, "Arkansas", "2026-07-04",
                        recent=[1.0, 1.0, 4.0, 0.0])
    first = hz.HORIZONS[0]
    med1 = float(np.median(np.asarray(out[first], float)))
    assert med1 >= 1.0, (
        f"adaptive floor did not fire: first-forecast median {med1}; the "
        "origin's anchored mass is vetoing the collapse test again")


def test_floor_healthy_fit_untouched_by_adaptive_branch():
    # A healthy in-season fit must never trigger the adaptive rate.
    from app.core.floor import floor_samples
    samples = {"0": [50.0] * 200, "1": [60.0] * 200, "2": [70.0] * 200}
    out = floor_samples(samples, "Ohio", "2026-01-03",
                        recent=[40.0, 45.0, 50.0, 55.0])
    # Poisson(LAM=0.35) noise moves a median of 60 by at most a count or two
    assert abs(float(np.median(np.asarray(out["1"], float))) - 60.0) <= 3.0


def test_cells_failed_reads_marker_status(tmp_path):
    from app.core import retro
    retro.mark_cell_done(tmp_path, "Ohio_r0", "ok")
    retro.mark_cell_done(tmp_path, "Ohio_r1", "FAIL: netgen exploded")
    assert retro.cells_done(tmp_path) == {"Ohio_r0", "Ohio_r1"}
    failed = retro.cells_failed(tmp_path)
    assert set(failed) == {"Ohio_r1"}
    assert failed["Ohio_r1"].startswith("FAIL")


def test_latest_results_skips_research_runs(tmp_path, monkeypatch):
    from app.ui import shared as ui_shared
    new = tmp_path / "20260826T120000" / "results.json"
    old = tmp_path / "20260825T120000" / "results.json"
    new.parent.mkdir(parents=True)
    old.parent.mkdir(parents=True)
    new.write_text(json.dumps({"research": True, "forecast_date": "x"}))
    old.write_text(json.dumps({"forecast_date": "y"}))
    monkeypatch.setattr(ui_shared, "_workroot_results", lambda: [new, old])
    rid, res = ui_shared._latest_results()
    assert rid == "20260825T120000", (
        "a research run's results leaked onto Home, Output or the model pages")
    assert res["forecast_date"] == "y"
    # the Forecast tab's newest run skips it too
    assert ui_shared._latest_results(newest=True)[0] == "20260825T120000"


def test_latest_results_recognises_pre_flag_research_specs(tmp_path,
                                                           monkeypatch):
    # results.json files written before the research flag existed carry only
    # the spec; the skip must recognise those too
    from app.ui import shared as ui_shared
    f = tmp_path / "w" / "results.json"
    f.parent.mkdir(parents=True)
    f.write_text(json.dumps({
        "forecast_date": "x",
        "spec": json.dumps({"extra": {"members": 3}})}))
    monkeypatch.setattr(ui_shared, "_workroot_results", lambda: [f])
    rid, res = ui_shared._latest_results()
    assert rid is None and res is None
    assert ui_shared._latest_results(newest=True) == (None, None)


def test_wis_card_keeps_the_rule_off_the_report():
    from app.core import scoring
    df = pd.DataFrame({
        "location": ["Ohio", "Iowa"], "fips": ["39", "19"],
        "horizon": [1, 1], "wis": [10.0, 12.0], "base_wis": [20.0, 12.0],
        "rel": [0.5, 1.0]})
    html = scoring.summary_table_html(df)
    # the rule lives in the console (CELL_RULE_NOTE), not under the
    # report's tables (Ely, 2026-10-07); the counts still show
    assert "A scored week is" not in html
    assert scoring.CELL_RULE_NOTE not in html
    assert "Scored weeks" in html


def test_load_truth_records_its_source(tmp_path, monkeypatch):
    # hub-free (CI has FLUBNF_HUB=/nonexistent): a fixture hub exercises
    # BOTH branches of the marker the fallback used to lack entirely
    from app.core import data, scoring
    hub = tmp_path / "hub"
    (hub / "target-data").mkdir(parents=True)
    csv = ("date,location,location_name,value\n"
           "2026-01-03,39,Ohio,100\n")
    (hub / "target-data" / "target-hospital-admissions.csv").write_text(csv)
    (hub / "auxiliary-data").mkdir()
    (hub / "auxiliary-data" / "locations.csv").write_text(
        "location,location_name,abbreviation\n39,Ohio,OH\n")
    monkeypatch.setattr(scoring, "HUB", hub)
    scoring.load_truth()
    assert scoring.TRUTH_SOURCE == "settled"
    # settled file gone, archive present: the fallback must say so
    (hub / "target-data" / "target-hospital-admissions.csv").unlink()
    vfile = tmp_path / "target-hospital-admissions_2026-01-03.csv"
    vfile.write_text(csv)
    monkeypatch.setattr(data, "vintages", lambda: ["2026-01-03"])
    monkeypatch.setattr(data, "vintage_path", lambda d: str(vfile))
    scoring.load_truth()
    assert scoring.TRUTH_SOURCE == "vintage 2026-01-03"


def test_retro_week_budget_never_below_fixed_floor():
    from app.core import retro
    from app.core.engines import pf as pf_engine
    tiny = [{"n_obs": 5, "particles": 1000}]
    assert max(retro.WEEK_TIMEOUT_S,
               pf_engine.budget_seconds(pf_engine.shard_cells(tiny, 4))) \
        >= retro.WEEK_TIMEOUT_S


def _fake_cell(tmp_path, n_obs, n_cols, k, last_observed=10.0):
    import numpy as np
    d = tmp_path / "cell"
    runs = d / "out" / "Results" / "PF" / "Runs"
    runs.mkdir(parents=True, exist_ok=True)
    # two particles; column j holds the value j, so labels are decodable
    tr = np.tile(np.arange(n_cols, dtype=float), (2, 1))
    np.savetxt(runs / "x_traj_noise.txt", tr)
    cell = {"key": "Ohio_r0", "dir": str(d), "location": "Ohio",
            "n_obs": n_obs, "last_observed": last_observed,
            "weeks_dropped": k}
    (tmp_path / "cells.json").write_text(json.dumps([cell]))
    return tmp_path


def test_collect_zero_drop_unchanged(tmp_path):
    # n_obs=3, forecast 4: columns 0..6; origin col 2 -> scale 10/2 = 5;
    # anchor under hz.ORIGIN, forecasts under "0".."3"
    from app.core import horizons as hz
    from app.core.engines import pf as pf_engine
    wr = _fake_cell(tmp_path, n_obs=3, n_cols=7, k=0)
    d = pf_engine.collect(wr)["Ohio"]
    assert d[hz.ORIGIN] == [10.0, 10.0]     # anchored origin, col 2 * 5
    assert d["0"] == [15.0, 15.0]           # first forecast, col 3 * 5
    assert d["3"] == [30.0, 30.0]           # last forecast, col 6 * 5


def test_collect_shifts_horizons_by_weeks_dropped(tmp_path):
    # k=1: the forecast extends to 5 steps (8 columns). The as-of week, col 3
    # (the nowcast of the dropped week), is the anchor; the first forecast is
    # col 4 (it once read col 3, a week early)
    from app.core import horizons as hz
    from app.core.engines import pf as pf_engine
    wr = _fake_cell(tmp_path, n_obs=3, n_cols=8, k=1)
    d = pf_engine.collect(wr)["Ohio"]
    assert d[hz.ORIGIN] == [15.0, 15.0]     # col 3 * 5: nowcast of asof week
    assert d["0"] == [20.0, 20.0]           # first forecast, col 4 * 5
    assert d["3"] == [35.0, 35.0]           # last forecast, col 7 * 5


def test_collect_refuses_pre_fix_workroot_with_drop(tmp_path):
    # a trimmed run whose traj was NOT extended is refused by name, never
    # read at the wrong columns: the cell is recorded as failed and left
    # out, so it cannot cost the other cells their samples
    from app.core.engines import pf as pf_engine
    wr = _fake_cell(tmp_path, n_obs=3, n_cols=7, k=1)
    assert "Ohio" not in pf_engine.collect(wr)
    why = json.loads((wr / "pf_status.json").read_text())["Ohio_r0"]
    assert why.startswith("FAIL: trajectory ")
    assert "7 columns, 8 needed for weeks_dropped=1" in why
    assert "did not extend the forecast" in why
    assert why.endswith("excluded from assembly")


def _gapped(tmp_path, n_cols, k=0):
    # 3 .exp rows at week offsets 0, 2, 4 (weeks 1 and 3 unreported)
    wr = _fake_cell(tmp_path, n_obs=3, n_cols=n_cols, k=k)
    cells = json.loads((wr / "cells.json").read_text())
    cells[0]["last_week_offset"] = 4
    (wr / "cells.json").write_text(json.dumps(cells))
    return wr


def test_collect_reads_a_gapped_series_by_week_columns(tmp_path):
    # one column per WEEK: offsets 0..4 plus 4 forecast weeks = 9 columns;
    # the origin is column 4 (not n_obs-1 = 2), scale 10/4
    from app.core import horizons as hz
    from app.core.engines import pf as pf_engine
    d = pf_engine.collect(_gapped(tmp_path, n_cols=9))["Ohio"]
    assert d[hz.ORIGIN] == [10.0, 10.0]
    assert d["0"] == [12.5, 12.5]           # col 5 * 2.5
    assert d["3"] == [20.0, 20.0]           # col 8 * 2.5


def test_collect_reads_a_gapped_series_by_row_columns(tmp_path):
    # one column per .exp ROW: 3 rows plus 4 forecast = 7 columns, origin 2
    from app.core import horizons as hz
    from app.core.engines import pf as pf_engine
    d = pf_engine.collect(_gapped(tmp_path, n_cols=7))["Ohio"]
    assert d[hz.ORIGIN] == [10.0, 10.0]
    assert d["0"] == [15.0, 15.0]
    assert d["3"] == [30.0, 30.0]


def test_collect_refuses_a_gapped_series_of_neither_width(tmp_path):
    from app.core.engines import pf as pf_engine
    wr = _gapped(tmp_path, n_cols=8)
    assert "Ohio" not in pf_engine.collect(wr)
    status = json.loads((wr / "pf_status.json").read_text())
    assert "8 columns; a gapped series needs 9" in status["Ohio_r0"]


def test_analogue_drop_moves_anchor_and_extends_span(tmp_path, monkeypatch):
    from app.core.engines import analogue as eng
    vintage = tmp_path / "v.csv"
    rows = ["date,location,location_name,value"]
    dates = pd.date_range("2025-12-06", periods=5, freq="7D")
    for d, val in zip(dates, [5, 6, 7, 8, 9]):
        rows.append(f"{d.date()},39,Ohio,{val}")
    vintage.write_text("\n".join(rows) + "\n")
    locs = tmp_path / "locations.csv"
    locs.write_text("location,location_name,abbreviation\n39,Ohio,OH\n")
    monkeypatch.setattr(eng, "vintage_path", lambda d: str(vintage))
    monkeypatch.setattr(eng, "LOCATIONS", str(locs))
    calls = []

    def fake_forecast(anchor, as_of, horizon, bank, levels, **kw):
        calls.append((anchor, str(as_of), horizon))
        return {0.5: anchor}

    monkeypatch.setattr(eng.AN, "forecast", fake_forecast)

    def spec(drop, same_day):
        return type("S", (), {"forecast_date": "2026-01-03",
                              "locations": ["Ohio"],
                              "weeks_to_drop": drop,
                              "drop_same_day": same_day})()

    eng.run(spec(0, False))
    assert calls[0] == (9.0, "2026-01-03", 1)      # historical path exact
    calls.clear()
    eng.run(spec(1, False))
    # anchor steps back one observed week; window follows it; spans extend
    assert calls[0] == (8.0, "2025-12-27", 2)
    assert [c[2] for c in calls] == [2, 3, 4, 5]
    calls.clear()
    # drop_same_day: the vintage's last row is dated the forecast date, so
    # it is trimmed like an explicit one-week drop
    eng.run(spec(0, True))
    assert calls[0] == (8.0, "2025-12-27", 2)
    calls.clear()
    # no same-day row: the rule trims nothing, and the anchor is the newest
    # REPORTED week (2026-01-03), a week before the as-of: its own date
    # drives the window and the span reaches as-of + 7 (the anchor was once
    # paired with a window a week later, a week of look-ahead)
    spec_late = type("S", (), {"forecast_date": "2026-01-10",
                               "locations": ["Ohio"],
                               "weeks_to_drop": 0,
                               "drop_same_day": True})()
    eng.run(spec_late)
    assert calls[0] == (9.0, "2026-01-03", 2)


def test_calendar_distance_week53_sits_between_52_and_1():
    # week 53 maps to ring position 52.5: adjacent to both neighbours,
    # never conflated with week 1 (the old arithmetic gave distance 0)
    from flubnf.analogue import calendar_distance as cd
    assert cd(53, 1) == 1
    assert cd(53, 52) == 1
    assert cd(53, 3) == 3
    assert cd(53, 53) == 0
    # every pair within 1..52 is untouched by the fix
    for a, b, want in ((52, 1, 1), (1, 3, 2), (50, 2, 4), (10, 10, 0)):
        assert cd(a, b) == want


def test_spec_settings_omits_same_day_line_for_pre_rule_specs():
    from app.core.runs import spec_settings
    pre = {"engine": "all", "forecast_date": "2026-01-03",
           "locations": ["Ohio"], "replicates": 3, "particles": 10_000}
    labels = [k for k, _ in spec_settings(pre)]
    assert "same-day week" not in labels, (
        "a run recorded before the nowcast rule existed must not be "
        "described as having applied it")
    post = dict(pre, drop_same_day=True)
    assert ("same-day week", "treated as unreported") in spec_settings(post)
    kept = dict(pre, drop_same_day=False)
    assert ("same-day week", "kept") in spec_settings(kept)


def test_prepare_trim_refuses_a_gapped_tail(monkeypatch, tmp_path):
    # the trimmed rows must be calendar-consecutive with the as-of week; a
    # NaN gap refuses loudly instead of mislabelling
    import pytest
    from app.core.engines import pf as pf_engine

    class FakeState:
        observed = [10.0, 12.0, 14.0]
        times = [18, 19, 23]          # gap: weeks 20-22 missing, 23 same-day
        n_obs = 3
        last_week_offset = 23

    spec = type("S", (), {
        "forecast_date": "2025-12-27", "season_start": "2025-08-02",
        "weeks_to_drop": 0, "drop_same_day": True, "locations": ["Ohio"],
        "replicates": 1, "particles": 100, "jitter": 0.3,
        "observable_mode": "integrated", "extra": {}})()
    from datetime import date
    off = (date(2025, 12, 27) - date(2025, 8, 2)).days // 7
    FakeState.times = [off - 5, off - 4, off]   # tail gap of 4 weeks
    import flubnf.sihrs_fit as sf
    monkeypatch.setattr(sf, "resolve_state", lambda *a, **k: FakeState())
    # hub-free: a fixture vintage (prepare resolves the path before the trim)
    import app.core.data as data
    vfile = tmp_path / "vintage.csv"
    vfile.write_text("date,location,location_name,value\n")
    monkeypatch.setattr(data, "vintage_path", lambda d: str(vfile))
    with pytest.raises(ValueError, match="not calendar-consecutive"):
        pf_engine.prepare(spec, tmp_path)


def test_any_weekday_resolves_to_a_published_saturday(monkeypatch):
    """Any non-Saturday resolves to the newest week the archive holds (a week
    ends Saturday but publishes Wednesday); a typed Saturday stays exact."""
    from app.ui import server
    from app.ui import state as ui_state
    from app.core import data as dm
    from fastapi.testclient import TestClient

    # archive holds up to 2026-02-14; the week ending 02-21 is not out yet
    # (the server reads app.core.data through a lazy proxy: patch the module)
    monkeypatch.setattr(dm, "vintages",
                        lambda: ["2026-02-07", "2026-02-14"])
    c = TestClient(server.app)
    for day, why in (("2026-02-18", "Wednesday, data just landed"),
                     ("2026-02-16", "Monday, week not published yet"),
                     ("2026-02-20", "Friday")):
        ui_state._status["flash"] = None
        ui_state._status["running"] = None
        c.post("/run", data={"forecast_date": day, "locations": []},
               follow_redirects=False)
        flash = ui_state._status.get("flash") or ""
        assert "2026-02-14" in flash, (
            f"{why}: expected the newest published week, got {flash[:120]}")


def test_flash_messages_do_not_delete_each_other():
    """A second flash no longer overwrites the first."""
    from app.ui import shared as ui_shared
    from app.ui import state as ui_state
    ui_state._status["flash"] = None
    ui_shared._flash("first thing")
    ui_shared._flash("second thing")
    both = ui_state._status["flash"]
    assert "first thing" in both and "second thing" in both
    ui_shared._flash("second thing")          # idempotent, no duplication
    assert ui_state._status["flash"].count("second thing") == 1

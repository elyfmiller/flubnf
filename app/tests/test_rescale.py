"""The rescale to the newest report (app/core/rescale.py): every fit's
factor is recorded, a location outside the band is flagged on the run page,
Output and the weekly report, and no number moves. With the zero week it
used to pin on trimmed runs (engines/pf.py _pool)."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core import coverage, report_grid, rescale          # noqa: E402
from app.core import horizons as hz                          # noqa: E402
from app.core import runs as runs_mod                        # noqa: E402
from app.core.engines import pf as pf_engine                 # noqa: E402

from test_audit_fixes import _fake_cell                      # noqa: E402
from test_oracle_step import hubfiles                        # noqa: E402,F401
from test_optional_outputs import _default_run, pipeline_env  # noqa: E402,F401

#: the week of 2026-11-14's fits: {location: [newest report, [each fit's
#: own median for that week]]}
STORED = Path(__file__).parent / "fixtures" / "rescale_2026-11-14.json"


def _stored() -> dict:
    return {loc: [(last, m, True, 0) for m in meds] for loc, (last, meds) in
            json.loads(STORED.read_text()).items()}


# --- the record ---------------------------------------------------------------

def test_a_stored_week_reports_idaho_and_counts_the_fits_outside():
    got = rescale.record(_stored())
    assert len(got) == 53
    idaho = got["Idaho"]
    assert idaho["reported"] == 17
    assert [round(f, 3) for f in idaho["cells"]] == [0.444, 0.471, 0.472]
    assert idaho["factor"] == pytest.approx(17 / idaho["fitted"], abs=1e-3)
    assert rescale.cells_outside(got) == (22, 159)
    far = rescale.outside(got)
    assert [loc for loc, _ in far][:2] == ["Idaho", "West Virginia"]
    assert rescale.line(got) == (
        f"{len(far)} of 53 locations outside 0.8 to 1.25: "
        + ", ".join(f"{loc} {e['factor']:.2f}" for loc, e in far[:6])
        + f" and {len(far) - 6} more")
    assert rescale.words(idaho) == (
        "multiplied by 0.47: the newest report is 17, the filter's own "
        "median for that week 36.1")


def test_the_band_includes_its_ends_and_ranks_by_distance_from_one():
    by = rescale.record({
        "low": [(80.0, 100.0, True, 0)], "high": [(125.0, 100.0, True, 0)],
        "under": [(79.0, 100.0, True, 0)], "over": [(200.0, 100.0, True, 0)],
        "far under": [(40.0, 100.0, True, 0)]})
    assert [loc for loc, _ in rescale.outside(by)] == [
        "far under", "over", "under"]
    assert rescale.line(rescale.record({"a": [(9.0, 10.0, True, 0)]})) == \
        "none of 1 location outside 0.8 to 1.25"


def test_a_location_that_was_not_rescaled_has_no_factor():
    by = rescale.record({"Ohio": [(0.0, 4.0, False, 0), (0.0, 6.0, False, 0)],
                         "Utah": [(10.0, 0.0, False, 0), (10.0, 20.0, True, 0)]})
    assert by["Ohio"] == {"reported": 0.0, "fitted": 5.0}
    # the fits that were rescaled speak for the location
    assert by["Utah"] == {"reported": 10.0, "fitted": 20.0, "factor": 0.5,
                          "cells": [0.5]}
    assert rescale.line({"Ohio": by["Ohio"]}) == ""
    assert rescale.outside(None) == [] and rescale.of({"rescale": 3}) == {}


def test_a_fault_costs_the_record_never_the_run():
    out = {}
    rescale.keep(out, "pf", type("D", (), {"rescale": {"Ohio": [(1, 2)]}})())
    assert list(out) == ["rescale_error"]
    out = {}
    rescale.keep(out, "pf", {"Ohio": {}})      # samples with no record
    assert out == {}


def test_a_small_rate_is_never_recorded_as_0():
    """A dataset of rates: medians and factors under 0.01 keep figures."""
    by = rescale.record({"Ohio": [(0.0012, 0.0041, True, 0)],
                         "Utah": [(0.5, 41000.0, True, 0)]})
    assert by["Ohio"]["fitted"] == 0.0041 and by["Ohio"]["factor"] == 0.2927
    assert rescale.words(by["Ohio"]) == (
        "multiplied by 0.29: the newest report is 0.0012, the filter's own "
        "median for that week 0.0041")
    assert by["Utah"]["factor"] == 1.22e-05
    assert rescale.line(by).endswith(": Utah 1.2e-05, Ohio 0.29")


def test_an_earlier_last_week_is_said_to_be_earlier():
    """The newest weeks dropped, set aside or not reported: the report the
    fit ended on is not the newest one the week has."""
    by = rescale.record({"Ohio": [(40.0, 100.0, True, 1)],
                         "Utah": [(40.0, 100.0, True, 2)],
                         "Iowa": [(40.0, 100.0, True, 0)]})
    assert [by[n].get("weeks_back") for n in ("Ohio", "Utah", "Iowa")] == [
        1, 2, None]
    said = rescale.words(by["Ohio"])
    assert "the newest report fitted (1 week before the as-of) is 40" in said
    assert "(2 weeks before the as-of)" in rescale.words(by["Utah"])
    assert "the newest report is 40" in rescale.words(by["Iowa"])


def test_a_fit_without_a_number_is_left_out_of_the_median():
    nan = float("nan")
    by = rescale.record({"Ohio": [(10.0, nan, False, 0), (10.0, 20.0, True, 0)],
                         "Utah": [(10.0, nan, False, 0)]})
    assert by["Ohio"]["fitted"] == 20.0 and by["Ohio"]["cells"] == [0.5]
    assert by["Utah"] == {"reported": 10.0, "fitted": None}
    json.dumps(by, allow_nan=False)


# --- collect ------------------------------------------------------------------

def test_collect_records_each_fit_and_moves_nothing(tmp_path):
    # n_obs 3, column j holds j: the origin's median is 2, the report 10
    d = pf_engine.collect(_fake_cell(tmp_path, n_obs=3, n_cols=7, k=0))
    assert d["Ohio"]["0"] == [15.0, 15.0]
    assert d.rescale == {"Ohio": [(10.0, 2.0, True, 0)]}
    assert rescale.record(d.rescale)["Ohio"]["factor"] == 5.0


def test_a_zero_report_pins_the_as_of_week_only_when_it_is_that_week(
        tmp_path):
    # no trim: the as-of week is the report, 0
    d = pf_engine.collect(_fake_cell(tmp_path / "a", 3, 7, 0,
                                     last_observed=0.0))
    assert d["Ohio"][hz.ORIGIN] == [0.0, 0.0]
    assert d["Ohio"]["0"] == [3.0, 3.0]
    assert d.rescale == {"Ohio": [(0.0, 2.0, False, 0)]}
    # one week trimmed: the as-of week is the filter's forecast for it
    d = pf_engine.collect(_fake_cell(tmp_path / "b", 3, 8, 1,
                                     last_observed=0.0))
    assert d["Ohio"][hz.ORIGIN] == [3.0, 3.0]
    assert d["Ohio"]["0"] == [4.0, 4.0]
    assert d.rescale == {"Ohio": [(0.0, 2.0, False, 1)]}


# --- the pages ----------------------------------------------------------------

ONE = {"by_location": {"pf": {
    "Ohio": {"reported": 17.0, "fitted": 36.1, "factor": 0.471,
             "cells": [0.471]},
    "Utah": {"reported": 9.0, "fitted": 9.0, "factor": 1.0,
             "cells": [1.0]}}}}


def test_a_run_records_the_rescale_and_its_pages_flag_it(
        pipeline_env, monkeypatch):                             # noqa: F811
    from app.core.runs import Ledger
    from app.ui import server as srv
    from app.ui import shared as ui_shared
    fixed = pf_engine.collect
    sent = {}

    def collect(w):
        d = pf_engine.Draws(fixed(w))
        d.rescale = {n: [(50.0, 50.0, True, 0)] for n in pipeline_env["names"]}
        d.rescale["Ohio"] = [(17.0, 38.0, True, 0), (17.0, 36.0, True, 0)]
        return d
    _, before = _default_run(pipeline_env["names"])
    assert "rescale" not in before
    monkeypatch.setattr(pf_engine, "collect", collect)
    from app.ui import pipeline as P
    monkeypatch.setattr(P, "_write_weekly_report",
                        lambda *a, **k: sent.update(a=a, k=k))
    _, out = _default_run(pipeline_env["names"])
    ohio = out["rescale"]["by_location"]["pf"]["Ohio"]
    assert ohio == {"reported": 17.0, "fitted": 37.0, "factor": 0.4595,
                    "cells": [0.4474, 0.4722]}
    assert out["submissions"].keys() == before["submissions"].keys()
    ui_shared._invalidate_scans()
    rid = Ledger().rows(1)[0]["run_id"]
    client = TestClient(srv.app)
    said = ("multiplied by 0.46: the newest report is 17, the filter&#39;s "
            "own median for that week 37")
    for url in ("/output", f"/runs/{rid}"):
        page = client.get(url).text
        # on Output with its file, on the run's page once for the run
        if url == "/output":
            assert "1 rescaled far" in page
            assert f"<b>Ohio</b>: {said}" in page
        else:
            assert "rescaled far" not in page
            assert f"<b>Ohio</b> <span>Oracle SIHRS: {said}" in page
    page = client.get(f"/runs/{rid}").text
    assert "1 of 4 locations outside 0.8 to 1.25: Ohio 0.46" in page


def test_the_same_files_leave_a_run_that_records_the_rescale(
        pipeline_env, monkeypatch):                             # noqa: F811
    fixed = pf_engine.collect
    _, before = _default_run(pipeline_env["names"])

    def collect(w):
        d = pf_engine.Draws(fixed(w))
        d.rescale = {"Ohio": [(17.0, 38.0, True, 0)]}
        return d
    kept = {m: Path(p).read_bytes() for m, p in before["submissions"].items()}
    monkeypatch.setattr(pf_engine, "collect", collect)
    _, after = _default_run(pipeline_env["names"])
    assert after["rescale"]
    assert {m: Path(p).read_bytes()
            for m, p in after["submissions"].items()} == kept


def test_the_results_row_names_the_locations_and_says_why():
    head, cell = runs_mod.rescale_row({"rescale": ONE})
    assert head == "Rescaled to the newest report"
    assert cell.startswith("1 of 2 locations outside 0.8 to 1.25: Ohio 0.47")
    assert "Ohio: multiplied by 0.47: the newest report is 17" in cell
    assert "changes no number" in cell
    assert runs_mod.rescale_row({}) is None
    # an own-data run's table carries it too
    assert "Rescaled to the newest report" in runs_mod.dataset_results_html(
        {"rescale": ONE}, {"extra": {"dataset": "x"}})


def test_a_files_coverage_lists_only_its_own_member_and_locations():
    got = coverage.file_coverage({"rescale": ONE}, "pf", "m",
                                 ["Ohio", "Utah"], {"Ohio", "Utah"})
    assert [loc for loc, _ in got["rescaled"]] == ["Ohio"]
    assert coverage.file_coverage({"rescale": ONE}, "analogue", "m",
                                  ["Ohio"], {"Ohio"})["rescaled"] == []
    assert coverage.file_coverage({"rescale": ONE}, "pf", "m",
                                  ["Ohio", "Utah"], {"Utah"})["rescaled"] == []


def test_the_weekly_reports_panel_is_marked():
    f = {"times": ["2026-11-14"], "q": [[1.0]]}
    grid = {"panels": [{"key": "39", "name": "Ohio", "models": {"pf": f}},
                       {"key": "49", "name": "Utah", "models": {"pf": f}}]}
    got = report_grid.attach_cap(grid, None, None, ONE)
    marks = {p["key"]: p.get("marks") for p in got["panels"]}
    assert marks["39"] and marks["39"][0][0] == report_grid.RESCALED[0]
    assert "multiplied by 0.47" in marks["39"][0][1]
    assert not marks["49"]
    assert report_grid.marks_key(got) == ": ".join(report_grid.RESCALED)
    # drawn without the filter's model: nothing of its own to mark
    alone = {"panels": [{"key": "39", "name": "Ohio",
                         "models": {"analogue": f}}]}
    assert not report_grid.attach_cap(alone, None, None, ONE)[
        "panels"][0].get("marks")


def test_the_report_keeps_the_record_in_its_inputs_and_draws_it(tmp_path):
    import inspect

    from app.core import report_v2
    from app.ui import pipeline as P
    from test_cap_record import _marked
    assert '"rescale"' in inspect.getsource(P._write_weekly_report)
    bundle = _marked()
    name = next(p["name"] for p in bundle["grid"]["panels"]
                if "pf" in p["models"])
    plain = report_v2.render_bundle(bundle, tmp_path / "a.html").read_text()
    entry = ONE["by_location"]["pf"]["Ohio"]
    bundle["rescale"] = {"by_location": {"pf": {name: entry}}}
    page = report_v2.render_bundle(bundle, tmp_path / "b.html").read_text()
    said = "the newest report is 17"          # the panel's mark
    assert said in page and said not in plain


def test_an_own_data_run_records_the_rescale_too(tmp_path, monkeypatch):
    from app.core import custom_run as CR
    from app.core import datasets as D
    from test_custom_run import _fake_pf, grouped_bytes, spec_for
    monkeypatch.setattr(D, "ROOT", tmp_path / "datasets")
    ds = D.ingest(grouped_bytes(), "wave", kind="count")
    _fake_pf(monkeypatch, ds.groups)
    fixed = pf_engine.collect

    def collect(w):
        d = pf_engine.Draws(fixed(w))
        d.rescale = {ds.groups[0]: [(17.0, 34.0, True, 0)]}
        return d
    monkeypatch.setattr(pf_engine, "collect", collect)
    out, _ = CR.run(spec_for(ds, engine="all"), ds, tmp_path / "w",
                    pf_state="ready")
    assert out["rescale"]["by_location"]["pf"] == {ds.groups[0]: {
        "reported": 17.0, "fitted": 34.0, "factor": 0.5, "cells": [0.5]}}


def test_draws_are_a_plain_mapping_to_everything_else():
    d = pf_engine.Draws({"Ohio": {"0": [1.0]}})
    assert d == {"Ohio": {"0": [1.0]}} and d.rescale == {}
    assert json.dumps(d) == '{"Ohio": {"0": [1.0]}}'
    assert np.asarray(d["Ohio"]["0"]).tolist() == [1.0]

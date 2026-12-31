"""One member's failure does not cost the other's file (plan step 5).

What is held here, through the real pipeline._run_all with the console
fixture of test_oracle_step (fake engines, the real Oracle step):
  * a raise in the filter's prepare (a refusal before any location, or
    every location failed), execute or collect is recorded (pf_error; each
    cell or location in pf_failures and pf_status.json), the Oracle step
    is skipped, and the Groundhog's file is written as a run without the
    failure writes it; the run ends "partial" and is not complete, and the
    run page lists the step;
  * a raise in the Oracle step sets oracle "failed" and oracle_error,
    keeps the filter's own forecasting sample (pf_filter.json.gz), clears
    the member's samples everywhere downstream (no file, results.json's
    pf table empty), withholds the file with the reason and names the run's
    member the filter alone;
  * a raise in the Groundhog leaves an_q empty, recorded (its notes
    dropped), and the Oracle SIHRS file as it would be, in a run of both
    models and in an Oracle SIHRS-only run, which it serves for pages;
  * a raise with no message is recorded under its type's name;
  * Stop passes through every contained step; a run in which no other
    member writes a file (one model, the bare analogue, the plain filter)
    still ends in an error;
  * a run that lost a member never replaces an archive that holds that
    member's file (archive_record's fewer-members rule);
  * the two-strain research member is contained the same way;
  * a raise in either run worker's setup releases the "starting" claim;
  * collect records a cell with no trajectory and a short one, and goes
    on; record_stage_failure and collect_failures;
  * runs.oracle_applied, value by value, and its readers (the member's
    name, the settings rows, a season tree, the home outlook).
"""
import gzip
import json
import os
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import app.core.engines.analogue as an_engine                # noqa: E402
import app.core.engines.pf as pf_engine                      # noqa: E402
import app.core.runs as runs_mod                             # noqa: E402
from app.core import horizons as hz                          # noqa: E402
from app.core import oracle as oracle_mod                    # noqa: E402
from app.core import archive_record as ar                    # noqa: E402
from app.core import reclaim                                 # noqa: E402
from app.core.runs import Ledger, RunSpec                    # noqa: E402
from app.core.site_build import PF_LABEL_FILTER, PF_LABEL_ORACLE  # noqa: E402
from app.ui import pipeline as ui_pipeline                   # noqa: E402
from app.ui import shared as ui_shared                       # noqa: E402
from app.ui import state as ui_state                         # noqa: E402
from app.ui.routes import forecast as ui_forecast            # noqa: E402

from test_oracle_step import ASOF, console, hubfiles         # noqa: E402,F401
from test_pf_hardening import _GOOD_TRAJ, _traj_cell         # noqa: E402

_REAL_ARCHIVE = ui_pipeline._archive_run     # before any fixture stubs it

SIHRS = "NAU_PyBNF-OracleSIHRS"
GH = "NAU_PyBNF-GroundHogCGR"
LOCS = ("Ohio", "Utah")


def _run(engine="all", members=2, aux=None, oracle=None, knobs=None):
    spec = RunSpec(engine=engine, forecast_date=ASOF, locations=list(LOCS),
                   replicates=1,
                   extra={**ui_forecast._run_extra(members, "vintage", aux,
                                                   oracle),
                          **({"knobs": knobs} if knobs else {})})
    ui_pipeline._run_all(spec)
    row = Ledger().rows(1)[0]
    out = json.loads(row.get("outcome") or "{}")
    return row, out, runs_mod.APP_STATE / "workroots" / row["run_id"]


def _bytes(out, model):
    return Path(out["submissions"][model]).read_bytes()


def _page(row):
    """The run page, as served."""
    from fastapi.testclient import TestClient
    from app.ui import server as srv
    return TestClient(srv.app).get(f"/runs/{row['run_id']}").text


def _failed_chip(out):
    return "a model failed; its file not written" in (
        ui_shared._outcome_chips(json.dumps(out)))


@pytest.fixture
def clean(console, monkeypatch):  # noqa: F811
    """A run with nothing failing, first: the files a failure must leave
    as they are. The archive is spied (its kwargs)."""
    seen = []
    monkeypatch.setattr(ui_pipeline, "_archive_run",
                        lambda w, d, **k: seen.append(k) or "archived")
    row, out, w = _run()
    assert row["status"] == "ok" and set(out["submissions"]) == {SIHRS, GH}
    assert seen[-1]["complete"] is True
    return {"out": out, "archive": seen,
            "files": {m: _bytes(out, m) for m in (SIHRS, GH)}}


def _cells_json(w, locs=LOCS):
    (Path(w) / "cells.json").write_text(json.dumps(
        [{"key": f"{loc}_r0", "dir": str(Path(w) / f"{loc}_r0"),
          "location": loc, "replicate": 0, "n_obs": 3} for loc in locs]))
    return []


def _assert_only_the_filter_failed(clean, row, out, w):
    assert row["status"] == "partial" and "error" not in out
    assert set(out["submissions"]) == {GH}
    assert _bytes(out, GH) == clean["files"][GH]
    assert out["submission_withheld"].startswith(
        f"{oracle_mod.MEMBER_NAME}: the filter failed (")
    assert _failed_chip(out)
    assert clean["archive"][-1]["complete"] is False
    res = json.loads((w / "results.json").read_text())
    assert res["models"]["pf"] == {} and res["models"]["analogue"]
    # the Oracle step never ran on nothing
    assert "oracle" not in out and out["oracle_wanted"] is True
    assert not (w / oracle_mod.PROVENANCE_NAME).exists()
    assert not (w / oracle_mod.FILTER_RECORD_NAME).exists()
    # the record keeps the fit trees as evidence
    assert reclaim.workroot_failures(w)
    assert ui_state._status["running"] is None


# ------------------------------------------------------------ the filter

def test_a_prepare_refusal_costs_the_filters_file_only(clean, monkeypatch):
    def refuse(spec, w):
        raise RuntimeError("Perl was not found on PATH.")
    monkeypatch.setattr(pf_engine, "prepare", refuse)
    row, out, w = _run()
    _assert_only_the_filter_failed(clean, row, out, w)
    assert out["pf_error"] == "prepare: Perl was not found on PATH."
    want = {loc: "FAIL: prepare: Perl was not found on PATH." for loc in LOCS}
    assert out["pf_failures"] == want
    assert json.loads((w / "pf_status.json").read_text()) == want
    assert "pf_cells" not in out
    # the run page lists the step; the settings say the step had nothing
    page = _page(row)
    assert "<code>pf_error</code>" in page
    assert "prepare: Perl was not found on PATH." in page
    assert dict(runs_mod.spec_settings(row["spec"], out))["Oracle step"] == (
        "not run: the filter failed (prepare: Perl was not found on PATH.)")


def test_every_location_failed_in_prepare_names_each(clean, monkeypatch):
    def all_failed(spec, w):
        (Path(w) / pf_engine.PREPARE_FAILURES_NAME).write_text(json.dumps(
            {loc: f"FAIL: prepare: {loc} has no reported week"
             for loc in LOCS}))
        (Path(w) / "cells.json").write_text("[]")
        raise RuntimeError("prepare failed for all 2 location(s)")
    monkeypatch.setattr(pf_engine, "prepare", all_failed)
    row, out, w = _run()
    _assert_only_the_filter_failed(clean, row, out, w)
    assert out["pf_failures"] == {
        loc: f"FAIL: prepare: {loc} has no reported week" for loc in LOCS}
    # the Forecast tab's "failed" preset still offers them
    from app.ui.forecast_aids import _failed_locations
    assert _failed_locations(row, list(LOCS), "US") == list(LOCS)


def test_a_raise_in_the_fits_costs_the_filters_file_only(clean, monkeypatch):
    read = []
    monkeypatch.setattr(pf_engine, "prepare", lambda spec, w: _cells_json(w))

    def no_status(w):
        # what execute raises when no runner wrote any status
        raise RuntimeError("PF runner produced no status: ImportError: "
                           "No module named 'pybnf'")
    monkeypatch.setattr(pf_engine, "execute", no_status)
    monkeypatch.setattr(pf_engine, "collect", lambda w: read.append(w))
    row, out, w = _run()
    _assert_only_the_filter_failed(clean, row, out, w)
    assert out["pf_error"].startswith("execute: PF runner produced no status")
    assert set(out["pf_failures"]) == {"Ohio_r0", "Utah_r0"}
    assert all(v.startswith("FAIL: execute: PF runner produced no status")
               for v in out["pf_failures"].values())
    assert read == []               # nothing is read after a failed execute


def test_a_budget_end_with_no_cell_ok_keeps_each_cells_reason(
        clean, monkeypatch):
    """The time budget ended a grid in which no cell finished: execute
    writes every cell's reason to pf_status.json, then raises. The filter's
    file is lost, the Groundhog's is written, and each cell keeps the
    reason execute wrote."""
    read = []
    monkeypatch.setattr(pf_engine, "prepare", lambda spec, w: _cells_json(w))
    msg = ("time budget: 0 of 2 cells finished; no cell had finished for "
           "15 min (the floor, above 30 x the 9 s predicted for the slowest "
           "cell) when the grid stopped at 60 min (budget 60 min)")

    def over(w):
        (Path(w) / "pf_status.json").write_text(json.dumps(
            {"Ohio_r0": "FAIL: " + msg, "Utah_r0": "FAIL: " + msg}))
        raise RuntimeError(msg)
    monkeypatch.setattr(pf_engine, "execute", over)
    monkeypatch.setattr(pf_engine, "collect", lambda w: read.append(w))
    row, out, w = _run()
    _assert_only_the_filter_failed(clean, row, out, w)
    assert out["pf_error"].startswith("execute: time budget: 0 of 2")
    assert out["pf_failures"] == {"Ohio_r0": "FAIL: " + msg,
                                  "Utah_r0": "FAIL: " + msg}
    assert read == []


def test_a_raise_in_collect_costs_the_filters_file_only(clean, monkeypatch):
    monkeypatch.setattr(pf_engine, "prepare", lambda spec, w: _cells_json(w))

    def torn(w):
        (Path(w) / "pf_status.json").write_text(
            json.dumps({"Ohio_r0": "ok", "Utah_r0": "ok"}))
        raise KeyError("n_obs")
    monkeypatch.setattr(pf_engine, "collect", torn)
    row, out, w = _run()
    _assert_only_the_filter_failed(clean, row, out, w)
    assert out["pf_error"] == "collect: 'n_obs'"
    assert out["pf_cells"] == 2
    assert out["pf_failures"] == {k: "FAIL: collect: 'n_obs'"
                                  for k in ("Ohio_r0", "Utah_r0")}


def test_a_stop_in_the_fits_still_stops_the_run(clean, monkeypatch):
    def stop(w):
        raise pf_engine.RunStopped("stopped by user")
    monkeypatch.setattr(pf_engine, "execute", stop)
    row, out, w = _run()
    assert row["status"] == "stopped" and "submissions" not in out
    assert "pf_error" not in out
    assert not (w / "submission").exists()


def test_a_filter_only_run_still_errors(clean, monkeypatch):
    def boom(w):
        raise RuntimeError("the fits could not start")
    monkeypatch.setattr(pf_engine, "execute", boom)
    row, out, w = _run(engine="pf")
    assert row["status"] == "error"
    assert out["error"] == "the fits could not start"
    assert "pf_error" not in out and "submissions" not in out


# ------------------------------------------------------------ the Oracle step

def _no_bank(*a, **k):
    raise RuntimeError("the donor bank could not be built")


def test_an_oracle_step_failure_keeps_the_filters_sample_and_ships_the_other(
        clean, console, monkeypatch):  # noqa: F811
    _srv, raw = console
    monkeypatch.setattr(oracle_mod, "apply_week", _no_bank)
    row, out, w = _run()
    assert row["status"] == "partial" and "error" not in out
    assert out["oracle"] == runs_mod.ORACLE_FAILED == "failed"
    assert out["oracle_error"] == "the donor bank could not be built"
    assert out["pf_failures"] == {} and "pf_error" not in out
    # the filter's own forecasting sample is kept, as on any run
    with gzip.open(w / oracle_mod.FILTER_RECORD_NAME, "rt") as fh:
        kept = json.load(fh)
    assert kept["pf_filter"]["Ohio"]["0"] == raw["Ohio"][hz.ORIGIN]
    assert kept["pf_filter"]["Utah"]["4"] == raw["Utah"]["3"]
    # nothing goes out or is shown under the member's name
    assert set(out["submissions"]) == {GH}
    assert _bytes(out, GH) == clean["files"][GH]
    assert out["submission_withheld"] == (
        f"{oracle_mod.MEMBER_NAME}: the Oracle step failed (the donor bank "
        "could not be built); no file under its name, and the filter's own "
        "forecasting sample is kept (pf_filter.json.gz)")
    res = json.loads((w / "results.json").read_text())
    assert res["oracle"] == "failed" and res["models"]["pf"] == {}
    assert clean["archive"][-1]["complete"] is False
    assert "pf 0 loc" in ui_state._status["log"][-1]
    # the run's member is the filter alone, and its settings say why
    assert runs_mod.pf_member_name(out) == PF_LABEL_FILTER
    settings = dict(runs_mod.spec_settings(row["spec"], out))
    assert settings["Oracle step"] == (
        "failed (the donor bank could not be built), so no file under the "
        "member's name")
    chips = ui_shared._outcome_chips(json.dumps(out))
    assert "a model failed; its file not written" in chips
    assert "research run" not in chips
    assert "<code>oracle_error</code>" in _page(row)


def test_a_stop_in_the_oracle_step_still_stops_the_run(clean, monkeypatch):
    def stop(*a, **k):
        raise pf_engine.RunStopped("stopped by user")
    monkeypatch.setattr(oracle_mod, "apply_week", stop)
    row, out, w = _run()
    assert row["status"] == "stopped"
    assert "oracle" not in out and "submissions" not in out


def test_an_oracle_step_failure_in_a_filter_only_run_still_errors(
        clean, monkeypatch):
    monkeypatch.setattr(oracle_mod, "apply_week", _no_bank)
    row, out, w = _run(engine="pf")
    assert row["status"] == "error" and "donor bank" in out["error"]
    assert "oracle" not in out and "submissions" not in out
    # the filter's own forecasting sample was kept before the step
    assert (w / oracle_mod.FILTER_RECORD_NAME).is_file()


# ------------------------------------------------------------ the Groundhog

def _no_donors(spec, notes=None, **kw):
    # what it noted before the raise describes no forecast
    if notes is not None:
        notes["Ohio"] = "anchor moved back one week"
    raise ValueError("no auxiliary donors could be read")


def test_a_groundhog_failure_costs_its_file_only(clean, monkeypatch):
    monkeypatch.setattr(an_engine, "run", _no_donors)
    row, out, w = _run()
    assert row["status"] == "partial" and "error" not in out
    assert out["analogue_error"] == "no auxiliary donors could be read"
    assert set(out["submissions"]) == {SIHRS}
    assert _bytes(out, SIHRS) == clean["files"][SIHRS]
    assert out["submission_withheld"].endswith(
        ": it failed (no auxiliary donors could be read); no file under "
        "its name")
    res = json.loads((w / "results.json").read_text())
    assert res["models"]["analogue"] == {} and res["models"]["pf"]
    assert out["oracle"].startswith("admissions-fbase@")
    assert runs_mod.pf_member_name(out) == PF_LABEL_ORACLE
    assert clean["archive"][-1]["complete"] is False
    assert "groundhog 0" in ui_state._status["log"][-1]
    assert "analogue_anchor_notes" not in out
    assert _failed_chip(out)
    assert "<code>analogue_error</code>" in _page(row)


def test_a_groundhog_failure_in_an_oracle_sihrs_only_run_costs_no_file(
        clean, monkeypatch):
    """The run writes the filter's member only; the Groundhog serves its
    pages. Its raise is recorded and the file is written as before."""
    row, out, w = _run(engine="pf")
    assert row["status"] == "ok" and set(out["submissions"]) == {SIHRS}
    before = _bytes(out, SIHRS)
    monkeypatch.setattr(an_engine, "run", _no_donors)
    row, out, w = _run(engine="pf")
    assert row["status"] == "partial" and "error" not in out
    assert out["analogue_error"] == "no auxiliary donors could be read"
    assert set(out["submissions"]) == {SIHRS} and _bytes(out, SIHRS) == before
    # it never writes a file in this run, so none is said to be withheld
    assert "submission_withheld" not in out
    assert out["archived"].startswith("skipped: ")


def test_a_raise_with_no_message_is_recorded_by_its_type(clean, monkeypatch):
    def bare(*a, **k):
        raise AssertionError()
    gh = an_engine.run
    monkeypatch.setattr(an_engine, "run", bare)
    row, out, w = _run()
    assert row["status"] == "partial" and set(out["submissions"]) == {SIHRS}
    assert out["analogue_error"] == "AssertionError"
    assert out["submission_withheld"].endswith(
        ": it failed (AssertionError); no file under its name")
    assert _failed_chip(out)
    monkeypatch.setattr(an_engine, "run", gh)
    monkeypatch.setattr(oracle_mod, "apply_week", bare)
    row, out, w = _run()
    assert row["status"] == "partial" and set(out["submissions"]) == {GH}
    assert out["oracle_error"] == "AssertionError" and _failed_chip(out)


def test_a_groundhog_raise_after_every_fit_failed_still_errors(
        clean, monkeypatch):
    """The step still records its bank on no samples, but the filter's
    member has nothing to write: the Groundhog's raise is not contained."""
    monkeypatch.setattr(pf_engine, "execute", lambda w: {
        "Ohio_r0": "FAIL: rc=1", "Utah_r0": "FAIL: rc=1"})
    monkeypatch.setattr(pf_engine, "collect", lambda w: {})
    monkeypatch.setattr(an_engine, "run", _no_donors)
    row, out, w = _run()
    assert row["status"] == "error" and "analogue_error" not in out
    assert out["error"] == "no auxiliary donors could be read"


def test_a_lost_filter_and_an_empty_groundhog_still_errors(clean,
                                                           monkeypatch):
    """With the filter's member lost, a Groundhog that forecasts nothing
    (no raise) leaves no file to write: the run ends in the filter's
    error, as it did before the filter's raise was contained."""
    def refuse(spec, w):
        raise RuntimeError("Perl was not found on PATH.")
    monkeypatch.setattr(pf_engine, "prepare", refuse)
    monkeypatch.setattr(an_engine, "run", lambda spec, **kw: {})
    row, out, w = _run()
    assert row["status"] == "error" and "submissions" not in out
    assert out["error"] == "prepare: Perl was not found on PATH."
    monkeypatch.setattr(pf_engine, "prepare", lambda spec, w: [])
    monkeypatch.setattr(oracle_mod, "apply_week", _no_bank)
    row, out, w = _run()
    assert row["status"] == "error"
    assert out["error"] == "the donor bank could not be built"


def test_both_members_failing_still_errors(clean, monkeypatch):
    monkeypatch.setattr(oracle_mod, "apply_week", _no_bank)
    monkeypatch.setattr(an_engine, "run", _no_donors)
    row, out, w = _run()
    assert row["status"] == "error"
    assert out["error"] == "no auxiliary donors could be read"
    assert out["oracle"] == "failed" and "submissions" not in out


def test_a_raise_where_no_other_member_writes_a_file_still_errors(
        clean, monkeypatch):
    """The plain filter (oracle = none) and the bare analogue (no donors)
    write no hub file: a raise in the other member ends the run in an
    error, as a run of one model does."""
    gh, fits = an_engine.run, pf_engine.execute
    monkeypatch.setattr(an_engine, "run", _no_donors)
    row, out, w = _run(oracle="none")
    assert row["status"] == "error" and "analogue_error" not in out
    monkeypatch.setattr(an_engine, "run", gh)

    def boom(w):
        raise RuntimeError("the fits could not start")
    monkeypatch.setattr(pf_engine, "execute", boom)
    row, out, w = _run(aux="")
    assert row["status"] == "error" and "pf_error" not in out
    monkeypatch.setattr(pf_engine, "execute", fits)
    monkeypatch.setattr(oracle_mod, "apply_week", _no_bank)
    row, out, w = _run(aux="")
    assert row["status"] == "error" and "oracle" not in out


@pytest.mark.parametrize("knobs", [None, {"groundhog.bandwidth": 3}])
def test_the_plain_filter_writes_an_export_never_the_members_file(
        clean, knobs):
    """A run without the Oracle step: its filter's forecast goes under
    FluBNF's own name in export/, so no file of the Oracle SIHRS's name
    ever holds it, -modified included. The Groundhog's file is as ever."""
    from fastapi.testclient import TestClient
    from app.ui import server as srv
    client = TestClient(srv.app)
    row, out, w = _run(oracle="none", knobs=knobs)
    end, own = ("-modified", "_mod") if knobs else ("", "")
    assert row["status"] == "ok" and "submission_withheld" not in out
    assert set(out["submissions"]) == {GH + end}
    assert [p.name for p in (w / "submission").iterdir()] == [GH + end]
    mid = f"FluBNF-SIHRS{own}"
    assert set(out["exports"]) == {mid}
    (f,) = (w / "export").glob("*/*.csv")
    assert f == Path(out["exports"][mid])
    assert f.parent.name == mid and f.name.endswith(f"-{mid}.csv")
    # the contents are what the hub's file would hold: the same checks
    from app.core import hubcheck
    assert not hubcheck.failures(hubcheck.check_frame(
        hubcheck.read_text_frame(f), None, None))
    page = client.get(f"/runs/{w.name}").text
    card = page.split('id="run-exports"')[1].split("</div>\n</div>")[0]
    assert mid in card and f.name in card
    assert f"{len(LOCS)} of 53 locations" in card
    # and the page names the files as the run did
    named = page.partition('id="run-mod-name"')
    assert bool(named[1]) is bool(knobs)
    assert not knobs or "&lt;hub id&gt;-modified, exports &lt;model&gt;_mod" \
        in page
    # the report, the maps and the charts draw it as this run's file
    from app.core import report_grid, written
    fans = report_grid.submitted_fans(w)
    assert set(fans) == set(report_grid.MODELS) and fans["pf"]
    # the page is drawn again when the export changes
    later = f.stat().st_mtime + 500
    os.utime(f, (later, later))
    assert written.files_mtime(w) == later
    # and an export folder of no member of this run is not the filter's
    other = w / "export" / "FluBNF-Other"
    other.mkdir()
    (other / f.name).write_bytes(f.read_bytes().replace(b"0", b"9"))
    os.utime(other / f.name, (later + 500,) * 2)
    assert report_grid.submitted_fans(w) == fans
    shutil.rmtree(other)
    assert client.get("/output/download", params={"path": str(f)}
                      ).content == f.read_bytes()
    # it is no file of the week's
    assert f.name not in client.get("/output?tab=hub").text


def test_only_a_run_that_applied_the_step_may_use_the_members_name():
    from app.core import submit
    assert submit.file_member("pf", {"oracle": "flusurv@12345678"}) == "pf"
    for did in ("none", "none (asked)"):
        assert submit.file_member("pf", {"oracle": did}) == submit.PLAIN
    for o in ({}, {"oracle": None}, {"oracle": runs_mod.ORACLE_FAILED}):
        assert submit.file_member("pf", o) == ""
    assert submit.file_member("analogue", {"oracle": "none"}) == "analogue"
    for suffix in ("", "-modified"):
        assert submit.file_id(submit.PLAIN, suffix) not in {
            submit.hub_model_id("pf"), submit.hub_model_id("pf") + suffix}


def test_a_groundhog_only_run_still_errors(clean, monkeypatch):
    monkeypatch.setattr(an_engine, "run", _no_donors)
    row, out, w = _run(engine="analogue")
    assert row["status"] == "error" and "analogue_error" not in out


def test_a_stop_in_the_groundhog_still_stops_the_run(clean, monkeypatch):
    def stopped(spec, stop=None, **kw):
        (runs_mod.APP_STATE / "workroots" / Ledger().rows(1)[0]["run_id"]
         / "STOP").write_text("")
        stop()
    monkeypatch.setattr(an_engine, "run", stopped)
    row, out, w = _run()
    assert row["status"] == "stopped"
    assert "analogue_error" not in out and "submissions" not in out


# ------------------------------------------------------------ the two-strain member

def test_the_two_strain_member_is_contained_too(clean, monkeypatch, tmp_path):
    def only_2s(spec, w):
        if Path(w).name == "pf2s":
            raise RuntimeError("netgen failed for the two-strain model")
        return []
    monkeypatch.setattr(pf_engine, "prepare", only_2s)
    monkeypatch.setattr(pf_engine, "engine_current", lambda: True)
    monkeypatch.setenv("FLUBNF_ENGINE", "private")
    row, out, w = _run(members=3)
    assert row["status"] == "partial" and "error" not in out
    assert out["pf2s_error"] == ("prepare: netgen failed for the two-strain "
                                 "model")
    assert set(out["submissions"]) == {SIHRS, GH}
    assert {k for k in out["pf_failures"] if k.startswith("pf2s:")} == {
        f"pf2s:{loc}" for loc in LOCS}
    assert "pf2s" not in json.loads((w / "results.json").read_text())["models"]
    assert "<code>pf2s_error</code>" in _page(row)


def test_the_two_strain_member_names_a_cell_collect_could_not_read(
        clean, console, monkeypatch):  # noqa: F811
    _srv, raw = console
    why = "FAIL: no forecast output (test)"

    def read(w):
        if Path(w).name == "pf2s":
            pf_engine._record_collect_failure(Path(w), "Utah_r0", why)
            return {"Ohio": raw["Ohio"]}
        return {loc: dict(s) for loc, s in raw.items()}
    monkeypatch.setattr(pf_engine, "collect", read)
    monkeypatch.setattr(pf_engine, "engine_current", lambda: True)
    monkeypatch.setenv("FLUBNF_ENGINE", "private")
    row, out, w = _run(members=3)
    assert row["status"] == "partial" and "pf2s_error" not in out
    assert out["pf2s_failures"] == {"Utah_r0": why}
    assert out["pf_failures"] == {"pf2s:Utah_r0": why}
    assert set(out["submissions"]) == {SIHRS, GH}


def test_a_stop_in_the_two_strain_member_still_stops_the_run(clean,
                                                             monkeypatch):
    def fits(w):
        if Path(w).name == "pf2s":
            raise pf_engine.RunStopped("stopped by user")
        return {"Ohio_r0": "ok", "Utah_r0": "ok"}
    monkeypatch.setattr(pf_engine, "execute", fits)
    monkeypatch.setattr(pf_engine, "engine_current", lambda: True)
    monkeypatch.setenv("FLUBNF_ENGINE", "private")
    row, out, w = _run(members=3)
    assert row["status"] == "stopped"
    assert "pf2s_error" not in out and "submissions" not in out


# ------------------------------------------------------------ the archive

def test_a_run_that_lost_a_member_keeps_the_archive_that_has_it(
        clean, monkeypatch):
    """An earlier incomplete run archived both files; a later run whose
    Groundhog failed wrote one, so the archive keeps the earlier run. A
    run that lost a member still archives where nothing is held."""
    monkeypatch.setattr(ui_pipeline, "_archive_run", _REAL_ARCHIVE)
    arch = runs_mod.APP_STATE / "archive" / ASOF
    assert not arch.exists()
    gh = an_engine.run
    monkeypatch.setattr(an_engine, "run", _no_donors)
    row, out, w = _run()
    assert out["archived"] == str(arch)
    assert ar.members_of(arch) == {SIHRS}
    monkeypatch.setattr(an_engine, "run", gh)
    monkeypatch.setattr(pf_engine, "execute",
                        lambda w: {"Ohio_r0": "FAIL: rc=1", "Utah_r0": "ok"})
    # the failed fit leaves Ohio out of the Oracle SIHRS file, so the run
    # is incomplete (its file does not hold every location it asked for)
    whole = pf_engine.collect
    monkeypatch.setattr(pf_engine, "collect", lambda w: {
        loc: s for loc, s in whole(w).items() if loc != "Ohio"})
    first, out, w = _run()
    assert not ar.read_record(arch)["complete"]
    assert first["status"] == "partial" and out["archived"] == str(arch)
    assert ar.members_of(arch) == {SIHRS, GH}
    monkeypatch.setattr(an_engine, "run", _no_donors)
    row, out, w = _run()
    assert out["archived"] == (
        f"kept: this run wrote no file for {GH}, so the archive kept the "
        f"earlier run, which did {first['run_id']}")
    assert ar.members_of(arch) == {SIHRS, GH}
    assert ar.read_record(arch)["run_id"] == first["run_id"]


def test_the_fewer_members_rule(tmp_path):
    two, one = {SIHRS, GH}, {SIHRS}
    held = {"run_id": "r1", "complete": False, "members": two}
    assert ar.held_reason(held, False, members=one) == (
        f"this run wrote no file for {GH}, so the archive kept the earlier "
        "run, which did r1")
    assert ar.held_reason(held, False, members=two) == ""
    assert ar.held_reason(held, True, members=one) == ""     # a complete run
    assert ar.held_reason(held, False) == ""                 # not weighed
    assert ar.held_reason({**held, "members": {GH}}, False,
                          members={SIHRS}) == ""             # not fewer
    # Output's week with no folder stands by the same rule
    runs = [{"run_id": "20980101T000000-a", "complete": False,
             "members": two},
            {"run_id": "20980101T000001-b", "complete": False,
             "members": one}]
    assert ar.held_after(runs)["run_id"] == "20980101T000000-a"
    # whatever the names: hub-named files for one model do not replace a
    # -modified pair, complete or not
    mod = {"run_id": "r1", "complete": False, "hub_names": False,
           "members": two}
    assert ar.held_reason(mod, False, hub_names=True, members=one).startswith(
        f"this run wrote no file for {GH}")
    assert ar.held_reason({**mod, "complete": True}, False, hub_names=True,
                          members=one).startswith("this run is not complete")
    assert ar.held_reason(mod, False, hub_names=True, members=two) == ""
    # completeness before the names (decision D12): an incomplete
    # hub-named pair does not replace a complete -modified one
    assert ar.held_reason({**mod, "complete": True}, False, hub_names=True,
                          members=two).startswith("this run is not complete")
    # between kinds the older preferences hold: the week's real-time run
    # replaces a backtest, a whole-set run a part-set one
    assert ar.held_reason({**held, "realtime": False}, False, True, True,
                          members=one) == ""
    assert ar.held_reason({**held, "full": False}, False, True, True,
                          members=one) == ""
    assert ar.held_reason({**held, "realtime": False}, False, True, False,
                          members=one).startswith("this run wrote no file")
    # a -modified file counts for its model
    for name in (SIHRS, GH + "-modified"):
        d = tmp_path / "submission" / name
        d.mkdir(parents=True)
        (d / "x.csv").write_text("")
    assert ar.members_of(tmp_path) == two
    assert ar.members_of(tmp_path / "none") == set()


def test_outputs_week_with_no_folder_stands_by_the_run_with_both_files(
        clean, monkeypatch):
    """Archived weeks: with no archive folder for the date, the later run
    that lost a model does not stand for the week over the earlier one
    that wrote both files (output._week_runs, held_after)."""
    from app.ui.routes import output
    monkeypatch.setattr(pf_engine, "execute",
                        lambda w: {"Ohio_r0": "FAIL: rc=1", "Utah_r0": "ok"})
    first, out, w1 = _run()
    monkeypatch.setattr(an_engine, "run", _no_donors)
    later, out, w2 = _run()
    for w in (w1, w2):                  # weeks with a weekly report
        (w / "report.html").write_text("")
    monkeypatch.setattr(ar, "realtime_of", lambda spec: True)
    ui_shared._invalidate_scans()
    assert output._week_runs()[ASOF][0] == w1


# ------------------------------------------------------------ the workers

@pytest.fixture
def starting(tmp_path, monkeypatch):
    """The console inside a route's claim window ("starting")."""
    before = dict(ui_state._status)
    monkeypatch.setattr(runs_mod, "APP_STATE", tmp_path)
    ui_state._status.update({"running": "starting", "workroot": None,
                             "run_label": "2098-01-03 · queued",
                             "started_utc": 1.0, "expected_total": 3,
                             "dataset_id": "x"})
    ui_state._status.setdefault("log", [])
    yield
    ui_state._status.clear()
    ui_state._status.update(before)
    ui_shared._invalidate_scans()


def _boom(*a, **k):
    raise RuntimeError("the ledger could not be opened")


class _Guard:
    ended = 0

    def terminate(self):
        _Guard.ended += 1


def _released():
    s = ui_state._status
    return (s["running"] is None and s["started_utc"] is None
            and s["run_label"] == "")


@pytest.mark.parametrize("where", ["ledger", "settings"])
def test_a_forecast_whose_setup_fails_releases_the_console(starting, monkeypatch,
                                                           where):
    _Guard.ended = 0
    monkeypatch.setattr(ui_pipeline, "_sleep_guard", lambda: _Guard())
    monkeypatch.setattr(ui_pipeline, "Ledger" if where == "ledger"
                        else "starting_settings", _boom)
    ui_pipeline._run_all(RunSpec(engine="analogue", forecast_date="2098-01-03",
                                 locations=["Ohio"]))
    assert _released()
    assert ui_state._status["log"][-1] == (
        "run setup failed: the ledger could not be opened")
    # the guard taken before the raise is let go
    assert _Guard.ended == (0 if where == "ledger" else 1)
    assert not (runs_mod.APP_STATE / "workroots").exists()


@pytest.mark.parametrize("where", ["ledger", "settings"])
def test_an_own_data_run_whose_setup_fails_releases_the_console(
        starting, monkeypatch, where):
    from app.ui import datasets_ui
    _Guard.ended = 0
    ui_state._status.pop("flash", None)
    monkeypatch.setattr(ui_pipeline, "_sleep_guard", lambda: _Guard())
    monkeypatch.setattr(runs_mod, "Ledger" if where == "ledger"
                        else "spec_settings", _boom)
    datasets_ui.run_worker(RunSpec(
        engine="all", forecast_date="2098-01-03", locations=["g1"],
        extra={"dataset": {"id": "x", "name": "x"}}))
    assert _released() and ui_state._status["dataset_id"] is None
    # the log line, then the flash (which _flash also logs)
    assert ui_state._status["log"][-2] == (
        "run setup failed: the ledger could not be opened")
    assert ui_state._status["flash"] == (
        "Could not start the run on x: the ledger could not be opened")
    assert _Guard.ended == (0 if where == "ledger" else 1)


# ------------------------------------------------------------ collect and its records

def test_collect_records_a_cell_that_left_no_forecast(tmp_path):
    good = _traj_cell(tmp_path, "Ohio_r0", "Ohio", _GOOD_TRAJ)
    none = _traj_cell(tmp_path, "Utah_r0", "Utah", None)
    (tmp_path / "cells.json").write_text(json.dumps([good, none]))
    out = pf_engine.collect(tmp_path)
    assert set(out) == {"Ohio"}
    st = json.loads((tmp_path / "pf_status.json").read_text())
    assert set(st) == {"Utah_r0"}
    assert st["Utah_r0"].startswith("FAIL: no forecast output")
    assert st["Utah_r0"].endswith("the cell is excluded from assembly")
    assert pf_engine.collect_failures(tmp_path) == st


def test_collect_failures_reads_only_what_is_not_ok(tmp_path):
    assert pf_engine.collect_failures(tmp_path) == {}
    (tmp_path / "pf_status.json").write_text("[1]")
    assert pf_engine.collect_failures(tmp_path) == {}
    (tmp_path / "pf_status.json").write_text(
        json.dumps({"a_r0": "ok", "b_r0": "FAIL: x"}))
    assert pf_engine.collect_failures(tmp_path) == {"b_r0": "FAIL: x"}


def test_record_stage_failure_marks_what_did_not_already_fail(tmp_path):
    (tmp_path / "cells.json").write_text(json.dumps(
        [{"key": "Ohio_r0"}, {"key": "Utah_r0"}]))
    (tmp_path / pf_engine.PREPARE_FAILURES_NAME).write_text(
        json.dumps({"Texas": "FAIL: prepare: no week"}))
    (tmp_path / "pf_status.json").write_text(
        json.dumps({"Ohio_r0": "FAIL: its own reason"}))
    got = pf_engine.record_stage_failure(tmp_path, "execute",
                                         RuntimeError("budget"), ["Iowa"])
    # a location no cell or prepare failure names is named too
    want = {"Texas": "FAIL: prepare: no week",
            "Ohio_r0": "FAIL: its own reason",
            "Utah_r0": "FAIL: execute: budget",
            "Iowa": "FAIL: execute: budget"}
    assert got == want
    assert json.loads((tmp_path / "pf_status.json").read_text()) == want


def test_record_stage_failure_with_no_cells_names_each_location(tmp_path):
    got = pf_engine.record_stage_failure(tmp_path, "prepare", "no perl",
                                         ["New York", "Ohio"])
    assert got == {"New_York": "FAIL: prepare: no perl",
                   "Ohio": "FAIL: prepare: no perl"}
    assert pf_engine.record_stage_failure(tmp_path / "gone", "prepare",
                                          "x", ["Ohio"]) == {
        "Ohio": "FAIL: prepare: x"}            # never fatal


def test_record_stage_failure_with_cells_json_unreadable(tmp_path):
    """The filter's samples are lost for every cell: the cells the status
    records as ok are marked, and a location it does not name is named."""
    (tmp_path / "cells.json").write_text("[{")
    (tmp_path / "pf_status.json").write_text(json.dumps(
        {"Ohio_r0": "ok", "Ohio_r1": "FAIL: rc=1"}))
    got = pf_engine.record_stage_failure(tmp_path, "collect", KeyError(),
                                         ["Ohio", "Utah"])
    assert got == {"Ohio_r0": "FAIL: collect: KeyError",
                   "Ohio_r1": "FAIL: rc=1",
                   "Utah": "FAIL: collect: KeyError"}


# ------------------------------------------------------------ oracle_applied

@pytest.mark.parametrize("value,applied", [
    (None, False), ("", False), (False, False),
    ("none", False), ("none (the plain filter, a research run)", False),
    ("failed", False),
    ("admissions-fbase@01234567+flusurv@06eff6a7", True),
    ("stub", True), ("x@1", True), ("applied", True),
    ("applied (backfill from stored samples, no refit)", True)])
def test_oracle_applied_reads_every_recorded_value(value, applied):
    assert runs_mod.oracle_applied(value) is applied


def test_the_member_name_reads_the_step_by_oracle_applied():
    assert runs_mod.pf_member_name({"oracle": "stub"}) == PF_LABEL_ORACLE
    assert runs_mod.pf_member_name({"oracle": "none"}) == PF_LABEL_FILTER
    assert runs_mod.pf_member_name({"oracle": "failed",
                                    "oracle_wanted": True}) == PF_LABEL_FILTER


@pytest.mark.parametrize("value,carries", [
    ("applied", True), ("none (the plain filter, a research run)", False),
    ("failed", False)])
def test_a_season_tree_reads_its_settings_value_as_before(tmp_path, monkeypatch,
                                                          value, carries):
    from app.core import retro, site_build
    monkeypatch.setattr(retro, "read_meta",
                        lambda root: {"settings": {"oracle": value}})
    # a week whose provenance says applied: only the settings value can
    # make the tree the filter alone
    wk = tmp_path / "weeks" / "2098-01-03"
    wk.mkdir(parents=True)
    (wk / "oracle.json").write_text(json.dumps({"applied": True}))
    assert site_build.tree_carries_oracle(tmp_path) is carries


@pytest.mark.parametrize("value,label", [
    ("admissions-fbase@01234567", PF_LABEL_ORACLE), ("failed", PF_LABEL_FILTER),
    ("none (the plain filter, a research run)", PF_LABEL_FILTER)])
def test_the_home_outlook_names_a_runs_member_by_oracle_applied(
        monkeypatch, value, label):
    """A run shown as it is; what was sent is only ever the member's."""
    from app.core import site_build, usmap
    card = {"39": {"name": "Ohio", "probs": {"stable": 1.0}}}
    monkeypatch.setattr(site_build, "_newest_run_source", lambda: (
        "r1", {}, {"oracle": value, "forecast_date": ASOF}))
    monkeypatch.setattr(site_build, "_run_files", lambda *a, **k: ({}, False))
    monkeypatch.setattr(site_build, "_cards_from_files",
                        lambda *a: {"pf": card})
    monkeypatch.setattr(site_build, "_fans_from_files", lambda *a: {})
    monkeypatch.setattr(usmap, "state_swap_payload", lambda c: dict(c))
    out = site_build.build_outlook({})
    assert out["source"]["pf_label"] == label

"""Plan step 6 (08-N2): on own data, a raise in the particle filter's
prepare, execute or collect costs the filter's file only.

A dataset forecast of both models (custom_run.run) records the raise
(outcome "pf_error"; every group or cell, with the step's reason, in
pf_failures) and still writes the Groundhog's export; the run closes
"partial". A dataset replay (custom_retro.run) records it per week
(pf_errors[asof], pf_failures[asof]) and keeps the Groundhog's forecast
for that week and every later week. What stays as it was: a run of the
filter alone, or one in which the Groundhog forecasts no group, ends in
the filter's own raise; a 'broken' engine is refused; Stop stops.

The filter is faked at prepare/execute/collect (no engine in CI); the
Groundhog runs for real on the small fixtures.
"""
from __future__ import annotations

import gzip
import json
import subprocess
from pathlib import Path

import pytest

import app.core.runs as runs_mod
from app.core import custom_retro as CX
from app.core import custom_run as CR
from app.core import datasets as D
from app.core.engines import analogue as AN
from app.core.engines import pf as PF
from app.ui import datasets_ui as DU
from app.ui import pipeline as ui_pipeline
from app.ui import shared as ui_shared

from test_custom_run import _fake_pf, spec_for                  # noqa: E402
from test_dataset_engines import grouped_bytes                  # noqa: E402
from test_datasets_ui import TEMPLATE, client, isolated, stored  # noqa: E402,F401

FD = "2023-12-02"
ALL_FAILED = ("prepare failed for all 3 location(s) (first: FAIL: prepare: "
              "no admissions reported)")
GH = CR.EXPORT_IDS["analogue"]
FILTER = CR.EXPORT_IDS["pf"]


def _raise(exc):
    def f(*_a, **_k):
        raise exc
    return f


def _wave():
    return D.ingest(grouped_bytes(), "wave", kind="count")


# a group whose dataset stem (pf.dataset_tag: "Ni_os_<digest>") differs
# from the hub's (spaces only: "Niños"), so a test can tell them apart
NINOS = "Niños"


def _ninos():
    return D.ingest(grouped_bytes(groups=(NINOS, "Adult", "Overall")),
                    "ninos", kind="count")


def _tags(ds):
    return {PF.dataset_tag(g) for g in ds.groups}


def _break(monkeypatch, stage, exc):
    """The fake filter, with one step raising `exc`."""
    monkeypatch.setattr(PF, stage, _raise(exc))


NO_BNG = "BNG2.pl not here (test)"


class _NoBng:
    """pf's subprocess with run() raising, as BNG2.pl failing to start in
    every group would; the rest is the real module."""
    def __getattr__(self, k):
        return getattr(subprocess, k)

    @staticmethod
    def run(*_a, **_k):
        raise OSError(NO_BNG)


def _real_prepare_fails_everywhere(monkeypatch):
    """The real prepare, past its preflight, with every group's network
    generation failing: it writes each group's reason and raises."""
    for f in ("perl_available", "engine_available", "engine_current"):
        monkeypatch.setattr(PF, f, lambda: True)
    monkeypatch.setattr(PF, "subprocess", _NoBng())

    def nothing_after(*_a, **_k):
        raise AssertionError("the filter went on past a failed prepare")
    monkeypatch.setattr(PF, "execute", nothing_after)
    monkeypatch.setattr(PF, "collect", nothing_after)


# ------------------------------------------------------- a dataset forecast

def test_an_all_failed_prepare_leaves_the_groundhog_export(tmp_path,
                                                           monkeypatch):
    ds = _wave()
    _fake_pf(monkeypatch, ds.groups)
    _break(monkeypatch, "prepare", RuntimeError(ALL_FAILED))
    outcome, fails = CR.run(spec_for(ds, engine="all"), ds, tmp_path,
                            pf_state="ready")
    # the Groundhog's file, the filter's withheld
    assert list(outcome["exports"]) == [GH]
    assert Path(outcome["exports"][GH]).is_file()
    assert not (tmp_path / "export" / FILTER).exists()
    # the step and its reason, and every group named with it
    assert outcome["pf_error"] == f"prepare: {ALL_FAILED}"
    assert set(fails) == _tags(ds)
    assert all(v == f"FAIL: prepare: {ALL_FAILED}"[:200] for v in fails.values())
    assert outcome["pf_failures"] == fails
    # kept as evidence in the workroot, as a hub run keeps it
    st = json.loads((tmp_path / "pf_status.json").read_text())
    assert set(st) == _tags(ds)
    # a failure is not an abstention
    assert "pf" not in outcome["abstained"]
    # the run record is written, scored for the Groundhog
    res = json.loads((tmp_path / "results.json").read_text())
    assert res["models"]["analogue"]
    assert not res["models"].get("pf")
    assert "analogue" in outcome.get("custom_scores", {})


@pytest.mark.parametrize("stage", ["prepare", "execute", "collect"])
def test_a_raise_in_each_filter_step_is_contained(tmp_path, monkeypatch,
                                                  stage):
    ds = _wave()
    _fake_pf(monkeypatch, ds.groups)
    if stage == "collect":
        # execute's status file, as the real one leaves it
        def execute(w):
            st = {f"{PF.dataset_tag(g)}_r0": "ok" for g in ds.groups}
            (Path(w) / "pf_status.json").write_text(json.dumps(st))
            return st
        monkeypatch.setattr(PF, "execute", execute)
    _break(monkeypatch, stage, RuntimeError(f"{stage} went wrong"))
    outcome, fails = CR.run(spec_for(ds, engine="all"), ds, tmp_path,
                            pf_state="ready")
    assert list(outcome["exports"]) == [GH]
    assert outcome["pf_error"] == f"{stage}: {stage} went wrong"
    assert fails and all(v == f"FAIL: {stage}: {stage} went wrong"
                         for v in fails.values())
    if stage == "collect":
        # execute ran: its cells are each named (and counted as fits)
        assert set(fails) == {f"{t}_r0" for t in _tags(ds)}
        assert outcome["pf_cells"] == len(ds.groups)
    else:
        assert set(fails) == _tags(ds)
        assert "pf_cells" not in outcome


def test_a_raise_with_no_message_is_recorded_under_its_type(tmp_path,
                                                            monkeypatch):
    ds = _wave()
    _fake_pf(monkeypatch, ds.groups)
    _break(monkeypatch, "execute", AssertionError())
    outcome, fails = CR.run(spec_for(ds, engine="all"), ds, tmp_path,
                            pf_state="ready")
    assert outcome["pf_error"] == "execute: AssertionError"
    assert set(fails.values()) == {"FAIL: execute: AssertionError"}


def test_a_long_reason_is_cut_as_the_hub_run_cuts_it(tmp_path, monkeypatch):
    """pf_error keeps 300 characters, each group's reason 200, as on a hub
    run (pipeline.py, record_stage_failure)."""
    ds = _wave()
    _fake_pf(monkeypatch, ds.groups)
    long = "x" * 400
    _break(monkeypatch, "prepare", RuntimeError(long))
    outcome, fails = CR.run(spec_for(ds, engine="all"), ds, tmp_path,
                            pf_state="ready")
    assert outcome["pf_error"] == f"prepare: {long}"[:300]
    assert len(outcome["pf_error"]) == 300
    assert set(fails.values()) == {f"FAIL: prepare: {long}"[:200]}


def test_the_real_prepare_failing_everywhere_leaves_the_groundhog_export(
        tmp_path, monkeypatch):
    """The real prepare's all-failed raise (no group's network generated):
    each group keeps its own reason, under the stem prepare gave it, and
    no other group name is added; the Groundhog's file is written."""
    ds = _ninos()
    _real_prepare_fails_everywhere(monkeypatch)
    outcome, fails = CR.run(spec_for(ds, engine="all"), ds, tmp_path,
                            pf_state="ready")
    assert list(outcome["exports"]) == [GH]
    assert Path(outcome["exports"][GH]).is_file()
    assert outcome["pf_error"] == (
        f"prepare: prepare failed for all 3 location(s) "
        f"(first: FAIL: prepare: {NO_BNG})")
    assert fails == {t: f"FAIL: prepare: {NO_BNG}" for t in _tags(ds)}
    assert PF.dataset_tag(NINOS) in fails and NINOS not in fails
    assert outcome["pf_failures"] == fails


def test_a_failed_prepare_names_a_group_by_the_datasets_stem(tmp_path,
                                                             monkeypatch):
    """A prepare that raised before it named any group: each group is
    named as prepare would name it (pf.dataset_tag), not by the hub's
    stem."""
    ds = _ninos()
    _fake_pf(monkeypatch, ds.groups)
    _break(monkeypatch, "prepare", RuntimeError("no"))
    _outcome, fails = CR.run(spec_for(ds, engine="all"), ds, tmp_path,
                             pf_state="ready")
    assert set(fails) == _tags(ds)
    assert PF.dataset_tag(NINOS) in fails and NINOS not in fails


def test_a_groundhog_raise_after_a_filter_failure_names_both(tmp_path,
                                                             monkeypatch):
    """Both models failed: the run ends in an error that keeps the
    filter's step and reason (the run record holds only the error), then
    the other model's."""
    ds = _wave()
    _fake_pf(monkeypatch, ds.groups)
    _break(monkeypatch, "prepare", RuntimeError(ALL_FAILED))
    gh = ValueError("donor window too short")
    monkeypatch.setattr(AN, "run", _raise(gh))
    with pytest.raises(RuntimeError) as e:
        CR.run(spec_for(ds, engine="all"), ds, tmp_path, pf_state="ready")
    assert str(e.value) == (f"prepare: {ALL_FAILED}; then the other model "
                            f"failed: donor window too short")
    assert e.value.__cause__ is gh
    assert not (tmp_path / "results.json").exists()


def test_a_long_filter_reason_leaves_room_for_the_other_models(tmp_path,
                                                               monkeypatch):
    """The worker keeps 300 characters of the error: the filter's part is
    cut at 150, so the other model's reason survives the cut."""
    ds = _wave()
    _fake_pf(monkeypatch, ds.groups)
    _break(monkeypatch, "prepare", RuntimeError("x" * 400))
    monkeypatch.setattr(AN, "run",
                        _raise(ValueError("donor window too short")))
    with pytest.raises(RuntimeError) as e:
        CR.run(spec_for(ds, engine="all"), ds, tmp_path, pf_state="ready")
    kept = str(e.value)[:300]
    assert kept.startswith("prepare: xxx")
    assert kept.endswith("; then the other model failed: "
                         "donor window too short")


def test_a_groundhog_raise_with_a_healthy_filter_is_its_own(tmp_path,
                                                            monkeypatch):
    ds = _wave()
    _fake_pf(monkeypatch, ds.groups)
    gh = ValueError("donor window too short")
    monkeypatch.setattr(AN, "run", _raise(gh))
    with pytest.raises(ValueError) as e:
        CR.run(spec_for(ds, engine="all"), ds, tmp_path, pf_state="ready")
    assert e.value is gh


def test_the_filter_alone_still_ends_in_its_raise(tmp_path, monkeypatch):
    ds = _wave()
    _fake_pf(monkeypatch, ds.groups)
    boom = ValueError("seed_denominator must be one of ...")
    _break(monkeypatch, "prepare", boom)
    with pytest.raises(ValueError) as e:
        CR.run(spec_for(ds, engine="pf"), ds, tmp_path, pf_state="ready")
    assert e.value is boom
    assert not (tmp_path / "results.json").exists()
    assert not (tmp_path / "export").exists()


def test_no_forecast_from_the_other_model_ends_in_the_filters_raise(
        tmp_path, monkeypatch):
    """The filter failed and the Groundhog forecasts no group: no file can
    be written, so the run ends in the filter's own raise, as before."""
    ds = _wave()
    _fake_pf(monkeypatch, ds.groups)
    boom = RuntimeError(ALL_FAILED)
    _break(monkeypatch, "prepare", boom)
    monkeypatch.setattr(AN, "run", lambda spec, **k: {})
    with pytest.raises(RuntimeError) as e:
        CR.run(spec_for(ds, engine="all"), ds, tmp_path, pf_state="ready")
    assert e.value is boom
    assert not (tmp_path / "results.json").exists()


def test_a_broken_engine_is_still_refused(tmp_path, monkeypatch):
    ds = _wave()
    _fake_pf(monkeypatch, ds.groups)
    ran = []
    monkeypatch.setattr(AN, "run", lambda spec, **k: ran.append(1) or {})
    with pytest.raises(RuntimeError) as e:
        CR.run(spec_for(ds, engine="all"), ds, tmp_path, pf_state="broken")
    assert str(e.value) == PF.engine_missing_message()
    assert not ran and not (tmp_path / "results.json").exists()


@pytest.mark.parametrize("exc", [PF.RunStopped("stopped by user"),
                                 CR.Stopped("stopped by user")])
def test_stop_still_stops_a_forecast(tmp_path, monkeypatch, exc):
    ds = _wave()
    _fake_pf(monkeypatch, ds.groups)
    _break(monkeypatch, "execute", exc)
    with pytest.raises(type(exc)):
        CR.run(spec_for(ds, engine="all"), ds, tmp_path, pf_state="ready")
    assert not (tmp_path / "results.json").exists()


def test_a_healthy_run_records_no_filter_error(tmp_path, monkeypatch):
    ds = _wave()
    _fake_pf(monkeypatch, ds.groups)
    outcome, fails = CR.run(spec_for(ds, engine="all"), ds, tmp_path,
                            pf_state="ready")
    assert set(outcome["exports"]) == {GH, FILTER}
    assert not fails and "pf_error" not in outcome
    assert not (tmp_path / "pf_status.json").exists()


def test_group_names_are_recorded_by_the_datasets_stem(tmp_path):
    """A group that prepare never reached is named by the stem prepare
    gives a dataset's groups (pf.dataset_tag), not the hub's."""
    name = "US (national)"
    got = PF.record_stage_failure(tmp_path, "prepare", RuntimeError("no"),
                                  [name], tag_of=PF.dataset_tag)
    assert got == {PF.dataset_tag(name): "FAIL: prepare: no"}
    assert PF.dataset_tag(name) != PF._hub_tag(name)
    # the hub's stem stays the default
    hub = PF.record_stage_failure(tmp_path / "h", "prepare",
                                  RuntimeError("no"), ["New York"])
    assert hub == {"New_York": "FAIL: prepare: no"}


@pytest.mark.parametrize("order", [["Adult rural", "Adult", "Overall"],
                                   ["Adult", "Adult rural", "Overall"]])
def test_a_group_whose_name_begins_another_is_named_too(tmp_path, order):
    """"Adult_rural" is not one of Adult's cells (Adult_r<rep>): each
    group is named, in either order."""
    got = PF.record_stage_failure(tmp_path, "prepare", RuntimeError("no"),
                                  order, tag_of=PF.dataset_tag)
    assert set(got) == {"Adult_rural", "Adult", "Overall"}


@pytest.mark.parametrize("order", [["Adult r1", "Adult"],
                                   ["Adult", "Adult r1"]])
def test_a_group_whose_stem_reads_like_a_cell_is_named_too(tmp_path, order):
    """"Adult_r1" is a group's own stem here, not Adult's cell: both
    groups are named, in either order."""
    got = PF.record_stage_failure(tmp_path, "prepare", RuntimeError("no"),
                                  order, tag_of=PF.dataset_tag)
    assert set(got) == {"Adult_r1", "Adult"}


def test_a_cell_of_a_longer_group_is_not_the_shorter_groups(tmp_path):
    """"Adult_r2d2_r0" is a cell of the group "Adult r2d2", not one of
    Adult's: Adult, with no cell, is named."""
    (tmp_path / "cells.json").write_text(json.dumps(
        [{"key": "Adult_r2d2_r0"}]))
    got = PF.record_stage_failure(tmp_path, "execute", RuntimeError("no"),
                                  ["Adult", "Adult r2d2"],
                                  tag_of=PF.dataset_tag)
    assert set(got) == {"Adult", "Adult_r2d2_r0"}


def test_a_group_with_cells_is_not_named_again(tmp_path):
    (tmp_path / "cells.json").write_text(json.dumps(
        [{"key": "Adult_r0"}, {"key": "Adult_r1"}]))
    got = PF.record_stage_failure(tmp_path, "execute", RuntimeError("no"),
                                  ["Adult", "Adult rural"],
                                  tag_of=PF.dataset_tag)
    assert set(got) == {"Adult_r0", "Adult_r1", "Adult_rural"}


@pytest.mark.parametrize("other", ["Adult rural", "Adult r1"])
def test_a_forecast_names_every_group_when_one_name_begins_another(
        tmp_path, monkeypatch, other):
    ds = D.ingest(grouped_bytes(groups=(other, "Adult", "Overall")),
                  "prefix", kind="count")
    _fake_pf(monkeypatch, ds.groups)
    _break(monkeypatch, "prepare", RuntimeError("no"))
    spec = spec_for(ds, engine="all")
    spec.locations = [other, "Adult", "Overall"]
    _outcome, fails = CR.run(spec, ds, tmp_path, pf_state="ready")
    assert set(fails) == {PF.dataset_tag(other), "Adult", "Overall"}


# ------------------------------------------------------- the console's pages

def test_the_worker_closes_partial_and_the_pages_say_why(monkeypatch):
    ds = stored(TEMPLATE.read_bytes(), "Template")
    assert ds.pf_eligible
    monkeypatch.setattr(ui_pipeline, "_pf_engine_state", lambda: "ready")
    _fake_pf(monkeypatch, ds.groups)
    _break(monkeypatch, "prepare", RuntimeError(ALL_FAILED))
    client.post("/run/dataset", data={"dataset": ds.id,
                                      "forecast_date": "2024-03-02",
                                      "locations": "all", "engine": "all"})
    (row,) = runs_mod.Ledger().rows(5)
    assert row["status"] == "partial"
    o = json.loads(row["outcome"])
    assert o["pf_error"] == f"prepare: {ALL_FAILED}"
    assert list(o["exports"]) == [GH]
    # the Storage ledger's chips: the failures and the lost file
    chips = ui_shared._outcome_chips(row["outcome"])
    assert "a model failed; its file not written" in chips
    assert f"{len(ds.groups)} failures" in chips
    # the run page: the step and reason, each group, the results row
    run = " ".join(client.get(f"/runs/{row['run_id']}").text.split())
    assert "Step that failed" in run
    assert f"<code>pf_error</code> <span>prepare: {ALL_FAILED}</span>" in run
    for t in _tags(ds):
        assert f"<code>{t}</code>" in run
    assert "none: the filter failed" in run


def test_the_worker_keeps_the_filters_reason_when_both_models_fail(
        monkeypatch):
    ds = stored(TEMPLATE.read_bytes(), "Template")
    monkeypatch.setattr(ui_pipeline, "_pf_engine_state", lambda: "ready")
    _fake_pf(monkeypatch, ds.groups)
    _break(monkeypatch, "prepare", RuntimeError(ALL_FAILED))
    monkeypatch.setattr(AN, "run", _raise(ValueError("donor window too short")))
    client.post("/run/dataset", data={"dataset": ds.id,
                                      "forecast_date": "2024-03-02",
                                      "locations": "all", "engine": "all"})
    (row,) = runs_mod.Ledger().rows(5)
    assert row["status"] == "error"
    err = json.loads(row["outcome"])["error"]
    assert f"prepare: {ALL_FAILED}" in err
    assert "then the other model failed: donor window too short" in err


def test_the_workers_record_keeps_both_reasons_when_the_filters_is_long(
        monkeypatch):
    ds = stored(TEMPLATE.read_bytes(), "Template")
    monkeypatch.setattr(ui_pipeline, "_pf_engine_state", lambda: "ready")
    _fake_pf(monkeypatch, ds.groups)
    _break(monkeypatch, "prepare", RuntimeError("x" * 400))
    other = "the donor window is too short for the newest week " * 2
    monkeypatch.setattr(AN, "run", _raise(ValueError(other.strip())))
    client.post("/run/dataset", data={"dataset": ds.id,
                                      "forecast_date": "2024-03-02",
                                      "locations": "all", "engine": "all"})
    (row,) = runs_mod.Ledger().rows(5)
    err = json.loads(row["outcome"])["error"]
    assert err.startswith("prepare: xxx")
    assert err.endswith(f"; then the other model failed: {other.strip()}")


def test_the_hub_chip_still_needs_a_withheld_file():
    """The lost-file chip on a hub run still reads submission_withheld; an
    outcome of neither kind gets no chip."""
    assert "a model failed" not in ui_shared._outcome_chips(
        {"pf_error": "prepare: x"})
    assert "a model failed" in ui_shared._outcome_chips(
        {"pf_error": "prepare: x", "submission_withheld": "x"})


def test_the_results_row_for_a_filter_that_fitted_before_it_failed():
    html = runs_mod.dataset_results_html(
        {"pf_cells": 3, "pf_failures": {"a_r0": "FAIL: collect: x",
                                        "b_r0": "FAIL: collect: x",
                                        "c_r0": "FAIL: collect: x"},
         "pf_error": "collect: x"}, {})
    assert "3 fits" in html and "3 failures" in html
    assert "none: the filter failed" not in html


# ---------------------------------------------------------- a dataset replay

def _replay(ds, weeks, **kw):
    out = CX.replay_dir(ds, CX.new_stamp(ds))
    return out, CX.run(ds, weeks, ds.groups, out_dir=out, **kw)


def _fail_in(monkeypatch, stage, week, exc):
    """The fake filter's `stage` raises `exc` in `week` only, or in each
    of a list of weeks (prepare notes the week it prepares, for execute
    and collect)."""
    real_prepare, real_step = PF.prepare, getattr(PF, stage)
    bad = {week} if isinstance(week, str) else set(week)
    now = {}

    def prepare(spec, w):
        now["week"] = spec.forecast_date
        if stage == "prepare" and spec.forecast_date in bad:
            raise exc
        return real_prepare(spec, w)

    def step(w):
        if now.get("week") in bad:
            raise exc
        return real_step(w)
    monkeypatch.setattr(PF, "prepare", prepare)
    if stage != "prepare":
        monkeypatch.setattr(PF, stage, step)


WEEKS = ["2023-11-25", "2023-12-02", "2023-12-09"]


@pytest.mark.parametrize("stage", ["prepare", "execute", "collect"])
def test_a_replay_keeps_the_weeks_after_a_filter_raise(monkeypatch, stage):
    ds = _wave()
    _fake_pf(monkeypatch, ds.groups)
    bad = WEEKS[1]
    _fail_in(monkeypatch, stage, bad, RuntimeError(ALL_FAILED))
    out, meta = _replay(ds, WEEKS, engine="all", pf_state="ready")
    assert meta["status"] == "done" and meta["weeks_completed"] == 3
    assert "error" not in meta
    assert meta["pf_errors"] == {bad: f"{stage}: {ALL_FAILED}"}
    assert set(meta["pf_failures"]) == {bad}
    assert set(meta["pf_failures"][bad]) == _tags(ds)
    # the Groundhog every week, the filter every week but the failed one
    with gzip.open(out / "forecasts.json.gz", "rt") as f:
        fc = json.load(f)["forecasts"]
    assert all(fc[w]["analogue"] for w in WEEKS)
    assert fc[WEEKS[0]]["pf"] and fc[WEEKS[2]]["pf"]
    assert "pf" not in fc[bad]
    # a failed week is not counted as abstaining
    assert bad not in (meta["abstained"].get("pf") or {})
    # stored as returned, and the workroots cleaned
    assert CX.read_meta(out)["pf_errors"] == meta["pf_errors"]
    assert not (out / "work").exists()


def test_a_failed_weeks_workroot_is_removed_before_the_next_week(
        monkeypatch):
    """Each week's workroot is gone when the next week starts, the failed
    week's too (the replay's own cleanup at its end does not count)."""
    ds = _wave()
    _fake_pf(monkeypatch, ds.groups)
    made, fake_prepare = [], PF.prepare

    def prepare(spec, w):
        # the workroot, as the real prepare makes it
        Path(w).mkdir(parents=True, exist_ok=True)
        (Path(w) / "cells.json").write_text("[]")
        made.append(Path(w))
        return fake_prepare(spec, w)
    monkeypatch.setattr(PF, "prepare", prepare)
    _fail_in(monkeypatch, "execute", WEEKS[1], RuntimeError("no"))
    seen, gone = [], []

    def on_wr(wr):
        if seen:
            gone.append(not seen[-1].exists())
        seen.append(wr)
    out = CX.replay_dir(ds, CX.new_stamp(ds))
    meta = CX.run(ds, WEEKS, ds.groups, out_dir=out, engine="all",
                  pf_state="ready", on_workroot=on_wr)
    assert meta["status"] == "done" and len(seen) == 3
    assert made == seen and meta["pf_errors"].keys() == {WEEKS[1]}
    assert gone == [True, True]


def test_a_replay_through_the_console_keeps_the_later_weeks(monkeypatch):
    """The card's form and the replay worker, as the console runs them."""
    ds = stored(TEMPLATE.read_bytes(), "Template")
    monkeypatch.setattr(ui_pipeline, "_pf_engine_state", lambda: "ready")
    weeks = CX.weeks_between(ds, "2024-02-17", "2024-03-02")
    _fake_pf(monkeypatch, ds.groups)
    _fail_in(monkeypatch, "prepare", weeks[1], RuntimeError(ALL_FAILED))
    r = client.post("/retro/dataset/run",
                    data={"dataset": ds.id, "first": weeks[0],
                          "last": weeks[-1], "engine": "all"},
                    follow_redirects=False)
    assert r.status_code == 303
    ((_stamp, meta),) = CX.list_replays(D.get(ds.id))
    assert meta["status"] == "done" and meta["weeks_completed"] == 3
    assert meta["pf_errors"] == {weeks[1]: f"prepare: {ALL_FAILED}"}
    assert set(meta["pf_failures"]) == {weeks[1]}


def test_a_replay_with_no_forecast_and_a_filter_raise_ends_in_error(
        monkeypatch):
    ds = _wave()
    _fake_pf(monkeypatch, ds.groups)
    _break(monkeypatch, "prepare", RuntimeError(ALL_FAILED))
    monkeypatch.setattr(AN, "run", lambda spec, **k: {})
    out, meta = _replay(ds, WEEKS[:2], engine="all", pf_state="ready")
    assert meta["status"] == "error" and meta["weeks_completed"] == 2
    assert meta["error"] == (
        f"The plain SIHRS particle filter failed in 2 of 2 weeks and no "
        f"model forecast any week (first, {WEEKS[0]}: prepare: "
        f"{ALL_FAILED}).")
    assert CX.read_meta(out)["status"] == "error"
    for name in ("forecasts.json.gz", "cells.csv.gz", "coverage.csv.gz"):
        assert (out / name).is_file()


def test_a_one_week_replay_with_no_forecast_says_week(monkeypatch):
    ds = _wave()
    _fake_pf(monkeypatch, ds.groups)
    _break(monkeypatch, "prepare", RuntimeError("no"))
    monkeypatch.setattr(AN, "run", lambda spec, **k: {})
    _out, meta = _replay(ds, WEEKS[:1], engine="all", pf_state="ready")
    assert meta["error"] == (
        f"The plain SIHRS particle filter failed in 1 of 1 week and no "
        f"model forecast any week (first, {WEEKS[0]}: prepare: no).")


def test_a_replay_names_a_failed_weeks_groups_by_the_datasets_stem(
        monkeypatch):
    ds = _ninos()
    _fake_pf(monkeypatch, ds.groups)
    _fail_in(monkeypatch, "prepare", WEEKS[0], RuntimeError("no"))
    _out, meta = _replay(ds, WEEKS[:2], engine="all", pf_state="ready")
    got = meta["pf_failures"][WEEKS[0]]
    assert set(got) == _tags(ds)
    assert PF.dataset_tag(NINOS) in got and NINOS not in got


def test_a_replay_with_the_real_prepare_failing_keeps_its_reasons(
        monkeypatch):
    ds = _ninos()
    _real_prepare_fails_everywhere(monkeypatch)
    _out, meta = _replay(ds, WEEKS[:2], engine="all", pf_state="ready")
    assert meta["status"] == "done" and meta["weeks_completed"] == 2
    for w in WEEKS[:2]:
        assert meta["pf_failures"][w] == {
            t: f"FAIL: prepare: {NO_BNG}" for t in _tags(ds)}
        assert meta["pf_errors"][w].startswith(
            "prepare: prepare failed for all 3 location(s)")


def test_a_replay_with_no_forecast_and_no_failure_still_reads_so(
        monkeypatch):
    ds = _wave()
    _fake_pf(monkeypatch, ds.groups)
    monkeypatch.setattr(PF, "collect", lambda w: {})
    monkeypatch.setattr(AN, "run", lambda spec, **k: {})
    _out, meta = _replay(ds, WEEKS[:1], engine="all", pf_state="ready")
    assert meta["status"] == "no forecast" and "error" not in meta


@pytest.mark.parametrize("stage", ["prepare", "execute", "collect"])
def test_stop_still_stops_a_replay(monkeypatch, stage):
    ds = _wave()
    _fake_pf(monkeypatch, ds.groups)
    exc = (CX.Stopped("stopped by user") if stage == "prepare"
           else PF.RunStopped("stopped by user"))
    _fail_in(monkeypatch, stage, WEEKS[1], exc)
    _out, meta = _replay(ds, WEEKS, engine="all", pf_state="ready")
    assert meta["status"] == "stopped" and meta["weeks_completed"] == 1
    assert "pf_errors" not in meta


def test_a_broken_engine_still_refuses_a_replay(monkeypatch):
    ds = _wave()
    out = CX.replay_dir(ds, CX.new_stamp(ds))
    with pytest.raises(RuntimeError) as e:
        CX.run(ds, WEEKS, ds.groups, out_dir=out, engine="all",
               pf_state="broken")
    assert str(e.value) == PF.engine_missing_message()


def test_the_replay_page_names_the_weeks_the_filter_failed(monkeypatch):
    ds = stored(TEMPLATE.read_bytes(), "Template")
    weeks = CX.weeks_between(ds, "2024-02-17", "2024-03-02")
    assert len(weeks) == 3
    _fake_pf(monkeypatch, ds.groups)
    _fail_in(monkeypatch, "prepare", weeks[1], RuntimeError(ALL_FAILED))
    out, meta = _replay(ds, weeks, engine="all", pf_state="ready")
    assert meta["status"] == "done"
    page = " ".join(client.get(f"/retro/dataset/{ds.id}/{out.name}")
                    .text.split())
    name = DU.MEMBER_NAMES["pf"]
    assert f"{name} failed in 1 week" in page
    assert f"<td>{weeks[1]}</td><td>prepare: {ALL_FAILED}</td>" in page
    # never shown as abstaining that week
    assert f"{name} abstained" not in page


def test_the_retrospective_card_says_the_filter_failed(monkeypatch):
    """The replay's row on the Retrospective card says the weeks the
    filter failed, as the replay page does, beside its "done"."""
    ds = stored(TEMPLATE.read_bytes(), "Template")
    weeks = CX.weeks_between(ds, "2024-02-17", "2024-03-02")
    _fake_pf(monkeypatch, ds.groups)
    _fail_in(monkeypatch, "execute", weeks[:2], RuntimeError(ALL_FAILED))
    out, meta = _replay(ds, weeks, engine="all", pf_state="ready")
    assert meta["status"] == "done" and len(meta["pf_errors"]) == 2
    name = DU.MEMBER_NAMES["pf"]
    page = " ".join(client.get(f"/retro/dataset/{ds.id}/{out.name}")
                    .text.split())
    assert f"{name} failed in 2 weeks" in page
    card = " ".join(client.get(f"/retro?dataset={ds.id}").text.split())
    rows = card.split('id="dataset-replay"')[1].split(
        'class="card dsr-replays"')[1]
    assert rows.count(f"{name} failed in 2 weeks") == 1
    said = rows.split(f'<span class="uk-badge-t">{name} failed in 2 weeks')[0]
    assert said[said.rindex('<span class="uk-badge '):].startswith(
        '<span class="uk-badge uk-badge--error"')


def test_the_retrospective_card_says_nothing_for_a_healthy_replay(
        monkeypatch):
    ds = stored(TEMPLATE.read_bytes(), "Template")
    weeks = CX.weeks_between(ds, "2024-02-24", "2024-03-02")
    _fake_pf(monkeypatch, ds.groups)
    _replay(ds, weeks, engine="all", pf_state="ready")
    card = client.get(f"/retro?dataset={ds.id}").text
    assert "failed in" not in card.split('id="dataset-replay"')[1]

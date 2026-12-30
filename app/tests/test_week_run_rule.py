"""One rule for "the week's run" (app/core/archive_record.py, decision D12:
the most complete run stands, the hub names break ties, and a rerun on a
few states never replaces a run on all 53), read the same way by the
archive step (app/ui/pipeline._archive_run) and the Output page.

  * held_reason, held_after and choose against an order written out here,
    for every pair and every ordering of three runs over (wrote a file,
    real-time, whole set, complete, hub names): the answer never depends
    on the order the runs ran in (the backtest-order hole of What's-next
    Now 2 is closed), and Output's pick in one model's folder is the
    archive's;
  * a "Leave out" rerun covers the whole hub set (scope_of), so it
    replaces the earlier whole-set run on Output and in the archive (R1,
    05-F2);
  * a rerun of a few failed locations never replaces the whole-set run,
    complete or not, in either order (R2);
  * each file is judged by its own record (11-L1): a failed fit elsewhere
    does not mark a file incomplete; the mechanistic file is incomplete
    when it lacks a location the run asked for (an abstention excepted);
  * a location written without one of the horizons 0..3 is recorded
    (submission_partial), shown in the file's coverage and counts against
    the file (05-M3, R8);
  * a one-model run is never the date's forecast, on Output as in the
    archive (11-X2);
  * the run's ledger row closes before the archive is written, with
    archived "pending", and then takes the archive's answer (L04-19).
"""
import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import app.core.runs as runs_mod                               # noqa: E402
from app.core import archive_record as AR                      # noqa: E402
from app.core import coverage                                  # noqa: E402
from app.core import submit as SB                              # noqa: E402
from app.core.runs import Ledger, RunSpec                      # noqa: E402
from app.ui import pipeline as P                               # noqa: E402
from app.ui import shared as ui_shared                         # noqa: E402
from app.ui import state as ui_state                           # noqa: E402
from app.ui.routes import output as O                          # noqa: E402

from test_oracle_step import ASOF, hubfiles                    # noqa: E402,F401
from test_optional_outputs import _default_run, pipeline_env   # noqa: E402,F401

#: pipeline_env stubs _archive_run; the tests that need it put it back
REAL_ARCHIVE = P._archive_run
OR, GH = "NAU_PyBNF-OracleSIHRS", "NAU_PyBNF-GroundHogCGR"
DATE = "2098-01-03"


# ------------------------------------------------------------ the order

#: every kind of run the rule weighs: wrote a file (hub_names None: none;
#: True: under the hub names; False: under the -modified ones), real-time,
#: on the whole hub set, complete
KINDS = [{"hub_names": n, "realtime": rt, "full": f, "complete": c}
         for n in (True, False, None) for rt in (True, False)
         for f in (True, False) for c in (True, False)]


def _rank(c) -> tuple:
    """The rule's order, written out: the first item that differs
    decides, a later run replaces the held one when it is not behind."""
    return (c["hub_names"] is not None, c["realtime"], c["full"],
            c["complete"], c["hub_names"] is True)


def _runs(kinds) -> list:
    """The kinds as runs in the order given (run ids sort that way)."""
    return [{"run_id": f"20980103T1{i:05d}-x", **k}
            for i, k in enumerate(kinds)]


def _expected(runs):
    """The newest of the runs no other run is ahead of."""
    best = max(_rank(r) for r in runs)
    return [r for r in runs if _rank(r) == best][-1]


def test_every_pair_follows_the_order():
    for held, new in itertools.product(KINDS, repeat=2):
        why = AR.held_reason(dict(held, run_id="h"), new["complete"],
                             new["full"], new["realtime"], new["hub_names"])
        assert (why == "") == (_rank(new) >= _rank(held)), (held, new, why)
        if why:
            assert why.endswith(" h")              # names the held run


def test_the_order_the_runs_ran_in_does_not_change_the_answer():
    """Every ordering of three kinds (repeats included): held_after picks
    the newest run no other is ahead of, so a backtest held first never
    stands over the week's real-time run (What's-next Now 2)."""
    for kinds in itertools.product(KINDS, repeat=3):
        runs = _runs(kinds)
        assert AR.held_after(runs) is _expected(runs), kinds


def test_outputs_pick_in_a_folder_is_the_archives():
    """In one model's folder every run wrote that file under one name:
    choose and held_after agree on every ordering."""
    for names in (True, False):
        folder = [k for k in KINDS if k["hub_names"] is names]
        for kinds in itertools.product(folder, repeat=3):
            runs = _runs(kinds)
            assert AR.choose(runs) is AR.held_after(runs), kinds


def test_more_models_files_come_before_the_names():
    """Between two runs as complete, the one with more models' files
    stays whatever the names; when neither's models include the other's,
    the names decide."""
    one = {"run_id": "r1", "complete": False, "hub_names": True,
           "members": {OR}}
    assert AR.held_reason(one, False, hub_names=False,
                          members={OR, GH}) == ""
    two = dict(one, members={OR, GH})
    assert AR.held_reason(two, False, hub_names=True,
                          members={OR}).startswith(
        f"this run wrote no file for {GH}")
    assert AR.held_reason(one, False, hub_names=False,
                          members={GH}).startswith(
        "this run's files do not carry the hub names")


def test_the_backtest_order_hole_is_closed():
    """A complete backtest archived first, then the week's incomplete
    real-time run: the archive takes the real-time run, as Output does."""
    vint = {"run_id": "20980103T100000-v", "complete": True,
            "realtime": False}
    rt = {"run_id": "20980103T110000-r", "complete": False,
          "realtime": True}
    assert AR.held_reason(vint, False, True, True) == ""
    assert AR.held_after([vint, rt]) is rt is AR.choose([vint, rt])
    assert AR.held_after([rt, vint]) is rt


# ------------------------------------------------------------ real runs

@pytest.fixture()
def root(tmp_path, monkeypatch):
    before = dict(ui_state._status)
    monkeypatch.setattr(runs_mod, "APP_STATE", tmp_path)
    ui_state._status["running"] = None
    ui_shared._invalidate_scans()
    yield tmp_path
    ui_state._status.clear()
    ui_state._status.update(before)
    ui_shared._invalidate_scans()


def _hub():
    """The hub's 53 location names, and name -> code."""
    from flubnf.settings import load_locations
    t = load_locations()
    n2f = dict(zip(t.location_name, t.location.astype(str).str.zfill(2)))
    return list(n2f), n2f


def _run(root, locations, files, status="ok", outcome=None, extra=None,
         engine="all") -> Path:
    """A closed ledger row and its workroot: `files` maps a model folder
    to the location names its CSV holds."""
    import time
    time.sleep(1.05)                     # run ids sort by their start second
    _names, n2f = _hub()
    spec = RunSpec(engine=engine, forecast_date=DATE,
                   locations=list(locations), extra=dict(extra or {}))
    led = Ledger()
    rid = led.open_run(spec, Path("pending"), {})
    w = root / "workroots" / rid
    ref = O._reference_date(DATE)
    for m, locs in files.items():
        d = w / "submission" / m
        d.mkdir(parents=True)
        (d / f"{ref}-{m}.csv").write_text(
            "location\n" + "".join(f"{n2f[n]}\n" for n in locs))
    w.mkdir(parents=True, exist_ok=True)
    (w / "results.json").write_text(json.dumps(
        {"forecast_date": DATE, "spec": spec.to_json()}))
    (w / "report.html").write_text("")
    o = {"oracle": "flusurv@12345678", **(outcome or {})}
    led.set_workroot(rid, w)
    led.close_run(rid, status, o)
    ui_shared._invalidate_scans()
    return w


def _shown(date=DATE) -> dict:
    """Output's file per model folder for the date: run id, complete."""
    (d,) = [x for x in O.forecast_dates()[0] if x["asof"] == date]
    return {e["dir"]: (e["run_id"], e["complete"])
            for e in d["files"] + d["modified"]}


def _archive(w, **k) -> str:
    """The archive step for a workroot, its flags read as the pipeline
    reads them from the run's own record."""
    row = Ledger().row(w.name)
    spec = row["spec"]
    o = json.loads(row["outcome"])
    return REAL_ARCHIVE(w, DATE, complete=AR.run_complete(
        o, spec, w, status=row["status"]), full=AR.scope_of(spec),
        realtime=AR.realtime_of(spec), **k)


def test_a_leave_out_rerun_replaces_the_whole_set_run(root):
    """R1: Ohio left out on the Forecast tab removes it from the run's
    locations; the rerun still covers the whole set, so it is the date's
    run on Output and in the archive."""
    names, _ = _hub()
    whole = _run(root, names, {OR: names, GH: names})
    kept = [n for n in names if n != "Ohio"]
    choice = {"data_choices": {"week": DATE, "states": {
        "Ohio": {"issue": "zero", "choice": "omit"}}}}
    rerun = _run(root, kept, {OR: kept, GH: kept},
                 outcome={"left_out": {"Ohio": "left out on the Forecast "
                                                "tab"}}, extra=choice)
    spec = Ledger().row(rerun.name)["spec"]
    assert AR.scope_of(spec) is True
    assert AR.scope_of(RunSpec(engine="all", forecast_date=DATE,
                               locations=kept, extra=choice)) is True
    assert AR.scope_of(RunSpec(engine="all", forecast_date=DATE,
                               locations=kept)) is False
    assert _shown() == {OR: (rerun.name, True), GH: (rerun.name, True)}
    assert _archive(whole) == str(root / "archive" / DATE)
    assert _archive(rerun) == str(root / "archive" / DATE)
    rec = AR.read_record(root / "archive" / DATE)
    assert rec["run_id"] == rerun.name and rec["full"] and rec["complete"]


@pytest.mark.parametrize("rerun_first", [False, True])
def test_a_few_states_rerun_never_replaces_the_whole_set_run(
        root, rerun_first):
    """R2: the whole-set run lost Texas in a failed fit (incomplete); a
    rerun of Texas and two others is complete. The whole-set run is the
    date's run on Output and in the archive, whichever ran first."""
    names, _ = _hub()
    few = ["Texas", "Ohio", "Utah"]
    lost = [n for n in names if n != "Texas"]

    def whole_run():
        return _run(root, names, {OR: lost, GH: names}, status="partial",
                    outcome={"pf_failures": {"Texas_r0": "FAIL: rc=1"}})

    def few_run():
        return _run(root, few, {OR: few, GH: few})
    if rerun_first:
        rerun, whole = few_run(), whole_run()
    else:
        whole, rerun = whole_run(), few_run()
    # the Groundhog's file is whole: the failed fit is not its own
    assert _shown() == {OR: (whole.name, False), GH: (whole.name, True)}
    first, second = (rerun, whole) if rerun_first else (whole, rerun)
    _archive(first)
    out = _archive(second)
    if not rerun_first:
        assert out.startswith("kept: this run covers part of the 53")
    assert AR.read_record(root / "archive" / DATE)["run_id"] == whole.name
    # with both workroots gone, the archive's files are still judged one
    # by one from the run's record (the archive record says the run was
    # incomplete)
    import shutil
    for w in (whole, rerun):
        shutil.rmtree(w)
    ui_shared._invalidate_scans()
    assert AR.read_record(root / "archive" / DATE)["complete"] is False
    assert _shown() == {OR: (whole.name, False), GH: (whole.name, True)}


def test_each_file_is_judged_by_its_own_record(root):
    """11-L1: a failed replicate whose location is still in the file
    leaves both files complete; a location missing from the mechanistic
    file marks that file alone incomplete, an abstention included."""
    locs = ["Ohio", "Utah", "US"]
    a = _run(root, locs, {OR: locs, GH: locs}, status="partial",
             outcome={"pf_failures": {"Ohio_r1": "FAIL: rc=1"}})
    row = Ledger().row(a.name)
    for m in (OR, GH):
        p = next((a / "submission" / m).glob("*.csv"))
        assert O._file_complete(row, m, p, row["spec"]) is True
    assert AR.run_complete(json.loads(row["outcome"]), row["spec"], a,
                           status="partial") is True
    b = _run(root, locs, {OR: ["Utah", "US"], GH: locs}, status="partial",
             outcome={"pf_failures": {"Ohio_r0": "FAIL: rc=1"}})
    assert _shown() == {OR: (a.name, True), GH: (b.name, True)}
    row = Ledger().row(b.name)
    o = json.loads(row["outcome"])
    assert AR.run_complete(o, row["spec"], b, status="partial") is False
    # the plan counts every location asked for: an abstention is a hole
    o["pf_anchor_notes"] = {"Ohio": "abstained: newest week unreported"}
    assert AR.run_complete(o, row["spec"], b, status="partial") is False
    # the national series asked for under another of its spellings
    p = next((a / "submission" / OR).glob("*.csv"))
    for us in ("United States", "USA", "us"):
        spec = RunSpec(engine="all", forecast_date=DATE,
                       locations=["Ohio", "Utah", us]).to_json()
        assert AR.file_complete({}, OR, spec, p) is True, us
    spec = RunSpec(engine="all", forecast_date=DATE,
                   locations=["Ohio", "Utah", "US", "Iowa"]).to_json()
    assert AR.file_complete({}, OR, spec, p) is False
    # a -modified file is judged by its own name's record
    assert not AR.file_complete(
        {"submission_dropped": {OR + "-modified": {"Ohio": "x"}}},
        OR + "-modified", row["spec"])
    assert AR.file_complete(
        {"submission_dropped": {OR + "-modified": {"Ohio": "x"}}}, OR,
        row["spec"])
    # a run that died, or is still running, is not complete; nor one
    # that did not apply the Oracle step, or withheld a file
    good = {"oracle": "flusurv@1"}
    assert AR.run_complete(good, row["spec"], a, status="ok")
    assert not AR.run_complete(good, row["spec"], a, status="error")
    assert not AR.run_complete(good, row["spec"], a, status="running")
    assert not AR.run_complete({"oracle": "none"}, row["spec"], a)
    assert not AR.run_complete(dict(good, submission_withheld="x"),
                               row["spec"], a)


def test_a_rewritten_file_is_read_again(tmp_path):
    """file_locations reads each version of a file once: a file written
    again (a new modification time, or a new size) is read again; a
    missing one reads as None."""
    import os
    AR._file_locations.cache_clear()
    p = tmp_path / "f.csv"
    p.write_text("location\n39\n")
    assert AR.file_locations(p) == {"Ohio"}
    assert AR.file_locations(p) == {"Ohio"}
    assert AR._file_locations.cache_info().hits == 1      # read once
    # the same size, a later modification time
    st = p.stat()
    p.write_text("location\n49\n")
    os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000))
    assert AR.file_locations(p) == {"Utah"}
    # a new size with the modification time put back
    p.write_text("location\n39\n49\n")
    os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
    assert AR.file_locations(p) == {"Ohio", "Utah"}
    assert AR.file_locations(tmp_path / "none.csv") is None


def test_a_location_without_every_horizon_is_recorded(tmp_path):
    """05-M3, R8: the hub schema lets a horizon be missing, so the file
    is written; the writer names the location, the coverage shows it and
    the file is not complete."""
    rng = np.random.default_rng(3)
    asof = ASOF                                  # a Saturday
    samples = {str(h): rng.gamma(5.0, 20.0, 400) for h in range(4)}
    rows = (SB.quantile_rows(samples, "39", asof)
            + SB.quantile_rows(samples, "49", asof, horizons=(0, 1, 2)))
    partial: dict = {}
    p = SB.write_submission(rows, "analogue", asof, tmp_path,
                            partial=partial)
    assert p.is_file()
    assert partial == {"49": "no forecast for horizon 3"}
    import pandas as pd
    df = pd.read_csv(p, dtype={"location": str})
    assert SB.missing_horizons(df) == partial
    assert SB.missing_horizons(df[df.horizon.isin([0, 1])]) == {
        "39": "no forecast for horizons 2, 3",
        "49": "no forecast for horizons 2, 3"}
    o = {"submission_partial": {GH: {"Utah": partial["49"]}}}
    cov = coverage.file_coverage(o, "analogue", GH, ["Ohio", "Utah"],
                                 {"Ohio", "Utah"})
    assert cov["partial"] == [("Utah", "no forecast for horizon 3")]
    assert cov["missing"] == [] and cov["n"] == 2
    assert not AR.file_complete(o, GH, "")
    assert AR.file_complete(o, OR, "")


def test_a_one_model_rerun_is_not_the_dates_forecast(root):
    """11-X2: the archive skips a one-model run, and Output shows the
    whole run's files over it; its run page says which run Output shows."""
    names, _ = _hub()
    whole = _run(root, names, {OR: names, GH: names})
    one = _run(root, names, {GH: names}, engine="analogue")
    assert AR.one_model(Ledger().row(one.name)["spec"])
    assert not AR.one_model(Ledger().row(whole.name)["spec"])
    assert _shown() == {OR: (whole.name, True), GH: (whole.name, True)}
    sup = O.run_supersession(one.name)
    assert sup["shown"] == [] and sup["by"] == whole.name
    assert sup["one_model"] and not O.run_supersession(whole.name)[
        "one_model"]
    from fastapi.testclient import TestClient
    from app.ui import server as srv
    import html
    page = html.unescape(" ".join(
        TestClient(srv.app).get(f"/runs/{one.name}").text.split()))
    assert "A run of one model alone is not the week's run" in page


def test_a_one_model_run_names_the_run_output_shows_or_none(root):
    """11-X2: a one-model run's page names the run Output shows for its
    date when that run's files carry the -modified names, says Output
    shows an archived run's files when the archive folder has no record
    to name its run, and says Output shows no files when the one-model
    run is the date's only run."""
    from fastapi.testclient import TestClient
    from app.ui import server as srv
    import html

    def page(rid):
        return html.unescape(" ".join(
            TestClient(srv.app).get(f"/runs/{rid}").text.split()))
    names, _ = _hub()
    lone = _run(root, names, {GH: names}, engine="analogue")
    sup = O.run_supersession(lone.name)
    assert sup["one_model"] and sup["shown"] == [] and sup["by"] == ""
    assert sup["on_output"] is False
    assert ("A run of one model alone is not the week's run, so Output "
            "shows no files for its date.") in page(lone.name)
    # an archive folder from before records: Output shows its files
    old = root / "archive" / DATE / "submission" / GH
    old.mkdir(parents=True)
    (old / "f.csv").write_text("location\n39\n")
    ui_shared._invalidate_scans()
    sup = O.run_supersession(lone.name)
    assert sup["by"] == "" and sup["on_output"] is True
    assert ("A run of one model alone is not the week's run: Output shows "
            "an archived run's files for its date.") in page(lone.name)
    import shutil
    shutil.rmtree(root / "archive")
    ui_shared._invalidate_scans()
    mod = _run(root, names, {OR + "-modified": names,
                             GH + "-modified": names})
    assert _shown() == {OR + "-modified": (mod.name, True),
                        GH + "-modified": (mod.name, True)}
    sup = O.run_supersession(lone.name)
    assert sup["one_model"] and sup["by"] == mod.name
    assert (f"Output shows run {O._run_when(mod.name)}."
            in page(lone.name))


def test_an_archive_reads_its_runs_scope_from_the_run(root):
    """An archive's scope is read from its run's spec (scope_of), not
    from a record written before Forecast-tab omissions counted as
    covered; the record's word stands only when the folder has no spec.
    Output's archive candidates read it the same way."""
    names, _ = _hub()
    kept = [n for n in names if n != "Ohio"]
    choice = {"data_choices": {"week": DATE, "states": {
        "Ohio": {"issue": "zero", "choice": "omit"}}}}
    rerun = _run(root, kept, {OR: kept, GH: kept}, extra=choice)
    assert _archive(rerun) == str(root / "archive" / DATE)
    arch = root / "archive" / DATE
    rec = json.loads((arch / AR.RECORD).read_text())
    (arch / AR.RECORD).write_text(json.dumps(dict(rec, full=False)))
    assert AR.full_of(arch) is True and AR.held_of(arch)["full"] is True
    # its workroot gone, Output reads the archive's files
    import shutil
    shutil.rmtree(rerun)
    ui_shared._invalidate_scans()
    cands, _own = O._hub_candidates(root, Ledger())
    assert {c["full"] for c in cands if c["asof"] == DATE} == {True}
    # a few-state run left by an older record as whole: its spec decides
    few = _run(root, ["Ohio"], {OR: ["Ohio"], GH: ["Ohio"]})
    assert AR.full_of(few) is False
    res = json.loads((arch / "results.json").read_text())
    (arch / "results.json").write_text(json.dumps(
        {k: v for k, v in res.items() if k != "spec"}))
    assert AR.full_of(arch) is False            # the record's word
    (arch / AR.RECORD).write_text(json.dumps(rec))
    assert AR.full_of(arch) is True


def test_clear_never_removes_the_live_runs_closed_row(root):
    """The pipeline closes the live run's row before it archives the run
    and records the archive's answer on it afterwards: Clear keeps that
    row while the run is live, whatever its status."""
    from app.ui.routes import storage as ui_storage
    names, _ = _hub()
    w = _run(root, names, {OR: names, GH: names})
    ui_state._status["running"] = f"all:{w.name}"
    assert w.name not in ui_storage._clearable_run_ids(Ledger())
    ui_state._status["running"] = None
    assert w.name in ui_storage._clearable_run_ids(Ledger())


def test_the_row_closes_before_the_archive_is_written(
        pipeline_env, monkeypatch):  # noqa: F811
    """L04-19: when the archive step runs, the run's row is closed with
    archived "pending"; the step's answer then replaces it. A step that
    raises leaves the run ok, with the error recorded."""
    seen = {}

    def archive(workroot, date, **k):
        row = Ledger().row(Path(workroot).name)
        seen.update(status=row["status"],
                    archived=json.loads(row["outcome"]).get("archived"))
        return "kept: (test)"
    monkeypatch.setattr(P, "_archive_run", archive)
    _spec, out = _default_run(pipeline_env["names"])
    assert seen == {"status": "ok", "archived": "pending"}
    assert out["archived"] == "kept: (test)"

    def broken(workroot, date, **k):
        raise OSError("disk full")
    monkeypatch.setattr(P, "_archive_run", broken)
    import time
    time.sleep(1.1)
    _spec, out = _default_run(pipeline_env["names"])
    row = next(iter(Ledger().rows(1)))
    assert row["status"] == "ok"
    assert out["archive_error"] == "disk full"
    assert out["archived"] == "not archived: see archive_error"


def test_the_pipeline_records_a_location_without_every_horizon(
        pipeline_env, monkeypatch):  # noqa: F811
    """Through _run_all: the filter's forecast for Ohio lacks horizon 3;
    the file is written with it, the run records it and is not complete,
    and the Groundhog's file stays complete."""
    import app.core.engines.pf as pf_engine
    whole = pf_engine.collect

    def short(w):
        got = whole(w)
        got["Ohio"] = {h: v for h, v in got["Ohio"].items() if h != "3"}
        return got
    monkeypatch.setattr(pf_engine, "collect", short)
    seen = {}

    def archive(workroot, date, **k):
        seen.update(k)
        return "kept: (test)"
    monkeypatch.setattr(P, "_archive_run", archive)
    _spec, out = _default_run(pipeline_env["names"])
    assert out["submission_partial"] == {
        OR: {"Ohio": "no forecast for horizon 3"}}
    assert not out.get("submission_dropped")
    assert seen.get("complete") is False
    row = next(iter(Ledger().rows(1)))
    w = Path(out["submissions"][GH]).parents[2]
    assert O._file_complete(row, GH, out["submissions"][GH], row["spec"])
    assert not O._file_complete(row, OR, out["submissions"][OR],
                                row["spec"])
    assert w.name == row["run_id"]


def test_a_record_without_the_oracle_key_is_not_incomplete_for_it(root):
    locs = ["Ohio", "Utah", "US"]
    a = _run(root, locs, {OR: locs, GH: locs})
    spec = Ledger().row(a.name)["spec"]
    assert AR.run_complete({}, spec, a) is True
    assert AR.run_complete({"oracle": "none"}, spec, a) is False
    assert AR.run_complete({"oracle": ""}, spec, a) is False

"""A run records the bytes it read, and a re-run says when they changed.

The run copies the hub's target file and locations table into its workroot
first and records the copies' digests: Update data pressed while a run
starts leaves a record of what the engines read (app/core/data.py
copy_whole, source_record, spec_locations; pipeline.py). A re-run compares
the file it would read with that record (routes/forecast.py _data_moved).
Hub-free: each test builds a tiny hub in tmp_path.
"""
import json
import shutil
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import app.core.data as data                                 # noqa: E402
import app.core.runs as runs_mod                             # noqa: E402
from app.core import oracle as oracle_mod                    # noqa: E402
from app.core import target_file as TF                       # noqa: E402
from app.core.engines import analogue as AE                  # noqa: E402
from app.core.engines import pf as PF                        # noqa: E402
from app.core.runs import Ledger, RunSpec                    # noqa: E402
from flubnf import settings                                  # noqa: E402
from app.ui import pipeline as ui_pipeline                   # noqa: E402
from app.ui import server as srv                             # noqa: E402
from app.ui import shared as ui_shared                       # noqa: E402
from app.ui import state as ui_state                         # noqa: E402
from app.ui.routes import forecast as ui_forecast            # noqa: E402

from test_newest_reported import LOCS, NEW, WEEKS, _hub      # noqa: E402
from test_oracle_step import ASOF, console, hubfiles         # noqa: E402,F401

client = TestClient(srv.app)


@pytest.fixture(autouse=True)
def _isolated(monkeypatch):
    status_before, form_before = dict(ui_state._status), dict(ui_state._last_form)
    ui_state._last_form.clear()
    for k in ("flash", "flash_kind", "flash_detail"):
        ui_state._status.pop(k, None)
    ui_state._status["running"] = None
    monkeypatch.setattr(data.time, "sleep", lambda s: None)
    yield
    for kept, was in ((ui_state._status, status_before),
                      (ui_state._last_form, form_before)):
        kept.clear()
        kept.update(was)
    ui_shared._invalidate_scans()


# --- the copy -------------------------------------------------------------------------

def _pull_after_copy(monkeypatch, path, changes):
    """Update data rewriting `path` just after each copy of it is taken,
    once per entry of `changes` (text -> text)."""
    real, todo = shutil.copyfile, list(changes)

    def copyfile(src, dst, **k):
        out = real(src, dst, **k)
        if Path(src) == Path(path) and todo:
            Path(path).write_text(todo.pop(0)(Path(path).read_text()))
        return out
    monkeypatch.setattr(shutil, "copyfile", copyfile)
    return todo


def test_a_file_rewritten_under_the_copy_is_copied_again(tmp_path, monkeypatch):
    f = tmp_path / "hub.csv"
    f.write_text("a")
    left = _pull_after_copy(monkeypatch, f, [lambda t: t + "b", lambda t: t + "c"])
    got = data.copy_whole(f, tmp_path / "observed")
    assert got == tmp_path / "observed" / "hub.csv" and left == []
    assert got.read_text() == f.read_text() == "abc"


def test_a_file_that_never_holds_still_is_not_read(tmp_path, monkeypatch):
    f = tmp_path / "hub.csv"
    f.write_text("a")
    _pull_after_copy(monkeypatch, f, [lambda t: t + "b"] * 50)
    with pytest.raises(RuntimeError, match="hub.csv kept changing"):
        data.copy_whole(f, tmp_path / "observed")


def _held(monkeypatch, name, times=10**6):
    """`name` cannot be copied: another program holds it, `times` times."""
    real, left = shutil.copyfile, [times]

    def copyfile(src, dst, **k):
        if Path(src).name == name and left[0]:
            left[0] -= 1
            raise PermissionError(13, "Permission denied", str(src))
        return real(src, dst, **k)
    monkeypatch.setattr(shutil, "copyfile", copyfile)


def test_a_file_held_for_a_moment_is_copied_once_free(tmp_path, monkeypatch):
    f = tmp_path / "hub.csv"
    f.write_text("a")
    _held(monkeypatch, "hub.csv", times=4)
    assert data.copy_whole(f, tmp_path / "o").read_text() == "a"
    _held(monkeypatch, "hub.csv")
    with pytest.raises(RuntimeError, match=r"The hub's hub.csv could not be "
                       r"copied \(Permission denied\). Start the run again."):
        data.copy_whole(f, tmp_path / "o")
    # a file that is not there is another matter: the caller's to answer
    for gone in (tmp_path / "none.csv", tmp_path):
        with pytest.raises(FileNotFoundError):
            data.copy_whole(gone, tmp_path / "o")


@pytest.mark.parametrize("name", ["target-hospital-admissions.csv",
                                  "locations.csv"])
def test_a_file_gone_for_a_moment_is_waited_for(live, monkeypatch, name):
    """As git leaves it while a pull replaces it."""
    f = next(p for p in (live, data.LOCATIONS) if p.name == name)
    kept, waits = f.read_bytes(), []

    def back(s):
        if s != 0.3:            # another thread's, waiting for a process
            return
        waits.append(s)
        if len(waits) == 2:
            f.write_bytes(kept)
    monkeypatch.setattr(data.time, "sleep", back)
    real = data.copy_whole

    def gone(path, folder, **k):
        if Path(path) == f:
            f.unlink()
        return real(path, folder, **k)
    monkeypatch.setattr(data, "copy_whole", gone)
    _, row, out = _ran()
    assert row["status"] == "ok", out.get("error")
    assert len(waits) == 2 and "data_source_error" not in out
    assert (_workroot(row) / "observed" / name).read_bytes() == kept
    assert out["data_source"]["locations_sha256"]


def test_the_record_is_the_copys(tmp_path, monkeypatch):
    root = _hub(tmp_path / "hub", monkeypatch)
    live = root / data.LIVE_TARGET
    copy = data.copy_whole(live, tmp_path / "w")
    sha = data.file_sha256(live)
    live.write_text("date,location,value\n2099-01-03,39,1\n")
    rec = data.source_record(live, "live", copy)
    assert rec == {"kind": "live", "path": str(live), "sha256": sha,
                   "newest_week": NEW}


# --- the run --------------------------------------------------------------------------

@pytest.fixture
def live(console, hubfiles, tmp_path, monkeypatch):    # noqa: F811
    """The console of test_oracle_step on a hub with a live target file
    ending at ASOF and a locations table."""
    hub = tmp_path / "hub"
    (hub / "target-data").mkdir(parents=True)
    f = hub / data.LIVE_TARGET
    f.write_bytes(Path(hubfiles["vintage"]).read_bytes())
    monkeypatch.setattr(data, "HUB", hub)
    monkeypatch.setattr(data, "ARCHIVE", tmp_path / "no-archive")
    locs = hub / "auxiliary-data" / "locations.csv"
    locs.parent.mkdir()
    locs.write_bytes(Path(hubfiles["locations"]).read_bytes())
    monkeypatch.setattr(data, "LOCATIONS", locs)
    monkeypatch.setattr(settings, "LOCATIONS", locs)
    return f


def _ran(extra=None):
    spec = RunSpec(engine="all", forecast_date=ASOF,
                   locations=["Ohio", "Utah"],
                   extra={"mode": "realtime", **(extra or {})})
    ui_pipeline._run_all(spec)
    row = Ledger().rows(1)[0]
    return spec, row, json.loads(row["outcome"])


def _workroot(row) -> Path:
    return runs_mod.APP_STATE / "workroots" / row["run_id"]


def test_update_data_as_a_run_starts_leaves_a_record_of_the_copy(
        live, monkeypatch):
    """Pressed between the copy and the hash: the values revised."""
    before = data.file_sha256(live)
    last = live.read_text().splitlines()[-1]
    _pull_after_copy(monkeypatch, live, [
        lambda t: t.replace(last, last.rsplit(",", 1)[0] + ",7.5")])
    _, row, out = _ran()
    assert row["status"] == "ok", out.get("error")
    copy = _workroot(row) / "observed" / live.name
    assert out["data_source"]["sha256"] == data.file_sha256(copy)
    assert out["data_source"]["git_blob"] == data.git_blob(copy)
    assert out["data_source"]["sha256"] == data.file_sha256(live) != before
    assert not data._PINNED


def test_the_record_is_not_the_hubs_later_file(live, monkeypatch):
    """Pressed between the copy and the record: both files rewritten."""
    real, table = data.copy_whole, data.LOCATIONS.read_bytes()
    first = live.read_bytes()

    def then_pull(path, folder, **k):
        got = real(path, folder, **k)
        Path(path).write_text("date,location,value\n2099-01-03,39,1\n"
                              if Path(path) == live else
                              "location,location_name\n")
        return got
    monkeypatch.setattr(data, "copy_whole", then_pull)
    _, row, out = _ran()
    assert row["status"] == "ok", out.get("error")
    folder = _workroot(row) / "observed"
    assert (folder / live.name).read_bytes() == first
    assert (folder / "locations.csv").read_bytes() == table
    got = out["data_source"]
    assert got["sha256"] == data.file_sha256(folder / live.name)
    assert got["newest_week"] == ASOF and got["path"] == str(live)
    assert got["sha256"] != data.file_sha256(live)
    assert got["locations_sha256"] == data.file_sha256(
        folder / "locations.csv")
    # the run's own counts were found, and its files written, by its copy
    # of the table: the hub's names no state now
    assert settings.load_locations().empty
    res = json.loads((_workroot(row) / "results.json").read_text())
    assert "obs_error" not in out and all(res["observed"].values())
    assert out["submissions"]
    for f in out["submissions"].values():
        assert ",39," in Path(f).read_text() and ",49," in Path(f).read_text()


def test_a_confirmation_of_the_earlier_file_does_not_stand(live, monkeypatch):
    sure = {"week": ASOF, "words": "x", "mark": "m",
            "source_sha256": data.file_sha256(live)}
    _, row, out = _ran({TF.KEY: sure})
    assert row["status"] == "ok" and out["data_source"]["confirmed"] == "x"
    live.write_text(live.read_text() + "\n")
    _, row, out = _ran({TF.KEY: sure})
    assert row["status"] == "error" and not out.get("submissions")
    assert out["error"].startswith(
        "The hub's data changed as the run started, after Run anyway was "
        "ticked")


def test_choices_made_on_the_earlier_file_do_not_stand(live):
    dc = {"week": ASOF, "source_sha256": data.file_sha256(live), "states": {}}
    _, row, out = _ran({"data_choices": dc})
    assert row["status"] == "ok", out.get("error")
    live.write_text(live.read_text() + "\n")
    _, row, out = _ran({"data_choices": dc})
    assert row["status"] == "error" and not out.get("submissions")
    assert out["error"] == (
        "The hub's data changed as the run started, after its Data issues "
        "choices were made. Start the run again.")
    # an archived week's re-run carries the choices of the day it was newest
    arch = data.HUB / "arch"
    arch.mkdir()
    f = arch / f"target-hospital-admissions_{ASOF}.csv"
    f.write_text(live.read_text())
    data.ARCHIVE = arch
    live.unlink()
    _, row, out = _ran({"data_choices": dc})
    assert out["data_source"]["kind"] == "vintage"
    assert row["status"] == "ok", out.get("error")


@pytest.mark.parametrize("name", ["target-hospital-admissions.csv",
                                  "locations.csv"])
def test_a_file_that_cannot_be_copied_stops_the_run(live, monkeypatch, name):
    """Never a finished run whose engines read the hub's own file."""
    _held(monkeypatch, name)
    _, row, out = _ran()
    assert row["status"] == "error" and not out.get("submissions")
    assert out["error"] == (f"The hub's {name} could not be copied "
                            "(Permission denied). Start the run again.")
    assert not data._PINNED


def test_a_week_added_as_a_run_starts_stops_it(live, monkeypatch):
    more = "\n".join(r.replace(ASOF, "2098-01-18")
                     for r in live.read_text().splitlines() if ASOF in r)
    _pull_after_copy(monkeypatch, live, [lambda t: t + more + "\n"])
    _, row, out = _ran()
    assert row["status"] == "error" and not out.get("submissions")
    assert out["error"] == (
        "The hub's data changed as the run started: it now ends at "
        f"2098-01-18, not {ASOF}. Start the run again.")


def test_the_locations_table_is_the_runs_copy(live, monkeypatch):
    """Every reader takes the copy, whatever Update data does to the hub's
    table while the filter runs."""
    table = data.LOCATIONS.read_bytes()
    seen = {}
    apply, collect = oracle_mod.apply_week, PF.collect

    def collect_then_pull(w):
        data.LOCATIONS.write_text("location,location_name\n")
        spec = seen["spec"]
        seen["groundhog"] = AE._source(spec)[1]
        return collect(w)
    monkeypatch.setattr(PF, "collect", collect_then_pull)
    monkeypatch.setattr(PF, "prepare",
                        lambda spec, w: seen.update(spec=spec) or [])

    def apply_seen(*a, **k):
        seen["step"] = k["locations_csv"]
        return apply(*a, **k)
    monkeypatch.setattr(oracle_mod, "apply_week", apply_seen)
    _, row, out = _ran()
    assert row["status"] == "ok", out.get("error")
    copy = _workroot(row) / "observed" / "locations.csv"
    assert copy.read_bytes() == table
    assert Path(seen["groundhog"]).resolve() == copy.resolve()
    assert Path(seen["step"]).resolve() == copy.resolve()
    assert out["data_source"]["locations_sha256"] == data.file_sha256(copy)
    # the reported counts of the run's own states were found by it
    assert "obs_error" not in out
    res = json.loads((_workroot(row) / "results.json").read_text())
    assert set(res["observed"]) == {"Ohio", "Utah"} and all(
        res["observed"].values())


def test_the_filter_reads_the_runs_table(tmp_path, monkeypatch):
    import flubnf.sihrs_fit as SF
    root = _hub(tmp_path / "hub", monkeypatch)
    spec = RunSpec(engine="pf", forecast_date=NEW, locations=["Ohio"])
    seen = []

    def resolve(loc, **k):
        seen.append(k["locations_csv"])
        raise KeyError("enough")
    monkeypatch.setattr(SF, "resolve_state", resolve)
    for name in ("engine_available", "engine_current", "perl_available"):
        monkeypatch.setattr(PF, name, lambda: True)
    mine = tmp_path / "mine.csv"
    try:
        for locs in (None, mine):
            data.pin_source(spec, root / data.LIVE_TARGET, "live", locs)
            with pytest.raises(Exception):
                PF.prepare(spec, tmp_path / "w")
    finally:
        data.unpin_source(spec)
    assert [Path(s) for s in seen] == [Path(data.LOCATIONS), mine]


def test_a_hub_without_the_table_runs_as_before(live):
    data.LOCATIONS.unlink()
    spec, row, out = _ran()
    assert row["status"] == "ok", out.get("error")
    assert "locations_sha256" not in out["data_source"]
    assert "data_source_error" not in out
    assert data.spec_locations(spec, "mine") == "mine"


# --- a re-run -------------------------------------------------------------------------

def _stored(tmp_path, monkeypatch, week=NEW, choices=None, src="live",
            keep_copy=True):
    """A finished run of `week` with its copy of the file it read, and the
    list the re-run's spec lands in."""
    monkeypatch.setattr(runs_mod, "APP_STATE", tmp_path)
    monkeypatch.setattr(ui_state, "data_mod", data)
    path, kind = data.observed_source(week, "realtime")
    extra = ui_forecast._run_extra(2, "realtime")
    if choices:
        extra["data_choices"] = {
            "week": week, "source_sha256": data.file_sha256(path),
            "states": choices}
    led = Ledger()
    rid = led.open_run(RunSpec(engine="analogue", forecast_date=week,
                               locations=["Ohio", "Utah"], extra=extra),
                       Path("pending"), {})
    w = tmp_path / "workroots" / rid
    (w / "observed").mkdir(parents=True)
    copy = data.copy_whole(path, w / "observed")
    led.close_run(rid, "ok", {"data_source": data.source_record(
        path, kind, copy)})
    if not keep_copy:
        copy.unlink()
    started = []
    monkeypatch.setattr(ui_pipeline, "_run_all",
                        lambda spec: started.append(spec))
    return rid, started


def _rerun(rid) -> str:
    ui_state._status["running"] = None
    for k in ("flash", "flash_kind", "flash_detail"):
        ui_state._status.pop(k, None)
    client.post(f"/runs/{rid}/rerun", follow_redirects=False)
    return ui_state._status.get("flash") or ""


ZERO = {"Ohio": {"issue": "zero", "what": "reads 0 after 40, 40, 40",
                 "choice": "level", "week": NEW,
                 "reported": [[WEEKS[-2], 40.0], [NEW, 0.0]]}}


def _revise(root):
    live = root / data.LIVE_TARGET
    live.write_text(live.read_text().replace(f"{WEEKS[0]},49,Utah,40",
                                             f"{WEEKS[0]},49,Utah,44")
                    .replace(f"{WEEKS[1]},49,Utah,40", f"{WEEKS[1]},49,Utah,"))
    ui_shared._invalidate_scans()


def test_a_rerun_on_the_same_file_says_nothing(tmp_path, monkeypatch):
    root = _hub(tmp_path / "hub", monkeypatch, newest={"Ohio": "0"})
    rid, started = _stored(tmp_path, monkeypatch, choices=ZERO)
    assert "changed since" not in _rerun(rid) and len(started) == 1
    # the same values in other bytes (another rate column) are the same data
    live = root / data.LIVE_TARGET
    live.write_text(live.read_text().replace(",1.0\n", ",1.5\n"))
    ui_shared._invalidate_scans()
    assert "changed since" not in _rerun(rid) and len(started) == 2


def test_a_rerun_on_revised_data_says_so(tmp_path, monkeypatch):
    root = _hub(tmp_path / "hub", monkeypatch)
    rid, started = _stored(tmp_path, monkeypatch)
    _revise(root)
    assert _rerun(rid).startswith(
        "The hub's data changed since that run (2 values); this one reads "
        "the file as it is now.")
    assert len(started) == 1
    # one value
    copy = tmp_path / "workroots" / rid / "observed" / Path(data.LIVE_TARGET).name
    copy.write_text(copy.read_text().replace(f"{WEEKS[0]},49,Utah,40",
                                             f"{WEEKS[0]},49,Utah,44"))
    assert "(1 value)" in _rerun(rid)
    # the run's copy gone: only that it is another file can be said
    copy.unlink()
    assert _rerun(rid) == (
        "The hub's file is not the one that run read, whose copy is gone; "
        "this one reads the file as it is now.")
    assert len(started) == 3


def test_a_rerun_does_not_apply_old_choices_to_new_numbers(tmp_path,
                                                           monkeypatch):
    root = _hub(tmp_path / "hub", monkeypatch, newest={"Ohio": "0"})
    rid, started = _stored(tmp_path, monkeypatch, choices=ZERO)
    _revise(root)
    assert _rerun(rid) == (
        "Not re-run: the hub's data changed since that run (2 values), and "
        "its Data issues choices were made on the earlier file.")
    assert ui_state._status["flash_detail"] == "Choose on the Forecast tab."
    assert ui_state._status["flash_kind"] == "warn" and started == []


def test_a_rerun_makes_no_choice_nobody_saw(tmp_path, monkeypatch):
    """The first run had nothing to choose; the hub's newest week has since
    been revised to a 0, which the run would take back a week and record as
    a recommendation followed."""
    root = _hub(tmp_path / "hub", monkeypatch)
    rid, started = _stored(tmp_path, monkeypatch)
    live = root / data.LIVE_TARGET
    was = live.read_text()
    live.write_text(was.replace(f"{NEW},39,Ohio,40", f"{NEW},39,Ohio,0"))
    assert live.read_text() != was
    ui_shared._invalidate_scans()
    assert _rerun(rid) == (
        "Not re-run: the hub's data changed since that run (1 value), and "
        "Data issues now asks about Ohio.")
    assert ui_state._status["flash_kind"] == "warn" and started == []
    # a state the run does not forecast is not its to choose
    other = next((f, n) for f, n in LOCS if n not in ("Ohio", "Utah", "US"))
    cell = f"{NEW},{other[0]},{other[1]},40"
    assert cell in was
    live.write_text(was.replace(cell, cell[:-2] + "0"))
    ui_shared._invalidate_scans()
    assert _rerun(rid).startswith("The hub's data changed since that run "
                                  "(1 value); this one reads")
    assert len(started) == 1


def test_a_rerun_of_an_older_week_keeps_its_choices(tmp_path, monkeypatch):
    """The week it ran on is no longer the newest: the dated archive file,
    whose set-asides the engines check against the numbers themselves."""
    old = WEEKS[-2]
    root = _hub(tmp_path / "hub", monkeypatch, vintages=[old])
    choices = {"Ohio": {**ZERO["Ohio"], "week": old}}
    rid, started = _stored(tmp_path, monkeypatch, week=old, choices=choices)
    assert "changed since" not in _rerun(rid) and len(started) == 1
    f = Path(data.vintage_path(old))
    f.write_text(f.read_text().replace(f"{WEEKS[0]},49,Utah,40",
                                       f"{WEEKS[0]},49,Utah,41"))
    ui_shared._invalidate_scans()
    assert "changed since that run (1 value)" in _rerun(rid)
    assert len(started) == 2
    assert started[-1].extra["data_choices"]["states"] == choices
    assert root.is_dir()


def test_a_run_that_recorded_no_file_is_not_compared(tmp_path, monkeypatch):
    _hub(tmp_path / "hub", monkeypatch)
    rid, started = _stored(tmp_path, monkeypatch)
    Ledger().close_run(rid, "error", {"error": "x"})
    assert "changed since" not in _rerun(rid) and len(started) == 1
    # an unreadable record neither
    assert ui_forecast._data_moved(rid, {"outcome": "[1"}, None, NEW) == ""
    assert ui_forecast._data_moved(rid, {"outcome": None}, None, NEW) == ""


def test_changed_counts_each_value_once(tmp_path):
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    head = "date,location,value\n"
    a.write_text(head + "2098-10-04,39,1\n2098-10-04,49,2\n2098-10-04,1,3\n")
    b.write_text(head + "2098-10-04,39,1.0\n2098-10-04,49,5\n2098-10-04,56,3\n")
    # one revised, one gone, one added
    assert TF.changed(a, b) == TF.changed(b, a) == 3
    assert TF.changed(a, a) == 0

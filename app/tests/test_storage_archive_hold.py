"""Which report archive a live console run holds on Storage (bug hunt
2026-10-25, ST-08, and the review of its fix in #88).

A live run holds its own date's archive exactly when the pipeline's
archive step (app/ui/pipeline.py, step 7) would write it: a run of both
models that is not research, whatever its model settings. A vintage run
and a modified run, under the hub names by override or under the
-modified names, reach _archive_run, so they hold it; a research run and
a one-model run do not. Another date's archive is never held (ST-08:
before #88 every archive was held during any run). The archive step
weighs a run's scope and completeness before its files' names (decision
D12, app/core/archive_record.held_reason), which only the step knows, so
a run that may archive holds its date's archive whatever its names.
"""
from pathlib import Path

import pytest

from app.core.runs import Ledger, RunSpec
from app.ui import shared as ui_shared
from app.ui import state as ui_state
from app.ui.routes import storage as ui_storage
# _isolated_status (autouse): the live run each case claims is put back, so
# no later test starts with a run in progress
from test_storage import _isolated_status, client, state     # noqa: F401

# the live run's date; OTHER is the fixture's own report archive
DATE, OTHER = "2098-02-07", "2098-01-03"
MOD = {"knobs": {"oracle.w": 0.25}}
OVERRIDE = {**MOD, "knobs_override": "the registered weight"}

# kind: (engine, spec extra, whether the pipeline would archive it)
KINDS = {
    "shipped": ("all", {}, True),
    "vintage": ("all", {"mode": "vintage"}, True),
    "modified, hub names by override": ("all", OVERRIDE, True),
    "vintage, modified, hub names by override":
        ("all", {**OVERRIDE, "mode": "vintage"}, True),
    "modified, non-hub names": ("all", MOD, True),
    "research (plain filter)": ("all", {"oracle": "none"}, False),
    "Oracle SIHRS only": ("pf", {}, False),
}


def _go_live(state, engine, extra):
    rid = Ledger().open_run(RunSpec(engine=engine, forecast_date=DATE,
                                    extra=dict(extra)),
                            Path("pending"), {})
    wr = state["root"] / "workroots" / rid
    wr.mkdir(parents=True)
    # every console run claims as "all:<id>"; the ledger spec tells kinds
    ui_state._status["running"] = f"all:{rid}"
    ui_state._status["workroot"] = str(wr)
    return wr


def _delete(day):
    client.post("/storage/delete", data={"kind": "report-archive",
                                         "ident": day, "confirm": day},
                follow_redirects=False)


@pytest.mark.parametrize("kind", list(KINDS))
def test_a_live_run_holds_the_archive_the_pipeline_would_write(state, kind):
    engine, extra, writes = KINDS[kind]
    arch = state["root"] / "archive"
    (arch / DATE / "submission").mkdir(parents=True)
    (arch / DATE / "report.html").write_text("<p>r</p>")
    ui_shared._invalidate_scans()
    _go_live(state, engine, extra)
    assert ui_storage._may_archive() is writes
    assert ui_storage._archiving_date() == (DATE if writes else None)
    busy = {a["id"]: a["busy"]
            for a in ui_storage._storage_inventory()["report_archives"]}
    assert busy == {DATE: writes, OTHER: False}
    # its own date's: refused while it runs, exactly when it may write it
    _delete(DATE)
    assert (arch / DATE).is_dir() is writes
    # another date's is not its to write: deletable (ST-08)
    _delete(OTHER)
    assert not (arch / OTHER).exists()


#: what the live run's date's archive holds: its files' folder (None for
#: no file)
HELD = {"hub-named files": "NAU_PyBNF-GroundHogCGR",
        "retired hub-named files": "NAU-PF-SIHRS",
        "-modified files": "NAU_PyBNF-GroundHogCGR-modified",
        "no file": None}


@pytest.mark.parametrize("wrote", [True, False],
                         ids=["files written", "no file yet"])
@pytest.mark.parametrize("held", list(HELD))
@pytest.mark.parametrize("kind", ["modified, non-hub names",
                                  "modified, hub names by override"])
def test_a_live_run_holds_its_date_whatever_its_files_are_named(state,
                                                                held, kind,
                                                                wrote):
    """Decision D12: a -modified run that is complete may replace an
    incomplete hub-named one, so Storage holds the live run's date
    whatever names its files carry and whatever the archive holds (before
    D12 a run whose files carry the -modified names held no archive of
    hub-named files)."""
    folder = HELD[held]
    arch = state["root"] / "archive"
    (arch / DATE / "submission").mkdir(parents=True)
    (arch / DATE / "report.html").write_text("<p>r</p>")
    if folder:
        (arch / DATE / "submission" / folder).mkdir()
        (arch / DATE / "submission" / folder / "f.csv").write_text("x")
    ui_shared._invalidate_scans()
    engine, extra, _writes = KINDS[kind]
    wr = _go_live(state, engine, extra)
    if wrote:
        own = ("NAU_PyBNF-GroundHogCGR" if kind.endswith("by override")
               else "NAU_PyBNF-GroundHogCGR-modified")
        (wr / "submission" / own).mkdir(parents=True)
        (wr / "submission" / own / "f.csv").write_text("x")
    assert ui_storage._archiving_date() == DATE
    busy = {a["id"]: a["busy"]
            for a in ui_storage._storage_inventory()["report_archives"]}
    assert busy[DATE] is True
    _delete(DATE)
    assert (arch / DATE).is_dir()

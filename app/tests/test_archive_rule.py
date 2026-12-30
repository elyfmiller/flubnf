"""Which run's files a forecast date shows: never a downgrade
(app/core/archive_record.py, app/ui/pipeline._archive_run, the Output
page).

  * a later run replaces the archive only when it is complete (finished
    ok, every requested file written whole, no submission error), or the
    archive holds an incomplete run (or, test_modified_run_archive.py, its
    files carry the hub names and the archive's the -modified names);
    otherwise its files stay in its own folder. A run that wrote no file
    never replaces one that did (test_modified_run_archive.py);
  * the Output page applies the same rule per model (archive_record.choose):
    each model's file for a date comes from the newest complete run, else
    from the newest run that wrote one.

The "Mark as submitted" record, its route and the Storage delete-lock it
set were removed in round 8 (FluBNF only writes files; the user uploads
them): their tests went with them.
"""
import json
import shutil
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import app.core.runs as runs_mod                               # noqa: E402
from app.core import run_label                                 # noqa: E402
from app.core import archive_record as AR                      # noqa: E402
from app.core.runs import Ledger, RunSpec                      # noqa: E402
from app.ui import pipeline as P                               # noqa: E402
from app.ui import server as srv                               # noqa: E402
from app.ui import shared as ui_shared                         # noqa: E402
from app.ui import state as ui_state                           # noqa: E402

from test_oracle_step import hubfiles                          # noqa: E402,F401
from test_optional_outputs import _default_run, pipeline_env   # noqa: E402,F401

client = TestClient(srv.app)
#: pipeline_env stubs _archive_run; the pipeline test puts this back
REAL_ARCHIVE = P._archive_run
DATE = "2098-01-03"


@pytest.fixture(autouse=True)
def _isolated_status():
    before = dict(ui_state._status)
    yield
    ui_state._status.clear()
    ui_state._status.update(before)
    ui_shared._invalidate_scans()


@pytest.fixture()
def root(tmp_path, monkeypatch):
    monkeypatch.setattr(runs_mod, "APP_STATE", tmp_path)
    ui_state._status["running"] = None
    ui_state._status["workroot"] = None
    ui_shared._invalidate_scans()
    return tmp_path


def _run(root, tag, status="ok") -> Path:
    """A closed ledger row and its workroot with one submission file."""
    led = Ledger()
    rid = led.open_run(RunSpec(engine="all", forecast_date=DATE,
                               locations=["Ohio"]), Path("pending"), {})
    w = root / "workroots" / rid
    (w / "submission" / "NAU_PyBNF-OracleSIHRS").mkdir(parents=True)
    (w / "results.json").write_text(json.dumps({"tag": tag}))
    (w / "submission" / "NAU_PyBNF-OracleSIHRS" / "f.csv").write_text(tag)
    led.set_workroot(rid, w)
    led.close_run(rid, status, {})
    return w


def _held(root) -> str:
    return json.loads((root / "archive" / DATE / "results.json")
                      .read_text())["tag"]


def test_choose_is_the_newest_complete_else_the_newest():
    a = {"run_id": "20980103T100000-a", "complete": True}
    b = {"run_id": "20980103T110000-b", "complete": False}
    c = {"run_id": "20980103T120000-c", "complete": True}
    assert AR.choose([a, b]) is a              # never a downgrade
    assert AR.choose([b, a, c]) is c           # a newer complete run wins
    assert AR.choose([b]) is b                 # nothing complete: the newest
    d = {"run_id": "20980103T130000-d", "complete": False}
    assert AR.choose([b, d]) is d
    assert AR.choose([]) is None


def test_a_run_on_part_of_the_hub_set_never_replaces_a_whole_set_one():
    """A newer finished run on a few states is not the date's file while a
    run on all 53 exists, complete or not (decision D12); it is shown only
    when nothing else is."""
    whole = {"run_id": "20980103T100000-a", "complete": True, "full": True}
    ohio = {"run_id": "20980103T110000-b", "complete": True, "full": False}
    assert AR.choose([whole, ohio]) is whole
    assert AR.choose([ohio]) is ohio
    later = {"run_id": "20980103T120000-c", "complete": True, "full": True}
    assert AR.choose([whole, ohio, later]) is later
    # a whole-set run beats a run on part of the set, complete or not,
    # whichever ran first (before D12 the complete partial run won)
    broken = {"run_id": "20980103T130000-d", "complete": False, "full": True}
    assert AR.choose([ohio, broken]) is broken
    rerun = {"run_id": "20980103T140000-e", "complete": True, "full": False}
    assert AR.choose([broken, rerun]) is broken


def test_full_scope_is_the_52_and_us():
    from app.core.us_national import state_names
    from flubnf.settings import load_locations
    names = [n for n in load_locations().location_name if n != "US"]
    assert len(state_names(names)) == 52
    assert AR.full_scope(names + ["US"])
    assert AR.full_scope(names + ["US (national)"])
    assert not AR.full_scope(names)                     # US left out
    assert not AR.full_scope(["Ohio", "US"])
    assert AR.scope_of(json.dumps({"locations": ["Ohio"]})) is False
    assert AR.scope_of("") is True                      # an old record


def test_a_partial_scope_run_keeps_the_whole_set_archive(root):
    a = _run(root, "A")
    P._archive_run(a, DATE)                             # full by default
    b = _run(root, "B")
    out = P._archive_run(b, DATE, full=False)
    assert out.startswith("kept: this run covers part of the 53")
    assert _held(root) == "A"
    c = _run(root, "C")
    P._archive_run(c, DATE)
    assert _held(root) == "C"                           # whole set replaces
    assert AR.read_record(root / "archive" / DATE)["full"] is True


def test_a_complete_run_replaces_the_archive(root):
    a = _run(root, "A")
    assert Path(P._archive_run(a, DATE)) == root / "archive" / DATE
    b = _run(root, "B")
    P._archive_run(b, DATE)
    assert _held(root) == "B"
    rec = AR.read_record(root / "archive" / DATE)
    assert rec["run_id"] == b.name and rec["complete"] is True
    assert sorted(p.name for p in (root / "archive").iterdir()) == [DATE]


def test_an_incomplete_run_keeps_the_earlier_complete_archive(root):
    a = _run(root, "A")
    P._archive_run(a, DATE)
    b = _run(root, "B", status="partial")
    out = P._archive_run(b, DATE, complete=False)
    assert out.startswith("kept: this run is not complete")
    assert a.name in out
    assert _held(root) == "A"
    # its files stay in its own run folder
    assert (b / "submission" / "NAU_PyBNF-OracleSIHRS" / "f.csv").is_file()
    # an incomplete run does archive when nothing is there, and a later
    # incomplete run may replace an incomplete archive (never a downgrade)
    other = "2098-01-10"
    P._archive_run(b, other, complete=False)
    assert AR.read_record(root / "archive" / other)["complete"] is False
    c = _run(root, "C", status="partial")
    P._archive_run(c, other, complete=False)
    assert AR.read_record(root / "archive" / other)["run_id"] == c.name


def test_an_archive_from_before_the_record_counts_as_complete(root):
    old = root / "archive" / DATE
    (old / "submission" / "NAU_PyBNF-OracleSIHRS").mkdir(parents=True)
    (old / "submission" / "NAU_PyBNF-OracleSIHRS" / "f.csv").write_text("")
    (old / "results.json").write_text(json.dumps({"tag": "legacy"}))
    b = _run(root, "B", status="partial")
    assert P._archive_run(b, DATE, complete=False).startswith(
        "kept: this run is not complete")
    assert _held(root) == "legacy"
    # one that holds no submission file has nothing for Output to show: a
    # run that wrote files replaces it, complete or not
    shutil.rmtree(old / "submission")
    assert P._archive_run(b, DATE, complete=False) == str(old)
    assert _held(root) == "B"


def test_a_marker_left_by_an_earlier_version_neither_locks_nor_shows(root):
    """A submitted.json from before round 8 is inert: a later complete run
    replaces the archive, Storage offers the delete, and no route or page
    speaks of marks."""
    a = _run(root, "A")
    P._archive_run(a, DATE)
    (root / "archive" / DATE / "submitted.json").write_text(
        json.dumps({"run_id": a.name, "submitted_at": "2098-01-05 10:00"}))
    b = _run(root, "B")
    P._archive_run(b, DATE)
    assert _held(root) == "B"
    (root / "archive" / DATE / "submitted.json").write_text("{}")
    html = client.get("/storage").text
    row = html.split("Weekly report and submissions · ", 1)[1]
    assert run_label.text(DATE) in row.split("</strong>", 1)[0]
    assert "data-del-storage" in row.split("</div>", 1)[0]
    assert "Submitted" not in html and "unmarked" not in html
    out = client.get("/output").text
    assert "Mark as submitted" not in out and "Submitted" not in out
    assert client.post("/output/submitted", data={"date": DATE, "mark": "1"},
                       follow_redirects=False).status_code in (404, 405)
    client.post("/storage/delete", data={"kind": "report-archive",
                                         "ident": DATE, "confirm": DATE},
                follow_redirects=False)
    assert not (root / "archive" / DATE).exists()


def test_the_pipeline_keeps_a_complete_archive_from_a_run_with_a_dropped_location(
        pipeline_env, monkeypatch):
    """Through _run_all: a complete run archives; a later run whose Oracle
    SIHRS file lost a location is incomplete, so the archive keeps the
    first. The Output page shows the date's Oracle SIHRS file from the
    first run and its Groundhog file (whole in both) from the second."""
    from app.core import submit as SB
    monkeypatch.setattr(P, "_archive_run", REAL_ARCHIVE)
    _spec, first = _default_run(pipeline_env["names"])
    assert not first["archived"].startswith("kept")
    rid1 = next(iter(Ledger().rows(1)))["run_id"]
    real = SB.write_submission

    def _corrupt(rows, model, *a, **k):
        rows = list(rows)
        if model == "pf":
            f = rows[0]["location"]
            rows = [dict(r, value=7) if r["location"] == f else r
                    for r in rows]
        return real(rows, model, *a, **k)
    monkeypatch.setattr(SB, "write_submission", _corrupt)
    # run ids carry the second they start: the second run must sort after
    import time
    time.sleep(1.1)
    _spec, second = _default_run(pipeline_env["names"])
    assert second["submission_dropped"]
    assert second["archived"].startswith("kept: this run is not complete")
    rid2 = next(iter(Ledger().rows(1)))["run_id"]
    date = _spec.forecast_date
    assert AR.read_record(runs_mod.APP_STATE / "archive" / date
                          )["run_id"] == rid1
    ui_shared._invalidate_scans()
    html = client.get("/output").text
    card = html.split(f'id="fc-{date}"', 1)[1].split('<div class="card', 1)[0]
    oracle, groundhog = card.split("NAU_PyBNF-GroundHogCGR</b>", 1)
    assert "NAU_PyBNF-OracleSIHRS</b>" in oracle
    assert f'href="/runs/{rid1}"' in oracle and rid2 not in oracle
    assert f'href="/runs/{rid2}"' in groundhog
    # the files a date shows are the runs' own, byte for byte
    from app.ui.routes import output as O
    (d,) = [x for x in O.forecast_dates()[0] if x["asof"] == date]
    by = {f["model"]: f for f in d["files"]}
    assert Path(by["NAU_PyBNF-OracleSIHRS"]["path"]).read_bytes() == \
        Path(first["submissions"]["NAU_PyBNF-OracleSIHRS"]).read_bytes()
    assert by["NAU_PyBNF-GroundHogCGR"]["path"] == \
        second["submissions"]["NAU_PyBNF-GroundHogCGR"]


# ------------------------------------------- complete: what the run asked for

def _wrote(root, *folders):
    for f in folders:
        d = root / f
        d.mkdir(parents=True)
        (d / "2098-01-17-x.csv").write_text("location\n")
    return root


def test_complete_is_every_model_the_run_asked_for(tmp_path):
    """A run of one model is whole with its one file, and a run without the
    Oracle step with the filter's export: never with a file under the
    Oracle SIHRS's name. (Neither is the week's run: its readers ask
    one_model and is_research first.)"""
    from app.core.submit import PLAIN_ID
    pf, gh = "submission/NAU_PyBNF-OracleSIHRS", \
        "submission/NAU_PyBNF-GroundHogCGR"
    own = f"export/{PLAIN_ID}"
    w = {k: _wrote(tmp_path / k, *v) for k, v in {
        "both": (pf, gh), "gh": (gh,), "pf": (pf,),
        "plain": (own, gh), "tuned": (own + "_mod", gh + "-modified"),
        "own": (own,)}.items()}
    ran, off = {"oracle": "flusurv@12345678"}, {"oracle": "none"}

    def whole(folder, outcome, **spec):
        return AR.run_complete(outcome, spec, w[folder])
    assert whole("both", ran, engine="all")
    assert not whole("gh", ran, engine="all")
    assert not whole("both", {"oracle": "failed"}, engine="all")
    assert whole("gh", {}, engine="analogue")
    assert whole("pf", ran, engine="pf") and not whole("gh", ran, engine="pf")
    for folder in ("plain", "tuned"):
        assert whole(folder, off, engine="all", extra=off)
    assert whole("own", off, engine="pf", extra=off)
    # the step was asked for and the filter's own export is what there is
    assert not whole("plain", off, engine="all")
    # the member's file does not stand for the filter's
    assert not whole("both", off, engine="all", extra=off)
    # its own locations count as the member's do: this file holds none
    assert not whole("plain", off, engine="all", extra=off,
                     locations=["Ohio"])

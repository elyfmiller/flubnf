"""The team and model names this install's hub files carry
(app/core/install_ids.py): an install that has written hub files keeps their
names with nothing to do; one that has none writes exports only, until a
team's names are typed on Output."""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.core.runs as runs_mod
from app.core import archive_record, install_ids, submit
from app.ui import pipeline as ui_pipeline
from app.ui import server as srv
from app.ui import shared as ui_shared

from test_member_containment import ASOF, LOCS, _REAL_ARCHIVE, _run  # noqa: E402
from test_oracle_step import console, hubfiles                # noqa: E402,F401

pytestmark = pytest.mark.usefixtures("real_install_ids")

client = TestClient(srv.app, follow_redirects=False)
TODAY = {"pf": "NAU_PyBNF-OracleSIHRS", "analogue": "NAU_PyBNF-GroundHogCGR"}


@pytest.fixture()
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(runs_mod, "APP_STATE", tmp_path)
    ui_shared._invalidate_scans()
    yield tmp_path
    ui_shared._invalidate_scans()


def _names() -> dict:
    return {m: submit.hub_model_id(m) for m in submit.MODEL_ABBR}


def _file(state: Path, folder: str, under="workroots/20261125T205457-e27e6e"):
    d = state / under / "submission" / folder
    d.mkdir(parents=True)
    (d / f"2026-11-28-{folder}.csv").write_text("location\n")


def _ledger(state: Path, outcome: dict):
    con = sqlite3.connect(state / "ledger.sqlite")
    con.execute("drop table if exists runs")
    con.execute("create table runs (run_id text, outcome_json text)")
    con.execute("insert into runs values ('r', ?)", (json.dumps(outcome),))
    con.commit()
    con.close()


# ------------------------------------------------- an install that has files

@pytest.mark.parametrize("held", ["run", "modified", "archive", "ledger"])
def test_an_install_with_stored_files_keeps_todays_names(state, held):
    if held == "run":
        _file(state, TODAY["pf"])
    elif held == "modified":
        _file(state, TODAY["analogue"] + "-modified")
    elif held == "archive":
        _file(state, TODAY["analogue"], "archive/2026-11-21")
    else:                       # its folders deleted under Storage
        _ledger(state, {"submissions": {TODAY["pf"]: "gone.csv"}})
    # before anything is written, and after the first start
    assert _names() == TODAY and not (state / install_ids.NAME).exists()
    assert install_ids.ensure() == install_ids.read()
    rec = json.loads((state / install_ids.NAME).read_text())
    assert rec["team"] == "NAU_PyBNF" and rec["from"] == install_ids.STORED
    assert _names() == TODAY
    # and they stay while a file carries them
    if held == "ledger":
        assert install_ids.can_enter()
        return
    assert not install_ids.can_enter()
    with pytest.raises(install_ids.IdsError):
        install_ids.enter("Other", {"pf": "A", "analogue": "B"})
    assert _names() == TODAY


def test_the_console_records_them_as_it_starts(tmp_path):
    """A console of its own, started on a state folder from before the
    record."""
    _file(tmp_path, TODAY["pf"])
    code = ("import time, pathlib, app.ui.server\n"
            f"p = pathlib.Path({str(tmp_path / install_ids.NAME)!r})\n"
            "for _ in range(600):\n"
            "    if p.is_file(): break\n"
            "    time.sleep(0.05)\n"
            "print(p.read_text())")
    got = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True,
        cwd=Path(__file__).parents[2], timeout=120,
        env={**os.environ, "FLUBNF_STATE_DIR": str(tmp_path)})
    assert json.loads(got.stdout)["from"] == install_ids.STORED, got.stderr


# ------------------------------------------------------------ a fresh install

def test_a_fresh_install_has_no_hub_names(state):
    assert install_ids.ensure() is None and install_ids.read() is None
    assert not (state / install_ids.NAME).exists()
    assert not install_ids.damaged() and install_ids.can_enter()
    assert _names() == {"pf": "FluBNF-OracleSIHRS",
                        "analogue": "FluBNF-Groundhog"}
    # retired folders and other teams' files are not its own
    _file(state, "NAU-PF-SIHRS")
    _file(state, "Other-Model", "archive/2026-11-21")
    assert install_ids.read() is None


@pytest.mark.parametrize("held", [
    "", "{", "[]", "null", '{"team": "NAU_PyBNF"}',
    '{"team": "NAU_PyBNF", "models": {"pf": "OracleSIHRS"}}',
    '{"team": "NAU PyBNF", "models": {"pf": "A", "analogue": "B"}}'])
def test_a_damaged_record_names_nothing_and_is_kept(state, held):
    """Never a guess: exports only, and Output says why."""
    _file(state, "Lab-Hist")
    p = state / install_ids.NAME
    p.write_text(held)
    assert install_ids.read() is None and install_ids.damaged()
    assert install_ids.ensure() is None and p.read_text() == held
    page = client.get("/output?tab=hub").text
    assert "The saved names could not be read." in page
    # files under today's names answer for a record that does not
    _file(state, TODAY["pf"], "archive/2026-11-21")
    assert _names() == TODAY and not install_ids.damaged()
    assert not install_ids.can_enter()
    # and the next start mends the record, so it stands without them
    install_ids.ensure()
    assert json.loads(p.read_text())["from"] == install_ids.STORED
    shutil.rmtree(state / "archive")
    assert _names() == TODAY


def test_folders_put_back_are_seen(state):
    """A state folder restored piece by piece, under a running console."""
    assert install_ids.read() is None
    _file(state, TODAY["pf"])
    assert _names() == TODAY


def test_the_ledger_does_not_answer_for_a_damaged_record(state):
    """It may remember files deleted before other names were typed."""
    _ledger(state, {"submissions": {TODAY["pf"]: "gone.csv"}})
    (state / install_ids.NAME).write_text("{")
    assert install_ids.read() is None and install_ids.damaged()


def test_a_ledger_that_cannot_be_read_is_asked_again(state):
    """No names is an answer to keep only when every place was read."""
    _ledger(state, {"submissions": {TODAY["pf"]: "gone.csv"}})
    good = (state / "ledger.sqlite").read_bytes()
    (state / "ledger.sqlite").write_bytes(b"not a database" * 100)
    assert install_ids.read() is None
    (state / "ledger.sqlite").write_bytes(good)
    assert _names() == TODAY


@pytest.mark.parametrize("team, pf, an, says", [
    ("", "A", "B", "Type your team's name"),
    ("My-Lab", "A", "B", "no spaces or hyphens"),
    ("My Lab", "A", "B", "no spaces or hyphens"),
    ("Lab", "", "B", "Type your model's name"),
    ("Lab", "A" * 17, "B", "1 to 16"),
    ("Lab", "Sihrs", "SIHRS", "Two models cannot have one name"),
    ("flubnf", "A", "B", "export files are called")])
def test_names_no_hub_takes_are_refused(state, team, pf, an, says):
    with pytest.raises(install_ids.IdsError, match=says):
        install_ids.enter(team, {"pf": pf, "analogue": an})
    assert not (state / install_ids.NAME).exists()


def test_names_can_change_until_a_file_carries_them(state):
    install_ids.enter(" Lab ", {"pf": "Mech", "analogue": "Hist"})
    assert _names() == {"pf": "Lab-Mech", "analogue": "Lab-Hist"}
    install_ids.enter("Lab", {"pf": "Mech2", "analogue": "Hist"})
    assert _names()["pf"] == "Lab-Mech2"
    # a start leaves a record that can be read as it is
    kept = (state / install_ids.NAME).read_bytes()
    install_ids.ensure()
    assert (state / install_ids.NAME).read_bytes() == kept
    _file(state, "Lab-Hist")
    assert not install_ids.can_enter()
    with pytest.raises(install_ids.IdsError, match="under Storage"):
        install_ids.enter("Lab", {"pf": "Mech3", "analogue": "Hist"})
    # Output says what they are, and how to change them
    card = client.get("/output?tab=hub").text.partition('id="hub-ids"')[2]
    assert "Lab-Mech2" in card and 'action="/output/hub-names"' not in card
    assert "delete those runs and report archives" in card
    # which does: the ledger's word that a deleted file existed is no file
    _ledger(state, {"submissions": {"Lab-Hist": "gone.csv"}})
    shutil.rmtree(state / "workroots")
    install_ids.enter("Lab", {"pf": "Mech3", "analogue": "Hist"})
    assert _names()["pf"] == "Lab-Mech3"


def test_another_models_name_does_not_lock_these(state):
    install_ids.enter("Lab", {"pf": "Mech", "analogue": "Hist"})
    _file(state, "Lab-Mech2")
    assert install_ids.can_enter()
    _file(state, "Lab-Mech-modified", "archive/2026-11-21")
    assert not install_ids.can_enter()


def test_the_pages_say_what_a_run_here_writes(state):
    """Every page that names a FluSight run's files, with no hub names and
    with an install's own."""
    pages = {"/output?tab=hub": ("&lt;model&gt;_mod.",
                                 "&lt;model&gt;-modified, not a hub name."),
             "/model/pf": ("export files only.</li>",
                           "files take the hub names while "),
             "/model/analogue": ("export files only",
                                 "files take the hub names"),
             "/forecast?tab=hub": ("export files are named &lt;model&gt;_mod.",
                                   "under the hub names with a reason.")}
    for path, (now, _later) in pages.items():
        page = client.get(path).text
        assert now in page and _later not in page, path
    _file(state, TODAY["pf"])
    for path, (_before, now) in pages.items():
        page = client.get(path).text
        assert now in page and _before not in page, path
    # names read from the install's own files need no card
    assert 'id="hub-ids"' not in client.get("/output?tab=hub").text


# ------------------------------------------------------------------- the page

def _type(team, *names):
    """The form as the page sends it."""
    return client.post("/output/hub-names", data={
        "team": team, "member": list(TODAY), "model": list(names)})


def test_the_names_are_typed_on_output(state):
    page = client.get("/output?tab=hub").text
    assert 'id="hub-ids"' in page and 'action="/output/hub-names"' in page
    r = _type("Lab", "Mech", "Hist")
    assert r.status_code == 303 and r.headers["location"] == "/output?tab=hub"
    assert _names() == {"pf": "Lab-Mech", "analogue": "Lab-Hist"}
    page = client.get("/output?tab=hub").text
    assert "Hub names saved." in page and 'value="Mech"' in page
    # a refused one says why and changes nothing
    _type("a b", "Mech", "Hist")
    assert "no spaces or hyphens" in client.get("/output?tab=hub").text
    assert _names()["pf"] == "Lab-Mech"


def test_the_form_says_before_the_run_that_it_writes_exports(
        state, tmp_path, monkeypatch):
    """Names typed after a run do not change its files: the page that starts
    it says what it writes, for FluSight's form alone."""
    says = "This run writes export files, not hub files."
    page = client.get("/forecast?tab=hub").text
    assert says in page and 'href="/output?tab=hub#h-out-ids"' in page
    assert 'id="h-out-ids"' in client.get("/output?tab=hub").text
    from app.core import datasets
    from test_datasets_ui import stored
    monkeypatch.setattr(datasets, "ROOT", tmp_path / "datasets")
    ds = stored()
    own = client.get(f"/forecast?source={ds.id}").text
    assert 'class="fc-member' in own and says not in own
    _type("Lab", "Mech", "Hist")
    assert says not in client.get("/forecast?tab=hub").text


def test_names_the_hub_does_not_know_are_said(state, tmp_path, monkeypatch):
    """A misspelled name locks once a file carries it: the hub folder's own
    list of models is asked, where there is one."""
    from flubnf import settings
    hub = tmp_path / "hub"
    monkeypatch.setattr(settings, "HUB", hub)
    says = "Your copy of the hub has no model registered as "
    for there in (False, True):
        (hub / "model-metadata").mkdir(parents=True, exist_ok=True)
        if there:
            for n in ("Lab-Mech.yml", "Lab-Hist.yaml", "Lab-Old.txt"):
                (hub / "model-metadata" / n).write_text("")
        _type("Lab", "Mech", "Old")
        page = client.get("/output?tab=hub").text
        assert "Hub names saved." in page
        assert (says + "Lab-Old: check" in page) is there
    _type("Lab", "Mech", "Hist")
    assert says not in client.get("/output?tab=hub").text
    # a folder that lists no model says nothing of these
    for f in (hub / "model-metadata").iterdir():
        f.unlink()
    _type("Lab", "Mech", "Old")
    page = client.get("/output?tab=hub").text
    assert "Hub names saved." in page and says not in page


def test_output_leads_to_a_runs_exports_until_there_are_files(console):  # noqa: F811
    empty = "No forecasts yet"
    assert empty in client.get("/output?tab=hub").text
    _r, _o, w = _run()
    for _ in range(2):
        page = client.get("/output?tab=hub").text
        assert empty not in page and "No hub files yet" in page
        assert f'href="/runs/{w.name}#run-exports"' in page
        # names typed since make no file of what is written
        install_ids.enter("Lab", {"pf": "Mech", "analogue": "Hist"})
    # a run of one model writes a hub file, which is never the week's
    _run(engine="analogue")
    page = client.get("/output?tab=hub").text
    assert "Stored files carry these names" in page
    assert "No hub files yet" not in page
    assert "No files yet from a run of both models" in page
    # its folder deleted, there is nothing to lead to
    shutil.rmtree(w)
    assert empty in client.get("/output?tab=hub").text


def test_the_names_wait_for_a_run_to_end(state, monkeypatch):
    from app.ui.state import _status
    monkeypatch.setitem(_status, "running", "20980103T000000-abcdef")
    _type("Lab", "Mech", "Hist")
    assert install_ids.read() is None


def test_your_data_page_does_not_ask_for_them(state):
    assert 'id="hub-ids"' not in client.get("/output?tab=own").text


# ---------------------------------------------------------------------- a run

def _files(w: Path, sub: str) -> dict:
    return {p.parent.name: p for p in w.glob(f"{sub}/*/*.csv")}


@pytest.mark.parametrize("extra, own", [
    ({}, {"FluBNF-OracleSIHRS", "FluBNF-Groundhog"}),
    ({"oracle": "none"}, {"FluBNF-SIHRS", "FluBNF-Groundhog"}),
    ({"knobs": {"groundhog.bandwidth": 3}},
     {"FluBNF-OracleSIHRS_mod", "FluBNF-Groundhog_mod"}),
    # the override is about hub names, which these files never have
    ({"knobs": {"groundhog.bandwidth": 3}, "override": True},
     {"FluBNF-OracleSIHRS_mod", "FluBNF-Groundhog_mod"})])
def test_a_run_on_a_fresh_install_writes_exports_only(console, extra, own,  # noqa: F811
                                                      monkeypatch):
    extra = dict(extra)
    if overridden := extra.pop("override", False):
        from app.core import knobs
        from app.ui.routes import forecast
        made = forecast._run_extra
        monkeypatch.setattr(forecast, "_run_extra", lambda *a, **k: {
            **made(*a, **k), knobs.OVERRIDE_KEY: "a trial"})
    assert install_ids.read() is None
    row, out, w = _run(**extra)
    assert row["status"] == "ok" and not out["submissions"]
    assert not (w / "submission").exists()
    assert set(out["exports"]) == set(_files(w, "export")) == own
    assert "submission_errors" not in out and "export_errors" not in out
    assert archive_record.run_complete(out, row["spec"], w)
    page = client.get(f"/runs/{w.name}").text
    for name in own:
        assert name in page
    assert 'id="run-exports"' in page and "No submission files" not in page
    # with changed settings the page and the report's name say what they are
    named = page.partition('id="run-mod-name"')[2][:400]
    assert "by override" not in named
    assert "non-hub names (&lt;model&gt;_mod)" in named or not overridden
    from app.ui.routes import output
    assert output._report_suffix(w) == ("-modified" if "knobs" in extra
                                        else "")
    shutil.copytree(w, w.parent / "copy")
    assert output._folder_suffix(w.parent / "copy") == \
        output._report_suffix(w)
    assert ("&lt;model&gt;_mod" in page) is ("knobs" in extra)
    assert "-modified" not in page.partition('id="modified-note"')[2]
    if "knobs" in extra:
        # the run's own records, made before its files were, say the same
        said = "non-hub names (<model>_mod)"
        assert json.loads((w / "knobs.json").read_text())["files"] == said
        assert out["knobs"]["files"] == said
        # and names typed later do not change what this run wrote
        install_ids.enter("Lab", {"pf": "Mech", "analogue": "Hist"})
        page = client.get(f"/runs/{w.name}").text
        assert "&lt;model&gt;_mod" in page and "hub id" not in page
    # the weekly report, Home's map and the charts draw them
    from app.core import report_grid
    assert set(report_grid.submitted_fans(w)) == set(report_grid.MODELS)
    assert "NAU_PyBNF" not in " ".join(
        str(p) for p in runs_mod.APP_STATE.rglob("*"))


def test_a_fresh_installs_week_keeps_its_files_in_the_archive(console,  # noqa: F811
                                                              monkeypatch):
    """The week's archive holds the run's exports, all the files such a run
    writes: with its own folder deleted they are still on its page."""
    monkeypatch.setattr(ui_pipeline, "_archive_run", _REAL_ARCHIVE)
    _r, out, w = _run()
    arch = runs_mod.APP_STATE / "archive" / ASOF
    assert out["archived"] == str(arch)
    own = {"FluBNF-OracleSIHRS", "FluBNF-Groundhog"}
    assert set(_files(arch, "export")) == own
    for name, p in _files(w, "export").items():
        assert _files(arch, "export")[name].read_bytes() == p.read_bytes()
    rec = archive_record.read_record(arch)
    assert rec["run_id"] == w.name and rec["complete"]
    # exports are files, though none carries a hub name
    assert rec["hub_names"] is False
    assert archive_record.members_of(arch) == set(_names().values()) == own
    shutil.rmtree(w)
    ui_shared._invalidate_scans()
    page = client.get(f"/runs/{w.name}").text
    assert 'id="run-exports"' in page and all(n in page for n in own)
    # they hold no name: a team's can still be typed
    assert install_ids.can_enter()


def _made(state: Path, tag: str, mode: str, files: list) -> Path:
    """A run's folder on two states, with `files` ("export/<name>")."""
    w = state / "workroots" / f"20260926T0{tag}0000-abcdef"
    for f in files:
        (w / f).mkdir(parents=True)
        (w / f / "f.csv").write_text(tag)
    w.mkdir(parents=True, exist_ok=True)
    (w / "results.json").write_text(json.dumps({"spec": json.dumps(
        {"engine": "all", "forecast_date": ASOF, "locations": list(LOCS),
         "extra": {"mode": mode}})}))
    return w


def test_a_week_of_exports_stands_by_the_archives_rule(state):
    """Names typed since do not make a later run the week's by themselves:
    exports are files, for the same models."""
    own = ["export/FluBNF-OracleSIHRS", "export/FluBNF-Groundhog"]
    hub = ["submission/Lab-Mech", "submission/Lab-Hist"]
    put = ui_pipeline._archive_run
    arch = state / "archive" / ASOF
    first = _made(state, "1", "realtime", own)
    assert put(first, ASOF) == str(arch)
    # a run with no file at all never replaces it
    assert put(_made(state, "2", "realtime", []), ASOF).startswith(
        "kept: this run wrote no file")
    install_ids.enter("Lab", {"pf": "Mech", "analogue": "Hist"})
    assert archive_record.members_of(arch) == {"Lab-Mech", "Lab-Hist"}
    # a backtest of the week, under the hub names
    assert put(_made(state, "3", "vintage", hub), ASOF,
               realtime=False).startswith("kept: this run is a vintage run")
    # one model of the two
    assert put(_made(state, "4", "realtime", hub[:1]), ASOF) == (
        "kept: this run wrote no file for Lab-Hist, so the archive kept the "
        f"earlier run, which did {first.name}")
    assert archive_record.read_record(arch)["run_id"] == first.name
    # the week's own run under them replaces it, and exports then do not
    # replace that one
    later = _made(state, "5", "realtime", hub)
    assert put(later, ASOF) == str(arch)
    assert archive_record.read_record(arch)["hub_names"] is True
    assert not (arch / "export").exists()
    assert put(_made(state, "6", "realtime", own), ASOF) == (
        "kept: this run's files do not carry the hub names, so the archive "
        f"kept the earlier run whose files do {later.name}")


def test_a_run_writes_the_same_files_under_any_name(console):  # noqa: F811
    """What is written does not depend on whose name it is under: the rows
    of a fresh install's exports, of a team's hub files and of today's are
    the same, column for column."""
    import pandas as pd

    def rows(w, sub):
        return {k.split("-")[1]: pd.read_csv(p, dtype=str)
                for k, p in _files(w, sub).items()}
    _r, _o, fresh = _run()
    install_ids.enter("Lab", {"pf": "Mech", "analogue": "Hist"})
    _r, out, lab = _run()
    assert set(out["submissions"]) == {"Lab-Mech", "Lab-Hist"}
    assert "exports" not in out
    a, b = rows(fresh, "export"), rows(lab, "submission")
    for one, two in (("OracleSIHRS", "Mech"), ("Groundhog", "Hist")):
        pd.testing.assert_frame_equal(a[one], b[two])
        assert set(a[one].location) and len(a[one])
    # Output lists the team's files, each checked under its own name
    page = client.get("/output?tab=hub").text
    assert "Lab-Mech" in page and "Lab-Hist" in page
    assert "name is not a hub name" not in page
    from app.ui.routes import output
    assert output._weekly_report_name("2026-09-26") == \
        "2026-10-03-Lab-weekly-report.html"


def test_the_report_of_an_install_with_no_names_is_flubnfs(state):
    from app.ui.routes import output
    assert output._weekly_report_name("2026-09-26") == \
        "2026-10-03-FluBNF-weekly-report.html"
    _file(state, TODAY["pf"])
    assert output._weekly_report_name("2026-09-26") == \
        "2026-10-03-NAU_PyBNF-weekly-report.html"


def test_the_hub_name_override_is_offered_only_where_there_are_names(state):
    page = client.get("/forecast?tab=hub").text
    assert 'name="submit_modified"' not in page
    _file(state, TODAY["pf"])
    assert 'name="submit_modified"' in client.get("/forecast?tab=hub").text


def test_an_override_is_said_of_hub_files_only():
    from app.core import knobs
    hub, own = "<hub id>-modified", "<model>_mod"
    say = knobs.files_named
    assert say(hub) == f"non-hub names ({hub})"
    assert say(hub, "why") == "hub names, by override"
    assert say(own, "why") == f"non-hub names ({own})"
    assert say(f"{hub}, exports {own}", "why") == \
        f"hub names, by override; exports {own}"


def test_the_registered_names_are_hub_names():
    """submit.HUB_IDS is what model-metadata/ registers
    (test_submit_join.py) and what the record writes for an install that
    has such files; the export names are never among them."""
    assert not install_ids.why_not(submit.HUB_IDS["team"],
                                   submit.HUB_IDS["models"])
    assert set(submit.OWN_IDS) == {*submit.MODEL_ABBR, submit.PLAIN}
    for mid in submit.OWN_IDS.values():
        team, model = mid.split("-")
        assert team == submit.OWN_TEAM and len(model) <= 16
        assert len(model + submit.MODIFIED_EXPORT) <= 16
    assert LOCS

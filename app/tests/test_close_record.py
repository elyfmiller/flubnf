"""A cleared ledger and a deleted workroot (lane 11 F2 and F3).

  * each run keeps a copy of its ledger row in its folder (close.json),
    written when the row closes or its outcome changes, and by Clear
    ledger before it removes the row; Output, the run page and Storage
    read it once the row is gone, so a cleared ledger changes neither
    which file Output shows nor what a run's page says of how it ended
    (lane 11's test_clear_ledger_research_and_names, inverted); a run with
    neither row nor record still counts as complete, never incomplete for
    want of a record;
  * a workroot that holds the only copy of a week's forecast (no archive
    folder holds it, or the archive holds another run than the one the
    hub's file matches) is marked so in Storage and in its Delete
    confirmation, and Delete all leaves it out unless deleted on its own
    row.
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core import archive_record as AR                      # noqa: E402
from app.core import submitted as SUB                          # noqa: E402
from app.core.runs import (CLOSE_RECORD, Ledger, RunSpec,      # noqa: E402
                           read_close_record, run_order, run_row,
                           write_close_record)
from app.ui import pipeline as P                               # noqa: E402
from app.ui import shared as ui_shared                         # noqa: E402
from app.ui.routes import output as O                          # noqa: E402

from test_submitted_record import (                            # noqa: E402
    A28, E27, F9, GH, MOD, OR, R28, _csv, _df, _publish, _runfile, _shown,
    _stored, client, root)                                     # noqa: F401
from test_update_data_restore import hub                       # noqa: E402,F401


def _two_runs(root):  # noqa: F811
    """Round 2026-11-28, no archive folder: a, whole, then b, which dropped
    a location from its Oracle SIHRS file (a failed fit: partial)."""
    files = {m: _runfile(E27, R28, m) for m in (OR, GH)}
    a = _stored(root, R28, files)
    b = _stored(root, R28, files, status="partial",
                outcome={"submission_dropped": {OR + MOD: ["Ohio"]},
                         "pf_failures": {"Ohio_r0": "the fit diverged"}})
    return a, b


def _clear(flash: bool = False):
    """Storage's Clear ledger, as its dialog posts it: the count it saw.
    The page it returns to (its flash shown, so no later page shows it);
    with `flash`, that page's words."""
    n = len(Ledger().rows(100_000))
    r = client.post("/runs/clear", data={"confirm": str(n)},
                    follow_redirects=False)
    ui_shared._invalidate_scans()
    page = _flash_after(r)
    return page if flash else None


def _changed(b: bytes) -> bytes:
    """A run file with its first value moved: no hub file matches it."""
    df = _df(b)
    df.loc[df.index[0], "value"] = str(float(df["value"].iloc[0]) + 1.0)
    return _csv(df)


def _flash_after(r) -> str:
    """The page a post redirects to, with its flash."""
    assert r.status_code in (302, 303), r.status_code
    return " ".join(client.get(r.headers["location"]).text.split())


def _storage_row(page: str, wid: str) -> str:
    """One workroot's row of the Storage page (data-wid, to its </div>)."""
    i = page.index(f'data-wid="{wid}"')
    return page[i:page.index("</div>", i)]


def _page(rid) -> str:
    return " ".join(client.get(f"/runs/{rid}").text.split())


# ------------------------------------------------------ the close record

def test_the_close_record_is_the_row_as_it_stands(root):  # noqa: F811
    """close_run writes it, the archive's answer (update_outcome) rewrites
    it; it is the row in Ledger.row's shape, read back as such."""
    a, _b = _two_runs(root)
    led = Ledger()
    rec = json.loads((a / CLOSE_RECORD).read_text(encoding="utf-8"))
    assert rec == led.row(a.name)
    assert [p.name for p in a.iterdir() if p.name.startswith(CLOSE_RECORD)] \
        == [CLOSE_RECORD]
    led.update_outcome(a.name, {"archived": "kept: the hub's files match"})
    got = read_close_record(a)
    assert got == {**led.row(a.name), "from_close_record": True}
    assert json.loads(got["outcome"])["archived"] == \
        "kept: the hub's files match"
    # the ledger's row wins while it is there
    assert run_row(a.name) == led.row(a.name)
    assert "from_close_record" not in run_row(a.name)


def test_a_close_record_goes_only_into_its_own_runs_folder(
        root, tmp_path, monkeypatch):  # noqa: F811
    """Never into a folder named for another run, a relative path or a
    missing folder; a record naming another run, or unreadable, is not
    read."""
    a, b = _two_runs(root)
    row = Ledger().row(a.name)
    assert not write_close_record(row, b)
    monkeypatch.chdir(root)              # the relative path is a folder
    assert (Path("workroots") / a.name).is_dir()
    assert not write_close_record(row, Path("workroots") / a.name)
    assert not write_close_record(row, tmp_path / "gone" / a.name)
    assert not write_close_record({}, a)
    assert json.loads((b / CLOSE_RECORD).read_text())["run_id"] == b.name
    (b / CLOSE_RECORD).write_text(json.dumps(row))   # a's row in b's folder
    assert read_close_record(b) is None
    (b / CLOSE_RECORD).write_text("{not json")
    assert read_close_record(b) is None
    (b / CLOSE_RECORD).unlink()
    assert read_close_record(b) is None
    # a row whose workroot column names no folder of its run writes nothing
    led = Ledger()
    rid = led.open_run(RunSpec(engine="all", forecast_date=A28),
                       Path("pending"), {})
    led.close_run(rid, "error", {"error": "setup failed"})
    assert not (root / "workroots" / rid).exists()


def test_clear_ledger_writes_each_runs_record_before_it_removes_the_row(
        root):  # noqa: F811
    """A run closed before the close record existed has none: Clear ledger
    writes it from the row, then removes the row; the flash says the
    workroots keep a copy of their rows."""
    a, b = _two_runs(root)
    for w in (a, b):
        (w / CLOSE_RECORD).unlink()
    rows = {w.name: Ledger().row(w.name) for w in (a, b)}
    flash = _clear(flash=True)
    assert "Cleared 2 ledger rows." in flash
    assert "2 runs keep a copy of their row in their folder." in flash
    assert "no record" not in flash
    assert Ledger().rows(10) == []
    for w in (a, b):
        assert read_close_record(w) == {**rows[w.name],
                                        "from_close_record": True}


def test_deleting_a_row_keeps_its_record_first(root):  # noqa: F811
    """Ledger.delete_runs, called on its own, writes each run's record
    before it removes the row, as Clear ledger does."""
    a, _b = _two_runs(root)
    row = Ledger().row(a.name)
    (a / CLOSE_RECORD).unlink()
    assert Ledger().delete_runs([a.name]) == 1
    assert read_close_record(a) == {**row, "from_close_record": True}


def test_the_record_goes_into_this_states_folder_whatever_the_row_names(
        root, tmp_path):  # noqa: F811
    """A row's workroot column can say 'pending' (a console from before it
    was set) or name a folder of another copy of the state (a state
    copied, moved or restored keeps its paths): the record still goes into
    the run's folder in this state, and never into the other copy. A run
    whose folder is gone keeps none, and the flash counts each."""
    a, b = _two_runs(root)
    other = tmp_path / "other-copy" / "workroots" / a.name
    other.mkdir(parents=True)
    led = Ledger()
    led._db.execute("UPDATE runs SET workroot=? WHERE run_id=?",
                    (str(other), a.name))
    led._db.execute("UPDATE runs SET workroot=? WHERE run_id=?",
                    ("pending", b.name))
    led._db.commit()
    for w in (a, b):
        (w / CLOSE_RECORD).unlink()
    rows = {w.name: led.row(w.name) for w in (a, b)}
    gone = led.open_run(RunSpec(engine="all", forecast_date=A28),
                        Path("pending"), {})
    led.close_run(gone, "error", {"error": "setup failed"})
    assert not (root / "workroots" / gone).exists()
    flash = _clear(flash=True)
    assert "Cleared 3 ledger rows." in flash
    assert ("2 runs keep a copy of their row in their folder. 1 run with "
            "no folder keeps no record.") in flash
    for w in (a, b):
        assert read_close_record(w) == {**rows[w.name],
                                        "from_close_record": True}
    assert list(other.iterdir()) == []
    # the archive's later answer goes to the record the same way
    Ledger().update_outcome(a.name, {"archived": "kept"})
    assert json.loads(read_close_record(a)["outcome"])["archived"] == "kept"
    assert list(other.iterdir()) == []


def test_same_second_runs_keep_their_order_once_cleared(root):  # noqa: F811
    """An id carries only its start second; the order of runs that share
    one comes from the ledger, then from their records' start times."""
    a, b = _two_runs(root)
    path = Ledger().path
    before = run_order(path, [a.name, b.name])
    _clear()
    after = run_order(path, [a.name, b.name])
    assert after == {w.name: (before[w.name][0], 0) for w in (a, b)}
    assert after[a.name] < after[b.name]
    (b / CLOSE_RECORD).unlink()
    assert run_order(path, [a.name, b.name]) == {a.name: after[a.name]}


# ------------------------------------------- Output after Clear ledger

def test_clear_ledger_keeps_which_file_output_shows(root):  # noqa: F811
    """Lane 11's test_clear_ledger_research_and_names, inverted: b's
    Oracle SIHRS file is incomplete, so Output shows a's there and b's
    Groundhog file; after Clear ledger it still does, and each run page's
    notice says what it said (it said nothing of b once the row went, and
    Output showed b's partial file as complete)."""
    a, b = _two_runs(root)
    before = _shown(A28)
    assert before == {OR + MOD: a.name, GH + MOD: b.name}
    files = {e["dir"]: e["complete"] for d in O.forecast_dates()[0]
             if d["asof"] == A28 for e in d["files"] + d["modified"]}
    sup = {w.name: O.run_supersession(w.name) for w in (a, b)}
    assert sup[b.name]["shown"] == [GH + MOD]
    # the run that stands for the week (no archive folder): a, the whole
    # one, not b, the newer partial one
    assert {k: w.name for k, (w, _s) in O._week_runs().items()} == {
        A28: a.name}
    _clear()
    assert {k: w.name for k, (w, _s) in O._week_runs().items()} == {
        A28: a.name}
    assert _shown(A28) == before
    assert {e["dir"]: e["complete"] for d in O.forecast_dates()[0]
            if d["asof"] == A28 for e in d["files"] + d["modified"]} == files
    assert {w.name: O.run_supersession(w.name) for w in (a, b)} == sup


def test_a_run_with_neither_row_nor_record_still_counts_complete(
        root):  # noqa: F811
    """Never incomplete for want of a record (lane 11's
    test_interim_fix_all_incomplete_loses_whole_set_rule): with both rows
    and both records gone, each file counts as complete, and Output shows
    the newer run's, as before the close record."""
    a, b = _two_runs(root)
    _clear()
    for w in (a, b):
        (w / CLOSE_RECORD).unlink()
    assert _shown(A28) == {OR + MOD: b.name, GH + MOD: b.name}


def test_a_cleared_runs_page_keeps_its_status_and_notes(root):  # noqa: F811
    """The run page reads the close record once the row is gone: the same
    page, status badge, failed fits and notice included, plus a line that
    says where it reads them from."""
    a, b = _two_runs(root)
    before = {w.name: _page(w.name) for w in (a, b)}
    assert "Ohio_r0" in before[b.name] and "partial" in before[b.name]
    assert 'id="run-close-record"' not in before[b.name]
    _clear()
    note = ('<p class="hint" id="run-close-record">This run has no ledger '
            "row: this page reads the copy of its row kept in the run's "
            "folder.</p>")
    for w in (a, b):
        after = _page(w.name)
        assert note in after
        assert after.replace(note + " ", "") == before[w.name]


def test_storage_reads_a_cleared_runs_record(root):  # noqa: F811
    """Storage's row for a cleared run keeps its name and status badge;
    its Delete no longer says a ledger row stays, but that nothing records
    the run once its folder goes."""
    a, b = _two_runs(root)
    P._archive_run(a, A28)               # nothing here is an only copy
    page = " ".join(client.get("/storage").text.split())
    rb = _storage_row(page, b.name)
    assert "The ledger row stays and shows a dash for disk use." in rb
    _clear()
    page2 = " ".join(client.get("/storage").text.split())
    rb2 = _storage_row(page2, b.name)
    assert ">partial<" in rb2 or "partial</" in rb2
    assert "unrecorded" not in rb2
    assert "The ledger row stays" not in rb2
    assert ("It has no ledger row: nothing records the run once the "
            "folder goes.") in rb2
    # the Clear dialog says what a cleared row leaves behind
    assert "Each run keeps a copy of its ' +'row in its folder" in page
    assert "run pages ' +'keep their status and notes" in page
    # b's own Delete: its flash no longer says a ledger row remains
    r = client.post("/storage/delete", data={"kind": "workroot",
                                             "ident": b.name,
                                             "confirm": b.name},
                    follow_redirects=False)
    flash = _flash_after(r)
    assert "It had no ledger row, so nothing records the run now." in flash
    assert "Its ledger row remains" not in flash


def test_update_datas_restore_counts_a_cleared_run_as_it_ran(
        hub, root):  # noqa: F811
    """Update data's restore (archive_submitted) after Clear ledger judges
    the run the hub's files match by its record, as with the row, and the
    archive's answer goes into the record; with neither row nor record,
    complete once both files are there, never incomplete for want of a
    record."""
    src, clone = hub
    a = _stored(root, R28, {m: _runfile(E27, R28, m) for m in (OR, GH)})
    _publish(src, R28, {m: _runfile(E27, R28, m) for m in (OR, GH)}, clone)
    assert SUB.refresh()["ok"]
    _clear()
    said = [f"archive {A28} now holds {a.name}, the run the hub's files "
            "match (it had no folder)"]
    assert P.archive_submitted() == said
    assert AR.read_record(root / "archive" / A28)["complete"] is True
    assert json.loads(read_close_record(a)["outcome"])["archived"] == \
        str(root / "archive" / A28)
    # neither row nor record
    shutil.rmtree(root / "archive" / A28)
    (a / CLOSE_RECORD).unlink()
    ui_shared._invalidate_scans()
    assert P.archive_submitted() == said
    assert AR.read_record(root / "archive" / A28)["complete"] is True


# ------------------------------------------- the only copy of a week

def test_delete_all_leaves_out_the_only_copy_of_a_week(root):  # noqa: F811
    """No archive folder holds week 2026-11-21: a, the run that stands for
    it, is the only copy of its forecast. Storage marks it, its Delete
    says so, and Delete all deletes b alone; a goes only on its own
    row."""
    a, b = _two_runs(root)
    assert O.only_copies() == {a.name: A28}
    page = " ".join(client.get("/storage").text.split())
    ra, rb = _storage_row(page, a.name), _storage_row(page, b.name)
    assert "only copy of week 2026-11-21" in ra
    assert ("Only copy of week 2026-11-21: no archive folder holds this "
            "run&#39;s files and report.") in ra
    assert "only copy" not in rb.lower()
    assert 'data-count="1"' in page and 'data-kept="1"' in page
    assert 'data-kept-weeks="2026-11-21"' in page
    assert "not running or the only copy of a week (" in page
    # the count of every workroot is stale: refused, nothing deleted
    r = client.post("/storage/clear-workroots", data={"confirm": "2"},
                    follow_redirects=False)
    assert "Not deleted: the storage panel changed" in _flash_after(r)
    assert a.is_dir() and b.is_dir()
    r = client.post("/storage/clear-workroots", data={"confirm": "1"},
                    follow_redirects=False)
    flash = _flash_after(r)
    assert "Deleted 1 run workroot" in flash
    assert ("Left out: the only copy of week 2026-11-21; delete each on its "
            "own row.") in flash
    assert a.is_dir() and not b.exists()
    # nothing left for Delete all; a's own Delete still deletes it
    r = client.post("/storage/clear-workroots", data={"confirm": "1"},
                    follow_redirects=False)
    assert ("Nothing to delete: no run workroots on disk apart from those "
            "that hold the only copy of a week&#39;s forecast.") \
        in _flash_after(r)
    assert a.is_dir()
    r = client.post("/storage/delete", data={"kind": "workroot",
                                             "ident": a.name,
                                             "confirm": a.name},
                    follow_redirects=False)
    assert "Deleted the workroot" in _flash_after(r)
    assert not a.exists()


def test_an_archived_week_has_no_only_copy(root):  # noqa: F811
    """Once the archive holds the week's run, no workroot is the only copy
    and Delete all takes both."""
    a, b = _two_runs(root)
    P._archive_run(a, A28)
    ui_shared._invalidate_scans()
    assert O.only_copies() == {}
    page = " ".join(client.get("/storage").text.split())
    assert "only copy of week 2026" not in page.lower()
    assert 'data-count="2"' in page and 'data-kept="0"' in page
    assert "or the only copy of a week" not in page
    r = client.post("/storage/clear-workroots", data={"confirm": "2"},
                    follow_redirects=False)
    assert "Deleted 2 run workroots" in _flash_after(r)
    assert not a.exists() and not b.exists()


def test_the_run_the_hubs_file_matches_is_an_only_copy_when_the_archive_holds_another(  # noqa: E501
        hub, root):  # noqa: F811
    """The archive holds b (archived before the hub's files came); the
    hub's files match a, whose workroot is then the only copy of the run
    submitted. b's is not: the archive holds b."""
    src, clone = hub
    a = _stored(root, R28, {m: _runfile(E27, R28, m) for m in (OR, GH)})
    b = _stored(root, R28, {m: _runfile(F9, R28, m) for m in (OR, GH)})
    P._archive_run(b, A28)
    ui_shared._invalidate_scans()
    assert O.only_copies() == {}
    _publish(src, R28, {m: _runfile(E27, R28, m) for m in (OR, GH)}, clone)
    assert SUB.refresh()["ok"]
    assert SUB.rank(A28, a.name) == 2
    assert O.only_copies() == {a.name: A28}


def test_a_run_one_hub_file_matches_is_no_only_copy_beside_one_both_match(
        hub, root):  # noqa: F811
    """The hub's two files match a; b's Groundhog file is the same file, so
    one matches b. Only a is the only copy of what was submitted: with no
    archive folder a stands for the week, and once the archive holds a,
    no workroot is an only copy. Were the archive to hold b, a would
    be."""
    src, clone = hub
    a = _stored(root, R28, {m: _runfile(E27, R28, m) for m in (OR, GH)})
    b = _stored(root, R28, {m: _runfile(F9, R28, m) for m in (OR, GH)})
    _publish(src, R28, {m: _runfile(E27, R28, m) for m in (OR, GH)}, clone)
    assert SUB.refresh()["ok"]
    assert (SUB.rank(A28, a.name), SUB.rank(A28, b.name)) == (2, 1)
    assert O.only_copies() == {a.name: A28}
    P._archive_run(a, A28)
    ui_shared._invalidate_scans()
    assert O.only_copies() == {}
    page = " ".join(client.get("/storage").text.split())
    assert "only copy of week 2026" not in page.lower()
    shutil.rmtree(root / "archive" / A28)
    P._archive_run(b, A28)
    ui_shared._invalidate_scans()
    assert O.only_copies() == {a.name: A28}


def test_delete_all_deletes_nothing_when_the_only_copies_cannot_be_read(
        root, monkeypatch):  # noqa: F811
    """The page still lists every workroot; Delete all refuses rather than
    delete a folder it cannot tell is an only copy."""
    a, b = _two_runs(root)
    P._archive_run(a, A28)
    ui_shared._invalidate_scans()

    def unreadable(**_kw):
        raise OSError("unreadable")
    monkeypatch.setattr(O, "only_copies", unreadable)
    page = " ".join(client.get("/storage").text.split())
    assert 'data-count="2"' in page
    r = client.post("/storage/clear-workroots", data={"confirm": "2"},
                    follow_redirects=False)
    assert ("Not deleted: which workroots hold the only copy of a "
            "week&#39;s forecast could not be read (OSError).") \
        in _flash_after(r)
    assert a.is_dir() and b.is_dir()


def test_delete_all_deletes_nothing_when_the_hubs_record_cannot_be_read(
        root):  # noqa: F811
    """A submitted record that is there but cannot be read could hide the
    run the hub's files match: Delete all refuses; the page still lists
    every workroot."""
    a, b = _two_runs(root)
    P._archive_run(a, A28)
    SUB.record_path().write_text("{not json", encoding="utf-8")
    ui_shared._invalidate_scans()
    page = " ".join(client.get("/storage").text.split())
    assert 'data-count="2"' in page
    r = client.post("/storage/clear-workroots", data={"confirm": "2"},
                    follow_redirects=False)
    assert ("Not deleted: which workroots hold the only copy of a "
            "week&#39;s forecast could not be read (ValueError).") \
        in _flash_after(r)
    assert a.is_dir() and b.is_dir()
    SUB.record_path().unlink()
    r = client.post("/storage/clear-workroots", data={"confirm": "2"},
                    follow_redirects=False)
    assert "Deleted 2 run workroots" in _flash_after(r)


def test_each_hub_file_keeps_its_only_copy_when_two_runs_split_them(
        hub, root):  # noqa: F811
    """The hub's Oracle SIHRS file matches h alone and its Groundhog file a
    alone (the record's "split"); the archive holds h. a is then the only
    copy of the Groundhog file the hub holds, whatever the ranks say."""
    src, clone = hub
    # f9f105's and e27e6e's Groundhog files are the same file: h's gets one
    # value of its own, so a alone matches the hub's
    gh = _df(_runfile(F9, R28, GH))
    gh.loc[gh.index[0], "value"] = str(float(gh["value"].iloc[0]) + 1.0)
    h = _stored(root, R28, {OR: _runfile(F9, R28, OR), GH: _csv(gh)})
    a = _stored(root, R28, {m: _runfile(E27, R28, m) for m in (OR, GH)})
    _publish(src, R28, {OR: _runfile(F9, R28, OR),
                        GH: _runfile(E27, R28, GH)}, clone)
    assert SUB.refresh()["ok"]
    files = SUB.week(A28)["files"]
    assert (files[OR]["runs"], files[GH]["runs"]) == ([h.name], [a.name])
    assert (SUB.rank(A28, h.name), SUB.rank(A28, a.name)) == (1, 1)
    P._archive_run(h, A28)
    ui_shared._invalidate_scans()
    assert O.only_copies() == {a.name: A28}


def test_the_only_copy_kept_is_a_run_the_archive_can_hold(
        hub, root):  # noqa: F811
    """Two runs match both of the hub's files; the newer is a research run,
    which the archive never holds. The archive holds a third run that
    matches neither. The run Delete all leaves is the one the archive can
    hold."""
    src, clone = hub
    files = {m: _runfile(E27, R28, m) for m in (OR, GH)}
    x = _stored(root, R28, {m: _changed(files[m]) for m in (OR, GH)})
    n = _stored(root, R28, files)
    r = _stored(root, R28, files, research=True)
    P._archive_run(x, A28)
    _publish(src, R28, files, clone)
    assert SUB.refresh()["ok"]
    assert [SUB.rank(A28, w.name) for w in (x, n, r)] == [0, 2, 2]
    ui_shared._invalidate_scans()
    assert O.only_copies() == {n.name: A28}


def test_a_dataset_run_is_never_a_weeks_only_copy(hub, root):  # noqa: F811
    """A run on your own data whose files happen to equal the hub's is not
    what was submitted: the archive holds a run that matches nothing, and
    no workroot is an only copy."""
    src, clone = hub
    files = {m: _runfile(E27, R28, m) for m in (OR, GH)}
    x = _stored(root, R28, {m: _changed(files[m]) for m in (OR, GH)})
    d = _stored(root, R28, files, dataset=True)
    P._archive_run(x, A28)
    _publish(src, R28, files, clone)
    assert SUB.refresh()["ok"]
    assert all(d.name in f["runs"] for f in SUB.week(A28)["files"].values())
    ui_shared._invalidate_scans()
    assert O.only_copies() == {}


def test_a_run_with_no_row_or_record_is_never_passed_over_as_incomplete(
        root):  # noqa: F811
    """b's row deleted and its record gone, a's row kept: nothing says b
    dropped a location, so both its files count complete and Output shows
    b's, the newer, for both folders."""
    a, b = _two_runs(root)
    assert Ledger().delete_runs([b.name]) == 1
    (b / CLOSE_RECORD).unlink()
    ui_shared._invalidate_scans()
    assert _shown(A28) == {OR + MOD: b.name, GH + MOD: b.name}


def test_update_datas_restore_keeps_a_cleared_partial_run_incomplete(
        hub, root):  # noqa: F811
    """The run the hub's files match dropped a location (its record says
    so): archived after Clear ledger, its folder is marked incomplete, as
    with its row."""
    src, clone = hub
    files = {m: _runfile(E27, R28, m) for m in (OR, GH)}
    b = _stored(root, R28, files, status="partial",
                outcome={"submission_dropped": {OR + MOD: ["Ohio"]}})
    _publish(src, R28, files, clone)
    assert SUB.refresh()["ok"]
    _clear()
    assert P.archive_submitted() == [
        f"archive {A28} now holds {b.name}, the run the hub's files match "
        "(it had no folder)"]
    assert AR.read_record(root / "archive" / A28)["complete"] is False


def test_a_cleared_runs_name_data_source_and_set_aside_weeks(
        root):  # noqa: F811
    """A run's name (the week its data ran through), its data-source line
    and its set-aside weeks come from its outcome: after Clear ledger,
    from its record."""
    from app.core import missing as M
    w = _stored(root, R28, {m: _runfile(E27, R28, m) for m in (OR, GH)},
                outcome={"data_source": {"kind": "live",
                                         "newest_week": "2026-11-14"},
                         "data_flags": {"pf": [{
                             "location": "Ohio", "week": "2026-11-14",
                             "rule": M.SET_ASIDE_RULE}]}})
    spec = Ledger().row(w.name)["spec"]

    def read():
        return (ui_shared._run_name(w.name, spec),
                ui_shared._run_aside(w.name), O._run_data_source(w.name))
    before = read()
    assert before[0]["data_through"] == "2026-11-14"
    assert before[1] == {"pf": {"Ohio": ["2026-11-14"]}}
    assert before[2] == "live target-data through 2026-11-14"
    _clear()
    assert read() == before


def test_the_archived_rounds_digest_reads_a_cleared_runs_record(
        root):  # noqa: F811
    """Home's archived round names its settings digest from the run's spec:
    the row's, else its record's, before the archive folder's own copies
    (here an older folder with neither)."""
    from app.ui import forecast_aids as FA
    a, _b = _two_runs(root)
    P._archive_run(a, A28)
    arch = root / "archive" / A28
    before = FA.archived_round()
    assert before and before["digest"]
    res = json.loads((arch / "results.json").read_text())
    res.pop("spec", None)
    (arch / "results.json").write_text(json.dumps(res))
    (arch / "knobs.json").unlink(missing_ok=True)
    assert FA.archived_round() == before
    _clear()
    assert FA.archived_round() == before


def test_a_cleared_run_can_be_re_run_from_its_record(
        root, monkeypatch):  # noqa: F811
    """The run page's Re-run reads the spec from the record once the row is
    gone: it gets past "settings were not recorded" (here it stops at the
    model settings, so no run starts)."""
    from app.ui import state as ui_state
    from app.ui.routes import forecast as F
    a, _b = _two_runs(root)
    _clear()

    def stop(*_a, **_k):
        raise ValueError("stop here")
    monkeypatch.setattr(F, "_run_extra", stop)
    r = client.post(f"/runs/{a.name}/rerun", follow_redirects=False)
    assert r.status_code in (302, 303)
    flash = str(ui_state._status.get("flash") or "")
    ui_state._status["flash"] = None
    assert flash == "Not re-run: its recorded model settings are unreadable."

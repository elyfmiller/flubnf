"""Run pages and Output say which file is whose (lane 11 F1 with N2, lane
11 N1, lane 05 F1's app half, lane 07 N2's words, lane 10 M2's glossary
line).

  * a run page judges every folder the run wrote, -modified ones
    included: "Output shows N of this run's M files" when Output shows
    some of them, naming the run whose file Output shows for each of the
    others; a run Output shows none of names the run, or each folder's
    run, it shows instead; a run that wrote no file names the run Output
    shows, -modified included;
  * a hub-named file from a run made with modified settings (the hub names
    by override) is marked so on Output and, where the title does not
    say it, on its run page;
  * a -modified file's contents are checked as the hub checks a file,
    under its hub name, and the badge says the name is not a hub name;
  * a file the hub's file matches (the submitted record) says what the
    hub holds of it, on Output and its run's page: how many of its
    locations, and the horizons left out;
  * the weekly report calls each file "this run's file", never the
    submitted one; Output's "i" and the Methods glossary no longer call a
    -modified file "not for the hub".
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core import archive_record as AR                      # noqa: E402
from app.core import hubcheck                                  # noqa: E402
from app.core import submit                                    # noqa: E402
from app.core import submitted as SUB                          # noqa: E402
from app.core.runs import CLOSE_RECORD, Ledger, RunSpec        # noqa: E402
from app.ui import shared as ui_shared                         # noqa: E402
from app.ui.routes import output as O                          # noqa: E402

from test_submitted_record import (                            # noqa: E402
    A07, A28, B8, E5, E27, F9, GH, MOD, OR, R07, R28, _csv, _df, _hubfile,
    _publish, _runfile, _shown, _stored, client, root)         # noqa: F401
from test_update_data_restore import hub                       # noqa: E402,F401


def _sup_html(rid) -> str:
    """The run page's notice of which run's files Output shows."""
    page = " ".join(client.get(f"/runs/{rid}").text.split())
    return page.split('id="run-supersession">', 1)[1].split(
        "</div> </div>", 1)[0] if 'id="run-supersession">' in page else ""


def _split(root, hub):  # noqa: F811
    """Round 2026-11-28 split: the hub's Oracle file matches a, its
    Groundhog file b (made later), and c, made first, matches neither."""
    src, clone = hub
    c = _stored(root, R28, {m: _runfile(E5, R07, m) for m in (OR, GH)})
    a = _stored(root, R28, {OR: _runfile(E27, R28, OR),
                            GH: _runfile(E5, R07, GH)})
    b = _stored(root, R28, {OR: _runfile(F9, R28, OR),
                            GH: _runfile(E27, R28, GH)})
    return src, clone, a, b, c


# --------------------------------------------------- which file is whose

def test_a_run_output_shows_in_part_says_how_many_and_whose(
        hub, root):  # noqa: F811
    """Lane 11's test_subset_shown_still_says_all, inverted: Output shows
    one of a run's two -modified files, and the run page says so and
    names the run whose file Output shows for the other folder. Before
    the hub's files, step 9's rule shows the newest run's -modified
    files, and the older runs' pages name it (they said nothing: the
    notice read hub-named folders only)."""
    src, clone, a, b, c = _split(root, hub)
    assert _shown(A28) == {OR + MOD: b.name, GH + MOD: b.name}
    for w in (a, c):
        sup = O.run_supersession(w.name)
        assert sup["mine"] == [OR + MOD, GH + MOD] and sup["shown"] == []
        assert sup["by"] == b.name
        assert [o["run_id"] for o in sup["others"]] == [b.name, b.name]
        html = _sup_html(w.name)
        assert "Superseded." in html
        assert f"Output shows run {O._run_when(b.name)} instead." in html
        assert f'href="/runs/{b.name}"' in html
    assert "Output shows this run&#39;s files." in _sup_html(b.name)
    # the hub's files come: Oracle is a's, Groundhog b's
    _publish(src, R28, {OR: _runfile(E27, R28, OR),
                        GH: _runfile(E27, R28, GH)}, clone)
    assert SUB.refresh()["flagged"] == [(R28, "split")]
    assert _shown(A28) == {OR + MOD: a.name, GH + MOD: b.name}
    sa = O.run_supersession(a.name)
    assert sa["mine"] == [OR + MOD, GH + MOD]
    assert sa["shown"] == [OR + MOD]
    assert sa["others"] == [{"dir": GH + MOD, "run_id": b.name,
                             "when": O._run_when(b.name), "hub": True}]
    assert sa["by"] == b.name
    html = _sup_html(a.name)
    assert ("Output shows 1 of this run&#39;s 2 files: the "
            f"{GH}{MOD} file there is from run {O._run_when(b.name)}, "
            "which the hub&#39;s file matches.") in html
    assert "Output shows this run&#39;s files." not in html
    assert "Superseded." not in html and "submitted" not in html
    assert f'href="/output#fc-{A28}"' in html
    assert f'href="/runs/{b.name}"' in html
    # b's page the other way round
    hb = _sup_html(b.name)
    assert ("Output shows 1 of this run&#39;s 2 files: the "
            f"{OR}{MOD} file there is from run {O._run_when(a.name)}, "
            "which the hub&#39;s file matches.") in hb


def test_each_folder_names_its_own_run_when_they_differ(
        hub, root):  # noqa: F811
    """A run Output shows none of, whose two folders Output fills from two
    other runs, names each folder's run and links both."""
    src, clone, a, b, c = _split(root, hub)
    _publish(src, R28, {OR: _runfile(E27, R28, OR),
                        GH: _runfile(E27, R28, GH)}, clone)
    assert SUB.refresh()["ok"]
    sup = O.run_supersession(c.name)
    assert sup["shown"] == [] and sup["by"] == ""
    assert [(o["dir"], o["run_id"]) for o in sup["others"]] == [
        (OR + MOD, a.name), (GH + MOD, b.name)]
    html = _sup_html(c.name)
    # Output passes c over for the runs the hub's files match, which came
    # after nothing: "Not on Output", never "Superseded" (review L1)
    assert "Not on Output." in html and "Superseded." not in html
    assert ("Output shows other runs&#39; files instead: the "
            f"{OR}{MOD} file there is from run {O._run_when(a.name)}, "
            "which the hub&#39;s file matches; the "
            f"{GH}{MOD} file there is from run {O._run_when(b.name)}, "
            "which the hub&#39;s file matches.") in html
    assert html.count('class="btn quiet" href="/runs/') == 2


def test_a_run_with_no_file_names_the_modified_run_output_shows(root):  # noqa: F811
    """A failed run wrote no file; Output shows only -modified files for
    its date (every round since 11-07): its page names that run (it said
    nothing: the notice read hub-named folders only)."""
    import time
    time.sleep(1.05)
    led = Ledger()
    bad = root / "workroots" / led.open_run(
        RunSpec(engine="all", forecast_date=A28, locations=["Ohio"]),
        Path("pending"), {})
    bad.mkdir(parents=True)
    led.set_workroot(bad.name, bad)
    led.close_run(bad.name, "failed", {"error": "boom"})
    ok = _stored(root, R28, {m: _runfile(E27, R28, m) for m in (OR, GH)})
    sup = O.run_supersession(bad.name)
    assert sup["mine"] == [] and sup["by"] == ok.name
    html = _sup_html(bad.name)
    assert "Superseded." in html and f'href="/runs/{ok.name}"' in html
    # hub-named files first, as before
    hubs = _stored(root, R28, {m: _runfile(E27, R28, m) for m in (OR, GH)},
                   suffix="")
    assert O.run_supersession(bad.name)["by"] == hubs.name


def test_a_modified_runs_page_still_names_the_hub_named_files_run(root):  # noqa: F811
    """A run that wrote -modified files only, beside hub-named files from
    another run (rounds 10-17 to 10-31 on the state): its page still says
    whose the hub-named files are, as it did before it read every folder;
    a run that wrote hub-named files is not told about -modified ones."""
    h = _stored(root, R28, {m: _runfile(E27, R28, m) for m in (OR, GH)},
                suffix="")
    m = _stored(root, R28, {k: _runfile(E27, R28, k) for k in (OR, GH)})
    sup = O.run_supersession(m.name)
    assert sup["shown"] == [OR + MOD, GH + MOD] and sup["others"] == []
    assert sup["also"] == [{"dir": "", "run_id": h.name,
                            "when": O._run_when(h.name)}]
    html = _sup_html(m.name)
    assert ("Output shows this run&#39;s files; the hub-named files there "
            f"are from run {O._run_when(h.name)}.") in html
    assert O.run_supersession(h.name)["also"] == []
    assert "Output shows this run&#39;s files." in _sup_html(h.name)
    # a later -modified run Output passes over names both
    n = _stored(root, R28, {k: _runfile(E5, R07, k) for k in (OR, GH)},
                status="ok", outcome={"submission_dropped": {
                    OR + MOD: {"01": "x"}, GH + MOD: {"01": "x"}}})
    assert O.run_supersession(n.name)["by"] == m.name
    html = _sup_html(n.name)
    assert (f"Output shows run {O._run_when(m.name)} instead; the "
            "hub-named files there are from run "
            f"{O._run_when(h.name)}.") in html


def test_an_archived_runs_file_of_unknown_run_is_named_so(root):  # noqa: F811
    """An archive folder without a record holds the file Output shows for
    one of a run's folders: that folder is said to be an archived run's,
    with no button."""
    a = _stored(root, R28, {m: _runfile(E5, R07, m) for m in (OR, GH)})
    d = root / "archive" / A28 / "submission" / (OR + MOD)
    d.mkdir(parents=True)
    (d / f"{R28}-{OR}{MOD}.csv").write_bytes(_runfile(E27, R28, OR))
    (root / "archive" / A28 / "results.json").write_text(json.dumps(
        {"forecast_date": A28, "spec": json.loads(
            (a / "results.json").read_text())["spec"]}))
    ui_shared._invalidate_scans()
    # the archive's file is complete and newer than nothing: it wins the
    # Oracle folder only when a's is incomplete
    led = Ledger()
    led.close_run(a.name, "ok", {"oracle": "flusurv@12345678",
                                 "submission_dropped": {
                                     OR + MOD: {"01": "dropped"}}})
    ui_shared._invalidate_scans()
    sup = O.run_supersession(a.name)
    assert sup["shown"] == [GH + MOD], sup
    assert sup["others"] == [{"dir": OR + MOD, "run_id": "", "when": "",
                              "hub": False}]
    assert sup["by"] == ""
    html = _sup_html(a.name)
    assert (f"the {OR}{MOD} file there is an archived run&#39;s.") in html
    assert 'href="/runs/"' not in html


# ------------------------------------------ the override's hub-named files

def _override(root, asof=A28, reason="a test reason"):  # noqa: F811
    """A closed run made with modified settings and exported under the hub
    names by override (no -modified folder)."""
    import time
    time.sleep(1.05)
    led = Ledger()
    spec = RunSpec(engine="all", forecast_date=asof, locations=["Ohio"],
                   extra={"mode": "realtime", "knobs": {"oracle.w": 0.25},
                          "knobs_override": reason})
    rid = led.open_run(spec, Path("pending"), {})
    w = root / "workroots" / rid
    for m in (OR, GH):
        d = w / "submission" / m
        d.mkdir(parents=True)
        (d / f"{R28}-{m}.csv").write_bytes(_runfile(E27, R28, m))
    (w / "results.json").write_text(json.dumps(
        {"forecast_date": asof, "spec": spec.to_json(), "models": {}}))
    (w / "report.html").write_text("")
    led.set_workroot(rid, w)
    led.close_run(rid, "ok", {})
    ui_shared._invalidate_scans()
    return w, spec


def test_an_override_runs_hub_named_files_are_marked(root):  # noqa: F811
    """Lane 11's test_override_run_hub_files_carry_no_modified_mark,
    inverted: Output marks the hub-named files of a run made with
    modified settings, and a shipped run's stay unmarked."""
    from app.core import knobs as K
    from app.core.runs import is_modified
    w, spec = _override(root)
    assert is_modified(spec.to_json()) and K.hub_names(spec.to_json())
    (d,) = [x for x in O.forecast_dates()[0] if x["asof"] == A28]
    assert [(f["dir"], f["modified"], f["settings_modified"])
            for f in d["files"]] == [(OR, False, True), (GH, False, True)]
    assert not d["modified"]
    html = " ".join(client.get("/output").text.split())
    card = html.split(f'id="fc-{A28}"', 1)[1]
    assert card.count("modified settings · hub names by override") == 2
    # the run page: the title carries the mark and the Modified model
    # settings card says how the files were named, so the rows do not
    page = " ".join(client.get(f"/runs/{w.name}").text.split())
    subs = page.split('class="card fc-subs"', 1)[1]
    assert "hub names by override" not in subs
    assert "hub names, by override" in page
    # with the ledger row gone the run's close record still says it, so
    # the title still carries the mark (step 12)
    Ledger().delete_runs([w.name])
    ui_shared._invalidate_scans()
    page = " ".join(client.get(f"/runs/{w.name}").text.split())
    subs = page.split('class="card fc-subs"', 1)[1]
    assert "hub names by override" not in subs
    assert "hub names, by override" in page
    # with no close record either (a run closed before there was one) the
    # title cannot say it: the rows do
    (w / CLOSE_RECORD).unlink()
    page = " ".join(client.get(f"/runs/{w.name}").text.split())
    subs = page.split('class="card fc-subs"', 1)[1]
    assert subs.count("modified settings · hub names by override") == 2
    # a shipped run's hub-named files carry no mark
    shipped = _stored(root, R28, {m: _runfile(E27, R28, m)
                                  for m in (OR, GH)}, suffix="")
    (d,) = [x for x in O.forecast_dates()[0] if x["asof"] == A28]
    assert {f["run_id"]: f["settings_modified"] for f in d["files"]} == {
        shipped.name: False}


def test_an_archive_folder_says_whether_its_run_was_modified(root):  # noqa: F811
    """An archive folder's files are judged by its record
    (archive_record.modified_of), a workroot's by its spec."""
    w, _spec = _override(root)
    arch = root / "archive" / A28
    (arch / "submission" / OR).mkdir(parents=True)
    (arch / "submission" / OR / f"{R28}-{OR}.csv").write_bytes(
        _runfile(E27, R28, OR))
    AR.write_record(arch, "", complete=True, modified=True)
    assert O._folder_modified(arch) is True
    assert O._folder_modified(w) is True
    AR.write_record(arch, "", complete=True, modified=False)
    assert O._folder_modified(arch) is False
    shipped = _stored(root, R28, {OR: _runfile(E27, R28, OR)}, suffix="")
    assert O._folder_modified(shipped) is False
    subs = O._submission_files(shipped)
    assert [s["settings_modified"] for s in subs] == [False]
    assert [s["settings_modified"] for s in O._submission_files(w)] \
        == [True, True]


# --------------------------------------- a -modified file's own checks

def test_the_hub_name_of_a_modified_file():
    assert submit.hub_file_name(f"{R28}-{OR}{MOD}.csv") == f"{R28}-{OR}.csv"
    assert submit.hub_file_name(f"{R28}-{GH}{MOD}.csv") == f"{R28}-{GH}.csv"
    for name in (f"{R28}-{OR}.csv", f"{R28}-{OR}{MOD}.parquet",
                 f"x{R28}-{OR}{MOD}.csv", f"{R28}-NAU_PyBNF-Other{MOD}.csv",
                 f"2026-11-2-{OR}{MOD}.csv", ""):
        assert submit.hub_file_name(name) == "", name


def test_a_modified_files_contents_are_checked_under_its_hub_name(
        tmp_path):
    """Under its own name the file fails only the name check, and its
    reference date is never read as a round; under its hub name its
    contents are checked as the hub's would be."""
    d = tmp_path / (OR + MOD)
    d.mkdir()
    p = d / f"{R28}-{OR}{MOD}.csv"
    p.write_bytes(_runfile(E27, R28, OR))
    own = hubcheck.summary(p)
    assert not own["ok"] and not own["round"] and own["as_name"] is None
    assert [x.split(":")[0] for x in own["problems"]] == ["file_name"]
    s = hubcheck.summary(p, as_name=f"{R28}-{OR}.csv")
    assert s["ok"] and s["round"] and s["problems"] == []
    assert s["as_name"] == f"{R28}-{OR}.csv"
    assert s["reference_date"] == R28 and s["due"]
    # the contents still count: a value out of order fails
    df = _df(_runfile(E27, R28, OR))
    df.loc[(df.output_type_id == "0.975") & (df.location == "US")
           & (df.horizon == "0"), "value"] = "0"
    p.write_text(df.to_csv(index=False, lineterminator="\n"))
    bad = hubcheck.summary(p, as_name=f"{R28}-{OR}.csv")
    assert not bad["ok"] and bad["problems"]
    # a file in the hub's own folder name is checked under its own name
    assert O._as_hub_name(p) == f"{R28}-{OR}.csv"
    q = tmp_path / OR / f"{R28}-{OR}.csv"
    q.parent.mkdir()
    q.write_bytes(_runfile(E27, R28, OR))
    assert O._as_hub_name(q) == ""


def test_output_and_the_run_page_check_a_modified_files_contents(root):  # noqa: F811
    """Each -modified row carries its contents' checks; a failing one is
    counted on its date's line as a hub-named file is."""
    old = _stored(root, R07, {m: _runfile(B8, R07, m) for m in (OR, GH)})
    w = _stored(root, R28, {m: _runfile(E27, R28, m) for m in (OR, GH)})
    (d,) = [x for x in O.forecast_dates()[0] if x["asof"] == A28]
    heads = [f["check_head"] for f in d["modified"]]
    assert heads == ["Contents pass the hub's checks; the name is not a "
                     "hub name"] * 2
    assert all(f["check"]["ok"] for f in d["modified"])
    html = " ".join(client.get("/output").text.split())
    card = html.split(f'id="fc-{A28}"', 1)[1]
    assert card.count("Contents pass the hub&#39;s checks; the name is not "
                      "a hub name") == 2
    page = " ".join(client.get(f"/runs/{w.name}").text.split())
    subs = page.split('class="card fc-subs"', 1)[1]
    assert subs.count("Contents pass the hub&#39;s checks; the name is "
                      "not a hub name") == 2
    # its validator command checks the contents under the hub name
    assert subs.count("Copy validator command for") == 2
    assert O.validator_command(d["modified"][0]["path"], False).endswith(
        " --as-hub-name")
    # a failing -modified file on a past date's line
    p = next((old / "submission" / (GH + MOD)).glob("*.csv"))
    df = _df(p.read_bytes())
    df.loc[df.index[0], "value"] = "-5"
    p.write_text(df.to_csv(index=False, lineterminator="\n"))
    (d7,) = [x for x in O.forecast_dates()[0] if x["asof"] == A07]
    (g,) = [f for f in d7["modified"] if f["dir"] == GH + MOD]
    assert g["check_head"].startswith("Contents fail ")
    assert g["check_head"].endswith("; the name is not a hub name")
    assert not g["check"]["ok"]
    html = " ".join(client.get("/output").text.split())
    line = html.split(f'<div class="out-line" id="fc-{A07}">', 1)[1] \
        .split("</div>", 1)[0]
    assert "fails hub checks" in line
    assert f"{p.name}: Contents fail " in line
    # the problem is the contents', the name's clause after it
    assert ". The name is not a hub name" in line
    assert "; the name is not a hub name:" not in line


def test_a_kept_result_from_before_is_checked_again_under_the_hub_name(
        root):  # noqa: F811
    """A result kept for a -modified file under its own name (none was
    before this step, but the cache is keyed by path) is not reused."""
    w = _stored(root, R28, {OR: _runfile(E27, R28, OR)})
    p = next((w / "submission" / (OR + MOD)).glob("*.csv"))
    st = p.stat()
    O._read_checks()
    with O._CHECKED_LOCK:
        O._CHECKED[str(p)] = (st.st_mtime_ns, st.st_size,
                              {"ok": False, "round": False, "due": None,
                               "problems": ["file_name: old"], "flags": [],
                               "flag_rule": "", "share_basis": None})
    s = O._check_summary(str(p))
    assert s["as_name"] == f"{R28}-{OR}.csv" and s["ok"]
    assert O._check_summary(str(p)) is s           # now kept


def test_a_run_passed_over_for_the_hubs_run_is_not_called_superseded(
        hub, root):  # noqa: F811
    """Review L1: a later run Output passes over because the hub's files
    match an earlier one (f9f105 beside e27e6e on the state) was not
    superseded: "Not on Output", and the run it shows is the one the
    hub's files match. Before the hub's files the earlier run is
    superseded by the later one."""
    src, clone = hub
    e = _stored(root, R28, {m: _runfile(E27, R28, m) for m in (OR, GH)})
    f = _stored(root, R28, {m: _runfile(F9, R28, m) for m in (OR, GH)})
    he = _sup_html(e.name)
    assert "Superseded." in he
    assert f"Output shows run {O._run_when(f.name)} instead." in he
    _publish(src, R28, {OR: _hubfile(R28, OR), GH: _hubfile(R28, GH)},
             clone)
    assert SUB.refresh()["ok"]
    assert _shown(A28) == {OR + MOD: e.name, GH + MOD: e.name}
    sup = O.run_supersession(f.name)
    assert sup["by"] == e.name and sup["by_hub"]
    hf = _sup_html(f.name)
    assert "Not on Output." in hf and "Superseded." not in hf
    assert (f"Output shows run {O._run_when(e.name)} instead, which the "
            "hub&#39;s files match.") in hf
    assert "Output shows this run&#39;s files." in _sup_html(e.name)


def test_hub_named_files_from_two_runs_are_each_named(root):  # noqa: F811
    """Review L3: beside a -modified run Output shows whole, hub-named
    files from two runs are each named (the clause vanished when they
    differed)."""
    a = _stored(root, R28, {OR: _runfile(E27, R28, OR)}, suffix="")
    b = _stored(root, R28, {GH: _runfile(E27, R28, GH)}, suffix="")
    m = _stored(root, R28, {k: _runfile(E27, R28, k) for k in (OR, GH)})
    sup = O.run_supersession(m.name)
    assert sup["shown"] == [OR + MOD, GH + MOD] and sup["others"] == []
    assert [(x["dir"], x["run_id"]) for x in sup["also"]] == [
        (OR, a.name), (GH, b.name)]
    assert (f"Output shows this run&#39;s files; the {OR} file there is "
            f"from run {O._run_when(a.name)}; the {GH} file there is from "
            f"run {O._run_when(b.name)}.") in _sup_html(m.name)
    # a hub-named run is told whose the date's other hub-named file is,
    # never about the -modified files beside them
    assert [(x["dir"], x["run_id"])
            for x in O.run_supersession(a.name)["also"]] == [(GH, b.name)]


def test_a_run_that_wrote_one_file_names_the_dates_other(root):  # noqa: F811
    """Review L4: a whole-set run whose Groundhog file is missing (a
    failed member) and which Output shows says whose Groundhog file the
    date shows."""
    x = _stored(root, R28, {OR: _runfile(E27, R28, OR)})
    y = _stored(root, R28, {GH: _runfile(E27, R28, GH)})
    sx = O.run_supersession(x.name)
    assert sx["mine"] == [OR + MOD] and sx["shown"] == [OR + MOD]
    assert [(z["dir"], z["run_id"]) for z in sx["also"]] == [
        (GH + MOD, y.name)]
    assert (f"Output shows this run&#39;s file; the {GH}{MOD} file there "
            f"is from run {O._run_when(y.name)}.") in _sup_html(x.name)
    assert (f"Output shows this run&#39;s file; the {OR}{MOD} file there "
            f"is from run {O._run_when(x.name)}.") in _sup_html(y.name)


def test_a_file_the_hubs_file_matches_says_what_the_hub_holds(
        hub, root):  # noqa: F811
    """Review M1, the plan's correction: where the submitted record names
    the run, its file says what the hub holds of it, on Output and the
    run's page: how many of its locations, and the horizons left out
    (never missing from the run's file). A file the hub's file does not
    match says nothing."""
    src, clone = hub
    e = _stored(root, R28, {m: _runfile(E27, R28, m) for m in (OR, GH)})
    f = _stored(root, R28, {m: _runfile(F9, R28, m) for m in (OR, GH)})
    (d,) = [x for x in O.forecast_dates()[0] if x["asof"] == A28]
    assert [x["hub_line"] for x in d["modified"]] == ["", ""]
    # the Groundhog file sent: 01 and US at every horizon, 12 at horizons
    # 0 and 1, 72 left out
    gh = _df(_runfile(E27, R28, GH))
    keep = gh.location.isin(["01", "US"]) | gh.horizon.isin(["0", "1"])
    gh = gh[keep & (gh.location != "72")]
    _publish(src, R28, {OR: _runfile(E27, R28, OR), GH: _csv(gh)}, clone)
    assert SUB.refresh()["ok"]
    (d,) = [x for x in O.forecast_dates()[0] if x["asof"] == A28]
    assert {x["dir"]: (x["run_id"], x["hub_line"]) for x in d["modified"]} \
        == {OR + MOD: (e.name, "On the hub, under the hub name: all 4 of "
                               "this file's locations"),
            GH + MOD: (e.name, "On the hub, under the hub name: 3 of this "
                               "file's 4 locations; horizons 2 and 3 left "
                               "out on 1 of them")}
    html = " ".join(client.get("/output").text.split())
    card = html.split(f'id="fc-{A28}"', 1)[1]
    assert ("3 of this file&#39;s 4 locations; horizons 2 and 3 left out "
            "on 1 of them") in card
    assert "missing" not in card.split("On the hub", 1)[1].split("</div>")[0]
    page = " ".join(client.get(f"/runs/{e.name}").text.split())
    subs = page.split('class="card fc-subs"', 1)[1]
    assert subs.count("On the hub, under the hub name:") == 2
    # f's Groundhog file equals e's on every block the hub holds; its
    # Oracle file does not
    page = " ".join(client.get(f"/runs/{f.name}").text.split())
    subs = page.split('class="card fc-subs"', 1)[1]
    assert subs.count("On the hub") == 1
    assert O._hub_line(next((f / "submission" / (OR + MOD)).glob("*.csv")),
                       f.name) == ""
    # a hub-named file says it plainly: every horizon on all its
    # locations; horizons 0 and 1 alone on every location (round
    # 2026-12-05's Groundhog file)
    n = _stored(root, R07, {m: _runfile(B8, R07, m) for m in (OR, GH)},
                suffix="")
    gh = _df(_runfile(B8, R07, GH))
    _publish(src, R07, {OR: _runfile(B8, R07, OR),
                        GH: _csv(gh[gh.horizon.isin(["0", "1"])])}, clone)
    assert SUB.refresh()["ok"]
    assert O._hub_line(next((n / "submission" / OR).glob("*.csv")),
                       n.name) == "On the hub: all 4 of this file's locations"
    assert O._hub_line(next((n / "submission" / GH).glob("*.csv")),
                       n.name) == ("On the hub: all 4 of this file's "
                                   "locations; horizons 2 and 3 left out on "
                                   "all of them")


def test_a_file_renamed_to_its_hub_name_in_a_modified_folder_reads_as_one(
        root):  # noqa: F811
    """Review L2: a -modified folder's file renamed in place to the hub
    name by hand is checked under that name, as in the hub's folder: it
    passes, as a hub-named file (no failure for the folder it sits in)."""
    w = _stored(root, R28, {OR: _runfile(E27, R28, OR)})
    p = next((w / "submission" / (OR + MOD)).glob("*.csv"))
    q = p.with_name(f"{R28}-{OR}.csv")
    p.rename(q)
    ui_shared._invalidate_scans()
    assert O._as_hub_name(q) == q.name
    s = O._check_summary(str(q))
    assert s["ok"] and s["as_name"] is None, s
    assert O._check_summary(str(q)) == s                 # kept, read back
    (d,) = [x for x in O.forecast_dates()[0] if x["asof"] == A28]
    (f,) = d["modified"]
    assert f["name"] == q.name and f["check_head"] == "Passes the hub's checks"
    page = " ".join(client.get(f"/runs/{w.name}").text.split())
    subs = page.split('class="card fc-subs"', 1)[1]
    assert "Passes the hub&#39;s checks" in subs and "Fails" not in subs


# ------------------------------------------------------------ the words

def test_output_and_methods_no_longer_call_a_modified_file_not_for_the_hub(
        root):  # noqa: F811
    _stored(root, R28, {m: _runfile(E27, R28, m) for m in (OR, GH)})
    html = " ".join(client.get("/output").text.split())
    assert "not for the hub" not in html
    assert "files named &lt;model&gt;-modified, not a hub name." in html
    methods = " ".join(client.get("/methods").text.split())
    assert "a record not for the hub" not in methods
    assert ("A hub run&#39;s files are then named &lt;hub id&gt;-modified, "
            "which is not a hub name, unless exported under the hub names "
            "with a reason.") in methods or (
        "A hub run's files are then named <hub id>-modified, which is not "
        "a hub name, unless exported under the hub names with a reason."
    ) in methods


def test_the_report_calls_each_file_this_runs_file():
    """Lane 07 N2: the report reads the files beside it, the ones this run
    wrote; it never calls them submitted (the submitted record is
    Output's)."""
    from app.core import report_grid as G
    sw = G.cap_switch()
    assert ">This run&#x27;s file</button>" in sw
    assert 'title="the file this run wrote, after the cap"' in sw
    assert "ubmitted" not in sw and "went to the hub" not in sw
    key = G.tail_key(capped=True)
    assert "this run's file, after the cap." in key
    assert "submitted" not in key
    w = G.tail_words("pf", 3.0, False, 2.0)
    assert w.endswith(f", this run's file {G._times(2.0)}")
    assert "submitted" not in w

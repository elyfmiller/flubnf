"""A week whose newest real-time run was made with modified model settings
is archived like any other (the 2026-11-27 decision; the pages that show
such a run: test_newest_run_shown.py).

  * the pipeline's archive step counts a member's file under its hub name
    or its -modified name, so a modified run of both models is complete;
  * the archive keeps the run's files under their -modified names and its
    knobs.json, and its record says the run was modified; the keep rule
    is the same (a later run replaces it, a vintage backtest never does);
  * Output's Archived weeks picker reads "(modified settings)" for such a
    week and opens that week's report; Storage's report archive row says
    "modified settings" as its workroot rows do; the card's own week is
    offered once;
  * an archive record from before the flag is read from its folder (a
    modified run's knobs.json travels with its files);
  * completeness comes before the names (decision D12): an incomplete
    run does not replace a complete one whatever their names; between two
    runs as complete, a week's archived files under the hub names are
    never replaced by a run whose files carry the -modified names, and a
    hub-named run replaces -modified files; a -modified run still fills a
    week with no archive or one of -modified files;
  * a run that wrote no submission file never replaces an archive that
    holds files, whatever their names; it still fills a week with no
    archive, and replaces an incomplete run that wrote none; a run that
    wrote files replaces an archive that holds none, complete or not;
  * a past week with no archive folder (the weeks run with modified
    settings before such runs were archived) is in the picker too, by the
    run the archive's rule picks among its real-time runs with a report,
    and its report and download are that run's, named as an archived
    week's.
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import app.core.runs as runs_mod                               # noqa: E402
from app.core import archive_record as AR                      # noqa: E402
from app.core import run_label                                 # noqa: E402
from app.core.runs import Ledger                               # noqa: E402
from app.ui import pipeline as P                               # noqa: E402
from app.ui.routes import output as O                          # noqa: E402

from test_newest_run_shown import DATE, GH, MOD, _run, client, root  # noqa: E402,F401
from test_optional_outputs import _default_run, pipeline_env   # noqa: E402,F401
from test_oracle_step import hubfiles                          # noqa: E402,F401

#: pipeline_env stubs the archive; the archive tests put the real one back
REAL_ARCHIVE = P._archive_run


def test_the_pipeline_counts_a_modified_runs_files_as_complete(pipeline_env,
                                                               monkeypatch):
    """Through _run_all: the archive step is reached for a run with
    modified settings, and its two -modified files count as both models'
    (the run is complete)."""
    seen = []
    monkeypatch.setattr(P, "_archive_run", lambda w, d, **k: seen.append(
        k.get("complete", True)) or "archived")
    _spec, out = _default_run(pipeline_env["names"], knobs=MOD)
    assert set(out["submissions"]) == {"NAU_PyBNF-OracleSIHRS-modified",
                                       GH + "-modified"}
    assert out["archived"] == "archived" and seen == [True]
    w = Path(next(iter(out["submissions"].values()))).parents[2]
    assert AR.members_of(w) == {"NAU_PyBNF-OracleSIHRS", GH}


def test_a_modified_run_is_archived_with_its_modified_files(pipeline_env,
                                                            monkeypatch):
    monkeypatch.setattr(P, "_archive_run", REAL_ARCHIVE)
    spec, out = _default_run(pipeline_env["names"], knobs=MOD)
    arch = runs_mod.APP_STATE / "archive" / spec.forecast_date
    assert out["archived"] == str(arch)
    rid = next(iter(Ledger().rows(1)))["run_id"]
    rec = AR.read_record(arch)
    assert rec["run_id"] == rid and rec["complete"] is True
    assert rec["modified"] is True and AR.modified_of(arch)
    # the files keep their -modified names; the settings travel with them
    assert sorted(p.parent.name for p in arch.glob("submission/*/*.csv")) \
        == ["NAU_PyBNF-GroundHogCGR-modified", "NAU_PyBNF-OracleSIHRS-modified"]
    assert (arch / "knobs.json").is_file()
    # a later run on the shipped settings replaces it by the same rule,
    # and its record says it is not modified
    import time
    time.sleep(1.1)
    _spec, again = _default_run(pipeline_env["names"])
    assert again["archived"] == str(arch)
    rec = AR.read_record(arch)
    assert rec["modified"] is False and not AR.modified_of(arch)
    assert sorted(p.parent.name for p in arch.glob("submission/*/*.csv")) \
        == ["NAU_PyBNF-GroundHogCGR", "NAU_PyBNF-OracleSIHRS"]


def test_a_backtest_never_replaces_a_modified_real_time_week(root):
    week = _run(root, "in its week", knobs=MOD)
    P._archive_run(root / "workroots" / week, DATE)
    later = _run(root, "backtest", mode="vintage")
    out = P._archive_run(root / "workroots" / later, DATE, realtime=False)
    assert out.startswith("kept: this run is a vintage run of a past week")
    assert AR.read_record(root / "archive" / DATE)["run_id"] == week


def test_the_picker_and_storage_mark_a_modified_archived_week(root):
    other = "2097-12-27"
    shipped = _run(root, "shipped", asof=other)
    P._archive_run(root / "workroots" / shipped, other)
    mod = _run(root, "modified", knobs=MOD)
    P._archive_run(root / "workroots" / mod, DATE)
    arch = root / "archive" / DATE
    assert (arch / "submission" / (GH + "-modified")).is_dir()
    assert AR.read_record(arch)["modified"] is True
    # a newer week on the card, so both archived weeks are in the picker
    _run(root, "next week", asof="2098-01-10")
    html = client.get("/output").text
    picker = html.split('<select id="archreport">', 1)[1].split("</select>", 1)[0]
    assert (f'<option value="{DATE}">{run_label.text(DATE)} '
            '(modified settings)</option>') in picker
    assert f'<option value="{other}">{run_label.text(other)}</option>' in picker
    # the week it opens is that week's, the modified run's report
    assert "REPORT modified" in client.get(f"/output/report?date={DATE}").text
    r = client.get(f"/output/report/download?date={DATE}")
    assert r.status_code == 200 and "REPORT modified" in r.text
    assert "-weekly-report-modified.html" in r.headers["content-disposition"]
    # Storage's report archive rows say it as their workroot rows do
    rows = client.get("/storage").text.split(
        "Weekly report and submissions · ")[1:]
    by = {row.split("</strong>", 1)[0]: row.split('class="st-size"', 1)[0]
          for row in rows}
    (mine,) = [v for k, v in by.items() if run_label.text(DATE) in k]
    (theirs,) = [v for k, v in by.items() if run_label.text(other) in k]
    assert ('<span class="uk-badge uk-badge--neutral" data-state="neutral">'
            in mine and ">modified settings</span>" in mine)
    assert "modified settings" not in theirs


def test_the_card_offers_the_week_once_when_the_archive_holds_its_run(root):
    mod = _run(root, "modified", knobs=MOD)
    P._archive_run(root / "workroots" / mod, DATE)
    html = client.get("/output").text
    card = html.split('id="weekly-report"', 1)[1]
    assert f'href="/runs/{mod}/report"' in card
    assert f'<option value="{DATE}"' not in html      # the card offers it


def test_an_older_archive_record_is_read_from_its_folder(tmp_path):
    d = tmp_path / DATE
    d.mkdir()
    AR._write_json(d / AR.RECORD, {"run_id": "x", "complete": True})
    assert AR.modified_of(d) is False
    (d / "knobs.json").write_text("{}")
    assert AR.modified_of(d) is True
    # a record that says so is believed
    AR.write_record(d, "x", True, modified=False)
    assert AR.modified_of(d) is False
    assert AR.modified_of(tmp_path / "nowhere") is False


def _names(arch: Path) -> list:
    return sorted(p.parent.name for p in arch.glob("submission/*/*.csv"))


def test_a_modified_named_run_never_replaces_a_hub_named_week(root):
    arch = root / "archive" / DATE
    shipped = _run(root, "shipped")
    P._archive_run(root / "workroots" / shipped, DATE)
    mod = _run(root, "modified", knobs=MOD)
    out = P._archive_run(root / "workroots" / mod, DATE)
    assert out == ("kept: this run's files carry the -modified names, so "
                   "the archive kept the earlier run whose files carry the "
                   f"hub names {shipped}")
    assert AR.read_record(arch)["run_id"] == shipped
    assert _names(arch) == [GH]
    assert AR.read_record(arch)["hub_names"] is True
    # a modified run exported under the hub names by override replaces it,
    # and a -modified run never replaces that one either
    ov = _run(root, "override", knobs=MOD, override="the hub's own weight")
    assert P._archive_run(root / "workroots" / ov, DATE) == str(arch)
    rec = AR.read_record(arch)
    assert rec["run_id"] == ov and rec["hub_names"] is True
    assert rec["modified"] is True
    mod2 = _run(root, "modified again", knobs=MOD)
    assert P._archive_run(root / "workroots" / mod2, DATE).startswith(
        "kept: this run's files carry the -modified names")
    assert AR.read_record(arch)["run_id"] == ov


def test_a_modified_named_run_replaces_modified_files_and_yields_to_hub(root):
    arch = root / "archive" / DATE
    first = _run(root, "modified", knobs=MOD)
    P._archive_run(root / "workroots" / first, DATE)
    later = _run(root, "modified later", knobs=MOD)
    assert P._archive_run(root / "workroots" / later, DATE) == str(arch)
    assert AR.read_record(arch)["run_id"] == later
    assert _names(arch) == [GH + "-modified"]
    assert AR.read_record(arch)["hub_names"] is False
    shipped = _run(root, "shipped")
    assert P._archive_run(root / "workroots" / shipped, DATE) == str(arch)
    assert AR.read_record(arch)["run_id"] == shipped
    assert _names(arch) == [GH]
    assert AR.read_record(arch)["hub_names"] is True


def test_an_incomplete_hub_named_run_keeps_complete_modified_files(root):
    """Completeness before the names (decision D12; before it, the
    hub-named run replaced the complete -modified files): a hub-named run
    that ended incomplete (a cell failed, a location was dropped) does not
    replace the week's complete -modified files; a complete hub-named run
    does, and a later complete -modified run does not replace that one
    (the names break the tie)."""
    arch = root / "archive" / DATE
    mod = _run(root, "modified", knobs=MOD)
    P._archive_run(root / "workroots" / mod, DATE)
    assert AR.read_record(arch)["complete"] is True
    hub = _run(root, "shipped, one cell failed")
    assert P._archive_run(root / "workroots" / hub, DATE,
                          complete=False).startswith(
        "kept: this run is not complete")
    rec = AR.read_record(arch)
    assert rec["run_id"] == mod and rec["complete"] is True
    assert rec["hub_names"] is False and _names(arch) == [GH + "-modified"]
    done = _run(root, "shipped")
    assert P._archive_run(root / "workroots" / done, DATE) == str(arch)
    assert AR.read_record(arch)["run_id"] == done and _names(arch) == [GH]
    mod2 = _run(root, "modified again", knobs=MOD)
    assert P._archive_run(root / "workroots" / mod2, DATE).startswith(
        "kept: this run's files carry the -modified names")
    assert AR.read_record(arch)["run_id"] == done


def _no_file_run(root, tag, **k) -> str:
    """A closed run that wrote no submission file (every fit failed, or
    both writers refused): _run's, without its submission folder."""
    rid = _run(root, tag, **k)
    shutil.rmtree(root / "workroots" / rid / "submission")
    return rid


def test_a_run_that_wrote_no_file_never_replaces_one_that_did(root):
    """The week's files stay whatever comes after them: a run that wrote
    no submission file does not replace an archive that holds files,
    hub-named or -modified, complete or not. It still fills a week with no
    archive, and replaces an incomplete run that wrote none."""
    arch = root / "archive" / DATE
    hub = _run(root, "shipped, one cell failed")
    assert P._archive_run(root / "workroots" / hub, DATE,
                          complete=False) == str(arch)
    empty = _no_file_run(root, "nothing written")
    assert P._archive_run(root / "workroots" / empty, DATE,
                          complete=False) == (
        "kept: this run wrote no submission file, so the archive kept the "
        f"files of the earlier run {hub}")
    rec = AR.read_record(arch)
    assert rec["run_id"] == hub and rec["complete"] is False
    assert _names(arch) == [GH]
    # over an incomplete run's -modified files too
    week = "2098-02-07"
    part = _run(root, "modified, one cell failed", knobs=MOD, asof=week)
    P._archive_run(root / "workroots" / part, week, complete=False)
    nothing = _no_file_run(root, "nothing written", knobs=MOD, asof=week)
    assert P._archive_run(root / "workroots" / nothing, week,
                          complete=False).startswith(
        "kept: this run wrote no submission file")
    assert AR.read_record(root / "archive" / week)["run_id"] == part
    # an older record without the names is read from the folder's files
    AR._write_json(root / "archive" / week / AR.RECORD,
                   {"run_id": part, "complete": False})
    assert AR.keep_reason(root / "archive" / week, complete=False,
                          hub_names=None).startswith(
        "this run wrote no submission file")
    # a week with no archive takes it, and its record says it wrote none;
    # a later run that wrote none replaces it (the newer of two incomplete)
    bare = "2098-02-14"
    first = _no_file_run(root, "nothing yet", asof=bare)
    assert P._archive_run(root / "workroots" / first, bare,
                          complete=False) == str(root / "archive" / bare)
    assert AR.read_record(root / "archive" / bare)["hub_names"] is None
    second = _no_file_run(root, "nothing again", asof=bare)
    assert P._archive_run(root / "workroots" / second, bare,
                          complete=False) == str(root / "archive" / bare)
    assert AR.read_record(root / "archive" / bare)["run_id"] == second


def test_a_folder_with_no_file_is_held_to_neither_name(tmp_path):
    """An archive that holds no submission file (a record from before the
    flag, or a run that wrote none) is neither hub-named nor -modified,
    and has nothing for Output to show: a run that wrote files replaces
    it, complete or not; between two that wrote none, the complete rule
    holds."""
    d = tmp_path / DATE
    d.mkdir()
    (d / "results.json").write_text("{}")
    assert AR.hub_named_of(d) is None                 # no record, no file
    assert AR.keep_reason(d, complete=False, hub_names=True) == ""
    assert AR.keep_reason(d, complete=False, hub_names=None).startswith(
        "this run is not complete")
    AR.write_record(d, "x", True, hub_names=None)
    assert AR.read_record(d)["hub_names"] is None
    assert AR.hub_named_of(d) is None
    assert AR.keep_reason(d, complete=False, hub_names=False) == ""
    # the same as Output's rule for a week with no folder
    held = {"run_id": "x", "complete": True, "hub_names": None}
    later = {"run_id": "y", "complete": False, "hub_names": True}
    assert AR.held_after([held, later]) is later


def test_an_older_record_is_hub_named_by_its_folders_files(root):
    """A record from before "hub_names": the folder's own file names say
    (any CSV under a hub model's name, a retired one included). The older
    run covered the one state the new run covers, so scope does not
    decide first."""
    arch = root / "archive" / DATE
    for folder, hub in (("NAU-PF-SIHRS", True), (GH, True),
                        (GH + "-modified", False)):
        if arch.exists():
            import shutil
            shutil.rmtree(arch)
        (arch / "submission" / folder).mkdir(parents=True)
        (arch / "submission" / folder / "f.csv").write_text("x")
        AR._write_json(arch / AR.RECORD, {"run_id": "older",
                                          "complete": True})
        (arch / "results.json").write_text(json.dumps({"spec": json.dumps(
            {"engine": "all", "forecast_date": DATE,
             "locations": ["Ohio"]})}))
        assert AR.hub_named_of(arch) is hub
        mod = _run(root, "modified", knobs=MOD)
        out = P._archive_run(root / "workroots" / mod, DATE)
        assert out.startswith("kept: this run's files carry") is hub
        assert (AR.read_record(arch)["run_id"] == "older") is hub
    assert AR.files_hub_named(root / "nowhere") is None


def _picker(html: str) -> str:
    return html.split('<select id="archreport">', 1)[1].split("</select>", 1)[0]


def test_the_picker_reaches_a_past_week_with_no_archive_folder(root):
    """Nothing is archived but one week: the others' runs wrote -modified
    files before such runs were archived (as 2026-10-31 to 2026-11-21 on
    the stored runs did)."""
    shipped_week, week, vintage_week, card_week = (
        "2097-12-20", "2097-12-27", "2097-12-13", "2098-01-10")
    shipped = _run(root, "shipped", asof=shipped_week)
    P._archive_run(root / "workroots" / shipped, shipped_week)
    # the week's complete run (both models' files) stands for it over a
    # newer incomplete one; a research run and a vintage backtest never do
    done = _run(root, "complete modified", knobs=MOD, asof=week)
    other = root / "workroots" / done / "submission" / (
        "NAU_PyBNF-OracleSIHRS-modified")
    other.mkdir()
    (other / "f.csv").write_text("x")
    _run(root, "incomplete modified", knobs=MOD, asof=week)
    _run(root, "research", asof=week, extra={"oracle": "none"})
    _run(root, "backtest", mode="vintage", asof=week)
    # a week whose only run is a backtest has no run to stand for it, and
    # a week whose run wrote no report has nothing to open
    _run(root, "backtest only", mode="vintage", asof=vintage_week)
    # a week whose only run is research has none either, complete or not
    research_week = "2097-12-06"
    res = _run(root, "research only", asof=research_week,
               extra={"oracle": "none"})
    pf = root / "workroots" / res / "submission" / "NAU_PyBNF-OracleSIHRS"
    pf.mkdir()
    (pf / "f.csv").write_text("x")
    noreport = _run(root, "no report", knobs=MOD, asof=DATE)
    (root / "workroots" / noreport / "report.html").unlink()
    card = _run(root, "on the card", knobs=MOD, asof=card_week)
    assert not (root / "archive" / week).exists()
    html = client.get("/output").text
    assert f'href="/runs/{card}/report"' in html.split('id="weekly-report"')[1]
    picker = _picker(html)
    # newest first; the modified week marked as the archived ones are; the
    # card's own week offered once, by the card
    assert picker.count("<option") == 2
    assert picker.index(f'value="{week}"') < picker.index(
        f'value="{shipped_week}"')
    assert (f'<option value="{week}">{run_label.text(week)} '
            '(modified settings)</option>') in picker
    assert (f'<option value="{shipped_week}">{run_label.text(shipped_week)}'
            '</option>') in picker
    # the week opens its chosen run's report, and downloads it under the
    # week's name, -modified as its files are, as an archived week's
    assert "REPORT complete modified" in client.get(
        f"/output/report?date={week}").text
    r = client.get(f"/output/report/download?date={week}")
    assert r.status_code == 200 and "REPORT complete modified" in r.text
    ref = O._reference_date(week)
    assert (f'filename="{ref}-NAU_PyBNF-weekly-report-modified.html"'
            in r.headers["content-disposition"])
    # the weeks with nothing to open answer as before
    assert f'value="{research_week}"' not in picker
    for d in (vintage_week, research_week, DATE, "2098-02-07"):
        assert client.get(f"/output/report?date={d}").status_code == 404
        assert client.get(
            f"/output/report/download?date={d}").status_code == 404
    assert client.get("/output/report?date=2098-13-45").status_code == 400
    assert client.get(
        "/output/report/download?date=junk").status_code == 400
    # once a newer round is on the card, the card's old week joins them
    _run(root, "next round", knobs=MOD, asof="2098-01-17")
    picker = _picker(client.get("/output").text)
    assert (f'<option value="{card_week}">{run_label.text(card_week)} '
            '(modified settings)</option>') in picker
    assert "REPORT on the card" in client.get(
        f"/output/report?date={card_week}").text


def test_a_past_weeks_hub_named_run_stands_over_a_later_modified_one(root):
    """The week's run is the one the archive would hold had each run been
    archived as it ran: hub-named files are never replaced by -modified
    ones, so a later -modified run does not stand for the week."""
    week = "2097-12-27"
    ov = _run(root, "override", knobs=MOD, override="the hub's own weight",
              asof=week)
    _run(root, "modified later", knobs=MOD, asof=week)
    _run(root, "on the card", asof="2098-01-10")
    picker = _picker(client.get("/output").text)
    # its settings are modified (by override), so the option says so
    assert (f'<option value="{week}">{run_label.text(week)} '
            '(modified settings)</option>') in picker
    assert "REPORT override" in client.get(f"/output/report?date={week}").text
    r = client.get(f"/output/report/download?date={week}")
    assert "REPORT override" in r.text
    # its files carry the hub names, so the name does too
    assert (f'filename="{O._reference_date(week)}-NAU_PyBNF-weekly-report'
            '.html"' in r.headers["content-disposition"])
    assert O._week_runs()[week][0].name == ov


def test_held_after_applies_the_keep_rule_run_by_run():
    def c(rid, **k):
        return {"run_id": f"2098010{rid}T100000-x", **k}
    hub, mod = c(1, hub_names=True), c(2, hub_names=False)
    assert AR.held_after([mod, hub]) is hub      # in the order they ran
    assert AR.held_after([c(1, hub_names=False), c(2, hub_names=True)])[
        "run_id"].startswith("20980102")         # hub replaces -modified
    # the complete rule comes before the names (decision D12): an
    # incomplete hub-named run does not replace a complete -modified one,
    # nor one on part of the hub set a -modified one on all of it
    done_mod = c(1, hub_names=False)
    part = c(2, hub_names=True, complete=False)
    assert AR.held_after([done_mod, part]) is done_mod
    some = c(2, hub_names=True, full=False)
    assert AR.held_after([done_mod, some]) is done_mod
    # in the other order the complete -modified one replaces it: the
    # answer does not depend on the order the runs ran in
    assert AR.held_after([part, c(3, hub_names=False)])["run_id"] \
        .startswith("20980103")
    # a run that wrote no file is held to neither name, so the complete
    # rule keeps the complete -modified run; a backtest never replaces a
    # real-time run, whatever its names
    assert AR.held_after([done_mod, c(2, hub_names=None,
                                      complete=False)]) is done_mod
    assert AR.held_after([done_mod, c(2, hub_names=True,
                                      realtime=False)]) is done_mod
    # a run that wrote no file is held to neither name
    empty = c(1, hub_names=None, complete=False)
    later = c(2, hub_names=False, complete=False)
    assert AR.held_after([empty, later]) is later
    # and never replaces a run that wrote one, complete or not
    none3 = c(3, hub_names=None, complete=False)
    assert AR.held_after([later, none3]) is later
    assert AR.held_after([part, none3]) is part
    assert AR.held_after([done_mod, part, none3]) is done_mod
    # whatever the held run's mode, scope or completeness: the files
    # come first, so their rule says why
    vint = c(1, hub_names=True, complete=False, realtime=False)
    assert AR.held_after([vint, none3]) is vint
    few = c(1, hub_names=True, complete=False, full=False)
    assert AR.held_after([few, none3]) is few
    assert AR.held_reason(done_mod, False, hub_names=None).startswith(
        "this run wrote no submission file")
    # between two runs that wrote none, the newer
    assert AR.held_after([empty, none3]) is none3
    assert AR.held_after([]) is None


def test_a_week_listed_but_gone_since_has_no_report(root):
    """A week the cached scan still lists whose archive folder is gone (and
    no run stands for it) reads as having no report: the picker leaves it
    out rather than failing the page."""
    assert O._week_report_dir("2099-01-02", {}) is None
    assert O._week_has_report("2099-01-02", {}) is False

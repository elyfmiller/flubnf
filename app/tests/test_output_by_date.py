"""The Output page lists the forecasts run so far, by forecast date,
newest first (app/ui/routes/output.forecast_dates, output.html).

  * one card per as-of date, headed by the hub's reference date;
  * per model, the file of the newest complete run for the date, else of
    the newest run that wrote one (archive_record.choose), with Download
    and Show in folder;
  * a modified-settings run's <model>-modified file sits under its date
    with a "modified settings" tag, never as the hub-named file; when it
    is the newest real-time run, the weekly report card shows it, badged,
    as Home, its Weekly report and the model pages do;
  * own-data runs are listed apart ("Your data") with their exports;
  * nothing on the page reads as a submission workflow (no marks).
"""
import json
import re
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import app.core.runs as runs_mod                               # noqa: E402
from app.core import run_label                                 # noqa: E402
from app.core.runs import Ledger, RunSpec                      # noqa: E402
from app.ui import server as srv                               # noqa: E402
from app.ui import shared as ui_shared                         # noqa: E402
from app.ui import state as ui_state                           # noqa: E402
from app.ui.routes import output as O                          # noqa: E402

client = TestClient(srv.app)
GH, OR = "NAU_PyBNF-GroundHogCGR", "NAU_PyBNF-OracleSIHRS"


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


def _run(root, asof, dirs, status="ok", outcome=None, dataset=None,
         tag="x", spec="") -> Path:
    """A closed ledger row and its workroot with a file per model dir."""
    import time
    time.sleep(1.05)                     # run ids sort by their start second
    led = Ledger()
    rid = led.open_run(RunSpec(engine="all", forecast_date=asof,
                               locations=["Ohio"]), Path("pending"), {})
    w = root / "workroots" / rid
    ref = O._reference_date(asof)
    res = {"forecast_date": asof, "spec": spec, "tag": tag}
    if dataset:
        res["dataset"] = {"id": "clinics-1", "name": dataset}
        d = w / "export" / "FluBNF-Groundhog"
        d.mkdir(parents=True)
        (d / f"{ref}-FluBNF-Groundhog.csv").write_text(tag)
    for m in dirs:
        d = w / "submission" / m
        d.mkdir(parents=True)
        (d / f"{ref}-{m}.csv").write_text(tag)
    w.mkdir(parents=True, exist_ok=True)
    (w / "results.json").write_text(json.dumps(res))
    led.set_workroot(rid, w)
    led.close_run(rid, status, outcome or {})
    ui_shared._invalidate_scans()        # as the pipeline does on close
    return w


def test_dates_are_listed_newest_first_one_card_each(root):
    a = _run(root, "2098-01-03", [GH])
    b = _run(root, "2098-01-17", [OR, GH])
    c = _run(root, "2098-01-10", [GH])
    dates, own = O.forecast_dates()
    assert [d["asof"] for d in dates] == ["2098-01-17", "2098-01-10",
                                          "2098-01-03"]
    assert [d["ref"] for d in dates] == ["2098-01-24", "2098-01-17",
                                         "2098-01-10"]
    assert [f["model"] for f in dates[0]["files"]] == [OR, GH]
    assert own == []
    html = client.get("/output").text
    assert html.index('id="fc-2098-01-17"') < html.index('id="fc-2098-01-10"') \
        < html.index('id="fc-2098-01-03"')
    # each date by its runs' name (the data, the weeks), its round once
    # under it; no "as of", no bare reference date as a heading
    assert f">{run_label.text('2098-01-17')}</h2>" in html
    assert ('<p class="uk-run-sub out-round">Not a FluSight round '
            '(2098-01-24)</p>') in html
    assert "as of 2098-01-17" not in html and "Forecast 2098-01-24" not in html
    import re
    from urllib.parse import unquote
    offered = {unquote(m) for m in
               re.findall(r"/output/download\?path=([^\"'&>\s]+)", html)}
    assert offered == {str(p) for w in (a, b, c)
                       for p in w.glob("submission/*/*.csv")}
    # the newest date is a card (Show in folder per file); the earlier
    # ones are lines with a download per file
    assert html.count("Show in folder") == 2
    assert html.count('class="out-line"') == 2
    for gone in ("Mark as submitted", "Unmark", "Submitted</span>",
                 "Archived files", "holds an earlier run",
                 "No current submission files"):
        assert gone not in html


def test_a_rerun_shows_the_newest_complete_file_per_model(root):
    first = _run(root, "2098-01-03", [OR, GH], tag="first")
    # a newer run that dropped a location from the Oracle SIHRS file
    second = _run(root, "2098-01-03", [OR, GH], tag="second", outcome={
        "submission_dropped": {OR: {"Ohio": "no fit"}}})
    (d,) = O.forecast_dates()[0]
    by = {f["model"]: f for f in d["files"]}
    assert by[OR]["run_id"] == first.name and by[OR]["complete"]
    assert by[GH]["run_id"] == second.name
    # a newer complete run takes over
    third = _run(root, "2098-01-03", [OR], tag="third")
    (d,) = O.forecast_dates()[0]
    by = {f["model"]: f for f in d["files"]}
    assert by[OR]["run_id"] == third.name and by[GH]["run_id"] == second.name


def test_a_newer_run_on_a_few_states_does_not_replace_the_whole_set(root):
    whole = _run(root, "2098-01-03", [OR, GH], tag="whole")
    _run(root, "2098-01-03", [GH], tag="ohio",
         spec=json.dumps({"locations": ["Ohio"]}))
    (d,) = O.forecast_dates()[0]
    by = {f["model"]: f for f in d["files"]}
    assert by[GH]["run_id"] == whole.name and by[OR]["run_id"] == whole.name


def test_runs_started_in_the_same_second_show_the_one_opened_last(root):
    """A run id carries only its start second; its random suffix says
    nothing of order. Of two complete runs started in one second, the card
    shows the one the ledger opened last, the run the report button
    (shared._latest_results) and the archive hold, not the one whose
    suffix sorts last."""
    import time
    first, second = "20981001T100424-ffffff", "20981001T100424-000000"
    led = Ledger()
    now = time.time()
    for k, rid in enumerate((first, second)):
        w = root / "workroots" / rid
        for m in (OR, GH):
            d = w / "submission" / m
            d.mkdir(parents=True)
            (d / f"{O._reference_date('2098-01-03')}-{m}.csv").write_text(rid)
        (w / "results.json").write_text(json.dumps(
            {"forecast_date": "2098-01-03", "spec": ""}))
        led._db.execute(
            "INSERT INTO runs (run_id, created_utc, spec_json, workroot, "
            "status, outcome_json) VALUES (?,?,?,?,?,?)",
            (rid, now + 0.5 * k, "{}", str(w), "ok", "{}"))
    led._db.commit()
    ui_shared._invalidate_scans()
    assert ui_shared._latest_results()[0] == second
    (d,) = O.forecast_dates()[0]
    assert [f["run_id"] for f in d["files"]] == [second, second]


def test_with_no_complete_run_the_newest_file_shows_marked_incomplete(root):
    _run(root, "2098-01-03", [GH], status="stopped")
    # each file by its own record (11-L1): this run's Groundhog file lost
    # a location; a failed fit elsewhere would not mark it incomplete
    late = _run(root, "2098-01-03", [GH], status="partial",
                outcome={"submission_dropped": {GH: {"Ohio": "a check"}}})
    (d,) = O.forecast_dates()[0]
    (f,) = d["files"]
    assert f["run_id"] == late.name and not f["complete"]
    html = client.get("/output").text
    # the run link carries a warn badge (its tip: why the file shows)
    after = html.split(f'href="/runs/{late.name}"', 1)[1][:1200]
    assert "uk-badge--warn" in after
    assert '<span class="uk-badge-t">incomplete</span>' in after


def test_a_modified_run_sits_under_its_date_with_a_tag(root):
    hub = _run(root, "2098-01-03", [GH])
    mod = _run(root, "2098-01-03", [GH + "-modified"])
    (d,) = O.forecast_dates()[0]
    assert [f["run_id"] for f in d["files"]] == [hub.name]
    (m,) = d["modified"]
    assert m["run_id"] == mod.name and m["modified"]
    assert m["name"].endswith(f"{GH}-modified.csv")
    html = client.get("/output").text
    card = html.split('id="fc-2098-01-03"', 1)[1]
    assert card.count("modified settings</span>") == 1
    tagged = card.split("modified settings</span>", 1)[1]
    assert f"{GH}-modified.csv" in tagged
    assert f"{GH}-modified.csv" not in card.split("modified settings</span>")[0]
    # a date with only a modified run lists it, never under the hub name
    only = _run(root, "2098-01-10", [OR + "-modified"])
    d2 = O.forecast_dates()[0][0]
    assert d2["files"] == [] and d2["modified"][0]["run_id"] == only.name


def test_a_modified_run_of_two_models_is_marked_once_in_its_card(root):
    _run(root, "2098-01-03", [GH + "-modified", OR + "-modified"])
    card = client.get("/output").text.split('id="fc-2098-01-03"', 1)[1]
    assert card.count("modified settings</span>") == 1
    # each row still says it in its model's and its file's name
    for m in (GH, OR):
        assert card.count(f"{m}-modified.csv") >= 1


def test_own_data_runs_are_listed_apart_with_their_exports(root):
    _run(root, "2098-01-03", [GH])
    w = _run(root, "2098-01-10", [], dataset="Clinic admissions")
    dates, own = O.forecast_dates()
    assert [d["asof"] for d in dates] == ["2098-01-03"]     # not a hub date
    (r,) = own
    assert r["run_id"] == w.name and r["dataset"] == "Clinic admissions"
    (e,) = r["files"]
    assert e["model"] == "FluBNF-Groundhog"
    assert "Clinic admissions" not in client.get("/output").text
    html = client.get("/output?tab=own").text
    assert "2098-01-03" not in html                   # nor the hub's here
    block = html.split('id="own-data"', 1)[1]
    # one group per run: the dataset's name over its as-of
    # the run by its name, with no round (your own data)
    assert ">Clinic admissions</h2>" in block
    assert (f'<p class="out-set-run"><span class="uk-run"><a href="/runs/'
            f'{w.name}">{run_label.text("2098-01-10")}<span class="uk-sr"> · '
            f'run {ui_shared._run_time(w.name)}</span></a>') in block
    assert "FluSight round" not in block and "as of" not in block
    assert "2098-01-17-FluBNF-Groundhog.csv" in block
    # with runs to list, no empty state
    assert 'id="out-own-empty"' not in html


def _own_block(html: str) -> str:
    """Your data's cards, from their id to the page script after them."""
    return html.split('id="own-data"', 1)[1].split('<script', 1)[0]


def test_your_data_shows_before_any_dataset_run(root, monkeypatch):
    """Your data's view before a dataset run: an empty state whose one way
    on is where a dataset is added or, once one is stored, the dataset's
    Forecast form. The hub's forecasts are not on it, nor it on theirs."""
    from app.ui import datasets_ui
    _run(root, "2098-01-03", [GH])            # a hub run only
    monkeypatch.setattr(datasets_ui, "choices", lambda: [])
    html = client.get("/output?tab=own").text
    block = _own_block(html)
    assert 'id="out-own-empty"' in block and "2098-01-03" not in html
    assert "No forecasts on your datasets yet" in block
    assert 'href="/data?tab=own">Add a dataset</a>' in block
    assert "/forecast?tab=own" not in block
    # a dataset stored, none run yet: the way on is its Forecast form
    monkeypatch.setattr(datasets_ui, "choices",
                        lambda: [("clinics-1", "Clinic admissions")])
    block = _own_block(client.get("/output?tab=own").text)
    assert "No forecasts on your datasets yet" in block
    assert 'href="/forecast?tab=own">Forecast a dataset</a>' in block
    assert "Add a dataset" not in block
    # the hub's own view: its files, then with none its own empty state
    html = client.get("/output").text
    assert 'id="fc-2098-01-03"' in html and 'id="own-data"' not in html
    for w in (root / "workroots").iterdir():
        (w / "results.json").unlink()
    html = client.get("/output").text
    assert 'id="out-empty"' in html and 'id="own-data"' not in html


def test_a_file_that_fails_the_hub_checks_says_so(root):
    _run(root, "2098-01-03", [GH], tag="not,a,hub,file")
    (d,) = O.forecast_dates()[0]
    (f,) = d["files"]
    assert not f["check"]["ok"] and f["check"]["text"].startswith("Fails ")
    html = client.get("/output").text
    # an error badge, in a word and an icon; its tip lists the problems
    from markupsafe import escape
    assert 'uk-badge--error' in html
    assert '<span class="uk-badge-t">Fails ' in html
    assert str(escape(f["check"]["text"].split(": ", 1)[1])) in html


def test_research_runs_and_retired_names_are_not_listed(root):
    w = _run(root, "2098-01-03", ["NAU-Ensemble"])
    res = json.loads((w / "results.json").read_text())
    r = _run(root, "2098-01-10", [GH])
    (r / "results.json").write_text(json.dumps(
        {"forecast_date": "2098-01-10", "spec": "", "research": True}))
    assert O.forecast_dates() == ([], [])
    assert res["forecast_date"] == "2098-01-03"
    assert (w / "submission" / "NAU-Ensemble").is_dir()     # kept on disk


def _round_line(card) -> str:
    """A date card's round line, its tags dropped."""
    line = card.split('<p class="uk-run-sub out-round">', 1)[1]
    return " ".join(re.sub(r"<svg.*?</svg>|<[^>]+>", "", line.split(
        "</p>", 1)[0]).split())


def test_each_date_card_names_its_hub_window_in_its_round_line(root):
    """The window is a fact of the round: words in its line, no mark; a
    date that is not a round has none, which the line says."""
    import datetime as dt
    due = O._date_status("2026-10-10", today=dt.date(2026, 10, 6))
    assert due["state"] == "due"
    assert due["text"] == "Due Wed 2026-10-07, 11 PM ET."
    assert due["window"] == "due Wed 2026-10-07, 11 PM ET"
    soon = O._date_status("2026-10-10", today=dt.date(2026, 10, 1))
    assert soon["window"] == ("opens Sun 2026-10-04, due Wed 2026-10-07, "
                              "11 PM ET")
    # the close in UTC for the page to name in the reader's clock
    # (11 PM EDT on Wed 2026-10-07 is 03:00 UTC on the Thursday)
    assert due["deadline"] == soon["deadline"] == "2026-10-08T03:00:00Z"
    assert due["deadline_et"] == soon["deadline_et"] == "Wed 2026-10-07, 11 PM ET"
    shut = O._date_status("2026-10-10", today=dt.date(2026, 10, 8))
    assert shut["window"] == "closed Wed 2026-10-07"
    assert shut["text"] == "The window closed Wed 2026-10-07."
    record = O._date_status("2026-07-11")
    assert record["state"] == "record" and record["window"] == ""
    _run(root, "2098-01-03", [GH])
    card = client.get("/output").text.split('id="fc-2098-01-03"', 1)[1]
    assert _round_line(card) == "Not a FluSight round (2098-01-10)"
    assert "uk-badge" not in card.split(GH, 1)[0]


def test_a_closed_round_names_its_close_and_an_open_one_the_readers_clock(
        root, monkeypatch):
    """The newest round's line reads "closed <date>" once it has; an open
    or coming one's says Eastern, and the page script writes the reader's
    own time after it. Said once, and no badge."""
    import datetime as dt
    _run(root, "2098-01-03", [GH])
    real = O._date_status
    monkeypatch.setattr(O, "_date_status", lambda ref, **k: real(
        "2026-10-10", today=dt.date(2026, 10, 8)))
    card = client.get("/output").text.split('id="fc-2098-01-03"', 1)[1]
    assert _round_line(card).endswith(" · closed Wed 2026-10-07")
    assert "data-out-local" not in card.split(GH, 1)[0]
    monkeypatch.setattr(O, "_date_status", lambda ref, **k: real(
        "2026-10-10", today=dt.date(2026, 10, 6)))
    page = client.get("/output").text
    card = page.split('id="fc-2098-01-03"', 1)[1]
    head = card.split(GH, 1)[0]
    assert _round_line(card).endswith(" · due Wed 2026-10-07, 11 PM ET")
    assert head.count("2026-10-07") == 1 and "uk-badge" not in head
    # empty until the script fills it in
    assert '<span data-out-local="2026-10-08T03:00:00Z"></span>' in head
    assert "els[i].textContent=' ('+s+' your time)';" in page


def test_a_seasons_older_dates_sit_behind_one_fold(root):
    """The newest date is a card and the next three are lines; older ones
    are in one closed fold whose summary counts them and names their span,
    every file still offered for download."""
    for asof in ("2098-01-03", "2098-01-10", "2098-01-17", "2098-01-24",
                 "2098-01-31"):
        _run(root, asof, [GH])
    html = client.get("/output").text
    head, fold = html.split('<details class="out-older" id="out-older">', 1)
    assert head.count('class="card out-day"') == 1
    assert head.count('class="out-line"') == 3
    assert 'id="fc-2098-01-03"' in fold and 'id="fc-2098-01-03"' not in head
    assert "1 earlier forecast<" in fold
    assert "data through Jan 3 to Jan 3, 2098" in fold
    assert html.count("/output/download?path=") == 5


def test_each_files_coverage_fold_has_its_own_handle(root):
    """Two files missing a location: two folds, "1 of 2 locations" and
    "1 missing" each, their ids (and so their tips' ids) distinct."""
    import re
    _run(root, "2098-01-03", [OR, GH], tag="location\n39\n",
         spec=json.dumps({"locations": ["Ohio", "Utah"]}))
    html = client.get("/output").text
    ids = re.findall(r'<details class="uk-fold" id="(cov-[0-9a-f]+)"', html)
    assert len(ids) == 2 and len(set(ids)) == 2
    assert html.count("1 of 2 locations") == 2
    assert html.count('<span class="uk-badge-t">1 missing</span>') == 2
    assert "<b>Utah</b>: no forecast was recorded for it" in html


def test_refusals_and_missing_reports_are_console_pages(root):
    """A bad date, a report that is not there or a refused download is a
    page of the console (the Output tab: one line and the way back), with
    the status code it always had."""
    r = client.get("/output/report?date=nope")
    assert r.status_code == 400 and 'role="alert"' in r.text
    assert "Invalid date. Expected YYYY-MM-DD." in r.text
    assert 'aria-current="page">Output</a>' in r.text
    r = client.get("/output/report/download?date=nope")
    assert r.status_code == 400 and 'role="alert"' in r.text
    # a missing archive: 404 on the view as on its download (OU-16)
    r = client.get("/output/report?date=2098-01-03")
    assert r.status_code == 404
    assert "No archived report for 2098-01-03" in r.text
    r = client.get("/output/report/download?date=2098-01-03")
    assert r.status_code == 404
    r = client.get("/output/report")
    assert r.status_code == 200 and "No report yet" in r.text
    assert 'href="/forecast"' in r.text and "Run the models first." in r.text
    r = client.get("/output/report/download")
    assert r.status_code == 404 and "No report to download" in r.text
    r = client.get("/output/download", params={"path": "/etc/hosts"})
    assert r.status_code == 404 and "File not found in app state" in r.text
    assert 'href="/output"' in r.text                    # the way back


def test_the_report_card_warns_when_no_card_below_does(root):
    """The report's run is an earlier week's, whose files are one line."""
    from app.core import knobs as K
    _run(root, "2098-01-10", [GH])
    mod = _run(root, "2098-01-03", [GH + "-modified"],
               spec=json.dumps({"extra": K.write_extra({"oracle.w": 0.25}, {})}))
    (mod / "report.html").write_text("<p>r</p>")
    ui_shared._invalidate_scans()
    c = client.get("/output").text.split('id="weekly-report"', 1)[1] \
        .split('id="fc-', 1)[0]
    assert f'href="/runs/{mod.name}"' in c
    assert ('<span class="uk-badge uk-badge--warn" id="out-rep-mod" '
            'data-state="warn">') in c


def test_the_report_card_shows_the_newest_run_even_when_modified(root):
    """A modified run exported under the non-hub name is the newest
    real-time run: the Output page's report card names it, badges it once
    it has a report, and its buttons serve that run's own report, and
    /output/report (Home's button and map link) serves that report too
    (shared._latest_results, whatever the run's settings). The archived
    week stays in the picker while the card shows another run than the
    archive holds, and leaves it once the archive holds the card's run."""
    from app.core import archive_record, knobs as K
    hub = _run(root, "2098-01-03", [GH])
    (hub / "report.html").write_text("<p>the hub run's report</p>")
    # a run on the shipped settings carries no badge
    c = client.get("/output").text.split('id="weekly-report"', 1)[1]
    assert f'href="/runs/{hub.name}"' in c and 'id="out-rep-mod"' not in c
    arch = root / "archive" / "2098-01-03"
    arch.mkdir(parents=True)
    (arch / "report.html").write_text("<p>the hub run's report</p>")
    archive_record.write_record(arch, hub.name, True)
    mod = _run(root, "2098-01-03", [GH + "-modified"],
               spec=json.dumps({"extra": K.write_extra({"oracle.w": 0.25}, {})}))
    assert ui_shared._latest_results()[0] == mod.name

    def card():
        html = client.get("/output").text
        return html, html.split('id="weekly-report"', 1)[1].split('id="fc-', 1)[0]

    # no report yet: the card names the run, no badge and no buttons
    html, c = card()
    assert "No report for the latest run" in c
    assert "non-hub names</span>" not in c and "Open report" not in c
    (mod / "report.html").write_text("<p>the modified run's report</p>")
    html, c = card()
    assert f'href="/runs/{mod.name}"' in c and hub.name not in c
    # the badge says it by itself; the settings are on the run page
    assert '<span class="uk-badge-t">modified · non-hub names</span>' in c
    assert 'id="tip-out-rep-mod"' not in c
    assert f'href="/runs/{mod.name}/report"' in c
    assert "the modified run's report" in client.get(f"/runs/{mod.name}/report").text
    # Home's Weekly report is the same run's
    assert "the modified run's report" in client.get("/output/report").text
    # the picker keeps the week: its archive holds the hub run's report
    assert '<option value="2098-01-03"' in html
    assert "the hub run's report" in client.get(
        "/output/report?date=2098-01-03").text
    # a newer run with the override is shown, badged "modified settings"
    # as Home and the model pages mark it (its files take the hub names);
    # the week stays in the picker while the archive holds another run's
    # report (G06, OU-01), and leaves it once the archive holds this run
    over = _run(root, "2098-01-03", [GH], spec=json.dumps(
        {"extra": K.write_extra({"oracle.w": 0.25}, {}, override="asked")}))
    (over / "report.html").write_text("<p>the override run's report</p>")
    assert ui_shared._latest_results()[0] == over.name
    html, c = card()
    assert f'href="/runs/{over.name}"' in c
    assert "non-hub names</span>" not in c
    # quietly: the first date's card warns of the same run
    assert f'href="/runs/{over.name}"' in html.split('id="fc-2098-01-03"')[1]
    assert ('<span class="uk-badge uk-badge--neutral" id="out-rep-mod" '
            'data-state="neutral">') in c
    assert '<span class="uk-badge-t">modified settings</span>' in c
    assert '<option value="2098-01-03"' in html
    archive_record.write_record(arch, over.name, True)
    html, c = card()
    assert '<option value="2098-01-03"' not in html

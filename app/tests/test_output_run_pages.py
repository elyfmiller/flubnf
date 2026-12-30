"""Output, the run page and Storage after the 2026-10-05 design pass.

  * Output: the round open now is outlined and its Download buttons are
    the primary; its badge says the time left (an error under 12 h) and
    names the close in the reader's clock; a date a console run is writing
    says so; past and record dates take one line each; the earlier-weeks
    picker names a week by its reference date and leaves out the one shown
    above it; a modified file carries one badge; names break at "_" and
    "-"; each file offers Copy path and the hub validator's command.
  * Show in folder returns to the page that asked and warns when nothing
    opened.
  * The run page: a progress card while the run goes, which run's files
    Output shows for its date, Output's file rows, one medians table with
    a model switch (h0 to h3, US first, thousands separators), and the
    Forecast tab for a real-time hub run.
  * Storage: the ledger leads with a filter and says when it holds more
    rows than it shows; rows by round; one heading notice for the report
    archives while a run is on.
"""
import datetime as dt
import html as _html
import json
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
from app.ui.routes import storage as ui_storage                # noqa: E402

client = TestClient(srv.app)
GH, OR = "NAU_PyBNF-GroundHogCGR", "NAU_PyBNF-OracleSIHRS"


@pytest.fixture()
def root(tmp_path, monkeypatch):
    before = dict(ui_state._status)
    monkeypatch.setattr(runs_mod, "APP_STATE", tmp_path)
    from app.core import datasets as datasets_mod
    monkeypatch.setattr(datasets_mod, "ROOT", tmp_path / "datasets")
    for k in ("running", "workroot", "phase", "flash", "flash_kind",
              "flash_detail"):
        ui_state._status[k] = None
    ui_shared._invalidate_scans()
    yield tmp_path
    ui_state._status.clear()
    ui_state._status.update(before)
    ui_shared._invalidate_scans()


def _run(root, asof, dirs, status="ok", outcome=None, report=False,
         extra=None) -> str:
    """A closed ledger row and its workroot with a file per model dir."""
    import time
    time.sleep(1.05)                     # run ids sort by their start second
    led = Ledger()
    rid = led.open_run(RunSpec(engine="all", forecast_date=asof,
                               locations=["Ohio"], extra=extra or {}),
                       Path("pending"), {})
    w = root / "workroots" / rid
    ref = O._reference_date(asof)
    for m in dirs:
        d = w / "submission" / m
        d.mkdir(parents=True)
        (d / f"{ref}-{m}.csv").write_text("x")
    w.mkdir(parents=True, exist_ok=True)
    (w / "results.json").write_text(json.dumps({
        "forecast_date": asof, "spec": "",
        "models": {OR: {"Ohio": {"1": {"0.5": 1234.4}, "2": {"0.5": 2},
                                 "3": {"0.5": 3}, "4": {"0.5": 4}},
                        "US": {"1": {"0.5": 12345.6}, "2": {"0.5": 5},
                               "3": {"0.5": 6}, "4": {"0.5": 7}}}}}))
    if report:
        (w / "report.html").write_text("<p>r</p>")
    led.set_workroot(rid, w)
    if status != "running":
        led.close_run(rid, status, outcome or {})
    ui_shared._invalidate_scans()
    return rid


def _due(ref, today=None, now=None):
    """_date_status as if the round for `ref` were open, 2 days 8 h left."""
    return {"state": "due", "text": "Due Wed 2098-01-07, 11 PM ET.",
            "left": "2 days 8 h left", "urgent": False,
            "deadline": "2098-01-08T04:00:00Z",
            "deadline_et": "Wed 2098-01-07, 11 PM ET",
            "window": "due Wed 2098-01-07, 11 PM ET"}


# ------------------------------------------------------------- the window

def test_an_open_window_counts_down_and_is_urgent_in_its_last_12_hours(
        root, monkeypatch):
    utc = dt.timezone.utc
    # 11 PM EDT on Wed 2026-10-07 is 03:00 UTC on the Thursday
    s = O._date_status("2026-10-10", now=dt.datetime(2026, 10, 5, 19, tzinfo=utc))
    assert s["state"] == "due" and s["left"] == "2 days 8 h left"
    assert s["window"] == "due Wed 2026-10-07, 11 PM ET" and not s["urgent"]
    late = O._date_status("2026-10-10",
                          now=dt.datetime(2026, 10, 8, 0, 0, tzinfo=utc))
    assert late["urgent"] and late["left"] == "3 h left"
    # the page marks the time left then, and only then
    _run(root, "2098-01-03", [GH])
    for st, marked in ((s, False), (late, True)):
        monkeypatch.setattr(O, "_date_status", lambda ref, st=st, **k: st)
        line = client.get("/output").text.split(
            '<p class="uk-run-sub out-round">', 1)[1].split("</p>", 1)[0]
        assert st["left"] in line
        assert ('class="out-urgent"' in line) == marked == ("<svg" in line)
        assert ('<span class="uk-sr">closes soon:</span>' in line) == marked
    assert O._time_left(dt.datetime(2026, 1, 1, 1, tzinfo=utc),
                        dt.datetime(2026, 1, 1, 0, 20, tzinfo=utc)) \
        == "40 min left"


def test_the_close_is_eastern_in_winter_too():
    # 11 PM EST is 04:00 UTC the next day
    assert O._deadline_utc(dt.date(2027, 1, 13)).strftime("%Y-%m-%dT%H:%MZ") \
        == "2027-01-14T04:00Z"


# ---------------------------------------------------------------- Output

def test_the_open_round_stands_out_and_its_downloads_lead(root, monkeypatch):
    monkeypatch.setattr(O, "_date_status", _due)
    _run(root, "2098-01-03", [OR, GH], report=True)
    html = client.get("/output").text
    card = html.split('id="fc-2098-01-03"', 1)[0].rsplit("<div", 1)[1]
    assert "out-day--due" in card
    body = html.split('id="fc-2098-01-03"', 1)[1]
    assert body.count('<a class="btn gold" href="/output/download') == 2
    assert "2 days 8 h left" in body
    # the close in the reader's clock is filled in by the page
    assert 'data-out-local="2098-01-08T04:00:00Z"' in body
    # the report's download steps back while a round is open
    assert '<a class="btn quiet" href="/runs/' in html.split(
        'id="weekly-report"', 1)[1].split("Download report", 1)[0]


def test_a_date_a_run_is_writing_says_so(root):
    _run(root, "2098-01-03", [GH])
    live = _run(root, "2098-01-03", [], status="running")
    ui_state._status["running"] = "all:" + live
    html = client.get("/output").text
    card = html.split('id="fc-2098-01-03"', 1)[1]
    assert '<span class="uk-badge-t">newer run in progress</span>' in card
    assert '<a href="/forecast">Open Forecast</a>' in card


def test_past_dates_are_lines_and_the_picker_reads_by_round(root):
    for asof in ("2098-01-03", "2098-01-10"):
        rid = _run(root, asof, [GH], report=True)
        a = root / "archive" / asof
        a.mkdir(parents=True)
        (a / "report.html").write_text("r")
    html = client.get("/output").text
    # the newest date is a card, the earlier one a line with its download
    assert 'class="card out-day" id="fc-2098-01-10"' in html
    line = html.split('<div class="out-line" id="fc-2098-01-03">', 1)[1] \
        .split("</div>", 1)[0]
    assert 'aria-label="Download 2098-01-10-NAU_PyBNF-GroundHogCGR.csv"' in line
    # the line names its runs as every page does, its round under that
    assert (f'<strong class="out-line-ref">{run_label.text("2098-01-03")}'
            '</strong><span class="uk-run-sub">Not a FluSight round '
            '(2098-01-10)</span>') in line
    assert "as of" not in line
    # the picker: earlier weeks only, each by its run's name
    picker = html.split('id="archreport"', 1)[1].split("</select>", 1)[0]
    assert (f'<option value="2098-01-03">{run_label.text("2098-01-03")}'
            '</option>') in picker
    assert 'value="2098-01-10"' not in picker
    assert rid


def test_a_modified_file_has_one_badge_and_names_break_at_separators(root):
    _run(root, "2098-01-03", [GH + "-modified"])
    html = client.get("/output").text
    card = html.split('id="fc-2098-01-03"', 1)[1]
    assert card.count("modified settings</span>") == 1
    assert "non-hub name</span>" not in card
    assert ("2098-<wbr>01-<wbr>10-<wbr>NAU_<wbr>PyBNF-<wbr>GroundHogCGR-<wbr>"
            "modified.csv") in card
    assert 'download="2098-01-10-NAU_PyBNF-GroundHogCGR-modified.csv"' in card


def test_each_file_copies_its_path_and_the_validator_command(root):
    from flubnf.settings import HUB
    rid = _run(root, "2098-01-03", [GH])
    path = root / "workroots" / rid / "submission" / GH \
        / f"2098-01-10-{GH}.csv"
    html = client.get("/output").text
    assert f'data-copy="{path}"' in html
    cmd = O.validator_command(str(path), window=False)
    assert cmd == (f'Rscript "{O.VALIDATOR}" "{path}" "{HUB}"')
    assert O.VALIDATOR.is_file()
    assert O.validator_command("x.csv", window=True).endswith(" --window")
    from markupsafe import escape
    assert f'data-copy="{escape(cmd)}"' in html
    assert "navigator.clipboard" in html and "execCommand('copy')" in html


def test_show_in_folder_goes_back_and_warns_when_nothing_opened(root,
                                                                monkeypatch):
    import subprocess
    rid = _run(root, "2098-01-03", [GH])
    f = root / "workroots" / rid / "submission" / GH / f"2098-01-10-{GH}.csv"
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: None)
    r = client.post("/output/reveal", data={"path": str(f)},
                    headers={"referer": f"http://testserver/runs/{rid}"},
                    follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == f"/runs/{rid}"
    assert not ui_state._status.get("flash")
    r = client.post("/output/reveal", data={"path": str(root / "gone.csv")},
                    headers={"referer": "http://testserver/output"},
                    follow_redirects=False)
    assert r.headers["location"] == "/output"
    assert "Nothing opened" in ui_state._status.get("flash", "")
    assert ui_state._status.get("flash_kind") == "warn"


# -------------------------------------------------------------- run page

def _title(page):
    """The run page's title row: the heading, its marks and its action."""
    return page.split('<div class="fc-runhead">', 1)[1].split("</div>", 1)[0]


def test_a_failed_run_names_the_run_output_shows(root):
    failed = _run(root, "2098-01-03", [], status="failed",
                  outcome={"error": "boom"})
    ok = _run(root, "2098-01-03", [OR, GH])
    page = client.get(f"/runs/{failed}").text
    sup = page.split('id="run-supersession"', 1)[1].split("</div>", 1)[0]
    assert "Superseded." in sup and f'href="/runs/{ok}"' in sup
    good = client.get(f"/runs/{ok}").text
    assert "Output shows this run&#39;s files." in good


def test_a_running_run_shows_one_progress_card(root):
    live = _run(root, "2098-01-03", [], status="running")
    ui_state._status["running"] = "all:" + live
    ui_state._status["phase"] = "fitting 3 of 53"
    page = client.get(f"/runs/{live}").text
    assert 'id="run-progress"' in page and "fitting 3 of 53" in page
    assert 'href="/forecast"' in page.split('id="run-progress"', 1)[1]
    assert "Submission files" not in page and 'id="run-noresults"' not in page
    # the card headed "In progress" says it is running: the title does not
    assert ">In progress</h2>" in page
    assert "uk-badge" not in _title(page) and "running" not in _title(page)


def test_the_title_carries_the_status_only_where_nothing_under_it_does(root):
    """A recorded error is said by the "Run failed." alert under the
    title, so the title draws no status; every other ended state, and an
    error with no recorded message, is drawn at the title as the ledger
    draws it (a stop in quiet words)."""
    failed = _run(root, "2098-01-03", [], status="error",
                  outcome={"error": "boom"})
    page = client.get(f"/runs/{failed}").text
    assert 'id="run-error-msg"' in page and "Run failed." in page
    assert "uk-badge" not in _title(page) and "error" not in _title(page)
    # no recorded message, no alert: the title says it failed
    bare = client.get(f"/runs/{_run(root, '2098-01-03', [], status='error')}").text
    assert 'id="run-error-msg"' not in bare
    assert ('<span class="uk-badge uk-badge--error" data-state="error">'
            in _title(bare)
            and '<span class="uk-badge-t">error</span>' in _title(bare))
    for status, state in (("stopped", "neutral"), ("partial", "warn"),
                          ("ok", "ok")):
        head = _title(client.get(
            f"/runs/{_run(root, '2098-01-03', [], status=status)}").text)
        assert (f'<span class="uk-badge uk-badge--{state}" '
                f'data-state="{state}">') in head, status
        assert f'<span class="uk-badge-t">{status}</span>' in head, status
    # a "running" row with no live worker: the app closed mid-run, a warning
    gone = _run(root, "2098-01-03", [], status="running")
    head = _title(client.get(f"/runs/{gone}").text)
    assert ('<span class="uk-badge uk-badge--warn" data-state="warn">'
            in head and '<span class="uk-badge-t">interrupted</span>' in head)


def test_the_run_page_lists_files_as_output_does(root):
    rid = _run(root, "2098-01-03", [GH, OR])
    page = client.get(f"/runs/{rid}").text
    subs = page.split('class="card fc-subs"', 1)[1]
    assert subs.index(OR) < subs.index(GH)            # the Oracle SIHRS first
    assert subs.count("Show in folder") == 2
    assert "hub check" in subs                         # its checks badge
    assert 'href="/static/tabs/output.css"' in page


@pytest.mark.parametrize("extra", [{"oracle": "none"}, {"members": 3}])
def test_a_research_runs_page_says_output_leaves_its_files_out(root, extra):
    def research(asof, dirs):
        rid = _run(root, asof, dirs, extra=extra)
        f = root / "workroots" / rid / "results.json"
        # as a run stores it, by which Output reads it
        f.write_text(json.dumps(dict(json.loads(f.read_text()), spec=json.dumps(
            {"engine": "all", "forecast_date": asof, "extra": extra}))))
        ui_shared._invalidate_scans()
        return rid
    rid = research("2098-01-03", [GH])
    page = client.get(f"/runs/{rid}").text
    assert ("A research run's files stay on this page: Output and the "
            "archive leave them out.") in _html.unescape(page)
    assert "Not on Output." in page
    assert GH in page and GH + ".csv" not in client.get("/output").text
    # nothing to leave out, nothing to say; and a week's own run is shown
    bare = research("2098-01-10", [])
    own = _run(root, "2098-01-17", [GH])
    for r in (bare, own):
        assert "A research run" not in client.get(f"/runs/{r}").text


def test_a_modified_run_is_marked_once_on_its_page_and_quietly_in_storage(
        root):
    from app.core import knobs as K
    rid = _run(root, "2098-01-03", [GH + "-modified"],
               extra=K.write_extra({"pf.particles": 2000}, {}))
    page = client.get(f"/runs/{rid}").text
    head, subs = page.split('class="card fc-subs"', 1)
    # the title carries the warning; the file under it is named -modified
    # and says it no second time
    assert head.count('<span class="uk-badge-t">modified settings</span>') == 1
    assert f"<b>{GH}-modified</b>" in subs
    assert "modified settings</span>" not in subs
    # Storage's row for the run says it in quiet words
    row = client.get("/storage").text.split(f'data-wid="{rid}"', 1)[1] \
        .split("</div>", 1)[0]
    assert '<span class="uk-badge-t">modified settings</span>' in row
    assert "uk-badge--warn" not in row


def test_a_modified_file_says_so_where_the_title_cannot(root):
    """A run with no ledger row (Storage cleared its rows and kept its
    files) has no settings record, so its title carries no "modified
    settings": the -modified file's own row says it."""
    rid = "20980103T120000-0aacd0"
    w = root / "workroots" / rid
    d = w / "submission" / (GH + "-modified")
    d.mkdir(parents=True)
    (d / f"{O._reference_date('2098-01-03')}-{GH}-modified.csv").write_text("x")
    (w / "results.json").write_text(json.dumps(
        {"forecast_date": "2098-01-03", "spec": "", "models": {}}))
    ui_shared._invalidate_scans()
    page = client.get(f"/runs/{rid}").text
    head, subs = page.split('class="card fc-subs"', 1)
    assert "modified settings" not in head and 'id="modified-note"' not in head
    assert f"<b>{GH}-modified</b>" in subs
    assert ('<span class="out-bt"><span class="uk-badge uk-badge--warn" '
            'id="run-sub-mod-1" data-state="warn">') in subs
    assert subs.count('<span class="uk-badge-t">modified settings</span>') == 1


def test_the_medians_are_one_table_by_hub_horizon(root):
    rid = _run(root, "2098-01-03", [GH])
    page = client.get(f"/runs/{rid}").text
    med = page.split('id="run-medians"', 1)[1]
    assert '<th class="num">h0</th>' in med and "1 wk" not in med
    assert med.index("<td>US</td>") < med.index("<td>Ohio</td>")
    assert '<td class="num">12,346</td>' in med and \
        '<td class="num">1,234</td>' in med
    t = O.median_table({"A": {"Ohio": {"1": 1}}, "B": {"Ohio": {"1": 2}}})
    assert list(t["models"]) == ["A", "B"] and t["hs"][0] == "h0"


def test_a_real_time_hub_run_sits_under_forecast(root):
    rid = _run(root, "2098-01-03", [GH])
    page = client.get(f"/runs/{rid}").text
    assert '<a class="tab active" href="/forecast"' in page
    res = _run(root, "2098-01-03", [GH], extra={"members": 3})
    page = client.get(f"/runs/{res}").text
    assert '<a class="tab active" href="/storage"' in page


def test_a_run_on_your_own_data_sits_where_the_hubs_does(root):
    """Real-time under Forecast, which links it; a backtest under Storage."""
    for mode, href in (("realtime", "/forecast?tab=own"),
                       ("vintage", "/storage")):
        rid = _run(root, "2098-01-03", [GH],
                   extra={"dataset": {"id": "kids-0123456789ab", "name": "Kids"},
                          "mode": mode})
        page = client.get(f"/runs/{rid}").text
        assert f'<a class="tab active" href="{href}"' in page, mode


# --------------------------------------------------------------- Storage

def test_storage_rows_read_by_round_and_status(root):
    failed = _run(root, "2098-01-03", [], status="failed",
                  outcome={"error": "boom"})
    html = client.get("/storage").text
    row = html.split(f'data-wid="{failed}"', 1)[1].split("</div>", 1)[0]
    words = run_label.text("2098-01-03")
    assert (f'">{words}<span class="uk-sr"> · run '
            f'{ui_shared._run_time(failed)}</span></a><span class="uk-run-sub">'
            'Not a FluSight round (2098-01-10)</span>') in row
    assert '<span class="uk-badge-t">failed</span>' in row
    led = html.split('id="ledgerfold"', 1)[1].split("</details>", 1)[0]
    # the ledger groups runs by round, said once; each run by its name and
    # its time
    assert led.count('<span class="uk-run-sub">Not a FluSight round '
                     '(2098-01-10)</span></th></tr>') == 1
    when = (f"{failed[4:6]}-{failed[6:8]} "
            f"{failed[9:11]}:{failed[11:13]}:{failed[13:15]}")
    assert (f'<a href="/runs/{failed}">{words}<span class="uk-sr"> · run '
            f'{when}</span></a><span class="uk-run-sub"><span '
            f'aria-hidden="true">run {when}</span></span>') in led
    assert 'id="st-filter"' in led and 'data-lf="research"' in led
    assert 'data-st="failed"' in led
    assert 'id="st-cap"' not in led


def test_the_ledger_says_when_it_holds_more_than_it_shows(root, monkeypatch):
    _run(root, "2098-01-03", [GH])
    _run(root, "2098-01-10", [GH])
    monkeypatch.setattr(ui_storage, "LEDGER_ROWS", 1)
    html = client.get("/storage").text
    assert "Showing the newest 1 of 2 runs." in html


def test_report_archives_carry_one_notice_while_a_run_is_on(root):
    for d in ("2098-01-03", "2098-01-10"):
        (root / "archive" / d).mkdir(parents=True)
        (root / "archive" / d / "report.html").write_text("r")
    ui_state._status["running"] = "all:20980101T000000-abcdef"
    ui_shared._invalidate_scans()
    html = client.get("/storage").text
    sec = html.split('aria-labelledby="h-st-rp"', 1)[1].split("</section>", 1)[0]
    assert sec.count("console run in progress") == 1
    assert sec.count(" disabled ") == 2               # each Delete, with why


def test_the_research_start_is_off_with_its_reason_during_a_run(root):
    ui_state._status["running"] = "all:20980101T000000-abcdef"
    t = client.get("/model/pf2s").text
    card = t.split('id="research-run"', 1)[1].split("</form>", 1)[0]
    assert 'data-uk-reason="rr-start-why"' in card and " disabled " in card
    assert '<span id="rr-particles-n">particles</span>' in card
    ui_state._status["running"] = None
    t = client.get("/model/pf2s").text
    card = t.split('id="research-run"', 1)[1].split("</form>", 1)[0]
    assert "rr-start-why" not in card


def _flagged_csv(root, asof) -> bytes:
    """A real Groundhog file for `asof`: Wyoming alone, its 0.99 level at
    horizon 3 at 1,000 (above 0.1% of its population, under 0.5%)."""
    from app.core import submit as SB
    q = {str(h): {float(L): 6 * (0.5 + L) * (1 + .2 * h)
                  for L in SB.QUANTILES} for h in range(4)}
    q["3"][0.99] = 1000.0
    rows = SB.rows_from_quantiles(q, "56", asof)
    return SB.write_submission(rows, "analogue", asof,
                               root / "made" / asof).read_bytes()


def test_a_file_above_the_hubs_population_limit_is_marked_and_kept(
        root, monkeypatch):
    """Output's card, the earlier date's line and the run page mark a file
    over the hub's population share, each naming the location: a warning
    while its round is open, a quiet mark once it has closed. The file is
    served as written."""
    from app.core import hubcheck as HC
    real = O._date_status
    monkeypatch.setattr(O, "_date_status", lambda ref, today=None, now=None: (
        _due(ref) if ref == "2026-10-17" else real(ref, today=today, now=now)))
    monkeypatch.setattr(HC, "share_rules", lambda: {
        "rules": [{"check": "max_hosp_popn_frac",
                   "targets": ["wk inc flu hosp"],
                   "output_types": ["quantile"], "popn_frac": 0.001}],
        "source": "hub clone", "path": ""})
    files = {}
    for asof in ("2026-10-03", "2026-10-10"):
        rid = _run(root, asof, [GH])
        ref = O._reference_date(asof)
        f = root / "workroots" / rid / "submission" / GH / f"{ref}-{GH}.csv"
        f.write_bytes(_flagged_csv(root, asof))
        files[asof] = (rid, f, f.read_bytes())
    ui_shared._invalidate_scans()
    html = client.get("/output").text
    line_at = html.index('id="fc-2026-10-03"')
    card = html[html.index('id="fc-2026-10-10"'):line_at]
    assert 'uk-badge--warn" id="out-chk-' in card
    assert "Above the hub&#39;s population limit in 1 location" in card
    assert ("Wyoming (56), 1 of 92 values above 587.6 (0.1% of its "
            "population of 587,618); the largest is 1,000") in card
    assert ("More about the hub&#39;s population limit for "
            f"2026-10-17-{GH}.csv") in card
    line = html[line_at:].split("</div>", 1)[0]
    assert "FluSight round 2026-10-10 · closed Wed 2026-10-07</span>" in line
    assert ('uk-badge--neutral" id="out-lpop-' in line
            and "above the hub&#39;s population limit" in line)
    assert "More about the hub&#39;s population limit for 2026-10-10" in line
    assert (f"2026-10-10-{GH}.csv: 1 location, the furthest over Wyoming (56)"
            in line)
    rid, f, before = files["2026-10-03"]
    subs = client.get(f"/runs/{rid}").text.split('class="card fc-subs"', 1)[1]
    assert "Above the hub&#39;s population limit in 1 location" in subs
    assert 'uk-badge--neutral" id="run-chk-' in subs
    assert 'uk-badge--warn" id="run-chk-' not in subs
    assert "Wyoming (56), 1 of 92 values above 587.6" in subs
    got = client.get("/output/download", params={"path": str(f)})
    assert got.status_code == 200 and got.content == before == f.read_bytes()
    # once the newest round has closed too, its card's mark is quiet
    monkeypatch.setattr(O, "_date_status", real)
    html = client.get("/output").text
    card = html[html.index('id="fc-2026-10-10"'):html.index('id="fc-2026-10-03"')]
    assert 'uk-badge--neutral" id="out-chk-' in card
    assert 'uk-badge--warn" id="out-chk-' not in card


def test_a_modified_files_command_checks_it_under_the_hub_name(root):
    rid = _run(root, "2098-01-03", [GH + "-modified"])
    path = root / "workroots" / rid / "submission" / (GH + "-modified") \
        / f"2098-01-10-{GH}-modified.csv"
    cmd = O.validator_command(str(path), window=False)
    assert cmd.endswith('" --as-hub-name')
    assert O.validator_command(str(path), window=True).endswith(
        " --as-hub-name --window")
    from markupsafe import escape
    for page in ("/output", f"/runs/{rid}"):
        assert f'data-copy="{escape(cmd)}"' in client.get(page).text, page

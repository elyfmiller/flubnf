"""A first run with no hub clone (plan step 46): the past weeks that ship
with FluBNF (data/vintages/) run in Vintage, from the shipped file and the
packaged locations table. A real-time run is refused as before, and an
install with anything at the hub path is as it was."""
import html
import json
import re
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core import data as data_mod                 # noqa: E402
from app.core import datasets                         # noqa: E402
from app.core import runs                             # noqa: E402
from app.ui import pipeline                           # noqa: E402
from app.ui import server as srv                      # noqa: E402
from app.ui import shared                             # noqa: E402
from app.ui import state as ui_state                  # noqa: E402
from app.ui import templating                         # noqa: E402
from flubnf import vintages as shipped                # noqa: E402

import served_dom as SD                               # noqa: E402

needs_js = pytest.mark.skipif(not SD.HAVE_JS, reason="no JavaScript engine")
client = TestClient(srv.app)
WEEK = "2025-12-20"


@pytest.fixture()
def nohub(tmp_path, monkeypatch, hub_check_real, shipped_vintages):
    """No folder at the hub path, and the shipped weeks as they are."""
    gone = tmp_path / "nohub"
    monkeypatch.setattr(data_mod, "HUB", gone)
    monkeypatch.setattr(data_mod, "ARCHIVE",
                        gone / "auxiliary-data" / "target-data-archive")
    monkeypatch.setattr(data_mod, "LOCATIONS",
                        gone / "auxiliary-data" / "locations.csv")
    monkeypatch.setattr(runs, "APP_STATE", tmp_path / "state")
    monkeypatch.setattr(templating, "_platform", lambda: "linux")
    status, form = dict(ui_state._status), dict(ui_state._last_form)
    log = list(ui_state._status.get("log") or [])
    ui_state._last_form.clear()
    ui_state._status.update(running=None, flash=None, flash_detail=None)
    shared._invalidate_scans()
    yield gone
    ui_state._status.clear()
    ui_state._status.update(status)
    ui_state._status["log"][:] = log
    ui_state._last_form.clear()
    ui_state._last_form.update(form)
    shared._invalidate_scans()


def _post(**fields):
    ui_state._status.update(running=None, flash=None, flash_detail=None)
    return client.post("/run", data={
        "forecast_date": WEEK, "locations": ["Ohio"], "engine": "analogue",
        "mode": "vintage", **fields}, follow_redirects=False)


@pytest.fixture()
def started(nohub, monkeypatch):
    got = []
    monkeypatch.setattr(pipeline, "_run_all", got.append)
    return got


def test_a_shipped_week_starts_and_reads_the_shipped_file(started):
    for week in shipped.weeks():
        _post(forecast_date=week)
        assert ui_state._status.get("flash") is None, week
        assert started[-1].forecast_date == week
        assert started[-1].extra["mode"] == "vintage"
        path, kind = data_mod.spec_source(started[-1])
        assert (path, kind) == (shipped.shipped_path(week), "vintage")
    assert len(started) == len(shipped.weeks())


def test_what_is_not_a_shipped_vintage_week_is_refused(started, nohub):
    newest = shipped.weeks()[-1]
    for fields in ({"mode": "realtime", "forecast_date": newest},
                   {"mode": "", "forecast_date": newest},
                   {"forecast_date": "2025-12-13"},
                   {"forecast_date": ""}):
        _post(**fields)
        assert not started, fields
        assert ui_state._status["flash"] == \
            f"Not run: no FluSight data (there is no hub folder at {nohub})."
        assert ui_state._status["flash_detail"] == (
            "To fetch it, run ./setup.sh and relaunch the console. Without "
            f"it, Forecast's Vintage runs the {len(shipped.weeks())} past "
            "weeks that come with FluBNF.")


def test_the_page_opens_on_the_weeks_that_run(nohub):
    page = client.get("/forecast?tab=hub").text
    alert = page.split('id="fc-hub-missing"', 1)[1].split("</div>", 1)[0]
    assert (f"Until then, you can try the {len(shipped.weeks())} past weeks "
            "that come with FluBNF.") in alert
    assert 'id="mode-field" value="vintage"' in page
    # off, and the alert says why
    assert re.search(r'data-mode="realtime" aria-pressed="false" disabled '
                     r'aria-describedby="fc-hub-missing"', page)
    pick = page.split('id="vintage-pick"', 1)[1].split("</select>", 1)[0]
    assert sorted(re.findall(r'<option value="([\d-]+)"', pick)) == \
        shipped.weeks()


@needs_js
@pytest.mark.parametrize("hub", [False, True])
def test_the_pages_script_keeps_the_mode_that_runs(nohub, tmp_path, hub):
    """Without a hub the script posts Vintage whatever mode this browser
    last used, and leaves that memory as it was; with one it follows it."""
    if hub:
        (nohub / "auxiliary-data").mkdir(parents=True)
    page = client.get("/forecast?tab=hub").text
    inline = [s for s in re.findall(r"<script>(.*?)</script>", page, re.S)
              if "'fcmode'" in s and "setMode" in s]
    assert len(inline) == 1
    (tmp_path / "inline.js").write_text(inline[0], encoding="utf-8")
    got = SD.run(tmp_path, page, [tmp_path / "inline.js"], """
      function mode() { return document.getElementById("mode-field").value; }
      var out = [mode(), KEPT.fcmode];
      document.querySelector('[data-mode="vintage"]').fire("click");
      out.push(mode(), KEPT.fcmode);
      return out;""", prelude="""
      var KEPT = {fcmode: "realtime"};
      var localStorage = {
        getItem: function (k) { return KEPT[k] || null; },
        setItem: function (k, v) { KEPT[k] = v; }};
      function CustomEvent(type, init) {
        this.type = type; this.detail = (init || {}).detail; }""")
    assert got == (["realtime", "realtime", "vintage", "vintage"] if hub
                   else ["vintage", "realtime", "vintage", "realtime"])


def test_the_form_says_its_runs_have_no_scores(nohub):
    no = "No scores: they are relative to FluSight-baseline, and there is no"
    page = client.get("/forecast?tab=hub").text
    assert no in page and "Baseline: FluSight-baseline" not in page
    (nohub / "auxiliary-data").mkdir(parents=True)
    page = client.get("/forecast?tab=hub").text
    assert no not in page and "Baseline: FluSight-baseline" in page


def test_a_quick_run_is_of_a_shipped_week(started, nohub):
    """A model page's Quick run opens on a week that runs and posts the
    mode that runs it; with a hub it posts no mode, as before."""
    page = client.get("/model/analogue").text
    form = page.split('class="md-form"', 1)[1].split("</form>", 1)[0]
    fields = dict(re.findall(r'<input[^>]* name="([a-z_]+)"[^>]*? value="'
                             r'([^"]*)"', form))
    assert fields["forecast_date"] in shipped.weeks()
    assert fields["mode"] == "vintage"
    _post(**fields)
    assert started and started[-1].forecast_date == fields["forecast_date"]
    (nohub / "auxiliary-data").mkdir(parents=True)
    page = client.get("/model/analogue").text
    form = page.split('class="md-form"', 1)[1].split("</form>", 1)[0]
    assert 'name="mode"' not in form


def test_the_research_run_is_of_a_shipped_week(started, nohub,
                                               pf_engine_ready):
    """The two-strain page's form too; with a hub it posts no mode."""
    def fields():
        page = client.get("/model/pf2s").text
        form = page.split('class="md-form"', 1)[1].split("</form>", 1)[0]
        return dict(re.findall(r'<input[^>]* name="([a-z_]+)"[^>]*? value="'
                               r'([^"]*)"', form))
    got = fields()
    assert got["origin"] == "research" and got["mode"] == "vintage"
    assert got["forecast_date"] in shipped.weeks()
    _post(**got)
    assert ui_state._status.get("flash") is None
    assert started and started[-1].forecast_date == got["forecast_date"]
    (nohub / "auxiliary-data").mkdir(parents=True)
    assert "mode" not in fields()


def test_the_form_for_your_own_data_is_as_it_was(nohub, monkeypatch,
                                                 tmp_path):
    """A dataset needs no hub: its form keeps both modes and is not told
    of the FluSight weeks."""
    monkeypatch.setattr(datasets, "ROOT", tmp_path / "datasets")
    raw = (Path(__file__).parent / "fixtures"
           / "grouped-template-population-head.csv").read_bytes()
    r = client.post("/data/datasets",
                    files={"file": ("kids.csv", raw, "text/csv")},
                    data={"name": "Kids", "kind": "count"},
                    follow_redirects=False)
    ds = r.headers["location"].split("source=")[1].split("#")[0]
    page = client.get(f"/forecast?source={ds}").text
    assert 'id="mode-field" value="realtime"' in page
    assert not re.search(r'data-mode="realtime"[^>]* disabled', page)
    assert "EXAMPLES = 0" in page and "past weeks that come" not in page
    assert "Baseline: persistence, built from your own data" in page


def test_home_and_data_say_the_weeks_can_be_run(nohub):
    n = len(shipped.weeks())
    home, data = "/?tab=hub", "/data?tab=hub"
    assert (f"The {n} past weeks that come with FluBNF run without it."
            in client.get(home).text)
    assert (f"Until then, Forecast can run the {n} past weeks that come "
            "with FluBNF.") in client.get(data).text
    nohub.mkdir()
    for page in (home, data):
        assert "past weeks that come with" not in client.get(page).text


@pytest.mark.parametrize("left", ["empty", "folder", "sparse", "clone"])
def test_anything_at_the_hub_path_is_as_it_was(started, nohub, left):
    """A clone that lacks its data is to be mended, and a clone that has it
    reads its own files."""
    nohub.mkdir()
    if left == "folder":
        (nohub / "x").write_text("")
    if left == "sparse":
        (nohub / ".git").mkdir()
    if left == "clone":
        (nohub / "auxiliary-data").mkdir()
    assert data_mod.example_weeks() == []
    assert data_mod.locations_file() == data_mod.LOCATIONS
    page = client.get("/forecast?tab=hub").text
    assert 'id="mode-field" value="realtime"' in page
    assert "Until then, you can try" not in page
    assert not re.search(r'data-mode="realtime"[^>]* disabled', page)
    _post()
    assert bool(started) == (left == "clone")


def test_the_packaged_table_is_the_hubs():
    """The table a run copies without a hub: the 53, with populations."""
    import pandas as pd
    t = pd.read_csv(data_mod.PACKAGED_LOCATIONS, dtype=str)
    assert len(t) == 53 and {"location", "location_name", "abbreviation",
                             "population"} <= set(t.columns)
    assert t.population.astype(float).gt(0).all()


@pytest.mark.parametrize("week", [WEEK, shipped.weeks()[-1]])
def test_a_run_of_a_shipped_week_ends_with_its_files(nohub, monkeypatch,
                                                     week):
    """The console's own run, from the form to the export file, with
    nothing at the hub path."""
    monkeypatch.setattr(pipeline, "_sleep_guard", lambda: None)
    assert _post(forecast_date=week).status_code == 303
    (row,) = runs.Ledger().rows(5)
    out = json.loads(row["outcome"]) if isinstance(row["outcome"], str) \
        else row["outcome"]
    assert row["status"] == "ok", out
    src = out["data_source"]
    assert src["kind"] == "vintage" and src["newest_week"] == week
    assert src["sha256"] == data_mod.file_sha256(shipped.shipped_path(week))
    assert src["locations_sha256"] == \
        data_mod.file_sha256(data_mod.PACKAGED_LOCATIONS)
    # why there are no scores is one line of the run's results and of its
    # report, whether or not the week can be scored yet; no step failed
    why = ("scores are relative to the hub's FluSight-baseline, and there is "
           "no hub folder")
    assert out["scores_none"] == why
    assert not [k for k in out if k.endswith("score_error")]
    page = html.unescape(client.get(f"/runs/{row['run_id']}").text)
    assert f'<th scope="row">Scores</th><td>none: {why}</td>' in page
    assert "Partial-run detail" not in page
    rep = html.unescape(client.get(f"/runs/{row['run_id']}/report").text)
    assert f"could not be scored: {why}" in rep
    assert "no scored weeks yet" not in rep
    files = [f for k in ("exports", "submissions")
             for f in (out.get(k) or {}).values()]
    assert files and all(Path(f).is_file() for f in files)
    assert not nohub.exists()

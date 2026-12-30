"""A first run with no hub clone (plan step 46): the past weeks that ship
with FluBNF (data/vintages/) run in Vintage, from the shipped file and the
packaged locations table. A real-time run is refused as before, and an
install with anything at the hub path is as it was."""
import json
import re
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import flubnf.settings as fs                          # noqa: E402
from app.core import data as data_mod                 # noqa: E402
from app.core import runs                             # noqa: E402
from app.core.knobs import MEMBERS                    # noqa: E402
from app.ui import pipeline                           # noqa: E402
from app.ui import server as srv                      # noqa: E402
from app.ui import shared                             # noqa: E402
from app.ui import state as ui_state                  # noqa: E402
from app.ui import templating                         # noqa: E402
from flubnf import vintages as shipped                # noqa: E402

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
    assert re.search(r'data-mode="realtime" aria-pressed="false" disabled',
                     page)
    pick = page.split('id="vintage-pick"', 1)[1].split("</select>", 1)[0]
    assert sorted(re.findall(r'<option value="([\d-]+)"', pick)) == \
        shipped.weeks()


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


def test_a_run_of_a_shipped_week_ends_with_its_files(nohub, monkeypatch):
    """The console's own run, from the form to the export file, with
    nothing at the hub path."""
    monkeypatch.setattr(pipeline, "_sleep_guard", lambda: None)
    assert _post().status_code == 303
    (row,) = runs.Ledger().rows(5)
    out = json.loads(row["outcome"]) if isinstance(row["outcome"], str) \
        else row["outcome"]
    assert row["status"] == "ok", out
    src = out["data_source"]
    assert src["kind"] == "vintage" and src["newest_week"] == WEEK
    assert src["sha256"] == data_mod.file_sha256(shipped.shipped_path(WEEK))
    assert src["locations_sha256"] == \
        data_mod.file_sha256(data_mod.PACKAGED_LOCATIONS)
    # the console's one line about its scores names what is missing, and no
    # button that cannot fetch it
    assert out[f"{MEMBERS[1]}_score_error"] == (
        "scores are relative to the hub's FluSight-baseline, and there is no "
        f"hub folder at {fs.HUB}.")[:200]
    files = [f for k in ("exports", "submissions")
             for f in (out.get(k) or {}).values()]
    assert files and all(Path(f).is_file() for f in files)
    assert not nohub.exists()

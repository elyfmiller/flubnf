"""Resume and re-run without re-entering parameters.

Retrospective: a stopped or interrupted season offers a one-click Resume
that POSTs /retro/run with mode=resume and its run record's settings
(retro.resume_form_fields); unrecorded seasons get no button.

Console: a stopped or failed run offers "Run again from the start",
re-submitting the ledger's stored spec through /run (a fresh run: console
fits hold no checkpoint). Both shortcuts carry their form's data-guard and
are refused server-side while another run holds the engine.
"""
import inspect
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pytest                                       # noqa: E402
from fastapi.testclient import TestClient           # noqa: E402

import app.core.runs as runs_mod                    # noqa: E402
from app.core import data as core_data              # noqa: E402
from app.core import retro                          # noqa: E402
from app.core import ttlcache                       # noqa: E402
from app.core.engines import analogue as an_engine  # noqa: E402
from app.ui import server as srv                    # noqa: E402
from app.ui.routes import retro as ui_retro         # noqa: E402
from app.ui import pipeline as ui_pipeline          # noqa: E402
from app.ui import retro_seasons as ui_retro_seasons  # noqa: E402
from app.ui import state as ui_state                # noqa: E402

client = TestClient(srv.app)

SEASON = "2025-26"          # always in available_seasons (bounds fallback)
SATURDAY = "2025-12-06"     # a real Saturday: /run must not snap it


@pytest.fixture(autouse=True)
def _isolated_state():
    """Snapshot and restore every module-level store a run start mutates."""
    status_before = dict(ui_state._status)
    retro_before = dict(ui_retro_seasons._retro_status)
    stop_before = set(ui_retro_seasons._retro_stop)
    claim_before = dict(ui_retro_seasons._retro_claim_at)
    form_before = dict(ui_state._last_form)
    ttlcache.clear_all()
    yield
    ui_state._status.clear(); ui_state._status.update(status_before)
    ui_retro_seasons._retro_status.clear(); ui_retro_seasons._retro_status.update(retro_before)
    ui_retro_seasons._retro_stop.clear(); ui_retro_seasons._retro_stop.update(stop_before)
    ui_retro_seasons._retro_claim_at.clear(); ui_retro_seasons._retro_claim_at.update(claim_before)
    ui_state._last_form.clear(); ui_state._last_form.update(form_before)
    ttlcache.clear_all()


# ------------------------------------------------- retro.resume_form_fields

SETTINGS = {"season": SEASON, "scope": "custom",
            "locations": ["Ohio", "Utah"], "particles": 4000,
            "replicates": 2, "width": 3, "engine": "pf",
            "groundhog_local_pools": an_engine.shipped_local_pools()}


def test_resume_form_fields_reproduces_a_scoped_record():
    meta = {"season": "2024-25",
            "settings": {"season": "2024-25", "scope": "panel6",
                         "locations": ["Alaska", "New York"],
                         "particles": 10_000, "replicates": 3,
                         "width": 6, "engine": "pf"}}
    # national="0": the record is states only and a resume must keep THAT
    # scope (US is default-on, so it would otherwise widen mid-season)
    assert retro.resume_form_fields(meta) == {
        "season": "2024-25", "mode": "resume", "locations": "panel6",
        "custom_locations": [], "particles": 10_000, "replicates": 3,
        "width": 6, "engine": "pf", "national": "0"}
    # the all scope passes through the same way
    meta["settings"]["scope"] = "all"
    assert retro.resume_form_fields(meta)["locations"] == "all"
    # a record whose own list names the national row resumes WITH it
    meta["settings"]["locations"] = ["Alaska", "New York", "US"]
    assert retro.resume_form_fields(meta)["national"] == "1"


def test_resume_form_fields_custom_and_unscoped_records_name_locations():
    # a custom scope resubmits its list verbatim
    f = retro.resume_form_fields({"settings": dict(SETTINGS)})
    assert f["locations"] == "custom"
    assert f["custom_locations"] == ["Ohio", "Utah"]
    assert f["mode"] == "resume"
    # a record with a list but no scope resubmits it as a custom selection
    s = dict(SETTINGS); s.pop("scope")
    f2 = retro.resume_form_fields({"settings": s})
    assert f2["locations"] == "custom"
    assert f2["custom_locations"] == ["Ohio", "Utah"]


def test_resume_form_fields_absent_for_unrecorded_runs():
    assert retro.resume_form_fields({}) is None
    assert retro.resume_form_fields({"status": "stopped"}) is None
    assert retro.resume_form_fields({"settings": {}}) is None
    # a record with neither a scope nor a location list cannot be resubmitted
    assert retro.resume_form_fields(
        {"settings": {"season": SEASON, "particles": 4000}}) is None


# ------------------------------------------------- retro card resume button

def _season_card(**over):
    base = {"name": "2098-99", "total": 30, "done": 3, "seal": False,
            "rel": None, "settings": [("season", "2098-99")], "archives": [],
            "status": "stopped", "running": False, "paused": False,
            "active": False, "elapsed_s": None, "mean_s": None,
            "weeks_measured": 0, "eta_s": None, "finished_utc": None,
            "scored": False, "resume_fields": None}
    base.update(over)
    return base


def _render_retro(seasons):
    return srv.templates.env.get_template("retro.html").render(
        active="Retrospective", seasons=seasons, state_names=["Ohio"],
        engine_ok=True)


def test_stopped_season_card_offers_resume_with_recorded_settings():
    rf = {"season": "2098-99", "mode": "resume", "locations": "custom",
          "custom_locations": ["Ohio", "Utah"], "particles": 4000,
          "replicates": 2, "width": 3, "engine": "pf"}
    html = _render_retro([_season_card(resume_fields=rf)])
    assert '<form method="post" action="/retro/run" class="resume-run">' in html
    seg = html.split('class="resume-run"')[1].split("</form>")[0]
    assert 'name="mode" value="resume"' in seg
    assert 'name="season" value="2098-99"' in seg
    assert 'name="particles" value="4000"' in seg
    assert 'name="replicates" value="2"' in seg
    assert 'name="width" value="3"' in seg
    assert 'name="engine" value="pf"' in seg
    assert seg.count('name="custom_locations"') == 2
    # the same guard kind as the form it shortcuts, and honest copy
    assert 'data-guard="retro-run"' in seg
    assert ">Resume</button>" in seg
    # what Resume does is the page's one "?" (G28: its own "?" went)
    assert "from its last completed week with the recorded settings" in html


def test_season_without_recorded_settings_gets_no_resume_button():
    html = _render_retro([_season_card(resume_fields=None)])
    assert 'class="resume-run"' not in html
    # no guarded Resume on the card (the start-over modal's Resume is not a
    # card button)
    assert 'data-guard="retro-run">Resume' not in html
    # the form path remains
    assert 'action="/retro/run"' in html


def test_paused_card_keeps_its_own_resume_and_no_shortcut_form():
    html = _render_retro([_season_card(status="paused", running=False,
                                       paused=True, active=True)])
    # the live-worker resume (clears the PAUSE flag) is untouched
    assert 'action="/retro/2098-99/resume"' in html
    assert 'class="resume-run"' not in html


def test_retro_index_wires_resume_for_stopped_and_interrupted(tmp_path,
                                                              monkeypatch):
    monkeypatch.setattr(ui_retro_seasons, "RETRO_ROOT", tmp_path)
    monkeypatch.setattr(ui_retro_seasons, "RETRO_SEAL", tmp_path / "noseal")
    root = tmp_path / SEASON
    retro.write_meta(root, {"season": SEASON, "status": "stopped",
                            "settings": dict(SETTINGS), "total_weeks": 30})
    ttlcache.clear_all()
    html = client.get("/retro").text
    assert 'class="resume-run"' in html
    assert f'name="season" value="{SEASON}"' in html
    assert 'name="particles" value="4000"' in html
    # a stale-heartbeat record reads interrupted and offers the same resume
    retro.write_meta(root, {"season": SEASON, "status": "running",
                            "heartbeat_utc": time.time() - 10_000,
                            "settings": dict(SETTINGS), "total_weeks": 30})
    ttlcache.clear_all()
    html = client.get("/retro").text
    assert "interrupted" in html
    assert 'class="resume-run"' in html
    # without recorded settings the button is absent and the form remains
    retro.write_meta(root, {"season": SEASON, "status": "stopped",
                            "total_weeks": 30})
    ttlcache.clear_all()
    html = client.get("/retro").text
    assert 'class="resume-run"' not in html
    assert 'action="/retro/run"' in html


# -------------------------------------------- retro resume POST, end to end

def test_retro_resume_post_launches_with_the_recorded_settings(tmp_path,
                                                               monkeypatch,
                                                               pf_engine_ready):
    monkeypatch.setattr(ui_retro_seasons, "RETRO_ROOT", tmp_path)
    monkeypatch.setattr(ui_retro_seasons, "RETRO_SEAL", tmp_path / "noseal")
    root = tmp_path / SEASON
    retro.write_meta(root, {"season": SEASON, "status": "stopped",
                            "settings": dict(SETTINGS), "total_weeks": 30})
    wk = root / "weeks" / "2025-11-01"
    wk.mkdir(parents=True)
    (wk / "samples.json").write_text("{}")
    launched = []
    monkeypatch.setattr(ui_retro, "_retro_bg",
                        lambda *a: launched.append(a))
    fields = retro.resume_form_fields(retro.read_meta(root))
    r = client.post("/retro/run", data=fields, follow_redirects=False)
    assert r.status_code == 303
    # the worker receives exactly the recorded settings (scope, engine,
    # national=False for a states-only record, and the two off-default
    # numbers as the settings they are)
    assert launched == [(SEASON, ["Ohio", "Utah"], 3, 2, 4000,
                         {"scope": "custom", "engine": "pf",
                          "national": False,
                          "knobs": {"pf.particles": 4000,
                                    "pf.replicates": 2}}, "pf")]
    # mode=resume: the completed week was neither archived nor discarded
    assert (wk / "samples.json").is_file()
    assert ui_retro_seasons._retro_status[SEASON] == "running"


def test_retro_resume_post_refused_over_a_console_run(tmp_path, monkeypatch):
    monkeypatch.setattr(ui_retro_seasons, "RETRO_ROOT", tmp_path)
    monkeypatch.setattr(ui_retro_seasons, "RETRO_SEAL", tmp_path / "noseal")
    root = tmp_path / SEASON
    retro.write_meta(root, {"season": SEASON, "status": "stopped",
                            "settings": dict(SETTINGS), "total_weeks": 30})
    launched = []
    monkeypatch.setattr(ui_retro, "_retro_bg", lambda *a: launched.append(a))
    ui_retro_seasons._retro_status.clear()
    ui_state._status.update({"running": "all:20990101T000000-abc",
                        "run_label": "2099-01-02 · 3 state(s) + US"})
    fields = retro.resume_form_fields(retro.read_meta(root))
    r = client.post("/retro/run", data=fields, follow_redirects=False)
    assert r.status_code == 303
    assert launched == []
    assert SEASON not in ui_retro_seasons._retro_status
    assert "console run holds the engine" in ui_state._status.get("flash", "")


# ----------------------------------------------------- console run again

def _ledger_row(tmp_path, monkeypatch, spec, status="stopped"):
    """A tmp ledger holding one closed run with `spec`; returns run_id."""
    monkeypatch.setattr(runs_mod, "APP_STATE", tmp_path)
    led = runs_mod.Ledger()
    rid = led.open_run(spec, Path("pending"), {})
    led.close_run(rid, status, {})
    return rid


def test_rerun_reposts_the_stored_spec_verbatim(tmp_path, monkeypatch):
    spec = runs_mod.RunSpec(engine="all", forecast_date=SATURDAY,
                            locations=["Ohio", "US"], weeks_to_drop=1,
                            replicates=2)
    rid = _ledger_row(tmp_path, monkeypatch, spec)
    monkeypatch.setattr(ui_retro_seasons, "RETRO_ROOT", tmp_path / "retro")
    monkeypatch.setattr(ui_retro_seasons, "RETRO_SEAL", tmp_path / "noseal")
    monkeypatch.setattr(core_data, "vintage_path", lambda d: tmp_path)
    started = []
    monkeypatch.setattr(ui_pipeline, "_run_all", lambda s: started.append(s))
    ui_state._status.update({"running": None})
    r = client.post(f"/runs/{rid}/rerun", follow_redirects=False)
    assert r.status_code == 303
    assert len(started) == 1
    # verbatim, plus the run type the ledger now records (older rows rerun
    # as real-time)
    import dataclasses
    # Since the model knobs, a value off the shipped one (here replicates
    # and weeks to drop) is recorded as a knob by the NEW run. The row's
    # settings table is its own: the new run writes one as it opens.
    assert started[0].to_json() == dataclasses.replace(
        spec, extra={"mode": "realtime",
                     "knobs": {"pf.replicates": 2,
                               "run.weeks_to_drop": 1}}).to_json()


def _strip_record(rid):
    """A row as one was written before 2026-12-30: no settings table."""
    import json
    db = runs_mod.Ledger()._db
    d = json.loads(db.execute("SELECT spec_json FROM runs WHERE run_id=?",
                              (rid,)).fetchone()[0])
    assert d["extra"].pop("settings_table")
    db.execute("UPDATE runs SET spec_json=? WHERE run_id=?",
               (json.dumps(d, sort_keys=True), rid))
    db.commit()


@pytest.mark.parametrize("old", [False, True])
def test_rerun_never_takes_a_default_that_has_moved(tmp_path, monkeypatch,
                                                    old):
    """A shipped run stores no value it left alone, so its re-run takes the
    form's: refused, in words, once one of them is another."""
    import dataclasses

    from app.core import knobs as K
    rid = _ledger_row(tmp_path, monkeypatch, runs_mod.RunSpec(
        engine="all", forecast_date=SATURDAY, locations=["Ohio", "US"]))
    if old:
        _strip_record(rid)
    monkeypatch.setattr(ui_retro_seasons, "RETRO_ROOT", tmp_path / "retro")
    monkeypatch.setattr(ui_retro_seasons, "RETRO_SEAL", tmp_path / "noseal")
    monkeypatch.setattr(core_data, "vintage_path", lambda d: tmp_path)
    started = []
    monkeypatch.setattr(ui_pipeline, "_run_all", lambda s: started.append(s))
    ui_state._status.update({"running": None})
    client.post(f"/runs/{rid}/rerun", follow_redirects=False)
    assert len(started) == 1 and "oracle" not in started[0].extra
    ui_state._status.update({"running": None})
    reg = tuple(dataclasses.replace(k, default=0.25)
                if k.key == "oracle.w" else k for k in K.REGISTRY)
    monkeypatch.setattr(K, "REGISTRY", reg)
    monkeypatch.setattr(K, "BY_KEY", {k.key: k for k in reg})
    r = client.post(f"/runs/{rid}/rerun", follow_redirects=False)
    assert r.status_code == 303 and len(started) == 1
    assert ui_state._status.get("running") is None
    assert ui_state._status.get("flash", "") == (
        "Not re-run: Oracle blend weight was 0.5 by default and is 0.25 now.")


def test_rerun_refused_when_settings_were_not_recorded(tmp_path, monkeypatch):
    monkeypatch.setattr(runs_mod, "APP_STATE", tmp_path)   # empty ledger
    started = []
    monkeypatch.setattr(ui_pipeline, "_run_all", lambda s: started.append(s))
    r = client.post("/runs/20980101T000000-abcdef/rerun",
                    follow_redirects=False)
    assert r.status_code == 303
    assert started == []
    assert ui_state._status.get("running") is None
    assert "were not recorded" in ui_state._status.get("flash", "")


def test_rerun_refuses_a_spec_the_form_path_cannot_reproduce(tmp_path,
                                                             monkeypatch):
    # a non-default jitter the form cannot express: refuse rather than run
    # with the console defaults
    spec = runs_mod.RunSpec(engine="pf", forecast_date=SATURDAY,
                            locations=["Ohio", "US"], jitter=0.55)
    rid = _ledger_row(tmp_path, monkeypatch, spec)
    started = []
    monkeypatch.setattr(ui_pipeline, "_run_all", lambda s: started.append(s))
    r = client.post(f"/runs/{rid}/rerun", follow_redirects=False)
    assert r.status_code == 303
    assert started == []
    assert ui_state._status.get("running") is None
    flash = ui_state._status.get("flash", "")
    assert "Not re-run" in flash and "jitter" in flash
    assert "cannot reproduce" in ui_state._status.get("flash_detail", "")


@pytest.mark.parametrize("moved", [{"output.tail_cap": 10.0},
                                   {"output.tail_hist": 0.99}])
def test_rerun_refuses_rate_change_rows_with_a_moved_tail(
        tmp_path, monkeypatch, moved):
    """The form refuses the pair, and a run of it would leave the rate-change
    rows out of its files: a re-run says so instead."""
    from app.core import knobs
    started = []
    monkeypatch.setattr(ui_retro_seasons, "RETRO_ROOT", tmp_path / "retro")
    monkeypatch.setattr(ui_retro_seasons, "RETRO_SEAL", tmp_path / "noseal")
    monkeypatch.setattr(core_data, "vintage_path", lambda d: tmp_path)
    monkeypatch.setattr(ui_pipeline, "_run_all", lambda s: started.append(s))
    for rows in (True, False):
        ui_state._status.update({"running": None})
        ui_state._status.pop("flash", None)
        extra = {}
        knobs.write_extra({**moved, **({"output.rate_change_pmf": True}
                                       if rows else {})}, extra)
        rid = _ledger_row(tmp_path, monkeypatch, runs_mod.RunSpec(
            engine="all", forecast_date=SATURDAY, locations=["Ohio", "US"],
            extra=extra))
        client.post(f"/runs/{rid}/rerun", follow_redirects=False)
        flash = ui_state._status.get("flash") or ""
        assert (started == []) is rows, flash
        assert ("Not re-run: Rate-change rows cannot go with" in flash) \
            is rows, flash


def test_rerun_refused_while_a_retrospective_replays(tmp_path, monkeypatch):
    spec = runs_mod.RunSpec(engine="all", forecast_date=SATURDAY,
                            locations=["Ohio", "US"])
    rid = _ledger_row(tmp_path, monkeypatch, spec)
    monkeypatch.setattr(ui_retro_seasons, "RETRO_ROOT", tmp_path / "retro")
    monkeypatch.setattr(ui_retro_seasons, "RETRO_SEAL", tmp_path / "noseal")
    monkeypatch.setattr(core_data, "vintage_path", lambda d: tmp_path)
    started = []
    monkeypatch.setattr(ui_pipeline, "_run_all", lambda s: started.append(s))
    ui_state._status.update({"running": None})
    ui_retro_seasons._retro_status["2097-98"] = "running"
    r = client.post(f"/runs/{rid}/rerun", follow_redirects=False)
    assert r.status_code == 303
    assert started == []
    assert ui_state._status.get("running") is None
    assert "Not run: a replay holds the engine" in ui_state._status.get(
        "flash", "")


def test_rerun_refused_while_a_console_run_is_fitting(tmp_path, monkeypatch):
    spec = runs_mod.RunSpec(engine="all", forecast_date=SATURDAY,
                            locations=["Ohio", "US"])
    rid = _ledger_row(tmp_path, monkeypatch, spec, status="error")
    monkeypatch.setattr(ui_retro_seasons, "RETRO_ROOT", tmp_path / "retro")
    monkeypatch.setattr(ui_retro_seasons, "RETRO_SEAL", tmp_path / "noseal")
    monkeypatch.setattr(core_data, "vintage_path", lambda d: tmp_path)
    started = []
    monkeypatch.setattr(ui_pipeline, "_run_all", lambda s: started.append(s))
    ui_retro_seasons._retro_status.clear()
    ui_state._status.update({"running": "all:20990101T000000-abc"})
    r = client.post(f"/runs/{rid}/rerun", follow_redirects=False)
    assert r.status_code == 303
    assert started == []
    assert ui_state._status["running"] == "all:20990101T000000-abc"  # untouched


# ------------------------------------------------ console card and run page

def _render_forecast(row):
    from app.ui.forecast_aids import member_rows
    return srv.templates.env.get_template("forecast.html").render(
        mr=member_rows("all", dataset=False, fits=True),
        active="Forecast", engines=ui_state.ENGINES, status={"running": None},
        ledger=[row], all_locs=["Ohio"], locations_error="",
        form={"forecast_date": SATURDAY, "locations": ["all"],
              "engine": "all", "weeks_to_drop": 0, "weeks_to_nowcast": 0,
              "replicates": 3, "members": 2},
        elapsed0=None, series_json="{}", fanq_json="{}",
        model_names_json="{}", run_obs_json="{}", fc_date="")


def test_a_completed_run_with_fit_failures_is_partial_not_failed():
    """A completed run with some fit failures is "partial" (warn pill, rerun
    offered), not "failed"; "failed"/"error" are for runs that died."""
    # the module that runs a console forecast (datasets_ui.py holds the same
    # line for dataset runs, so a scan of the package would pass vacuously)
    runner = inspect.getsource(inspect.getmodule(ui_pipeline._run_all))
    assert '"partial" if fails else "ok"' in runner, (
        "close_run went back to branding a completed run failed for "
        "per-cell fit failures")
    ui = Path(__file__).resolve().parents[1] / "ui"
    for p in sorted(ui.rglob("*.py")):
        assert '"failed" if fails' not in p.read_text(encoding="utf-8"), p
    row = {"run_id": "20980101T000000-abcdef", "label": "L",
           "status": "partial", "chips": "159 Oracle SIHRS fits", "has_report": True,
           "spec": "{}", "elapsed_s": None}
    html = _render_forecast(row)
    assert ('<span class="uk-badge uk-badge--warn" id="fc-latest-status" data-state="warn">' in html
            and '<span class="uk-badge-t">partial</span>' in html), \
        "the partial badge should warn, not condemn"
    assert f'action="/runs/{row["run_id"]}/rerun"' in html, (
        "a partial run must still offer the rerun")


def test_latest_run_card_offers_rerun_for_stopped_and_failed_only():
    row = {"run_id": "20980101T000000-abcdef", "label": "L",
           "status": "stopped", "chips": "", "has_report": False,
           "spec": "{}", "elapsed_s": None}
    html = _render_forecast(row)
    assert f'action="/runs/{row["run_id"]}/rerun"' in html
    # a stop is the reader's own: its status in quiet words, as on Storage
    # and the run page
    assert ('<span class="uk-badge uk-badge--neutral" id="fc-latest-status" '
            'data-state="neutral">') in html
    assert '<span class="uk-badge-t">stopped</span>' in html
    # an interrupted run (the app closed mid-run) still warns
    gone = _render_forecast(dict(row, status="interrupted"))
    assert ('<span class="uk-badge uk-badge--warn" id="fc-latest-status" '
            'data-state="warn">') in gone
    # the honest wording, in the button itself: a fresh run, never a resume
    assert 'data-guard="console-run">Run again from the start</button>' in html
    assert "resume" not in html.split('/rerun"')[1].split("</form>")[0].lower()
    for ok_status in ("ok", "running"):
        html = _render_forecast(dict(row, status=ok_status))
        assert "/rerun" not in html
    # a row without a recorded spec gets no shortcut
    html = _render_forecast(dict(row, spec=""))
    assert "/rerun" not in html


def test_run_page_offers_rerun_and_corrects_interrupted(tmp_path,
                                                        monkeypatch):
    spec = runs_mod.RunSpec(engine="all", forecast_date=SATURDAY,
                            locations=["Ohio", "US"])
    monkeypatch.setattr(runs_mod, "APP_STATE", tmp_path)
    led = runs_mod.Ledger()
    rid = led.open_run(spec, Path("pending"), {})   # stays 'running' in the DB
    ui_state._status.update({"running": None})
    html = client.get(f"/runs/{rid}").text
    # the ledger says running, no worker is alive: the page says interrupted
    assert "interrupted" in html
    assert f'action="/runs/{rid}/rerun"' in html
    assert 'data-guard="console-run">Run again from the start</button>' in html
    # a completed run offers nothing
    led.close_run(rid, "ok", {})
    html = client.get(f"/runs/{rid}").text
    assert "/rerun" not in html

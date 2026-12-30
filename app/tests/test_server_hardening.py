"""Server-side hardening.

  1. the engine busy check and its claim are atomic under state._engine_lock,
     so two overlapping submits cannot both start runs;
  2. state-changing requests need a localhost Host and, when present, a
     localhost Origin (foreign form-POSTs and DNS-rebound hosts get 403;
     no-Origin posts, same-origin posts and every GET pass);
  3. /data/pull refuses server-side while a run reads hub files, and a
     failed git pull is reported as a failure;
  4. _script_json emits "<" as \\u003c, and the scoring-failed fragment
     escapes the raw error text.
"""
import threading
import time
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pytest                                       # noqa: E402
from fastapi.testclient import TestClient           # noqa: E402

from app.ui import server as srv                    # noqa: E402
from app.ui.routes import retro as ui_retro         # noqa: E402
from app.ui import pipeline as ui_pipeline          # noqa: E402
from app.ui import retro_seasons as ui_retro_seasons  # noqa: E402
from app.ui import state as ui_state                # noqa: E402
from app.ui import templating as ui_templating      # noqa: E402

client = TestClient(srv.app)
#: a client whose default authority is the loopback address the console
#: actually binds, for the same-origin acceptance cases
local_client = TestClient(srv.app, base_url="http://127.0.0.1:8710")

SEASON = "2098-99"


@pytest.fixture(autouse=True)
def _isolated_status():
    """Snapshot and restore the module-level status stores."""
    status_before = dict(ui_state._status)
    retro_before = dict(ui_retro_seasons._retro_status)
    stop_before = set(ui_retro_seasons._retro_stop)
    claim_before = dict(ui_retro_seasons._retro_claim_at)
    form_before = dict(ui_state._last_form)
    yield
    ui_state._status.clear(); ui_state._status.update(status_before)
    ui_retro_seasons._retro_status.clear(); ui_retro_seasons._retro_status.update(retro_before)
    ui_retro_seasons._retro_stop.clear(); ui_retro_seasons._retro_stop.update(stop_before)
    ui_retro_seasons._retro_claim_at.clear(); ui_retro_seasons._retro_claim_at.update(claim_before)
    ui_state._last_form.clear(); ui_state._last_form.update(form_before)


# ------------------------------------------- 1. atomic check-and-claim

def _two_threads(post):
    codes = []
    threads = [threading.Thread(target=lambda: codes.append(post()))
               for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return codes


def test_concurrent_run_posts_start_exactly_one_engine_run(tmp_path,
                                                           monkeypatch):
    """Two overlapping POST /run start exactly one run. The sleep sits inside
    the check-to-claim window (via _known_seasons), so without the lock both
    threads would pass the busy check."""
    from app.core import data as data_real
    monkeypatch.setattr(ui_retro_seasons, "RETRO_ROOT", tmp_path)
    monkeypatch.setattr(ui_retro_seasons, "RETRO_SEAL", tmp_path / "noseal")
    # patch the REAL module, not srv.data_mod: the lazy proxy (possibly
    # swapped by the import-time warm thread mid-test) would drop it
    monkeypatch.setattr(data_real, "vintage_path", lambda d: tmp_path)
    started = []
    monkeypatch.setattr(ui_pipeline, "_run_all", lambda spec: started.append(spec))

    def slow_known():
        time.sleep(0.25)      # widen the race window deterministically
        return []

    monkeypatch.setattr(ui_retro_seasons, "_known_seasons", slow_known)
    ui_retro_seasons._retro_status.clear()
    ui_state._status.update({"running": None, "phase": "", "run_label": "",
                        "log": []})

    def post():
        return client.post("/run", data={"forecast_date": "2098-01-04",
                                         "locations": ["Ohio"]},
                           follow_redirects=False).status_code

    codes = _two_threads(post)
    assert codes == [303, 303]        # both answered; only one started
    assert len(started) == 1
    refusals = [l for l in ui_state._status["log"]
                if "already in progress" in l]
    assert len(refusals) == 1


def test_concurrent_retro_run_posts_claim_exactly_one_worker(tmp_path,
                                                             monkeypatch,
                                                             pf_engine_ready):
    """The same race in POST /retro/run claims exactly one season worker."""
    from app.core import retro
    monkeypatch.setattr(ui_retro_seasons, "RETRO_ROOT", tmp_path)
    monkeypatch.setattr(ui_retro_seasons, "RETRO_SEAL", tmp_path / "noseal")
    monkeypatch.setattr(retro, "available_seasons", lambda: [SEASON])
    workers = []
    monkeypatch.setattr(ui_retro, "_retro_bg", lambda *a, **k: workers.append(a))

    def slow_known():
        time.sleep(0.25)      # inside the locked window, before the claim
        return [SEASON]

    monkeypatch.setattr(ui_retro_seasons, "_known_seasons", slow_known)
    ui_retro_seasons._retro_status.clear()
    ui_state._status.update({"running": None, "phase": "", "run_label": ""})

    def post():
        return client.post("/retro/run", data={
            "season": SEASON, "knob.groundhog.zero_anchor": "abstain"},
            follow_redirects=False).status_code

    codes = _two_threads(post)
    assert codes == [303, 303]
    assert len(workers) == 1
    assert ui_retro_seasons._retro_status[SEASON] == "running"
    assert "already replaying" in ui_state._status.get("flash", "")


# --------------------------------- 2. localhost Host and Origin guard

def test_cross_origin_form_post_is_refused():
    r = client.post("/run/stop", follow_redirects=False,
                    headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
    assert "Origin" in r.text


def test_opaque_null_origin_post_is_refused():
    # a sandboxed page's form-POST carries the literal Origin "null"; it
    # is not this console's page either
    r = client.post("/run/stop", follow_redirects=False,
                    headers={"Origin": "null"})
    assert r.status_code == 403


def test_same_origin_post_is_accepted():
    r = local_client.post("/run/stop", follow_redirects=False,
                          headers={"Origin": "http://127.0.0.1:8710"})
    assert r.status_code == 303


def test_no_origin_curl_style_post_is_accepted():
    # scripts and curl send no Origin at all; localhost Host suffices
    r = local_client.post("/run/stop", follow_redirects=False)
    assert r.status_code == 303


def test_evil_host_header_is_refused():
    # the DNS-rebinding shape: the request reaches loopback but names the
    # attacker's own hostname
    r = client.post("/run/stop", follow_redirects=False,
                    headers={"Host": "evil.example:8710"})
    assert r.status_code == 403
    assert "Host" in r.text


def test_bracketed_ipv6_and_localhost_hosts_are_accepted():
    for host in ("[::1]:8710", "localhost:9999", "127.0.0.1"):
        r = client.post("/run/stop", follow_redirects=False,
                        headers={"Host": host})
        assert r.status_code == 303, host


def test_gets_need_a_localhost_host():
    """Replaces the old "GETs stay open" pin: a DNS-rebinding page names its
    own hostname, so a GET with a foreign Host is refused (it could
    otherwise read run pages and app/state files through downloads)."""
    for host in ("localhost:8710", "127.0.0.1:8710", "[::1]:8710",
                 "localhost", "127.0.0.1"):
        r = client.get("/api/busy", headers={"Host": host})
        assert r.status_code == 200, host
    for path in ("/api/busy", "/", "/output/download?path=ledger.sqlite"):
        r = client.get(path, headers={"Host": "evil.example:8710"})
        assert r.status_code == 403, path
        assert "Host" in r.text
    # an unparseable or missing hostname is refused too
    r = client.get("/api/busy", headers={"Host": ""})
    assert r.status_code == 403


# ------------------------------------------- 3. /data/pull hardening

def test_data_pull_refused_while_a_run_reads_hub_files(monkeypatch):
    """Server-side mirror of the client guard: a second tab's POST cannot
    git-pull the hub under a materializing run."""
    from app.core import data as data_real
    calls = []
    monkeypatch.setattr(data_real, "pull_hub",
                        lambda: calls.append(1) or (True, "pulled"))
    ui_state._status.update({"running": "all:20990101T000000-abc",
                        "run_label": "2099-01-02 · 1 state(s) + US",
                        "phase": "materializing models (BNG network "
                                 "generation)"})
    r = client.post("/data/pull", follow_redirects=False)
    assert r.status_code == 303
    assert calls == []
    flash = ui_state._status.get("flash", "")
    assert "reading the hub files" in flash
    assert "2099-01-02" in flash        # names what holds the engine


def test_data_pull_refused_during_the_starting_claim(monkeypatch):
    # "starting" is the claim window before the worker names its phase;
    # materializing is imminent, so the pull must wait
    from app.core import data as data_real
    monkeypatch.setattr(data_real, "pull_hub",
                        lambda: (_ for _ in ()).throw(AssertionError(
                            "pull must not run during a claim")))
    ui_state._status.update({"running": "starting", "run_label": "",
                        "phase": ""})
    r = client.post("/data/pull", follow_redirects=False)
    assert r.status_code == 303
    assert "reading the hub files" in ui_state._status.get("flash", "")


def test_data_pull_allowed_during_pure_fitting(monkeypatch):
    # the doctrine's other half: fitting reads no hub files, so the pull
    # proceeds exactly as when idle
    from app.core import data as data_real
    monkeypatch.setattr(data_real, "pull_hub",
                        lambda: (True, "Already up to date."))
    monkeypatch.setattr(data_real, "vintages", lambda: [])
    ui_state._status.update({"running": "all:20990101T000000-abc",
                        "run_label": "2099-01-02 · 1 state(s) + US",
                        "phase": "filtering 3 location(s) x 3 replicate(s)"})
    r = client.post("/data/pull", follow_redirects=False)
    assert r.status_code == 303
    flash = ui_state._status.get("flash", "")
    # the pull went ahead (a refusal says "nothing was pulled"), and the
    # message leads in plain words, never git's own transcript
    assert "nothing was pulled" not in flash
    assert flash.startswith(("Updated", "Up to date", "New data"))
    assert "Already up to date." not in flash


def test_update_data_says_in_plain_words_whether_the_data_moved(monkeypatch):
    from app.core import data as data_real
    weeks = iter(["2026-09-26", "2026-10-03"])
    monkeypatch.setattr(data_real, "newest_week", lambda: next(weeks))
    monkeypatch.setattr(data_real, "pull_hub", lambda: (
        True, "Updating 1a2b..3c4d\nFast-forward\n 2 files changed"))
    monkeypatch.setattr(data_real, "vintages", lambda: [])
    ui_state._status.update({"running": None, "phase": "", "run_label": ""})
    client.post("/data/pull", follow_redirects=False)
    flash = ui_state._status.get("flash", "")
    # the earlier week keeps only its month and day within the same year
    assert flash.startswith("New data: through 2026-10-03 (was 09-26)")
    assert "Fast-forward" not in flash


def test_data_pull_failure_is_flashed_as_a_failure(monkeypatch):
    """A fatal git error is flashed as a failure (the exit code decides)."""
    from app.core import data as data_real
    monkeypatch.setattr(data_real, "pull_hub",
                        lambda: (False, "fatal: unable to access remote"))
    ui_state._status.update({"running": None, "phase": "", "run_label": ""})
    ui_state._status.pop("flash", None)
    r = client.post("/data/pull", follow_redirects=False)
    assert r.status_code == 303
    flash = ui_state._status.get("flash", "")
    assert "Could not update the hub clone" in flash
    assert ui_state._status.get("flash_kind") == "error"
    assert "fatal: unable to access remote" in flash
    assert "latest vintage" not in flash    # the success trimmings stay off


def test_pull_hub_returns_gits_own_verdict(monkeypatch):
    from app.core import data

    class _R:
        def __init__(self, rc, out, err):
            self.returncode, self.stdout, self.stderr = rc, out, err

    def failing_run(args, **kw):
        if "rev-parse" in args:          # the hub is its own clone
            return _R(0, str(data.HUB) + "\n", "")
        if "fetch" in args:
            return _R(1, "", "fatal: could not read from remote\n")
        return _R(0, "", "")            # the sparse-checkout heal calls

    monkeypatch.setattr(data.subprocess, "run", failing_run)
    monkeypatch.setattr(data, "_run", failing_run)
    ok, msg = data.pull_hub()
    assert ok is False
    assert "fatal: could not read from remote" in msg

    def clean_run(args, **kw):
        if "rev-parse" in args:
            return _R(0, str(data.HUB) + "\n", "")
        if "merge" in args:
            return _R(0, "Already up to date.\n", "")
        return _R(0, "", "")

    monkeypatch.setattr(data.subprocess, "run", clean_run)
    monkeypatch.setattr(data, "_run", clean_run)
    assert data.pull_hub() == (True, "Already up to date.")


def test_pull_hub_refuses_a_folder_that_is_not_its_own_clone(
        monkeypatch, tmp_path):
    """A hub folder inside another repository (or in none at all) is
    refused before any command that changes files runs."""
    import subprocess as sp
    from app.core import data
    outer = tmp_path / "outer"
    hub = outer / "hub"
    hub.mkdir(parents=True)
    monkeypatch.setattr(data, "HUB", hub)
    real_run = sp.run
    calls = []

    def spy(args, **kw):
        calls.append(list(args))
        return real_run(args, **kw)
    monkeypatch.setattr(data.subprocess, "run", spy)
    ok, msg = data.pull_hub()                 # no repository at all
    assert ok is False and "is not a git clone" in msg
    real_run(["git", "init", "-q", str(outer)], check=True)
    calls.clear()
    ok, msg = data.pull_hub()                 # inside another repository
    assert ok is False
    assert "inside another git repository" in msg and str(outer) in msg
    assert not any("pull" in c or "sparse-checkout" in c for c in calls)
    real_run(["git", "init", "-q", str(hub)], check=True)
    assert data._hub_not_own_repo() is None   # its own clone passes


def test_back_keeps_the_query_string_and_stays_local():
    """A refusal from /forecast?source=... returns to the same view; the
    Referer's host is never followed."""
    from starlette.requests import Request
    from app.ui.shared import _back

    def back(ref):
        req = Request({"type": "http", "method": "POST", "path": "/run",
                       "headers": [(b"referer", ref.encode())]})
        return _back(req, "/forecast").headers["location"]
    assert (back("http://127.0.0.1:8710/forecast?source=dataset-ab12")
            == "/forecast?source=dataset-ab12")
    assert back("http://127.0.0.1:8710/forecast") == "/forecast"
    assert back("http://evil.example/storage?x=1") == "/storage?x=1"
    for bad in ("", "http://h//evil.example/x?y=1", "http://h/\\evil.example"):
        assert back(bad) == "/forecast", bad


def test_a_refused_run_returns_to_the_same_forecast_view():
    r = client.post("/run", data={"forecast_date": "not-a-date"},
                    headers={"referer": "http://testserver/forecast"
                                        "?source=dataset-ab12"},
                    follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"] == "/forecast?source=dataset-ab12"
    ui_state._status.pop("flash", None)


# ------------------------------------- 4. script and HTML hardening

def test_script_json_escapes_every_angle_bracket():
    import json
    payload = {"name": "</script><svg onload=alert(1)>"}
    blob = ui_templating._script_json(payload)
    assert "<" not in blob
    assert "\\u003c/script" in blob
    assert json.loads(blob) == payload   # still the same JSON value


def test_scoring_failed_alert_escapes_the_error_text():
    # the season page's scoring-failed alert prints the error as text
    html = srv.templates.env.get_template("retro_season.html").render(
        active="Retrospective", season="2098-99", heads={}, curve=[],
        states=[], weeks=["2098-11-07"], week="2098-11-07", map_html="",
        n_weeks=0, score_error="<img src=x onerror=alert(1)> & boom")
    assert "<img src=x" not in html
    assert "<code>&lt;img src=x onerror=alert(1)&gt; &amp; boom</code>" in html
    assert "<strong>Scoring failed.</strong>" in html


def test_forecast_script_blob_cannot_close_its_script_element(monkeypatch):
    # the forecast page embeds the model-name map in an inline script the
    # template marks | safe; a name carrying markup must not escape it
    evil = "</script><script>alert(1)</script>"
    # (pf's name comes from the run's record, runs.results_pf_name)
    monkeypatch.setattr(ui_templating, "_model_names",
                        lambda: {"pf": "Oracle SIHRS", "ensemble": evil})
    html_text = client.get("/forecast").text
    assert evil not in html_text
    assert "\\u003c/script" in html_text

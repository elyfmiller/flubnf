"""Stop, Stop all, Resume and the claim on the Retrospective: a season whose
worker still fits stays "stopping" however often Stop is pressed, so no
other work starts beside it; a Stop pressed before the worker starts holds;
Stop all reaches every season that replays; Resume needs a pause.
"""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pytest                                         # noqa: E402
from fastapi.testclient import TestClient             # noqa: E402

from app.core import retro                            # noqa: E402
from app.ui import pipeline as ui_pipeline            # noqa: E402
from app.ui import retro_seasons as RS                # noqa: E402
from app.ui import server as srv                      # noqa: E402
from app.ui import state as ui_state                  # noqa: E402
from app.ui.routes import retro as ui_retro           # noqa: E402

client = TestClient(srv.app)

SEASON, OTHER = "2098-99", "2097-98"
STORES = (RS._retro_status, RS._retro_stop, RS._retro_claim_at)


@pytest.fixture(autouse=True)
def rr(tmp_path, monkeypatch):
    """An empty retro root, with the module's stores empty and put back."""
    monkeypatch.setattr(RS, "RETRO_ROOT", tmp_path / "retro")
    monkeypatch.setattr(RS, "RETRO_SEAL", tmp_path / "noseal")
    monkeypatch.setattr(ui_pipeline, "_sleep_guard", lambda: None)
    before = [s.copy() for s in STORES]
    status = dict(ui_state._status)
    for s in STORES:
        s.clear()
    ui_state._status["running"] = None
    yield tmp_path / "retro"
    for s, was in zip(STORES, before):
        s.clear()
        s.update(was)
    ui_state._status.clear()
    ui_state._status.update(status)


def _record(rr, season=SEASON, status="running", beat=None, **more) -> Path:
    """A season's run record: by default a live worker's, this process."""
    root = rr / season
    root.mkdir(parents=True, exist_ok=True)
    retro.write_meta(root, {
        "season": season, "status": status, "total_weeks": 3, "elapsed_s": 1.0,
        "heartbeat_utc": time.time() if beat is None else beat,
        "pid": os.getpid(), **more})
    return root


def _post(path, **data):
    """A form's post; the message it leaves: (its text, its detail)."""
    ui_state._status.update(flash=None, flash_detail=None)
    r = client.post(path, data=data, follow_redirects=False)
    assert r.status_code == 303
    return ui_state._status.get("flash") or "", ui_state._status.get(
        "flash_detail") or ""


def _replaying() -> list:
    """What the Forecast tab, the Sandbox and own-data runs ask before they
    start."""
    return [s for s in RS._known_seasons()
            if RS._season_status(s) in RS._RETRO_ACTIVE]


def test_a_second_stop_leaves_a_live_replay_stopping(rr):
    from app.ui.routes import sandbox
    root = _record(rr)
    RS._retro_status[SEASON] = "running"
    RS._retro_claim_at[SEASON] = time.time() - 3600
    assert _post(f"/retro/{SEASON}/stop")[0].startswith("Stopping")
    for _again in range(2):
        # the worker's opening can take a flag for an earlier replay's
        retro.clear_flags(root)
        said, more = _post(f"/retro/{SEASON}/stop")
        assert said == f"{SEASON} is already stopping."
        assert "after the fits in flight" in more
        assert RS._season_status(SEASON) == "stopping"
        assert SEASON in RS._retro_stop and retro.stop_path(root).exists()
        assert _replaying() == [SEASON]
        assert sandbox._sandbox_busy_reason()
    # its worker ends: the season is stopped, and free
    _record(rr, status="stopped", finished_utc=time.time())
    assert RS._season_status(SEASON) == "stopped" and not _replaying()


@pytest.mark.parametrize("record", [
    None, {"status": "done"}, {"beat": 1.0}, {"pid": 999_999_999}])
def test_a_second_stop_frees_a_season_no_worker_holds(rr, record):
    if record is not None:
        retro.request_stop(_record(rr, **record))
    RS._retro_status[SEASON] = "stopping"
    RS._retro_stop.add(SEASON)
    _post(f"/retro/{SEASON}/stop")
    assert RS._season_status(SEASON) in ("stopped", "interrupted")
    assert not _replaying()
    if RS._season_status(SEASON) == "stopped":
        assert SEASON not in RS._retro_stop
        assert not retro.stop_path(rr / SEASON).exists()


def test_a_claim_counts_until_its_worker_had_time_to_say_so(rr):
    _record(rr, status="done", finished_utc=1.0)      # the season's last run
    RS._retro_status[SEASON] = "stopping"
    RS._retro_claim_at[SEASON] = time.time()
    assert "already" in _post(f"/retro/{SEASON}/stop")[0]
    assert _replaying() == [SEASON]
    RS._retro_claim_at[SEASON] = time.time() - RS._CLAIM_GRACE_S - 1
    _post(f"/retro/{SEASON}/stop")
    assert RS._season_status(SEASON) == "stopped"


def test_a_clock_set_back_does_not_hold_a_season(rr):
    _record(rr, status="stopped", finished_utc=time.time())
    RS._retro_status[SEASON] = "stopping"
    RS._retro_claim_at[SEASON] = time.time() + 3600
    _post(f"/retro/{SEASON}/stop")
    assert RS._season_status(SEASON) == "stopped"
    # a claim whose worker never wrote a record
    RS._retro_status[OTHER] = "running"
    RS._retro_claim_at[OTHER] = time.time() + 3600
    assert RS._season_status(OTHER) == "" and not _replaying()


@pytest.mark.parametrize("beat, pid", [
    (1.0, os.getpid()), (None, 999_999_999), ("soon", os.getpid())])
def test_a_resumed_season_is_not_called_interrupted(rr, beat, pid):
    """The page Run goes back to asks before the worker has opened its
    record: the one there is the last worker's."""
    before = time.time() - 5 if beat is None else beat
    _record(rr, beat=before, pid=pid)
    RS._retro_status[SEASON] = "running"
    RS._retro_claim_at[SEASON] = time.time()
    assert RS._season_status(SEASON) == "running"
    _record(rr)                                 # the worker's own
    assert RS._season_status(SEASON) == "running"
    assert _post(f"/retro/{SEASON}/stop")[0].startswith("Stopping")
    # a worker that died after the claim, or never opened its record
    RS._retro_status[SEASON] = "running"
    _record(rr, beat=time.time() + 1, pid=999_999_999)
    assert RS._season_status(SEASON) == "interrupted"
    _record(rr, beat=before, pid=pid)
    RS._retro_status[SEASON] = "running"
    RS._retro_claim_at[SEASON] = time.time() - RS._CLAIM_GRACE_S - 1
    assert RS._season_status(SEASON) == "interrupted"


@pytest.mark.parametrize("last", ["stopped", "done", "interrupted",
                                  "error: x"])
def test_a_replay_started_again_elsewhere_can_be_stopped(rr, last):
    """This console saw the season end; a terminal replays it again."""
    RS._retro_status[SEASON] = last
    root = _record(rr)
    assert RS._season_status(SEASON) == "running" and _replaying() == [SEASON]
    assert SEASON in _post("/retro/stop")[0]
    assert retro.stop_path(root).exists()
    _record(rr, status="stopped", finished_utc=time.time())
    RS._retro_status[SEASON] = last
    assert RS._season_status(SEASON) == last


def test_stop_all_reaches_a_replay_this_console_did_not_start(rr):
    mine, theirs = _record(rr), _record(rr, OTHER)
    gone = _record(rr, "2096-97", beat=1.0)
    RS._retro_status[SEASON] = "running"
    said, _more = _post("/retro/stop")
    assert SEASON in said and OTHER in said and "2096-97" not in said
    assert all(retro.stop_path(r).exists() for r in (mine, theirs))
    assert not retro.stop_path(gone).exists()
    assert _replaying() == [OTHER, SEASON]
    # the other process's record says when it has stopped
    _record(rr, OTHER, status="stopped", finished_utc=time.time())
    assert _replaying() == [SEASON]


def test_resume_needs_a_pause(rr):
    root = _record(rr, status="stopped", finished_utc=1.0)
    said, more = _post(f"/retro/{SEASON}/resume")
    assert said == f"Not resumed: {SEASON} is not paused." and "Run" in more
    root = _record(rr)
    assert "not paused" in _post(f"/retro/{SEASON}/resume")[0]
    # asked for and not yet reached: Resume takes it back
    retro.request_pause(root)
    assert _post(f"/retro/{SEASON}/resume")[0] == f"Resuming {SEASON}."
    assert not retro.pause_path(root).exists()
    _record(rr, status="paused")
    retro.request_pause(root)
    assert _post(f"/retro/{SEASON}/resume")[0] == f"Resuming {SEASON}."
    assert not retro.pause_path(root).exists()
    # a stopping season is not resumed
    RS._retro_status[SEASON] = "stopping"
    assert "not paused" in _post(f"/retro/{SEASON}/resume")[0]


def test_a_stop_before_the_worker_starts_holds(rr, monkeypatch):
    """Run's claim clears what an earlier replay left; a Stop pressed after
    it is kept, and the worker then fits nothing."""
    monkeypatch.setattr(retro, "available_seasons", lambda: [SEASON])
    monkeypatch.setattr(retro, "season_vintages", lambda s: ["2098-11-07"])
    root = rr / SEASON
    root.mkdir(parents=True)
    retro.request_stop(root)
    RS._retro_stop.add(SEASON)
    late = []

    def bg(season, *a, **k):              # the task, not started yet
        late.append((season, a, k))
    real = ui_retro._retro_bg
    monkeypatch.setattr(ui_retro, "_retro_bg", bg)
    said = _post("/retro/run", season=SEASON, locations="panel6",
                 engine="analogue",
                 **{"knob.groundhog.zero_anchor": "abstain"})
    assert late, said
    assert RS._retro_status[SEASON] == "running"
    assert SEASON not in RS._retro_stop and not retro.stop_path(root).exists()
    assert _post(f"/retro/{SEASON}/stop")[0].startswith("Stopping")

    def never(*a, **k):
        raise AssertionError("a stopped replay was started")
    monkeypatch.setattr(retro, "run_season", never)
    season, a, k = late[0]
    real(season, *a, **k)
    assert RS._season_status(SEASON) == "stopped"
    assert SEASON not in RS._retro_stop and not retro.stop_path(root).exists()

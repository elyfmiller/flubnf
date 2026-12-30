"""PRODUCTION: the season replay engine (server Retrospective tab, `flubnf
retro`).

Season-as-competition retrospective: run every vintage week like a real
submission day, score against settled truth, aggregate.

Engineering rules:
  * RESUMABLE: each week is a checkpoint; completed weeks are never redone.
  * one ledger run per season; per-week artifacts under weeks/<date>/.
  * members: pf (seeded, replicated) + analogue, each scored on its own. The
    analogue runs as the Groundhog by default (engines/analogue.SHIPPED_AUX in
    every week's spec unless `week_extra` overrides; named in run_meta.json).
    Both are stored through the console's output floor (app/core/floor.py).
    Older scores.json files may carry retired "ensemble" rows.
  * SCORED by FluSight's cell rule (scoring.cell_scored), with log-scale WIS
    and 50/80/95 coverage beside WIS (score_season; SCORES_V).
  * PF cells sharded across N runner subprocesses (entry-point files, never
    stdin: the macOS spawn rule).
  * CONTROLLABLE: STOP and PAUSE files in the season root are polled between
    individual fits; only fits in flight finish, and every finished fit is
    checkpointed in cells_done/, so a stopped week refits only what never ran.
  * TIMED: run_meta.json accumulates wall time across resumes.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from contextlib import suppress
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from app.core import data as _data                    # noqa: E402
from app.core.engines import analogue as an_engine    # noqa: E402
from app.core.engines import pf as pf_engine          # noqa: E402
from app.core import fitted                          # noqa: E402
from app.core import horizons as hz
from app.core import missing as MS                   # noqa: E402
from app.core import oracle as oracle_mod             # noqa: E402
from app.core import proc as proc_mod                 # noqa: E402
from app.core.floor import (floor_quantiles, floor_samples,  # noqa: E402
                            recent_observed)
from app.core.runs import RunSpec, oracle_applied     # noqa: E402

# Sections (in order): season calendar (SEASON_BOUNDS, available_seasons,
# season_vintages) | run record and control flags (read_meta, timing,
# request_stop, hold_while_paused, _record_*) | fit-level execution
# (cells_done, _launch_runners, _run_round) | one week (run_week) | the
# season loop (run_season) | scoring (SCORES_V, score_season) | the national
# aggregate (national_aggregate) | finalize (finalize_season) | headline
# summary (run_summary, state_metrics).
# Moved out, re-exported below: the samples store (retro_store), settings
# and resume rules (retro_settings), archived runs (retro_archive).

# the samples store moved to app/core/retro_store.py; re-exported so
# `retro.X` keeps working
from app.core.retro_store import (  # noqa: F401
    FILTER_MEMBER, NARROWED_MEMBER, QUANTILES_NAME, filter_quantiles,
    narrowed_filter_quantiles, SAMPLES_GZ, SAMPLES_JSON, _week_dir,
    compress_samples_file,
    member_quantiles, read_samples, read_week_quantiles, read_week_samples,
    samples_file, season_sample_files, week_done, week_member_quantiles,
    week_samples_path, write_week_quantiles, write_week_samples,
    DROPPED_NAME, season_week_files, week_dropped)
# settings, presets and the resume rules moved to app/core/retro_settings.py
from app.core.retro_settings import (  # noqa: F401
    ENGINE_LABELS, ENGINES, FLOOR_APPLIED, FLOOR_FROM_RESUME,
    FLOOR_NOT_RECORDED, SCOPE_LABELS, EngineBuildChanged,
    EngineBuildMismatch, KnobsMismatch, LocationsMismatch, ResumeMismatch,
    STEP_MIXED, _build_label, command_line_flags, donor_change, donor_names,
    engine_build_change, engine_label, engine_preset_change, filter_note,
    location_scope, location_scope_change, oracle_step_change, pf_ran,
    resume_form_fields, season_knobs, settings_change, settings_summary,
    stored_oracle_step)
# archived runs moved to app/core/retro_archive.py
from app.core.retro_archive import (  # noqa: F401
    ARCHIVE_SEP, _STAMP_RE, _SUMMARY_CACHE, _SUMMARY_CACHE_MAX, archive_dir,
    archive_run, archive_stamp_of, delete_tree, dir_size, human_bytes,
    list_archive_dirs, stamp_human, utc_human, utc_stamp, valid_stamp)

SEASON_BOUNDS = {"2023-24": ("2023-08-01", "2024-06-15"),
                 "2024-25": ("2024-08-01", "2025-06-15"),
                 "2025-26": ("2025-08-01", "2026-06-15")}


def season_bounds(season: str) -> tuple:
    """(start, end) for a season string 'YYYY-YY'. Known seasons keep their
    recorded bounds; any other well-formed season gets the same formulaic
    August-through-mid-June window, so a new season needs no code change."""
    if season in SEASON_BOUNDS:
        return SEASON_BOUNDS[season]
    y = int(season[:4])
    return (f"{y}-08-01", f"{y + 1}-06-15")


def season_start_floor(season: str, resumed: Path | None = None) -> str:
    """The earliest Season start (run.season_start) a replay of `season`
    takes: the knob's window (knobs.SEASON_START_WINDOW_DAYS) back from the
    season's end. It is the season's, not the newest week's, so a start a
    replay began with is still good when more weeks arrive and it resumes.
    `resumed`: the tree a resume adds to; once it holds a week, an earlier
    start on its record (from when the window ended at the newest week) is
    good for it."""
    from datetime import date, timedelta

    from app.core import knobs as _knobs
    end = date.fromisoformat(season_bounds(season)[1])
    floor = (end - timedelta(days=_knobs.SEASON_START_WINDOW_DAYS)).isoformat()
    s = (read_meta(resumed).get("settings")
         if resumed and _weeks_on_disk(resumed) else None)
    held = s.get("knobs") if isinstance(s, dict) else None
    own = held.get("run.season_start") if isinstance(held, dict) else None
    return min(floor, own) if own and isinstance(own, str) else floor


def check_season_start(nd: dict, season: str,
                       resumed: Path | None = None) -> None:
    """Refuse (knobs.KnobError) a Season start among a replay's resolved
    knobs that is earlier than the season takes. knobs.resolve has already
    held it before the season's first week, so with this it is good for
    every week the season can have. `resumed`: season_start_floor's."""
    from app.core import knobs as _knobs
    v, floor = nd.get("run.season_start"), season_start_floor(season, resumed)
    if v and v < floor:
        raise _knobs.KnobError(f"run.season_start: {v} is before {floor}, "
                               f"the earliest start for {season}")


def available_seasons() -> list:
    """Seasons derived from the truth vintages (app.core.data.vintages: the
    hub archive and the shipped snapshots): a vintage dated inside a season's
    window makes that season available, so a future season appears
    automatically once its vintages exist. Falls back to the hardcoded season
    list if derivation fails or there are no vintages."""
    try:
        seasons = set()
        for v in _data.vintages():
            y, m = int(v[:4]), int(v[5:7])
            start = y if m >= 8 else y - 1
            s = f"{start}-{(start + 1) % 100:02d}"
            lo, hi = season_bounds(s)
            if lo <= v <= hi:            # off-window vintages (July) make no season
                seasons.add(s)
        return sorted(seasons) or sorted(SEASON_BOUNDS)
    except Exception:
        return sorted(SEASON_BOUNDS)


def season_vintages(season: str) -> list:
    """The replay's weeks: every truth vintage (hub archive and shipped
    snapshots, app.core.data.vintages) dated inside the season's window."""
    lo, hi = season_bounds(season)
    return [v for v in _data.vintages() if lo <= v <= hi]


def season_no_data_weeks(season: str) -> dict:
    """{as_of: entry} for the season's weeks with no published data and no
    FluSight round (data/vintages/manifest.json): nothing to replay or
    score, but a timeline should say so rather than skip the date."""
    lo, hi = season_bounds(season)
    return {w: e for w, e in _data.no_data_weeks().items() if lo <= w <= hi}


# --------------------------------------------------------------------------
# run record: timing, heartbeat, and the STOP / PAUSE control flags
# --------------------------------------------------------------------------

META_NAME = "run_meta.json"
STOP_NAME = "STOP"
PAUSE_NAME = "PAUSE"

#: a live-claiming status is disbelieved past this heartbeat age (the worker
#: beats every HEARTBEAT_EVERY_S; only a dead process goes this quiet)
HEARTBEAT_STALE_S = 240.0
HEARTBEAT_EVERY_S = 20.0
PAUSE_POLL_S = 2.0

#: statuses that assert a live worker, and are therefore heartbeat-checked
ACTIVE_STATUSES = ("running", "paused", "stopping")

# every read-modify-write of run_meta.json goes through one lock: the
# heartbeat thread and the season worker both fold time into the same file
_META_LOCK = threading.RLock()


class SeasonStopped(Exception):
    """Raised when a stop was requested. Completed weeks are kept, and a
    week interrupted mid-way keeps every finished fit's checkpoint, so a
    later replay resumes by refitting only the cells that never ran."""


def _now() -> float:
    return time.time()


def _sleep(seconds: float) -> None:
    time.sleep(seconds)


def meta_path(root: Path) -> Path:
    return Path(root) / META_NAME


def stop_path(root: Path) -> Path:
    return Path(root) / STOP_NAME


def pause_path(root: Path) -> Path:
    return Path(root) / PAUSE_NAME


def read_meta(root: Path) -> dict:
    """The season's run record, or {} when absent or unreadable (never raises)."""
    try:
        d = json.loads(meta_path(root).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def write_meta(root: Path, meta: dict) -> None:
    """Atomic: write beside, then replace."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    tmp = meta_path(root).with_suffix(".json.tmp")
    tmp.write_text(json.dumps(meta, sort_keys=True), encoding="utf-8")
    os.replace(tmp, meta_path(root))


def request_stop(root: Path) -> bool:
    """Ask the worker to finish only the fits in flight and exit; clears
    PAUSE so a paused worker stops. Never creates the season tree. Returns
    whether the flag was written."""
    if not Path(root).is_dir():
        return False
    stop_path(root).touch()
    clear_pause(root)
    return True


def request_pause(root: Path) -> bool:
    if not Path(root).is_dir():
        return False
    pause_path(root).touch()
    return True


def clear_pause(root: Path) -> None:
    pause_path(root).unlink(missing_ok=True)


def clear_flags(root: Path) -> None:
    stop_path(root).unlink(missing_ok=True)
    pause_path(root).unlink(missing_ok=True)


def clear_own_flags(root: Path) -> None:
    """clear_flags where a replay ends or is refused, but for a folder
    another process replays: the flags are for that one."""
    if not other_worker(read_meta(root)):
        clear_flags(root)


def is_stale(meta: dict, now: float | None = None,
             limit: float = HEARTBEAT_STALE_S) -> bool:
    """True when the record claims a live worker but the heartbeat has gone
    quiet -- the app died mid-replay, and the season must not read as running
    forever."""
    hb = (meta or {}).get("heartbeat_utc")
    if hb is None:
        return True
    try:
        return ((now if now is not None else _now()) - float(hb)) > limit
    except (TypeError, ValueError):
        return True


def _pid(meta: dict) -> int:
    """The process a record names (`pid`); 0 for none, or for no number."""
    try:
        return int((meta or {}).get("pid") or 0)
    except (TypeError, ValueError):
        return 0


def worker_gone(meta: dict) -> bool:
    """True when the record names its worker's process (`pid`, written by
    _start_record) and that process, another than this one, has ended: a
    console closed or killed mid-replay. Known at once, where the heartbeat
    takes HEARTBEAT_STALE_S to go quiet. A live pid (or a recycled one) and
    a record without one leave it to the heartbeat."""
    pid = _pid(meta)
    if pid in (0, os.getpid()):
        return False
    from flubnf.cli import _pid_alive
    return not _pid_alive(pid)


def other_worker(meta: dict) -> int:
    """The process, another than this one, that the record says is replaying
    its folder now; 0 for none."""
    pid = _pid(meta)
    return pid if pid != os.getpid() \
        and effective_status(meta) in ACTIVE_STATUSES else 0


def effective_status(meta: dict, now: float | None = None,
                     limit: float = HEARTBEAT_STALE_S) -> str:
    """The recorded status, corrected for a dead worker: a stale heartbeat,
    or a worker process that has ended, turns any live-sounding status into
    'interrupted'."""
    st = str((meta or {}).get("status") or "")
    if st in ACTIVE_STATUSES and (is_stale(meta, now, limit)
                                  or worker_gone(meta)):
        return "interrupted"
    return st


def elapsed_now(meta: dict, now: float | None = None) -> float:
    """Accumulated ACTIVE wall time. Time held at a pause does not count, and
    a resumed run carries its earlier segments forward. A dead worker's open
    segment ends at its last heartbeat, never at now."""
    total = float((meta or {}).get("elapsed_s") or 0.0)
    seg = (meta or {}).get("segment_start_utc")
    if seg and str((meta or {}).get("status") or "") in ("running", "stopping"):
        try:
            end = now if now is not None else _now()
            if effective_status(meta, now) == "interrupted":
                end = min(end, float((meta or {}).get("heartbeat_utc")
                                     or seg))
            total += max(0.0, end - float(seg))
        except (TypeError, ValueError):
            pass
    return total


def timing(meta: dict, now: float | None = None) -> dict:
    """Timing facts for the UI and report headers: wall time, weeks done,
    mean and slowest week (skipped weeks are never timed)."""
    ws = {k: float(v) for k, v in ((meta or {}).get("week_seconds") or {}).items()
          if isinstance(v, (int, float))}
    slowest = max(ws.items(), key=lambda kv: kv[1]) if ws else None
    return {"elapsed_s": elapsed_now(meta, now),
            "weeks_completed": int((meta or {}).get("weeks_completed") or 0),
            "total_weeks": int((meta or {}).get("total_weeks") or 0),
            "weeks_measured": len(ws),
            "mean_s": (sum(ws.values()) / len(ws)) if ws else None,
            "slowest_week": slowest[0] if slowest else None,
            "slowest_s": slowest[1] if slowest else None,
            "started_utc": (meta or {}).get("started_utc"),
            "finished_utc": (meta or {}).get("finished_utc")}


def _weeks_on_disk(root: Path) -> int:
    # a week stored lean counts: a resume keeps its refusals and its count
    return len(season_week_files(root))


def _fold(meta: dict, now: float) -> dict:
    """Move the open segment's seconds into elapsed_s and restart it (at
    week boundaries and heartbeats, so a crash loses at most one interval)."""
    seg = meta.get("segment_start_utc")
    if seg:
        try:
            meta["elapsed_s"] = (float(meta.get("elapsed_s") or 0.0)
                                 + max(0.0, now - float(seg)))
            meta["segment_start_utc"] = now
        except (TypeError, ValueError):
            meta["segment_start_utc"] = now
    return meta


class _Heartbeat(threading.Thread):
    """Keeps run_meta.json's heartbeat fresh while a (long) week is fitting."""

    def __init__(self, root: Path, every: float = HEARTBEAT_EVERY_S):
        super().__init__(daemon=True)
        self.root, self.every = Path(root), every
        self._done = threading.Event()

    def beat(self) -> None:
        with _META_LOCK:
            m = read_meta(self.root)
            if not m:
                return
            now = _now()
            _fold(m, now)
            m["heartbeat_utc"] = now
            write_meta(self.root, m)

    def run(self) -> None:
        while not self._done.wait(self.every):
            try:
                self.beat()
            except Exception:
                pass                      # a beat may fail; the replay may not

    def stop(self) -> None:
        self._done.set()




def _start_record(root: Path, season: str, total_weeks: int,
                  settings: dict | None = None) -> dict:
    """Open (or reopen) the season's run record; a resume keeps started_utc
    and elapsed_s. Settings are recorded at the start (a resume records
    those it resumes with), so even an unfinished run says what produced it."""
    with _META_LOCK:
        m = read_meta(root)
        now = _now()
        m["season"] = season
        m["status"] = "running"
        # the worker's process: a console killed mid-replay is known dead
        # at once on the next launch (worker_gone)
        m["pid"] = os.getpid()
        m.pop("stop_reason", None)
        m["total_weeks"] = int(total_weeks)
        if settings:
            m["settings"] = dict(settings)
        m["started_utc"] = m.get("started_utc") or now
        m["segment_start_utc"] = now
        m["finished_utc"] = None
        m["heartbeat_utc"] = now
        m["elapsed_s"] = float(m.get("elapsed_s") or 0.0)
        m["week_seconds"] = dict(m.get("week_seconds") or {})
        m["weeks_completed"] = _weeks_on_disk(root)
        write_meta(root, m)
        return m


def _record_setting(root: Path, key: str, value) -> None:
    """Fold one setting into the season's run record, under the lock."""
    with _META_LOCK:
        m = read_meta(root)
        st = dict(m.get("settings") or {})
        st[key] = value
        m["settings"] = st
        write_meta(root, m)


def _record_week(root: Path, asof: str, seconds: float) -> None:
    with _META_LOCK:
        m = read_meta(root)
        now = _now()
        _fold(m, now)
        # one entry for a week finished across stops: fold in banked partials
        wp = dict(m.get("week_partial_s") or {})
        try:
            seconds = float(seconds) + float(wp.pop(asof, 0.0) or 0.0)
        except (TypeError, ValueError):
            pass
        m["week_partial_s"] = wp
        ws = dict(m.get("week_seconds") or {})
        ws[asof] = round(float(seconds), 3)
        m["week_seconds"] = ws
        m["weeks_completed"] = _weeks_on_disk(root)
        m["heartbeat_utc"] = now
        write_meta(root, m)


def _record_stop_reason(root: Path, why: str) -> None:
    """Why a season stopped on its own (stop_reason in the run record);
    a later start or resume clears it."""
    with _META_LOCK:
        m = read_meta(root)
        m["stop_reason"] = str(why)
        write_meta(root, m)


def _record_week_build(root: Path, asof: str, build: dict) -> None:
    """Record the engine build that fitted week `asof` (week_engine_builds;
    a filter week only)."""
    with _META_LOCK:
        m = read_meta(root)
        wb = dict(m.get("week_engine_builds") or {})
        wb[asof] = dict(build)
        m["week_engine_builds"] = wb
        write_meta(root, m)


def _record_flags(root: Path, asof: str, flags: dict) -> None:
    """Fold one week's flagged newest weeks ({member: [{location, week,
    value, rule}]}) into the run record under data_flags[asof]. Called
    only when a missing-data rule is on, so a shipped record has no key."""
    with _META_LOCK:
        m = read_meta(root)
        df = dict(m.get("data_flags") or {})
        df[asof] = flags
        m["data_flags"] = df
        write_meta(root, m)


def _record_partial(root: Path, asof: str, seconds: float) -> None:
    """Bank a stopped week's active seconds (no week_seconds entry: an
    unfinished week would drag the mean down); _record_week folds them in."""
    with _META_LOCK:
        m = read_meta(root)
        now = _now()
        _fold(m, now)
        wp = dict(m.get("week_partial_s") or {})
        try:
            prior = float(wp.get(asof, 0.0) or 0.0)
        except (TypeError, ValueError):
            prior = 0.0
        wp[asof] = round(prior + max(0.0, float(seconds)), 3)
        m["week_partial_s"] = wp
        m["heartbeat_utc"] = now
        write_meta(root, m)


def _clear_partial(root: Path, asof: str) -> None:
    """Drop a week's banked partial seconds when its tree is rebuilt from
    scratch (they belonged to fits that no longer exist)."""
    with _META_LOCK:
        m = read_meta(root)
        wp = dict(m.get("week_partial_s") or {})
        if asof in wp:
            del wp[asof]
            m["week_partial_s"] = wp
            write_meta(root, m)


def _set_paused(root: Path, paused: bool) -> None:
    with _META_LOCK:
        m = read_meta(root)
        now = _now()
        if paused:
            _fold(m, now)
            m["segment_start_utc"] = None      # a held clock does not tick
            m["status"] = "paused"
        else:
            m["segment_start_utc"] = now
            m["status"] = "running"
        m["heartbeat_utc"] = now
        write_meta(root, m)


def _finish_record(root: Path, status: str) -> None:
    with _META_LOCK:
        m = read_meta(root)
        now = _now()
        _fold(m, now)
        m["segment_start_utc"] = None
        m["status"] = status
        m["finished_utc"] = now
        m["heartbeat_utc"] = now
        m["weeks_completed"] = _weeks_on_disk(root)
        write_meta(root, m)


def _check_stop(root: Path) -> None:
    if stop_path(root).exists():
        raise SeasonStopped("stop requested")


#: told True when a replay starts to wait for Resume and False when it
#: stops waiting, on the replay's own thread: the console's run marker says
#: "paused" (app/ui/run_marker.py paused, set by the season worker). An
#: error in it never reaches the replay.
ON_HOLD = None


def _tell_hold(held: bool) -> None:
    hook = ON_HOLD
    if hook is not None:
        try:
            hook(held)
        except Exception:
            pass


def hold_while_paused(root: Path, poll_s: float = PAUSE_POLL_S) -> bool:
    """Block while PAUSE stands (process and sleep guard stay held).
    Returns True if it actually held."""
    if not pause_path(root).exists():
        return False
    _set_paused(root, True)
    _tell_hold(True)
    try:
        while pause_path(root).exists():
            if stop_path(root).exists():
                raise SeasonStopped("stop requested while paused")
            _sleep(poll_s)
        # request_stop clears PAUSE to wake us: re-check STOP before resuming
        if stop_path(root).exists():
            raise SeasonStopped("stop requested while paused")
    finally:
        _tell_hold(False)
    _set_paused(root, False)
    return True


# --------------------------------------------------------------------------
# fit-level execution of one week
#
# The unit of control is the fit: each finished (location, replicate) cell
# leaves an atomic marker in <week>/cells_done/; flags are polled while the
# runners work, and a Stop/Pause halts dispatch (runners check HALT between
# cells), so a press lands in under a minute. The markers are also the
# mid-week resume (prepared cells reused when the manifest matches). The
# samples file still appears only when every cell is done.
# --------------------------------------------------------------------------

CELL_DONE_DIRNAME = "cells_done"
HALT_NAME = "HALT"
PREP_NAME = "prep.json"
WEEK_TIMEOUT_S = 7200.0
FIT_POLL_S = 1.0

#: the week runner (an entry-point FILE in the engine venv, never stdin): runs
#: its shard sequentially, marks each cell atomically, exits between cells on HALT
#: (a failed cell, the engine's exit(1) included, is marked the way the forecast
#: runner records it: pf_engine.RUNNER_COMMON, pasted in as {common})
_RETRO_RUNNER = '''"""Auto-generated retro PF runner: runs its shard's cells
sequentially, marks each finished cell, halts between cells on HALT."""
import json, os, shutil, sys
sys.path.insert(0, {pybnf_path!r})
from pathlib import Path
{common}
cells = json.load(open({cells_json!r}))
halt = Path({halt_path!r})
done = Path({done_dir!r})
for c in cells:
    if halt.exists():
        break                     # drain: only the fit in flight was finished
    d = Path(c["dir"])
    shutil.rmtree(d / "out", ignore_errors=True)
    (d / "out" / "Results").mkdir(parents=True)
    cwd = os.getcwd(); os.chdir(d)
    try:
        from pybnf.parse import load_config
        from pybnf.pf import ParticleFilter
        ParticleFilter(load_config(str(d / "pf.conf"))).run(None)
        status = "ok"
    except (Exception, SystemExit) as e:
        status = _failed(c["key"], e, Path(cwd) / d)
    finally:
        os.chdir(cwd)
    tmp = done / (c["key"] + ".tmp")
    try:
        tmp.write_text(json.dumps({{"key": c["key"], "status": status}}))
        _replace(tmp, done / (c["key"] + ".json"))
    except OSError as e:
        # unmarked, the cell is dispatched again in the next round
        sys.stderr.write(f"{{c['key']}} not marked: {{e}}\\n")
'''


def _cell_done_dir(wd: Path) -> Path:
    return Path(wd) / CELL_DONE_DIRNAME


def cells_done(wd: Path) -> set:
    """Keys of the week's ATTEMPTED fits (atomic markers), failures
    included so the fit loop terminates; cells_failed() reports those."""
    d = _cell_done_dir(wd)
    return {p.stem for p in d.glob("*.json")} if d.is_dir() else set()


def cells_failed(wd: Path) -> dict:
    """Marker keys whose recorded status is a failure -> the status text."""
    d = _cell_done_dir(wd)
    out = {}
    if d.is_dir():
        for p in d.glob("*.json"):
            try:
                m = json.loads(p.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                out[p.stem] = "unreadable marker"
                continue
            s = str(m.get("status", ""))
            if s != "ok":
                out[p.stem] = s[:200]
    return out


def mark_cell_done(wd: Path, key: str, status: str = "ok") -> None:
    """Record one finished fit the way the runner does: atomically, keyed by
    the cell tag. Kept here so tests and tools mark cells identically."""
    d = _cell_done_dir(wd)
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / f"{key}.tmp"
    tmp.write_text(json.dumps({"key": key, "status": status}), encoding="utf-8")
    os.replace(tmp, d / f"{key}.json")


def _prepare_week(root: Path, asof: str, spec, manifest: dict) -> list:
    """The week's prepared cells, reusing a stopped segment's preparation
    (and its fit markers) when its manifest asks for the same fits
    (knobs.same_fits); anything else rebuilds the week from scratch and
    drops its banked partial seconds."""
    from app.core.knobs import same_fits
    wd = _week_dir(root, asof)
    cj, mf = wd / "cells.json", wd / PREP_NAME
    if cj.is_file() and mf.is_file():
        try:
            if same_fits(json.loads(mf.read_text(encoding="utf-8")),
                         manifest):
                return json.loads(cj.read_text(encoding="utf-8"))
        except Exception:
            pass
    if wd.exists():
        shutil.rmtree(wd)              # half-prepared or foreign: start clean
    _clear_partial(root, asof)
    wd.mkdir(parents=True)
    cells = pf_engine.prepare(spec, wd)
    _cell_done_dir(wd).mkdir(exist_ok=True)
    mf.write_text(json.dumps(manifest, sort_keys=True), encoding="utf-8")
    return cells


#: in the week folder, beside cells_done/ (never in it: every file there is
#: a cell's marker): which engine the week's fits began on
WEEK_ENGINE_NAME = "engine.json"


def _week_engine(wd: Path, engine: str) -> None:
    """Record the engine a week's fits run on, or refuse to go on when the
    week's finished fits ran on the other one."""
    f = Path(wd) / WEEK_ENGINE_NAME
    try:
        had = json.loads(f.read_text(encoding="utf-8")).get("engine")
    except (OSError, ValueError, AttributeError):
        had = None
    if had and had != engine and cells_done(wd):
        from app.core.engine_build import switch_step
        raise EngineBuildMismatch(
            f"the week at {wd} began on the {had} engine and this install "
            f"now runs the {engine} one. Resuming would pool fits from two "
            f"engines in one week. To finish it on the {had} engine: "
            f"{switch_step(had)}; or archive or discard the existing "
            "results to replay it on this one.")
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"engine": engine}), encoding="utf-8")


def _kill_runners(procs: list) -> None:
    """Never leave engine processes orphaned: on the public engine stop each
    runner's tree (it starts PyBNF as a child), then kill what is left."""
    if pf_engine._public():
        pf_engine._stop_all(procs)
    for p in procs:
        try:
            if p.poll() is None:
                p.kill()
        except Exception:
            pass


def _launch_runners(wd: Path, shards: list, halt: Path) -> list:
    """One reduced-priority runner subprocess per shard (app/core/proc.py).
    Split out so tests can fake fits; returns objects with poll() and kill()."""
    procs = []
    done = _cell_done_dir(wd)
    done.mkdir(parents=True, exist_ok=True)   # the runners write into it
    public = pf_engine._public()
    # the engine this week's fits run on, kept beside its markers: a week
    # stopped on one engine is never finished on the other (its cells would
    # be pooled as one week); the season's build record cannot see that
    # when no week had finished yet
    _week_engine(wd, "public" if public else "private")
    if public:
        # the public engine: the cells' lwf files, from what prepare
        # wrote; a cell the public engine cannot run is marked failed with
        # its reason, as a failed fit is, and not dispatched
        from app.core.engines import lwf
        untranslated = lwf.translate_cells([c for s in shards for c in s])
        for key, status in untranslated.items():
            mark_cell_done(wd, key, status)
        shards = [[c for c in s if c["key"] not in untranslated]
                  for s in shards]
        shards = [s for s in shards if s]
    try:
        for i, shard in enumerate(shards):
            sj = wd / f"cells_{i}.json"
            sj.write_text(json.dumps(shard), encoding="utf-8")
            runner = wd / f"runner_{i}.py"
            runner.write_text(
                lwf.runner_text(lwf.RETRO_RUNNER, pf_engine.RUNNER_COMMON,
                                cells_json=str(sj), halt_path=str(halt),
                                done_dir=str(done)) if public
                else _RETRO_RUNNER.format(
                    pybnf_path=str(pf_engine.PYBNF_PF),
                    common=pf_engine.RUNNER_COMMON, cells_json=str(sj),
                    halt_path=str(halt), done_dir=str(done)),
                encoding="utf-8")
            # own session/process group, as the forecast path does: this
            # daemon thread can die without a finally, and the recorded
            # group is what the relaunch sweeps (flubnf/cli.py)
            procs.append(subprocess.Popen(proc_mod.low_priority_cmd(
                         pf_engine.runner_cmd(runner)),
                         stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL,
                         **pf_engine.runner_popen_kwargs(
                             proc_mod.low_priority_popen_kwargs())))
    except BaseException:
        # interrupted while starting (a second Ctrl-C): the shards already
        # started lead their own sessions, so no Ctrl-C reaches them, and
        # are not yet in the registry the relaunch sweeps
        _kill_runners(procs)
        raise
    pf_engine.record_runner_pids(procs)
    return procs


def _run_round(root: Path, wd: Path, pending: list, width: int) -> None:
    """Dispatch the pending cells across runners and wait for them to drain.

    STOP/PAUSE are polled every FIT_POLL_S; the first sighting touches HALT
    and the runners drain. The caller decides what the flag means; this only
    guarantees the drain and that every finished fit left its marker."""
    wd = Path(wd)
    halt = wd / HALT_NAME
    halt.unlink(missing_ok=True)          # stale from an earlier segment
    before = len(cells_done(wd))
    # the same partition as the console forecast (pf.shard_cells)
    shards = pf_engine.shard_cells(pending, width)
    procs = _launch_runners(wd, shards, halt)
    flagged = False
    # the forecast path's time budget, in active time (a computer asleep
    # counts as one poll): the old deadline, max(2 h floor,
    # pf_engine.budget_seconds), in full; past it the round ends once no
    # fit has finished for pf_engine.stall_seconds, and at the ceiling
    # max(2 h, pf_engine.ceiling_seconds) in any case. Then the runners are
    # killed and the round raises; each finished fit keeps its marker, so
    # a resumed week refits only the rest
    watch = pf_engine.BudgetWatch(
        pending, max(WEEK_TIMEOUT_S, pf_engine.budget_seconds(shards)),
        max(WEEK_TIMEOUT_S, pf_engine.ceiling_seconds(shards)))
    try:
        while any(p.poll() is None for p in procs):
            if not flagged and (stop_path(root).exists()
                                or pause_path(root).exists()):
                halt.touch()          # dispatch no further fits; drain
                flagged = True
            over = watch.check(len(cells_done(wd)))
            if over:
                raise RuntimeError(
                    "PF runners timed out: "
                    + pf_engine.budget_words(watch, over, shards))
            _sleep(FIT_POLL_S)
    except BaseException:
        _kill_runners(procs)
        raise
    finally:
        # drained or killed: drop these pids from the takeover registry
        pf_engine.unrecord_runner_pids(procs)
    if not flagged and len(cells_done(wd)) <= before:
        # no fit finished and no flag: re-dispatching would spin forever
        raise RuntimeError("PF runners exited without completing any fit")


def _floor_recent(spec, locations: list, drop_same_day: bool,
                  cells=()) -> dict:
    """The observations the output floor's adaptive rate reads, per location,
    from the week's own vintage (floor.recent_observed, as the console
    builds them), less the weeks the filter left out of its fits (`cells`,
    prepare()'s, whose flags name them); {} when the file cannot be read
    (the floor then keeps its default rate everywhere)."""
    from app.core import data as _data
    try:
        path, _kind = _data.spec_source(spec)
        return recent_observed(path, locations, spec.forecast_date,
                               drop_same_day=drop_same_day,
                               weeks_to_drop=int(spec.weeks_to_drop or 0),
                               left_out=fitted.filter_weeks(cells))
    except Exception:
        return {}


def run_week(root: Path, season: str, asof: str, locations: list,
             replicates: int = 3, particles: int = 10_000,
             width: int = pf_engine.DEFAULT_SHARD_WIDTH,
             drop_same_day: bool = False,
             extra: dict | None = None, engine: str = "pf") -> dict:
    """One submission day: PF (sharded) + analogue; store samples+quantiles.

    Both members are stored through the console's output floor
    (app/core/floor.py, the default rate; the pf after the Oracle step,
    with the week's recent observations for the adaptive rate), so a
    replay scores what a submission would carry.

    `extra` is the spec's research dictionary (seed_anchor,
    continue_states, save_states; see pf_engine.continuation_for), recorded
    in the week's manifest so a resumed week is rebuilt if it changes.

    `engine` "analogue" stores the analogue alone (no pf block, no cells, no
    engine venv).

    STOP/PAUSE are honoured between fits (a stop raises SeasonStopped
    without storing; a pause holds here); a later run refits only cells
    with no marker. The samples file appears only when every cell is done."""
    if engine not in ENGINES:
        raise ValueError(f"engine must be one of {ENGINES}, got {engine!r}")
    # resolved: subprocesses with their own cwd read the paths written below
    root = Path(root).resolve()
    wd = _week_dir(root, asof)
    if week_done(root, asof):
        return read_week_samples(root, asof)
    # drop_same_day defaults OFF (the seal was fitted with the same-day week).
    # extra may override the model's season start (only its first observed
    # week and clock move; the vintages stay the season's) and the jitter.
    _x = extra or {}
    season_start = str(season_bounds(season)[0]
                       if _x.get("season_start") is None else _x["season_start"])
    jitter = float(RunSpec.jitter if _x.get("jitter") is None else _x["jitter"])
    spec = RunSpec(engine="retro", forecast_date=asof, locations=locations,
                   season_start=season_start, jitter=jitter,
                   replicates=replicates, particles=particles,
                   drop_same_day=drop_same_day, extra=dict(extra or {}))
    manifest = {"locations": [str(l) for l in locations],
                "replicates": int(replicates), "particles": int(particles),
                "season_start": spec.season_start,
                "drop_same_day": bool(drop_same_day)}
    if extra:
        # absent when empty (old weeks match); post-fit knobs stay out of
        # the fit record (knobs.fit_extra), so they never force a refit
        from app.core import knobs as _knobs
        manifest["extra"] = _knobs.fit_extra(extra)
    _check_stop(root)         # a standing flag must not even prepare a week
    hold_while_paused(root)
    # the missing-data rules (app/core/missing.py): each week's flagged
    # newest weeks go into the run record, only when a rule is on
    # ...and the Groundhog's zero-anchor location-weeks, when a rule is set
    rules = bool(MS.rules_of(extra) or MS.zero_anchor_of(extra))
    gh_flags: list = []
    an_kw = {"flags": gh_flags} if rules else {}
    if engine == "analogue":
        # the analogue alone; the manifest still records what produced the week
        manifest["engine"] = "analogue"
        wd.mkdir(parents=True, exist_ok=True)
        (wd / "manifest.json").write_text(json.dumps(manifest, indent=1),
                                          encoding="utf-8")
        an_q = {loc: floor_quantiles(q)
                for loc, q in an_engine.run(spec, **an_kw).items()}
        out = {"asof": asof,
               "analogue": {loc: {h: {str(k): v for k, v in q.items()}
                                  for h, q in qs.items()}
                            for loc, qs in an_q.items()}}
        write_week_samples(wd, out)
        if rules:
            _record_flags(root, asof, {"analogue": gh_flags})
        return out
    cells = _prepare_week(root, asof, spec, manifest)
    # a new call retries failed fits (their markers only let the old loop drain)
    for key in cells_failed(wd):
        (_cell_done_dir(wd) / f"{key}.json").unlink(missing_ok=True)
    while True:
        done_keys = cells_done(wd)
        pending = [c for c in cells if c["key"] not in done_keys]
        if not pending:
            break             # every fit is in; assembling costs nothing now
        _check_stop(root)     # a drained round's flag lands here, between fits
        hold_while_paused(root)
        _run_round(root, wd, pending, width)
    # prepare-stage failures have no marker but count like failed fits
    failed = {**pf_engine.read_prepare_failures(wd), **cells_failed(wd)}
    pf_samples = pf_engine.collect(wd)
    # a cell collect could not read (pf_status.json) counts like a failed
    # fit: named in failures.log and the stored week, and no prune
    failed.update({k: v for k, v in pf_engine.collect_failures(wd).items()
                   if k not in failed})
    if not pf_samples:
        # nothing to store = a broken engine: refuse rather than store an empty pf
        if failed:
            first = next(iter(failed.values()))
            raise RuntimeError(f"all {len(failed)} PF fits failed "
                               f"(first: {first}); the week is not stored")
        raise RuntimeError("every fitted cell's trajectory was unreadable "
                           "at collect; the week is not stored")
    if failed:
        (Path(root) / "failures.log").open("a", encoding="utf-8").write(
            f"{asof}: {len(failed)} PF cell(s) failed and are absent from "
            f"the stored week: {sorted(failed)[:6]}\n")
    # the Oracle step before storage; the member is stored under pf (the
    # filter's quantiles live in oracle.json). oracle = none stores the plain
    # filter and oracle.json says so.
    if oracle_mod.wanted(extra):
        member, _prov = oracle_mod.apply_week(
            pf_samples, asof, wd, extra=extra,
            weeks_to_drop=int(spec.weeks_to_drop or 0),
            drop_same_day=bool(drop_same_day))
    else:
        member, narrow_k = oracle_mod.narrow_filter(pf_samples, extra)
        oracle_mod.write_not_applied(
            wd, asof, "the replay asked for the plain filter (oracle = none)",
            narrow_k=narrow_k)
    # the output floor after the Oracle step, as the console applies it
    # (app/core/floor.py, the default rate): the stored week is what a
    # submission would carry, never a point mass
    recent = _floor_recent(spec, locations, drop_same_day, cells)
    stored = {"pf": {loc: floor_samples(s, loc, asof,
                                        recent=recent.get(loc, []))
                     for loc, s in member.items()}}
    an_q = {loc: floor_quantiles(q)
            for loc, q in an_engine.run(spec, **an_kw).items()}
    out = {"asof": asof,
           **stored,
           "analogue": {loc: {h: {str(k): v for k, v in q.items()}
                              for h, q in qs.items()}
                        for loc, qs in an_q.items()}}
    if failed:
        out["pf_failures"] = failed
    write_week_samples(wd, out)
    if rules:
        _record_flags(root, asof, {"analogue": gh_flags,
                                   "pf": MS.cell_flags(cells)})
    # prune intermediates now (never fatal), unless any fit failed: then
    # keep everything as evidence, as the console keeps a failed workroot
    if not failed:
        try:
            from app.core import reclaim
            reclaim.prune_week(wd)
        except Exception:
            pass
    return out


class GroundhogFormMismatch(KnobsMismatch):
    """A resume would mix two Groundhog forms in one season: the pooled
    form, the own-state form of 2026-10-15, the shipped form with the
    size-matched kernel, or two values of a share or a width."""


#: settings.oracle in a season's run record, by which way the step went
ORACLE_STEP_WORDS = {"applied": "applied",
                     "none": "none (the plain filter, a research run)"}


def groundhog_form_change(prior: dict, form) -> str | None:
    """None when a resume runs the form (`form`) the completed weeks did, by
    the record's groundhog_local_pools (no key: a tree from before
    2026-10-15, pooled); else the difference, in words that follow "has N
    completed weeks", with the settings where both are the own-state form. A
    command-line replay without the Oracle step was
    recorded as pooled until 2026-12-30 and ran the form of its preset."""
    from app.core import knobs as _knobs
    had = prior.get("groundhog_local_pools")
    name = str(prior.get("week_extra") or "")
    if (had is None and "groundhog_local_pools" in prior
            and "+oracle:none" in name and name.startswith("aux_preset:")):
        had = an_engine.effective_local_pools(
            {"local_pools": an_engine.shipped_local_pools(),
             "knobs": _knobs.legacy_settings_knobs(prior)})
    if had == form:
        return None

    def say(f):
        if f and not isinstance(f, dict):
            return "a Groundhog whose form cannot be read"
        if not f:
            return "the pooled Groundhog"
        return "the own-state Groundhog" + (
            f" ({', '.join(f'{k} {v}' for k, v in sorted(f.items()))})"
            if isinstance(had, dict) and had and form else "")
    return f"replayed with {say(had)}; this run asks for {say(form)}"


def replayed_form(prior: dict):
    """The form of the calendar model a command line resume of a recorded
    replay runs: its donor preset's, with the settings its weeks ran at."""
    from app.core import knobs as _knobs
    bare = donor_names(prior.get("week_extra"))[0] == "bare_analogue"
    return an_engine.effective_local_pools(
        {"local_pools": None if bare else an_engine.shipped_local_pools(),
         "knobs": {k.key: v for k, v, _ in _knobs.replay_differences(
             prior, {})}})


def member_change(root: Path, prior: dict, engine: str, week_extra,
                  knobs: dict) -> tuple | None:
    """What a resume would change about the models behind a season's
    completed weeks, as (exception class, words after "has N completed
    weeks"), or None: the engine preset, which way the Oracle step goes, the
    donor preset, the form that draws on it. For run_season and the
    console's form alike; reads the tree and writes nothing."""
    prior = prior if isinstance(prior, dict) else {}
    words = engine_preset_change(prior, engine)
    if words is None and pf_ran(engine):
        words = oracle_step_change(stored_oracle_step(root, prior),
                                   getattr(week_extra, "oracle", None))
    if words is None:
        words = donor_change(prior, getattr(week_extra, "__name__", ""))
    if words is not None:
        return ResumeMismatch, words
    if prior or not pf_ran(engine):
        words = groundhog_form_change(prior, an_engine.effective_local_pools(
            {"local_pools": getattr(week_extra, "local_pools", None),
             "knobs": dict(knobs or {})}))
    return None if words is None else (GroundhogFormMismatch, words)


def run_season(root: Path, season: str, locations: list, replicates=3,
               particles=10_000, width=pf_engine.DEFAULT_SHARD_WIDTH,
               progress=None, settings: dict | None = None,
               drop_same_day: bool = False, week_extra=None,
               engine: str = "pf", weeks: list | None = None) -> list:
    """Replay a season week by week, recording timing and honouring the STOP
    and PAUSE flags at fit resolution.

    `week_extra(asof, i, vintages)` returns week i's research dictionary
    (run_week's `extra`: a carried cloud, `flubnf retro --aux`). None means
    the shipped Groundhog (an_engine.SHIPPED_AUX preset, named in
    run_meta.json); the bare analogue must be asked for.

    `engine` "analogue" replays the Groundhog alone; recorded under
    `engine`, and a tree replayed one way is not resumed the other.

    `weeks`, an experiment's frozen plan (app/core/experiments.py), replays
    those weeks in place of the season's vintages; each must be a vintage
    of the season, once. It is recorded under settings.weeks at the first
    start, and a tree that records weeks replays them on every resume,
    whatever `weeks` says. A tree whose record holds another
    settings.experiment (an experiment's fingerprint) is never resumed,
    and one without it (a record that cannot be read, or weeks on disk
    without one, included) matches only a run without it.

    A refused resume, for this or for what member_change, settings_change,
    location_scope_change and engine_build_change say, writes nothing and
    clears no flag.

    Control points sit between fits (see run_week); a pause holds inside
    this call. `settings` (what the caller was asked for) is recorded with
    everything this function was given folded in.
    """
    root = Path(root).resolve()    # see run_week: subprocesses read these paths
    root.mkdir(parents=True, exist_ok=True)
    # an experiment's tree (app/core/experiments.py) resumes only as the
    # same experiment, on the weeks recorded at its first start; read before
    # anything is written, so a refused call clears no flag of a live run
    meta = read_meta(root)                    # {}: none, or unreadable
    had = meta.get("settings") if meta else None
    if not isinstance(had, dict) and (meta or meta_path(root).exists()
                                      or _weeks_on_disk(root)):
        # a damaged record, or weeks without one: no experiment
        had = {}
    # two workers would write one week's folders at once, and the second
    # would clear the first's pause: the console asks before it starts one,
    # a Terminal has only this
    if pid := other_worker(meta):
        raise ResumeMismatch(
            f"{season} at {root} is being replayed now (process {pid}). "
            "Stop that replay, or wait for it.")
    from app.core.replay_bundle import imported_info
    if imported_info(root):
        raise ResumeMismatch(
            f"{season} at {root} is an imported replay, which is read only: "
            "weeks added to it would not be in its scores.")
    want = (settings or {}).get("experiment")
    if had is not None and had.get("experiment") != want:
        raise ResumeMismatch(
            f"{season} at {root} holds a replay of experiment "
            f"{str(had.get('experiment') or 'none')[:8]}; this run is "
            f"{str(want or 'none')[:8]}. Resuming would mix two experiments "
            "in one folder. Delete the folder to run it again.")
    seen = season_vintages(season)
    frozen = (had or {}).get("weeks")
    if frozen is None:
        frozen = weeks
    if frozen is not None and not (
            isinstance(frozen, (list, tuple)) and frozen
            and all(isinstance(w, str) and w in seen for w in frozen)
            and len(set(frozen)) == len(frozen)):
        # each week names a folder _prepare_week may remove
        raise ValueError(
            f"{season} at {root}: {str(frozen)[:120]} is not a list of "
            "distinct weeks of the season here; nothing was replayed")
    vintages = list(seen if frozen is None else frozen)
    # an earlier replay's STOP or PAUSE, cleared once this one is not refused;
    # one asked for from here on is this replay's own
    stale = {p: p.stat().st_mtime_ns
             for p in (stop_path(root), pause_path(root)) if p.exists()}
    # recorded before the first week, so an interrupted run still says what ran
    rec = dict(settings or {})
    if frozen is not None:
        rec["weeks"] = vintages
    rec.setdefault("season", season)
    rec.setdefault("locations", [str(l) for l in locations])
    rec.setdefault("replicates", int(replicates))
    rec.setdefault("particles", int(particles))
    rec.setdefault("drop_same_day", bool(drop_same_day))
    rec.setdefault("width", int(width))
    if engine not in ENGINES:
        raise ValueError(f"engine must be one of {ENGINES}, got {engine!r}")
    rec["engine"] = engine
    if week_extra is None:
        week_extra = an_engine.aux_preset(an_engine.SHIPPED_AUX)
    rec.setdefault("week_extra", getattr(week_extra, "__name__", "custom"))
    # model knobs: one configuration per tree. The record (settings.knobs,
    # or what a pre-registry record's particles/replicates imply) must
    # match before completed weeks are resumed; start over (archive or
    # discard) to change them. Recorded only when off the shipped set.
    from app.core import knobs as _knobs
    # What the weeks carry (`knobs` on the callable) is asked for whether or
    # not `settings` says so.
    want = {**_knobs.legacy_settings_knobs(rec),
            **(getattr(week_extra, "knobs", None) or {})}
    # the Groundhog's own-state weighting the weeks will run (None: the
    # pooled form), read from what the week dictionary DECLARES it carries
    # (`local_pools` on the callable: the presets and the knob wrapper
    # declare it; a custom callable that does not runs pooled) with the
    # knobs on top; never by calling it, which a carry callable would
    # count as a week. A tree replayed under another form is refused
    # below, like another knob set.
    rec["groundhog_local_pools"] = an_engine.effective_local_pools(
        {"local_pools": getattr(week_extra, "local_pools", None),
         "knobs": dict(want or {})})
    if want:
        rec["knobs"] = want
        rec["knobs_digest"] = _knobs.digest(want)
    else:
        rec.pop("knobs", None)
        rec.pop("knobs_digest", None)
    # the engine build the filter weeks are fitted by: one per season (a
    # resume on another commit, or with local edits made or undone, is
    # refused below); none for a Groundhog-only replay. A build that cannot
    # be read (the public engine's probe timed out, a lock whose wheel names
    # no commit, a checkout git will not read) records the engine alone,
    # {"engine": ...}, so a resume on the other engine is refused
    # (engine_build.change) and engine_of names the one the season began
    # on, never private by default
    from app.core import engine_build as _eb
    build = _eb.engine_build() if pf_ran(engine) else {}
    rec.pop("engine_build", None)
    if _eb.record(build):
        rec["engine_build"] = _eb.record(build)
    elif pf_ran(engine):
        rec["engine_build"] = _eb.engine_record(build)
    # the shipped defaults of the day the season began: a later resume that
    # finds one moved is refused, not run at another value
    rec[_knobs.DEFAULTS_KEY] = _knobs.replay_defaults()
    if _weeks_on_disk(root):
        prior = (read_meta(root) or {}).get("settings") or {}
        # one engine preset, one way of the Oracle step, one donor preset
        # and one form of drawing on it per season
        mixed = member_change(root, prior, engine, week_extra, want)
        if mixed:
            raise mixed[0](
                f"{season} at {root} has completed weeks {mixed[1]}. "
                "Resuming would mix two models in one season. Archive or "
                "discard the existing results to change it.")
        step = stored_oracle_step(root, prior) if pf_ran(engine) else None
        had = _knobs.legacy_settings_knobs(prior)
        # by value: a record from before the zero-anchor rule replayed as
        # abstain, and one that left a default to its day ran that default
        moved = settings_change(prior, want, engine, step)
        if moved and moved[0] == "default":
            raise KnobsMismatch(
                f"{season} at {root} has completed weeks {moved[1]}. Set the "
                "value they ran at to resume it, or archive or discard the "
                "existing results.")
        if moved:
            raise KnobsMismatch(
                f"{season} at {root} has completed weeks replayed with "
                f"model settings {_knobs.label(_knobs.from_record(had))}; "
                f"this run asks for {_knobs.label(_knobs.from_record(want))}."
                " Archive or discard the existing results to change them.")
        if _knobs.settings_digest(had) != _knobs.settings_digest(want):
            # the same values, recorded against other defaults: the season
            # keeps the record its weeks were stored under
            rec["knobs"], rec["knobs_digest"] = had, _knobs.digest(had)
            if not had:
                rec.pop("knobs"), rec.pop("knobs_digest")
        rec.pop(_knobs.DEFAULTS_KEY)
        if isinstance(prior.get(_knobs.DEFAULTS_KEY), dict):
            rec[_knobs.DEFAULTS_KEY] = dict(prior[_knobs.DEFAULTS_KEY])
        # which way the step went, kept when no new week is left to say it
        if step:
            rec.setdefault("oracle", ORACLE_STEP_WORDS[step])
        # the donors' banks refreshed since: both names stay on record, the
        # earlier one with the last week stored under it
        history = prior.get("week_extra_history")
        history = list(history) if isinstance(history, list) else []
        was = prior.get("week_extra")
        if was and donor_names(was)[1] != donor_names(rec["week_extra"])[1]:
            history.append({"week_extra": was, "through": max(
                f.parent.name for f in season_week_files(root))})
        if history:
            rec["week_extra_history"] = history
        # completed weeks are skipped on resume, so another location list
        # would pool weeks fitted over different scopes under one record
        change = location_scope_change(prior.get("locations"), locations)
        if change:
            raise LocationsMismatch(
                f"{season} at {root} has completed weeks {change}. "
                "Resuming would mix two location scopes in one season. "
                "Archive or discard the existing results to change it.")
        # nor on another engine build: weeks fitted by two engines would
        # be scored as one season. A record from before builds were
        # recorded resumes as before (and is not stamped by the resume)
        bchange = engine_build_change(prior, engine, build)
        if bchange:
            # the engine the season began on (a record with no build was
            # fitted by the private engine) against this machine's
            had_engine = _eb.engine_of(prior.get("engine_build")
                                       if isinstance(prior, dict) else None)
            if had_engine != _eb.engine_of(build):
                remedy = (f"To finish it on the {had_engine} engine it began "
                          f"on: {_eb.switch_step(had_engine)}; or archive or "
                          "discard the existing results to replay it on this "
                          "one.")
            else:
                remedy = ("Switch the engine back, or archive or discard the "
                          "existing results to replay it on this one.")
            raise EngineBuildMismatch(
                f"{season} at {root} has completed weeks that {bchange}. "
                f"Resuming would mix two engine builds in one season. {remedy}")
        if prior and "engine_build" not in prior:
            rec.pop("engine_build", None)
        elif (isinstance(prior.get("engine_build"), dict)
              and not _eb.known(prior["engine_build"])):
            # begun with its build unread: the resume keeps the engine-only
            # record, never stamps a build its first weeks may not have run
            # (each week's own build is in week_engine_builds)
            rec["engine_build"] = dict(prior["engine_build"])
        if prior and "knobs" not in prior:
            # a tree from before the registry resumed as it was: never
            # reclassified as modified by the resume
            rec.pop("knobs", None)
            rec.pop("knobs_digest", None)
    # the output floor run_week applies, recorded so a season stored before
    # replays applied it (no such key) can be told apart; a resume of one
    # says which of its weeks carry it
    if _weeks_on_disk(root):
        prior_floor = ((read_meta(root) or {}).get("settings")
                       or {}).get("output_floor")
        rec["output_floor"] = prior_floor or FLOOR_FROM_RESUME
    else:
        rec["output_floor"] = FLOOR_APPLIED
    for p, asked in stale.items():
        with suppress(FileNotFoundError):       # taken back since
            if p.stat().st_mtime_ns == asked:
                p.unlink()
    _start_record(root, season, len(vintages), rec)
    beat = _Heartbeat(root)
    beat.start()
    done = []
    failed: list = []
    try:
        for i, asof in enumerate(vintages):
            _check_stop(root)                 # stop before dispatching a NEW week
            hold_while_paused(root)
            if week_done(root, asof):
                if progress:
                    progress(asof)
                continue          # never redone, never timed
            # the engine is re-read before every filter week: a branch
            # switched or a file edited mid-season stops the season here,
            # so no week is fitted by another build than the record names
            if _eb.record(build):
                moved = _eb.change(_eb.record(build), _eb.engine_build())
                if moved:
                    why = (f"stopped before {asof}: the engine changed during "
                           f"the replay (the completed weeks {moved}). "
                           "Switch the engine back and resume.")
                    _record_stop_reason(root, why)
                    raise EngineBuildChanged(f"{season}: {why}")
            # time by active-seconds delta: a pause can hold inside the week
            e0 = elapsed_now(read_meta(root))
            try:
                # inside the try: a raising callback fails the week, not the season
                wx = week_extra(asof, i, vintages) if week_extra else None
                if engine == "pf":
                    # whether the stored pf is the member or the plain
                    # filter, one of the two all season: a week_extra that
                    # does not declare it is held to it week by week
                    step = "applied" if oracle_mod.wanted(wx) else "none"
                    said = (read_meta(root).get("settings") or {}).get("oracle")
                    if not said:
                        _record_setting(root, "oracle", ORACLE_STEP_WORDS[step])
                    elif oracle_applied(said) != (step == "applied"):
                        raise ResumeMismatch(
                            "the season's weeks were " + oracle_step_change(
                                "applied" if oracle_applied(said) else "none",
                                step).replace("this run", "this week"))
                run_week(root, season, asof, locations, replicates, particles,
                         width, drop_same_day=drop_same_day, extra=wx,
                         engine=engine)
                done.append(asof)
                # completed weeks only are timed
                _record_week(root, asof, elapsed_now(read_meta(root)) - e0)
                if _eb.record(build):
                    _record_week_build(root, asof, _eb.record(build))
            except SeasonStopped:
                # bank the segment's seconds; no entry for an incomplete week
                _record_partial(root, asof, elapsed_now(read_meta(root)) - e0)
                raise
            except EngineBuildMismatch as e:
                # the week began on the other engine (_week_engine): stop and
                # say why, rather than fail it and fit the rest on this one
                why = f"stopped at {asof}: {e}"
                _record_stop_reason(root, why)
                raise EngineBuildChanged(f"{season}: {why}") from e
            except Exception as e:              # a bad week never kills the season
                (root / "failures.log").open("a", encoding="utf-8").write(
                    f"{asof}: {e}\n")
                failed.append(f"{asof}: {e}")
            if progress:
                progress(asof)
    except (SeasonStopped, EngineBuildChanged):
        _finish_record(root, "stopped")
        raise
    except BaseException:
        # a progress callback may stop by raising: the flag on disk decides
        _finish_record(root, "stopped" if stop_path(root).exists() else "error")
        raise
    else:
        # every week failed: an error naming the first (the card's badge
        # shows it), never "complete" with no weeks
        _finish_record(root, "done" if done or not failed
                       else f"error: {failed[0][:150]}")
    finally:
        beat.stop()
    return done


#: scores.json's version, stored in every row's SCORES_V_COLUMN. 2: the
#: FluSight cell rule (scoring.cell_scored: truth of 0 and a median of 0
#: scored) with log-scale WIS and 50/80/95 coverage per row. A file without
#: it (version 1: truth > 0 and median > 0, no such columns) is not current,
#: so finalize_season rescores a live root; a sealed root keeps its file and
#: every reader of the new columns treats them as absent.
SCORES_V = 2
SCORES_V_COLUMN = "scores_v"


def scores_version(df) -> int:
    """The version a parsed scores frame was written under (1 for a file
    from before the version column; 0 for no frame)."""
    if df is None:
        return 0
    if SCORES_V_COLUMN not in getattr(df, "columns", ()) or not len(df):
        return 1
    try:
        return int(pd.to_numeric(df[SCORES_V_COLUMN], errors="coerce").min())
    except (TypeError, ValueError):
        return 1


def filter_scores_missing(root: Path, df) -> bool:
    """Whether a live root's scores lack the Liu-West filter alone although
    its newest week's oracle.json carries it (scores written before the
    filter was scored), or lack its narrowed form although that week was
    narrowed: then the root is rescored once. A sealed or imported root
    without oracle.json never asks for it."""
    if df is None or not len(df) or "model" not in getattr(df, "columns", ()):
        return False
    have = set(df["model"].unique())
    want = {FILTER_MEMBER: filter_quantiles,
            NARROWED_MEMBER: narrowed_filter_quantiles}
    if have >= set(want):
        return False
    weeks = season_sample_files(Path(root))
    return bool(weeks) and any(
        read(weeks[-1].parent) is not None
        for m, read in want.items() if m not in have)


def scores_frame_current(df) -> bool:
    """Whether a parsed scores frame is this version's: the version column
    says so, or the frame has no rows (an empty file scores nothing under
    either rule, and is rescored while unscoreable anyway)."""
    if df is None:
        return False
    if not len(df):
        return True
    return scores_version(df) >= SCORES_V


#: the members score_season scores: the shipped Oracle SIHRS, the
#: Liu-West filter alone before the Oracle step (present only where the
#: step ran; retro_store.FILTER_MEMBER), and the Groundhog
SCORED_MEMBERS = ("pf", FILTER_MEMBER, "analogue")


def score_season(root: Path, season: str, week_cb=None) -> pd.DataFrame:
    """Score every stored week vs settled truth: one row per (member,
    location, as-of, horizon) of SCORED_MEMBERS, under THE cell rule
    (scoring.cell_scored) with the per-cell metrics (scoring.cell_metrics)
    and the baseline's WIS and log-scale WIS on the same cell. Nothing is
    blended (older files' "ensemble" rows are not reproduced by a rescore).
    A week whose Oracle step narrowed its forecasts also scores the filter
    narrowed the same way (retro_store.NARROWED_MEMBER).
    `week_cb(i, n)` as week i of the n stored weeks starts (a progress
    line's count; never fatal).

    Columns: model, location, fips, asof, horizon, wis, log_wis, cov50,
    cov80, cov95 (0/1), base_wis, base_log_wis, rel, scores_v."""
    from app.core import scoring
    from datetime import timedelta
    truth, n2f = scoring.load_truth()
    rows = []
    files = season_sample_files(root)
    for i, wk in enumerate(files, 1):
        _tell(week_cb, i, len(files))
        asof = wk.parent.name; T = pd.Timestamp(asof)
        mq = week_member_quantiles(root, asof)
        by_model = {m: mq.get(m, {}) for m in SCORED_MEMBERS}
        narrowed = narrowed_filter_quantiles(wk.parent)
        if narrowed:
            by_model[NARROWED_MEMBER] = narrowed
        for loc in set().union(*by_model.values()):
            fips = n2f.get(loc)
            if not fips:
                continue
            for model, qs in ((m, q.get(loc, {}))
                              for m, q in by_model.items()):
                for h in hz.HORIZONS:
                    q = qs.get(h)
                    # canonical horizon h is h+1 weeks past the as-of
                    actual = truth.get(
                        (fips, T + timedelta(days=7 * (int(h) + 1))))
                    # the rule's truth and forecast halves; the baseline
                    # half is the join below
                    if not (scoring.truth_settled(actual)
                            and scoring.forecast_scoreable(q)):
                        continue
                    m = scoring.cell_metrics(q, actual)
                    if m is None:
                        continue
                    rows.append({"model": model, "location": loc, "fips": fips,
                                 "asof": asof, "horizon": int(h), **m})
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    # baseline per asof (the validated construction)
    bases, lbases = {}, {}
    for asof in df["asof"].unique():
        fips_set = set(df[df["asof"] == asof].fips)
        bases.update(scoring._baseline_cells(asof, fips_set, truth))
        lbases.update(scoring._baseline_log_cells(asof, fips_set, truth))
    df["base_wis"] = [bases.get((r.fips, r.asof, r.horizon), np.nan)
                      for r in df.itertuples()]
    df["base_log_wis"] = [lbases.get((r.fips, r.asof, r.horizon), np.nan)
                          for r in df.itertuples()]
    df = df.dropna(subset=["base_wis"])
    df["rel"] = df.wis / df.base_wis
    df[SCORES_V_COLUMN] = SCORES_V
    return df


#: bump when the aggregate's construction or cached shape changes
#: (v2: a fitted US block is excluded from the sum; v3: no blend row;
#: v4: the FluSight cell rule, log-scale relWIS and coverage per member).
#: It also keys every week's national quantile sets
#: (playback_cache/us_quantiles/), which a rescore no longer rebuilds: any
#: change to national_week_quantiles must bump it
#: (app/tests/test_season_cache.py pins the construction to this value)
NATIONAL_CACHE_V = 4

#: the analogue's national Monte Carlo draws, matching the PF's 3 x 10k
_NATIONAL_DRAWS = 30_000

#: the per-week national quantile sets, under playback_cache: a
#: SUBDIRECTORY, so report_season._newest_input's playback_cache/*.json
#: glob never takes them for new report inputs
US_QUANTILES_DIRNAME = "us_quantiles"


def national_week_quantiles(d: dict, levels: list) -> tuple:
    """(pf_nat, an_nat) for one stored week's forecasting samples `d`
    (read_samples), each {horizon: {level: quantile}} of the US built from
    the week's STATE forecasts (national_aggregate's construction):

      * pf: per-state draws summed by draw index; quantiles of the sums.
      * analogue (quantiles, not draws): each state's quantile curve
        inverted and sampled with uniforms seeded by (as-of, location,
        horizon), the draws summed across states and re-quantiled.

    Cached per week by _national_week (NATIONAL_CACHE_V keys it)."""
    import zlib
    from app.core import us_national as usn
    asof = d["asof"]
    # sum jurisdictions only: a fitted US block would double the nation
    pf_locs = [l for l in d.get("pf", {}) if not usn.is_us(l)]
    an_locs = [l for l in d.get("analogue", {}) if not usn.is_us(l)]
    pf_nat, an_nat = {}, {}
    for h in hz.HORIZONS:
        arrs = []
        for loc in pf_locs:
            a = np.asarray(d["pf"][loc].get(h, []), float)
            if a.size:
                arrs.append(a)
        if arrs:
            n = min(a.size for a in arrs)
            tot = np.zeros(n)
            for a in arrs:      # a non-finite draw in ANY state poisons
                tot += a[:n]    # that index; the finite filter drops it
            tot = tot[np.isfinite(tot)]
            if tot.size:
                pf_nat[h] = {L: float(np.quantile(tot, L))
                             for L in levels}
        draws = None
        for loc in an_locs:
            q = d["analogue"][loc].get(h)
            if not q:
                continue
            ks = sorted(q, key=float)
            lv = np.asarray([float(k) for k in ks])
            # monotone repair against tiny stored quantile inversions
            vv = np.maximum.accumulate(
                np.asarray([float(q[k]) for k in ks]))
            rng = np.random.default_rng(
                zlib.crc32(f"{asof}|{loc}|{h}".encode()))
            v = np.interp(rng.random(_NATIONAL_DRAWS), lv, vv)
            draws = v if draws is None else draws + v
        if draws is not None:
            draws = draws[np.isfinite(draws)]
            if draws.size:
                an_nat[h] = {L: float(np.quantile(draws, L))
                             for L in levels}
    return pf_nat, an_nat


def _samples_content_bytes(sp: Path, st: os.stat_result) -> int:
    """How many bytes a stored samples file holds once read, modulo 2**32:
    a plain file's size, a gzip file's own record of it (the last four
    bytes, little-endian, as gzip writes them). The same before and after
    compress_samples_file."""
    if not str(sp).endswith(".gz"):
        return st.st_size % 2 ** 32
    with open(sp, "rb") as f:
        f.seek(-4, os.SEEK_END)
        return int.from_bytes(f.read(4), "little")


def _national_week_key(sp: Path, levels: list) -> dict:
    """One week's national quantile sets' validity key: the construction's
    version and draws, the samples file's mtime to the nanosecond and the
    bytes it holds once read (_samples_content_bytes), the levels and the
    horizons. compress_samples_file keeps both the mtime and the content,
    so reclaim's gzip leaves the week's cache valid; a samples file
    replaced within the same second (a restore that keeps times, a file
    system with coarse times) changes the size, the nanoseconds or both."""
    st = sp.stat()
    return {"v": NATIONAL_CACHE_V, "draws": _NATIONAL_DRAWS,
            "mtime_ns": st.st_mtime_ns,
            "bytes": _samples_content_bytes(sp, st),
            "levels": list(levels), "horizons": list(hz.HORIZONS)}


#: a temporary week cache older than this, in seconds, belongs to a writer
#: that died between its write and its rename (a write takes milliseconds)
_US_QUANTILES_TMP_STALE_S = 600.0


def _sweep_us_quantiles_tmp(root: Path) -> None:
    """Remove playback_cache/us_quantiles/*.tmp files left by a process
    killed between writing a week's cache and renaming it
    (_national_week), once they are _US_QUANTILES_TMP_STALE_S old; a
    writer still at work is never touched. Never fatal."""
    qd = Path(root) / "playback_cache" / US_QUANTILES_DIRNAME
    now = time.time()
    try:
        tmps = list(qd.glob("*.tmp"))
    except OSError:
        return
    for p in tmps:
        try:
            if now - p.stat().st_mtime > _US_QUANTILES_TMP_STALE_S:
                p.unlink()
        except OSError:
            pass


def _national_week(root: Path, sp: Path, levels: list) -> tuple:
    """(asof, pf_nat, an_nat) for one stored week (national_week_quantiles),
    from playback_cache/us_quantiles/<week>.json while its key holds, else
    from the forecasting samples, then cached. A cache that cannot be read is a miss;
    one that cannot be written (a sealed or read-only tree) is skipped, as
    is one for a tree a delete or a move holds (retro_store.writing_into)
    or a tree deleted meanwhile: no folder is made for either."""
    from app.core.retro_store import writing_into
    cf = (root / "playback_cache" / US_QUANTILES_DIRNAME
          / f"{sp.parent.name}.json")
    try:
        key = _national_week_key(sp, levels)
    except OSError:
        key = None
    if key is not None:
        try:
            c = json.loads(cf.read_text(encoding="utf-8"))
            if c.get("key") == key:
                # JSON keys are float reprs: float(k) gives each level back
                return (str(c["asof"]),
                        {h: {float(k): float(v) for k, v in q.items()}
                         for h, q in c["pf"].items()},
                        {h: {float(k): float(v) for k, v in q.items()}
                         for h, q in c["analogue"].items()})
        except Exception:
            pass
    d = read_samples(sp)
    asof = d["asof"]
    pf_nat, an_nat = national_week_quantiles(d, levels)
    del d
    if key is not None:
        # a name per writer: two threads finishing one week never share it
        tmp = cf.with_name(
            f"{cf.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        text = json.dumps({"key": key, "asof": asof,
                           "pf": pf_nat, "analogue": an_nat})
        try:
            with writing_into(root) as ok:
                # never re-create a tree deleted meanwhile: no parents=True
                if ok and Path(root).is_dir():
                    cf.parent.parent.mkdir(exist_ok=True)
                    cf.parent.mkdir(exist_ok=True)
                    tmp.write_text(text, encoding="utf-8")
                    os.replace(tmp, cf)
        except OSError:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
    return asof, pf_nat, an_nat


def national_aggregate(root: Path, week_cb=None) -> dict | None:
    """US-national relWIS constructed from the stored STATE forecasts,
    each member on its own, states treated as independent
    (national_week_quantiles: pf's draws summed by draw index, the
    analogue's quantile curves sampled and summed).

    Scored per (week, horizon) against the hub's US truth like
    score_season (the same cell rule and baseline). Expensive, so cached in
    playback_cache/us_aggregate.json keyed by _national_cache_key; the
    last computation's cost rides along as `seconds`. Each week's quantile
    sets are cached on their own (_national_week), so a rescore (new truth,
    new scores.json) reads no forecasting samples.

    Returns {member: relWIS, "cells": {member: n}, "log_rel": {member:
    log-scale relWIS}, "cov": {member: {"50", "80", "95"}}, "weeks",
    "seconds"} (scoring.pooled_metrics over the member's national cells).

    A delete or a move that holds the tree when the result is to be cached
    (a results page or a report that passed its checks before the delete
    began): nothing is written, neither the week caches nor this one, and
    retro_store.TreeBusy is raised, as the weeks read may be a part of the
    season. A tree deleted meanwhile is not made again. `week_cb(i, n)` as
    week i of the n stored weeks starts, when it is worked out (a progress
    line's count; never fatal).
    """
    from datetime import timedelta
    from app.core import scoring
    from flubnf.quantiles import FLUSIGHT_QUANTILES as QL
    root = Path(root)
    wks = season_sample_files(root)
    if not wks:
        return None
    key = _national_cache_key(root)
    cf = root / "playback_cache" / "us_aggregate.json"
    try:
        cached = json.loads(cf.read_text(encoding="utf-8"))
        if cached.get("key") == key:
            return cached["result"]
    except Exception:
        pass
    t0 = time.monotonic()
    # a recomputation follows any that a killed process left unfinished:
    # its temporary week caches go now
    _sweep_us_quantiles_tmp(root)
    truth, _n2f = scoring.load_truth()
    levels = [float(L) for L in QL]
    rows = []                       # (model, asof, horizon 0-based, metrics)
    for i, wp in enumerate(wks, 1):
        _tell(week_cb, i, len(wks))
        asof, pf_nat, an_nat = _national_week(root, wp, levels)
        T = pd.Timestamp(asof)
        for model, qs in (("pf", pf_nat), ("analogue", an_nat)):
            for h in hz.HORIZONS:
                q = qs.get(h)
                actual = truth.get(
                    ("US", T + timedelta(days=7 * (int(h) + 1))))
                # the same cell rule as score_season (baseline half below)
                if not (scoring.truth_settled(actual)
                        and scoring.forecast_scoreable(q)):
                    continue
                m = scoring.cell_metrics(q, actual)
                if m is None:
                    continue
                rows.append((model, asof, int(h), m))
    bases, lbases = {}, {}
    for asof in {r[1] for r in rows}:
        bases.update(scoring._baseline_cells(asof, {"US"}, truth))
        lbases.update(scoring._baseline_log_cells(asof, {"US"}, truth))
    result = {"cells": {}, "weeks": len(wks), "log_rel": {}, "cov": {}}
    for model in ("pf", "analogue"):
        cells = [{**m, "base_wis": bases.get(("US", asof, h)),
                  "base_log_wis": lbases.get(("US", asof, h), np.nan)}
                 for mm, asof, h, m in rows if mm == model]
        cells = [c for c in cells if c["base_wis"] is not None]
        if cells:
            pm = scoring.pooled_metrics(pd.DataFrame(cells))
            if pm["rel"] is not None:
                result[model] = pm["rel"]
            result["cells"][model] = pm["n"]
            result["log_rel"][model] = pm["log_rel"]
            result["cov"][model] = pm["cov"]
    result["seconds"] = round(time.monotonic() - t0, 1)
    # atomic; an unwritable tree (sealed, read-only) just recomputes next
    # time. Nothing is written into a tree a delete or a move holds
    # (retro_store.writing_into), and no folder is made for a tree deleted
    # meanwhile (no parents=True)
    from app.core.retro_store import TreeBusy, writing_into
    text = json.dumps({"key": key, "result": result})
    with writing_into(root) as ok:
        if ok and root.is_dir():
            try:
                cf.parent.mkdir(exist_ok=True)
                tmp = cf.with_name(cf.name + ".tmp")
                tmp.write_text(text, encoding="utf-8")
                os.replace(tmp, cf)
            except OSError:
                pass
    if not ok:
        # its weeks were going while it was worked out: no figure is given
        # for them (us_national.aggregate_row says why)
        raise TreeBusy("the run is being deleted or moved, so its national "
                       "aggregate was not built")
    return result


def _national_cache_key(root: Path) -> dict:
    """The national aggregate's validity key, exactly as national_aggregate
    builds it: version, per-week samples mtimes, scores mtime."""
    root = Path(root)
    wks = season_sample_files(root)
    sf = root / "scores.json"
    return {"v": NATIONAL_CACHE_V,
            "weeks": {p.parent.name: int(p.stat().st_mtime) for p in wks},
            "scores_mtime": int(sf.stat().st_mtime) if sf.is_file() else 0}


def national_aggregate_fresh(root: Path) -> bool:
    """Whether the cached national aggregate is valid (a cheap check: the
    results page uses it to choose between serving and the preparing state)."""
    root = Path(root)
    if not season_sample_files(root):
        return True                     # nothing to aggregate: nothing stale
    cf = root / "playback_cache" / "us_aggregate.json"
    try:
        cached = json.loads(cf.read_text(encoding="utf-8"))
        return cached.get("key") == _national_cache_key(root)
    except Exception:
        return False


def scores_current(root: Path) -> bool:
    """Whether scores.json exists, parses, is this SCORES_V's (a file
    scored under the earlier cell rule is not), carries the Liu-West filter
    alone where its weeks do (filter_scores_missing), and is newer than
    every stored week and the truth (see scores_scoreable for whether it
    has rows). A replay imported from another computer keeps the scores it
    came with: they are current while they parse and are this SCORES_V's."""
    root = Path(root)
    sf = root / "scores.json"
    weeks = season_sample_files(root)
    if not weeks:
        return True
    if not sf.is_file():
        return False
    try:
        from app.core import replay_bundle
        if replay_bundle.imported_info(root):
            return scores_frame_current(pd.read_json(sf))
        from app.core.data import truth_mtime
        if sf.stat().st_mtime < max([p.stat().st_mtime for p in weeks]
                                    + [truth_mtime()]):
            return False           # older than a sample, or than the truth
        df = pd.read_json(sf)
        return scores_frame_current(df) and not filter_scores_missing(root, df)
    except Exception:
        return False


def scores_scoreable(root: Path) -> bool:
    """Whether scores.json carries scored rows (empty means truth has not
    settled, or scoring failed)."""
    sf = Path(root) / "scores.json"
    try:
        d = pd.read_json(sf)
        return (not d.empty) and ("model" in d.columns)
    except Exception:
        return False


def newest_samples_mtime(root: Path) -> int:
    """The newest stored week's mtime (0 with none): a finalize job's input stamp."""
    try:
        return max((int(p.stat().st_mtime)
                    for p in season_sample_files(root)), default=0)
    except OSError:
        return 0


#: the finalize phases, in order (the job's phase, as the status poll
#: names it)
FINALIZE_PHASES = ("scoring cells", "building national aggregate",
                   "warming playback", "pruning intermediates")
#: each phase in the preparing state's plain words; "preparing" is the
#: job's state before its first phase. A phase that goes week by week
#: adds its count (finalize_season's count_cb)
FINALIZE_WORDS = {"preparing": "Starting",
                  "scoring cells": "Scoring each week's forecasts",
                  "building national aggregate":
                      "Adding up the US national forecast",
                  "warming playback": "Preparing each week's playback",
                  "pruning intermediates": "Removing leftover fit files"}


def finalize_words(phase: str, count=None) -> str:
    """The preparing state's line for a phase: its plain words, then
    "week i of n" while a count is known ("Scoring each week's forecasts:
    week 3 of 28"); a phase not in FINALIZE_WORDS as given."""
    words = FINALIZE_WORDS.get(phase, phase)
    try:
        i, n = count
        return f"{words}: week {int(i)} of {int(n)}" if n else words
    except (TypeError, ValueError):
        return words


def _tell(cb, *args) -> None:
    """A progress callback, never fatal to the work it reports on."""
    if cb:
        try:
            cb(*args)
        except Exception:
            pass


def finalize_season(root: Path, season: str,
                    phase_cb=None, force: bool = False,
                    count_cb=None) -> dict:
    """Everything the results page needs, computed once: score the season
    (atomic scores.json; skipped when current and scoreable unless
    `force`), build the national aggregate, warm every playback payload,
    prune. Returns seconds per phase; `phase_cb(phase)` at each transition
    and, in the phases that go week by week (scoring, the national
    aggregate when it is worked out, playback), `count_cb(i, n)` as week i
    of n starts.

    Scoring must land first: the other caches are keyed on scores.json's
    mtime. Warming failures are not fatal (the week builds on first view)."""
    from app.core import playback, replay_bundle
    root = Path(root)
    seconds: dict = {}

    def _phase(name):
        _tell(phase_cb, name)
        return time.monotonic()

    if force or not (scores_current(root) and scores_scoreable(root)):
        t = _phase("scoring cells")
        df = score_season(root, season, week_cb=count_cb)
        # atomic: a viewer never sees a half-written scores.json
        tmp = root / "scores.json.tmp"
        df.to_json(tmp)
        replay_bundle.keep_exported_scores(root)
        os.replace(tmp, root / "scores.json")
        replay_bundle.note_scored_here(root)
        seconds["scoring"] = round(time.monotonic() - t, 1)

    t = _phase("building national aggregate")
    try:
        national_aggregate(root, week_cb=count_cb)
    except Exception:
        pass          # the page omits the row rather than failing the job
    seconds["national"] = round(time.monotonic() - t, 1)

    t = _phase("warming playback")
    weeks = sorted(p.parent.name for p in season_sample_files(root))
    for i, w in enumerate(weeks, 1):
        _tell(count_cb, i, len(weeks))
        try:
            playback.build_week(root, season, w)
        except Exception:
            continue  # that week builds on first view, exactly as before
    seconds["playback"] = round(time.monotonic() - t, 1)

    # sweep leftover fit intermediates (reclaim refuses protected trees); never fatal
    t = _phase("pruning intermediates")
    try:
        from app.core import reclaim
        reclaim.prune_season(root)
    except Exception:
        pass
    seconds["prune"] = round(time.monotonic() - t, 1)
    seconds["total"] = round(sum(seconds.values()), 1)
    return seconds


def record_finalize(root: Path, seconds: dict) -> None:
    """Fold the finalize timing into run_meta.json."""
    with _META_LOCK:
        m = read_meta(root)
        m["finalize_seconds"] = {k: float(v) for k, v in (seconds or {}).items()
                                 if isinstance(v, (int, float))}
        write_meta(root, m)


#: the season list's headline figures, in the season page's order
#: (relwis.MODELS): the Liu-West filter (pf_filter, the Oracle SIHRS before
#: its step) beside the shipped members, so a season card and its page
#: show the same figures. Display only: scoring is untouched
HEADLINE_MODELS = ("pf", "pf_filter", "analogue")


def _headline_metrics(scores_path: Path) -> tuple:
    """({model: scoring.pooled_metrics} for every HEADLINE_MODELS entry a
    stored scores.json scores, how many as-of weeks it scores); ({}, 0) when
    the file is absent or empty.

    Pooled, through us_national.pooled_frame (US rows never count)."""
    from app.core import us_national as usn
    from app.core.scoring import pooled_metrics
    try:
        df = pd.read_json(scores_path)
    except Exception:
        return {}, 0
    if df.empty or "model" not in df.columns:
        return {}, 0
    df = usn.pooled_frame(df)
    out = {}
    for m in HEADLINE_MODELS:
        pm = pooled_metrics(df[df.model == m])
        if pm["rel"] is not None:
            out[m] = pm
    return out, int(df["asof"].nunique()) if "asof" in df.columns else 0


def narrowed_filter_metrics(df) -> dict | None:
    """scoring.pooled_metrics of the Liu-West filter narrowed as the replay
    narrowed the member beside it (retro_store.NARROWED_MEMBER), from a
    scores frame without US rows; None when the replay has no narrowing, or
    when it does not cover the filter's own cells (weeks narrowed only in
    part), so the two figures always compare."""
    from app.core.scoring import pooled_metrics
    plain, narrowed = (pooled_metrics(df[df.model == m])
                       for m in (FILTER_MEMBER, NARROWED_MEMBER))
    return (narrowed if narrowed["rel"] is not None
            and narrowed["n"] == plain["n"] else None)


def state_metrics(df, models=HEADLINE_MODELS) -> dict:
    """Per-jurisdiction final scores from a scores frame: {location: {model:
    scoring.pooled_metrics}} ("rel", "log_rel", "cov" {"50", "80", "95"},
    "n"), US rows left out (us_national.pooled_frame; the national row is
    us_national.resolve's). A location a model did not score is absent from
    its dict; log_rel and cov are None for a file from before them."""
    from app.core import us_national as usn
    from app.core.scoring import pooled_metrics
    if df is None or "model" not in getattr(df, "columns", ()) \
            or "location" not in df.columns:
        return {}
    df = usn.pooled_frame(df)
    out: dict = {}
    for (loc, m), g in df[df.model.isin(list(models))].groupby(
            ["location", "model"], sort=True):
        pm = pooled_metrics(g)
        if pm["rel"] is not None:
            out.setdefault(str(loc), {})[m] = pm
    return out


def run_summary(root: Path) -> dict:
    """What one run -- live or archived -- amounts to: completed weeks, wall
    time, when it ran, whether it was scored, and its headline figures per
    model, pooled over the jurisdictions (US excluded), PF first:

      headline_rels      {model: relWIS}; `headline_rel` is the first
      headline_log_rels  {model: log-scale relWIS, or None}
      headline_covs      {model: {"50", "80", "95"} coverage fractions, or
                         None}
      headline_ns        {model: scored cells}
      scored_weeks       the as-of weeks with a scored cell

    A scores.json from before the log-scale and coverage columns (a sealed
    root) gives None for those. Every field degrades to None or 0 rather
    than raising."""
    root = Path(root)
    meta = read_meta(root)
    t = timing(meta) if meta else {}
    weeks = _weeks_on_disk(root) if root.is_dir() else 0
    sf = root / "scores.json"
    scored = sf.is_file()
    key = ((sf.stat().st_mtime if scored else None), weeks)
    hit = _SUMMARY_CACHE.get(str(root))
    if hit is not None and hit[0] == key:
        heads, scored_weeks = hit[1]
        _SUMMARY_CACHE.move_to_end(str(root))     # least-recently-used
    else:
        heads, scored_weeks = _headline_metrics(sf) if scored else ({}, 0)
        _SUMMARY_CACHE[str(root)] = (key, (heads, scored_weeks))
        _SUMMARY_CACHE.move_to_end(str(root))
        while len(_SUMMARY_CACHE) > _SUMMARY_CACHE_MAX:
            _SUMMARY_CACHE.popitem(last=False)
    rels = {m: pm["rel"] for m, pm in heads.items()}
    return {"weeks": weeks,
            "elapsed_s": t.get("elapsed_s"),
            "started_utc": t.get("started_utc"),
            "finished_utc": t.get("finished_utc"),
            "status": effective_status(meta) if meta else "",
            "scored": scored, "scored_weeks": scored_weeks,
            # first in HEADLINE_MODELS order that the file covers
            "headline_rel": next(iter(rels.values()), None),
            "headline_rels": rels,
            "headline_log_rels": {m: pm["log_rel"] for m, pm in heads.items()},
            "headline_covs": {m: (dict(pm["cov"]) if pm["cov"] else None)
                              for m, pm in heads.items()},
            "headline_ns": {m: pm["n"] for m, pm in heads.items()}}



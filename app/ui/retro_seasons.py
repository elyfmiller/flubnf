"""The retrospective season registry, its live progress and the ETA, and
what a replay costs before Start.

The retro roots (RETRO_ROOT, this app's own replays, and the read-only
sealed records RETRO_RESEAL and RETRO_SEAL) and the in-memory season claims
(_retro_status, _retro_stop, _retro_claim_at) live here. The registry and
progress functions read them bare, at call time, because tests repoint the
roots. Every other module reads the roots, _known_seasons, _season_root,
_weeks_done, _retro_progress and _archive_entries as retro_seasons.X, so a
patch of the name here reaches them. The replay itself is app/core/retro.py.

Before Start, the Settings form prices the Oracle preset with the engine's
cost model (app/core/estimates.py; static/estimate.js and
retro_progress.js FluBNFRetroCost in the page): _own_cost_ratio (this
computer's recorded replays against the model) and _cost_words. While a
replay runs, _week_in_flight counts the fits of the week in flight, and
_seeded_eta prices the weeks left before any week has been timed.
"""
from __future__ import annotations

import os
import re
import statistics
import time
from pathlib import Path

from app.core import ttlcache
from app.core.runs import APP_STATE
from app.ui.templating import _names_for_root


# === Cached scan: completed retro weeks (the other scans: shared.py) ===
@ttlcache.ttl_cache()
def _weeks_done(root: Path) -> int:
    """Completed weeks in a season tree (stored samples.json count): the
    retro pages' hot scan."""
    from app.core import retro
    root = Path(root)
    try:
        return len(retro.season_sample_files(root))
    except OSError:
        return 0


# === Retrospective core: roots, claims, season status ===
# All in the state folder, which FLUBNF_STATE_DIR moves (app/core/runs.py)
RETRO_ROOT = APP_STATE / "retro"
# The sealed full-grid records, read only: the reseal (production engine,
# the Home/Methods figures) first, then v1.0.0's seal (history).
RETRO_RESEAL = APP_STATE / "retro_reseal"
RETRO_SEAL = APP_STATE / "retro_seal"


def _sealed_roots() -> tuple:
    """((root, label), ...) in preference order, read at call time (tests
    repoint the roots)."""
    return ((RETRO_RESEAL, "the production engine's record (reseal of "
                           "2026-09-07), the figures on Home and Methods"),
            (RETRO_SEAL, "sealed v1.0.0 engine record (retired raw-space "
                         "kernel); the production engine scores 0.723 "
                         "pooled, see Methods"))


def _sealed_label(root: Path) -> str:
    """The label of the sealed record `root` lies in, or an empty string."""
    for base, label in _sealed_roots():
        try:
            if Path(root).resolve().is_relative_to(Path(base).resolve()):
                return label
        except OSError:
            continue
    return ""


def _is_sealed_root(root: Path) -> bool:
    """Whether root lies under a sealed record: read only, never stale and
    never rescored, even when the hub's truth moves on."""
    try:
        parents = Path(root).resolve().parents
        return any(Path(base).resolve() in parents
                   for base, _ in _sealed_roots())
    except OSError:
        return False


#: the `archive` that shows a season's sealed record beside a live replay
SEALED_VIEW = "sealed"


def _season_root(season: str, archive: str = "") -> tuple:
    """(root, is_seal): the app's own replay whenever it has a completed
    week, else the sealed record with the most (ties: reseal, seal). With
    an archive id, exactly that archived tree; with SEALED_VIEW, the
    sealed record."""
    if archive and archive != SEALED_VIEW:
        from app.core import retro
        return retro.archive_dir(RETRO_ROOT, season, archive), False
    if archive:
        best, is_seal, n = RETRO_SEAL / season, True, 0
    else:
        best, is_seal, n = _live_root(season), False, 0
        if _weeks_done(best):
            return best, is_seal
    for base, _label in _sealed_roots():
        m = _weeks_done(base / season)
        if m > n:
            best, is_seal, n = base / season, True, m
    return best, is_seal
_retro_status: dict = {}
_retro_stop: set = set()
_retro_claim_at: dict = {}   # season -> when its in-memory claim was made
#: seconds a claim may stand before its worker's run record says so
_CLAIM_GRACE_S = 120

#: statuses that mean a season worker is alive and holding the engine
_RETRO_ACTIVE = ("running", "stopping", "paused")


def _valid_season(season: str) -> bool:
    """YYYY-YY only (season names become directory names)."""
    return bool(re.fullmatch(r"\d{4}-\d{2}", season or ""))


def _valid_archive(stamp: str) -> bool:
    """Archive stamp format only (it becomes a directory name)."""
    from app.core import retro
    return retro.valid_stamp(stamp or "")


def _valid_view(archive: str) -> bool:
    """An `archive` a page may show: an archived run's id or the sealed
    record (never one to delete, which takes _valid_archive)."""
    return archive == SEALED_VIEW or _valid_archive(archive)


def _live_root(season: str) -> Path:
    """Where this app's season worker runs (control flags, run record): the
    only tree a Run can resume, archive or discard. Sealed trees are never
    written."""
    return RETRO_ROOT / season


def _card_root(season: str, status: str) -> tuple:
    """(root, is_seal) the season's card describes: the live tree while its
    replay is active or has weeks (its progress, its time, its Resume),
    else _season_root's (a sealed record)."""
    live = _live_root(season)
    if status in _RETRO_ACTIVE:
        return live, False
    return _season_root(season)


@ttlcache.ttl_cache()
def _seasons_on_disk(retro_root: Path) -> tuple:
    """Seasons under a retro root carrying a run record (cached per root)."""
    from app.core import retro
    names = set()
    try:
        for p in Path(retro_root).iterdir():
            if (_valid_season(p.name) and p.is_dir()
                    and retro.meta_path(p).is_file()):
                names.add(p.name)
    except OSError:
        pass                          # no retro root yet
    return tuple(sorted(names))


def _known_seasons() -> list:
    """In-memory claims (read live, never cached) plus every season with a
    run record on disk (records outlive claims across restarts)."""
    return sorted(set(_retro_status) | set(_seasons_on_disk(RETRO_ROOT)))


@ttlcache.ttl_cache()
def _scan_archive_entries(retro_root: Path, season: str) -> list:
    from app.core import replay_bundle, retro
    out = []
    for p in retro.list_archive_dirs(retro_root, season):
        stamp = retro.archive_stamp_of(p.name, season)
        s = retro.run_summary(p)
        size = retro.dir_size(p)
        out.append({"id": stamp, "when": retro.stamp_human(stamp),
                    # a replay imported from another machine wears that
                    # label ("imported from <host> on <date>") in place of
                    # the archived-run one
                    "imported": replay_bundle.imported_label(p),
                    "weeks": s["weeks"], "elapsed_s": s["elapsed_s"],
                    "rel": s["headline_rel"], "rels": s.get("headline_rels"),
                    # each archive is its own tree, named for what it holds
                    "names": _names_for_root(p),
                    "scored": s["scored"],
                    "size": size, "size_h": retro.human_bytes(size)})
    return out


def _archive_entries(season: str) -> list:
    """Archived runs of one season, newest first, as the retro index lists
    them (cached per root + season: sizing every tree is the index's most
    expensive scan)."""
    return _scan_archive_entries(RETRO_ROOT, season)


def _tree_settings(root: Path, meta: dict) -> list:
    """One season tree's settings list (retro.settings_summary), its
    preset naming the filter's member as the tree holds it: the filter
    alone without the Oracle step. A replay that has stored no week and
    recorded no step yet keeps the preset's words."""
    from app.core import retro, site_build
    said = ((meta or {}).get("settings") or {}).get("oracle")
    plain = ((said or _weeks_done(root))
             and not site_build.tree_carries_oracle(root))
    return retro.settings_summary(
        meta, site_build.PF_LABEL_FILTER if plain else "")


def _archive_progress(root: Path, season: str) -> dict:
    """An archived run's timing block, shaped like _retro_progress; never
    active."""
    from app.core import retro
    meta = retro.read_meta(root)
    t = retro.timing(meta) if meta else {}
    done = _weeks_done(root)
    return {"season": season, "status": "archived", "done": done,
            # the archive's own settings, not the live season's
            "settings": _tree_settings(root, meta),
            "total": int(t.get("total_weeks") or done),
            # frozen: the season's week list growing later adds nothing here
            "added": [], "added_n": 0, "sealed": False,
            "elapsed_s": t.get("elapsed_s"),
            "weeks_measured": t.get("weeks_measured") or 0,
            "mean_s": t.get("mean_s"), "eta_s": None,
            "eta_lo_s": None, "eta_hi_s": None, "eta_basis": None,
            "week_asof": None, "week_fits_done": None,
            "week_fits_total": None,
            "slowest_week": t.get("slowest_week"),
            "slowest_s": t.get("slowest_s"),
            "started_utc": t.get("started_utc"),
            "finished_utc": t.get("finished_utc"),
            "active": False}


def _season_meta(season: str) -> dict:
    """The season's run record: the live retro root first, then whichever
    root the season page shows (a sealed full-grid run keeps its own)."""
    from app.core import retro
    m = retro.read_meta(_live_root(season))
    if m:
        return m
    root, _is_seal = _season_root(season)
    return retro.read_meta(root)


def _claimed_lately(season: str) -> bool:
    """Whether the season was claimed too recently for its worker to have
    opened its record (a clock set back since then makes a claim old)."""
    claimed_at = _retro_claim_at.get(season)
    return (claimed_at is not None
            and abs(time.time() - claimed_at) <= _CLAIM_GRACE_S)


def _beat(meta: dict) -> float:
    """A run record's last heartbeat; 0 when it has none that reads."""
    try:
        return float((meta or {}).get("heartbeat_utc") or 0)
    except (TypeError, ValueError):
        return 0.0


def _season_status(season: str) -> str:
    """One status per season: running, paused, stopping, stopped, done,
    interrupted, error: …, or "". Across restarts the record's heartbeat
    decides, not the in-memory claim; a record that shows a live worker
    outranks how this console last saw the season end."""
    from app.core import retro
    mem = _retro_status.get(season, "")
    meta = _season_meta(season)
    disk = retro.effective_status(meta) if meta else ""
    if mem not in _RETRO_ACTIVE:
        _retro_claim_at.pop(season, None)   # stamp never outlives its claim
    if mem in _RETRO_ACTIVE:
        claimed_at = _retro_claim_at.get(season)
        if disk == "interrupted" and not (
                _claimed_lately(season) and _beat(meta) < claimed_at):
            # the worker died without releasing the in-memory claim (a
            # record older than a fresh claim is the last worker's: this
            # one has not opened its own yet)
            _retro_status[season] = "interrupted"
            return "interrupted"
        finished = float((meta or {}).get("finished_utc") or 0)
        if (disk and (disk in ("stopped", "done") or disk.startswith("error"))
                and claimed_at and finished >= claimed_at):
            # the claimed worker finished after the claim was made: the claim
            # is dead (else "stopping" wedges Run). A fresh claim over an
            # older record still reads as live.
            _retro_status[season] = disk
            _retro_stop.discard(season)
            _retro_claim_at.pop(season, None)
            return disk
        if not meta and claimed_at and not _claimed_lately(season):
            # no record two minutes after the claim: the worker never started
            _retro_status[season] = ""
            _retro_stop.discard(season)
            _retro_claim_at.pop(season, None)
            return ""
        if mem == "stopping":
            return "stopping"
        # the record refines running into paused as the worker holds
        return disk if disk in ("running", "paused") else mem
    return disk if disk in _RETRO_ACTIVE else (mem or disk)


def _worker_live(season: str) -> bool:
    """Whether a worker holds the season: its run record says so (a fresh
    heartbeat of a process still running), or the season was claimed too
    recently for the worker to have opened its record."""
    from app.core import retro
    if retro.effective_status(
            retro.read_meta(_live_root(season))) in _RETRO_ACTIVE:
        return True
    return _claimed_lately(season)


# === Retrospective: remaining-time estimate for a live replay ===
# Each week refits from the season start, so a week costs more the more data
# it covers: a near-straight line through the season (the recorded full-grid
# seasons climb 200 s -> 607 s over 32 weeks, a few percent off the line).
# The estimate fits that line to this run's own weeks and prices every week
# still to run on it. Until enough weeks are in, it leans on the recorded
# ramp scaled to this run. Time already spent in the week in flight is
# credited. Reported as a range with its basis.

#: measured weeks by which this run's own line has replaced the prior
_LINE_FULL_WEEKS = 8


def _ramp(p: float) -> float:
    """The prior's relative week cost at season position p (0..1): a linear
    0.55x -> 1.40x ramp, the smallest worst-season error among linear ramps
    replayed against the recorded full-grid seasons."""
    return 0.55 + 0.85 * min(1.0, max(0.0, p))


def _line_fit(measured) -> tuple:
    """Least-squares seconds = a + b * position over the measured weeks, the
    slope held at zero or above (more data never makes a week cheaper).
    Returns (a, b, residual_sd, mean_position, sxx)."""
    n = len(measured)
    xs = [p for p, _ in measured]
    ys = [s for _, s in measured]
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    b = (max(0.0, sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx)
         if sxx > 0 else 0.0)
    a = my - b * mx
    sd = ((sum((y - a - b * x) ** 2 for x, y in zip(xs, ys)) / (n - 2)) ** 0.5
          if n > 2 else 0.0)
    return a, b, sd, mx, sxx


def _eta_estimate(measured, remaining, spent_s=0.0, overhead_s=0.0):
    """The remaining-time estimate itself; pure, so tests can replay
    recorded seasons week by week.

    measured    [(position, seconds)] for this run's completed weeks,
                ascending by week; position is the week's fractional place
                in its season, 0..1.
    remaining   [position] for the weeks still to run, the week in flight
                first.
    spent_s     seconds already inside the week in flight.
    overhead_s  per-week seconds this run spends between weeks, measured
                from its own record.

    Returns (lo_s, mid_s, hi_s) or None when nothing is measured. Each
    remaining week is priced on the line through the measured weeks,
    blended with the prior (the recorded ramp at this run's recency-weighted
    level) until _LINE_FULL_WEEKS are measured. The line's band is its
    prediction error for the sum of the remaining weeks (two standard
    errors, never under 8%); the prior's band is calibrated on the recorded
    seasons (test_retro_eta.py) and never shrunk by week count."""
    if not measured or not remaining:
        return None
    n, m = len(measured), len(remaining)
    # the prior: the recorded ramp, scaled to the recent weeks (half-life 3)
    wts = [0.5 ** ((n - 1 - j) / 3.0) for j in range(n)]
    ratios = [s / _ramp(p) for p, s in measured]
    wsum = sum(wts)
    level = sum(w * r for w, r in zip(wts, ratios)) / wsum
    if level <= 0:
        return None
    rel = (sum(w * (r - level) ** 2 for w, r in zip(wts, ratios))
           / wsum) ** 0.5 / level
    prior = [level * _ramp(q) for q in remaining]
    u_prior = max(rel, 0.25 + 0.20 * m / (n + m))
    # this run's own line, weighted in as its weeks accumulate
    w = min(1.0, (n - 1) / (_LINE_FULL_WEEKS - 1))
    preds, u = prior, u_prior
    if w > 0:
        a, b, sd, mx, sxx = _line_fit(measured)
        line = [a + b * q for q in remaining]
        tot = sum(line)
        tilt = sum(q - mx for q in remaining)
        se = sd * (m + m * m / n + (tilt * tilt / sxx if sxx > 0 else 0.0)) ** 0.5
        u_line = max(0.08, 2.0 * se / tot) if tot > 0 else u_prior
        preds = [w * l + (1.0 - w) * p for l, p in zip(line, prior)]
        u = w * u_line + (1.0 - w) * u_prior
    if n < 3:
        u = max(u, 0.50)          # one or two weeks cannot claim precision
    elif n < 6:
        u = max(u, 0.25)
    u = min(u, 0.95)
    preds = [max(0.0, p) + max(0.0, float(overhead_s)) for p in preds]
    left = max(0.0, sum(preds) - min(max(0.0, float(spent_s)), preds[0]))
    return (left * (1.0 - u), left, left * (1.0 + u))


def _inflight_spent(root: Path, remaining: list, now: float) -> float:
    """Seconds already inside the in-flight week (the most recently started
    remaining week directory); zero between weeks."""
    weeks = Path(root) / "weeks"
    best = None
    for asof in remaining:
        wd = weeks / asof
        if not wd.is_dir():
            continue
        try:
            t0 = min((f.stat().st_mtime for f in wd.iterdir()), default=None)
        except OSError:
            continue
        if t0 is not None and (best is None or t0 > best):
            best = t0
    return max(0.0, now - best) if best is not None else 0.0


def _season_eta(meta: dict, season: str, root: Path, t: dict) -> tuple | None:
    """_eta_estimate for a live season: positions from the vintage calendar
    (index fallback), in-flight seconds, measured between-week overhead. Returns (lo_s, mid_s, hi_s, basis) or None."""
    from app.core import retro
    ws = {k: float(v) for k, v in ((meta or {}).get("week_seconds") or {}).items()
          if isinstance(v, (int, float)) and float(v) > 0}
    if not ws:
        return None
    completed = {p.parent.name for p in retro.season_sample_files(root)}
    done = len(completed)
    vintages = list(retro.season_vintages(season))
    if vintages and completed <= set(vintages) and len(vintages) > done:
        posmap = {v: (i / (len(vintages) - 1) if len(vintages) > 1 else 0.0)
                  for i, v in enumerate(vintages)}
        measured = [(posmap.get(k, 1.0), ws[k]) for k in sorted(ws)]
        remaining_names = [v for v in vintages if v not in completed]
        remaining = [posmap[v] for v in remaining_names]
    else:
        # no calendar: place weeks by index; no in-flight credit
        total = max(int(t.get("total_weeks") or 0), done + 1)
        denom = max(total - 1, 1)
        keys = sorted(ws)
        measured = [(j / denom, ws[k]) for j, k in enumerate(keys)]
        remaining_names = []
        remaining = [(done + i) / denom for i in range(total - done)]
    if not remaining:
        return None
    now = time.time()
    spent = (_inflight_spent(root, remaining_names, now)
             if remaining_names else 0.0)
    elapsed = float(t.get("elapsed_s") or 0.0)
    overhead = min(120.0, max(0.0, elapsed - sum(ws.values()) - spent)
                   / max(1, len(ws)))
    est = _eta_estimate(measured, remaining, spent_s=spent, overhead_s=overhead)
    if est is None:
        return None
    n = len(ws)
    if n >= _LINE_FULL_WEEKS:
        basis = ("estimate from this run's %d completed weeks, priced on "
                 "their week-by-week climb" % n)
    else:
        basis = ("estimate from %d completed week%s and the recorded season "
                 "ramp, until this run's own climb takes over at %d weeks"
                 % (n, "" if n == 1 else "s", _LINE_FULL_WEEKS))
    return est[0], est[1], est[2], basis


# === Retrospective: the week in flight, a first estimate, the cost ===
# All from the engine's cost model (app/core/estimates.py), the figure the
# Forecast and Sandbox forms use: a fit costs pf.cell_seconds, a week
# ceil(fits / width) waves of one fit each. The model times the fits alone
# (prepare, the Oracle step and the Groundhog are left out), so the span
# runs from it to this computer's own pace.

#: a week folder's name (its as-of date)
_ASOF_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
#: cells.json path -> (mtime_ns, size, cells): a week's fit count, read
#: once per version of the file (a full grid's is about 56 KB)
_CELLS_N: dict = {}
_CELLS_N_MAX = 16


def _oracle_settings(meta) -> dict:
    """The run record's settings when the replay runs the Oracle preset
    (the Liu-West filter's fits beside the Groundhog), else {}."""
    from app.core.retro_settings import pf_ran
    s = (meta or {}).get("settings")
    if not isinstance(s, dict) or not s or not pf_ran(s.get("engine")):
        return {}
    return s


def _fits_of(s: dict) -> tuple:
    """(fits a week, particles, width) a run record's settings ask for:
    locations x Independent Runs; (0, 0, 0) when unreadable."""
    try:
        return (len(s.get("locations") or ()) * int(s.get("replicates") or 0),
                int(s.get("particles") or 0), int(s.get("width") or 0))
    except (TypeError, ValueError):
        return 0, 0, 0


def _fit_start(s: dict, season: str) -> str:
    """The date a replay's weeks are fitted from, by its record's
    settings: its own Season start (run.season_start) when it has one,
    else the season's (retro.run_week's rule)."""
    from app.core import retro
    knobs = s.get("knobs")
    own = knobs.get("run.season_start") if isinstance(knobs, dict) else None
    return str(own or retro.season_bounds(season)[0])


def _cells_total(cj: Path) -> int:
    """How many fits a prepared week holds (its cells.json's length),
    cached per version of the file; 0 while the week is being prepared
    (no file yet, or one half written)."""
    import json
    try:
        st = os.stat(cj)
    except OSError:
        return 0
    key = str(cj)
    hit = _CELLS_N.get(key)
    if hit and hit[0] == st.st_mtime_ns and hit[1] == st.st_size:
        return hit[2]
    try:
        cells = json.loads(Path(cj).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    n = len(cells) if isinstance(cells, list) else 0
    if len(_CELLS_N) >= _CELLS_N_MAX:
        _CELLS_N.clear()
    _CELLS_N[key] = (st.st_mtime_ns, st.st_size, n)
    return n


def _week_in_flight(root: Path) -> tuple | None:
    """(as-of, fits attempted, fits in the week) of the week a live Oracle
    replay is fitting: of the week folders not stored yet
    (retro.week_done), the one touched last (its fit markers, or its own
    entries while it is prepared), if touched since the newest stored week.
    A week that failed keeps its folder unstored, so it counts only once
    the replay is back on it. Fits attempted are the cell markers, failed
    fits included (retro.cells_done); both counts are 0 until the week's
    cells.json is written. None between weeks."""
    from app.core import retro
    root = Path(root)
    try:
        entries = [p for p in (root / "weeks").iterdir()
                   if _ASOF_RE.fullmatch(p.name)]
    except OSError:
        return None
    since, best = 0.0, None
    for wd in entries:
        try:
            if retro.week_done(root, wd.name):
                sf = retro.samples_file(wd)
                if sf is not None:
                    since = max(since, sf.stat().st_mtime)
                continue
            if not wd.is_dir():
                continue
            touched = wd.stat().st_mtime
            marks = wd / retro.CELL_DONE_DIRNAME
            if marks.is_dir():
                touched = max(touched, marks.stat().st_mtime)
        except OSError:
            continue
        if best is None or touched > best[0]:
            best = (touched, wd)
    if best is None or best[0] < since:
        return None
    wd = best[1]
    total = _cells_total(wd / "cells.json")
    fits = min(len(retro.cells_done(wd)), total) if total else 0
    return wd.name, fits, total


#: seconds a run record's wall span may exceed its active time and still
#: read as one stretch of running (_one_stretch). Both are written at every
#: fold of the clock, so one stretch matches to the millisecond. A stop
#: (or pause) and a start again from the page take longer than this; one
#: within it (a scripted stop and resume) still reads as one stretch: the
#: record keeps no mark of a resume, and adding one would change what
#: every run record holds (review 3 of #93, re-check R8)
_ONE_STRETCH_SLACK_S = 1.0


def _one_stretch(meta: dict) -> bool:
    """Whether a run record shows one stretch of running: from started_utc
    to heartbeat_utc (written with elapsed_s at every fold of the clock,
    and at the finish; finished_utc in a record without it) no longer than
    its elapsed_s. A replay stopped and resumed, paused, interrupted and
    resumed, or resumed for weeks the season gained spent time off the
    clock, and its record keeps only the settings of its last start: its
    weeks may have run at another width than the record says (a resume may
    change the width). A worker that died and was closed later
    (runner._close) stopped its clock at its last heartbeat: one stretch.
    A record without these times shows no break.

    The window: the record holds no mark of a stop, a pause or a resume
    (retro._start_record keeps started_utc and elapsed_s, and each start
    writes the same fields as the first), only these times, so a break of
    _ONE_STRETCH_SLACK_S or less reads as one stretch. Only a scripted
    stop and resume is that quick; its weeks may then be priced at the
    last start's width (app/tests/test_retro_one_stretch_window.py)."""
    try:
        start = float(meta["started_utc"])
        end = float(meta.get("heartbeat_utc") or meta["finished_utc"])
        active = float(meta["elapsed_s"])
    except (KeyError, TypeError, ValueError):
        return True
    return end - start <= active + _ONE_STRETCH_SLACK_S


@ttlcache.ttl_cache()
def _scan_cost_ratio(retro_root: Path) -> tuple:
    """(ratio, weeks): the median of this computer's timed Oracle replay
    weeks over the cost model's figure for each (at the week's recorded
    Season start, locations, Independent Runs, particles and width, on
    the engine that fitted it), from the run records of the live and
    archived trees under retro_root; imported replays ran elsewhere and are left out. So is a
    tree whose record shows more than one stretch of running
    (_one_stretch): the record keeps one width, its last start's, so a
    week run before a resume at another width would be priced at the
    wrong width and skew the ratio. (None, 0) with none timed."""
    from app.core import estimates, retro
    from app.core.engine_build import engine_of
    from app.core.replay_bundle import imported_label
    ratios = []
    try:
        trees = sorted(Path(retro_root).iterdir())
    except OSError:
        return None, 0
    for root in trees:
        season = root.name.split(retro.ARCHIVE_SEP, 1)[0]
        if not _valid_season(season) or not root.is_dir():
            continue
        if root.name != season and imported_label(root):
            continue
        meta = retro.read_meta(root)
        s = _oracle_settings(meta)
        fits, particles, width = _fits_of(s)
        if fits <= 0 or width <= 0 or not _one_stretch(meta):
            continue
        start = _fit_start(s, season)
        builds = meta.get("week_engine_builds")
        builds = builds if isinstance(builds, dict) else {}
        ws = meta.get("week_seconds")
        for asof, sec in (ws.items() if isinstance(ws, dict) else ()):
            try:
                sec = float(sec)
                n = estimates.n_obs_for(asof, start)
            except (TypeError, ValueError):
                continue
            model = estimates.run_seconds(
                [n], fits, particles, width,
                engine_of(builds.get(asof) or s.get("engine_build")))
            if sec > 0 and model > 0:
                ratios.append(sec / model)
    if not ratios:
        return None, 0
    return round(statistics.median(ratios), 3), len(ratios)


def _own_cost_ratio() -> tuple:
    """(ratio, weeks) of this computer's own replays (_scan_cost_ratio over
    RETRO_ROOT, read at call time): the pace a cost "here" rests on."""
    return _scan_cost_ratio(RETRO_ROOT)


def _seeded_eta(meta: dict, season: str, root: Path,
                week: tuple | None) -> tuple | None:
    """A first estimate for a running Oracle replay before any week has
    been timed: the cost model over the weeks not stored yet, at the
    recorded locations, Independent Runs, particles and width, less the
    fits already attempted in the week in flight (`week`,
    _week_in_flight's). Spread as estimates.span spreads it: this
    computer's recorded ratio at both ends, else ETA_FIRST_SPAN times the
    model, centred on the ratio or runner.K_FIRST (measured on a replay).
    (lo_s, mid_s, hi_s, basis) or None."""
    from app.core import estimates, retro
    from app.core.runner import K_FIRST
    s = _oracle_settings(meta)
    fits, particles, width = _fits_of(s)
    if fits <= 0 or width <= 0:
        return None
    weeks = s.get("weeks")
    if not isinstance(weeks, list):
        weeks = retro.season_vintages(season)
    start = _fit_start(s, season)
    secs = 0.0
    for w in weeks:
        if retro.week_done(root, w):
            continue
        f = fits
        if week and week[0] == w and week[2]:
            f = max(0, week[2] - week[1])
        try:
            n = estimates.n_obs_for(w, start)
        except ValueError:
            return None
        secs += estimates.run_seconds([n], f, particles, width)
    if secs <= 0:
        return None
    ratio, _n = _own_cost_ratio()
    lo, hi = estimates.span(secs, ratio)
    basis = ("first estimate from the engine's cost model"
             + (" and this computer's earlier replays" if ratio else ""))
    return lo, secs * (ratio or K_FIRST), hi, basis


def _cost_words(weeks, start: str, fits: int, particles: int, width: int,
                ratio: float | None = None, left: int = 0) -> str:
    """The Oracle preset's cost before Start, as the Settings form's option
    says it after "Oracle SIHRS + Groundhog": estimates.human of the span
    over `weeks` (as-of dates of a season starting `start`) at `fits` a
    week (locations x Independent Runs), `particles` and `width`; " here"
    when the span rests on this computer's recorded `ratio`; ", N weeks
    left" when only the `left` weeks a resume runs are priced. "" for no
    figure (no weeks, no fits, or a figure too large to work out: a posted
    form can carry any number, which the page remembers and prices on
    every visit). retro_progress.js FluBNFRetroCost.words is this rule in
    the page."""
    from app.core import estimates
    if not weeks or fits <= 0:
        return ""
    try:
        ns = [estimates.n_obs_for(w, start) for w in weeks]
        lo, hi = estimates.span(
            estimates.run_seconds(ns, fits, particles, width), ratio)
        words = estimates.human(lo, hi)
    except (ArithmeticError, ValueError):
        return ""
    if not words:
        return ""
    if ratio:
        words += " here"
    if left:
        words += f", {left} week{'' if left == 1 else 's'} left"
    return words


def _retro_progress(season: str) -> dict:
    """Live progress and timing for one season, as the retro pages poll it.
    The ETA range (_season_eta, else _seeded_eta before a week is timed)
    is null unless running and computable. week_asof, week_fits_done and
    week_fits_total (_week_in_flight) describe the week an active Oracle
    replay is fitting; null otherwise."""
    from app.core import retro
    status = _season_status(season)
    root, _is_seal = _card_root(season, status)
    # the record of the tree the figures come from, never another's
    meta = retro.read_meta(root)
    t = retro.timing(meta) if meta else {}
    done = _weeks_done(root)
    vints = retro.season_vintages(season)
    # the season's week list can grow after a replay finished (the hub
    # archive or the shipped snapshots gained a week): the total follows
    # the list, and `added` names the weeks a Resume would run
    total = max(int(t.get("total_weeks") or 0), len(vints))
    added = ([v for v in vints if not retro.week_done(root, v)]
             if status == "done" and done else [])
    mean_s = t.get("mean_s")
    # the Oracle preset's week in flight: its fits (a Groundhog-only week
    # has none)
    week = (_week_in_flight(root)
            if status in _RETRO_ACTIVE and _oracle_settings(meta) else None)
    eta_lo = eta_s = eta_hi = eta_basis = None
    if status == "running" and total and done < total:
        est = (_season_eta(meta, season, root, t)
               or _seeded_eta(meta, season, root, week))
        if est:
            eta_lo, eta_s, eta_hi, eta_basis = est
    return {"season": season, "status": status, "done": done,
            "total": int(total or 0),
            "added": added, "added_n": len(added), "sealed": _is_seal,
            "settings": _tree_settings(root, meta),
            "elapsed_s": t.get("elapsed_s"),
            "weeks_measured": t.get("weeks_measured") or 0,
            "mean_s": mean_s, "eta_s": eta_s,
            "eta_lo_s": eta_lo, "eta_hi_s": eta_hi, "eta_basis": eta_basis,
            "week_asof": week[0] if week else None,
            "week_fits_done": week[1] if week else None,
            "week_fits_total": week[2] if week else None,
            "slowest_week": t.get("slowest_week"),
            "slowest_s": t.get("slowest_s"),
            "started_utc": t.get("started_utc"),
            "finished_utc": t.get("finished_utc"),
            "active": status in _RETRO_ACTIVE}

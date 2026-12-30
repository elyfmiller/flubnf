"""PRODUCTION: vintage registry and hub freshness (server Data tab, retro,
scoring, engines).

Vintage registry and data-freshness checks.

Constitutional rules enforced here (the lab archive's docs/APP_DESIGN.md):
  rule 5   a nonexistent vintage fails LOUDLY with nearby alternatives
  rule 9   runs read data as it stood on the as-of date: the dated vintage,
           or for a real-time run the live target file when its newest
           week IS the as-of (observed_source)
  rule 10  missing weeks are MISSING (dropped as rows, calendar offsets kept)
           -- implemented downstream in flubnf.sihrs_fit.resolve_state; this
           module's job is to hand it the RIGHT vintage.
"""
from __future__ import annotations

import atexit
import hashlib
import os
import re
import shlex
import shutil
import signal
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import pandas as pd

from flubnf import vintages as shipped_vintages
from flubnf.settings import ARCHIVE, HUB, HUB_DIRS, LOCATIONS  # noqa: F401

#: the committed snapshots for the as-of weeks the hub archive skipped
#: (flubnf/vintages.py); a module-level name so tests can point it at an
#: empty folder, the way they repoint ARCHIVE
SHIPPED = shipped_vintages.VINTAGES_DIR

#: the locations table that ships with FluBNF (settings.load_locations'
#: fallback)
PACKAGED_LOCATIONS = (Path(shipped_vintages.__file__).resolve().parent
                      / "data" / "locations.csv")


def truth_mtime() -> float:
    """mtime of the hub's current target file, the settled truth every
    retrospective score, playback payload and season report is computed
    against; 0 when absent. Folded into those caches' keys so newer truth
    invalidates them."""
    p = HUB / "target-data" / "target-hospital-admissions.csv"
    try:
        return p.stat().st_mtime if p.is_file() else 0.0
    except OSError:
        return 0.0


def archive_vintages() -> list:
    """The hub archive's truth vintages alone, sorted ascending."""
    return sorted(p.name.split("_")[-1].removesuffix(".csv")
                  for p in ARCHIVE.glob("target-hospital-admissions_*.csv"))


def shipped_weeks() -> list:
    """The as-of weeks the shipped snapshot folder (SHIPPED) can serve."""
    return shipped_vintages.weeks(SHIPPED)


def vintages() -> list:
    """Every truth vintage a run can read, sorted ascending: the hub archive
    and the shipped snapshots (flubnf/vintages.py), one entry per week."""
    return sorted(set(archive_vintages()) | set(shipped_weeks()))


def hub_state(data: bool = True) -> str:
    """What stops a run reading the hub, in one word; "" when the clone's
    data directories are there (data=False: when anything is there at the
    hub path at all). "absent": nothing there. With data: "file", a file
    in the folder's place; and for a folder without auxiliary-data (the
    test flubnf.settings.check applies), "empty", "sparse" (a .git there:
    a sparse checkout left without it) or "folder" (a folder that is no
    git clone)."""
    if not HUB.exists():
        return "absent"
    if not data:
        return ""
    if not HUB.is_dir():
        return "file"
    if (HUB / "auxiliary-data").is_dir():
        return ""
    try:
        empty = not any(HUB.iterdir())
    except OSError:
        empty = False
    if empty:
        return "empty"
    return "sparse" if (HUB / ".git").exists() else "folder"


def hub_missing(data: bool = True) -> str:
    """Why no hub data can be read, in plain words; "" when the clone's
    data directories are there (data=False: when anything is there at the
    hub path at all). One sentence for each of hub_state's words. Where
    setup cannot fetch the data into what is there (a file, a folder that
    is no clone), the words say to move it first; setup itself is the
    caller's to name."""
    state = hub_state(data)
    return {
        "absent": f"there is no hub folder at {HUB}",
        "file": f"the hub path {HUB} is a file, not a folder; move or "
                "rename it first",
        "empty": f"the hub folder {HUB} is empty",
        "sparse": f"the hub folder {HUB} has no auxiliary-data folder (a "
                  "sparse checkout without it)",
        "folder": f"the hub folder {HUB} has no auxiliary-data folder and "
                  "is not a git clone; move or rename it first",
    }.get(state, "")


def example_weeks() -> list:
    """The past weeks a run can use with no hub folder at all: the shipped
    snapshots, ascending. Empty with anything at the hub path: a clone
    that lacks its data is to be mended, not worked around."""
    return shipped_weeks() if hub_state() == "absent" else []


def locations_file() -> Path:
    """The locations table a run copies: the hub's, or the packaged one
    for a run of an example week (the same codes and populations). A clone
    without its table is not covered: each reader says so."""
    if not LOCATIONS.is_file() and hub_state() == "absent":
        return PACKAGED_LOCATIONS
    return LOCATIONS


def vintage_path(date: str) -> Path:
    """The file holding the truth as of `date`: the shipped snapshot of a
    week that has one (sha256 verified against its manifest), else the hub
    archive's vintage, else a LOUD error naming both folders and nearby
    weeks (never a silent skip). The snapshot first: it is what the hub
    published that week, and an archive file added later may hold values
    revised since (archive_twin compares the two)."""
    if str(date) in shipped_weeks():
        return shipped_vintages.shipped_path(date, SHIPPED)
    p = ARCHIVE / f"target-hospital-admissions_{date}.csv"
    if p.is_file():
        return p
    vs = vintages()
    near = [v for v in vs
            if abs((pd.Timestamp(v) - pd.Timestamp(date)).days) <= 45]
    raise FileNotFoundError(
        f"No vintage for {date} in the hub archive {ARCHIVE} or the shipped "
        f"snapshots {SHIPPED}. Nearby: {near or vs[-3:]}")


def vintage_source(date: str) -> dict:
    """Where a week's truth comes from, for provenance: {"kind": "archive"
    | "shipped" | "none", "path", "label", "commit"}. label reads 'hub
    archive' or 'hub snapshot, commit 1c8e1141 (2024-11-27)'. In
    vintage_path's order."""
    e = shipped_vintages.entry(date, SHIPPED)
    if e is not None and str(date) in shipped_weeks():
        return {"kind": "shipped", "path": str(SHIPPED / e["file"]),
                "label": shipped_vintages.provenance(date, SHIPPED),
                "commit": str(e.get("hub_commit") or "")}
    p = ARCHIVE / f"target-hospital-admissions_{date}.csv"
    if p.is_file():
        return {"kind": "archive", "path": str(p), "label": "hub archive",
                "commit": ""}
    return {"kind": "none", "path": "", "label": "", "commit": ""}


def archive_twin(date: str) -> dict | None:
    """The hub archive's own file for a week FluBNF ships a snapshot of,
    beside that snapshot: {"values", "differ"}, how many reported (date,
    location) values the two hold between them and how many are not the same
    in both, or are given twice with two values in one. By value: the archive
    writes the same numbers in other bytes. None for a week with only one of
    the two."""
    p = ARCHIVE / f"target-hospital-admissions_{date}.csv"
    if str(date) not in shipped_weeks() or not p.is_file():
        return None
    key, sides, twice = ["date", "location"], [], []
    for f in (shipped_vintages.shipped_path(date, SHIPPED), p):
        s = (load_vintage(date, f).drop_duplicates([*key, "value"])
             .set_index(key)["value"])
        twice += list(s.index[s.index.duplicated()])
        sides.append(s[~s.index.duplicated()])
    both = pd.concat(sides, axis=1)
    same = both.iloc[:, 0] == both.iloc[:, 1]       # one side absent: not
    same &= ~both.index.isin(twice)
    return {"values": int(len(both)), "differ": int((~same).sum())}


def no_data_weeks() -> dict:
    """{as_of: manifest entry} for the weeks with no published data and no
    FluSight round (flubnf/vintages.py)."""
    return shipped_vintages.no_data_weeks(SHIPPED)


#: the hub's live target file, relative to the clone: `git pull` rewrites it
#: every week, the dated archive copy (vintage_path) is added by hand later
LIVE_TARGET = "target-data/target-hospital-admissions.csv"
#: the vintage archive and the locations file, as paths in the hub
_ARCHIVE_DIR = ARCHIVE.relative_to(HUB).as_posix()
_LOCATIONS_FILE = LOCATIONS.relative_to(HUB).as_posix()

_live_cache: dict = {}


def live_path() -> Path:
    """The hub clone's live target file (it may be absent)."""
    return HUB / LIVE_TARGET


def _read_newest(path) -> tuple:
    """(newest week, why not) for one target CSV: the newest `date`
    (YYYY-MM-DD) and "", or None and why the file could not be read; (None,
    "") when it is absent. Cached on (path, mtime, size): a pull that
    rewrites the file is seen at once."""
    p = Path(path)
    try:
        st = p.stat()
    except FileNotFoundError:
        return None, ""
    except OSError as e:
        return None, _short_reason(e)
    key = (str(p), st.st_mtime_ns, st.st_size)
    if key in _live_cache:
        return _live_cache[key]
    why = ""
    try:
        d = pd.read_csv(p, usecols=["date"], dtype=str)["date"].dropna()
        newest = str(d.str[:10].max()) if len(d) else None
        if newest is None:
            why = "it has no dated rows"
    except Exception as e:
        newest, why = None, _short_reason(e)
    _live_cache.clear()                  # one file matters; keep one entry
    _live_cache[key] = (newest, why)
    return newest, why


def _short_reason(e: Exception) -> str:
    """An exception as one short line: its type and the first line of its
    message, at most 160 characters."""
    text = (str(e).strip().splitlines() or [""])[0]
    line = f"{type(e).__name__}: {text}" if text else type(e).__name__
    return line if len(line) <= 160 else line[:157] + "..."


def newest_row_week(path) -> Optional[str]:
    """The newest `date` in one target CSV (YYYY-MM-DD), None when the file
    is absent or cannot be read (read_problem says which)."""
    return _read_newest(path)[0]


def read_problem(path) -> str:
    """Why a target CSV that is there cannot be read ("ParserError: ...",
    "it has no dated rows"); "" when it is absent or reads."""
    return _read_newest(path)[1]


def live_newest_week() -> Optional[str]:
    """The newest week the live target file holds (None without one)."""
    return newest_row_week(live_path())


def live_read_problem() -> str:
    """Why the live target file is there but cannot be read, "" when it is
    absent or reads: an absent file is no data yet, an unreadable one is a
    fault to say (the Data tab and Update data's notice warn of it)."""
    return read_problem(live_path())


def newest_week() -> Optional[str]:
    """The newest week any hub data holds: the live target file's newest
    week or the newest archived vintage, whichever is later. This is the
    week a real-time run forecasts from."""
    vs = vintages()
    cands = [w for w in (live_newest_week(), vs[-1] if vs else None) if w]
    return max(cands) if cands else None


def newest_path() -> Path:
    """The file holding the newest data (for display: the data panels):
    the live target file when it is at least as new as the archive, else
    the newest vintage. Raises like vintage_path when there is neither."""
    vs = vintages()
    lw = live_newest_week()
    if lw and (not vs or lw >= vs[-1]):
        return live_path()
    if not vs:
        raise FileNotFoundError("No hub data: Update data on the Data tab.")
    return vintage_path(vs[-1])


def available_weeks() -> list:
    """Every week a run can anchor on, ascending: the archived vintages,
    plus the live file's newest week when the archive does not hold it yet
    (the hub archives by hand, days or weeks late)."""
    vs = vintages()
    lw = live_newest_week()
    return sorted(set(vs) | {lw}) if lw else vs


class DataSourceError(FileNotFoundError):
    """No file can honestly serve an as-of date (a FileNotFoundError, so
    every caller that already catches a missing vintage catches this)."""


def observed_source(asof: str, mode: str = "realtime", *,
                    archive=None) -> tuple:
    """(path, kind) of the observed admissions a run as of `asof` reads;
    kind is "live" or "vintage". The one resolver every hub consumer uses.

    mode "vintage" (retrospective replays, backdated runs): the dated
    archive only. The live file holds today's REVISED values, which would
    leak hindsight into a past as-of.

    mode "realtime": the live target file when its newest week IS the
    as-of (checked against the hub on 2026-09-23: the live file and the
    2026-07-04 vintage hold the same rows and values, so preferring it is
    safe and does not depend on the archive keeping up). When the live file
    is newer than the as-of the run is not real-time and reads the archive;
    when it is older, the as-of has no data yet and the run is refused.

    `archive` is the dated lookup (default vintage_path, read at call time;
    modules pass their own imported name so a test that fakes it still
    reaches here)."""
    lookup = archive if archive is not None else vintage_path
    if mode == "realtime":
        lw = live_newest_week()
        if lw is not None and lw == asof:
            return live_path(), "live"
        try:
            return Path(lookup(asof)), "vintage"
        except FileNotFoundError as e:
            if lw is not None and lw < asof:
                raise DataSourceError(
                    f"No data for {asof} yet: the hub's target data ends at "
                    f"{lw}. Update data on the Data tab, or forecast from "
                    f"{lw}.") from e
            why = live_read_problem() if lw is None else ""
            if why:
                # a file that is there but unreadable is not "no data yet"
                raise DataSourceError(
                    f"No data for {asof}: the hub's target file could not "
                    f"be read ({why}), and the archive has no {asof} "
                    "vintage. Update data on the Data tab.") from e
            raise
    return Path(lookup(asof)), "vintage"


def spec_mode(spec) -> str:
    """"vintage" or "realtime" for a run spec: retrospective replays
    (engine "retro") and backdated runs (extra mode "vintage") read the
    archive only; anything else may read the live file for its own week."""
    if str(getattr(spec, "engine", "") or "") == "retro":
        return "vintage"
    extra = getattr(spec, "extra", None) or {}
    return "vintage" if str(extra.get("mode") or "") == "vintage" else "realtime"


#: what a console run pinned for its whole length (one run at a time holds
#: the engine), so every step of it reads the same bytes even if Update data
#: rewrites the hub meanwhile: (forecast date, mode) -> (its copy of the
#: target file, the kind, its copy of the locations table or None)
_PINNED: dict = {}


def pin_source(spec, path, kind: str, locations=None) -> None:
    _PINNED[(str(spec.forecast_date), spec_mode(spec))] = (
        Path(path), kind, Path(locations) if locations else None)


def unpin_source(spec) -> None:
    _PINNED.pop((str(spec.forecast_date), spec_mode(spec)), None)


def spec_source(spec, asof: Optional[str] = None, *, archive=None) -> tuple:
    """observed_source for a run spec (its forecast date by default); the
    run's pinned copy while one is pinned."""
    if asof is None or str(asof) == str(spec.forecast_date):
        hit = _PINNED.get((str(spec.forecast_date), spec_mode(spec)))
        if hit is not None:
            return hit[:2]
    return observed_source(asof or spec.forecast_date, spec_mode(spec),
                           archive=archive)


def spec_locations(spec, default=LOCATIONS) -> Path:
    """The hub's locations table for a run spec: the run's pinned copy
    while one is pinned, else `default` (a module passes the name it
    imported, as with spec_source's `archive`)."""
    hit = _PINNED.get((str(spec.forecast_date), spec_mode(spec)))
    return hit[2] if hit is not None and hit[2] is not None else default


file_sha256 = shipped_vintages.sha256_of


def copy_whole(path, folder, tries: int = 5) -> Path:
    """A copy of a hub file in `folder`, of one state of it: copied again
    while Update data rewrites the file underneath (the copy's bytes are
    then no longer the file's), holds it, or has it gone for a moment (git
    removes a file before it writes the new one). FileNotFoundError for a
    file that stays absent; RuntimeError for one that never holds still, or
    that is there and cannot be copied: a run never goes on with the hub's
    own file in place of its copy."""
    dst = Path(folder) / Path(path).name
    why = None
    for k in range(tries):
        if k:
            time.sleep(0.3)
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, dst)
            if file_sha256(path) == file_sha256(dst):
                return dst
            why = None
        except OSError as e:
            why = e
    if why is not None and not Path(path).is_file():
        raise FileNotFoundError(f"no file at {path}") from why
    if why is not None:
        raise RuntimeError(f"The hub's {dst.name} could not be copied "
                           f"({why.strerror or type(why).__name__}). Start "
                           "the run again.") from why
    raise RuntimeError(f"The hub's {dst.name} kept changing while it was "
                       "copied. Run again once Update data has finished.")


def source_record(path, kind: str, copy=None) -> dict:
    """What a run records about its data: kind, path, sha256, newest week;
    for a shipped snapshot also the hub commit it was taken from. The
    bytes are read from `copy`, the run's own copy of the file, when given."""
    held = path if copy is None else copy
    rec = {"kind": kind, "path": str(path), "sha256": file_sha256(held),
           "newest_week": newest_row_week(held) or ""}
    commit = shipped_commit(path)
    if commit:
        rec["snapshot_commit"] = commit
    return rec


def git_blob(path) -> str:
    """git's blob id of a file's bytes as they are (what `git hash-object`
    gives a file git stores unchanged), computed here with no git; ''
    when unreadable. `git log --find-object=<id>` names the hub commits
    that held it."""
    try:
        b = Path(path).read_bytes()
    except OSError:
        return ""
    return hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest()


def blob_record(copy, path) -> dict:
    """What a run records of the file it pinned (lane 01's C4): "git_blob",
    the pinned copy's blob id. For a file of the hub clone (`path`), git's
    own id for it (the clone's attributes, line endings among them,
    applied), "matches_head", whether that is the blob HEAD holds at the
    file's path, and "hub_commit", HEAD's commit when it is ("" when not:
    the file on disk is not HEAD's, so no commit names it). Only
    "git_blob" when git cannot answer (none installed, a timeout, a path
    HEAD lacks). Never raises."""
    out = {"git_blob": git_blob(copy)}
    try:
        rel = Path(path).resolve().relative_to(Path(HUB).resolve())
    except (ValueError, OSError):
        return out
    try:
        h = _git(["hash-object", f"--path={rel.as_posix()}", "--",
                  str(copy)], timeout=10)
        r = _git(["rev-parse", "HEAD", f"HEAD:{rel.as_posix()}"],
                 timeout=10)
    except Exception:
        return out
    ids = (r.stdout or "").split()
    blob = (h.stdout or "").strip()
    if h.returncode != 0 or r.returncode != 0 or len(ids) != 2 or not blob:
        return out
    out["git_blob"] = blob
    out["matches_head"] = blob == ids[1]
    out["hub_commit"] = ids[0] if blob == ids[1] else ""
    return out


def shipped_commit(path) -> str:
    """The hub commit a shipped snapshot file was taken from, '' for any
    other file (the archive's, the live file, a dataset's)."""
    try:
        p = Path(path).resolve()
        if p.parent != Path(SHIPPED).resolve():
            return ""
    except OSError:
        return ""
    asof = p.name.removeprefix(shipped_vintages.FILE_PREFIX).removesuffix(".csv")
    e = shipped_vintages.entry(asof, SHIPPED)
    return str(e.get("hub_commit") or "") if e else ""


def source_phrase(rec) -> str:
    """One short phrase for a recorded source: 'live target-data through
    2026-10-03', 'archived vintage 2026-10-03' or 'shipped snapshot
    2024-11-23, hub commit 1c8e1141'; '' when not recorded."""
    if not isinstance(rec, dict) or not rec.get("kind"):
        return ""
    wk = str(rec.get("newest_week") or "")
    if rec["kind"] == "live":
        return f"live target-data through {wk}" if wk else "live target-data"
    commit = str(rec.get("snapshot_commit") or "")
    if commit:
        return (f"shipped snapshot {wk}, hub commit {commit}" if wk
                else f"shipped snapshot, hub commit {commit}")
    return f"archived vintage {wk}" if wk else "archived vintage"


def load_vintage(date: str, path=None):
    """One archived vintage as a frame: location zero-filled, value numeric,
    unreported rows dropped (the missingness policy: dropped, never imputed).
    Raises the same LOUD error as vintage_path for a date never archived.
    `path` reads that file instead (the Data tab's view of the live target
    file, whose newest week the archive does not hold yet)."""
    df = pd.read_csv(path or vintage_path(date), dtype={"location": str})
    df["location"] = df["location"].str.zfill(2)
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    return df[df["value"].notna()]


def vintage_summary(date: str, path=None) -> dict:
    """What one vintage knew, in one glance: reported rows, jurisdictions
    covered, and the week span. Every count comes from the reported rows
    (value present), the rows every downstream consumer actually uses."""
    df = load_vintage(date, path)
    return {"date": date,
            "rows": int(len(df)),
            "locations": int(df["location"].nunique()),
            "newest_week": str(df["date"].max())[:10] if len(df) else "",
            "oldest_week": str(df["date"].min())[:10] if len(df) else ""}


def vintage_location_names(date: str, path=None) -> list:
    """Location names present in one vintage, US first then alphabetical --
    the order every location selector in the application uses."""
    names = sorted(set(load_vintage(date, path)["location_name"].astype(str)))
    return ([n for n in names if n.upper() == "US"]
            + [n for n in names if n.upper() != "US"])


def vintage_series(date: str, location_name: str, path=None) -> dict:
    """The admissions series one vintage holds for one location, oldest
    first: {'dates': [...], 'values': [...]}. Unknown locations return empty
    lists rather than raising; the caller renders the honest empty state."""
    df = load_vintage(date, path)
    g = df[df["location_name"].astype(str) == str(location_name)]
    g = g.sort_values("date")
    return {"dates": [str(d)[:10] for d in g["date"]],
            "values": [float(v) for v in g["value"]]}


#: the hub models every run is compared against; an older sparse clone
#: may lack them (pull_hub adds them to the sparse set)
COMPARATORS = (("baseline", "model-output/FluSight-baseline"),
               ("ensemble", "model-output/FluSight-ensemble"))


def comparators() -> dict:
    """{"baseline": bool, "ensemble": bool}: is each comparator's folder
    in the hub clone?"""
    return {name: (HUB / sub).is_dir() for name, sub in COMPARATORS}


def fresh_after_pull() -> "Freshness":
    """The clone right after a pull that succeeded, as git reads it: "up
    to date with origin" only when the target file on disk is the one
    origin/main holds and HEAD is origin/main's commit; when git says
    otherwise, or cannot say, the detail says which (_not_level). The
    commits behind origin are counted as check_freshness counts them, so
    the card reads a clone that is not level as such, not as one git could
    not read."""
    local = vintages()
    latest = local[-1] if local else None
    live = live_newest_week()
    stale, level = _live_blob_stale(), _head_is_origin()
    if stale is False and level:
        return Freshness(latest, latest, 0, True, "up to date with origin",
                         live, live, False)
    r, err = _step(["rev-list", "--count", "HEAD..origin/main"], 15)
    try:
        behind = int(r.stdout.strip()) if r and r.returncode == 0 else None
    except ValueError:
        behind = None
    detail = (_not_level(stale, level) if behind is not None
              else "could not compare with origin: "
              + (_git_fatal_line(r) if r is not None else err))
    return Freshness(latest, None, behind, False, detail, live, None, stale)


def _not_level(stale, level) -> str:
    """Why a clone is not "up to date with origin", from _live_blob_stale
    (`stale`) and _head_is_origin (`level`), either of which may be None
    (unknown); "" when it is up to date."""
    if stale:
        return "the target file on disk is not origin's: Update data"
    if level is False:
        return "the hub clone's commit is not origin's newest"
    if stale is None:
        return "could not compare the target file on disk with origin's"
    if level is None:
        return "could not compare the hub clone's commit with origin's"
    return ""


@dataclass
class Freshness:
    local_latest: Optional[str]
    remote_latest: Optional[str]
    behind: Optional[int]            # commits behind origin, None if unknown
    is_fresh: bool
    detail: str
    local_live: Optional[str] = None     # the working file's newest week
    remote_live: Optional[str] = None    # origin's target file's newest week
    #: the file on disk is not origin/main's (_live_blob_stale); None when
    #: git could not say, which is never "up to date"
    tree_stale: Optional[bool] = False
    #: after a check that found commits but no new week: the folders
    #: FluBNF reads (HUB_DIRS) whose files those commits change, () for
    #: none; None when not asked or git could not say (_changed_hub_dirs)
    changed: Optional[tuple] = None

    @property
    def offline(self) -> bool:
        """Whether the fetch failed for want of a network (no host, no
        connection, a timeout, TLS), not because git refused the clone
        itself (dubious ownership, not a git repository, a file at the hub
        path), which a working connection does not cure. check_freshness
        keeps the fetch's network line when its stderr has one, whatever
        git's fatal line says (_fetch_reason)."""
        return (self.detail.startswith("fetch failed")
                and bool(_OFFLINE_RE.search(_unquoted(self.detail))))

    def pill(self) -> tuple:
        """(class, words) for the Data tab's hub-clone badge, in the card's
        "Hub clone details" fold: ok "up to date"; warn "N weeks behind",
        "new vintage", "stale files"; neutral "N commits behind" (commits
        that bring no new week ask nothing of the reader); bad
        "offline", or "check failed" for a fetch git refused."""
        if self.detail.startswith("no hub clone"):
            return "bad", "missing"
        if self.detail.startswith("fetch failed"):
            return "bad", "offline" if self.offline else "check failed"
        if self.remote_live and (not self.local_live
                                 or self.remote_live > self.local_live):
            if not self.local_live:
                return "warn", "no data yet"
            days = (pd.Timestamp(self.remote_live)
                    - pd.Timestamp(self.local_live)).days
            n = max(1, days // 7)
            return "warn", f"{n} week{'s' if n != 1 else ''} behind"
        if (self.remote_latest and self.local_latest
                and self.remote_latest > self.local_latest):
            return "warn", "new vintage"
        # a file on disk that is not origin's matters more than a count
        if self.tree_stale:
            return "warn", "stale files"
        if self.behind:
            return "neutral", (f"{self.behind} commit"
                               f"{'s' if self.behind != 1 else ''} behind")
        if self.is_fresh:
            return "ok", "up to date"
        if self.detail.startswith("the hub clone's commit"):
            # none behind, yet not origin's commit: commits of its own
            return "warn", "own commits"
        return "warn", "not checked"


#: a failed fetch's words when the hub could not be reached (git's, curl's
#: or ssh's), matched outside quoted paths; any other failure is git
#: refusing the clone itself (Freshness.offline)
_OFFLINE_RE = re.compile(
    r"could not resolve host|could not resolve proxy|unable to access|"
    r"failed to connect|couldn't connect|connection refused|"
    r"connection reset|timed out|network is unreachable|no route to host|"
    r"host is down|bad file number|connection closed by|"
    r"kex_exchange_identification|rpc failed|transfer closed|"
    r"\bssl\b|\bssl_|gnutls|\btls\b", re.I)

#: git's refusal when another command holds one of its locks; its last line
#: ("remove the file manually to continue") names no file
_LOCKED_RE = re.compile(r"Unable to create '([^']*\.lock)': File exists")


def _git_fatal_line(r) -> str:
    """Why a git command failed, in one line: its fatal line (the last
    line can be a fragment, such as a usage hint), else its last stderr
    line, else the exit code."""
    err = [l.strip() for l in (r.stderr or "").splitlines() if l.strip()]
    return next((l for l in err if l.startswith("fatal:")),
                err[-1] if err else f"git exited {r.returncode}")


def _unquoted(text: str) -> str:
    """`text` without its quoted parts (paths, URLs), whose own words
    (ssl, timed out) say nothing about the network."""
    return re.sub(r"'[^']*'", "", text)


def _fetch_reason(r) -> str:
    """Why a fetch failed, in one line: the line saying the hub could not
    be reached when its stderr has one (ssh's and curl's words come on a
    line before git's fatal one, which then says only "Could not read
    from remote repository" or "expected flush after ref listing"), else
    git's fatal line (_git_fatal_line). Indented lines are git's advice
    (a command to run, with an unquoted path), never its reason."""
    for raw in (r.stderr or "").splitlines():
        if (raw.strip() and not raw[:1].isspace()
                and _OFFLINE_RE.search(_unquoted(raw))):
            return raw.strip()
    return _git_fatal_line(r)


def _read_here(path: str) -> bool:
    """Whether FluBNF reads the hub file `path`: of target-data only the
    live admissions file (LIVE_TARGET), of auxiliary-data only the
    vintage archive and locations.csv, and every comparator forecast. The
    hub's other files in those folders (the ED-visit targets, oracle
    output, HUB_SKIPPED) change on their own and are no news here."""
    if path in HUB_SKIPPED:
        return False
    if path.startswith("target-data/"):
        return path == LIVE_TARGET
    if path.startswith("auxiliary-data/"):
        return (path.startswith(_ARCHIVE_DIR + "/")
                or path == _LOCATIONS_FILE)
    return True


def _changed_hub_dirs() -> Optional[tuple]:
    """The folders FluBNF reads (HUB_DIRS, in that order) holding files
    it reads (_read_here) that differ between the clone's HEAD and
    origin/main; () for none. Trees only, without rename detection, so a
    partial clone fetches no file for it. None when git could not say."""
    try:
        r = _git(["diff", "--name-only", "--no-renames", "HEAD",
                  "origin/main", "--", *HUB_DIRS], timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    files = [p.strip() for p in (r.stdout or "").splitlines()]
    files = [p for p in files if p and _read_here(p)]
    return tuple(d for d in HUB_DIRS
                 if any(p.startswith(d + "/") for p in files))


def _git_last_line(r) -> str:
    """git's verdict in one line: the last non-empty stderr line (a fatal
    error comes after any warnings), else stdout's, else the exit code; a
    held index lock in words, with the file to delete."""
    m = _LOCKED_RE.search(r.stderr or "")
    if m:
        return (f"the hub clone is locked by {m.group(1)}: if no git command "
                "is running on it, delete that file and try again")
    for text in (r.stderr, r.stdout):
        lines = [l.strip() for l in (text or "").splitlines() if l.strip()]
        if lines:
            return lines[-1]
    return f"git exited {r.returncode}"


def _live_blob_stale() -> Optional[bool]:
    """Whether the target file on disk is not the blob origin/main holds:
    True when it differs or is missing from disk, False when it is that
    blob, None when git could not say (no origin/main file, a file git
    cannot hash, a timeout). Local: no file is fetched. Unknown is never
    read as "up to date" (fresh_after_pull, check_freshness)."""
    try:
        want = _git(["rev-parse", f"origin/main:{LIVE_TARGET}"], timeout=15)
        if want.returncode != 0 or not (want.stdout or "").strip():
            return None
        if not (HUB / LIVE_TARGET).is_file():
            return True
        have = _git(["hash-object", "--", LIVE_TARGET], timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    w, h = (want.stdout or "").strip(), (have.stdout or "").strip()
    if have.returncode != 0 or not h:
        return None
    return w != h


def _head_is_origin() -> Optional[bool]:
    """Whether HEAD is origin/main's commit (None when git cannot say)."""
    try:
        r = _git(["rev-parse", "HEAD", "origin/main"], timeout=15)
    except (OSError, subprocess.SubprocessError):
        return None
    ids = (r.stdout or "").split()
    if r.returncode != 0 or len(ids) != 2:
        return None
    return ids[0] == ids[1]


def _step(args, timeout):
    """One read-only step of check_freshness through _git: (result, "")
    when git ran, (None, why) when it could not (no git, a timeout). Each
    step has its own, so one that fails never skips another."""
    try:
        return _git(args, timeout=timeout), ""
    except subprocess.TimeoutExpired as e:
        return None, f"git {args[0]} timed out after {int(e.timeout)} s"
    except (OSError, subprocess.SubprocessError) as e:
        return None, _short_reason(e)


def check_freshness(fetch: bool = True) -> Freshness:
    """The landing page's 'check for new data' button.

    Compares the local hub checkout against its origin: fetches (read-only),
    counts commits behind, reads origin's archive listing and the newest
    week of origin's target file, and checks that the file on disk is the
    one origin holds (refs alone cannot say so: a pull that moved HEAD but
    failed to fast-forward the tree leaves last week's file on disk).
    Never pulls -- updating the checkout is an explicit user action, not a
    side effect of looking.

    Each step runs on its own (_step): "fetch failed" only when the fetch
    did; a count, listing or read of origin's file that fails takes only
    its own answer away; the file check is local and always runs. "up to
    date with origin" needs the file on disk to be origin's and HEAD to be
    origin/main's commit, both read from git (_not_level).
    """
    local = vintages()
    local_latest = local[-1] if local else None
    behind, remote_latest, detail = None, None, ""
    local_live, remote_live = live_newest_week(), None
    changed, unread = None, ""
    # no folder to compare: said as such, not as an offline fetch
    why = hub_missing(data=False)
    if why:
        return Freshness(local_latest, None, None, False,
                         f"no hub clone: {why}", local_live)
    fetched = True
    if fetch:
        f, err = _step(["fetch", "origin"], 60)
        if f is None or f.returncode != 0:
            # a network failure exits nonzero without raising; reading the
            # stale origin/main would then say "up to date". Offline is
            # never fresh.
            detail = f"fetch failed: {_fetch_reason(f) if f else err}"
            fetched = False
    if fetched:
        r, err = _step(["rev-list", "--count", "HEAD..origin/main"], 15)
        try:
            behind = int(r.stdout.strip()) if r and r.returncode == 0 else None
        except ValueError:
            behind = None
        if behind is None:
            # no count to compare by: git's reason, unless origin's files
            # show newer data anyway (below)
            detail = ("could not compare with origin: "
                      + (_git_fatal_line(r) if r is not None else err))
        ls, _err = _step(["ls-tree", "-r", "--name-only", "origin/main",
                          "auxiliary-data/target-data-archive/"], 15)
        if ls is not None and ls.returncode == 0:
            # the weeks a pull can bring: origin's archive plus the
            # shipped snapshots (already local; folded in so the two
            # lists compare like for like with vintages())
            remote = sorted(set(l.split("_")[-1].removesuffix(".csv")
                                for l in (ls.stdout or "").splitlines()
                                if "target-hospital-admissions_" in l)
                            | set(shipped_weeks()))
            remote_latest = remote[-1] if remote else None
        # the live target file moves every week, the archive by hand: its
        # newest week is the data a real-time run gets
        sh, err = _step(["show", f"origin/main:{LIVE_TARGET}"], 30)
        if sh is not None and sh.returncode == 0:
            wk = re.findall(r"^\"?(\d{4}-\d{2}-\d{2})", sh.stdout or "",
                            flags=re.M)
            remote_live = max(wk) if wk else None
        else:
            unread = "could not read the hub's target file"
    # local, so never skipped by a step above that failed
    stale = _live_blob_stale()
    level = _head_is_origin() if fetched else None
    if remote_live and (not local_live or remote_live > local_live):
        detail = (f"new data through {remote_live} upstream (local "
                  f"{local_live or 'none'}): Update data")
    elif remote_latest and local_latest and remote_latest > local_latest:
        detail = (f"new vintage {remote_latest} upstream (local "
                  f"{local_latest}): Update data")
    elif behind:
        # "no new week" only when origin's file was read to say so
        detail = (f"{behind} commit{'s' if behind != 1 else ''} behind "
                  "origin" + (", no new week of data" if remote_live
                              else f"; {unread}" if unread else ""))
        # most commits are other teams' forecasts, which the sparse clone
        # never holds: whether they touch what FluBNF reads
        changed = _changed_hub_dirs()
    elif behind == 0:
        detail = _not_level(stale, level) or "up to date with origin"
    is_fresh = detail == "up to date with origin"
    return Freshness(local_latest, remote_latest, behind, is_fresh, detail,
                     local_live, remote_live, stale, changed)


def _hub_not_own_repo():
    """None when HUB is the top of its own git repository; otherwise why
    not, in plain words."""
    what = f"Not pulled: the hub folder {HUB} "
    try:
        r = subprocess.run(["git", "-C", str(HUB), "rev-parse",
                            "--show-toplevel"],
                           capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        return what + f"could not be checked with git ({type(e).__name__})."
    top = (r.stdout or "").strip()
    if r.returncode != 0 or not top:
        return what + "is not a git clone of the FluSight hub."
    try:
        same = Path(top).resolve() == Path(HUB).resolve()
    except OSError:
        same = False
    if not same:
        return (what + f"is inside another git repository ({top}), not a "
                "clone of its own, so pulling would update that one.")
    return None


#: how long a timed-out git command's processes have to end on SIGTERM
#: (git removes its lock files then) before SIGKILL
KILL_GRACE_S = 5
#: the process groups of the _run commands under way, stopped at exit
_LIVE: set = set()


def _run(cmd, timeout):
    """subprocess.run(cmd, capture_output=True, text=True, timeout=...) in
    a process group of its own (POSIX), so a timeout stops all of it: a
    partial clone's fast-forward fetches its missing files through git's
    own children (fetch, remote-https, index-pack), which killing git alone
    leaves running. SIGTERM to the group first, then SIGKILL after
    KILL_GRACE_S; taskkill /T on Windows. Raises TimeoutExpired as run()
    does, with .killed True when the command had to be killed (so git did
    not remove its own locks). A console that exits mid-command ends the
    group too (its own session no longer hears the terminal's Ctrl-C)."""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, start_new_session=os.name == "posix")
    _LIVE.add(p.pid)
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired as e:
        e.killed = _stop_group(p)
        raise
    finally:
        _LIVE.discard(p.pid)
    return subprocess.CompletedProcess(cmd, p.returncode, out, err)


def _stop_group(p) -> bool:
    """End a timed-out _run command and everything it started, and reap
    it: True when it took SIGKILL (taskkill /F on Windows), False when it
    ended on SIGTERM."""
    killed = True
    if os.name == "posix":
        try:
            os.killpg(p.pid, signal.SIGTERM)
            end = time.monotonic() + KILL_GRACE_S
            while time.monotonic() < end:
                p.poll()                    # a zombie leader keeps the group
                os.killpg(p.pid, 0)         # raises once the group is gone
                time.sleep(0.1)
            os.killpg(p.pid, signal.SIGKILL)
        except OSError:
            killed = False                  # the group is gone
    else:
        try:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)],
                           capture_output=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            pass
    try:
        p.kill()
        p.communicate(timeout=KILL_GRACE_S)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass
    return killed


@atexit.register
def _stop_live() -> None:
    """At exit, SIGTERM to the groups of the _run commands under way."""
    for pid in list(_LIVE):
        try:
            os.killpg(pid, signal.SIGTERM)
        except (OSError, AttributeError):
            pass


#: the locks a git command in the hub clone takes (.git/<name>)
_LOCKS = ("index.lock", "info/sparse-checkout.lock")


def _git(args, timeout=60):
    """One git command in the hub clone, output captured (_run). When a
    timed-out command had to be killed, the locks it left are removed:
    nothing holds them, and every later update would fail on them. A lock
    there before the command, or after git ended on SIGTERM (git removes
    its own then), is another command's and stays."""
    locks = [HUB / ".git" / n for n in _LOCKS]
    held = [l.exists() for l in locks]
    try:
        return _run(["git", "-C", str(HUB)] + list(args), timeout=timeout)
    except subprocess.TimeoutExpired as e:
        if getattr(e, "killed", False):
            for lock, was in zip(locks, held):
                if not was:
                    try:
                        lock.unlink()
                    except OSError:
                        pass
        raise


#: hub files FluBNF never reads that a sparse hub clone leaves out: the
#: hubverse time series is 93 MB (November 2026) and grows every week, and
#: a partial clone's fast-forward fetches it from GitHub as it goes, at
#: some tens of kB/s, past any timeout
HUB_SKIPPED = ("target-data/time-series.csv",)


def _git_version() -> tuple:
    """git's version as (major, minor), (0, 0) when unreadable."""
    m = re.search(r"(\d+)\.(\d+)", _git(["--version"]).stdout or "")
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def _skip_unread_files() -> Optional[str]:
    """Leave HUB_SKIPPED out of a sparse hub clone that checks them out
    (the index says so: git ls-files -t, no file read). A cone-mode clone
    becomes non-cone, keeping its own patterns (.git/info/sparse-checkout,
    which cone mode writes in non-cone form) plus one exclusion per file:
    cone mode cannot leave out one file. That needs git 2.35's
    `set --no-cone`; an older git keeps the clone as it is. A non-cone
    clone gets the exclusions added. The files go from disk at once, and no
    fast-forward fetches them again. A note when the clone changed, None
    otherwise (a full clone is never touched)."""
    sc = _git(["config", "--get", "core.sparseCheckout"])
    if (sc.stdout or "").strip().lower() != "true":
        return None
    hit = []
    for f in HUB_SKIPPED:
        tag = (_git(["ls-files", "-t", "--", f]).stdout or "")[:1]
        if tag and tag != "S":             # tracked and not skipped
            hit.append(f)
    if not hit:
        return None
    out = [f"!/{f}" for f in hit]
    cone = _git(["config", "--get", "core.sparseCheckoutCone"])
    if (cone.stdout or "").strip().lower() == "true":
        if _git_version() < (2, 35):
            return None
        where = (_git(["rev-parse", "--git-path", "info/sparse-checkout"])
                 .stdout or "").strip()
        try:
            text = (HUB / where).read_text(encoding="utf-8")
        except (OSError, ValueError):
            return None
        kept = [l for l in text.splitlines() if l.strip()
                and not l.startswith("#")]
        if not kept:
            return None
        r = _git(["sparse-checkout", "set", "--no-cone"] + kept + out,
                 timeout=300)
    else:
        r = _git(["sparse-checkout", "add"] + out, timeout=300)
    if r.returncode != 0:
        return None
    return ("hub clone repaired to leave out " + ", ".join(hit)
            + ", which FluBNF does not read")


#: the fetch setting a clone needs for origin/main to track origin. A
#: refspec into refs/heads/ moves the checked-out branch on fetch and, when
#: the fast-forward of the tree then fails, leaves last week's files on
#: disk under a current HEAD ("fetch updated the current branch head").
GOOD_REFSPEC = "+refs/heads/main:refs/remotes/origin/main"


#: one update of the hub clone at a time: a second (another tab, a reload)
#: would meet the first one's locks
_PULLING = threading.Lock()


def pull_hub() -> tuple:
    """Explicit update of the hub checkout (the button's second step), one
    at a time: _pull_hub."""
    if not _PULLING.acquire(blocking=False):
        return False, ("another update of the hub clone is running; try "
                       "again when it ends")
    try:
        return _pull_hub()
    finally:
        _PULLING.release()


def _pull_hub() -> tuple:
    """Explicit update of the hub checkout (the button's second step).

    Fetches origin's main and fast-forwards to it, with the clone put back
    to HEAD before the merge and after it (git reset --hard HEAD, which
    keeps the sparse patterns), within the limit decision D17(b) sets
    (_survey): an edit to a file under the folders FluBNF reads is
    discarded and named; an edit elsewhere, an untracked file in the way,
    or commits of the clone's own refuse the update before anything is
    changed, in words with the command to run. Staged differences never
    refuse: a HEAD that moved while the index and the files stayed (the
    state the restore cures) shows as many of them. Nothing here reads a
    file's contents from git, so a blobless clone fetches only what the
    restore and the merge write.

    Returns (ok, message): on success git's last line plus each repair,
    restore and discard; on failure the reason, then after a newline what
    to do, naming the command."""
    # the hub folder must be the top of its own clone: a missing or plain
    # folder inside another repository (this app's, say) would otherwise
    # pull THAT repository
    refusal = _hub_not_own_repo()
    if refusal:
        return False, refusal
    # self-heal older sparse clones: relWIS needs FluSight-baseline's
    # submitted files, and the player's comparison needs FluSight-ensemble's
    for _name, sub in COMPARATORS:
        try:
            if not (HUB / sub).is_dir():
                _git(["sparse-checkout", "add", sub], timeout=600)
        except Exception:
            pass
    notes = []
    try:
        # self-heal a fetch setting that maps origin's main onto the local
        # branch (seen on a laptop; see GOOD_REFSPEC)
        rs = _git(["config", "--get-all", "remote.origin.fetch"])
        if any(":refs/heads/" in l for l in (rs.stdout or "").splitlines()):
            _git(["config", "--unset-all", "remote.origin.fetch"])
            _git(["config", "--add", "remote.origin.fetch", GOOD_REFSPEC])
            notes.append("hub clone's fetch setting repaired")
        # before the fetch: a fast-forward then never fetches them
        skipped = _skip_unread_files()
        if skipped:
            notes.append(skipped)
        f = _git(["fetch", "origin", "main"], timeout=300)
        if f.returncode != 0:
            return False, _git_last_line(f)
        # what the restore and the merge would meet, before either runs:
        # a refusal leaves the clone as it was
        seen = _survey()
        if seen["dirty"]:
            _restore(seen, notes)
        # the hub's new files that an interrupted fast-forward already
        # wrote, which git refuses to write over in a full clone (in the
        # sparse one the setup makes it takes them): it writes them again
        for p in seen["written"]:
            (HUB / p).unlink(missing_ok=True)
        # --no-stat: the closing diffstat reads every changed file of the
        # whole hub, which a partial clone fetches one by one
        m = _git(["merge", "--ff-only", "--no-stat", "FETCH_HEAD"],
                 timeout=300)
        if m.returncode != 0:
            raise _Refused(*_merge_words(m))
        verdict = _git_last_line(m)
        # the files must match the ref: a fast-forward that moved HEAD but
        # not the tree leaves last week's file on disk
        if _differs_from_head():
            _restore(None, notes)
            # a reset git could not finish (a file it could not write)
            # exits 0 too: "restored" only when the files then match
            if _differs_from_head():
                notes[:] = [n for n in notes
                            if not n.startswith("hub files restored")]
                raise _Refused(
                    "it moved to the hub's newest commit, but its files "
                    "still differ from that commit after FluBNF put them "
                    "back",
                    f"To see which: {_cmd('status', '--short')}.")
    except _Refused as r:
        return False, r.words(notes)
    except subprocess.TimeoutExpired as e:
        # a hung or slow network: _git stopped the command and its locks
        sub, s = e.cmd[3], int(e.timeout)
        took = f"{s // 60} minutes" if s >= 120 else f"{s} seconds"
        why = (" (GitHub sent the hub's files too slowly)"
               if sub in ("fetch", "merge", "reset", "sparse-checkout")
               else "")
        return False, (f"git {sub} was stopped after {took}{why}; try again"
                       + _done_so_far(notes))
    except OSError as e:
        # no clone or no git: a failure, said as one
        return False, f"{type(e).__name__}: {e}" + _done_so_far(notes)
    return True, " · ".join([verdict] + notes)


class _Refused(Exception):
    """An update that stops in words: `reason`, a clause that follows
    "Could not update the hub clone: ", and `advice`, sentences naming
    the command to run (routes/data.py shows both)."""

    def __init__(self, reason: str, advice: str = ""):
        super().__init__(reason)
        self.reason, self.advice = reason, advice

    def words(self, notes=()) -> str:
        advice = " ".join(a for a in (self.advice.strip(),
                                      _done_so_far(notes).strip()) if a)
        return self.reason + (f"\n{advice}" if advice else "")


def _done_so_far(notes) -> str:
    """What an update that then failed had already done to the clone (a
    restore, a discarded edit), as a sentence after a newline; "" when it
    did nothing worth saying."""
    done = [n for n in notes if n.startswith(("discarded", "hub files"))]
    return (f"\nBefore it stopped: {'; '.join(done)}." if done else "")


def _cmd(*args) -> str:
    """A git command in the hub clone as it is typed in a terminal."""
    if os.name == "nt":
        def q(a):
            return f'"{a}"' if (not a or any(c in a for c in ' &()^%"'))\
                else a
    else:
        q = shlex.quote
    return " ".join(["git", "-C", q(str(HUB))] + [q(a) for a in args])


def _listed(paths, n: int = 3) -> str:
    """Paths in words: "a", "a and b", "a, b and c", "a, b, c and 2 more
    files"."""
    shown = list(paths[:n])
    more = len(paths) - len(shown)
    if more:
        shown.append(f"{more} more file{'s' if more != 1 else ''}")
    if len(shown) < 2:
        return "".join(shown)
    return ", ".join(shown[:-1]) + " and " + shown[-1]


def _in_hub_dirs(path: str) -> bool:
    """Whether `path` (relative to the clone) is under the folders FluBNF
    reads (flubnf.settings.HUB_DIRS)."""
    return any(path == d or path.startswith(d + "/") for d in HUB_DIRS)


def _z(r) -> list:
    """The paths of a git command run with -z (NUL-separated)."""
    return [p for p in (r.stdout or "").split("\0") if p]


def _checked(r, what: str):
    """`r` when git succeeded; else a refusal naming what could not be
    read, git's reason, and the command to look with."""
    if r.returncode != 0:
        raise _Refused(f"could not read {what}: {_git_last_line(r)}",
                       f"To see the clone's state: {_cmd('status')}.")
    return r


#: paths per git command when a list of paths goes on its command line
_CHUNK = 200


def _tree_ids(rev, paths) -> dict:
    """{path: blob id} of `rev`'s files at, or under, each of `paths`
    (trees only: no file is fetched); rev None: the index's."""
    out = {}
    for i in range(0, len(paths), _CHUNK):
        part = [":(literal)" + p for p in paths[i:i + _CHUNK]]
        args = (["ls-tree", "-r", "-z", rev] if rev
                else ["ls-files", "-s", "-z"])
        r = _checked(_git(args + ["--"] + part, timeout=120),
                     f"the files of {rev or 'the index'}")
        for entry in _z(r):
            meta, _tab, name = entry.partition("\t")
            bits = meta.split()
            if len(bits) == 3 and name:
                # ls-tree: mode type id; ls-files -s: mode id stage
                out[name] = bits[2] if rev else bits[1]
    return out


def _file_paths(rev, paths) -> set:
    """Those of `paths` that `rev` holds as a file (or a link), not as a
    folder (git ls-tree without -r: the entries themselves, read from the
    trees only)."""
    out = set()
    for i in range(0, len(paths), _CHUNK):
        part = [":(literal)" + p for p in paths[i:i + _CHUNK]]
        r = _checked(_git(["ls-tree", "-z", rev, "--"] + part, timeout=120),
                     f"the files of {rev}")
        for entry in _z(r):
            meta, _tab, name = entry.partition("\t")
            bits = meta.split()
            if len(bits) == 3 and bits[1] != "tree" and name:
                out.add(name)
    return out


def _disk_ids(paths) -> dict:
    """{path: blob id} of the files on disk among `paths` (git
    hash-object, with the clone's filters: a CRLF copy of an LF blob
    matches it); a path with no file there is left out."""
    there = [p for p in paths if (HUB / p).is_file()]
    out = {}
    for i in range(0, len(there), _CHUNK):
        part = there[i:i + _CHUNK]
        r = _checked(_git(["hash-object", "--"] + part, timeout=120),
                     "the files on disk")
        out.update(zip(part, (r.stdout or "").split()))
    return out


def _survey() -> dict:
    """What putting the clone back to HEAD and fast-forwarding it to
    FETCH_HEAD would meet, read without changing a file or fetching one
    (the index's stat cache is refreshed); decision D17(b). Raises
    _Refused, before anything changes, for:

    - commits of the clone's own that FETCH_HEAD lacks (no fast-forward);
    - an edit FluBNF would lose outside the folders it reads (HUB_DIRS):
      a tracked file on disk that differs from the index and is neither
      HEAD's nor FETCH_HEAD's version (a file an interrupted restore or
      merge already wrote is not one), or one deleted that both HEAD and
      FETCH_HEAD have (one the hub deletes is not: an interrupted merge
      may have deleted it);
    - an untracked file in the way: one at a path, or a folder's path,
      that HEAD or FETCH_HEAD holds, or inside a folder whose path one of
      them holds as a file, and not already that version (git reset
      --hard overwrites such a file without a word, and git leaves a file
      unwritten under a folder in the way).

    Staged differences never refuse. Returns {"discard": the edits under
    HUB_DIRS a restore discards (named in the notice), "staged": whether
    the index differs from HEAD, "dirty": whether the index or the files
    differ from HEAD (a restore is needed), "written": the untracked files
    that already are FETCH_HEAD's version of a file HEAD does not have}."""
    for a, b in (("HEAD", "FETCH_HEAD"), ("FETCH_HEAD", "HEAD")):
        r = _git(["merge-base", "--is-ancestor", a, b], timeout=60)
        if r.returncode == 0:
            break
        if r.returncode != 1:
            _checked(r, "the clone's commits")
    else:
        raise _Refused(
            "the hub clone has commits of its own that the hub does not "
            "have, so it cannot move to the hub's newest files",
            f"To see them: {_cmd('log', '--oneline', 'origin/main..HEAD')}"
            ". FluBNF never removes commits.")
    _git(["update-index", "-q", "--refresh"], timeout=300)
    edits = _z(_checked(_git(["diff-files", "--name-only", "-z"],
                             timeout=300), "the clone's files"))
    untracked = _z(_checked(_git(["ls-files", "--others", "-z"],
                                 timeout=300), "the clone's files"))
    paths = edits + untracked
    head = _tree_ids("HEAD", paths) if paths else {}
    new = _tree_ids("FETCH_HEAD", paths) if paths else {}
    disk = _disk_ids(paths) if paths else {}
    # a file whose stat alone is stale (a refresh another git's lock
    # stopped) holds the index's version: no edit
    index = _tree_ids(None, edits) if edits else {}
    edits = [p for p in edits if p not in disk or disk[p] != index.get(p)]

    # the folders holding an untracked file that HEAD or FETCH_HEAD holds
    # as a file (the hub turns a folder's path into a file's)
    parents = sorted({p.rsplit("/", i)[0] for p in untracked
                      for i in range(1, p.count("/") + 1)})
    as_files = (_file_paths("HEAD", parents)
                | _file_paths("FETCH_HEAD", parents)) if parents else set()

    def lost(p: str) -> bool:
        # what a restore or the merge would take from the disk
        if p not in disk:
            # a deletion of a file both have; one the hub deletes is gone
            # either way (or a merge stopped part way deleted it)
            return p in head and p in new
        return disk[p] not in (head.get(p), new.get(p))

    def held(p: str) -> bool:
        # a path, or a folder's path, that HEAD or FETCH_HEAD writes, or a
        # path under a folder that one of them writes as a file
        return (any(t == p or t.startswith(p + "/")
                    for ids in (head, new) for t in ids)
                or any(p.startswith(f + "/") for f in as_files))

    # an untracked file in the way first: a folder of them where the hub
    # writes a file also shows as that file deleted, and its cure is to
    # move them out (a checkout of the file would delete them)
    way = [p for p in untracked if held(p) and lost(p)]
    if way:
        raise _Refused(*_in_the_way(way))
    gone = [p for p in edits if lost(p)]
    keep = [p for p in gone if not _in_hub_dirs(p)]
    if keep:
        one = len(keep) == 1
        what = _cmd("checkout", "--", *keep) if len(keep) <= 3 \
            else _cmd("checkout", "--", ".")
        raise _Refused(
            f"{_listed(keep)} {'has an edit' if one else 'have edits'} "
            "outside the folders FluBNF reads, and Update data does not "
            f"discard {'it' if one else 'them'}",
            f"Copy what you want to keep out of the hub folder, then "
            f"discard {'it' if one else 'them'} in a terminal with "
            f"{what} and Update data again.")
    dirty = _git(["diff-index", "--quiet", "HEAD", "--"], timeout=300)
    if dirty.returncode not in (0, 1):
        _checked(dirty, "the clone's files")
    staged = _git(["diff-index", "--cached", "--quiet", "HEAD", "--"],
                  timeout=300)
    if staged.returncode not in (0, 1):
        _checked(staged, "the clone's index")
    return {"discard": gone, "staged": staged.returncode == 1,
            "written": [p for p in untracked
                        if p in new and p not in head
                        and disk.get(p) == new[p]],
            "dirty": dirty.returncode == 1 or bool(gone)}


def _in_the_way(paths) -> tuple:
    """(reason, advice) for untracked files the update would write over."""
    one = len(paths) == 1
    return (f"{_listed(paths)} {'is' if one else 'are'} in the way: the "
            f"update writes {'a file' if one else 'files'} there, and "
            f"{'it is' if one else 'they are'} not part of the hub clone",
            f"Move {'it' if one else 'them'} out of the hub folder, then "
            f"Update data again. {_cmd('status', '--short')} lists "
            "untracked files after ??.")


def _differs_from_head() -> bool:
    """Whether the index or the files differ from HEAD (git diff-index,
    which compares ids and reads no file from git)."""
    r = _git(["diff-index", "--quiet", "HEAD", "--"], timeout=300)
    if r.returncode not in (0, 1):
        _checked(r, "the clone's files")
    return r.returncode == 1


def _restore(seen, notes: list) -> None:
    """git reset --hard HEAD (it keeps the sparse patterns) and the notes
    that say what it did: each discarded edit by name (seen["discard"]);
    "hub files restored to match the clone" for anything else it put
    back. seen None: after the merge, nothing was surveyed."""
    r = _git(["reset", "-q", "--hard", "HEAD"], timeout=300)
    if r.returncode != 0:
        raise _Refused(f"could not restore the hub files: "
                       f"{_git_last_line(r)}",
                       f"To see the clone's state: {_cmd('status')}.")
    gone = list((seen or {}).get("discard") or [])
    if gone:
        one = len(gone) == 1
        notes.append(f"discarded {'an edit' if one else 'edits'} to "
                     f"{_listed(gone)}")
    if seen is None or seen.get("staged") or not gone:
        if "hub files restored to match the clone" not in notes:
            notes.append("hub files restored to match the clone")


def _merge_words(m) -> tuple:
    """(reason, advice) for a fast-forward git refused, from its words."""
    err = m.stderr or ""
    if "untracked working tree files would be overwritten" in err:
        paths = [line.strip() for line in err.splitlines()
                 if line.startswith("\t") and line.strip()]
        if paths:
            return _in_the_way(paths)
    if "would be overwritten by merge" in err:
        return ("files in the hub clone changed while it updated",
                f"To see them: {_cmd('status', '--short')}. To discard "
                f"them: {_cmd('reset', '--hard', 'HEAD')}, then Update data "
                "again.")
    if "fast-forward" in err.lower():
        return ("the hub clone has commits of its own that the hub does "
                "not have, so it cannot move to the hub's newest files",
                f"To see them: {_cmd('log', '--oneline', 'origin/main..HEAD')}"
                ". FluBNF never removes commits.")
    return (_git_last_line(m),
            f"To see the clone's state: {_cmd('status')}.")

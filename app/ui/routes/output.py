"""Output (GET /output): the forecasts run so far, one card per forecast
date, newest first, each model's hub-format CSV from the run the date
shows (app/core/archive_record.choose), the own-data runs' exports,
download rules, reveal in the file manager, and the weekly report, served
as stored or rebuilt from its bundle when the report builder is newer.
GET /api/output/stamp is the page's reload check after a run.

The run pages (routes/forecast.py) list a run's files through
_submission_files and serve its report through _report_for_serving and
_weekly_report_file here. An APIRouter server.py includes.
"""
from __future__ import annotations

import functools
import hashlib
import itertools
import os
import re
import sys
import threading
from pathlib import Path

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse

from app.ui import downloadlog, shared
from app.ui.forms import _knobs
from app.ui.shared import _archive_dates, _run_name, _run_time
from app.ui.state import REPO as _REPO
from app.ui.state import _status
from app.ui.templating import templates

router = APIRouter()


# === Submission files (the forecast archive: pipeline.py) ===
def _registered_model_ids() -> set:
    """Hub model identities this project may write (directory names), from
    submit.MODEL_ABBR (checked against model-metadata/ by the suite)."""
    from app.core.submit import MODEL_ABBR, hub_model_id
    return {hub_model_id(k) for k in MODEL_ABBR}


def _modified_model_ids() -> set:
    """The non-hub names a run with modified model settings exports under
    (<hub id>-modified, app/core/knobs.py): downloadable, never submittable."""
    return {m + _knobs.MODIFIED_SUFFIX for m in _registered_model_ids()}


def _legacy_label(dir_name: str, d: Path) -> tuple:
    """(label, same model) for a folder written under a retired hub name
    (submit.LEGACY_DIRS): the current model's name when the run is that
    model (the Oracle step applied; the Groundhog with its donors), else
    what it was. Never the old name itself."""
    import json as _json
    from app.core.submit import LEGACY_DIRS, hub_model_id
    member = LEGACY_DIRS.get(dir_name)
    if member == "pf":
        from app.core import oracle as _oracle
        prov = _oracle.read_provenance(d) or {}
        if prov.get("applied"):
            return hub_model_id("pf"), True
        return "SIHRS filter, before the Oracle step", False
    if member == "analogue":
        try:
            spec = _json.loads((Path(d) / "results.json")
                               .read_text(encoding="utf-8")).get("spec") or "{}"
            spec = _json.loads(spec) if isinstance(spec, str) else spec
            pools = ((spec or {}).get("extra") or {}).get("aux_pools")
        except Exception:
            pools = None
        if pools:
            return hub_model_id("analogue"), True
        return "Calendar analogue without donors", False
    if member == "blend":
        return "Retired blend of the two models", False
    return "Unregistered model name", False


def model_display(dir_name: str, d: Path) -> str:
    """How a submission folder's model is named on a page: registered and
    modified names as they are, a retired one through _legacy_label."""
    if dir_name in _registered_model_ids() or \
            dir_name in _modified_model_ids():
        return dir_name
    return _legacy_label(dir_name, d)[0]


def _run_folder(run_id: str) -> Path:
    """Where a run's files are: its workroot, else, once Storage deleted
    it, the archive folder that holds the run (Output serves the date's
    files from there); the workroot's path when neither."""
    from app.core import archive_record as _ar
    from app.core.runs import APP_STATE
    w = APP_STATE / "workroots" / run_id
    if w.is_dir():
        return w
    for date in _archive_dates():
        d = APP_STATE / "archive" / date
        if (_ar.read_record(d) or {}).get("run_id") == run_id:
            return d
    return w


def _files_deleted(run_id: str) -> bool:
    """Whether Storage deleted a run's files: neither its workroot nor an
    archive folder holds it (its ledger row stays as the run's record)."""
    from app.core.runs import is_run_id
    return is_run_id(run_id) and not _run_folder(run_id).is_dir()


def _submission_files(d: Path, run_id: str = "") -> list:
    """Submission CSVs under a workroot/archive dir, each marked submittable
    iff its directory (the hub model id) is registered. A folder an earlier
    version wrote under a retired hub name (submit.LEGACY_DIRS) is
    `archived`: kept as the run's record, named by the model it is
    (_legacy_label), never downloadable (the hub would reject the old name).
    A modified run's <hub id>-modified files are downloadable exports
    (`modified`), not submissions. In Output's order (_member_order: the
    Oracle SIHRS first); a submittable or -modified file carries its hub
    checks as Output's rows do ("check_head", "problems"; a -modified
    file's contents, under its hub name). A hub-named file of a run made
    with modified settings (the hub names by override) is
    `settings_modified` (_folder_modified). With `run_id` (the run page's
    run), a file the hub's file matches carries what the hub holds of it
    ("hub_line", _hub_line)."""
    ok = _registered_model_ids()
    mod = _modified_model_ids()
    out = []
    files = sorted(Path(d).glob("submission/*/*.csv"),
                   key=lambda p: (_member_order(p.parent.name), str(p)))
    changed = _folder_modified(Path(d)) if files else False
    for p in files:
        name = p.parent.name
        entry = {"model": name, "name": p.name, "path": str(p),
                 "submittable": name in ok, "modified": name in mod,
                 "settings_modified": name in ok and changed,
                 "archived": False}
        if name not in ok and name not in mod:
            entry["model"], _same = _legacy_label(name, Path(d))
            entry["archived"] = True
        else:
            try:
                s = _check_summary(str(p))
                entry["check_head"] = _check_head(s)
                entry["problems"] = list(s["problems"])
                entry["check_ok"] = bool(s["ok"])
                entry["flags"] = _flag_lines(s)
                entry["flag_state"] = _flag_state(p.name[:10])
            except Exception:
                pass
            entry["hub_line"] = _hub_line(p, run_id)
        out.append(entry)
    return out


def _folder_modified(d: Path) -> bool:
    """Whether the run whose files a folder holds was made with modified
    model settings: a workroot by its results.json spec
    (runs.is_modified), an archive folder by its record
    (archive_record.modified_of)."""
    from app.core import archive_record as _ar
    from app.core.runs import APP_STATE, is_modified
    d = Path(d)
    if d.parent == Path(APP_STATE) / "archive":
        return _ar.modified_of(d)
    res = _read_json(d / "results.json") or {}
    return is_modified(res.get("spec", ""))


def _member_of(dir_name: str) -> str:
    """The member key ("pf", "analogue") of a registered or modified
    submission folder, or of a hub run's export folder; "" for anything
    else."""
    from app.core.archive_record import export_member
    from app.core.submit import MODEL_ABBR, hub_model_id
    for k in MODEL_ABBR:
        if dir_name in (hub_model_id(k),
                        hub_model_id(k) + _knobs.MODIFIED_SUFFIX):
            return k
    return export_member(dir_name)


def _attach_coverage(files: list, outcome: dict, spec) -> None:
    """Each registered or modified file's `cov` (app/core/coverage.py):
    how many of the run's requested locations it holds, and why the
    others are missing. Left out when the run's record cannot say."""
    import json as _json
    import pandas as pd
    from app.core import coverage
    try:
        sp = _json.loads(spec) if isinstance(spec, str) else (spec or {})
        requested = list((sp or {}).get("locations") or [])
    except (ValueError, TypeError):
        requested = []
    # a state left out of both files on the Forecast tab was asked for and
    # left out with a reason (coverage.missing_reason), not "not requested"
    left = (outcome or {}).get("left_out") or {}
    if isinstance(left, dict):
        requested += [l for l in sorted(left) if l not in requested]
    if not requested:
        return
    try:
        from flubnf.settings import load_locations
        locs = load_locations()
        f2n = dict(zip(locs.location.astype(str).str.zfill(2),
                       locs.location_name))
        total = len(locs)
    except Exception:
        return
    for entry in files:
        member = _member_of(entry.get("model", ""))
        if entry.get("archived") or not member:
            continue
        try:
            codes = pd.read_csv(entry["path"], dtype=str,
                                usecols=["location"]).location
        except Exception:
            continue
        present = {f2n.get(str(c).zfill(2), str(c)) for c in set(codes)}
        entry["cov"] = coverage.file_coverage(
            outcome or {}, member, entry["model"], requested, present,
            hub_total=total)
        # the handle of this file's coverage tips (_coverage.html): one per
        # file path, so unique on the Output page and on a run page
        entry["cov"]["id"] = "cov-" + hashlib.sha1(
            str(entry["path"]).encode()).hexdigest()[:10]
        # the hub's file is this run's with horizons left out: where one of
        # those set the cap's exponent, the horizons sent carry its pull
        if entry.get("hub_line"):
            entry["hub_line"] += _cap_left_out(
                entry["path"], outcome or {}, member,
                {n: f for f, n in f2n.items()})


def _cap_left_out(path, outcome: dict, member: str, codes: dict) -> str:
    """The hub line's last part (_hub_line): on how many of the hub file's
    locations the upper-tail cap's exponent came from a horizon that file
    leaves out ("" for none, or a run that did not record it)."""
    from app.core import coverage
    from app.core import submitted as _sub
    by = (((outcome.get("tail_cap") or {}).get("by_location") or {})
          .get(member))
    if not by:
        return ""
    p = Path(path)
    try:
        held = _sub.held(p.name[:10], p.parent.name) or {}
        n, hs = coverage.cap_from_left_out(by, held, codes)
    except Exception:
        return ""
    if not n:
        return ""
    return (f"; the cap's exponent came from horizon"
            f"{'s' if len(hs) != 1 else ''} {_numbers(hs)}, left out, on "
            f"{n} of them")


#: the hub's clock: the window closes at this hour, Eastern, on its last day
HUB_CLOSE_HOUR = 23


def _eastern(now):
    """An aware datetime as US Eastern wall time (EST/EDT). zoneinfo when
    the tz database is there; else the US rule (EDT from 2 AM on March's
    second Sunday to 2 AM on November's first), which is what it holds."""
    import datetime as _dt
    try:
        from zoneinfo import ZoneInfo
        return now.astimezone(ZoneInfo("America/New_York"))
    except Exception:
        pass
    utc = now.astimezone(_dt.timezone.utc).replace(tzinfo=None)

    def _sunday(year, month, n):
        d = _dt.datetime(year, month, 1)
        return d + _dt.timedelta(days=(6 - d.weekday()) % 7 + 7 * (n - 1))
    y = utc.year
    start = _sunday(y, 3, 2) + _dt.timedelta(hours=2 + 5)    # 2 AM EST
    end = _sunday(y, 11, 1) + _dt.timedelta(hours=2 + 4)     # 2 AM EDT
    off = -4 if start <= utc < end else -5
    return (utc + _dt.timedelta(hours=off)).replace(
        tzinfo=_dt.timezone(_dt.timedelta(hours=off)))


def _deadline_utc(last):
    """The instant a round's window closes (HUB_CLOSE_HOUR, Eastern, on its
    last day) as an aware UTC datetime. zoneinfo when the tz database is
    there; else _eastern's US rule, which holds the same offsets."""
    import datetime as _dt
    wall = _dt.datetime(last.year, last.month, last.day, HUB_CLOSE_HOUR)
    try:
        from zoneinfo import ZoneInfo
        return wall.replace(tzinfo=ZoneInfo("America/New_York")).astimezone(
            _dt.timezone.utc)
    except Exception:
        pass
    # the US switches at 2 AM, never near 11 PM: the offset in force a few
    # hours later is the one at the close
    guess = (wall + _dt.timedelta(hours=5)).replace(tzinfo=_dt.timezone.utc)
    off = _eastern(guess).utcoffset()
    return (wall - off).replace(tzinfo=_dt.timezone.utc)


#: under this many hours left, the time left is marked
URGENT_HOURS = 12


def _time_left(deadline, now) -> str:
    """Time until `deadline` in a few words: "2 days 8 h left", "3 h left",
    "40 min left"; "" once it has passed."""
    secs = int((deadline - now).total_seconds())
    if secs <= 0:
        return ""
    days, rem = divmod(secs, 86400)
    hours, rem = divmod(rem, 3600)
    if days:
        return (f"{days} day{'s' if days != 1 else ''}"
                + (f" {hours} h" if hours else "") + " left")
    if hours:
        return f"{hours} h left"
    return f"{max(1, rem // 60)} min left"


def _window(due, today=None, now=None) -> tuple:
    """(state, sentence) of the hub's window for a round: "due" (open now,
    until 11 PM Eastern on the last day), "soon" (it opens later: from, to)
    or "closed". `due` is (first, last) dates. The clock is Eastern time,
    not the machine's: `now` (an aware datetime, default the current time)
    or, for a whole-day answer, `today`. Every date reads "Wed 2026-10-07"."""
    import datetime as _dt
    first, last = due
    if today is None:
        et = _eastern(now or _dt.datetime.now(_dt.timezone.utc))
        today = et.date()
        if today == last and et.hour >= HUB_CLOSE_HOUR:
            today = last + _dt.timedelta(days=1)     # closed at 11 PM ET
    if today > last:
        return "closed", f"The window closed {last:%a %Y-%m-%d}."
    if today < first:
        return "soon", (f"Due {first:%a %Y-%m-%d} to {last:%a %Y-%m-%d}, "
                        "11 PM ET.")
    return "due", f"Due {last:%a %Y-%m-%d}, 11 PM ET."


def _window_text(due, today=None, now=None) -> str:
    """The hub's window for a round, one sentence (_window)."""
    return _window(due, today=today, now=now)[1]


def _date_status(ref: str, today=None, now=None) -> dict:
    """A forecast date's window for its card: {"state": due, soon, closed,
    or record (the reference date is not a FluSight round:
    hub-config/tasks.json, vendored), "text": the one-line sentence,
    "window": the same after the round's name, in its line ("due Wed
    2026-10-07, 11 PM ET", "closed Wed 2026-10-07"; "" for a record, whose
    line says it is no round)}; {} when the rules cannot be read. A due or
    coming round also carries "deadline" (the close as ISO UTC, for the
    page to name in the reader's own time) and "deadline_et" (the same
    close in Eastern words), and "flips" (the instants, ISO UTC, at which
    its line changes next); a due one "left" (time left, _time_left; ""
    when `today` stands in for the clock) and "urgent" (under URGENT_HOURS
    left: the time left is marked)."""
    import datetime as _dt
    from app.core import hubcheck
    window = None
    try:
        rounds = hubcheck.vendored_rules()["rounds"]
        if ref not in rounds:
            state = "record"
            text = f"{ref} is not a FluSight round, so its files are a record."
        else:
            window = hubcheck.submission_window(ref)
            state, text = _window(window, today=today, now=now)
    except Exception:
        return {}
    words = "" if state == "record" else (
        text.rstrip(".").replace("The window closed", "closed")
        .replace("Due ", "due ", 1))
    if state == "soon":        # not open yet: said, or it reads as open
        words = (f"opens {window[0]:%a %Y-%m-%d}, "
                 f"due {window[1]:%a %Y-%m-%d}, 11 PM ET")
    out = {"state": state, "text": text, "window": words, "left": "",
           "urgent": False,
           "deadline": "", "deadline_et": "", "flips": []}
    if window and state in ("due", "soon"):
        close = _deadline_utc(window[1])
        out["deadline"] = close.strftime("%Y-%m-%dT%H:%M:%SZ")
        out["deadline_et"] = f"{window[1]:%a %Y-%m-%d}, 11 PM ET"
        if today is None:
            clock = now or _dt.datetime.now(_dt.timezone.utc)
            # when the line next changes (the window opens at midnight
            # Eastern on its first day, turns urgent, closes): a page left
            # open reloads then (output.html)
            opens = (_deadline_utc(window[0] - _dt.timedelta(days=1))
                     + _dt.timedelta(hours=24 - HUB_CLOSE_HOUR))
            urgent_at = close - _dt.timedelta(hours=URGENT_HOURS)
            out["flips"] = [t.strftime("%Y-%m-%dT%H:%M:%SZ")
                            for t in ((opens,) if state == "soon"
                                      else (urgent_at, close)) if t > clock]
        if state == "due" and today is None:
            out["left"] = _time_left(close, clock)
            out["urgent"] = bool(out["left"]) and (
                close - clock).total_seconds() < URGENT_HOURS * 3600
    return out


def _date_window(ref: str, today=None, now=None) -> str:
    """A forecast date's one line: its window, or that the reference date
    is not a FluSight round (_date_status's sentence)."""
    return _date_status(ref, today=today, now=now).get("text", "")


#: path -> (mtime_ns, size, hubcheck.summary); a file is checked once,
#: and the result kept on disk (CHECKS_FILE in the state folder) so a
#: relaunch does not check every listed file again. One entry per file:
#: a newer version of a file replaces its older one, a file no longer
#: there is dropped when the results are written, and past CHECKS_MAX
#: files the one checked longest ago goes first. Request threads share
#: the dict: every read and change of it holds _CHECKED_LOCK, and the
#: checks themselves run outside it.
_CHECKED: dict = {}
CHECKS_FILE = "hubcheck_results.json"
CHECKS_MAX = 4096
_CHECKS_READ: set = set()
_CHECKED_LOCK = threading.Lock()
#: one writer at a time, each from a snapshot taken in its turn, so an
#: older snapshot never replaces a newer one on disk
_KEEP_LOCK = threading.Lock()


def _rules_digest() -> str:
    """The checks' own version: hubcheck's code, its vendored tasks.json
    and validations.yml, and the hub clone's validations.yml (the
    population share's source when the clone has one). A result kept on
    disk holds only while all of them are the ones that made it."""
    from app.core import hubcheck
    h = hashlib.sha256()
    for p in (Path(hubcheck.__file__), Path(hubcheck.VENDORED_TASKS),
              Path(hubcheck.VENDORED_VALIDATIONS), hubcheck.hub_validations()):
        if p is None:
            h.update(b"\0")
            continue
        try:
            h.update(p.read_bytes())
        except OSError:
            pass
    return h.hexdigest()[:16]


def _checks_path() -> Path:
    from app.core.runs import APP_STATE
    return Path(APP_STATE) / CHECKS_FILE


def _bound_checks() -> None:
    """Past CHECKS_MAX files, drop the ones checked longest ago (the dict
    keeps the order results came in). Called with _CHECKED_LOCK held."""
    extra = len(_CHECKED) - CHECKS_MAX
    if extra > 0:
        for path in list(itertools.islice(_CHECKED, extra)):
            del _CHECKED[path]


def _read_checks() -> None:
    """The results kept on disk, once per state folder; "due" is not kept
    (summary's window for the reference date, rebuilt here). A file this
    process has checked already keeps its own result. Read and merged
    under _KEEP_LOCK, and the folder marked read only once its rows are in
    memory: a request that finds it read finds its rows too, so no
    _keep_checks writes a snapshot taken before the merge over them."""
    import json
    from app.core import hubcheck
    p = _checks_path()
    with _CHECKED_LOCK:
        if str(p) in _CHECKS_READ:
            return
    with _KEEP_LOCK:
        with _CHECKED_LOCK:
            if str(p) in _CHECKS_READ:
                return                # another request read it meanwhile
        rows = []
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            if d.get("rules") == _rules_digest():
                for path, mtime, size, s in d.get("files") or []:
                    ref = s.get("reference_date") or ""
                    s["due"] = (hubcheck.submission_window(ref)
                                if s.get("round") else None)
                    rows.append((str(path), int(mtime), int(size), s))
        except Exception:
            rows = []                 # unreadable: the files are checked again
        with _CHECKED_LOCK:
            for path, mtime, size, s in rows:
                if path not in _CHECKED:
                    _CHECKED[path] = (mtime, size, s)
            _bound_checks()
            _CHECKS_READ.add(str(p))


def _keepable(s: dict) -> bool:
    """An unreadable file is a moment's state, not a result to keep."""
    return not any(str(x).startswith("unreadable:")
                   for x in s.get("problems") or ())


def _keep_checks() -> None:
    """Write the results to disk, replaced whole: one entry per file still
    there, oldest checked first. It walks a snapshot of the dict taken
    under its lock (another request may add to the dict meanwhile), and
    writes through a temporary file of its own (as report_season does)."""
    import json
    p = _checks_path()
    with _KEEP_LOCK:
        with _CHECKED_LOCK:
            snap = list(_CHECKED.items())
        rows, gone = [], []
        for path, (mtime, size, s) in snap:
            if not os.path.isfile(path):
                gone.append((path, s))
            elif _keepable(s):
                rows.append([path, mtime, size,
                             {f: v for f, v in s.items() if f != "due"}])
        if gone:
            with _CHECKED_LOCK:
                for path, s in gone:
                    e = _CHECKED.get(path)
                    if e is not None and e[2] is s:     # not checked again since
                        del _CHECKED[path]
        tmp = p.with_name(f"{p.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        try:
            tmp.write_text(json.dumps({"rules": _rules_digest(),
                                       "files": rows}), encoding="utf-8")
            os.replace(tmp, p)
        except OSError:
            try:
                tmp.unlink()
            except OSError:
                pass


def _as_hub_name(path) -> str:
    """The hub name a file in a <hub id>-modified folder is checked under:
    a <hub id>-modified file's hub name (submit.hub_file_name), its
    contents as the hub would check them, its own name aside; a file
    renamed there to that hub name by hand, its own name (checked as in the
    hub's folder); "" for a file in any other folder."""
    from app.core.knobs import MODIFIED_SUFFIX
    from app.core.submit import hub_file_name
    p = Path(path)
    if p.parent.name not in _modified_model_ids():
        return ""
    base = p.parent.name[:-len(MODIFIED_SUFFIX)]
    if re.fullmatch(rf"\d{{4}}-\d{{2}}-\d{{2}}-{re.escape(base)}\.csv",
                    p.name):
        return p.name
    return hub_file_name(p.name)


def _horizon(x):
    """A horizon as submitted.sent records it: a number where it reads as
    one."""
    try:
        return int(x)
    except (TypeError, ValueError):
        return x


@functools.lru_cache(maxsize=256)
def _blocks_of(path: str, _size: int, _mtime_ns: int) -> dict:
    """A submission file's horizons per target and location, read once per
    file version; {} when it cannot be read."""
    import pandas as pd
    try:
        df = pd.read_csv(path, usecols=["target", "location", "horizon"],
                         dtype=str, keep_default_na=False)
    except Exception:
        return {}
    out = {}
    for (t, loc), g in df.groupby(["target", "location"], sort=True):
        out.setdefault(str(t), {})[str(loc)] = frozenset(
            _horizon(x) for x in g["horizon"])
    return out


def _numbers(xs) -> str:
    """'2', '2 and 3', '1, 2 and 3'."""
    xs = [str(x) for x in xs]
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def _hub_line(path, run_id: str) -> str:
    """What the FluSight hub holds of a run's file, from the submitted
    record (app/core/submitted), when the hub's file for the folder's
    model and the file's round matches this run: "On the hub: 45 of this
    file's 53 locations; horizons 2 and 3 left out on all of them". The
    locations and horizons the hub's file lacks were left out of it, never
    missing from this file. A <hub id>-modified file's says it is on the
    hub under the hub name. "" when the record holds no such file, or one
    another run's file matches."""
    from app.core import submitted as _sub
    p = Path(path)
    try:
        f = _sub.held(p.name[:10], p.parent.name)
    except Exception:
        return ""
    if not f or not run_id or run_id not in (f.get("runs") or []):
        return ""
    try:
        st = p.stat()
        mine = _blocks_of(str(p), st.st_size, st.st_mtime_ns)
    except OSError:
        mine = {}
    n = len(f.get("locations") or [])
    m = len({loc for locs in mine.values() for loc in locs})
    where = ("On the hub, under the hub name: "
             if p.parent.name in _modified_model_ids() else "On the hub: ")
    if m and m == n:
        where += f"all {n} of this file's locations"
    elif m:
        where += f"{n} of this file's {m} locations"
    else:
        where += f"{n} location{'s' if n != 1 else ''}"
    # per target, the horizons this file holds at a location the hub's
    # file holds without them, and on how many locations
    gaps = {}
    for t, by_loc in (f.get("horizons") or {}).items():
        for loc, hs in (by_loc or {}).items():
            left = sorted(set((mine.get(t) or {}).get(loc, ()))
                          - {_horizon(h) for h in hs},
                          key=lambda v: (str(type(v)), v))
            if left:
                k = (t, tuple(left))
                gaps[k] = gaps.get(k, 0) + 1
    many = len({t for t, _ in gaps}) > 1
    for (t, left), cnt in sorted(gaps.items(),
                                 key=lambda kv: (-kv[1], str(kv[0]))):
        where += (f"; horizon{'s' if len(left) != 1 else ''} "
                  f"{_numbers(left)} left out on "
                  + ("all of them" if cnt == n else f"{cnt} of them")
                  + (f" ({t})" if many else ""))
    return where


def _check_summary(path: str) -> dict:
    """hubcheck.summary of one file, cached per file version (on disk too)
    and per population share: a result judged against another share than
    the one in force now (the hub clone's validations.yml moved with a hub
    update, while the console ran or since the result was kept) is checked
    again. A <hub id>-modified file is checked under its hub name
    (_as_hub_name; the summary's "as_name" says so; a file renamed by hand
    to the hub name is checked under it, and reads as a hub-named file)."""
    from app.core import hubcheck
    _read_checks()
    as_name = _as_hub_name(path) or None
    try:
        st = Path(path).stat()
        key = (str(path), st.st_mtime_ns, st.st_size)
    except OSError:
        key = None
    if key:
        with _CHECKED_LOCK:
            e = _CHECKED.get(key[0])
        # only a round's file carries flags: an unreadable file or a
        # record never depends on the share
        if e is not None and e[:2] == key[1:] \
                and e[2].get("as_name") == as_name and (
                not e[2].get("round")
                or e[2].get("share_basis") == _share_basis()):
            return _as_named(e[2], path)
    s = (hubcheck.summary(path, as_name=as_name) if as_name
         else hubcheck.summary(path))
    if key:
        with _CHECKED_LOCK:
            _CHECKED.pop(key[0], None)      # its older version; newest last
            _CHECKED[key[0]] = (key[1], key[2], s)
            _bound_checks()
        if _keepable(s):
            _keep_checks()
    return _as_named(s, path)


def _as_named(s: dict, path) -> dict:
    """A summary checked under the file's own name (a file renamed by hand
    to the hub name in a -modified folder, _as_hub_name) reads as a
    hub-named file's: its name is a hub name."""
    if s.get("as_name") and s.get("as_name") == Path(path).name:
        return {**s, "as_name": None}
    return s


def _share_basis():
    """hubcheck.share_basis, as JSON keeps it (lists, not tuples), so a
    result read back from disk compares equal; None when it cannot be
    read."""
    import json
    from app.core import hubcheck
    try:
        return json.loads(json.dumps(hubcheck.share_basis()))
    except Exception:
        return None


_NOT_HUB_NAME = "; the name is not a hub name"


def _check_head(s: dict) -> str:
    """A check summary in a few words (the Output page's badge). A
    <hub id>-modified file's (checked under its hub name, "as_name") speaks
    of its contents and says that its name is not a hub name."""
    if s.get("as_name"):
        n = _flag_count(s)
        if s["ok"] and n:
            head = (f"Contents above the hub's population limit in {n} "
                    f"location{'s' if n != 1 else ''}")
        elif s["ok"]:
            head = "Contents pass the hub's checks"
        else:
            n = len(s["problems"])
            head = f"Contents fail {n} hub check{'s' if n != 1 else ''}"
        return head + _NOT_HUB_NAME
    if s["ok"]:
        n = _flag_count(s)
        if n:
            return (f"Above the hub's population limit in {n} "
                    f"location{'s' if n != 1 else ''}")
        return "Passes the hub's checks"
    n = len(s["problems"])
    return f"Fails {n} hub check{'s' if n != 1 else ''}"


def _flag_count(s: dict) -> int:
    """How many locations the hub's population share flags (summary's
    "flags": one line per location, the last perhaps "and N more ...")."""
    flags = s.get("flags") or []
    if flags and str(flags[-1]).startswith("and "):
        try:
            return len(flags) - 1 + int(str(flags[-1]).split()[1])
        except (IndexError, ValueError):
            pass
    return len(flags)


def _flag_lines(s: dict) -> list:
    """A file's population-share flags for a tip, with the limit's
    sentence last; [] with no flag."""
    flags = list(s.get("flags") or [])
    return flags + [s["flag_rule"]] if flags and s.get("flag_rule") else flags


def _flag_state(ref: str) -> str:
    """The kit state of a file's population-share mark: "warn" while its
    round is open or coming (the file can still be sent), "neutral" once
    the round has closed (the hub judged what was sent then, by the share
    in force then)."""
    return ("warn" if _date_status(ref).get("state") in ("due", "soon")
            else "neutral")


def _check_line(path: str) -> dict:
    """One file's hub checks in a few words: {"ok", "warn", "text"}
    ("Passes the hub's checks", "Above the hub's population limit in N
    locations: <first>" (warn: the file passes, the hub's validation will
    not) or "Fails N hub checks: <first>"; a -modified file's "Contents
    fail N hub checks: <first>. The name is not a hub name")."""
    s = _check_summary(path)
    flags = s.get("flags") or []
    if s["ok"] and flags:
        n = _flag_count(s)
        # under its date line's "Above the hub's population limit"
        return {"ok": True, "warn": True,
                "text": (f"{n} location{'s' if n != 1 else ''}, the "
                         f"furthest over {flags[0]}")}
    if s["ok"]:
        return {"ok": True, "warn": False, "text": _check_head(s)}
    head, tail = _check_head(s), ""
    if head.endswith(_NOT_HUB_NAME):
        head, tail = (head[:-len(_NOT_HUB_NAME)],
                      ". The name is not a hub name")
    return {"ok": False, "warn": bool(flags),
            "text": f"{head}: {s['problems'][0]}{tail}"}


def _reference_date(asof: str) -> str:
    """The hub reference date of a run's as-of (submit.hub_reference_date),
    "" when the as-of is unreadable."""
    from app.core.submit import hub_reference_date
    try:
        return str(hub_reference_date(asof).date()) if asof else ""
    except Exception:
        return ""


# === Output (/output): forecasts by date, own-data exports, report ===


def _run_data_source(rid) -> str:
    """The data file one run read, as the ledger outcome records it
    ("live target-data through ..." or "archived vintage ..."); "" for a run
    from before it was recorded, or no run."""
    if not rid:
        return ""
    import json as _json
    from app.core.data import source_phrase
    from app.core.runs import run_row
    r = run_row(rid)
    if r:
        try:
            return source_phrase(
                _json.loads(r.get("outcome") or "{}").get("data_source"))
        except (ValueError, TypeError, AttributeError):
            return ""
    return ""


def _read_json(p: Path):
    """archive_record's JSON-object reader (imported lazily: the module is
    not on the server's eager import list)."""
    from app.core.archive_record import _read
    return _read(p)


def _outcome_of(row) -> dict:
    """A ledger row's outcome as a dict; {} when unreadable."""
    import json as _json
    try:
        o = _json.loads((row or {}).get("outcome") or "{}")
    except (ValueError, TypeError):
        o = {}
    return o if isinstance(o, dict) else {}


def _row_of(ledger, wr: Path):
    """A workroot's run's ledger row, else, once Clear ledger removed the
    row, the run's close record in that folder (runs.read_close_record);
    None for neither."""
    from app.core.runs import read_close_record
    row = ledger.row(wr.name) if ledger else None
    return row if row is not None else read_close_record(wr)


def _file_complete(row, model_dir: str, path, spec) -> bool:
    """Whether one run's file for a model counts as complete, judged by
    that file alone (archive_record.file_complete): the run finished
    ("ok", or "partial" for a failed fit elsewhere) and the file was
    written whole. The row is the ledger's, else the run's close record
    once Clear ledger removed the row (_row_of); a workroot with neither
    counts as complete, as an archive from before its record does: never
    as incomplete for want of a record."""
    from app.core import archive_record as _ar
    if row is None:
        return True
    if row.get("status") not in ("ok", "partial"):
        return False
    return _ar.file_complete(_outcome_of(row), model_dir, spec, path)


def _hub_candidates(app_state: Path, ledger) -> tuple:
    """(hub candidates, own-data runs). A hub candidate is one run's file
    for one registered or -modified model: {"asof", "dir", "run_id",
    "path", "complete", "full", "realtime", "row", "spec", "wr", "order"
    (the ledger's (created_utc, rowid) for runs that share a start
    second), "submitted" (the submitted record's rank of the run for that
    model's hub file, app/core/submitted; None while the hub holds no file
    for the round), "preset" (whether the run was on this install's
    FluSight preset: app/core/preset.matches; None with none),
    "settings_modified" (the run was made with modified
    model settings: runs.is_modified of its spec, an archive folder's
    record by archive_record.modified_of)}; research
    runs, one-model runs (never the date's forecast: the archive step
    skips them too, archive_record.one_model) and folders under retired
    names are left out (they stay on disk, on their run page and in
    Storage). Files an archive folder holds count too when their run's
    workroot is gone. Own-data runs: [{"run_id", "res", "wr"}]."""
    from app.core import archive_record as _ar
    from app.core import preset as _preset
    from app.core import submitted as _sub
    from app.core.runs import is_modified, is_research
    listed = _registered_model_ids() | _modified_model_ids()
    cands, own, seen = [], [], set()
    for f in shared._workroot_results():
        res = _read_json(f)
        if res is None:
            continue
        wr = f.parent
        if res.get("dataset"):
            own.append({"run_id": wr.name, "res": res, "wr": wr})
            continue
        if res.get("research") or is_research(res.get("spec", "")) \
                or _ar.one_model(res.get("spec", "")):
            continue
        asof = str(res.get("forecast_date") or "")
        row = _row_of(ledger, wr)
        seen.add(wr.name)
        changed = is_modified(res.get("spec", ""))
        ours = _preset.matches(res.get("spec", ""))
        for p in sorted(wr.glob("submission/*/*.csv")):
            if p.parent.name not in listed or not asof:
                continue
            cands.append({"asof": asof, "dir": p.parent.name,
                          "run_id": wr.name, "path": str(p),
                          "complete": _file_complete(
                              row, p.parent.name, p, res.get("spec", "")),
                          "full": _ar.scope_of(res.get("spec", "")),
                          "realtime": _ar.realtime_of(res.get("spec", "")),
                          "submitted": _sub.rank(asof, wr.name,
                                                 p.parent.name),
                          "preset": ours,
                          "settings_modified": changed,
                          "row": row, "spec": res.get("spec", ""),
                          "wr": wr})
    for date in shared._archive_dates():
        d = app_state / "archive" / date
        rec = _ar.read_record(d) or {}
        rid = str(rec.get("run_id") or "")
        if rid and rid in seen:
            continue            # the run's own folder is listed above
        res = _read_json(d / "results.json") or {}
        row = ledger.row(rid) if (ledger and rid) else None
        changed = _ar.modified_of(d)
        ours = _preset.matches(res.get("spec", ""))
        for p in sorted(d.glob("submission/*/*.csv")):
            if p.parent.name not in listed:
                continue
            # each file by itself when the run's record is there (as for a
            # workroot's files), else the archive record's word for the run
            cands.append({"asof": date, "dir": p.parent.name,
                          "run_id": rid, "path": str(p),
                          "complete": (_file_complete(row, p.parent.name, p,
                                                      res.get("spec", ""))
                                       if row is not None
                                       else bool(rec.get("complete", True))),
                          "full": _ar.full_of(d, rec),
                          "realtime": _ar.realtime_of(res.get("spec", "")),
                          "submitted": _sub.rank(date, rid, p.parent.name),
                          "preset": ours,
                          "settings_modified": changed,
                          "row": row, "spec": res.get("spec", ""), "wr": d})
    _set_order(cands, app_state)
    return cands, own


def _set_order(cands: list, app_state: Path) -> None:
    """Give each candidate its "order" (archive_record.choose): runs that
    started in the same second take the ledger's order, as
    shared._scan_results orders them, never their random suffix."""
    from collections import Counter
    from app.core.runs import run_order
    ids = {c["run_id"] for c in cands if c["run_id"]}
    second = Counter(r[:15] for r in ids)
    tied = [r for r in ids if second[r[:15]] > 1]
    order = run_order(app_state / "ledger.sqlite", tied) if tied else {}
    for c in cands:
        c["order"] = order.get(c["run_id"], (0.0, 0))


def _run_complete(row, wr: Path, spec) -> bool:
    """Whether a closed run counts as complete the way the pipeline's
    archive step counts it (archive_record.run_complete), from its ledger
    row or close record (_row_of). A workroot with neither counts as
    complete once both files are there, as _file_complete counts its
    files."""
    from app.core import archive_record as _ar
    if row is None:
        return _registered_model_ids() <= _ar.members_of(wr)
    return _ar.run_complete(_outcome_of(row), spec, wr,
                            status=str(row.get("status") or ""))


def _week_runs() -> dict:
    """as-of -> (workroot, spec) of the run that stands for each week the
    forecast archive holds no folder for: among the week's runs the
    pipeline's archive step would have archived (real-time runs of both
    models, not research, that wrote a weekly report), the one the
    archive would hold had each been archived as it ran
    (archive_record.held_after: the archive's own rule, decision D12,
    applied to whole runs as the archive holds them). A vintage backtest
    never stands for a week. Weeks run with modified settings before such
    runs were archived (2026-11-27) have no folder; Output's Archived
    weeks reaches their reports through this. The submitted record
    weighs first, as in the archive (app/core/submitted)."""
    from app.core import archive_record as _ar
    from app.core import preset as _preset
    from app.core import submitted as _sub
    from app.core.runs import APP_STATE, Ledger, is_research
    archived = set(_archive_dates())
    try:
        ledger = Ledger()
    except Exception:
        ledger = None
    by = {}
    for f in shared._workroot_results():
        res = _read_json(f)
        if res is None or res.get("dataset") or res.get("research"):
            continue
        spec, wr = res.get("spec", ""), f.parent
        asof = str(res.get("forecast_date") or "")
        if (not asof or asof in archived or is_research(spec)
                or not _ar.realtime_of(spec)
                # a one-model run is never the date's forecast
                or _ar.one_model(spec)
                or not (wr / "report.html").is_file()):
            continue
        row = _row_of(ledger, wr)
        by.setdefault(asof, []).append({
            "run_id": wr.name, "complete": _run_complete(row, wr, spec),
            "full": _ar.scope_of(spec), "realtime": True,
            "hub_names": _ar.files_hub_named(wr),
            "members": _ar.members_of(wr),
            "submitted": _sub.rank(asof, wr.name),
            "preset": _preset.matches(spec),
            "wr": wr, "spec": spec})
    _set_order([c for cs in by.values() for c in cs], APP_STATE)
    return {asof: (c["wr"], c["spec"])
            for asof, cs in by.items() for c in [_ar.held_after(cs)]}


def only_copies(strict: bool = False) -> dict:
    """run id -> as-of, for each workroot that holds the only copy of a
    week's forecast on this machine: the run that stands for a week the
    forecast archive holds no folder for (_week_runs: Output's Archived
    weeks reach that week's report and files through it alone), and, for
    each file the hub holds for a round that the week's archive folder's
    run does not match (the submitted record), the stored run that
    matches it best (one that matches every file first, then one the
    archive can hold: not research, not one model; then the newest).
    Storage's two Deletes say so, and Delete all leaves these out (lane 11
    F3). `strict` (Delete all) raises when the submitted record is there
    but cannot be read, rather than leave out nothing for want of it."""
    from app.core import archive_record as _ar
    from app.core import submitted as _sub
    from app.core.runs import APP_STATE, is_research
    record = _sub.read()
    if strict and not record and _sub.record_path().exists():
        raise ValueError("the submitted record cannot be read")
    out = {wr.name: asof for asof, (wr, _spec) in _week_runs().items()
           if wr.parent.name == "workroots"}
    for rnd, e in sorted((record.get("rounds") or {}).items()):
        asof = str(e.get("asof") or "") if isinstance(e, dict) else ""
        if not asof:
            continue
        held = str((_ar.read_record(APP_STATE / "archive" / asof) or {})
                   .get("run_id") or "")
        stored = {}
        for rid in _sub.matched(asof):
            res = _read_json(APP_STATE / "workroots" / rid
                             / "results.json") or {}
            if res and not res.get("dataset") \
                    and str(res.get("forecast_date") or "") == asof:
                spec = res.get("spec") or ""
                holdable = not res.get("research") and not (
                    spec and (is_research(spec) or _ar.one_model(spec)))
                stored[rid] = (_sub.rank(asof, rid) or 0, holdable)
        for f in (e.get("files") or {}).values():
            runs = (f.get("runs") or []) if isinstance(f, dict) else []
            if held and held in runs:
                continue                 # the archive holds a copy of it
            mine = [r for r in runs if r in stored]
            if mine:
                out.setdefault(max(mine, key=lambda r: (*stored[r], r)),
                               asof)
    return out


def _week_has_report(date: str, weeks: dict) -> bool:
    """Whether the folder that stands for a week (_week_report_dir) holds a
    report; False when none does, as for an archive folder removed since
    the cached scan listed it."""
    d = _week_report_dir(date, weeks)
    return d is not None and (d / "report.html").is_file()


def _week_report_dir(date: str, weeks: dict | None = None):
    """The folder whose weekly report stands for a week: its archive
    folder when there is one, else the run _week_runs picks (`weeks`, its
    answer when the caller has it); None for neither."""
    from app.core.runs import APP_STATE
    d = APP_STATE / "archive" / date
    if d.is_dir():
        return d
    hit = (_week_runs() if weeks is None else weeks).get(date)
    return hit[0] if hit else None


def _run_when(run_id: str) -> str:
    """A run's start as the page shows it beside a file or the report:
    "MM-DD HH:MM:SS" (shared._run_time); "" for no run."""
    return _run_time(run_id) if run_id else ""


def _file_entry(c: dict) -> dict:
    """A chosen candidate as the page shows it: a -modified file's checks
    are of its contents under its hub name (_check_summary); a hub-named
    file of a run made with modified settings (the hub names by override)
    is "settings_modified"; "hub_line" says what the hub holds of it when
    the hub's file matches it (_hub_line)."""
    import json as _json
    name = c["dir"]
    modified = name in _modified_model_ids()
    e = {"model": name[:-len(_knobs.MODIFIED_SUFFIX)] if modified else name,
         "dir": name, "name": Path(c["path"]).name, "path": c["path"],
         "modified": modified, "run_id": c["run_id"],
         "run_when": _run_when(c["run_id"]),
         "settings_modified": bool(c.get("settings_modified"))
         and not modified,
         "complete": c["complete"]}
    e["check"] = _check_line(c["path"])
    # the badge's words, and every problem for its tip (the one-line text
    # holds only the first)
    s = _check_summary(c["path"])
    e["check_head"], e["problems"] = _check_head(s), list(s["problems"])
    e["flags"] = _flag_lines(s)
    e["flag_state"] = _flag_state(Path(c["path"]).name[:10])
    # what the hub holds of the file, when the hub's file matches it
    e["hub_line"] = _hub_line(c["path"], c["run_id"])
    try:
        o = _json.loads((c.get("row") or {}).get("outcome") or "{}")
    except (ValueError, TypeError):
        o = {}
    tmp = [{"model": name, "path": c["path"]}]
    _attach_coverage(tmp, o if isinstance(o, dict) else {}, c.get("spec"))
    e["cov"] = tmp[0].get("cov")
    return e


def _member_order(dir_name: str) -> int:
    from app.core.submit import MODEL_ABBR
    return list(MODEL_ABBR).index(_member_of(dir_name)) \
        if _member_of(dir_name) in MODEL_ABBR else 99


def forecast_dates(today=None, now=None) -> tuple:
    """(dates, own) for the Output page. dates: newest forecast date first,
    each {"asof", "ref", "window" (the sentence), "status" (_date_status),
    "files": the hub-named file per model, "modified": the -modified file
    per model}; each file from the run
    archive_record.choose picks among the runs that wrote one for the date.
    own: the own-data runs, newest first, with their exports."""
    from app.core import archive_record as _ar
    from app.core import submitted as _sub
    from app.core.runs import APP_STATE, Ledger
    try:
        ledger = Ledger()
    except Exception:
        ledger = None
    cands, own_runs = _hub_candidates(APP_STATE, ledger)
    by = {}
    for c in cands:
        by.setdefault(c["asof"], {}).setdefault(c["dir"], []).append(c)
    dates = []
    for asof in sorted(by, reverse=True):
        ref = _reference_date(asof)
        files, modified = [], []
        chosen = []
        for d in sorted(by[asof], key=lambda d: (_member_order(d), d)):
            c = _ar.choose(by[asof][d])
            chosen.append(c)
            e = _file_entry(c)
            (modified if e["modified"] else files).append(e)
        status = _date_status(ref, today=today, now=now) if ref else {}
        # the date's runs by their name (shared._run_name): the data the
        # shown files' first run read, the weeks they forecast, the round
        first = next((c for c in chosen if c.get("run_id")), {})
        dates.append({"asof": asof, "ref": ref or asof,
                      "name": _run_name(
                          first.get("run_id", ""), first.get("spec") or "",
                          (first.get("row") or {}).get("outcome"),
                          asof=asof, today=today),
                      "window": status.get("text", ""), "status": status,
                      # the submitted record's flag for the round
                      # (app/core/submitted): {} when it names one run or
                      # the hub holds no file for the round
                      "hub": _hub_flag(_sub.week(asof)),
                      # a run made later than the one the hub's files
                      # match, which they do not (_newer_run): {} for none
                      "newer": _newer_run(
                          asof, [c for cs in by[asof].values() for c in cs],
                          chosen),
                      # the data the shown files' runs read, once each
                      "data_src": list(dict.fromkeys(
                          x for x in (_run_data_source(e["run_id"])
                                      for e in files + modified) if x)),
                      "files": files, "modified": modified})
    # newest data first: the week each date's runs read through (its as-of
    # for every run that recorded nothing else)
    dates.sort(key=lambda d: (d["name"].get("data_through") or d["asof"],
                              d["asof"]), reverse=True)
    return dates, _own_rows(own_runs, today)


def own_forecasts(today=None) -> list:
    """forecast_dates's own-data runs alone, newest first."""
    from app.core.runs import APP_STATE, Ledger
    try:
        ledger = Ledger()
    except Exception:
        ledger = None
    return _own_rows(_hub_candidates(APP_STATE, ledger)[1], today)


def _own_rows(own_runs: list, today=None) -> list:
    """The own-data runs that wrote export files, as Output lists them."""
    from app.core import custom_run, hub_export
    own = []
    for r in own_runs:
        res = r["res"]
        ds = res.get("dataset") or {}
        exports = custom_run.export_files(r["wr"])
        if not exports:
            continue
        own.append({"run_id": r["run_id"],
                    "asof": str(res.get("forecast_date") or ""),
                    "dataset": str(ds.get("name") or ds.get("id") or "dataset"),
                    "dataset_id": str(ds.get("id") or ""),
                    "run_when": _run_time(r["run_id"]),
                    # its name (no round: a run on your own data)
                    "name": _run_name(r["run_id"], res.get("spec") or "",
                                      asof=str(res.get("forecast_date")
                                               or ""), today=today,
                                      hub=False),
                    # the zip a hub takes, once its names are typed
                    "hub_ready": not hub_export.why_not(
                        r["wr"], hub_export.names(str(ds.get("name") or ""),
                                                  r["wr"])),
                    "files": exports})
    return own


def _newer_run(asof: str, cands: list, chosen: list) -> dict:
    """The newest run made for a date after the newest run the card shows
    a file of that the hub's file matches, whose files the hub's do not
    all match (it may be a correction not yet on the hub): {"run_id",
    "when", "count" (how many such runs)}; {} for none, or when the card
    shows no file the hub's file matches (the record is silent, or flags
    the round "none"). A run counts when it was made in the round's own
    week, wrote a complete file and has its workroot (a run whose files
    only an archive folder holds is left out: Update data moves that
    folder onto the hub's run); a run the card already shows a file of
    never counts."""
    from app.core import archive_record as _ar
    from app.core import submitted as _sub
    hub = [c for c in chosen if (c.get("submitted") or 0) > 0]
    if not hub:
        return {}
    last = _ar._newest_last(max(hub, key=_ar._newest_last))
    shown = {c["run_id"] for c in chosen if c.get("run_id")}
    later = {}
    for c in cands:
        rid = c.get("run_id") or ""
        if (rid and rid not in shown and c.get("realtime")
                and c.get("complete")
                # a workroot's file, not an archive folder's (a workroot
                # is named by its run, an archive folder by its date)
                and Path(c["wr"]).name == rid
                and _ar._newest_last(c) > last
                and _sub.rank(asof, rid) != 2):
            later[rid] = c
    if not later:
        return {}
    rid = max(later.values(), key=_ar._newest_last)["run_id"]
    return {"run_id": rid, "when": _run_when(rid), "count": len(later)}


def _hub_flag(e) -> dict:
    """The Output card's word on a round the submitted record flags
    (app/core/submitted): {"kind" ("warn", or "neutral" for a tie, whose
    runs' rows are the same), "badge", "note"}; {} for none."""
    flag = str((e or {}).get("flag") or "")
    if not flag:
        return {}
    badge = {"none": "no run matches the hub's files",
             "split": "the hub's files match different runs",
             "tie": "several runs match the hub's files",
             "unread": "a hub file could not be read"}.get(flag, "")
    if not badge:
        return {}
    return {"kind": "neutral" if flag == "tie" else "warn", "badge": badge,
            "note": str(e.get("note") or "")}


def output_stamp() -> dict:
    """What the Output page was rendered from, for its reload check:
    "stamp", the newest run with a results.json (shared._workroot_results;
    "" for none), and "running", whether a console run holds the engine
    (/api/busy's console_run). The page reloads once no run is on and the
    stamp differs, or it was rendered during a run."""
    paths = shared._workroot_results()
    return {"stamp": paths[0].parent.name if paths else "",
            "running": bool(_status.get("running"))}


@router.get("/output", response_class=HTMLResponse)
def output_page(request: Request, tab: str = ""):
    """The files a run wrote: the FluSight dates and the weekly report, or
    with tab=own the forecasts on your own datasets. Each view lists its
    own source's alone (the header's switch leads to the other)."""
    from app.ui import source as _source
    if tab == "own":
        return templates.TemplateResponse(request, "output.html", {
            **_source.page(_source.OWN), "active": "Output",
            "own_view": True, "dates": [], "own": own_forecasts(),
            "archive_dates": [], "has_report": False, "rid": None,
            "own_stored": _datasets_stored(), "stamp": output_stamp()})
    import datetime as _dt
    from app.core import archive_record as _ar
    from app.core.runs import APP_STATE, is_contained, is_modified
    stamp = output_stamp()
    # the run Home shows: the newest real-time run, a modified one
    # included (its files sit under their date, tagged)
    rid, res = shared._latest_results()
    dates, _own = forecast_dates()
    has_report = bool(rid and (APP_STATE / "workroots" / rid
                               / "report.html").is_file())
    # a modified run exported under the non-hub name: the card's badge
    # says so, once the run has a report (its settings are on its run page)
    report_modified = bool(has_report and res
                           and is_contained(res.get("spec", "")))
    # the badge's words: those for -modified files, else "modified
    # settings" for a run exported under the hub names by override, as
    # Home and the model pages mark it
    report_mod = ("modified · non-hub names" if report_modified
                  else "modified settings"
                  if has_report and res and is_modified(res.get("spec", ""))
                  else "")
    report_asof = (str((res or {}).get("forecast_date") or "")
                   if has_report else "")

    # the past weeks the archive holds no folder for, each by the run that
    # stands for it (its report opens from the picker as an archived one)
    weeks = _week_runs()

    def card_holds(d: str) -> bool:
        """Whether the card's run is the one that stands for the week (the
        run its archive holds, else _week_runs'), so the picker need not
        offer the week again. A folder from before the record names no
        run: taken as the card's, unless the card's run wrote -modified
        files (such runs were not archived then, so the folder holds
        another run)."""
        held = (weeks[d][0].name if d in weeks else
                str((_ar.read_record(APP_STATE / "archive" / d) or {})
                    .get("run_id") or ""))
        return held == rid or (not held and not report_modified)

    def week_words(d: str) -> str:
        """A past week as its option reads: the weeks it is for (its run's
        name's words), and "(modified settings)" for a run with changed
        settings (an option holds no badge)."""
        words = _run_name("", {"forecast_date": d}).get("text") or d
        mod = (is_modified(weeks[d][1]) if d in weeks
               else _ar.modified_of(APP_STATE / "archive" / d))
        return words + " (modified settings)" if mod else words
    # each file gets the hub validator's command (--window for a round
    # that is open or coming)
    for d in dates:
        win = (d.get("status") or {}).get("state") in ("due", "soon")
        for f in d["files"] + d["modified"]:
            f["validate"] = validator_command(f["path"], window=win)
    # the server's clock as the page goes out, to the second (rounded
    # down): the page's countdown keeps time by it, so a browser whose
    # clock runs ahead does not reload before a badge has changed here
    server_now = _dt.datetime.now(_dt.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ")
    return templates.TemplateResponse(request, "output.html", {
        **_source.page(_source.HUB), "active": "Output", "rid": rid,
        "own_view": False, "dates": dates,
        # the names this install's hub files carry (None: exports only)
        "hub_ids": _ids(),
        # the past weeks the picker offers, newest first: those whose
        # archive holds a report (a run whose report failed is archived
        # without one) and those with no archive folder whose run
        # (_week_runs) wrote one, less the week the card already offers
        # above it, unless the card shows another run than the one that
        # stands for its week (a newer run on a few states, never archived
        # over a whole-set one, or a modified run made before such runs
        # were archived), so the week's report stays reachable; each
        # (as-of, week_words)
        "archive_dates": [(d, week_words(d))
                          for d in sorted(set(_archive_dates()) | set(weeks),
                                          reverse=True)
                          if (d != report_asof or not card_holds(d))
                          and _week_has_report(d, weeks)],
        "has_report": has_report,
        # a round open now: its files' Download is the page's primary
        "has_due": any((d.get("status") or {}).get("state") == "due"
                       for d in dates),
        # the date a console run is writing now (its card says so)
        "running_asof": _running_run()[1],
        # the week the latest report is for and the run that wrote it,
        # beside its buttons (which name that run)
        "report_asof": report_asof,
        "report_when": _run_when(rid) if has_report else "",
        # that run by its name (tips.runname), as its files are named
        "report_name": (_run_name(rid, (res or {}).get("spec") or "",
                                  asof=report_asof)
                        if has_report else None),
        "report_mod": report_mod,
        "stamp": stamp, "server_now": server_now})


def has_hub_names() -> bool:
    """Whether this install's hub files have names (install_ids.read)."""
    from app.core import install_ids
    return install_ids.read() is not None


def _ids() -> dict:
    """The Output page's Hub names card (app/core/install_ids.py): the names
    this install's hub files carry, whether they can still be changed, what
    the form's fields hold; and the newest run whose files are exports, for a
    page with no hub file to list."""
    from app.core import install_ids
    from app.core.custom_run import EXPORT_DIR
    from app.core.runs import APP_STATE, HUB_MEMBER_NAMES, Ledger
    from app.core.submit import MODEL_ABBR
    ids = install_ids.read() or {}
    latest = next(
        (r["run_id"] for r in Ledger().rows(200, hub_only=True)
         if _outcome_of(r).get("exports")
         and (APP_STATE / "workroots" / r["run_id"] / EXPORT_DIR).is_dir()),
        "")
    return {"team": ids.get("team", ""),
            "models": {m: (HUB_MEMBER_NAMES[m],
                           (ids.get("models") or {}).get(m, ""))
                       for m in MODEL_ABBR},
            "entered": bool(ids), "latest": latest,
            "damaged": install_ids.damaged(),
            "open": install_ids.can_enter(), "typed": install_ids.typed()}


@router.post("/output/hub-names")
def output_hub_names(team: str = Form(""), member: list[str] = Form([]),
                     model: list[str] = Form([])):
    """Record the team and model names this install's hub files carry
    (install_ids.enter), then Output. ``member`` and ``model`` are pairs: a
    submit.MODEL_ABBR key and the name typed for it. Refused while a run
    writes: its files would be under two names."""
    from fastapi.responses import RedirectResponse
    from app.core import install_ids
    try:
        if _status.get("running"):
            raise install_ids.IdsError(
                "A run is in progress: save the names once it ends.")
        install_ids.enter(team, dict(zip(member, model)))
        unknown = _unregistered(install_ids.read() or {})
        shared._flash(
            "Hub names saved. Runs from now on write hub files.",
            "warn" if unknown else "ok",
            detail=("" if not unknown else
                    "Your copy of the hub has no model registered as "
                    + " or ".join(unknown) + ": check the spelling before a "
                    "run, after which the names can no longer be changed."))
    except install_ids.IdsError as e:
        shared._flash(str(e), "warn")
    except OSError as e:
        shared._flash("The names could not be saved.", "error",
                      detail=f"{type(e).__name__}: {e}")
    return RedirectResponse("/output?tab=hub", status_code=303)


def _unregistered(ids: dict) -> list:
    """The model ids of ``ids`` (install_ids.read) with no model-metadata
    file in the hub folder; [] where that folder has none at all."""
    from flubnf.settings import HUB
    try:
        known = {p.stem for p in (Path(HUB) / "model-metadata").iterdir()
                 if p.suffix in (".yml", ".yaml")}
    except OSError:
        return []
    return [i for name in (ids.get("models") or {}).values()
            if (i := f"{ids.get('team')}-{name}") not in known] \
        if known else []


def _datasets_stored() -> bool:
    """Whether any dataset is stored that a forecast could read
    (datasets_ui.choices: a damaged one is left out)."""
    from app.ui import datasets_ui
    return bool(datasets_ui.choices())


@router.get("/api/output/stamp")
def api_output_stamp():
    """The Output page's reload check (output_stamp)."""
    return output_stamp()


def _notice(request: Request, status: int, kind: str, title: str,
            tip: str = "", icon: str = "folder",
            action: tuple = ("/output", "Back to Output"),
            active: str = "Output", heading: str = "Output"):
    """A refusal or a missing file as a page of the console (output.html's
    notice), never a bare line: kind "error" is a one-line alert, "empty"
    an empty state; `tip` its explainer; `action` (href, words) the way on.
    `status` is the response's code; `active` the tab it sits under (a
    run's pages sit under Storage) and `heading` its title."""
    return templates.TemplateResponse(request, "output.html", {
        "active": active,
        "notice": {"kind": kind, "title": title, "tip": tip, "icon": icon,
                   "href": action[0], "label": action[1],
                   "heading": heading}},
        status_code=status)


def _not_found(request: Request):
    """/output/download's 404: the path is not a file it may serve."""
    return _notice(request, 404, "empty", "File not found in app state")


@router.get("/output/download")
def output_download(request: Request, path: str = ""):
    """Download a submission CSV. The file must be inside app state, a CSV
    in a model's folder under submission/ or a dataset run's export/ (the
    files the console links; never the ledger, the form memory or a run's
    results), and a submission/ file must sit under a registered hub
    model's directory (the listings' rule, enforced here for hand-edited
    URLs). No path at all is a file that is not there."""
    from fastapi.responses import FileResponse
    from app.core.custom_run import EXPORT_DIR
    from app.core.runs import APP_STATE
    from app.core import datasets as _datasets
    if not path:                        # no file named: nothing to serve
        return _not_found(request)
    try:
        p = Path(path).resolve()
    except (OSError, ValueError):       # a NUL byte or an unusable name
        return _not_found(request)
    if not (p.is_relative_to(APP_STATE.resolve()) and p.is_file()):
        return _not_found(request)
    if p.suffix.lower() != ".csv" \
            or p.parent.parent.name not in ("submission", EXPORT_DIR):
        return _not_found(request)
    if p.is_relative_to(Path(_datasets.ROOT).resolve()):
        # uploaded data is not served here (it may be private)
        return _not_found(request)
    # a dataset run's exports carry the upload: the global middleware
    # (shared._same_host_guard) already serves them to localhost only
    if p.parent.parent.name == "submission" \
            and p.parent.name not in _registered_model_ids() \
            and p.parent.name not in _modified_model_ids():
        return _notice(
            request, 409, "error", "Not a registered hub model.",
            tip="This folder is not a registered hub model: the file was "
                "written by an earlier version under a retired hub name and "
                "is kept on disk as a record, not for submission; Storage "
                "lists its run folder.",
            action=("/storage", "Open Storage"))
    downloadlog.write("/output/download", p)
    return FileResponse(p, filename=p.name, media_type="text/csv",
                        content_disposition_type="attachment")


def _own_run(run_id: str):
    """(the run's folder, its dataset's name) for a run on your own data
    with export files; None for any other id."""
    import json as _json
    from app.core import custom_run
    if not re.fullmatch(r"[\w-]{1,80}", run_id or ""):
        return None
    w = _run_folder(run_id)
    try:
        res = _json.loads((w / "results.json").read_text(encoding="utf-8"))
        ds_name = str(res["dataset"]["name"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return (w, ds_name) if custom_run.export_files(w) else None


@router.post("/runs/{run_id}/hub-names")
def run_hub_names(run_id: str, team: str = Form(""), target: str = Form(""),
                  model_id: list[str] = Form([]),
                  model: list[str] = Form([]), first: str = Form(""),
                  round_date: str = Form(""), date: str = Form(""),
                  rules: UploadFile | None = File(None),
                  drop_rules: str = Form("")):
    """Keep the team, models and target a hub knows your forecasts by, and
    how it numbers, dates and names its rounds (app/core/hub_export.py),
    then the run's page, whose Files for a hub offers the zip under them.
    ``model_id`` and ``model`` are pairs: one of this run's exports and the
    name typed for it. ``round_date`` is the hub's date for this run's
    round, kept as its days from the first week forecast. One of ``first``,
    ``round_date`` and ``date`` left out stays as it was. ``rules`` is the
    hub's tasks.json, which its files are checked against from then on
    (app/core/hub_rules.py), until ``drop_rules``."""
    from fastapi.responses import RedirectResponse
    from app.core import hub_export, hub_rules
    run = _own_run(run_id)
    if run is None:
        return RedirectResponse("/output?tab=own", status_code=303)
    mine = {e["model"] for e in hub_export.exports(run[0])}
    own = hub_export.own_target(run[0])
    ds_id = hub_export.dataset_id(run[0])
    try:
        if drop_rules:
            hub_export.set_rules(run[1], own, ds_id, None)
        elif rules is not None and rules.filename:
            # one byte more than it takes, so a larger file is said to be
            hub_export.set_rules(run[1], own, ds_id,
                                 rules.file.read(hub_rules.MAX_BYTES + 1))
        why = hub_export.clash(run[0], date.strip())
        if why:
            raise hub_export.HubNameError(why)
        hub_export.remember(team, target, run[1], {
            k: v for k, v in zip(model_id, model) if k in mine},
            first=(None if not first.strip() else
                   {"0": 0, "1": 1}.get(first.strip(), -1)),
            days=(hub_export.days_after(run[0], round_date)
                  if round_date.strip() else None), date=date, own=own,
            ds_id=ds_id)
    except (hub_export.HubNameError, hub_rules.HubRulesError) as e:
        shared._flash(str(e), "warn")
    except OSError as e:
        shared._flash("The names could not be saved.", "error",
                      detail=f"{type(e).__name__}: {e}")
    return RedirectResponse(f"/runs/{run_id}#ds-hub", status_code=303)


@router.get("/runs/{run_id}/hub-files")
def run_hub_files(request: Request, run_id: str):
    """A run on your own data as a hub's files: one zip, under the names
    kept for it and without what its rules, if given, do not take."""
    from fastapi.responses import Response
    from app.core import hub_export
    run = _own_run(run_id)
    if run is None:
        return _not_found(request)
    w, ds_name = run
    try:
        name, data = hub_export.bundle(
            w, **hub_export.names(ds_name, w),
            rules=(hub_export.rules(ds_name, hub_export.own_target(w))
                   or {}).get("tasks"))
    except hub_export.HubNameError as e:
        return _notice(request, 409, "info", str(e),
                       action=(f"/runs/{run_id}#ds-hub", "Open the run"))
    except (OSError, ValueError, KeyError, StopIteration):
        return _notice(request, 409, "error",
                       "This run's export files could not be read.",
                       action=(f"/runs/{run_id}", "Open the run"))
    downloadlog.write_bytes(f"/runs/{run_id}/hub-files", name, data, run_id)
    return Response(data, media_type="application/zip", headers={
        "Content-Disposition": f'attachment; filename="{name}"'})


def _reveal_command(p: Path, platform: str | None = None):
    """What opens the file manager on `p` (selected where it can be): an
    argv list, or on Windows the command line itself. Explorer reads its
    own switches and knows /select only when the switch stands outside the
    quotes, so an argv element "/select,C:\\Users\\Ely Miller\\r.html",
    which subprocess quotes whole for its space, opens the default folder
    instead. The string reaches CreateProcess verbatim, and a Windows path
    cannot hold the double quote around it. `platform` is sys.platform by
    default; tests pass one."""
    plat = platform or sys.platform
    if plat == "darwin":
        return ["open", "-R", str(p)]
    if plat == "win32":
        return f'explorer /select,"{p}"'
    return ["xdg-open", str(p.parent)]


@router.post("/output/reveal")
def output_reveal(request: Request, path: str = Form("")):
    """Show the file in Finder / Explorer (a local desktop app), then back
    to the page that asked (a run page or Output); a warning there when no
    file manager could be opened on it. A script caller that accepts JSON
    (the season page's Show in folder) gets {ok, message, detail} instead
    of the redirect, so it can show the warning itself (the redirect's page
    would eat the flash)."""
    import subprocess
    from fastapi.responses import JSONResponse
    from app.core.runs import APP_STATE
    wants_json = "application/json" in request.headers.get("accept", "")

    def answer(message: str = "", detail: str = ""):
        if wants_json:
            return JSONResponse({"ok": not message, "message": message,
                                 "detail": detail})
        if message:
            shared._flash(message, "warn", detail=detail)
        return shared._back(request, "/output")
    try:
        # no path at all (a hand-made request) is nothing to open, never the
        # working folder "" would resolve to
        p = Path(path).resolve() if path else None
    except (OSError, ValueError):       # a NUL byte or an unusable name
        p = None
    # containment via is_relative_to, as in /output/download: a string-prefix
    # test would admit siblings such as app/state_defaults
    if p is None or not (p.is_relative_to(APP_STATE.resolve())
                         and p.exists()):
        return answer("Nothing opened: the file is not in app state any "
                      "more.",
                      "It may have been deleted or moved; Storage lists "
                      "what is on disk.")
    try:
        subprocess.Popen(_reveal_command(p))
    except OSError as e:
        return answer("Nothing opened: no file manager could be started.",
                      f"{type(e).__name__}: {e}. The file is at {p}.")
    return answer()


#: report path -> builder-sources mtime of a failed rebuild: retry once per
#: builder change, never per request
_REPORT_REBUILD_FAILED: dict = {}


def _stored_report_text(f: Path) -> str:
    """A stored report's text: utf-8, as report_v2.build_report writes it
    (the locale's code page, cp1252 on Windows, cannot read the page's
    symbols). A report an earlier build wrote in that code page still
    opens: read in it, whatever it cannot map replaced."""
    raw = f.read_bytes()
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        import locale
        return raw.decode(locale.getpreferredencoding(False),
                          errors="replace")


def _left_out_changed(dirpath: Path, text: str) -> bool:
    """Whether the submitted record, newer than the stored report, now says
    something else of its hub file's left-out horizons than the report does
    (report_v2.cap_left_out). Reads the inputs bundle only then."""
    import json
    from app.core import report_grid, report_v2
    from app.core import submitted as _sub
    b = dirpath / report_v2.BUNDLE_NAME
    try:
        if _sub.record_path().stat().st_mtime \
                <= (dirpath / "report.html").stat().st_mtime:
            return False
        line = report_v2.cap_left_out(
            json.loads(b.read_text(encoding="utf-8")))
    except (OSError, ValueError, AttributeError):
        return False
    said = report_grid.left_out_html(line)
    return said not in text if said else "data-left-out" in text


#: {report path: the files' time it was last rebuilt for}, so files dated
#: ahead of the clock cost one rebuild and not one per view
_REPORT_FILES_AT: dict = {}


def _files_changed(dirpath: Path, text: str) -> bool:
    """Whether a file the report draws (written.files_mtime) changed after
    the report was stored, or all of them are gone while it says it reads
    them; False without the bundle to rebuild it from."""
    from app.core import report_v2, written
    f = dirpath / "report.html"
    if not (dirpath / report_v2.BUNDLE_NAME).is_file():
        return False
    at = written.files_mtime(dirpath)
    if not at:
        return 'id="map-from">Categories from' in text
    return (at > f.stat().st_mtime and _REPORT_FILES_AT.get(str(f)) != at)


def _report_for_serving(dirpath: Path) -> str:
    """The stored weekly report, rebuilt in place from its inputs bundle
    when older than the builder sources (report_v2.builder_sources_mtime),
    when a file it draws has changed (_files_changed), or when what it says
    of the hub's copy has (_left_out_changed).
    Without a bundle, report_v2.legacy_theme_carry restyles at serve time
    (file untouched). Any failure serves the stored file: never a 500."""
    from app.core import report_v2
    f = Path(dirpath) / "report.html"
    text = _stored_report_text(f)
    try:
        src_m = report_v2.builder_sources_mtime()
        if f.stat().st_mtime >= src_m \
                and not _files_changed(Path(dirpath), text) \
                and not _left_out_changed(Path(dirpath), text):
            return text                                    # fresh: verbatim
        b = Path(dirpath) / report_v2.BUNDLE_NAME
        if not b.is_file():
            return report_v2.legacy_theme_carry(text)
        if _REPORT_REBUILD_FAILED.get(str(f)) == src_m:
            return text
        try:
            import json as _json
            bundle = _json.loads(b.read_text(encoding="utf-8"))
            if bundle.get("version") not in \
                    report_v2.SUPPORTED_BUNDLE_VERSIONS:
                raise ValueError("unknown report bundle version "
                                 f"{bundle.get('version')!r}")
            from app.core.written import files_mtime
            at = files_mtime(dirpath)
            report_v2.render_bundle(bundle, f)
            _REPORT_FILES_AT[str(f)] = at
            return f.read_text(encoding="utf-8")
        except Exception:
            _REPORT_REBUILD_FAILED[str(f)] = src_m
            return text
    except Exception:
        return text


def _bad_date(date: str, request: Request):
    """The 400 for a malformed or impossible ?date= (2026-13-45); None when
    it is a real YYYY-MM-DD."""
    import re
    from datetime import date as _date
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        try:
            _date.fromisoformat(date)
            return None
        except ValueError:
            pass
    return _notice(request, 400, "error", "Invalid date. Expected YYYY-MM-DD.")


@router.get("/output/report", response_class=HTMLResponse)
def output_report(request: Request, date: str = ""):
    """Latest run's report, or ?date=YYYY-MM-DD, a past week's: from its
    archive folder, else from the run that stands for a week with none
    (_week_report_dir; both via _report_for_serving)."""
    from app.core.runs import APP_STATE
    if date:
        if bad := _bad_date(date, request):
            return bad
        d = _week_report_dir(date)
        if d is None or not (d / "report.html").is_file():
            # 404, as the same date's download answers
            return _notice(request, 404, "empty",
                           f"No archived report for {date}")
        return HTMLResponse(_report_for_serving(d))
    # the run Home shows (the newest real-time run, whatever its settings):
    # Home's report button and its map link come here
    rid, _ = shared._latest_results()
    d = APP_STATE / "workroots" / (rid or "")
    if not (d / "report.html").is_file():
        return _notice(request, 200, "empty", "No report yet", icon="clock",
                       tip="Generated automatically with each full run. "
                           "Run the models first.",
                       action=("/forecast", "Run a forecast"))
    return HTMLResponse(_report_for_serving(d))


def _weekly_report_name(date: str, suffix: str = "", run_id: str = "") -> str:
    """Saved weekly report name (every run writes report.html). An as-of
    date names it by its hub reference date, as the submission CSVs are
    (2026-09-26 -> 2026-10-03-<team>-weekly-report.html, the install's
    own team or, with none, FluBNF: app/core/install_ids.py), so a report
    sorts beside the files it describes; `suffix` is its files' own
    (_report_suffix: -modified). `run_id` is a run's own (_report_tag):
    every run's report carries it, so two runs of a week never save under
    one name; only Output's archived week keeps the reference date's name
    alone. Anything else (a run id with no results.json yet) keeps the
    older FluBNF-weekly-report-<x>.html."""
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date or ""):
        ref = _reference_date(date)
        if ref:
            tag = f"-{run_id}" if run_id else ""
            from app.core import install_ids
            from app.core.submit import OWN_TEAM
            team = (install_ids.read() or {}).get("team") or OWN_TEAM
            return f"{ref}-{team}-weekly-report{tag}{suffix}.html"
    return f"FluBNF-weekly-report-{date}.html" if date \
        else "FluBNF-weekly-report.html"


def _report_run_id(dirpath: Path) -> str:
    """The run a report folder holds: the workroot's id, or the run an
    archive records (archive.json); "" when neither says."""
    from app.core import archive_record as _ar
    from app.core.runs import is_run_id
    d = Path(dirpath)
    return d.name if is_run_id(d.name) else str(
        (_ar.read_record(d) or {}).get("run_id") or "")


def _report_tag(dirpath: Path) -> str:
    """The run id a saved report carries: a run's own, always (its
    workroot's name), whatever other runs of the week exist or which one
    the archive holds; none for an archived week (archive/<date>, Output's
    Archived weeks download), which keeps the reference date's name."""
    from app.core.runs import is_run_id
    name = Path(dirpath).name
    return name if is_run_id(name) else ""


def _report_suffix(dirpath: Path) -> str:
    """The suffix the report's own run put on its files: "-modified" for
    modified settings without the override (pipeline names them so), or
    with one that no hub file took (_named_as_hub), "" otherwise. The run is the workroot's id, or the run an archive holds;
    its ledger row (or close record) says, else the folder's own record
    (_folder_suffix)."""
    from app.core.runs import run_row
    d = Path(dirpath)
    rid = _report_run_id(d)
    try:
        spec = ((run_row(rid) or {}).get("spec") or "") if rid else ""
    except Exception:
        spec = ""
    if not spec:
        return _folder_suffix(d)
    return "" if _named_as_hub(d, spec) else _knobs.MODIFIED_SUFFIX


def _named_as_hub(d: Path, spec) -> bool:
    """Whether a run's report goes under the plain name: registered
    settings, or an override, unless the run wrote exports alone (an
    install with no hub names does, whatever the override asks)."""
    return _knobs.hub_names(spec) and (
        not _knobs.modified(spec) or not _exports_alone(d))


def _exports_alone(d: Path) -> bool:
    from app.core.custom_run import EXPORT_DIR
    return (d / EXPORT_DIR).is_dir() and not (d / "submission").is_dir()


def _folder_suffix(d: Path) -> str:
    """_report_suffix for a run with no ledger row (the ledger cleared, or
    the row deleted and its workroot kept): what the folder itself
    records. results.json's spec, as the pipeline named the files from;
    else knobs.json (written for a modified run only; its override puts
    the hub names back); else the submission folders' own names."""
    import json as _json
    try:
        spec = _json.loads((d / "results.json").read_text(
            encoding="utf-8")).get("spec") or ""
    except Exception:
        spec = ""
    if spec:
        return "" if _named_as_hub(d, spec) else _knobs.MODIFIED_SUFFIX
    try:
        kn = _json.loads((d / "knobs.json").read_text(encoding="utf-8"))
    except Exception:
        kn = None
    if isinstance(kn, dict):
        return ("" if kn.get("override") and not _exports_alone(d)
                else _knobs.MODIFIED_SUFFIX)
    try:
        subs = [p.name for p in (d / "submission").iterdir() if p.is_dir()]
    except Exception:
        subs = []
    return (_knobs.MODIFIED_SUFFIX
            if any(n.endswith(_knobs.MODIFIED_SUFFIX) for n in subs) else "")


def _weekly_report_file(dirpath: Path, date: str, request: Request = None,
                        notice: dict | None = None, route: str = "",
                        tag: str | None = None):
    """The weekly report as a download, refreshed first (same bytes as the
    page); missing -> 404 (a console page when `request` is given;
    `notice` holds _notice's action, active and heading for a run's).
    The download log names `route` (app/ui/downloadlog.py). `tag` is the
    run id its name carries (_report_tag's by default; "" for a past
    week's, named by the week alone)."""
    from fastapi.responses import FileResponse
    f = Path(dirpath) / "report.html"
    if not f.is_file():
        if request is not None:
            return _notice(request, 404, "empty", "No report to download",
                           **(notice or {}))
        return HTMLResponse("<p>No report to download.</p>", status_code=404)
    _report_for_serving(dirpath)
    downloadlog.write(route or "report download", f)
    return FileResponse(f, filename=_weekly_report_name(
                            date, _report_suffix(dirpath),
                            _report_tag(dirpath) if tag is None else tag),
                        media_type="text/html",
                        content_disposition_type="attachment")


@router.get("/output/report/download")
def output_report_download(request: Request, date: str = ""):
    """/output/report's file, as a download; a past week's is named by its
    week alone, as an archived one is, whichever folder holds it."""
    from app.core.runs import APP_STATE
    if date:
        if bad := _bad_date(date, request):
            return bad
        return _weekly_report_file(_week_report_dir(date)
                                   or APP_STATE / "archive" / date, date,
                                   request,
                                   route=f"/output/report/download?date={date}",
                                   tag="")
    rid, res = shared._latest_results()        # the run Home shows, as above
    return _weekly_report_file(APP_STATE / "workroots" / (rid or ""),
                               (res or {}).get("forecast_date", ""), request,
                               route="/output/report/download")


# === Shared with the run pages (run.html, through template globals) ===
#: the hub validator, in the repository (docs/FLUSIGHT-2026-27.md)
VALIDATOR = _REPO / "scripts" / "validate_submission.R"


def validator_command(path: str, window=None) -> str:
    """The command that runs one file through the hub's own checks
    (scripts/validate_submission.R <submission.csv> <hub_clone_path>
    [--window]), paths quoted; --window for a round whose window is open
    or coming (a past reference date always fails the window check);
    --as-hub-name for a -modified file, whose contents are then checked
    under the hub name it has less the suffix. window=None reads the round
    from the file name's reference date."""
    from app.core.knobs import MODIFIED_SUFFIX
    from flubnf.settings import HUB
    if window is None:
        ref = Path(str(path)).name[:10]
        window = bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", ref)) and \
            _date_status(ref).get("state") in ("due", "soon")
    cmd = f'Rscript "{VALIDATOR}" "{path}" "{HUB}"'
    if Path(str(path)).stem.endswith(MODIFIED_SUFFIX):
        cmd += " --as-hub-name"
    return cmd + " --window" if window else cmd


def _running_run() -> tuple:
    """(run id, as-of) of the console run in progress, read from its
    ledger spec; ("", "") when none, and no as-of for a research or
    own-data run (those never reach a date card)."""
    import json as _json
    from app.core.runs import Ledger, is_research
    running = _status.get("running") or ""
    if ":" not in running:
        return "", ""
    rid = running.split(":", 1)[1]
    try:
        row = Ledger().row(rid) or {}
        spec = row.get("spec") or "{}"
        d = _json.loads(spec) if isinstance(spec, str) else spec
    except Exception:
        return rid, ""
    if not isinstance(d, dict) or is_research(spec) \
            or (d.get("extra") or {}).get("dataset"):
        return rid, ""
    return rid, str(d.get("forecast_date") or "")


def run_supersession(run_id: str) -> dict:
    """Whether Output shows this run's files for its date
    (archive_record.choose, as forecast_dates picks), judged folder by
    folder for every folder the run wrote that Output lists, -modified
    ones included: {"mine": those folders, in Output's order; "shown": the
    ones Output shows from this run; "others": for each of the rest,
    {"dir", "run_id" (the run whose file Output shows there; "" when it is
    not known, as for an archive folder without a record), "when", "hub"
    (the hub's file for the folder matches that run: the submitted
    record)}; "by": the one run Output shows instead, when every other
    folder names the same known run, or, for a run Output lists no file of
    (it wrote none), the run whose files Output shows for the date
    (hub-named first, else -modified); "" otherwise; "by_hub": every
    folder "by" is named for, the hub's file matches it; "also": the
    date's other files no other key names, each {"dir", "run_id",
    "when"}: those of the folders of this run's kind it did not write, and
    for a run that wrote -modified files only, the hub-named files Output
    shows beside them ("dir" "" when one run's are all of them);
    "by_when", "ref", "asof", "one_model":
    whether the run asked for one model alone, which Output never shows,
    "on_output": whether Output shows any file for the date}. A one-model
    run always gets an answer, "by" as for a run with no file. {} for a
    run with no hub date (research, own data, still running) or nothing
    to say."""
    import json as _json
    from app.core import archive_record as _ar
    from app.core import submitted as _sub
    from app.core.runs import APP_STATE, Ledger, is_research, run_row
    try:
        ledger = Ledger()
        # the close record once Clear ledger removed the row
        row = run_row(run_id, ledger) or {}
        spec = row.get("spec") or "{}"
        d = _json.loads(spec) if isinstance(spec, str) else (spec or {})
        if not isinstance(d, dict) or row.get("status") == "running" \
                or is_research(spec) or (d.get("extra") or {}).get("dataset"):
            return {}
        asof = str(d.get("forecast_date") or "")
        if not asof:
            return {}
        cands, _own = _hub_candidates(APP_STATE, ledger)
    except Exception:
        return {}
    by = {}
    for c in cands:
        if c["asof"] == asof:
            by.setdefault(c["dir"], []).append(c)
    order = sorted(by, key=lambda k: (_member_order(k), k))
    chosen = {k: _ar.choose(by[k]) for k in order}
    one = _ar.one_model(spec)
    registered = _registered_model_ids()
    # the folders this run wrote that Output lists (a one-model run's are
    # never listed: _hub_candidates leaves it out)
    mine = [] if one else [k for k in order
                           if any(c["run_id"] == run_id for c in by[k])]
    shown = [k for k in mine if chosen[k]["run_id"] == run_id]

    rnd = _reference_date(asof)

    def _hub_has(k, rid):
        # the hub's file for folder k's model matches run rid (the
        # submitted record)
        f = _sub.held(rnd, k) if rnd else None
        return bool(rid) and rid in ((f or {}).get("runs") or [])
    others = [{"dir": k, "run_id": chosen[k]["run_id"],
               "when": _run_when(chosen[k]["run_id"]),
               "hub": _hub_has(k, chosen[k]["run_id"])}
              for k in mine if chosen[k]["run_id"] != run_id]
    if mine:
        ids = {o["run_id"] for o in others}
        other = ids.pop() if len(ids) == 1 else ""
        by_hub = bool(others) and all(o["hub"] for o in others)
    else:
        # a run Output lists no file of: name the run Output shows for the
        # date, its hub-named files first
        hub = [k for k in ([k for k in order if k in registered]
                           + [k for k in order if k not in registered])
               if chosen[k]["run_id"] and chosen[k]["run_id"] != run_id]
        other = chosen[hub[0]]["run_id"] if hub else ""
        by_hub = bool(hub) and all(_hub_has(k, other) for k in hub
                                   if chosen[k]["run_id"] == other)
    # the date's other files no sentence names already: those of the
    # folders of this run's kind it did not write (a failed member's), and
    # for a run that wrote -modified files only, the hub-named files Output
    # shows beside them ("dir" "" when one run's are all of them)
    also = []
    if mine:
        named = {o["run_id"] for o in others} | {other, run_id}
        reg = any(k in registered for k in mine)
        rest = [k for k in order if k not in mine and (k in registered) == reg]
        hubs = [k for k in order if k in registered] if not reg else []
        if len(hubs) > 1 and len({chosen[k]["run_id"] for k in hubs}) == 1:
            rid = chosen[hubs[0]]["run_id"]
            if rid and rid not in named:
                also.append({"dir": "", "run_id": rid,
                             "when": _run_when(rid)})
            hubs = []
        for k in rest + hubs:
            rid = chosen[k]["run_id"]
            if rid and rid not in named:
                also.append({"dir": k, "run_id": rid,
                             "when": _run_when(rid)})
    if not shown and not others and not other and not one:
        return {}
    return {"mine": mine, "shown": shown, "others": others, "by": other,
            "by_hub": by_hub, "also": also,
            "by_when": _run_when(other) if other else "",
            "ref": _reference_date(asof) or asof, "asof": asof,
            "one_model": one, "on_output": bool(order)}


def median_table(models: dict, convention=None) -> dict:
    """A run's median forecasts for the run page: {"hs": ["h0".."h3"],
    "models": {model: [(location, [cells])]}}, the stored horizons read as
    the hub's (app/core/horizons.py; `convention`: the one results.json
    recorded, else told from the keys), US first, values with thousands
    separators."""
    from app.core.horizons import HORIZONS, models_to_canonical
    canon = models_to_canonical(models or {}, convention)
    out = {}
    for model, locs in (canon or {}).items():
        if not isinstance(locs, dict):
            continue
        rows = []
        for loc, hz in locs.items():
            hz = hz if isinstance(hz, dict) else {}
            cells = []
            for h in HORIZONS:
                v = hz.get(h)
                v = v.get("0.5") if isinstance(v, dict) else v
                try:
                    cells.append(f"{float(v):,.0f}")
                except (TypeError, ValueError):
                    cells.append("")
            rows.append((str(loc), cells))
        rows.sort(key=lambda r: r[0] != "US")       # stable: US, then as stored
        out[model] = rows
    return {"hs": [f"h{h}" for h in HORIZONS], "models": out}


def console_phase() -> str:
    """What the console run is doing now (the Forecast tab's phase line);
    "" when idle."""
    return str(_status.get("phase") or "") if _status.get("running") else ""


templates.env.globals["validator_command"] = validator_command
templates.env.globals["run_supersession"] = run_supersession
templates.env.globals["median_table"] = median_table
templates.env.globals["console_phase"] = console_phase

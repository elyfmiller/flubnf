"""PRODUCTION: which run a forecast date's files come from
(app/ui/pipeline._archive_run, the Output page, the Storage panel).

One folder per as-of date, app/state/archive/<date>/, holds the run that
is that date's forecast. Beside its files:

  archive.json    {"run_id", "complete", "full", "modified",
                  "hub_names", "archived_utc"}: which run the folder
                  holds, whether that run was complete (run_complete:
                  every file it asked for written whole), whether it
                  covered the whole hub set (scope_of), whether it was
                  made with modified model settings, and whether its files
                  carry the hub names (null when it wrote none; written
                  by _archive_run; absent in
                  folders from before this record existed, which count as
                  complete; "modified" and "hub_names" absent in records
                  from before modified runs were archived: modified_of and
                  hub_named_of read the folder)

The rule (decision D12, 2026-12-01: the most complete run stands, the hub
names break ties, and a rerun on a few states never replaces a run on all
53). Only a run of both models that is not research is the date's
forecast: a one-model run (one_model) and a research run never are. Among
those, a later run replaces the one held unless the held run is ahead on
the first of these that differs:

  0. the hub's own files for the round match it (app/core/submitted, the
     submitted record: a run that matches every file the hub holds is
     ahead of one that matches a file, which is ahead of any other; not
     weighed while the hub holds no file for the round);
  1. it wrote a file, for the hub or, on an install with no hub names, an
     export (a run that wrote none never replaces one that did);
  2. it is real-time, made in the round's own week (a backtest of that
     week, a vintage run, never replaces it, and a real-time run replaces
     a backtest);
  3. it covers the whole hub set (scope_of: a state left out on the
     Forecast tab counts as covered), complete or not;
  4. it is complete (run_complete, file_complete);
  5. its files are for more models (members_of; weighed only when one
     run's models include the other's);
  6. it ran on this install's FluSight preset, the settings it sends
     (app/core/preset; not weighed on an install with none, nor once the
     hub holds a file for the round);
  7. its files carry the hub names, where the later run's carry the
     -modified names or, as exports, FluBNF's own (hub_named_of).

When none differs, the later run replaces it. choose() applies the rule to
the runs that wrote a file for a date, one model's folder at a time (the
Output page shows the chosen run's file per model; within one folder 1, 5
and 7 never differ, and 0 weighs that model's hub file); keep_reason()
applies it to the archive folder, and
held_after() to a date's runs in the order they ran (the run a week with
no archive folder stands by, on Output's Archived weeks). The order of
the runs does not change the answer: held_after() picks the newest of the
runs ahead of the others, as choose() does, so a backtest archived first
is replaced by the week's real-time run whatever their completeness (the
backtest-order hole of What's-next Now 2 is closed). A run's model
settings play no part beyond 6 and 7: a run made with modified settings is
archived by the same rule, its files under their own -modified names, and
its record says so (modified_of).
"""
from __future__ import annotations

import functools
import json
import os
import time
from pathlib import Path

RECORD = "archive.json"


def _read(p: Path):
    try:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) else None


def read_record(d: Path) -> dict | None:
    """The folder's archive.json, None when absent or unreadable."""
    return _read(Path(d) / RECORD)


def _write_json(p: Path, data: dict) -> None:
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
    os.replace(tmp, p)


def write_record(d: Path, run_id: str, complete: bool,
                 full: bool = True, modified: bool = False,
                 hub_names: bool | None = True) -> None:
    _write_json(Path(d) / RECORD, {"run_id": str(run_id),
                                   "complete": bool(complete),
                                   "full": bool(full),
                                   "modified": bool(modified),
                                   # None: the run wrote no file
                                   "hub_names": (None if hub_names is None
                                                 else bool(hub_names)),
                                   "archived_utc": time.time()})


def files_hub_named(d: Path):
    """Whether the files in a run's or an archive's folder carry the hub
    names: True when any submission CSV sits under a hub model's name (a
    retired one included), False when every one carries the -modified name
    (knobs.MODIFIED_SUFFIX) or the folder holds exports alone (an install
    with no hub names writes no other), None when it holds no file."""
    from app.core.custom_run import EXPORT_DIR
    from app.core.knobs import MODIFIED_SUFFIX
    dirs = {p.parent.name for p in Path(d).glob("submission/*/*.csv")}
    if not dirs:
        return (False if any(Path(d).glob(f"{EXPORT_DIR}/*/*.csv"))
                else None)
    return any(not n.endswith(MODIFIED_SUFFIX) for n in dirs)


def members_of(d: Path) -> set:
    """The hub model ids whose files a run's or an archive's folder holds,
    under any of their names (a -modified file and an export count for
    their model; submit.hub_model_id), so two runs' files compare alike.
    The filter without the Oracle step is no hub model: its export keeps
    its own name. Empty when it holds none."""
    from app.core.custom_run import EXPORT_DIR
    from app.core.knobs import MEMBERS, MODIFIED_SUFFIX
    from app.core.submit import hub_model_id
    out = set()
    for p in Path(d).glob("submission/*/*.csv"):
        n = p.parent.name
        out.add(n[:-len(MODIFIED_SUFFIX)] if n.endswith(MODIFIED_SUFFIX)
                else n)
    for p in Path(d).glob(f"{EXPORT_DIR}/*/*.csv"):
        m = _member(p.parent.name)
        out.add(hub_model_id(m) if m in MEMBERS else p.parent.name)
    return out


def hub_named_of(d: Path) -> bool | None:
    """Whether the run an archive folder holds wrote its files under the
    hub names: its record says so, and a record from before it did is read
    from the folder's own files (files_hub_named). None when it wrote no
    file: held to neither name (held_reason)."""
    rec = read_record(d) or {}
    if "hub_names" in rec:
        return None if rec["hub_names"] is None else bool(rec["hub_names"])
    return files_hub_named(d)


def modified_of(d: Path) -> bool:
    """Whether the run an archive folder holds was made with modified
    model settings: its record says so, and a record from before it did
    is read from the folder, where such a run's knobs.json travels with
    its files (every modified run writes one, a shipped run never)."""
    rec = read_record(d) or {}
    if "modified" in rec:
        return bool(rec["modified"])
    return (Path(d) / "knobs.json").is_file()


def full_scope(locations) -> bool:
    """Whether a run asked for the whole hub set: the 52 jurisdictions and
    US (national). A run on a few states is never the date's file while a
    whole-set run exists."""
    from app.core import us_national as _usn
    locs = list(locations or [])
    n = len(_usn.state_names(locs))
    return n >= 52 and len(locs) > n


def scope_of(spec) -> bool:
    """full_scope() of a run's spec (a RunSpec, its dict or its JSON), the
    states it left out on the Forecast tab (choice "omit" in
    extra["data_choices"], app/core/missing.py) counted as covered: a run
    that left a state out by choice still covers the whole hub set. True
    when unreadable or when it records no locations, as for records from
    before the rule."""
    from app.core.missing import choices_of
    from app.core.runs import _spec_dict
    d = _spec_dict(spec)
    locs = list(d.get("locations") or [])
    if not locs:
        return True
    left = [loc for loc, st in choices_of(d.get("extra")).items()
            if str((st or {}).get("choice")) == "omit" and loc not in locs]
    return full_scope(locs + left)


def one_model(spec) -> bool:
    """Whether a run's spec (a RunSpec, its dict or its JSON) asked for
    one model alone: such a run is never the date's forecast, neither in
    the archive nor on the Output page."""
    from app.core.runs import _spec_dict
    from app.core.submit import MODEL_ABBR
    return str(_spec_dict(spec).get("engine") or "all") in MODEL_ABBR


def export_member(model_dir: str) -> str:
    """The member key (knobs.MEMBERS) whose forecast a hub run's export
    folder holds, under FluBNF's own names (submit.OWN_IDS): the filter
    without the Oracle step is the filter's; "" for any other folder."""
    from app.core.knobs import MEMBERS
    from app.core.submit import MODIFIED_EXPORT, OWN_IDS, PLAIN
    m = next((m for m, own in OWN_IDS.items()
              if model_dir in (own, own + MODIFIED_EXPORT)), "")
    return MEMBERS[0] if m == PLAIN else m


def _member(model_dir: str) -> str:
    """The member (submit.file_member) whose file a run's folder of this
    name holds: a submission folder's under its hub name or its -modified
    one, an export's under FluBNF's own (submit.OWN_IDS); "" for any other
    folder."""
    from app.core.knobs import MEMBERS, MODIFIED_SUFFIX
    from app.core.submit import MODIFIED_EXPORT, OWN_IDS, hub_model_id
    for m, own in OWN_IDS.items():
        if model_dir in (own, own + MODIFIED_EXPORT):
            return m
    base = (model_dir[:-len(MODIFIED_SUFFIX)]
            if model_dir.endswith(MODIFIED_SUFFIX) else model_dir)
    return next((m for m in MEMBERS if hub_model_id(m) == base), "")


def file_locations(path) -> frozenset | None:
    """The location names a submission CSV holds, its codes read through
    the hub's locations table; None when it cannot be read. Each version
    of a file (its path, size and modification time) is read once."""
    try:
        st = Path(path).stat()
    except OSError:
        return None
    return _file_locations(str(path), st.st_size, st.st_mtime_ns)


@functools.lru_cache(maxsize=1024)
def _file_locations(path: str, _size: int, _mtime_ns: int):
    try:
        import pandas as pd
        from flubnf.settings import load_locations
        locs = load_locations()
        f2n = dict(zip(locs.location.astype(str).str.zfill(2),
                       locs.location_name))
        codes = pd.read_csv(path, dtype=str, usecols=["location"]).location
    except Exception:
        return None
    return frozenset(f2n.get(str(c).zfill(2), str(c)) for c in set(codes))


def file_complete(outcome: dict, model_dir: str, spec, path=None) -> bool:
    """Whether one run's file for one model is complete, judged by that
    file alone: no location was dropped from it (submission_dropped), no
    error refused it (submission_errors), no location in it lacks a
    horizon (submission_partial), and the mechanistic member's file at
    `path` holds every location the run asked for (a fit that failed
    leaves its location out of that file, which is then not complete; an
    unreadable file holds none; the national series counts under any of
    its spellings, us_national.is_us). Another file's problems do not
    count. With no `path` (the file is not at hand) the record alone
    decides."""
    from app.core.knobs import MEMBERS
    from app.core.submit import PLAIN
    o = outcome if isinstance(outcome, dict) else {}
    for key in ("submission_dropped", "submission_errors",
                "submission_partial"):
        if (o.get(key) or {}).get(model_dir):
            return False
    if path is None or _member(model_dir) not in (MEMBERS[0], PLAIN):
        return True
    from app.core.runs import _spec_dict
    from app.core.us_national import is_us

    def _name(x) -> str:
        return "US" if is_us(x) else str(x)
    want = {_name(x) for x in (_spec_dict(spec).get("locations") or [])}
    if not want:
        return True
    have = file_locations(path)
    return have is not None and want <= {_name(x) for x in have}


def run_complete(outcome: dict, spec, folder, status: str = "ok") -> bool:
    """Whether a run is complete, the one reading for the archive step and
    the Output page: it finished (status "ok", or "partial" for a failed
    fit or a contained step), applied the Oracle step where it asked for
    it, withheld no file, left no location without a cap or ceiling its
    settings ask for (tail_cap["unapplied"], tail_hist["unapplied"]),
    wrote a file for every model it asked for (under the hub name or the
    -modified one; the filter's export for a run without the step) and each
    of its files is complete by itself (file_complete). Whether such a run
    may be the week's is asked first, by its readers (one_model,
    runs.is_research)."""
    from app.core.custom_run import EXPORT_DIR
    from app.core.knobs import MEMBERS
    from app.core.oracle import wanted
    from app.core.runs import _spec_dict, oracle_applied
    from app.core.submit import PLAIN
    o = outcome if isinstance(outcome, dict) else {}
    d = _spec_dict(spec)
    extra = d.get("extra") if isinstance(d.get("extra"), dict) else {}
    asked = ([d["engine"]] if one_model(d) else list(MEMBERS))
    plain = not wanted(extra)
    # a record that does not say ("oracle" absent: from before the step was
    # recorded) is not held incomplete for it
    if status not in ("ok", "partial") or o.get("submission_withheld") \
            or (MEMBERS[0] in asked and not plain and "oracle" in o
                and not oracle_applied(o["oracle"])) \
            or any((o.get(k) or {}).get("unapplied")
                   for k in ("tail_cap", "tail_hist")):
        return False
    files = [p for sub in ("submission", EXPORT_DIR)
             for p in sorted(Path(folder).glob(f"{sub}/*/*.csv"))]
    # the member each folder's file is of: without the step the filter's own,
    # which no file under the member's hub name stands for, nor it for that
    want = {PLAIN if plain and m == MEMBERS[0] else m for m in asked}
    if not want <= {_member(p.parent.name) for p in files}:
        return False
    return all(file_complete(o, p.parent.name, spec, p) for p in files)


def realtime_of(spec) -> bool:
    """Whether a recorded spec (a RunSpec dict or its JSON) is a real-time
    run, made in its round's own week; True when unreadable or when it
    records no mode, as for records from before the mode existed."""
    try:
        d = json.loads(spec) if isinstance(spec, str) else dict(spec or {})
        return (d.get("extra") or {}).get("mode") != "vintage"
    except (ValueError, TypeError, AttributeError):
        return True


def _newest_last(c):
    """A candidate's place among its date's runs, oldest first: run ids
    sort by start time, to the second, and runs that started in the same
    second by "order", the ledger's (created_utc, rowid), as
    app/ui/shared._scan_results orders them, never by the id's random
    suffix."""
    rid = str(c.get("run_id") or "")
    return rid[:15], tuple(c.get("order") or (0.0, 0)), rid


def choose(candidates):
    """The candidate a date shows (the rule above, for one model's
    folder): those the submitted record ranks highest (all of them when it
    is silent), then among them the real-time runs (all of them when none
    is), those on the whole hub set (all of them when none is), the
    complete ones (all of them when none is), where the record is silent
    those on the FluSight preset (all of them when none is), the newest.
    Each candidate is a dict with "run_id", "complete", "full" and
    "realtime", and may carry "order" (_newest_last), "submitted"
    (submitted.rank for its folder; None or absent: the record is silent)
    and "preset" (preset.matches; None or absent: there is none). None for
    none."""
    cands = sorted(candidates or [], key=_newest_last)
    if not cands:
        return None
    ranks = [c.get("submitted") for c in cands
             if c.get("submitted") is not None]
    if ranks:
        cands = [c for c in cands if c.get("submitted") == max(ranks)]
    for key in ("realtime", "full", "complete"):
        cands = [c for c in cands if c.get(key, True)] or cands
    if not ranks:
        cands = [c for c in cands if c.get("preset")] or cands
    return cands[-1]


def held_after(candidates):
    """The candidate an archive folder would hold had each run been
    archived as it ran, oldest first (_newest_last): keep_reason's rule
    applied run by run (held_reason). Each candidate is a dict as choose()
    takes, with "hub_names" too, files_hub_named of its folder (None: a
    run that wrote no file), and may carry "members", members_of its
    folder, "submitted", submitted.rank of the whole run, and "preset",
    preset.matches of its spec. The answer does not depend on the order the
    runs ran in. None for none."""
    held = None
    for c in sorted(candidates or [], key=_newest_last):
        if not held_reason(held, c.get("complete", True),
                           c.get("full", True), c.get("realtime", True),
                           c.get("hub_names", True), c.get("members"),
                           c.get("submitted"), c.get("preset")):
            held = c
    return held


def full_of(d: Path, rec: dict | None = None) -> bool:
    """Whether the run an archive folder (or a run's workroot) holds
    covers the whole hub set, read from the spec its results.json records
    (scope_of, the archive step's own reading; a record written before
    that reading counted a state left out by choice as out of scope); the
    record's word when the folder records no spec, True when it has
    neither."""
    spec = (_read(Path(d) / "results.json") or {}).get("spec")
    if spec:
        return scope_of(spec)
    rec = read_record(d) if rec is None else rec
    return bool((rec or {}).get("full", True))


def held_of(d: Path) -> dict | None:
    """What keep_reason weighs of the run the archive in `d` holds, in a
    held_after candidate's keys; None for no folder. Its "submitted" is
    the submitted record's rank of that run for the folder's date."""
    from app.core import preset as _preset
    from app.core import submitted as _sub
    d = Path(d)
    if not d.is_dir():
        return None
    rec = read_record(d) or {}
    rid = str(rec.get("run_id") or "")
    spec = (_read(d / "results.json") or {}).get("spec", "")
    return {"run_id": rid,
            "complete": rec.get("complete", True),
            "full": full_of(d, rec),
            "realtime": realtime_of(spec),
            "preset": _preset.matches(spec),
            "hub_names": hub_named_of(d),
            "members": members_of(d),
            "submitted": _sub.rank(d.name, rid)}


def keep_reason(d: Path, complete: bool, full: bool = True,
                realtime: bool = True, hub_names: bool | None = True,
                members=None, submitted: int | None = None,
                preset: bool | None = None) -> str:
    """Why a new run must NOT replace the archive in `d` ("" when it may):
    held_reason for the run the folder holds (held_of)."""
    return held_reason(held_of(d), complete, full, realtime, hub_names,
                       members, submitted, preset)


def held_reason(held: dict | None, complete: bool, full: bool = True,
                realtime: bool = True, hub_names: bool | None = True,
                members=None, submitted: int | None = None,
                preset: bool | None = None) -> str:
    """Why a new run must NOT replace the `held` one (a held_after
    candidate; None for none, which any run replaces): the rule in the
    module docstring, item by item. The first item on which the two runs
    differ decides: the run ahead on it stays (the held one: its reason;
    the new one: ""). `submitted` is the submitted record's rank of the
    new run (submitted.rank), weighed only when it and the held run's are
    both given; `hub_names` is files_hub_named of the new run's
    folder (None: it wrote no file); `members` its members_of, not weighed
    when either side's is not given or neither run's models include the
    other's; `preset` its preset.matches, weighed only when both runs' are
    given and the hub holds no file for the round (no rank). "" when it
    may."""
    if not held:
        return ""
    rid = held.get("run_id") or ""
    tail = f" {rid}" if rid else ""
    had = held.get("submitted")
    if submitted is not None and had is not None and submitted != had:
        if submitted > had:
            return ""
        return (("the FluSight hub's files for this round match the "
                 "earlier run, so the archive kept it" if had == 2 else
                 "a FluSight hub file for this round matches the earlier "
                 "run, so the archive kept it") + tail)
    held_names = held.get("hub_names", True)
    if (hub_names is None) != (held_names is None):
        return "" if hub_names is not None else (
            "this run wrote no file, so the archive kept the "
            "files of the earlier run" + tail)
    if bool(realtime) != bool(held.get("realtime", True)):
        return "" if realtime else (
            "this run is a vintage run of a past week, so the archive "
            "kept the run made in that week" + tail)
    if bool(full) != bool(held.get("full", True)):
        return "" if full else (
            "this run covers part of the 53 locations, so the archive "
            "kept the earlier run on all 53" + tail)
    if bool(complete) != bool(held.get("complete", True)):
        return "" if complete else (
            "this run is not complete, so the archive kept the earlier "
            "complete run" + tail)
    had = held.get("members")
    if members is not None and had is not None:
        mine, theirs = set(members), set(had)
        if mine < theirs:
            lost = ", ".join(sorted(theirs - mine))
            return (f"this run wrote no file for {lost}, so the archive "
                    "kept the earlier run, which did" + tail)
        if mine > theirs:
            return ""
    had = held.get("preset")
    if (submitted is None and held.get("submitted") is None
            and preset is not None and had is not None
            and bool(preset) != bool(had)):
        return "" if preset else (
            "this run is not on your FluSight preset, so the archive kept "
            "the earlier run that is" + tail)
    if hub_names is False and held_names is True:
        return ("this run's files do not carry the hub names, so the "
                "archive kept the earlier run whose files do" + tail)
    return ""

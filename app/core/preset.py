"""The FluSight preset: the settings this install sends to FluSight.

Which settings a team submits is the team's choice, so it belongs to an
install, not to the code. It is in <state>/flusight_preset.json, beside the
install's hub names (install_ids.py):

    {"v": 1, "engine": "all", "locations": ["all"],
     "knobs": {key: the Model settings panel's value, as text},
     "from": "stored files" or "saved", "since": <UTC>,
     "earlier": [the ones it replaced, the newest first]}

"earlier" is a record only: nothing reads it back.

"knobs" holds every setting, at its default or not (keys()), so a default
that moves in a later version shows on the form as a change and never moves
what is sent.

The Forecast form opens on it (forecast_aids.opening_form), whatever ran
last. An install that already holds files under submit.HUB_IDS gets FIRST
recorded at its first start (ensure). Any other has none until the form's
"Save as FluSight preset" (save), and the form then opens on the last run's
settings and says so. An install whose record is not written yet reads as
it will be. A record that is there is never replaced at a start, nor one
that cannot be read (damaged).

A run records, as it starts, whether it is on the preset (matches): MARK in
its results.json, on an install with one. While the hub holds no file for
the round, a run that says it was stands for its week over one that does
not (archive_record.held_reason). The answer is the run's own for good: a
preset saved later changes nothing about the runs already made.
"""
from __future__ import annotations

import json
import os
import threading
import time
from datetime import date
from pathlib import Path

from app.core import knobs as K

NAME = "flusight_preset.json"
#: where a record came from
STORED, SAVED = "stored files", "saved"
#: a run's own answer in its results.json: true or false, and no key for a
#: run made on an install with no preset
MARK = "on_preset"

#: the settings changed from their defaults in run 20261227T110558-c53ec2
#: (round 2026-12-26): what the install that wrote files under
#: submit.HUB_IDS sends
FIRST = {"groundhog.trend_sd": 0.2, "oracle.narrow": 0.7,
         "oracle.stage_sd": 0.5, "oracle.w": 0.25, "output.tail_cap": 10.0,
         "output.tail_level": "larger", "output.tail_mode": "shrink",
         "pf.seed_denominator": "season_total_early"}

#: not part of a preset: the season's start follows the week, and a week's
#: decisions are made for that week
_NOT_KEPT = frozenset({"run.season_start"}) | K.DECISION_KEYS


def path() -> Path:
    from app.core import runs
    return Path(runs.APP_STATE) / NAME


def keys() -> frozenset:
    """The settings a preset holds: those of the Forecast form's panel."""
    return frozenset(k.key for k in K.REGISTRY if k.key not in _NOT_KEPT
                     and k.key not in K.LATER
                     and K.in_scope(k.key, "forecast"))


def _table(changed) -> dict:
    """Every setting as the panel holds it: `changed` ({key: value}) over
    the defaults."""
    values = {**K.defaults(), **changed}
    return {k: K._raw(K.BY_KEY[k], values[k]) for k in sorted(keys())}


def _values(rec) -> dict | None:
    """{"engine", "locations", "knobs"} of a record, None when it is not
    one."""
    if not isinstance(rec, dict) or not isinstance(rec.get("knobs"), dict) \
            or not isinstance(rec.get("locations"), list):
        return None
    known = keys()
    try:
        # a setting newer than the record is at its default; a value
        # edited in as a number or true/false reads as the panel writes it
        given = {k: v for k, v in rec["knobs"].items() if k in known}
        for k, v in given.items():      # true is a number to Python
            if not isinstance(v, (str, int, float)) or (
                    isinstance(v, bool) and K.BY_KEY[k].kind != "bool"):
                return None
        table = _table(K.parse({
            k: v if isinstance(v, str) else K._raw(K.BY_KEY[k], v)
            for k, v in given.items()}))
    except (K.KnobError, ValueError, TypeError):
        return None
    return {"engine": "all",
            "locations": [str(x) for x in rec["locations"]] or ["all"],
            "knobs": table}


def _first() -> dict | None:
    """The preset of an install with no record: FIRST where it holds files
    under submit.HUB_IDS (its names read from them, not typed)."""
    from app.core import install_ids
    from app.core.submit import HUB_IDS
    ids = install_ids.read()
    if ids is None or install_ids.typed() or \
            (ids["team"], ids["models"]) != (HUB_IDS["team"],
                                             dict(HUB_IDS["models"])):
        return None
    return {"engine": "all", "locations": ["all"], "knobs": _table(FIRST)}


#: the clock a record is dated by (a test sets its own)
_clock = time.time
#: one save at a time in this process
_LOCK = threading.Lock()


def _stored() -> dict | None:
    """The record as written; None for none, or one that cannot be read."""
    try:
        got = json.loads(path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return got if _values(got) is not None else None


def read() -> dict | None:
    """{"engine", "locations", "knobs"} of this install's preset; None for
    an install with none, or one that cannot be read."""
    return _values(_stored()) if path().exists() else _first()


def origin() -> tuple:
    """(STORED or SAVED, the day as YYYY-MM-DD) of the record, for the
    form's words; ("", "") without one."""
    got = _stored() or {}
    whence, day = got.get("from"), str(got.get("since") or "")[:10]
    try:
        date.fromisoformat(day)
    except ValueError:
        return "", ""
    return (whence, day) if whence in (STORED, SAVED) else ("", "")


def damaged() -> bool:
    """Whether there is a record that cannot be read."""
    return path().exists() and read() is None


def _write(rec: dict, whence: str) -> None:
    p, was = path(), _stored()
    old = was.get("earlier") if was else None
    old = ([{k: v for k, v in was.items() if k not in ("v", "earlier")},
            *(old if isinstance(old, list) else [])] if was else [])
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f"{NAME}.{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump({"v": 1, **rec, "from": whence, "since": time.strftime(
            "%Y-%m-%dT%H:%M:%SZ", time.gmtime(_clock())), "earlier": old},
            fh, indent=1)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, p)


def ensure() -> dict | None:
    """read(), and the record written for an install that has none and
    whose files answer for it (_first)."""
    if not path().exists():
        first = _first()
        if first is not None:
            _write(first, STORED)
    return read()


def save(changed, locations) -> dict:
    """Record a preset: `changed` the settings off their defaults ({key:
    value}, as knobs.resolve gives them), `locations` the form's pick. The
    one before it is kept beside it."""
    kept = keys()
    changed = K.parse({k: v if isinstance(v, str) else K._raw(K.BY_KEY[k], v)
                       for k, v in dict(changed).items() if k in kept})
    # the form posts US beside "all", which has it
    places = [str(x) for x in locations or ["all"]]
    new = {"engine": "all", "knobs": _table(changed),
           "locations": ["all"] if "all" in places else places}
    with _LOCK:
        if new != ensure():
            _write(new, SAVED)
    return read()


def matches(spec) -> bool | None:
    """Whether a run (its RunSpec, dict or JSON) is on this install's
    preset as it stands: both models with the Oracle step, and every
    setting that changes a model at the preset's value. An added output
    row, the locations and a state's own choice in Data issues do not
    count. None when there is no preset."""
    import dataclasses
    from app.core.oracle import wanted
    from app.core.runs import RunSpec, _spec_dict
    d = _spec_dict(spec)
    p = read()
    if p is None:
        return None
    if str(d.get("engine") or "all") != p["engine"] \
            or not wanted(d.get("extra")):
        return False
    # an older spec may lack a field a setting reads: RunSpec's defaults
    full = {f.name: f.default for f in dataclasses.fields(RunSpec)
            if f.default is not dataclasses.MISSING}
    full.update(d)
    try:
        for r in K.recorded(full):
            key = r["key"]
            if not r["applies"] or key in K.OPTIONAL_KEYS \
                    or key in K.DECISION_KEYS:
                continue
            if key not in p["knobs"]:
                if r["modified"]:       # a typed season start among them
                    return False
            elif K._raw(K.BY_KEY[key], r["value"]) != p["knobs"][key]:
                return False
    except (K.KnobError, ValueError, TypeError, KeyError):
        return False
    return True


def mark(spec) -> dict:
    """What a run starting now adds to its results.json: {MARK: bool}, or
    {} on an install with no preset. Never raises: a run is not stopped by
    its label."""
    try:
        got = matches(spec)
    except Exception:
        return {}
    return {} if got is None else {MARK: got}


def marked(results) -> bool:
    """Whether a run's results.json says it was on the preset."""
    return isinstance(results, dict) and results.get(MARK) is True

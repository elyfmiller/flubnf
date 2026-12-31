"""The FluSight preset: the settings this install sends to FluSight.

Which settings a team submits is the team's choice, so it belongs to an
install, not to the code. It is in <state>/flusight_preset.json, beside the
install's hub names (install_ids.py):

    {"v": 1, "engine": "all", "locations": ["all"],
     "knobs": {key: the Model settings panel's value, as text},
     "from": "stored files" or "saved", "since": <UTC>,
     "earlier": [the ones it replaced, the newest first]}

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

A run on the preset (matches) stands for its week over one on other
settings while the hub holds no file for the round
(archive_record.held_reason). The preset meant is the week's own, the last
one saved while the week was the newest (_of_week): a preset saved since
never changes which run stands for a week behind it.
"""
from __future__ import annotations

import json
import os
import time
from datetime import date, timedelta
from pathlib import Path

from app.core import knobs as K

NAME = "flusight_preset.json"
#: where a record came from
STORED, SAVED = "stored files", "saved"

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
        # a setting newer than the record is at its default
        table = _table(K.parse({k: v for k, v in rec["knobs"].items()
                                if k in known and isinstance(v, str)}))
    except (K.KnobError, ValueError):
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


#: the last record read: (its path, times and size) -> what it holds. The
#: pages that rank an install's runs ask once a run
_READ: dict = {}

#: the clock a record is dated by (a test sets its own)
_clock = time.time


def _day(rec=None) -> str:
    """The day (UTC) a record is from; today's with none given."""
    if rec is None:
        return time.strftime("%Y-%m-%d", time.gmtime(_clock()))
    return str(rec.get("since") or "")[:10]


def _records() -> list:
    """[(the day it is from, its values)], the newest first: the preset and
    the ones it replaced. Empty for an install with none, or with a record
    that cannot be read."""
    p = path()
    try:
        st = p.stat()
    except OSError:
        first = _first()
        return [(_day(), first)] if first else []
    key = (p, st.st_mtime_ns, st.st_size)
    if key not in _READ:
        try:
            got = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            got = None
        out = []
        if _values(got) is not None:
            old = got.get("earlier")
            out = [(_day(r), _values(r))
                   for r in [got, *(old if isinstance(old, list) else [])]
                   if _values(r) is not None]
        _READ.clear()
        _READ[key] = out
    return _READ[key]


def _copy(values: dict) -> dict:
    return {"engine": values["engine"],
            "locations": list(values["locations"]),
            "knobs": dict(values["knobs"])}


def read() -> dict | None:
    """{"engine", "locations", "knobs"} of this install's preset; None for
    an install with none, or one that cannot be read."""
    got = _records()
    return _copy(got[0][1]) if got else None


def _until(asof) -> str:
    """The day a week's data stops being the newest: the hub publishes a
    week's on the Wednesday after it, and the next week's seven days on.
    "" for no date."""
    try:
        return (date.fromisoformat(str(asof)[:10])
                + timedelta(days=11)).isoformat()
    except ValueError:
        return ""


def governs(asof) -> bool:
    """Whether a preset saved now is the one for a week: while no later
    week has data."""
    return _day() < _until(asof)


def _of_week(asof) -> dict | None:
    """The preset a week's runs are held to: the last one saved while that
    week was the newest, or before it. A preset saved later says nothing
    about the weeks already behind it."""
    end = _until(asof)
    return next((v for day, v in _records() if day < end), None)


def damaged() -> bool:
    """Whether there is a record that cannot be read."""
    return path().exists() and read() is None


def _write(rec: dict, whence: str) -> None:
    p = path()
    try:
        old = json.loads(p.read_text(encoding="utf-8"))
        old = [{k: v for k, v in old.items() if k not in ("v", "earlier")},
               *(old.get("earlier") or [])] if _values(old) else []
    except (OSError, ValueError):
        old = []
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
    new = {"engine": "all", "locations": list(locations or ["all"]),
           "knobs": _table(changed)}
    if new != ensure():
        _write(new, SAVED)
    return read()


def matches(spec) -> bool | None:
    """Whether a run (its RunSpec, dict or JSON) ran on this install's
    preset for its week (_of_week): both models with the Oracle step, and
    every setting that changes a model at the preset's value. An added
    output row and a week's own decisions do not count. None when there is
    no preset for the week."""
    import dataclasses
    from app.core.oracle import wanted
    from app.core.runs import RunSpec, _spec_dict
    d = _spec_dict(spec)
    p = _of_week(d.get("forecast_date"))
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

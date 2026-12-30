"""The observed weeks a model fitted, out of those a run read.

A run reads each location's reported weeks (results.json "observed"). A
model leaves some of the newest out: the run's `weeks_to_drop` newest rows,
and the weeks it treated as unreported (missing.aside_weeks: a week set
aside in the Data issues box, or one a missing-data rule flagged). Whatever
is worked out beside a forecast reads the weeks that forecast was fitted to:
the upper-tail cap's level, the historical ceiling, the output floor's rate,
and the latest count a change category is measured from. Charts draw every
reported week.

results.json names the weeks left out (KEY), and has no such key when a run
left none out."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Iterable, Mapping

from app.core import knobs
from app.core import missing as MS

#: results.json: {member: {location: [weeks]}}, oldest first
KEY = "weeks_left_out"


def split(rows, weeks_to_drop=0, weeks: Iterable = ()) -> tuple:
    """(kept, left): `rows` ([week, value] pairs, oldest first) a model
    fitted, and the weeks it left out: the newest `weeks_to_drop` rows, and
    those in `weeks`."""
    rows = list(rows or ())
    skip = {str(w)[:10] for w in weeks or ()}
    n = max(len(rows) - max(int(weeks_to_drop or 0), 0), 0)
    kept, left = [], []
    for i, r in enumerate(rows):
        if i < n and str(r[0])[:10] not in skip:
            kept.append(r)
        else:
            left.append(str(r[0])[:10])
    return kept, left


def values(rows, weeks_to_drop=0, weeks: Iterable = ()) -> list:
    """The values of the rows a model fitted, oldest first."""
    return [r[1] for r in split(rows, weeks_to_drop, weeks)[0]]


def latest(rows, weeks: Iterable = ()) -> tuple:
    """(value, words) of the newest row not in `weeks`; (None, "") when
    there is none. The words name its week when a newer one was reported and
    left out: "(Nov 28, the newest week used)"."""
    kept, left = split(rows, 0, weeks)
    if not kept:
        return None, ""
    week = str(kept[-1][0])[:10]
    if not any(w > week for w in left):
        return float(kept[-1][1]), ""
    try:
        d = date.fromisoformat(week)
        named = f"{d:%b} {d.day}"
    except ValueError:
        named = week
    return float(kept[-1][1]), f"({named}, the newest week used)"


def left_out(results, member: str) -> dict:
    """{location: [weeks]} a stored run's member left out (KEY); {} for a
    run that left none out or was stored before the key."""
    got = results.get(KEY) if isinstance(results, Mapping) else None
    mine = got.get(member) if isinstance(got, Mapping) else None
    return mine if isinstance(mine, Mapping) else {}


def by_member(obs, weeks_to_drop, outcome, scope=None) -> tuple:
    """(series, left_out) from a run's observed weeks ({location: [[week,
    value], ...]}, oldest first). series: {member: {location: [[week,
    value], ...]}}, each member's fitted weeks, the ones it left out being
    `weeks_to_drop` and its own flags in the run's `outcome`
    (missing.aside_weeks). left_out: {member: {location: [weeks]}}, oldest
    first, for the locations in `scope` ({member: locations}; None: all).
    A zero-anchor flag leaves no week out: it records how a member forecast
    from a newest week that reads 0, not a week it treated as unreported.
    With no choice, no rule and no weeks_to_drop left_out is empty and
    every member's series holds `obs`'s rows."""
    aside = MS.aside_weeks(outcome)
    series: dict = {}
    left_out: dict = {}
    for m in knobs.MEMBERS:
        mine = aside.get(m) or {}
        names = None if scope is None else set(scope.get(m) or ())
        series[m] = {}
        for loc, rows in (obs or {}).items():
            series[m][loc], left = split(rows, weeks_to_drop, mine.get(loc))
            if left and (names is None or loc in names):
                left_out.setdefault(m, {})[loc] = left
    return series, left_out


def filter_weeks(cells) -> dict:
    """{location: [weeks]} the filter's fits treated as unreported, from
    engines/pf.py prepare()'s cells."""
    m = knobs.MEMBERS[0]
    return MS.aside_weeks({"data_flags": {m: MS.cell_flags(
        cells if isinstance(cells, (list, tuple)) else [])}}).get(m) or {}


def filter_values(obs, weeks_to_drop, cells) -> dict:
    """{location: [value, ...]}: the observed weeks the filter's fits used,
    for the output floor's rate, which is applied before a run's own record
    of the weeks left out is made. `cells`: engines/pf.py prepare()'s, whose
    flags name those weeks, or the path of the cells.json it wrote; one
    that cannot be read leaves out none but `weeks_to_drop`."""
    if isinstance(cells, (str, Path)):
        try:
            cells = json.loads(Path(cells).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            cells = []
    aside = filter_weeks(cells)
    return {loc: values(rows, weeks_to_drop, aside.get(loc))
            for loc, rows in (obs or {}).items()}

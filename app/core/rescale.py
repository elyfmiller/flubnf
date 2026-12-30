"""PRODUCTION: the rescale to the newest report, as a run records and flags it.

The Liu-West filter's forecasting sample is multiplied, fit by fit, by the
newest report it fitted over its own median for that week (engines/pf.py
_pool). That is the as-of week, or an earlier one where the newest weeks were
dropped, set aside or not reported.
The forecast then starts from the report and keeps the filter's growth and
spread. The factor has no bound. One far from 1 says the report and the
filter disagree about the week, which a later revision of the report often
explains. This module records the factor of every location and says which
to look at before a file is sent; it moves no number. A run on the hub's data
or on an own dataset keeps it; replays, the two-strain member and the sandbox
do not.

The record (a run's outcome["rescale"]) is {"by_location": {member:
{location: entry}}}, an entry being {"reported": the newest week's value
the fits used, "weeks_back": how many weeks before the as-of that week is
(only when it is not the as-of week), "fitted": the filter's own median for
it (the median over the location's fits; None when no fit gave a number),
"factor": reported / fitted, "cells": [each fit's factor]}. A location that
was not rescaled (a newest week of 0, or a median of 0) has no "factor" and
no "cells".
"""
from __future__ import annotations

import math
from collections.abc import Mapping
from statistics import median

#: a factor outside this is flagged: the report under 0.8 of the filter's
#: own median, or more than a quarter over it (1.25 = 1 / 0.8)
BAND = (0.8, 1.25)
#: locations the results row names before "and N more"
NAMED = 6


def _short(v: float) -> float:
    """Two decimals from 1 up, four figures under it: a rate's median and a
    very small factor never round to 0."""
    v = float(v)
    return round(v, 2) if abs(v) >= 1 else float(f"{v:.4g}")


def _factor(r: float, m: float) -> float:
    return float(f"{r / m:.4g}")


def record(fits: Mapping) -> dict:
    """{location: entry} from {location: [(reported, fitted, applied,
    weeks_back)]}, one row per fit as engines/pf.py _pool gives them."""
    out = {}
    for loc, rows in fits.items():
        rows = [(float(r), float(m), a, int(k)) for r, m, a, k in rows]
        got = [x for x in rows if math.isfinite(x[1])]
        used = [x for x in got if x[2]]
        of = (used or got or rows)[0]
        e = {"reported": of[0]}
        if of[3]:
            e["weeks_back"] = of[3]
        mid = median(m for _, m, *_ in used or got) if got else None
        e["fitted"] = None if mid is None else _short(mid)
        if used:
            e["factor"] = _factor(of[0], mid)
            e["cells"] = [_factor(r, m) for r, m, *_ in used]
        out[loc] = e
    return out


def keep(outcome: dict, member: str, draws) -> None:
    """Put the record of the filter's rescale (engines/pf.py Draws) in a
    run's outcome. Contained: a failure costs the record
    ("rescale_error"), never the samples."""
    try:
        got = record(getattr(draws, "rescale", None) or {})
    except Exception as e:
        outcome["rescale_error"] = f"{type(e).__name__}: {e}"[:200]
        return
    if got:
        outcome["rescale"] = {"by_location": {member: got}}


def of(outcome) -> dict:
    """A run's record, {member: {location: entry}}; {} for a run without."""
    rec = outcome.get("rescale") if isinstance(outcome, Mapping) else None
    by = rec.get("by_location") if isinstance(rec, Mapping) else None
    return {m: d for m, d in by.items() if isinstance(d, Mapping)} \
        if isinstance(by, Mapping) else {}


def _outside(f: float) -> bool:
    return f < BAND[0] or f > BAND[1]


def outside(by_location: Mapping) -> list:
    """[(location, entry)] whose factor is outside BAND, the farthest from
    1 first (0.5 is as far as 2)."""
    got = [(loc, e) for loc, e in (by_location or {}).items()
           if isinstance(e, Mapping) and e.get("factor") is not None
           and _outside(float(e["factor"]))]

    def far(f: float) -> float:
        return max(f, 1 / f) if f > 0 else math.inf
    return sorted(got, key=lambda x: (-far(float(x[1]["factor"])), x[0]))


def cells_outside(by_location: Mapping) -> tuple:
    """(fits outside BAND, fits rescaled)."""
    fs = [float(f) for e in (by_location or {}).values()
          for f in (e.get("cells") or ())]
    return sum(map(_outside, fs)), len(fs)


def _count(v: float) -> str:
    """A report or a median in words: whole at 100 or more, and as given
    (three figures) below it, so a rate keeps its decimals."""
    v = float(v)
    return f"{v:,.0f}" if abs(v) >= 100 else f"{v:.3g}"


def words(entry: Mapping) -> str:
    """One flagged location's factor in words: "multiplied by 0.46: the
    newest report is 17, the filter's own median for that week 37". Where
    the fits ended earlier, "the newest report fitted (2 weeks before the
    as-of) is 17"."""
    k = int(entry.get("weeks_back") or 0)
    which = "the newest report" + (
        f" fitted ({k} week{'s' if k != 1 else ''} before the as-of)"
        if k else "")
    return (f"multiplied by {_times(entry['factor'])}: {which} is "
            f"{_count(entry['reported'])}, the filter's own median for that "
            f"week {_count(entry['fitted'])}")


def _times(f: float) -> str:
    """A factor as the pages print it: two decimals, or two figures under
    0.1."""
    f = float(f)
    return f"{f:.2f}" if f >= 0.1 else f"{f:.2g}"


def line(by_location: Mapping) -> str:
    """One model's rescale in a line: "4 of 53 locations outside 0.8 to
    1.25: Idaho 0.46, West Virginia 0.58"; "" for a record with no factor."""
    n = sum(1 for e in (by_location or {}).values()
            if e.get("factor") is not None)
    if not n:
        return ""
    out = outside(by_location)
    of = f"{n} location{'s' if n != 1 else ''}"
    band = f"{BAND[0]:g} to {BAND[1]:g}"
    if not out:
        return f"none of {of} outside {band}"
    named = ", ".join(f"{loc} {_times(e['factor'])}"
                      for loc, e in out[:NAMED])
    more = len(out) - NAMED
    return (f"{len(out)} of {of} outside {band}: {named}"
            + (f" and {more} more" if more > 0 else ""))

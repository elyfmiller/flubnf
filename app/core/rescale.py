"""PRODUCTION: the rescale to the newest report, as a run records and flags it.

The Liu-West filter's draws are multiplied, fit by fit, by the newest
report over the filter's own median for that week (engines/pf.py _pool).
The forecast then starts from the report and keeps the filter's growth and
spread. The factor has no bound. One far from 1 says the report and the
filter disagree about the week, which a later revision of the report often
explains. This module records the factor of every location and says which
to look at before a file is sent; it moves no number.

The record (a run's outcome["rescale"]) is {"by_location": {member:
{location: entry}}}, an entry being {"reported": the newest week's value
the fits used, "fitted": the filter's own median for it (the middle one of
the location's fits), "factor": reported / fitted, "cells": [each fit's
factor]}. A location whose draws were not rescaled (a newest week of 0, or
a median of 0) has no "factor" and no "cells".
"""
from __future__ import annotations

from collections.abc import Mapping
from statistics import median

#: a factor outside this is flagged: the report under 0.8 of the filter's
#: own median, or more than a quarter over it (1.25 = 1 / 0.8)
BAND = (0.8, 1.25)
#: locations the results row names before "and N more"
NAMED = 6


def record(fits: Mapping) -> dict:
    """{location: entry} from {location: [(reported, fitted, applied)]},
    one triple per fit as engines/pf.py _pool gives them."""
    out = {}
    for loc, rows in fits.items():
        used = [(r, m) for r, m, applied in rows if applied]
        if not used:
            out[loc] = {"reported": float(rows[0][0]),
                        "fitted": round(median(m for _, m, _ in rows), 2)}
            continue
        mid = median(m for _, m in used)
        out[loc] = {"reported": float(used[0][0]), "fitted": round(mid, 2),
                    "factor": round(used[0][0] / mid, 4),
                    "cells": [round(r / m, 4) for r, m in used]}
    return out


def keep(outcome: dict, member: str, draws) -> None:
    """Put the record of the filter's draws (engines/pf.py Draws) in a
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
           if isinstance(e, Mapping) and e.get("factor")
           and _outside(float(e["factor"]))]
    return sorted(got, key=lambda x: (-max(float(x[1]["factor"]),
                                           1 / float(x[1]["factor"])), x[0]))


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
    newest report is 17, the filter's own median for that week 37"."""
    return (f"multiplied by {float(entry['factor']):.2f}: the newest report "
            f"is {_count(entry['reported'])}, the filter's own median for "
            f"that week {_count(entry['fitted'])}")


def line(by_location: Mapping) -> str:
    """One model's rescale in a line: "4 of 53 locations outside 0.8 to
    1.25: Idaho 0.46, West Virginia 0.58"; "" for a record with no factor."""
    n = sum(1 for e in (by_location or {}).values() if e.get("factor"))
    if not n:
        return ""
    out = outside(by_location)
    of = f"{n} location{'s' if n != 1 else ''}"
    band = f"{BAND[0]:g} to {BAND[1]:g}"
    if not out:
        return f"none of {of} outside {band}"
    named = ", ".join(f"{loc} {float(e['factor']):.2f}"
                      for loc, e in out[:NAMED])
    more = len(out) - NAMED
    return (f"{len(out)} of {of} outside {band}: {named}"
            + (f" and {more} more" if more > 0 else ""))

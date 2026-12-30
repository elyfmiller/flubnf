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
from typing import Iterable, Mapping, NamedTuple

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


def behind(week, asof) -> int:
    """Whole weeks from `week` to `asof` (ISO dates); 0 when it is not
    earlier or either does not read."""
    try:
        gap = (date.fromisoformat(str(asof)[:10])
               - date.fromisoformat(str(week)[:10])).days
    except ValueError:
        return 0
    return max(gap // 7, 0)


class Basis(NamedTuple):
    """The count a change category is measured from: a model's newest used
    week, `behind` whole weeks before the run's as-of week. The week the
    maps show is one after the as-of, so the change is over `weeks` weeks,
    one unless that model left the newest out (or it was not reported). The
    hub judges a longer change against wider cuts, one set for each of its
    horizons (categorical.RATE_CUTS), so a change over two weeks is judged
    at `horizon` 1; past its longest, four weeks, at that one's."""
    value: float | None
    week: str = ""
    behind: int = 0

    @property
    def weeks(self) -> int:
        return self.behind + 1

    @property
    def horizon(self) -> int:
        return min(self.behind, 3)

    @property
    def span(self) -> dict:
        """What a map card keeps of a change over more than one week
        (span_note reads it); {} for one week."""
        return {"weeks": self.weeks, "since": self.week} if self.behind else {}

    @property
    def words(self) -> str:
        """A hover's lines for it (HTML; numbers and a date, nothing to
        escape)."""
        if not self.behind:
            return f"latest: {self.value:,.0f}"
        return (f"newest week used: {self.value:,.0f} ({named(self.week)})"
                f"<br>change over {self.weeks} weeks")


def named(week) -> str:
    """"Dec 28" for an ISO date; what it was given otherwise."""
    try:
        d = date.fromisoformat(str(week)[:10])
    except ValueError:
        return str(week)
    return f"{d:%b} {d.day}"


def basis(rows, weeks: Iterable, asof) -> Basis:
    """The Basis of a model that left `weeks` of `rows` out of its fit; its
    value is None when it used none of them."""
    kept = split(rows, 0, weeks)[0]
    if not kept:
        return Basis(None)
    week = str(kept[-1][0])[:10]
    return Basis(float(kept[-1][1]), week, behind(week, asof))


def span_note(cards_by_model: Mapping, short: Mapping) -> str:
    """The line under an outlook map with changes over more than one week
    ("weeks" on a card, set only then); "" when it has none. `short`:
    {model: name}."""
    spans: dict = {}                     # {(name, weeks): [models]}
    shown: dict = {}                     # {name: models with a category}
    for m, cards in (cards_by_model or {}).items():
        for c in (cards or {}).values():
            if not (isinstance(c, dict) and c.get("probs")):
                continue
            name = str(c.get("name") or c.get("abbr") or "")
            shown.setdefault(name, []).append(m)
            if c.get("weeks"):
                spans.setdefault((name, int(c["weeks"])), []).append(m)
    if not spans:
        return ""
    why = "the newest week was left out of the fit or not reported"
    lengths = {n for _, n in spans}
    if len(lengths) == 1 and all(
            (name, n) in spans and len(spans[name, n]) == len(ms)
            for n in lengths for name, ms in shown.items()):
        return f"Changes here are over {lengths.pop()} weeks: {why}."
    each = [f"{name} ({n} weeks" + (
                "" if len(ms) == len(shown[name])
                else ", " + " and ".join(short.get(m, m) for m in ms)) + ")"
            for (name, n), ms in sorted(spans.items())]
    return (f"Changes over more than one week, because {why}: "
            + ", ".join(each) + ".")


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
        series[m], left = one_member(obs, weeks_to_drop, aside.get(m),
                                     None if scope is None
                                     else scope.get(m) or ())
        if left:
            left_out[m] = left
    return series, left_out


def one_member(obs, weeks_to_drop, aside, names=None) -> tuple:
    """by_member for one model, whose flags name the weeks `aside`
    ({location: weeks}): ({location: [[week, value], ...]}, {location:
    [weeks]}), the second for the locations in `names` (None: all)."""
    names = None if names is None else set(names)
    series, left_out = {}, {}
    for loc, rows in (obs or {}).items():
        series[loc], left = split(rows, weeks_to_drop,
                                  (aside or {}).get(loc))
        if left and (names is None or loc in names):
            left_out[loc] = left
    return series, left_out


def read_cells(path) -> list:
    """engines/pf.py prepare()'s cells.json; [] when it cannot be read."""
    try:
        got = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return got if isinstance(got, list) else []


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
        cells = read_cells(cells)
    aside = filter_weeks(cells)
    return {loc: values(rows, weeks_to_drop, aside.get(loc))
            for loc, rows in (obs or {}).items()}

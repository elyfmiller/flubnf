"""A file with several series per week and group, told apart by a column
the reader has no use for: a hub's extra task id, such as age_group beside
location. A dataset holds one series per week and group, so one value of
that column is chosen, as one target is.

The column is found, not declared: some group's rows repeat week after
week, and its values tell the repeats apart. Two such columns (age_group
and sex) are read as one choice of a pair ("0-4, female"). A stray repeated
row is a duplicate and is reported as one, before or after the choice. What
the choice leaves out (groups and newest weeks it has no row for) is said."""
from __future__ import annotations

import itertools
import re
from collections import Counter

from .parsing import parse_date
from .report import _examples

#: a column with more values than this is no such column (an id, a note)
MAX_VALUES = 60
#: a column of dates may hold more: 40 years of weeks
MAX_DATES = 2100
#: more choices than this are not offered (two crossed columns)
MAX_CHOICES = 300
#: the weeks one group must repeat before a choice is asked for (all of a
#: shorter file's): fewer are duplicate rows
REPEATED = 3
#: values that mean everyone, whose population is the whole location's
WHOLE = ("all", "all ages", "total", "overall", "combined", "0-130")
#: a hub file's own columns (model output), which an extra column of the
#: same name cannot join
HUB_COLUMNS = ("reference_date", "target", "horizon", "target_end_date",
               "target_group", "location", "output_type", "output_type_id",
               "value")
#: an age range a spreadsheet turned into a date: 1-4 -> 4-Jan, 1-49 -> Jan-49
_AS_DATE = re.compile(r"(?i)\d{1,2}-(?:jan|feb|mar|apr|may|jun|jul|aug|sep|"
                      r"oct|nov|dec)|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|"
                      r"oct|nov|dec)-\d{2}")


class Rest:
    """The cells of the columns no role took, one tuple per row, equal
    tuples kept once. A value is spelled as its first row spells it ("All",
    then "all"). A column past MAX_VALUES values is dropped, unless they
    are all dates (MAX_DATES): whether it splits a week's rows is asked of
    it, never which date to read."""

    def __init__(self, header, used):
        self.at = [i for i, h in enumerate(header) if h and i not in used]
        self.names = [header[i] for i in self.at]
        self.values = [{} for _ in self.at]
        self._seen = {}

    def of(self, row) -> tuple:
        got = []
        for j, i in enumerate(self.at):
            v = row[i].strip() if i < len(row) else ""
            seen = self.values[j]
            k = v.casefold()
            if seen is not None and k not in seen:
                seen[k] = v
                n = len(seen)
                if n > MAX_VALUES and (n > MAX_DATES or not (
                        self.dates(j) if n == MAX_VALUES + 1
                        else not v or parse_date(v)[0])):
                    self.values[j] = seen = None
            got.append(seen[k] if seen is not None else "")
        got = tuple(got)
        return self._seen.setdefault(got, got)

    def dates(self, j) -> bool:
        """Whether a column's values are two or more dates."""
        held = [v for v in self.values[j] or {} if v]
        return len(held) > 1 and all(parse_date(v)[0] for v in held)


def _natural(label: str) -> list:
    """Sorts "5-17" before "18-49"."""
    return [(0, int(x), "") if x.isdigit() else (1, 0, x.casefold())
            for x in re.split(r"(\d+)", label) if x]


def _label(values, sep: str = ", ") -> str:
    return sep.join(v or "(blank)" for v in values)


def _choices(raw_rows, use) -> dict:
    """{label: the values of the columns ``use``}, each label once."""
    held = {}
    for v in dict.fromkeys(tuple(r["_rest"][j] for j in use)
                           for _, r in raw_rows):
        label = _label(v)
        held[label if label not in held else _label(v, " / ")] = v
    return held


def _named(held, part):
    """The label of ``held`` that ``part`` names, letter case aside."""
    if part in held:
        return part
    return next((k for k in held if k.casefold() == part.casefold()), None)


def _key(r) -> tuple:
    return (r.get("as_of", "").strip(), r["group"].strip().casefold(),
            r["date"].strip())


def _telling(raw_rows, rest, need: int = REPEATED) -> list:
    """The columns, by their place in ``rest``, that tell the rows of one
    week and group apart: as few as do it, a column of dates or numbers left
    out first and the file's first ones kept. [] when no group repeats
    ``need`` weeks (all of a shorter file's), or no column splits them."""
    keys = [_key(r) for _, r in raw_rows]
    times = Counter(keys)
    rows = [(k, r["_rest"]) for k, (_, r) in zip(keys, raw_rows)
            if times[k] > 1]
    need = min(need, len({k[2] for k in keys}))

    def left(js) -> Counter:
        """The rows of each group that still repeat a week, told apart by
        the columns ``js``."""
        seen, out = set(), Counter()
        for k, v in rows:
            t = (k, tuple(v[j] for j in js))
            if t in seen:
                out[k[1]] += 1
            seen.add(t)
        return out
    if max(left(()).values(), default=0) < need:
        return []
    # a column with a value of its own on every row numbers the rows
    use = [j for j in range(len(rest.at)) if rest.values[j]
           and len({v[j] for _, v in rows}) > 1
           and (need == 1
                or len({r["_rest"][j] for _, r in raw_rows}) < len(raw_rows))]
    split = {}
    for k, v in rows:
        split.setdefault(k, set()).add(tuple(v[j] for j in use))
    if 2 * sum(len(s) > 1 for s in split.values()) <= len(split):
        return []

    def number(j):
        return all(re.fullmatch(r"[\d.]*", v) for v in rest.values[j])
    least = left(use)
    for j in sorted(use, key=lambda j: (not rest.dates(j), not number(j),
                                        -j)):
        less = [k for k in use if k != j]
        if less and all(n - least[g] < need for g, n in left(less).items()):
            use = less
    return use


def _with_constants(raw_rows, rest, use, part) -> list:
    """``use``, or it and one or two columns of one value where only those
    name ``part``: the files after one read for "65+, male" may hold men
    alone, or that pair alone."""
    one = [j for j in range(len(rest.at)) if j not in use
           and len(rest.values[j] or ()) == 1
           and _label(rest.values[j].values()).casefold() in part.casefold()]
    for n in (0, 1, 2):
        for more in itertools.combinations(one, n):
            js = sorted([*use, *more])
            if js and _named(_choices(raw_rows, js), part) is not None:
                return js
    return use


def _left_out(rep, raw_rows, kept, what: str) -> None:
    """Notices of what a choice leaves out: groups with no row for it, and
    groups whose newest or oldest week it does not reach."""
    names, day = {}, {}
    ends, mine = {}, {}                 # {group: (oldest, newest week)}
    for rows, to in ((raw_rows, ends), (kept, mine)):
        for _, r in rows:
            g = r["group"].strip()
            k = g.casefold()
            names.setdefault(k, g)
            text = r["date"].strip()
            if text not in day:
                day[text] = parse_date(text)[0]
            d = day[text]
            if d:
                a, b = to.get(k, (d, d))
                to[k] = (min(a, d), max(b, d))
    held = {r["group"].strip().casefold() for _, r in kept}
    gone = [names[k] for k in names if k not in held]
    if gone:
        rep.warnings.append(
            f"{len(gone)} of the file's {len(names)} groups "
            f"{'has' if len(gone) == 1 else 'have'} no rows for {what} and "
            f"{'is' if len(gone) == 1 else 'are'} left out: "
            f"{_examples(gone)}{' ...' if len(gone) > 3 else '.'}")
    for i, says, goes in ((1, "ends before the file's newest", "goes on"),
                          (0, "starts after the file's oldest", "goes back")):
        short = [k for k in mine if mine[k][i] != ends[k][i]]
        if short:
            eg = max(short, key=lambda k: abs(ends[k][i] - mine[k][i]))
            rep.warnings.append(
                f"{what} {says} week in {len(short)} "
                f"group{'' if len(short) == 1 else 's'} (e.g., {names[eg]}: "
                f"{mine[eg][i]}, where the file {goes} to {ends[eg][i]}).")


def choose_part(rep, raw_rows: list, cols: dict, part):
    """The rows of one value of the telling column(s), or None with the
    problem recorded: a choice to make (part_required), or a ``part`` the
    file does not hold (part_unknown). Rows with nothing to choose are
    returned as they are, and ``cols["_apart"]`` lists the columns that
    differ between the few that repeat, for the duplicates' message. The
    report's ``parts`` lists the choices and ``part`` keeps the one made:
    {"columns", "values", "label"}; a value chosen that is the file's only
    one is kept too, so its hub files hold the column."""
    rest = cols.get("_rest")
    if not rest or not raw_rows:
        if part is not None:
            rep.add("part_unknown", f"{part!r} was chosen, but the file has "
                    "one series per week and group.")
            return None
        return raw_rows
    use = _telling(raw_rows, rest)
    dated = [j for j in use if rest.dates(j)]
    if dated and part is None and "as_of" not in cols:
        name = rest.names[dated[0]]
        rep.add("as_of_unnamed", f"Rows of one week and group differ in "
                f"{name}, a date. If it is the day the values were "
                "reported, name that column as_of in the file; if not, keep "
                "the rows of one of its dates.")
        return None
    few = [] if use else _telling(raw_rows, rest, 1)
    if part is not None:
        use = _with_constants(raw_rows, rest, use or few, part)
    elif few:
        cols["_apart"] = [rest.names[j] for j in few]
    if not use:
        if part is not None:
            rep.add("part_unknown", f"{part!r} was chosen, but the file has "
                    "one series per week and group.")
            return None
        return raw_rows
    names = [rest.names[j] for j in use]
    column = " and ".join(names)
    held = _choices(raw_rows, use)
    if part is None and len(held) > MAX_CHOICES:
        cols["_apart"] = names
        return raw_rows
    rep.parts = sorted(held, key=_natural)
    rep.part_column = column
    left = [n for n in rest.names if n not in names]
    rep.warnings = [
        w if not w.startswith("Ignored column(s): ") else
        f"Ignored column(s): {', '.join(left)}." for w in rep.warnings
        if left or not w.startswith("Ignored column(s): ")]
    odd = [v for v in dict.fromkeys(x for vs in held.values() for x in vs)
           if _AS_DATE.fullmatch(v)]
    if odd:
        rep.warnings.append(
            f"{column} holds {_examples(odd)}: a range such as 1-4 that a "
            "spreadsheet turned into a date reads like this.")
    if part is None:
        shown = rep.parts[:12]
        rep.add("part_required", f"The file holds {len(held)} values of "
                f"{column} ({', '.join(shown)}"
                + (f" and {len(held) - 12} more" if len(held) > 12 else "")
                + ") for a week and group; choose one.")
        return None
    asked, part = part, _named(held, part)
    if part is None:
        rep.add("part_unknown", f"{column} {asked!r} is not in the file. It "
                f"holds: {', '.join(rep.parts[:12])}"
                + (f" and {len(held) - 12} more" if len(held) > 12 else "")
                + ".")
        return None
    rep.part = {"columns": names, "values": list(held[part]), "label": part}
    what = f"{column} {part}"
    if "population" in rep.places.get("gave", ()) \
            and part.casefold() not in WHOLE:
        rep.warnings.append(
            f"The populations from {rep.places['filename']} are whole "
            f"locations', not those of {what} alone.")
    taken = [n for n in names if n.strip().casefold() in HUB_COLUMNS]
    if taken:
        rep.warnings.append(
            f"{', '.join(taken)} is also a hub forecast file's own column, "
            "so files made for a hub leave this one out.")
    kept = [(ln, r) for ln, r in raw_rows
            if tuple(r["_rest"][j] for j in use) == held[part]]
    _left_out(rep, raw_rows, kept, what)
    return kept

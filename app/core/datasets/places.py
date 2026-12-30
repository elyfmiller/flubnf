"""The names and populations of a dataset's locations, given apart from its
values: a hub's auxiliary-data/locations.csv.

A hubverse time series holds codes ('06') and no population, which the
Liu-West filter needs; hubs keep both in one table beside it. read_places()
reads such a table, and validate(places=) adds what the data file lacks, by
the location each row names, before any other check runs: the file then reads
as if it had held a location_name and a population column itself. What the
file does hold is never replaced.

  * the location: the data file's own words, looked up in the table's
    location, abbreviation or location_name column, in that order, letter
    case aside ('6' finds '06' when no other code is that number). One on
    two rows that differ is refused: a table by year or by age group.
  * the population: a whole number, for every location of the data file,
    else the upload is refused with the ones that have none. One that could
    be read two ways (250.000) is never guessed at.
  * the name: used where it is a name a group may have and no other
    location of the file has it; the code stays otherwise.

places_of() is the table a stored dataset was given, so that next week's
file under the same name needs none: a location new in it has no
population, which a notice says, and the filter waits for a table that
holds it."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from collections import Counter
from dataclasses import dataclass, field

from .checks import RESERVED_NAMES, group_name_ok, is_national_name
from .parsing import (
    _EITHER,
    _norm_header,
    _norm_name,
    _num,
    _text,
    detect_encoding,
    not_text,
    number_style,
    sniff_delimiter,
)
from .report import DatasetError, Problem, Report, _examples, _vis

#: a locations table is small: the US counties are 3,000 rows
PLACES_BYTES = 5_000_000
#: headers (as _norm_header writes them) of the location, in the order they
#: are looked up, of its name, and of its population; with neither of these
#: last two, one header like 'Population 2023' or 'Total population'
KEYS = ("location", "locationcode", "code", "fips", "abbreviation",
        "locationname", "name")
NAMES = ("locationname", "name")
POPULATION = ("population", "pop")
_POPULATION_LIKE = re.compile(
    r"(total)?population(estimate|size|total)?(\d{4})?")
#: a spelling two rows share with other names or populations: whose it is,
#: the table does not say
TWICE = object()


@dataclass
class Places:
    """A locations table: ``rows`` [(the ways a location is written, its
    name, its population or None, that cell's text when it is no
    population)], the ``filename`` it came from, whether it has a
    ``population`` column, and whether it was ``kept`` from an earlier file
    rather than given."""
    filename: str
    rows: list = field(default_factory=list)
    population: bool = True
    kept: bool = False

    def __post_init__(self):
        self._at = {}
        # the first column that knows a spelling wins
        for k in range(max((len(r[0]) for r in self.rows), default=0)):
            here = {}
            for words, *hit in self.rows:
                if k < len(words) and words[k]:
                    w, hit = words[k].casefold(), tuple(hit)
                    if here.setdefault(w, hit) != hit:
                        here[w] = TWICE
            for w, hit in here.items():
                self._at.setdefault(w, hit)
        bare = {}
        for w, hit in self._at.items():
            if w.isdigit():
                bare.setdefault(w.lstrip("0") or "0", []).append(hit)
        # a kept table was made for other rows: its codes as they are
        self._bare = {} if self.kept else {
            w: hits[0] for w, hits in bare.items() if len(hits) == 1}

    def find(self, key: str):
        """(name, population or None, that cell's text when it is no
        population) of a location as a data file writes it; TWICE; or None
        for one the table does not hold."""
        k = _text(key).casefold()
        hit = self._at.get(k)
        if hit is None and k.isdigit():
            hit = self._bare.get(k.lstrip("0") or "0")
        return hit


def _bad(message: str, filename: str) -> DatasetError:
    p = Problem("places_file", f"The locations file ({filename}) {message}")
    rep = Report()
    rep.problems.append(p)
    return DatasetError(p.message, [p], rep)


def read_places(source, filename: str) -> Places:
    """A locations table from an open binary file or bytes; DatasetError,
    whose report says why, for one that cannot be read as such."""
    raw = (source if isinstance(source, bytes)
           else source.read(PLACES_BYTES + 1))
    if len(raw) > PLACES_BYTES:
        raise _bad(f"is larger than {PLACES_BYTES // 1_000_000} MB, so it is no "
                   "table of locations.", filename)
    said = not_text(raw[:4096])
    if said:
        raise _bad("is not text: give it as a CSV.", filename)
    try:
        text = raw.decode(detect_encoding(raw[:4096]))
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")
    lines = text.splitlines(keepends=True)
    delim = sniff_delimiter(lines[:50])
    try:
        rows = [r for r in csv.reader(io.StringIO(text, newline=""),
                                      delimiter=delim)
                if any(c.strip() for c in r)]
    except csv.Error as e:
        raise _bad(f"is not a readable CSV: {e}.", filename) from e
    if len(rows) < 2:
        raise _bad("holds no rows under its header.", filename)
    said = [h.strip() for h in rows[0]]
    head = [_norm_header(h) for h in rows[0]]
    keys = [head.index(k) for k in KEYS if k in head]
    names = [head.index(k) for k in NAMES if k in head]
    pops = ([i for i, h in enumerate(head) if h in POPULATION]
            or [i for i, h in enumerate(head) if _POPULATION_LIKE.fullmatch(h)])
    if not keys or not (names or pops):
        raise _bad("needs a location column and a population or a "
                   "location_name column. Found: "
                   f"{', '.join(h for h in said if h)}.", filename)
    for same in (pops, *([i for i, h in enumerate(head) if h == k]
                         for k in KEYS)):
        if len(same) > 1:
            raise _bad(f"has {len(same)} columns that could be the same one: "
                       f"{', '.join(said[i] for i in same)}. Keep one.",
                       filename)
    # a number split in two by its own comma: past the last column
    split = [r for r in rows[1:]
             if any(c.strip() for c in r[len(head):])]
    at = pops[0] if pops else None

    def cell(r, i):
        return _text(r[i]) if i < len(r) else ""
    if split:
        raise _bad(f"has {len(split)} row(s) that a comma inside a number or "
                   "a name splits (e.g., "
                   f"{_vis(delim.join(split[0]))[:60]}). Write 5,024,279 as "
                   '"5,024,279" or 5024279.', filename)
    if pops and delim == "," and at + 1 < len(head):
        # or into the column after it, in rows that end early: read as two
        # columns only where that column holds something of its own
        halves = [r for r in rows[1:] if re.fullmatch(r"\d{1,3}", cell(r, at))
                  and re.fullmatch(r"\d{3}", cell(r, at + 1))]
        if halves and not any(cell(r, at + 1) for r in rows[1:]
                              if r not in halves):
            a, b = cell(halves[0], at), cell(halves[0], at + 1)
            raise _bad(f"reads two ways: {a},{b} could be one population or "
                       f"{a} and the {said[at + 1] or 'unnamed'} {b}. Write "
                       f"populations without separators, {a}{b}, or put "
                       f"{said[at]} last if they are two columns.", filename)
    style, why = (number_style([cell(r, at) for r in rows[1:]], delim)
                  if pops else ("plain", ""))
    if style is None:
        raise _bad(f"writes its populations in a way that reads two ways: "
                   f"{why}. Write them as whole numbers, 5024279.", filename)
    # 250.000 is 250 or 250000: never read as the first
    mark = "," if style == "decimal_comma" else "."
    out = []
    for r in rows[1:]:
        text = cell(r, at) if pops else ""
        # (3.95E+07 is a spreadsheet's rounding of the number)
        pop, odd = None, (mark in text and bool(_EITHER.fullmatch(text))
                          or bool(re.fullmatch(r"[\d.,]+[eE][+-]?\d+", text)))
        if not odd:
            try:
                pop = _num(text, style)              # None for a blank or NA
                odd = pop is not None and (pop <= 0
                                           or not float(pop).is_integer())
            except ValueError:
                odd = True
        out.append(([cell(r, i) for i in keys],
                    cell(r, names[0]) if names else "",
                    None if odd else pop, text if odd else ""))
    return Places(filename, out, population=bool(pops))


def places_of(ds) -> Places | None:
    """The table a stored dataset was given, as its record keeps it, for the
    next file of its name; None when it was given none."""
    had = (ds.meta.get("options") or {}).get("places")
    if not isinstance(had, dict):
        return None
    gave = had.get("gave") or []
    return Places(str(had.get("filename") or "its locations file"),
                  [([str(g["source_key"])],
                    g["name"] if "location_name" in gave else "",
                    g.get("population") if "population" in gave else None, "")
                   for g in ds.meta["groups"] if g.get("source_key")],
                  population="population" in gave, kept=True)


def add_places(rep, raw_rows: list, cols: dict, places: Places,
               target=None) -> None:
    """Give the rows the names and populations their file lacks: the cells
    of a ``population`` and a ``location_name`` column, and those columns in
    ``cols``. The report's ``places`` keeps what was used."""
    rows = [r for _, r in raw_rows]
    if "target" in cols:
        if target is None and len({r["target"].strip() for r in rows}
                                  - {""}) > 1:
            return                  # one is to be chosen first
        rows = [r for r in rows if target in (None, r["target"].strip())]
    keys = sorted({_text(r["group"]) for r in rows} - {""}, key=str.casefold)
    if not keys or cols.get("series"):
        return
    file = places.filename
    hits = {k: h for k in keys if (h := places.find(k)) is not None}
    if not hits:
        said = (f"None of the data file's {len(keys)} location(s) is in the "
                f"locations file ({file}): the data file has e.g. "
                f"{_examples(keys)}, and the locations file "
                f"{_examples(next((w for w in r[0] if w), '') for r in places.rows)}.")
        if places.kept:
            rep.warnings.append(said)
        else:
            rep.add("places_none", said)
        return
    twice = [k for k, h in hits.items() if h is TWICE]
    if twice:
        rep.add("places_twice", f"{file} gives {len(twice)} of the "
                f"{len(keys)} locations on more than one row, with different "
                f"populations or names (e.g., {_examples(twice)}). Keep one "
                "row for each.")
        return
    used = {}
    if "population" in cols:
        if any(h[1] for h in hits.values()):
            rep.warnings.append("The data file holds its own populations: "
                                f"those of {file} were not used.")
    elif places.population:
        none = [k for k in keys if not (hits.get(k) or ("", None))[1]]
        odd = [(k, hits[k][2]) for k in none if k in hits and hits[k][2]]
        if none:
            said = (f"{file} gives no population for {len(none)} of the "
                    f"{len(keys)} locations (e.g., {_examples(none)})")
            if places.kept:
                rep.warnings.append(
                    f"{said}, so none is used: give a locations file that "
                    "holds them all.")
            elif odd:
                rep.add("places_population", f"{file} holds {len(odd)} "
                        "population(s) that are no whole number above 0 as "
                        "written (e.g., " + _examples(
                            f"{t} for {k}" for k, t in odd)
                        + "). Write them without separators, 5024279.")
                return
            else:
                rep.add("places_missing", f"{said}. Add them to it, or leave "
                        "it out.")
                return
        else:
            used["population"] = {k: str(int(hits[k][1])) for k in keys}
    elif not places.kept:
        rep.warnings.append(f"{file} has no population column, so it gives "
                            "names alone.")
    if "location_name" not in cols and cols["format"] == "hubverse":
        said = {k: hits[k][0] for k in hits if hits[k][0]
                and hits[k][0].upper() not in RESERVED_NAMES
                and (group_name_ok(hits[k][0]) or is_national_name(hits[k][0]))}
        # never a name two locations would share, or another's code
        codes = {_norm_name(k): k for k in keys}
        shared = Counter(_norm_name(v) for v in said.values())
        named = {k: v for k, v in said.items()
                 if v != k and shared[_norm_name(v)] == 1
                 and codes.get(_norm_name(v), k) == k}
        if named:
            used["location_name"] = named
    for role, by in used.items():
        for _, r in raw_rows:
            r[role] = by.get(_text(r["group"]), "")
        cols[role] = f"{role} (locations file)"
    if used:
        what = " and ".join({"population": "Populations",
                             "location_name": "names"}[r] for r in used)
        rep.warnings.append(f"{what[0].upper()}{what[1:]} from {file}"
                            + (", kept from the file stored before under "
                               "this name." if places.kept else "."))
        rep.places = {"filename": file, "gave": sorted(used),
                      "digest": hashlib.sha256(json.dumps(
            used, sort_keys=True).encode()).hexdigest()}

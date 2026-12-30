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
    case aside ('6' finds '06' when no other code is that number).
  * the population: every location of the data file needs one, else the
    upload is refused with the ones that have none.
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
from collections import Counter
from dataclasses import dataclass, field

from .checks import RESERVED_NAMES, group_name_ok, is_national_name
from .parsing import (
    _norm_header,
    _norm_name,
    _num,
    _text,
    detect_encoding,
    not_text,
    number_style,
    sniff_delimiter,
)
from .report import DatasetError, Problem, Report, _examples

#: a locations table is small: the US counties are 3,000 rows
PLACES_BYTES = 5_000_000
#: headers (as _norm_header writes them) of the location, in the order they
#: are looked up, of its name, and of its population
KEYS = ("location", "locationcode", "code", "fips", "abbreviation",
        "locationname", "name")
NAMES = ("locationname", "name")
POPULATION = ("population", "pop")


@dataclass
class Places:
    """A locations table: ``rows`` [(the ways a location is written, its
    name, its population or None)], the ``filename`` it came from, and
    whether it was ``kept`` from an earlier file rather than given."""
    filename: str
    rows: list = field(default_factory=list)
    kept: bool = False

    def __post_init__(self):
        self._at = {}
        # the first column that knows a spelling wins; two rows of one
        # column that share it are refused by read_places
        for k in range(max((len(w) for w, _, _ in self.rows), default=0)):
            for words, name, pop in self.rows:
                if k < len(words) and words[k]:
                    self._at.setdefault(words[k].casefold(), (name, pop))
        bare = {}
        for w, hit in self._at.items():
            if w.isdigit():
                bare.setdefault(w.lstrip("0") or "0", []).append(hit)
        self._bare = {w: hits[0] for w, hits in bare.items()
                      if len(hits) == 1}

    def find(self, key: str):
        """(name, population or None) of a location as a data file writes
        it, or None."""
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
    head = [_norm_header(h) for h in rows[0]]
    keys = [head.index(k) for k in KEYS if k in head]
    names = [head.index(k) for k in NAMES if k in head]
    pops = [i for i, h in enumerate(head) if h in POPULATION]
    if not keys or not (names or pops):
        raise _bad("needs a location column and a population or a "
                   "location_name column. Found: "
                   f"{', '.join(h.strip() for h in rows[0] if h.strip())}.",
                   filename)

    def cell(r, i):
        return _text(r[i]) if i < len(r) else ""
    style = (number_style([cell(r, pops[0]) for r in rows[1:]], delim)[0]
             if pops else None)
    out, seen, twice = [], {}, []
    for r in rows[1:]:
        pop = None
        if pops:
            try:
                pop = _num(cell(r, pops[0]), style or "plain")
            except ValueError:
                pop = None
            if pop is not None and (pop <= 0 or not float(pop).is_integer()):
                pop = None
        name = cell(r, names[0]) if names else ""
        words = [cell(r, i) for i in keys]
        # one location on two rows (a table by age group or by year): which
        # population is its own, the table does not say
        k = words[0].casefold()
        if k and k in seen and seen[k] != (name, pop):
            twice.append(words[0])
        seen.setdefault(k, (name, pop))
        out.append((words, name, pop))
    if twice:
        raise _bad(f"gives {len(set(twice))} location(s) on more than one row "
                   f"with different populations or names (e.g., "
                   f"{_examples(sorted(set(twice)))}). Keep one row for "
                   "each.", filename)
    return Places(filename, out)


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
                    g.get("population") if "population" in gave else None)
                   for g in ds.meta["groups"] if g.get("source_key")],
                  kept=True)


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
    hits = {k: h for k in keys if (h := places.find(k)) is not None}
    if not keys or cols.get("series"):
        return
    file = places.filename
    if not hits:
        said = (f"None of the data file's {len(keys)} location(s) is in the "
                f"locations file ({file}): the data file has e.g. "
                f"{_examples(keys)}, and the locations file "
                f"{_examples(next((w for w in ws if w), '') for ws, _, _ in places.rows)}.")
        if places.kept:
            rep.warnings.append(said)
        else:
            rep.add("places_none", said)
        return
    used = {}
    if "population" in cols:
        if any(h[1] for h in hits.values()):
            rep.warnings.append("The data file holds its own populations: "
                                f"those of {file} were not used.")
    else:
        none = [k for k in keys if not (hits.get(k) or ("", None))[1]]
        if none and len(none) == len(keys):
            pass                              # a table of names alone
        elif none:
            said = (f"{file} gives no population for {len(none)} of the "
                    f"{len(keys)} locations (e.g., {_examples(none)})")
            if places.kept:
                rep.warnings.append(
                    f"{said}, so none is used: give a locations file that "
                    "holds them all.")
            else:
                rep.add("places_missing", f"{said}. Add them to it, or leave "
                        "it out.")
                return
        else:
            used["population"] = {k: str(int(hits[k][1])) for k in keys}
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
                            + (", kept from the file before."
                               if places.kept else "."))
        rep.places = {"filename": file, "gave": sorted(used),
                      "digest": hashlib.sha256(json.dumps(
            used, sort_keys=True).encode()).hexdigest()}

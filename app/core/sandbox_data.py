"""data.exp from elsewhere: the hub archive (one location, settled or as
a vintage knew it), a stored custom dataset (app/core/datasets.py) or an
upload, always in calendar weeks, with the data.source.json sidecar that
records where the rows came from; and a model's placeholders filled from
that location for the Sandbox (filled_bngl). app/core/sandbox.py is the
facade; every name here imports from it too. The hub modules are
imported inside the functions so the sandbox imports on a machine
without a hub.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import math
import re
import time
from typing import Mapping

from app.core import sandbox as _sb  # MODELS and locations: patched there
from app.core.sandbox import (
    DEFAULT_HEADER,
    SOURCE_FILE,
    UPLOAD_MAX_BYTES,
    SandboxError,
    _digest,
    _first_saturday,
    _fmt,
    _iso_date,
    check_name,
    model_dir,
    read_info,
    set_population,
)
from app.core.sandbox_bngl import read_exp, sihrs_shaped

DEFAULT_WEEKS = 20


def default_range(vintage_dates: list, weeks: int = DEFAULT_WEEKS) -> dict:
    """The date inputs' starting values: the last `weeks` weeks ending on
    the newest vintage's date (a vintage archived on Saturday D carries
    the week ending D). Empty strings when no vintage is known."""
    newest = vintage_dates[0] if vintage_dates else ""
    try:
        end = dt.date.fromisoformat(str(newest))
    except (TypeError, ValueError):
        return {"start": "", "end": ""}
    start = end - dt.timedelta(days=7 * (max(int(weeks), 1) - 1))
    return {"start": start.isoformat(), "end": end.isoformat()}


def _check_range(start: str, end: str) -> tuple:
    a, b = _iso_date(start, "start"), _iso_date(end, "end")
    if a > b:
        raise SandboxError(f"start {a.isoformat()} is after end {b.isoformat()}")
    return a.isoformat(), b.isoformat()


def _window(got: dict, start: str, end: str, newest: str = "") -> dict:
    """{"dates", "values", "dropped"} of a {date: value} map within a
    range; dropped counts the range's Saturdays with no value up to the
    source's newest week (newest, any location's: a week the source cannot
    hold yet is not missing)."""
    dates = sorted(d for d in got if start <= d <= end)
    d = dt.date.fromisoformat(_first_saturday(start))
    dropped = 0
    last = dt.date.fromisoformat(min(end, newest) if newest else end)
    while d <= last:
        if d.isoformat() not in got:
            dropped += 1
        d += dt.timedelta(days=7)
    return {"dates": dates, "values": [float(got[d]) for d in dates],
            "dropped": dropped}


def series_for(location_name: str, start: str, end: str,
               asof: str | None = None) -> dict:
    """The weekly admissions of one location between two dates: the
    settled truth when asof is None, else what the vintage archived on
    asof held. {"dates": [...], "values": [...], "dropped": n}, where
    dropped counts the Saturdays in the range with no reported value.
    Missing weeks are dropped, never imputed."""
    start, end = _check_range(start, end)
    if asof is None:
        from app.core import scoring
        truth, n2f = scoring.load_truth()
        fips = n2f.get(str(location_name))
        if not fips:
            raise SandboxError(f"unknown location {location_name!r}")
        got = {d.strftime("%Y-%m-%d"): v for (f, d), v in truth.items()
               if f == fips}
        newest = (max(d for _, d in truth).strftime("%Y-%m-%d")
                  if truth else "")
    else:
        from app.core import data as data_mod
        s = data_mod.vintage_series(str(asof), str(location_name))
        got = dict(zip(s["dates"], s["values"]))
        newest = str(asof)               # a vintage holds weeks to its date
    return _window(got, start, end, newest)


# ------------------------------------------------------ your own datasets
# A stored custom dataset (app/core/datasets.py: an uploaded grouped CSV
# or hubverse time series, validated and materialized in the FluSight
# archive shape) is a data source like the hub: one group's weekly
# values from its final snapshot.

def dataset_choices() -> list:
    """The stored datasets for the Load data form, newest first, as
    [{"id", "name", "label", "kind", "groups": [{"name", "first", "last",
    "population"}]}]; empty when there are none or the store is unreadable."""
    try:
        from app.core import datasets
        stored = datasets.list_datasets()
        out = [{"id": d.id, "name": d.name, "kind": d.kind,
                "pf": d.pf_eligible,
                "groups": [{k: g.get(k) for k in ("name", "first", "last",
                                                  "population")}
                           for g in d.meta.get("groups", [])]}
               for d in stored]
        uploaded = [_uploaded_day(d.meta.get("created")) for d in stored]
    except Exception:
        return []
    _label_choices(out, uploaded)
    return out


def _uploaded_day(created) -> str:
    """The day a dataset was uploaded, where this console runs: meta
    "created" is stored in UTC (datasets/store.py), so an upload at 6 pm
    in Arizona would read as the next day. "" when there is no stamp or
    it does not read as a time."""
    try:
        t = dt.datetime.fromisoformat(str(created or ""))
        if t.tzinfo is None:
            t = t.replace(tzinfo=dt.timezone.utc)   # stored as UTC
        return t.astimezone().date().isoformat()
    except (ValueError, OverflowError, OSError):
        return ""


def _label_choices(out: list, uploaded: list) -> None:
    """Each choice's "label", which the Source list and the New model list
    show: the name, with its weeks when another dataset shares it (two
    uploads of cases.csv read as two identical "cases" otherwise); when
    the weeks match too, the day it was uploaded, or where that is shared
    or not recorded, the end of its id. `uploaded` is each one's upload
    day where the console runs (_uploaded_day), "" when none."""
    names = [d["name"] for d in out]
    marks = []
    for d in out:
        firsts = [g["first"] for g in d["groups"] if g.get("first")]
        lasts = [g["last"] for g in d["groups"] if g.get("last")]
        marks.append([f"{min(firsts)} to {max(lasts)}"]
                     if names.count(d["name"]) > 1 and firsts and lasts
                     else [])
    keys = [(d["name"], tuple(m)) for d, m in zip(out, marks)]
    for i, d in enumerate(out):
        same = [j for j, k in enumerate(keys) if k == keys[i]]
        if len(same) > 1:
            days = [uploaded[j] for j in same]
            if uploaded[i] and days.count(uploaded[i]) == 1:
                marks[i].append(f"uploaded {uploaded[i]}")
            else:
                ids = [str(out[j]["id"]) for j in same]
                marks[i].append(f"id ending {_id_end(str(d['id']), ids)}")
        d["label"] = (f"{d['name']} ({', '.join(marks[i])})" if marks[i]
                      else d["name"])


def _id_end(ident: str, ids: list) -> str:
    """The last 6 characters of `ident`, more when another of `ids` ends
    the same way (stored ids are distinct, so the whole id at most)."""
    for n in range(6, len(ident)):
        if sum(1 for o in ids if o[-n:] == ident[-n:]) == 1:
            return ident[-n:]
    return ident


class UploadRefused(SandboxError):
    """An upload the dataset store refused; problems holds each reason."""

    def __init__(self, message: str, problems: list):
        super().__init__(message)
        self.problems = list(problems)


def display_name(filename) -> str:
    """A client's file name reduced to something safe to show: the last
    path part, letters, digits and ._- and space only, at most 80
    characters. It is never used as a path."""
    base = re.split(r"[\\/]", str(filename or ""))[-1]
    return re.sub(r"[^A-Za-z0-9._ -]", "", base)[:80].strip(" .")


def ingest_upload(fileobj, filename: str, kind: str = "",
                  max_bytes: int = UPLOAD_MAX_BYTES):
    """Validate and store one uploaded CSV through the dataset store
    (a grouped CSV, a hubverse time series, or a date and a count with no
    group column, one series named after the file; read as leniently as
    the console's upload box reads it); the stored Dataset. ``kind`` ''
    takes the kind the values show. Refusals carry the validator's
    problems, each in words."""
    from app.core import datasets, hub_export
    shown = display_name(filename)
    stem = shown.rsplit(".", 1)[0] if "." in shown else shown
    try:
        ds = datasets.ingest(fileobj, stem or "upload", kind=kind or None,
                             limits=datasets.Limits(max_bytes=max_bytes),
                             filename=shown)
    except datasets.DatasetError as e:
        raise UploadRefused(str(e), [str(p) for p in e.problems]) from None
    hub_export.follow(ds)
    return ds


def dataset_series(dataset_id: str, group: str, start: str = "",
                   end: str = "") -> dict:
    """One group's weekly values from a stored dataset's final snapshot,
    within start..end (each defaulting to the group's own first or last
    week): series_for's shape plus "start", "end", "population" and the
    dataset's "ref" (id, digest prefix, name)."""
    from app.core import datasets
    try:
        ds = datasets.get(dataset_id)
    except datasets.DatasetError as e:
        raise SandboxError(str(e)) from None
    grp = next((g for g in ds.meta.get("groups", []) if g["name"] == group), None)
    if grp is None:
        raise SandboxError(f"dataset {ds.name!r} has no group {group!r}; it "
                           f"has {', '.join(ds.groups[:6])}")
    start, end = _check_range(start or grp["first"], end or grp["last"])
    got = {}
    with open(ds.final_path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r.get("location_name") == group:
                try:
                    got[r["date"]] = float(r["value"])
                except (KeyError, TypeError, ValueError):
                    continue
    lasts = [g["last"] for g in ds.meta.get("groups", []) if g.get("last")]
    out = _window(got, start, end, max(lasts) if lasts else "")
    out.update(start=start, end=end, ref=ds.ref(), kind=ds.kind,
               population=ds.populations.get(group))
    return out


def week_origin(name: str, start: str) -> str:
    """The date t = 0 counts from: the model's season_start (model.json)
    when it records one, since a seasonal model's phase is anchored there,
    else the first Saturday of the range."""
    info = read_info(name)
    if info.get("season_start"):
        return _iso_date(info["season_start"], "season_start").isoformat()
    return _first_saturday(start)


def calendar_offsets(dates: list, origin: str) -> list:
    """Whole weeks from origin to each date: a missing week leaves a gap
    in t (rule 10, as the console's resolve_state keeps it), never a
    renumbered row that would integrate one week where two elapsed."""
    o = dt.date.fromisoformat(origin)
    out = []
    for d in dates:
        days = (dt.date.fromisoformat(d) - o).days
        if days < 0:
            raise SandboxError(f"week {d} is before t = 0 ({origin})")
        # whole weeks, floored as resolve_state counts them: a season
        # start on a Sunday to Tuesday (1 August 2023) must not put its
        # first Saturday at t = 1
        out.append(days // 7)
    return out


def fill_data(name: str, location_name: str, start: str, end: str,
              asof: str | None = None, *, dataset: str | None = None,
              set_pop: bool = False) -> dict:
    """Rewrite a model's data.exp from the hub archive, or with dataset=
    from one group (location_name) of a stored dataset: the file's own
    header line if it has one (else '# time H_weekly'), then one 't value'
    row per reported week, t the whole weeks since week_origin, so a
    missing week is a gap in t. Writes the sidecar data.source.json
    beside it (with the origin and each row's date) and returns its
    contents. Refuses an unknown location or group, a range with no
    reported week, and start after end; a dataset's range defaults to the
    group's own weeks. With set_pop, the model's N line becomes the
    location's (or group's) population (set_population's refusals hold,
    checked before anything is written)."""
    d = model_dir(name)
    if set_pop:
        bngl = (d / "model.bngl").read_text(encoding="utf-8", errors="replace")
        if sihrs_shaped(bngl) or _sb.placeholder_n(bngl):
            set_population(name, 1)              # raises its refusal
        if _sb.with_population(bngl, 1) is None:
            raise SandboxError(f"{_sb.NO_N_LINE}, so nothing was loaded: "
                               "untick Set N to load the data alone")
    extra = {}
    if dataset:
        s = dataset_series(dataset, str(location_name), start, end)
        start, end = s["start"], s["end"]
        extra = {"dataset": s["ref"], "kind": s["kind"]}
        if s.get("population"):
            extra["population"] = s["population"]
        where = f" in dataset {s['ref']['name']}"
    else:
        start, end = _check_range(start, end)
        known = {l["name"] for l in _sb.locations()}
        if str(location_name) not in known:
            raise SandboxError(f"unknown location {location_name!r}: the "
                               "hub's locations table does not name it")
        s = series_for(location_name, start, end, asof)
        where = f" in the vintage of {asof}" if asof else ""
    if not s["values"]:
        raise SandboxError(f"no reported week for {location_name} between "
                           f"{start} and {end}{where}")
    pop = None
    if set_pop:
        pop = (extra.get("population") if dataset
               else hub_population(str(location_name)))
        if not pop:
            raise SandboxError(f"no population is known for {location_name}; "
                               "N was not changed and nothing was loaded")
    origin = week_origin(name, start)
    ts = calendar_offsets(s["dates"], origin)
    header = DEFAULT_HEADER
    exp = d / "data.exp"
    if exp.is_file():
        for line in exp.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.strip():
                if line.lstrip().startswith("#"):
                    header = line.rstrip()
                break
    text = header + "\n" + "\n".join(
        f"{t} {_fmt(v)}" for t, v in zip(ts, s["values"])) + "\n"
    exp.write_text(text, encoding="utf-8", newline="\n")
    info = {"location": str(location_name), "start": start, "end": end,
            "asof": ("dataset" if dataset else str(asof) if asof
                     else "settled"),
            "rows": len(s["values"]), "dropped": int(s["dropped"]),
            "origin": origin, "dates": list(s["dates"]), **extra,
            "written_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "digest": _digest(text)}
    (d / SOURCE_FILE).write_text(json.dumps(info, indent=1) + "\n",
                                 encoding="utf-8", newline="\n")
    if pop:
        set_population(name, int(pop))
        info["population_set"] = int(pop)
    return info


def hub_population(location_name: str) -> int | None:
    """A hub location's population from the locations table, or None."""
    try:
        import pandas as pd

        from app.core import data as data_mod
        locs = pd.read_csv(data_mod.LOCATIONS, dtype=str)
        row = locs[locs.location_name == str(location_name)]
        return int(float(row.iloc[0]["population"])) if not row.empty else None
    except Exception:
        return None


def read_data_source(name: str) -> dict | None:
    """The sidecar of a model, or None: none written, unreadable, or
    data.exp edited since (its digest no longer matches), so the page
    never says the file holds archive rows it no longer holds."""
    try:
        d = _sb.MODELS / check_name(name)
        info = json.loads((d / SOURCE_FILE).read_text(encoding="utf-8"))
        if not isinstance(info, dict):
            return None
        cur = (d / "data.exp").read_text(encoding="utf-8", errors="replace")
        if info.get("digest") and info["digest"] != _digest(cur):
            return None
        return info
    except Exception:
        return None


# ------------------------------------------- the placeholders, filled here
# A model that keeps the replay placeholders ({{POP}}, {{I0FRAC}}, ...:
# what a replay fills for each location and week) is filled in memory for
# every Sandbox reader, from the location its data was loaded for; its
# files are never rewritten.

#: the five constants a replay writes into every location's model, as
#: materialize_model writes them (library.SAMPLE_TOKENS holds them)
_CONSTANTS = ("{{S0FRAC}}", "{{GAMMA}}", "{{RHO}}", "{{GAMMAH}}",
              "{{OMEGA}}")


def _unfilled(text: str) -> SandboxError:
    return SandboxError(text, code="PLACEHOLDERS_UNFILLED")


def filled_bngl(name: str, files: Mapping[str, str], *,
                sample: bool = False) -> tuple[str, dict]:
    """files["model.bngl"] with its placeholders filled for a Sandbox
    reader (Check, Save and run, Simulate data, the diagrams), and how:
    {} for a model that keeps none (the text as given, nothing read, the
    library not imported). sample=True puts library.SAMPLE_TOKENS in
    every placeholder, reads nothing and never refuses: {"from":
    "sample"}. Otherwise {{POP}} is the population of the location
    data.source.json names (whether or not data.exp was edited since: the
    location it was loaded for), {{I0FRAC}} the data pin of data.exp's
    counts (sihrs_fit.pin_from, the rule a replay applies to each location
    and week), and the other five materialize_model's constants as it
    writes them (library.SAMPLE_TOKENS): {"from": "data", "location",
    "population", "i0"}. Replaced over the whole text, as
    materialize_model does; the suffix is never rewritten and no file is
    written. SandboxError(code="PLACEHOLDERS_UNFILLED") in words when it
    cannot fill."""
    text = str(files.get("model.bngl", ""))
    if "{{" not in text:
        return text, {}
    from app.core import library         # it loads pandas: only here
    used = library.tokens(text)
    if not used:
        return text, {}                  # stray braces only: Check says so
    if sample:
        for t in sorted(used & set(library.SAMPLE_TOKENS)):
            text = text.replace(t, library.SAMPLE_TOKENS[t])
        return text, {"from": "sample"}
    other = sorted(used - set(library.TOKENS))
    if other:
        raise _unfilled(
            f"model.bngl uses {', '.join(other)}, which the Sandbox does not "
            f"fill: it fills {', '.join(library.TOKENS[:-1])} and "
            f"{library.TOKENS[-1]}")
    vals = {t: library.SAMPLE_TOKENS[t] for t in _CONSTANTS}
    loc, pop, i0 = "", None, None
    if used & set(library.STATE_TOKENS):
        src = {}
        p = _sb.MODELS / str(name) / SOURCE_FILE
        # a regular file only: a pipe in its place would wait for a writer
        if _sb.NAME_RE.fullmatch(str(name)) and p.is_file():
            try:
                src = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError, RecursionError):  # nested too deep
                src = {}
        src = src if isinstance(src, dict) else {}
        loc = str(src.get("location") or "")
        if not loc:
            raise _unfilled(
                "the placeholders in model.bngl are filled for the location "
                "data.exp was loaded for, and none is known: load a "
                "location's counts under Load data (the hub, or a dataset or "
                "CSV with a population column)")
        pop = src.get("population")
        try:                             # true is not a population of 1
            pop = 0 if isinstance(pop, bool) else int(float(pop or 0))
        except (TypeError, ValueError, OverflowError):
            pop = 0
        if pop <= 0:
            pop = hub_population(loc) if "dataset" not in src else None
        if not pop:
            raise _unfilled(
                f"no population is known for {loc}, which the placeholders "
                "need: load it from the hub, or from a dataset or CSV with a "
                "population column")
        vals["{{POP}}"] = str(int(pop))
        if "{{I0FRAC}}" in used:
            if src.get("kind") == "rate":
                ds = src.get("dataset")
                ds = ds.get("name", "") if isinstance(ds, dict) else ""
                raise _unfilled(
                    "{{I0FRAC}} is pinned from counts, and data.exp holds "
                    f"rates ({ds}): load counts under Load data")
            try:
                rows = read_exp(str(files.get("data.exp", "")))["rows"]
            except ValueError as e:      # SandboxError is one
                raise _unfilled(
                    "data.exp cannot be read, so {{I0FRAC}} cannot be pinned "
                    f"from it: {e}") from None
            # a negative value is a missing week (read_exp)
            obs = [v for _, v, *_ in rows if math.isfinite(v) and v >= 0]
            if not obs or sum(obs) <= 0:
                raise _unfilled(
                    "data.exp holds no admissions yet, so {{I0FRAC}} cannot "
                    "be pinned from it")
            import numpy as np
            from flubnf.sihrs_fit import pin_from
            from flubnf.sihrs_priors import (ATTACK_RATE_RANGE,
                                             SEED_DENOMINATOR, gamma_per_week)
            # resolve_state's own call
            i0 = float(pin_from(obs, int(pop),
                                float(np.mean(ATTACK_RATE_RANGE)), None,
                                gamma_per_week(), SEED_DENOMINATOR)[1])
            vals["{{I0FRAC}}"] = f"{i0:.8e}"
    for t in sorted(used):
        text = text.replace(t, vals[t])
    return text, {"from": "data", "location": loc,
                  "population": int(pop) if pop else None,
                  "i0": i0 if i0 else None}

"""A hub's own rules, read from its hub-config/tasks.json, and what they
say of a run's files.

The file lists, for each round and model task, the values every task-id
column may hold (the round's date, target, horizon, location, ...), the
quantile levels asked for and the other output it needs. check() holds a
file hub_export wrote against that: ``problems`` is why the hub would refuse
it, in words, and ``notes`` what is left out of it because the hub does not
take it.

Three things only are left out: quantile levels the hub does not ask for,
locations it does not list, and one of horizon and target_end_date where it
has the other alone. A location the hub lists written another way (01 for
1) is not left out but a problem to put right, as is a date, target,
horizon or other column it does not know: the names or the numbering typed
may be wrong.

One file is kept per dataset name, under app/state/hub_rules/. The hub's own
validation decides, not this: it also reads the model's metadata, the
submission window and rules of its own, and holds each row to one model
task, where this holds each column to the target's tasks together. Nor does
the file say which week a horizon is, so one numbered a week off can fit.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import os
import shutil
import re
from datetime import date as _date
from pathlib import Path


#: the folder, under runs.APP_STATE (read at call time)
DIR = "hub_rules"
MAX_BYTES = 5_000_000
#: how many values a message names
SHOWN = 6
OUTPUT = ("output_type", "output_type_id", "value")
#: the two columns that say which week a row forecasts
WEEK = {"horizon", "target_end_date"}


class HubRulesError(ValueError):
    pass


# ------------------------------------------------------------- the file

def _listed(spec) -> list | None:
    """The values {"required": [...], "optional": [...]} allows, as text;
    None when it lists none (the column is empty for these rows)."""
    spec = spec if isinstance(spec, dict) else {}
    got = [v for k in ("required", "optional")
           for v in (spec.get(k) if isinstance(spec.get(k), list) else [])]
    return [_text(v) for v in got] or None


def _text(v) -> str:
    """A listed value as a CSV writes it: 1, not 1.0."""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v)


def _required(spec) -> list:
    got = (spec if isinstance(spec, dict) else {}).get("required")
    return got if isinstance(got, list) else []


def tasks(raw: bytes) -> list:
    """The model tasks of a tasks.json: [{"round" (the column of the round's
    date, or None), "name" (the round's own name where no column holds it),
    "derived" (columns the hub works out itself), "ids" {column: values or
    None}, "need" {column: values asked for}, "units" {target: "week",
    "day", ... or "" for one that is no forecast some steps ahead}, "levels"
    (all the quantile levels taken; none for a task without quantiles),
    "level_need", "high" (the largest value, or None), "whole", "also"
    (other output types it needs)}]. HubRulesError for another file."""
    if len(raw) > MAX_BYTES:
        raise HubRulesError(f"A hub's tasks.json is smaller than this file "
                            f"({MAX_BYTES // 1_000_000} MB at most).")
    try:
        got = json.loads(raw.decode("utf-8-sig"))
        # an escape can hold half a character, which no page can show
        json.dumps(got, ensure_ascii=False).encode("utf-8")
    except (ValueError, RecursionError):
        raise HubRulesError("This file is not JSON. The hub's rules are "
                            "hub-config/tasks.json in its repository."
                            ) from None
    rounds = got.get("rounds") if isinstance(got, dict) else None
    out = []
    for r in rounds if isinstance(rounds, list) else []:
        r = r if isinstance(r, dict) else {}
        name = r.get("round_id")
        name = _text(name) if isinstance(name, (str, int)) else None
        column = bool(r.get("round_id_from_variable"))
        derived = {str(c) for x in (r, got)
                   if isinstance(x.get("derived_task_ids"), list)
                   for c in x["derived_task_ids"]}
        listed = r.get("model_tasks")
        for m in listed if isinstance(listed, list) else []:
            ids = m.get("task_ids") if isinstance(m, dict) else None
            types = m.get("output_type") if isinstance(m, dict) else None
            if not isinstance(ids, dict) or not isinstance(types, dict):
                continue
            q = types.get("quantile")
            q = q if isinstance(q, dict) else None
            lv = q.get("output_type_id") if q else None
            value = q.get("value") if q else None
            value = value if isinstance(value, dict) else {}
            out.append({
                "round": name if column else None,
                "name": None if column else name,
                "derived": derived,
                "ids": {str(k): _listed(v) for k, v in ids.items()},
                "need": {str(k): [_text(x) for x in _required(v)]
                         for k, v in ids.items()},
                "units": _units(m.get("target_metadata")),
                "levels": _levels(lv) if q else [],
                "level_need": [round(float(x), 6) for x in _required(lv)
                               if _number(x)],
                "high": (float(value["maximum"])
                         if _number(value.get("maximum")) else None),
                "whole": value.get("type") == "integer",
                "also": sorted(k for k, v in types.items()
                               if k != "quantile" and isinstance(v, dict)
                               and _needed(v))})
    if not out:
        raise HubRulesError("This file lists no rounds. The hub's rules are "
                            "hub-config/tasks.json in its repository.")
    return out


def _number(x) -> bool:
    try:
        return math.isfinite(float(x))
    except (TypeError, ValueError, OverflowError):
        return False


def _units(spec) -> dict:
    """{target: the step its horizons count} from a task's
    target_metadata; "" for a target with no steps, such as a season's
    peak. One that does not say is not in it."""
    out = {}
    for x in spec if isinstance(spec, list) else []:
        keys = x.get("target_keys") if isinstance(x, dict) else None
        name = keys.get("target") if isinstance(keys, dict) else None
        if not isinstance(name, str):
            continue
        if x.get("is_step_ahead") is False:
            out[name] = ""
        elif isinstance(x.get("time_unit"), str) and x["time_unit"]:
            out[name] = x["time_unit"]
    return out


def _levels(spec) -> list:
    return sorted({round(float(x), 6) for x in _listed(spec) or []
                   if _number(x)})


def _needed(spec: dict) -> bool:
    """Whether a file must hold this output type: ``is_required``, which
    samples have among their parameters, or for the schemas before it a
    level or sample count that is."""
    for x in (spec, spec.get("output_type_id_params")):
        if isinstance(x, dict) and "is_required" in x:
            return x["is_required"] is True
    return bool(_required(spec.get("output_type_id")))


# ------------------------------------------------------------- the memory

def _file(key: str) -> Path:
    """Where the rules kept under a key (hub_export.key) are."""
    from app.core import runs
    name = hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
    return Path(runs.APP_STATE) / DIR / f"{name}.json"


def keep(key: str, raw: bytes) -> None:
    """Keep a hub's tasks.json under a key; HubRulesError for another
    file, which leaves the one before."""
    tasks(raw)
    p = _file(key)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".json.tmp")
    tmp.write_bytes(raw)
    os.replace(tmp, p)


def has(key: str) -> bool:
    return _file(key).is_file()


def copy(old: str, key: str) -> None:
    """Keep under ``key`` what is kept under ``old``, if anything is."""
    if has(old):
        shutil.copy2(_file(old), _file(key))


def drop(key: str) -> None:
    _file(key).unlink(missing_ok=True)


def kept(key: str) -> dict | None:
    """{"tasks", "since" (the day it was given)} for a key; None with none,
    or one no longer read."""
    p = _file(key)
    try:
        return {"tasks": tasks(p.read_bytes()), "since": str(
            _date.fromtimestamp(p.stat().st_mtime))}
    except (OSError, HubRulesError):
        return None


# ------------------------------------------------------------- the check

def _some(values, key=None) -> str:
    """"a, b, c and 4 others"."""
    values = sorted(values, key=key)
    more = len(values) - SHOWN
    if more <= 1:
        return ", ".join(values)
    return f"{', '.join(values[:SHOWN])} and {more} others"


def _near(day: str, days) -> str:
    """The listed dates on either side of one: "2026-12-23 or 2027-01-06"."""
    days = sorted(days)
    before = [d for d in days if d < day][-1:]
    after = [d for d in days if d > day][:1]
    return " or ".join(before + after)


def _no_round(day: str, days) -> str:
    near = _near(day, days)
    return f"{day} is not one of the hub's rounds" \
        + (f": the nearest is {near}." if near else ".")


def _as_number(v: str):
    return float(v) if _number(v) else float("inf")


def _bare(v: str) -> str:
    """A location without what a spreadsheet or a typist changes of it: its
    case, its leading zeros, the .0 of a code read as a number, its spaces
    and marks."""
    v = re.sub(r"\.0+$", "", v.strip())
    return re.sub(r"[\W_]+", "", v).casefold().lstrip("0")


def check(rules: list, data: bytes) -> dict:
    """{"problems", "notes", "levels", "locations", "spare"} of one file as
    hub_export.hub_csv writes it: the levels and locations to keep of it,
    None for all, and the column to leave out, "" for none."""
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8"))))
    out = {"problems": [], "notes": [], "levels": None, "locations": None,
           "spare": ""}
    bad = out["problems"].append
    if not rows:
        return out
    cols = [c for c in rows[0] if c not in OUTPUT]
    held = {c: {r[c] for r in rows} for c in cols}
    target = rows[0]["target"]
    mine = [t for t in rules if target in (t["ids"].get("target") or ())]
    if not mine:
        have = {v for t in rules for v in t["ids"].get("target") or ()}
        bad(f"The hub has no target named {target}."
            + (f" It has {_some(have)}." if have else ""))
    for unit in {t["units"].get(target, "week") for t in mine} - {"week"}:
        bad(f"The hub counts the horizons of {target} in {unit}s, and "
            "FluBNF forecasts weeks." if unit else
            f"{target} is not a week-by-week forecast, which is all FluBNF "
            "makes.")
        return out

    # the tasks of this round, its date under the hub's own name; with no
    # such target, any task's, so both are said at once
    known, mine = bool(mine), mine or rules
    dated = cols[0]                 # hub_csv's first column, one date
    day = rows[0][dated]
    for_date = {t["round"] for t in mine if t["round"]}
    ref = dated if dated in for_date else None
    if for_date and not ref:
        bad(f"The hub calls the round's date {_some(for_date)}.")
    if not for_date:
        # rounds with names of their own, which the files' names begin with
        names = {t["name"] for t in mine if t["name"]}
        if day in names:
            mine = [t for t in mine if t["name"] == day]
        elif names and all(re.fullmatch(r"\d{4}-\d\d-\d\d", n)
                           for n in names):
            bad(_no_round(day, names))
        elif names:
            bad(f"The hub's rounds are named {_some(names)}, and FluBNF "
                "names a file by its round's date.")
    if ref:
        listed = {d for t in mine for d in t["ids"].get(ref) or ()}
        if day not in listed:
            bad(_no_round(day, listed))
        else:
            mine = [t for t in mine if day in (t["ids"].get(ref) or ())]
    if not known:
        return out
    # a season's rounds may take samples only, where the last one's took both
    with_q = [t for t in mine if t["levels"]]
    if not with_q:
        also = {x for t in mine for x in t["also"]}
        bad(f"The hub takes no quantiles for {target}"
            + (f", only {_some(also)} rows, which FluBNF does not write."
               if also else "."))
        return out

    # the columns
    asked = {c for t in with_q for c in t["ids"]}
    extra = set(cols) - asked - ({dated} if for_date else set())
    if len(extra & WEEK) == 1:
        (out["spare"],) = extra & WEEK
        extra -= WEEK
        out["notes"].append(f"The column {out['spare']}, which the hub does "
                            "not have, is left out.")
    lacks = asked - set(cols) - for_date
    if lacks:
        bad(f"The hub also has the column{'' if len(lacks) == 1 else 's'} "
            f"{_some(lacks)}, which your files do not.")
    if extra:
        bad(f"The hub has no column {_some(extra)}.")

    def takes(col) -> set | None:
        """The values the hub lists for a column, None for any."""
        got = [t["ids"].get(col) for t in with_q if col in t["ids"]]
        return None if not got else {v for x in got for v in x or ()}

    derived = {c for t in with_q for c in t["derived"]}
    for col in cols:
        if col in ("target", ref) or col in derived:
            continue
        listed = takes(col)
        if listed is None:                  # said above, or left out
            continue
        wrong = held[col] - listed
        if not listed:
            bad(f"The hub leaves {col} empty for {target}.")
            continue
        if col == "location":
            need = {v for t in with_q for v in t["need"].get(col, ())}
            # the hub's own, written another way: put right, never left out
            # (beside the hub's own spelling it is another place)
            theirs = {_bare(v): v for v in sorted(listed)}
            near = {v: theirs[_bare(v)] for v in wrong
                    if _bare(v) and _bare(v) in theirs
                    and theirs[_bare(v)] not in held[col]}
            if near:
                bad(f"The hub writes your location"
                    f"{'' if len(near) == 1 else 's'} {_some(near)} as "
                    f"{_some(set(near.values()))}.")
                need -= set(near.values())
                wrong -= set(near)
            if wrong == held[col]:
                bad(f"The hub lists none of your locations. It writes them "
                    f"as {_some(listed)}.")
            elif wrong:
                out["locations"] = held[col] - wrong
                out["notes"].append(
                    f"{len(wrong)} location{'' if len(wrong) == 1 else 's'} "
                    f"the hub does not list {'is' if len(wrong) == 1 else 'are'}"
                    f" left out: {_some(wrong)}.")
            if need - held[col]:
                bad(f"The hub also needs forecasts for "
                    f"{_some(need - held[col])}.")
        elif col == "horizon":
            if wrong:
                bad(f"The hub does not take horizon "
                    f"{_some(wrong, _as_number)}: its horizons are "
                    f"{_some(listed, _as_number)}.")
            need = {v for t in with_q for v in t["need"].get(col, ())}
            if need - held[col]:
                bad("The hub also needs horizon "
                    f"{_some(need - held[col], _as_number)}, which FluBNF "
                    "does not forecast.")
        elif col == "target_end_date":
            if wrong:
                near = _near(min(wrong), listed)
                bad(f"The hub does not list weeks ending {_some(wrong)}"
                    + (f": the nearest is {near}." if near else "."))
        elif wrong:
            bad(f"The hub does not list {_some(wrong)} under {col}: it has "
                f"{_some(listed)}.")

    # the levels and the values
    fits = not out["problems"]
    levels = {round(float(r["output_type_id"]), 6) for r in rows}
    asked = {x for t in with_q for x in t["levels"]}
    need = {x for t in with_q for x in t["level_need"]}
    if need - levels:
        bad("The hub needs quantile levels FluBNF does not make: "
            f"{_some({_text(x) for x in need - levels}, float)}.")
    if not levels & asked:
        bad("The hub takes none of FluBNF's quantile levels.")
    elif levels - asked:
        out["levels"] = levels & asked
        n = len(levels & asked)
        out["notes"].append(f"{n} of {len(levels)} quantile levels "
                            f"{'is kept, the one' if n == 1 else 'are kept, the ones'}"
                            " the hub takes.")
    also = {x for t in with_q for x in t["also"]}
    if also:
        bad(f"The hub also needs {_some(also)} rows, which FluBNF does not "
            "write.")
    values = [float(r["value"]) for r in rows]
    highs = [t["high"] for t in with_q if t["high"] is not None]
    if len(highs) == len(with_q) and max(values) > max(highs):
        n = sum(v > max(highs) for v in values)
        bad(f"{n:,} value{' is' if n == 1 else 's are'} above "
            f"{max(highs):g}, the largest the hub takes.")
    if all(t["whole"] for t in with_q) \
            and not all(v.is_integer() for v in values):
        bad("The hub takes whole numbers only.")
    # each value is one the hub lists; of the rows kept, each must be one
    # task's whole
    if fits and len(with_q) > 1:
        kept = [r for r in rows
                if (out["locations"] is None
                    or r["location"] in out["locations"])
                and _level(r) in levels & asked]
        lost = [r for r in kept if not any(_takes(t, r) for t in with_q)]
        if lost:
            r = lost[0]
            bad(f"The hub splits {target} into {len(with_q)} tasks, and none "
                f"takes {len(lost):,} of your rows, the first for location "
                f"{r['location']} at horizon {r['horizon']}, level "
                f"{r['output_type_id']}.")
    return out


def _level(r: dict) -> float:
    return round(float(r["output_type_id"]), 6)


def _takes(t: dict, r: dict) -> bool:
    """Whether one model task lists a row's location, horizon and level."""
    return _level(r) in t["levels"] and all(
        r[c] in (t["ids"][c] or ()) for c in ("location", "horizon")
        if c in t["ids"] and c not in t["derived"])


def check_all(rules: list, files: list) -> dict:
    """check() of every file of a run as one: {"problems", "notes"}, each
    said once, "keep", cut()'s arguments for each file, and "fewer",
    whether locations are left out of one."""
    got = [check(rules, data) for data in files]
    return {**{k: list(dict.fromkeys(m for g in got for m in g[k]))
               for k in ("problems", "notes")},
            "fewer": any(g["locations"] is not None for g in got),
            "keep": [{k: g[k] for k in ("levels", "locations", "spare")}
                     for g in got]}


def cut(data: bytes, levels=None, locations=None, spare="") -> bytes:
    """A file with only these levels and locations and without the column
    ``spare``; every other cell as it was."""
    if levels is None and locations is None and not spare:
        return data
    rows = csv.reader(io.StringIO(data.decode("utf-8")))
    head = next(rows)
    lv, loc = head.index("output_type_id"), head.index("location")
    at = [i for i, h in enumerate(head) if h != spare]
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow([head[i] for i in at])
    w.writerows([r[i] for i in at] for r in rows
                if (levels is None or round(float(r[lv]), 6) in levels)
                and (locations is None or r[loc] in locations))
    return out.getvalue().encode("utf-8")

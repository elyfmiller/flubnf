"""An own-data run's forecasts as the files a hub takes.

A run's exports (app/core/custom_run.py) are hubverse model output under
FluBNF's own names, keyed by the upload's own column. A hub wants its
team's name on them, its own target's name in them and a location column.
bundle() writes that as one zip, from the stored exports alone:

    <team>-<model>/<round's date>-<team>-<model>.csv

which is the layout of a hub's model-output folder. Only names change: the
column target_group becomes location, target becomes the hub's, and every
forecast, level and target_end_date is copied as text, so a forecast cannot
change on the way out.

Hubs date and number their rounds in their own ways. A FluSight round's
reference_date is the day its first week forecast (horizon 0) ends; a
RespiCast round's origin_date is the Wednesday three days after it, and that
week is horizon 1. ``first`` is the hub's first horizon, ``days`` how many
days its round's date falls after the first week forecast ends, and ``date``
its name for the column. The weeks forecast, and so every target_end_date,
are the same whatever these say.

The names follow the rule hubValidations checks (hubcheck's file_name):
letters, digits, "_" and "+", at most 16 characters each, and no "-". The
team and a name for each model are typed once, the models' starting as
MODELS; the target and the round's three are kept per dataset name and the
target its upload names (key), so next week's file keeps them and dates its
files a week on, and another target's under the same name starts afresh. The
target is the file's own when the upload had a target column, until another
is typed. The datasets they were saved for are kept beside them: a file that
reads as the next one of these takes them over (follow), and a run on any
other dataset of the name shows them and makes no hub file until they are
saved on it. All are in app/state/hub_names.json.

Nothing here knows the hub, unless its tasks.json was given (hub_rules):
then found() holds the files against it, and the zip leaves out the levels,
locations and week column it does not take. A hub takes a file only when it
holds model-metadata/<team>-<model>.yml.
"""
from __future__ import annotations

import csv
import io
import json
import re
import zipfile
from datetime import date as _date
from datetime import timedelta
from pathlib import Path

from app.core import custom_run, hub_rules, submit
from app.core.datasets import name_key
from app.core.hubcheck import _ABBR

#: the memory's file, under runs.APP_STATE (read at call time)
NAME = "hub_names.json"
#: an export's model id -> the model part of a hub's file name until
#: another is typed; a run with changed model settings adds MODIFIED
MODELS = {i: i.removeprefix("FluBNF-")
          for i in custom_run.EXPORT_IDS.values()}
MODIFIED = submit.MODIFIED_EXPORT
#: the longest target name taken
TARGET_MAX = 100
#: the first horizon a hub may have, the most days its round's date may
#: fall from the end of the first week forecast, and FluSight's date column
FIRSTS = (0, 1)
MAX_DAYS = 14
DATE = "reference_date"
#: a column name, and the file's other columns, which it cannot be
_COLUMN = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,39}")
OTHERS = ("target", "horizon", "target_end_date", "target_group",
          "location", "output_type", "output_type_id", "value")


#: why names kept under a dataset's name are not used for a run yet
HELD = ("These may be for another dataset of this name. Check them, the "
        "hub's rules too, and save.")
#: how many stored files of a name a save compares with its own
FILES = 12


class HubNameError(ValueError):
    pass


def _path() -> Path:
    from app.core import runs
    return Path(runs.APP_STATE) / NAME


def _load() -> dict:
    try:
        got = json.loads(_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(got, dict):
        return {}
    typed = got.get("models")
    if isinstance(typed, dict):
        # a name typed for an export an earlier version wrote is today's
        # export's, unless that has one of its own
        got["models"] = {
            **{custom_run.current_id(k): v for k, v in typed.items()
               if custom_run.current_id(k) not in ("", k)},
            **{k: v for k, v in typed.items()
               if custom_run.current_id(k) in ("", k)}}
    return got


def own_target(workroot: Path) -> str:
    """The target the upload named, read from a run's first export; "" for
    an upload with no target column (custom_run.target_name's "custom")."""
    for e in custom_run.export_files(workroot):
        try:
            with open(e["path"], encoding="utf-8", newline="") as f:
                said = next(csv.DictReader(f), {}).get("target") or ""
        except (OSError, ValueError, csv.Error):
            said = ""
        return "" if said == custom_run.NO_TARGET else said
    return ""


def key(ds_name: str, own: str = "") -> str:
    """What a hub's target, round and rules are kept under for a dataset
    name and the target its upload names (own_target): two hubs' files may
    have one name."""
    name = name_key(ds_name)
    return json.dumps([name, own], ensure_ascii=False) if own else name


def _slot(had: dict, ds_name: str, own: str) -> str:
    """The key of what is kept for a dataset name and target: its own, else
    the name alone where an earlier version kept it there, for whatever
    target (its record names no dataset)."""
    k, name = key(ds_name, own), name_key(ds_name)
    targets, saved_for = had.get("targets"), had.get("for")
    old = isinstance(targets, dict) and k not in targets \
        and name in targets and not (isinstance(saved_for, dict)
                                     and name in saved_for)
    return name if old else k


def _kept(had: dict, section: str, ds_name: str, own: str):
    """What a section of the memory holds for a dataset name and target;
    None for nothing."""
    kept = had.get(section)
    return kept.get(_slot(had, ds_name, own)) if isinstance(kept, dict) \
        else None


def _saved_for(had: dict, k: str) -> list:
    """The ids of the datasets the names kept under a key were saved for."""
    kept = had.get("for")
    got = kept.get(k) if isinstance(kept, dict) else None
    return [i for i in got if isinstance(i, str)] \
        if isinstance(got, list) else []


def dataset_id(workroot: Path) -> str:
    """The id of the dataset a run was made on, "" when it says none."""
    try:
        got = json.loads((Path(workroot) / "results.json").read_text(
            encoding="utf-8"))["dataset"]["id"]
    except (OSError, ValueError, KeyError, TypeError):
        return ""
    return got if isinstance(got, str) else ""


def _own(ds) -> str:
    """own_target() of the runs on a stored dataset."""
    said = custom_run.target_name(ds)
    return "" if said == custom_run.NO_TARGET else said


def _of_name(ds_name: str, own: str) -> list:
    """The stored datasets of a name and target, newest first."""
    from app.core import datasets as D
    return [d for d in D.list_datasets()
            if name_key(d.name) == name_key(ds_name)
            and _own(d) == own]


def _next_of(old, new) -> bool:
    """datasets.alike, no for a file that cannot be read."""
    from app.core import datasets as D
    try:
        return D.alike(old, new)
    except Exception:
        return False


def follow(ds) -> None:
    """Let a file just stored take over the names kept for the datasets of
    its name and target, where it reads as the next file of one of them
    (datasets.alike). Else, or where that cannot be told, its runs wait for
    a save."""
    own = _own(ds)
    had, k = _load(), key(ds.name, own)
    ids = _saved_for(had, k)
    if ids and ds.id not in ids and any(
            _next_of(d, ds) for d in _of_name(ds.name, own) if d.id in ids):
        try:
            _write({**had, "for": {**had["for"], k: [*ids, ds.id]}})
        except OSError:
            pass                # the file is stored; its names wait


def exports(workroot: Path) -> list:
    """A run's exports, each under today's model id ("model"), whatever the
    version that wrote it called its folder ("name" and "path" say)."""
    return [{**e, "model": mid}
            for e in custom_run.export_files(workroot)
            if (mid := custom_run.current_id(e["model"]))]


def names(ds_name: str, workroot: Path) -> dict:
    """{"team", "target", "models", "first", "days", "date", "held"} for a
    run on the dataset named ``ds_name``: what was typed last for it and its
    upload's target, the target else the upload's own; "" for one still to
    be typed. ``models`` is {export's model id: name}, the typed name else
    model_abbr's; the round's three are FluSight's until others are chosen;
    ``held``: they were kept for other datasets than the run's, and are to
    be saved on it first."""
    had = _load()
    team, own = had.get("team"), own_target(workroot)
    typed = had.get("models") if isinstance(had.get("models"), dict) else {}
    kept = _kept(had, "targets", ds_name, own)
    kept = kept if isinstance(kept, str) else ""
    held = (bool(kept) or hub_rules.has(_slot(had, ds_name, own))) \
        and dataset_id(workroot) not in _saved_for(had, key(ds_name, own))
    models = {}
    for e in exports(workroot):
        m = typed.get(e["model"])
        models[e["model"]] = m if _legal(m) else model_abbr(e["model"])
    return {"team": team if _legal(team) else "",
            "target": kept or own, "models": models, "held": held,
            **_shape(had, ds_name, own)}


def _shape(had: dict, ds_name: str, own: str) -> dict:
    """{"first", "days", "date"} kept for a dataset name and target,
    FluSight's for none."""
    kept = _kept(had, "shapes", ds_name, own)
    kept = kept if isinstance(kept, dict) else {}
    first, days, date = (kept.get(k) for k in ("first", "days", "date"))
    ok = not _shape_why(first, days, date)
    return {"first": first, "days": days, "date": date} if ok else {
        "first": 0, "days": 0, "date": DATE}


def _legal(name) -> bool:
    return isinstance(name, str) and bool(_ABBR.fullmatch(name))


def _shape_why(first, days, date) -> str:
    """Why no round is numbered, dated and named so, or ''."""
    if type(first) is not int or first not in FIRSTS:
        return "Choose whether the hub's horizons start at 0 or 1."
    if type(days) is not int or abs(days) > MAX_DAYS:
        return (f"The round's date must be within {MAX_DAYS} days of the end "
                "of the first week forecast.")
    if not isinstance(date, str) or not _COLUMN.fullmatch(date):
        return ("A date column's name is a letter, then letters, digits or "
                "_, 40 at most.")
    # an extra column of the data may be in the file too, under its name
    if date.casefold() in OTHERS:
        return f"The date column cannot be {date}: the file has one already."
    return ""


def check(team: str, target: str, models: dict | None = None,
          first: int = 0, days: int = 0, date: str = DATE,
          held: bool = False) -> str:
    """Why a hub could not take these names, or ''."""
    if not team:
        return "Type your team's name as the hub has it."
    if not _legal(team):
        return ("A team name is 1 to 16 letters, digits, _ or +, with no "
                "spaces or hyphens.")
    models = list((models or {}).values())
    if not all(_legal(m) for m in models):
        return ("A model name is 1 to 16 letters, digits, _ or +, with no "
                "spaces or hyphens.")
    # letter case aside: their folders would be one on macOS and Windows
    if len({m.casefold() for m in models}) < len(models):
        return "Two models cannot have one name."
    if not target:
        return "Type the target as the hub writes it."
    if len(target) > TARGET_MAX or not target.isprintable():
        return f"A target name is one line of at most {TARGET_MAX} characters."
    return _shape_why(first, days, date) or (HELD if held else "")


def why_not(workroot: Path, hub: dict) -> str:
    """Why a run's files cannot be made under names()'s ``hub``, or '':
    check's reason, or the date column's name being the data's own too."""
    return check(**hub) or clash(workroot, hub["date"])


def clash(workroot: Path, date: str) -> str:
    """Why a run's files cannot have a date column ``date``: their data has
    a column of that name (custom_run.part_cells); or ''."""
    for e in exports(workroot):
        try:
            with open(e["path"], encoding="utf-8", newline="") as f:
                head = next(csv.reader(f), [])
        except (OSError, ValueError, csv.Error):
            continue                        # the download says so
        if date.casefold() in {h.casefold() for h in head
                               if h not in (DATE, *OTHERS)}:
            return (f"The date column cannot be {date}: your data has a "
                    "column of that name.")
    return ""


def first_week(workroot: Path) -> str:
    """The day a run's first week forecast ends ("2026-12-26"), which its
    exports are dated by; "" with none."""
    return next((e["name"][:10] for e in exports(workroot)), "")


def days_after(workroot: Path, text: str) -> int:
    """How many days a typed round's date falls after a run's first week
    forecast ends; HubNameError for no such date."""
    try:
        day = _date.fromisoformat(str(text).strip())
    except ValueError:
        raise HubNameError("Type the round's date as 2026-12-30.") from None
    week = first_week(workroot)
    if not week:
        raise HubNameError("This run wrote no export files.")
    end = _date.fromisoformat(week)
    if abs((day - end).days) > MAX_DAYS:
        raise HubNameError(
            f"{day} is {abs((day - end).days)} days from the first week "
            f"forecast, which ends {end}: a round's date is within "
            f"{MAX_DAYS} days of it.")
    return (day - end).days


def remember(team: str, target: str, ds_name: str,
             models: dict | None = None, first: int | None = None,
             days: int | None = None, date: str | None = None,
             own: str = "", ds_id: str = "") -> dict:
    """Keep the names for the next runs; HubNameError on ones no hub
    takes. The stored names, spaces trimmed and runs of white space one
    space. ``models`` is names()'s, and may name some of them only;
    ``first``, ``days`` and ``date`` left out stay as they were; ``own`` is
    the target the run's upload names (own_target) and ``ds_id`` the run's
    dataset, which they are saved for, with the stored files that read as
    the same one. The datasets they were saved for before stay so only
    where nothing changed."""
    team, target = str(team or "").strip(), " ".join(str(target or "").split())
    models = {k: str(v or "").strip() for k, v in (models or {}).items()}
    had = _load()
    was, k = _shape(had, ds_name, own), key(ds_name, own)
    shape = {"first": was["first"] if first is None else first,
             "days": was["days"] if days is None else days,
             "date": str(date or "").strip() or was["date"]}
    why = check(team, target, models, **shape)
    if why:
        raise HubNameError(why)
    targets, named = had.get("targets"), had.get("models")
    shapes = had.get("shapes")
    named = {**(named if isinstance(named, dict) else {}), **models}
    # against the models of the runs that write both, which this one may not
    for m in models:
        other = _other(m)
        said = named.get(other)
        if (said if _legal(said) else model_abbr(other)).casefold() \
                == models[m].casefold():
            raise HubNameError("Two models cannot have one name: "
                               f"{models[m]} is {other}'s.")
    same = _kept(had, "targets", ds_name, own) == target and was == shape
    ids = _saved_for(had, k) if same else []
    ids += [i for i in _alike(ds_name, own, ds_id, ids) if i not in ids]
    if (old := _slot(had, ds_name, own)) != k and not hub_rules.has(k):
        hub_rules.copy(old, k)
    saved_for = had.get("for")
    kept = {**had, "team": team, "models": named,
            "targets": {**(targets if isinstance(targets, dict) else {}),
                        k: target},
            "shapes": {**(shapes if isinstance(shapes, dict) else {}),
                       k: shape},
            "for": {**(saved_for if isinstance(saved_for, dict) else {}),
                    k: ids}}
    _write(kept)
    return {"team": team, "target": target, "models": models, **shape}


def _alike(ds_name: str, own: str, ds_id: str, have: list) -> list:
    """A dataset's id and those of the newest stored files that read as the
    same dataset, ``have`` aside: last week's file keeps the names saved on
    this week's."""
    if not ds_id:
        return []
    files = _of_name(ds_name, own)
    mine = next((d for d in files if d.id == ds_id), None)
    others = [d for d in files if d.id not in (ds_id, *have)][:FILES]
    return [ds_id, *(d.id for d in others if mine and _next_of(d, mine))]


def _write(kept: dict) -> None:
    import os
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(kept, ensure_ascii=False, sort_keys=True),
                   encoding="utf-8")
    os.replace(tmp, p)


def rules(ds_name: str, own: str = "") -> dict | None:
    """The hub's rules kept for a dataset name and target (hub_rules.kept);
    None for none."""
    return hub_rules.kept(key(ds_name, own)) \
        or hub_rules.kept(_slot(_load(), ds_name, own))


def set_rules(ds_name: str, own: str, ds_id: str, raw: bytes | None) -> None:
    """Keep a hub's tasks.json for a dataset name and target, or with None
    forget the one kept; HubRulesError for another file. A run on a dataset
    the names were not saved for changes them for every other, which then
    wait for a save."""
    had, k = _load(), key(ds_name, own)
    if raw is None:
        hub_rules.drop(k)
        hub_rules.drop(_slot(had, ds_name, own))
    else:
        hub_rules.keep(k, raw)
    ids = _saved_for(had, k)
    if ids and ds_id not in ids:
        _write({**had, "for": {**had["for"], k: []}})


def _other(model_id: str) -> str:
    """The other model a run writes beside this one: its settings changed
    too, or neither's."""
    base = model_id.removesuffix(MODIFIED)
    return next(m for m in MODELS if m != base) + model_id[len(base):]


def model_abbr(model_id: str) -> str:
    """The model part of a hub's file name for an export's model id, until
    one is typed."""
    base = model_id.removesuffix(MODIFIED)
    return MODELS[base] + (MODIFIED if base != model_id else "")


def round_date(day: str, days: int) -> str:
    """The hub's date for the round an export is dated ``day``."""
    return str(_date.fromisoformat(day) + timedelta(days=days))


def files(workroot: Path, team: str, models: dict | None = None,
          days: int = 0) -> list:
    """[(the path in the zip, the export's path)] of a run, in its exports'
    order."""
    out = []
    for e in exports(workroot):
        # <reference date>-<model>
        ref = round_date(e["name"][:10], days)
        who = f"{team}-{(models or {}).get(e['model']) or model_abbr(e['model'])}"
        out.append((f"{who}/{ref}-{who}.csv", Path(e["path"])))
    return out


def hub_csv(path: Path, target: str, first: int = 0, days: int = 0,
            date: str = DATE) -> bytes:
    """An export as the hub's file: target_group is location, target the
    hub's name, the horizons and the round's date the hub's own (the
    module's text), every other cell the export's own text."""
    with open(path, encoding="utf-8", newline="") as f:
        rows = csv.reader(f)
        head = next(rows)
        at, ref, hz = (head.index(h) for h in ("target", DATE, "horizon"))
        named = {"target_group": "location", DATE: date}
        out = io.StringIO()
        w = csv.writer(out, lineterminator="\n")
        w.writerow([named.get(h, h) for h in head])
        for r in rows:
            r[at] = target
            r[ref], r[hz] = round_date(r[ref], days), int(r[hz]) + first
            w.writerow(r)
    return out.getvalue().encode("utf-8")


def found(workroot: Path, hub: dict, rules: list) -> dict:
    """What a hub's rules (hub_rules.tasks) say of a run's files under
    names()'s ``hub``: hub_rules.check_all's."""
    return hub_rules.check_all(rules, [
        hub_csv(Path(e["path"]), hub["target"], hub["first"], hub["days"],
                hub["date"]) for e in exports(workroot)])


def bundle(workroot: Path, team: str, target: str,
           models: dict | None = None, first: int = 0, days: int = 0,
           date: str = DATE, rules: list | None = None,
           held: bool = False) -> tuple:
    """(file name, bytes) of a run's zip, the same bytes every time; with a
    hub's ``rules``, without what it does not take. HubNameError with names
    no hub takes, FileNotFoundError for a run with no exports."""
    why = why_not(workroot, {"team": team, "target": target,
                             "models": models, "first": first, "days": days,
                             "date": date, "held": held})
    if why:
        raise HubNameError(why)
    listed = files(workroot, team, models, days)
    if not listed:
        raise FileNotFoundError("This run wrote no export files.")
    ref = listed[0][0].split("/", 1)[1][:10]
    data = [hub_csv(path, target, first, days, date) for _, path in listed]
    if rules:
        data = [hub_rules.cut(d, **keep) for d, keep in zip(
            data, hub_rules.check_all(rules, data)["keep"])]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for (name, _), text in zip(listed, data):
            # dated the round's date, not the download; a zip has no
            # year before 1980
            day = max((1980, 1, 1), tuple(map(int, ref.split("-"))))
            entry = zipfile.ZipInfo(name, (*day, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o644 << 16
            z.writestr(entry, text)
    return f"{ref}-{team}.zip", buf.getvalue()

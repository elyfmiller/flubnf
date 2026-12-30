"""An own-data run's forecasts as the files a hub takes.

A run's exports (app/core/custom_run.py) are hubverse model output under
FluBNF's own names, keyed by the upload's own column. A hub wants its
team's name on them, its own target's name in them and a location column.
bundle() writes that as one zip, from the stored exports alone:

    <team>-<model>/<reference date>-<team>-<model>.csv

which is the layout of a hub's model-output folder. Only names change: the
column target_group becomes location, target becomes the hub's, and every
other cell is copied as text, so a forecast cannot change on the way out.

The names follow the rule hubValidations checks (hubcheck's file_name):
letters, digits, "_" and "+", at most 16 characters each, and no "-". The
team is typed once; the target is kept per dataset name, so next week's
upload under the same name keeps it, and is the file's own when the upload
had a target column. Both are in app/state/hub_names.json.

Nothing here knows the hub: which locations, dates and targets it accepts
is its own validation's to say.
"""
from __future__ import annotations

import csv
import io
import json
import zipfile
from pathlib import Path

from app.core import custom_run
from app.core.hubcheck import _ABBR
from app.core.knobs import MODIFIED_SUFFIX

#: the memory's file, under runs.APP_STATE (read at call time)
NAME = "hub_names.json"
#: an export's model id -> the model part of a hub's file name; a run with
#: changed model settings adds MODIFIED ("-" is not allowed there)
MODELS = {i: i.removeprefix("FluBNF-").removesuffix("-PF")
          for i in custom_run.EXPORT_IDS.values()}
MODIFIED = "_mod"
#: the longest target name taken
TARGET_MAX = 100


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
    return got if isinstance(got, dict) else {}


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


def names(ds_name: str, workroot: Path) -> dict:
    """{"team", "target"} for a run on the dataset named ``ds_name``: what
    was typed last, the target else the upload's own; "" for one still to
    be typed."""
    had = _load()
    team, targets = had.get("team"), had.get("targets")
    target = (targets.get(ds_name) if isinstance(targets, dict) else None) \
        or own_target(workroot)
    team = team if isinstance(team, str) and _ABBR.match(team) else ""
    return {"team": team, "target": target if isinstance(target, str) else ""}


def check(team: str, target: str) -> str:
    """Why a hub could not take these names, or ''."""
    if not team:
        return "Type your team's name as the hub has it."
    if not _ABBR.match(team):
        return ("A team name is 1 to 16 letters, digits, _ or +, with no "
                "spaces or hyphens.")
    if not target:
        return "Type the target as the hub writes it."
    if len(target) > TARGET_MAX or not target.isprintable():
        return f"A target name is one line of at most {TARGET_MAX} characters."
    return ""


def remember(team: str, target: str, ds_name: str) -> dict:
    """Keep the names for the next runs; HubNameError on ones no hub
    takes. The stored names, spaces trimmed."""
    import os
    team, target = str(team or "").strip(), str(target or "").strip()
    why = check(team, target)
    if why:
        raise HubNameError(why)
    had = _load()
    targets = had.get("targets")
    kept = {**had, "team": team,
            "targets": {**(targets if isinstance(targets, dict) else {}),
                        str(ds_name): target}}
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(kept, ensure_ascii=False, sort_keys=True),
                   encoding="utf-8")
    os.replace(tmp, p)
    return {"team": team, "target": target}


def model_abbr(model_id: str) -> str:
    """The model part of a hub's file name for an export's model id."""
    base = model_id.removesuffix(MODIFIED_SUFFIX)
    return MODELS[base] + (MODIFIED if base != model_id else "")


def files(workroot: Path, team: str) -> list:
    """[(the path in the zip, the export's path)] of a run, in its exports'
    order."""
    out = []
    for e in custom_run.export_files(workroot):
        ref = e["name"][:10]                       # <reference date>-<model>
        who = f"{team}-{model_abbr(e['model'])}"
        out.append((f"{who}/{ref}-{who}.csv", Path(e["path"])))
    return out


def hub_csv(path: Path, target: str) -> bytes:
    """An export as the hub's file: target_group is location, target the
    hub's name, every other cell the export's own text."""
    with open(path, encoding="utf-8", newline="") as f:
        rows = csv.reader(f)
        head = next(rows)
        at = head.index("target")
        out = io.StringIO()
        w = csv.writer(out, lineterminator="\n")
        w.writerow(["location" if h == "target_group" else h for h in head])
        for r in rows:
            w.writerow([*r[:at], target, *r[at + 1:]])
    return out.getvalue().encode("utf-8")


def bundle(workroot: Path, team: str, target: str) -> tuple:
    """(file name, bytes) of a run's zip. HubNameError with names no hub
    takes, FileNotFoundError for a run with no exports."""
    why = check(team, target)
    if why:
        raise HubNameError(why)
    listed = files(workroot, team)
    if not listed:
        raise FileNotFoundError("This run wrote no export files.")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, path in listed:
            z.writestr(name, hub_csv(path, target))
    ref = listed[0][0].split("/", 1)[1][:10]
    return f"{ref}-{team}.zip", buf.getvalue()

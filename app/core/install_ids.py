"""The team and model names this install's hub files carry.

A hub knows a team by its own registration (model-metadata/<team>-<model>
.yml), so the names belong to an install, not to the code. They are in
<state>/hub_ids.json:

    {"v": 1, "team": ..., "models": {submit.MODEL_ABBR key: name},
     "from": "stored files" or "entered", "since": <UTC>}

An install with no record writes export files only, under FluBNF's own
names (submit.OWN_IDS), until a team's names are entered (enter). One that
already holds files under submit.HUB_IDS, the names every version before
the record wrote, has them recorded by itself (ensure), so it goes on
under the same names with nothing to enter. The record lost with its state
folder leaves an install with no names: the safe failure, since it can then
write no file under another team's. Names can be changed until a file
carries them: from then on Output, the archive and the hub's record know
the install's files by them.
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

NAME = "hub_ids.json"
#: where a record came from
STORED, ENTERED = "stored files", "entered"


class IdsError(ValueError):
    pass


def _path() -> Path:
    from app.core import runs
    return Path(runs.APP_STATE) / NAME


def _checked(got) -> dict | None:
    """{"team", "models"} of a record, None when it is not one."""
    from app.core.submit import HUB_IDS
    if not isinstance(got, dict) or not isinstance(got.get("models"), dict):
        return None
    ids = {"team": got.get("team"),
           "models": {m: got["models"].get(m) for m in HUB_IDS["models"]}}
    return None if why_not(ids["team"], ids["models"]) else ids


def _stored(of: dict) -> bool:
    """Whether this install holds a file under the names `of`, -modified
    included: in a run's folder, in the archive, or by a run's record."""
    from app.core import runs
    state = Path(runs.APP_STATE)
    ids = tuple(f"{of['team']}-{m}" for m in of["models"].values())
    for sub in ("workroots", "archive"):
        for d in (state / sub).glob("*/submission/*"):
            if d.name.startswith(ids):
                return True
    db = state / "ledger.sqlite"
    if not db.is_file():
        return False
    import sqlite3
    try:
        con = sqlite3.connect(f"{db.absolute().as_uri()}?mode=ro", uri=True)
        try:
            return any(con.execute(
                "SELECT 1 FROM runs WHERE instr(outcome_json, ?) LIMIT 1",
                (f'"{i}',)).fetchone() for i in ids)
        finally:
            con.close()
    except sqlite3.Error:
        return False


#: what read() found: the record's path -> ((mtime, size), names). Pages ask
#: for a name many times over, and the answer with no record takes a look
#: through the run folders; that one stands for the process
_READ: dict = {}


def read() -> dict | None:
    """The names this install's hub files carry, {"team", "models": {member
    key: name}}; None for an install with none. An install whose record is
    not written yet (ensure) reads as it will be."""
    from app.core.submit import HUB_IDS
    p = _path()
    try:
        st = p.stat()
        key = (st.st_mtime_ns, st.st_size)
    except OSError:
        key = None
    held = _READ.get(p)
    if held is None or held[0] != key:
        if key is None:
            ids = HUB_IDS if _stored(HUB_IDS) else None
        else:
            try:
                ids = _checked(json.loads(p.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                ids = None
        held = _READ[p] = (key, ids)
    ids = held[1]
    return ids and {"team": ids["team"], "models": dict(ids["models"])}


def damaged() -> bool:
    """Whether there is a record that cannot be read or names nothing."""
    return _path().exists() and read() is None


def _write(ids: dict, whence: str) -> dict:
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"v": 1, **ids, "from": whence, "since":
                               time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                             time.gmtime())}, indent=1),
                   encoding="utf-8")
    os.replace(tmp, p)
    return ids


def ensure() -> dict | None:
    """read(), and the record written for an install that holds files under
    submit.HUB_IDS and has none. A record there is never replaced, a
    damaged one included."""
    ids = read()
    if ids is not None and not _path().exists():
        _write(ids, STORED)
    return ids


def why_not(team, models: dict) -> str:
    """Why a hub could not take these names, or ''."""
    from app.core.hubcheck import _ABBR
    for what, name in (("team", team), *(("model", m)
                                         for m in models.values())):
        if not isinstance(name, str) or not name:
            return f"Type your {what}'s name as the hub has it."
        if not re.fullmatch(_ABBR, name):
            return (f"A {what} name is 1 to 16 letters, digits, _ or +, "
                    "with no spaces or hyphens.")
    # letter case aside: their folders would be one on macOS and Windows
    if len({m.casefold() for m in models.values()}) < len(models):
        return "Two models cannot have one name."
    return ""


def can_enter() -> bool:
    """Whether names can be typed: none are recorded, or no file carries
    the ones that are."""
    ids = read()
    return ids is None or not _stored(ids)


def enter(team: str, models: dict) -> dict:
    """Record a team's names; IdsError on names no hub takes, on FluBNF's
    own, and once a file carries the recorded ones (can_enter)."""
    from app.core.submit import HUB_IDS, OWN_TEAM
    if not can_enter():
        raise IdsError("Your files carry the names saved already, so they "
                       "stay.")
    ids = {"team": str(team or "").strip(),
           "models": {m: str(models.get(m) or "").strip()
                      for m in HUB_IDS["models"]}}
    why = why_not(ids["team"], ids["models"])
    if not why and ids["team"].casefold() == OWN_TEAM.casefold():
        why = (f"{OWN_TEAM} is what export files are called: type your own "
               "team's name.")
    if why:
        raise IdsError(why)
    return _write(ids, ENTERED)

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
write no file under another team's. A record that cannot be read names
nothing either, unless a stored file under submit.HUB_IDS answers for it. Names
can be changed while no stored file carries them: Output, the archive and
the hub's record know the install's files by them.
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


def _ids_of(names: dict) -> tuple:
    return tuple(f"{names['team']}-{m}" for m in names["models"].values())


def _held(names: dict) -> bool:
    """Whether a stored file carries `names`, -modified included: in a
    run's folder or in the archive."""
    from app.core import runs
    ids = _ids_of(names)
    return any(d.name.startswith(tuple(i + "-" for i in ids)) or d.name in ids
               for sub in ("workroots", "archive")
               for d in (Path(runs.APP_STATE) / sub).glob("*/submission/*"))


def _stored(names: dict) -> bool:
    """Whether this install has written a file under `names`: one it holds
    (_held), or one its ledger records, its folder since deleted. Raises
    sqlite3.Error for a ledger that cannot be read."""
    from app.core import runs
    if _held(names):
        return True
    db = Path(runs.APP_STATE) / "ledger.sqlite"
    if not db.is_file():
        return False
    import sqlite3
    con = sqlite3.connect(f"{db.absolute().as_uri()}?mode=ro", uri=True)
    try:
        return any(con.execute(
            "SELECT 1 FROM runs WHERE instr(outcome_json, ?) LIMIT 1",
            (f'"{i}',)).fetchone() for i in _ids_of(names))
    finally:
        con.close()


#: what read() found: the record's path -> (what it was read from, names).
#: Pages ask for a name many times over, and the answer with no record takes
#: a look through the run folders
_READ: dict = {}


def _seen(p: Path) -> tuple:
    """What an answer rests on: the record, and the folders of the runs and
    the archive, whose times move as a run's comes or goes."""
    def of(q):
        try:
            st = q.stat()
        except OSError:
            return None
        return (st.st_mtime_ns, st.st_size)
    return (of(p), of(p.parent / "workroots"), of(p.parent / "archive"),
            (p.parent / "ledger.sqlite").exists())


def read() -> dict | None:
    """The names this install's hub files carry, {"team", "models": {member
    key: name}}; None for an install with none. An install whose record is
    not written yet (ensure) reads as it will be."""
    import sqlite3
    from app.core.submit import HUB_IDS
    p = _path()
    key = _seen(p)
    held = _READ.get(p)
    if held is None or held[0] != key:
        if key[0] is None:
            try:
                ids = HUB_IDS if _stored(HUB_IDS) else None
            except sqlite3.Error:
                return None                 # not an answer to keep
        else:
            # a file here, not the ledger's word: names may have been typed
            # since the files it remembers were deleted
            ids = _recorded() or (HUB_IDS if _held(HUB_IDS) else None)
        held = _READ[p] = (key, ids)
    ids = held[1]
    return ids and {"team": ids["team"], "models": dict(ids["models"])}


def damaged() -> bool:
    """Whether there is a record that cannot be read or names nothing, and
    no stored file answers for it."""
    return _path().exists() and read() is None


def typed() -> bool:
    """Whether the recorded names were entered, not read from the files."""
    try:
        return json.loads(_path().read_text(encoding="utf-8")
                          ).get("from") == ENTERED and read() is not None
    except (OSError, ValueError, AttributeError):
        return False


def _write(ids: dict, whence: str) -> dict:
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f"{NAME}.{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump({"v": 1, **ids, "from": whence, "since": time.strftime(
            "%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, fh, indent=1)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, p)
    return ids


def ensure() -> dict | None:
    """read(), and the record written for an install whose files under
    submit.HUB_IDS answer for it: it has none, or one that cannot be read.
    A record that can be read is never replaced, nor a damaged one no file
    answers for."""
    ids = read()
    if ids is not None and _recorded() is None:
        _write(ids, STORED)
    return ids


def _recorded() -> dict | None:
    """The names the record itself holds; None for none, or a damaged one."""
    try:
        return _checked(json.loads(_path().read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return None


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
    """Whether names can be typed: none are recorded, or no stored file
    carries the ones that are."""
    ids = read()
    return ids is None or not _held(ids)


def enter(team: str, models: dict) -> dict:
    """Record a team's names; IdsError on names no hub takes, on FluBNF's
    own, and while a stored file carries the recorded ones (can_enter)."""
    from app.core.submit import HUB_IDS, OWN_TEAM
    if not can_enter():
        raise IdsError("Stored files carry the saved names. To change them, "
                       "delete those runs and report archives under Storage.")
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

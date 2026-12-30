"""Which data the console shows: your own datasets ("own") or the FluSight
hub ("hub"). The header's switch (base.html) says which, and every tab link
carries it.

A bare address (/data, /forecast, /output, /retro) is the FluSight hub's, as
it always was; ?tab=own is your data's, and so is any address that names a
dataset. Home and the pages with one view for both (Storage, Models,
Methods, Sandbox) follow the source last shown, kept with the dataset last
opened in app/state/last_source.json, the only thing written here.

A page with a view for each source says which it drew with page(), whose
answer goes into its template's context.
"""
from __future__ import annotations

import json
from pathlib import Path

OWN, HUB = "own", "hub"

#: the memory's file (under runs.APP_STATE, read at call time so the test
#: suite's state folder applies)
NAME = "last_source.json"

#: the tabs, in the header's order; TWO_VIEWS have a view for each source
TABS = (("Home", "/"), ("Data", "/data"), ("Forecast", "/forecast"),
        ("Output", "/output"), ("Retrospective", "/retro"),
        ("Storage", "/storage"), ("Models", "/models"),
        ("Methods", "/methods"), ("Sandbox", "/sandbox"))
TWO_VIEWS = ("Data", "Forecast", "Output", "Retrospective")


def _path() -> Path:
    from app.core import runs as _runs
    return Path(_runs.APP_STATE) / NAME


def _load() -> dict:
    try:
        got = json.loads(_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return got if isinstance(got, dict) else {}


def from_ledger() -> str:
    """HUB for a ledger that holds a FluSight run, OWN for one that does
    not (or none yet), "" for one that could not be read."""
    from app.core.runs import APP_STATE, Ledger
    try:
        if not (Path(APP_STATE) / "ledger.sqlite").is_file():
            return OWN
        return HUB if Ledger().rows(limit=1, hub_only=True) else OWN
    except Exception:
        return ""


def default() -> str:
    """The source of a console where none was shown yet: your data, unless
    the ledger holds a FluSight run (a console that forecasts the hub opens
    on it, as before) or cannot be read."""
    return from_ledger() or HUB


def current() -> str:
    """The source last shown, else the default."""
    got = _load().get("source")
    return got if got in (OWN, HUB) else default()


def dataset() -> str:
    """The id of the dataset last opened ("" for none); it may since have
    been deleted (pick)."""
    got = _load().get("dataset")
    return got if isinstance(got, str) else ""


def pick(ids) -> str:
    """The dataset a "Your data" tab opens on: the one last opened while it
    is stored, else the first of ``ids``; "" with none."""
    ids = list(ids)
    last = dataset()
    return last if last in ids else (ids[0] if ids else "")


def remember(source: str, ds_id: str = "") -> None:
    """Keep the source shown and, when one was opened, the dataset. Written
    only on a change; never raises (a read-only disk only loses the
    memory)."""
    had = _load()
    if "source" not in had and not ds_id and source == OWN == default():
        return              # a new console's own opening: no choice yet
    kept = {**had, "source": source, **({"dataset": ds_id} if ds_id else {})}
    if kept == had:
        return
    p = _path()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(kept, sort_keys=True), encoding="utf-8")
        tmp.replace(p)
    except OSError:
        pass


def page(source: str, ds_id: str = "") -> dict:
    """What a page that shows ``source`` adds to its context, remembered
    for the pages that follow it."""
    remember(source, ds_id)
    return {"page_source": source}


def tab_href(href: str) -> str:
    """A tab's address for the source last shown, for a link on a page with
    one view for both."""
    return f"{href}?tab=own" if current() == OWN else href


def header(active: str = "", shown: str = "") -> dict:
    """The header: ``source`` (``shown``, else the source last shown),
    ``tabs`` [(address, name)] each carrying it, and ``own``/``hub``, the
    switch's two addresses: the same tab for the other source, or its Home
    from a page with no view of its own for each."""
    src = shown if shown in (OWN, HUB) else current()
    if src == HUB and "source" not in _load() and from_ledger() == HUB:
        # a FluSight console whose first page is one with no source of its
        # own: it stays on FluSight when its ledger is cleared (a ledger
        # that could not be read says nothing of the console)
        remember(HUB)
    tabs = [(f"{href}?tab=own" if src == OWN and name in TWO_VIEWS else href,
             name) for name, href in TABS]
    here = dict(TABS).get(active, "") if active in TWO_VIEWS else ""
    return {"source": src, "tabs": tabs,
            "own": f"{here}?tab=own" if here else "/?tab=own",
            "hub": here or "/?tab=hub"}

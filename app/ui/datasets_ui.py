"""Custom datasets in the console: upload, browse, forecast and replay.

Routes (an APIRouter included by app/ui/server.py; the same-host guard
covers every POST, and each GET that returns dataset content checks the
Host header too, since an upload may be private data):

  POST /data/datasets/check            check an upload without storing it:
                                       JSON with the result box's HTML (every
                                       problem, a column mapping, or a
                                       preview) for static/dataset_upload.js
  POST /data/datasets                  store an upload (size capped before
                                       and while parsing), then open it where
                                       `next` says: data, forecast or replay
  POST /data/datasets/{id}/delete      delete, with the name as confirmation
  POST /storage/datasets/{id}/delete   delete from the Storage tab, with its
                                       runs' workroots (the name confirms)
  POST /run/dataset                    a forecast on a dataset
  POST /retro/dataset/run              replay a week range on a dataset
  GET  /retro/dataset/{id}/{stamp}     one replay's results

and the context builders the tab routers (app/ui/routes) call when a page
is opened with `?source=<dataset id>` (Data, Forecast, /api/series). A
dataset is never the default source: every page and run opts in by naming
it.

Load it through app.ui.server (as uvicorn and site_build do): server
registers the sandbox_storage and dataset_upload_mb Jinja globals the
dataset pages render with and starts the startup warm pass; importing this
module on its own does neither.

Sections: the store's view (get_dataset, dataset_rows, choices, busy_with);
Data tab (data_context, the check and upload routes, delete, api_series;
the upload box's form reading and result box are app/ui/dataset_upload.py);
Forecast tab (the Model settings panel, forecast_page, /run/dataset and
run_worker, run_page_extra); Storage tab (storage_rows, delete_everything);
Retrospective (retro_context, the replay routes and replay_worker).
"""
from __future__ import annotations

import json
import time
from datetime import date as _date
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, Form, Request
from fastapi.responses import (HTMLResponse, JSONResponse, PlainTextResponse,
                               RedirectResponse)
from starlette.concurrency import run_in_threadpool

from app.core import runs as _runs
from app.core.runs import GROUNDHOG_OWN_DATA, SIHRS_FILTER, Ledger
from app.ui import (forms, pipeline, retro_seasons, run_marker, shared,
                   source, templating, versions)
from app.ui import forecast_aids as _fa
from app.ui.dataset_upload import (TOO_MANY_FILES, _LONE, _capped_form,
                                   _chosen, _files_of, _form_columns, _kind_field,
                                   _lone_snapshot, _message_view, _places_of,
                                   _read_before, _stored_before,
                                   _too_many_message, _whole_dates,
                                   check_status, check_view, render_check)
from app.ui import state as ui_state
from app.ui.routes import data as data_routes
from app.ui.routes import storage as storage_routes

router = APIRouter()

#: what the forecast form last held, per dataset (never the hub's _last_form)
_LAST: dict = {}
#: the replay a worker is running now: {"id", "stamp"} or {}
_REPLAY: dict = {}
#: what "Replay this" just stored, for the replay card it opens (one slot,
#: taken by the card's next render): {dataset id: {"text", "warnings"}}
_STORED: dict = {}

#: the Groundhog wherever it runs on a dataset (exported as FluBNF-Groundhog)
GROUNDHOG = GROUNDHOG_OWN_DATA
#: the SIHRS on a dataset, which never takes the Oracle step (exported as
#: FluBNF-SIHRS)
FILTER = SIHRS_FILTER
#: the dataset members as the Forecast form names them
ENGINE_NAMES = {"all": f"Both: {FILTER} + {GROUNDHOG}",
                "pf": f"{FILTER} only",
                "analogue": f"{GROUNDHOG} only"}
#: the members as the Retrospective card's replay form names them
REPLAY_ENGINE_NAMES = {"analogue": f"{GROUNDHOG} only",
                       "all": f"{GROUNDHOG} and {FILTER}"}
#: fan and table names on dataset pages
MEMBER_NAMES = {"pf": FILTER, "analogue": GROUNDHOG}
#: the upload body may exceed the file by a locations file (at most
#: datasets.PLACES_BYTES) and the multipart framing and fields
FORM_SLACK = 5_000_000 + 64 * 1024
#: where a stored upload opens (the upload box's buttons post `next`)
NEXT_PAGES = ("data", "forecast", "replay")
#: the forms the Data tab's upload box returns to ("then"; the address's
#: then=, from the "Upload a dataset" links on those forms)
UPLOAD_THEN = ("forecast", "replay")

def _D():
    from app.core import datasets
    return datasets


    # a dataset run's exports carry the upload: the global middleware
    # (shared._same_host_guard) already serves them to localhost only
def get_dataset(ds_id):
    """The stored dataset, or None for a malformed or unknown id."""
    D = _D()
    if not D.valid_id(ds_id):
        return None
    try:
        return D.get(ds_id)
    except (D.DatasetError, ValueError, OSError):      # or a damaged one
        return None


def _name_of(ds) -> str:
    return _D().name_key(ds.name)


def earlier_files(items) -> set:
    """The ids, among stored datasets newest first (list_datasets), that a
    newer upload has under the same name: last week's file, once this
    week's is stored. Nothing is merged or removed; the pages show the
    newest first and mark the others."""
    seen, out = set(), set()
    for ds in items:
        k = _name_of(ds)
        (out.add(ds.id) if k in seen else seen.add(k))
    return out


def _earlier_ids() -> set:
    try:
        return earlier_files(_D().list_datasets())
    except Exception:
        return set()


def stored_when(ds) -> str:
    """When a dataset was stored, in this computer's time: '2026-12-22
    14:03'; '' when its record does not say."""
    import calendar
    try:
        made = calendar.timegm(time.strptime(str(ds.meta.get("created")),
                                             "%Y-%m-%dT%H:%M:%SZ"))
    except ValueError:
        return ""
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(made))


def _another(old, new) -> str:
    """Why a file is more likely another dataset under the same name than
    the next one, or "": another target, or other values in most of the
    weeks and groups both hold (two hubs name their files alike)."""
    was, now = old.meta.get("target"), new.meta.get("target")
    pw, pn = part_of(old), part_of(new)
    if pw.casefold() == pn.casefold():
        pw = pn                                # "Adult", then "adult"
    if was and now and was != now:
        why = f"This file's target is {now}; the file before's was {was}"
    elif pw and pn and pw != pn:
        why = f"This file is read for {pn}; the file before was for {pw}"
    elif pw != pn:
        said = (new if pn else old).meta["options"]["part"]
        column = " and ".join(said["columns"])
        why = (f"This file is read for {column} {pn}; the file before had no "
               f"{column} to choose" if pn else
               f"This file has no {column} to choose; the file before was "
               f"read for {pw}")
    else:
        a, b = old.truth(), new.truth()
        both = a.keys() & b.keys()
        if len(both) < 10 or 2 * sum(a[k] != b[k] for k in both) <= len(both):
            return ""
        why = "Most of the values both files hold differ"
    return f"{why}. If this is another dataset, store it under another name."


def what_changed(old, new) -> tuple:
    """(line, warnings) comparing a dataset's file with the one before it
    under the same name, on their final data: the weeks and groups added,
    the values revised or filled in, and, as warnings, what the new file no
    longer holds and a change of kind."""
    a, b = old.truth(), new.truth()
    wa, wb = {d for _, d in a}, {d for _, d in b}
    ga, gb = set(old.groups), set(new.groups)

    def n(k, word):
        return f"{k:,} {word}{'' if k == 1 else 's'}"

    def span(days):
        """The weeks named: one, a run of them, or the first and last."""
        first, last = days[0], days[-1]
        if len(days) == 1:
            return f"({first})"
        run = (_date.fromisoformat(last)
               - _date.fromisoformat(first)).days == 7 * (len(days) - 1)
        return f"({first} to {last})" if run else f"({first} ... {last})"
    added, gone = sorted(wb - wa), sorted(wa - wb)
    lost = [g for g in old.groups if g not in gb]
    joined = [g for g in new.groups if g not in ga]
    revised = sum(1 for k in a.keys() & b.keys() if a[k] != b[k])
    # a value one file has and the other leaves out, in a week and a group
    # both hold: a cell gone missing, or one filled in since
    empty = sum(1 for g, d in a.keys() - b.keys() if g in gb and d in wb)
    filled = sum(1 for g, d in b.keys() - a.keys() if g in ga and d in wa)
    pa, pb = old.populations, new.populations
    pops = sum(1 for g in pa.keys() & pb.keys() if pa[g] != pb[g])
    said = []
    if added:
        said.append(f"{n(len(added), 'new week')} {span(added)}")
    if joined:
        said.append(n(len(joined), "new group"))
    if filled:
        said.append(f"{n(filled, 'earlier value')} filled in")
    if revised:
        said.append(f"{n(revised, 'earlier value')} changed")
    if pops:
        said.append(f"{n(pops, 'population')} changed")
    if not (revised or filled or empty):
        said.append("no earlier value changed")
    warn = [w] if (w := _another(old, new)) else []
    if old.vintage_true and not new.vintage_true:
        warn.append("The file before held snapshots (as_of) and this one "
                    "does not: a replay on it reads today's values, not each "
                    "week's own.")
    if empty:
        warn.append(f"{n(empty, 'value')} the file before held "
                    f"{'is' if empty == 1 else 'are'} missing from this one, "
                    "in weeks and groups both hold.")
    if gone:
        warn.append(f"The file before held {n(len(gone), 'week')} this one "
                    f"does not {span(gone)}.")
    if lost:
        warn.append("Groups the file before held and this one does not: "
                    + ", ".join(lost[:5])
                    + (f" and {len(lost) - 5} more." if len(lost) > 5
                       else "."))
    if pa and not pb:
        warn.append(f"The file before had populations and this one has none: "
                    f"{FILTER} cannot run on it.")
    if old.kind != new.kind:
        words = {"count": "counts", "rate": "rates"}
        warn.append(f"Read as {words.get(new.kind, new.kind)}; the file "
                    f"before was {words.get(old.kind, old.kind)}.")
    return ("Since the file before: " + ", ".join(said) + "." if said
            else "", warn)


def _after_the_file_before(ds) -> tuple:
    """(line, warnings) for a dataset just stored: what_changed since the
    newest other file of its name, whose Forecast settings the new one
    takes over (never those of a file that reads as another dataset, and
    then the names kept for a hub wait to be saved again). ("", []) when
    there is none, or when one of the stored files cannot be read: the new
    file is stored whatever they hold."""
    try:
        before = [d for d in _D().list_datasets()
                  if d.id != ds.id and _name_of(d) == _name_of(ds)
                  and not damaged(d)]
        if not before:
            return "", []
        prev = before[0]
        said = what_changed(prev, ds)
        _hold_hub_names(before, ds)
    except Exception:
        return "", []
    kept = _LAST.get(prev.id)
    if kept and ds.id not in _LAST and prev.pf_eligible == ds.pf_eligible \
            and prev.kind == ds.kind and not _another(prev, ds):
        dates = ds.forecast_dates()
        held = [g for g in kept.get("locations") or []
                if g == "all" or g in ds.groups]
        _LAST[ds.id] = {**kept, "locations": held or ["all"],
                        "forecast_date": dates[-1] if dates else "",
                        "ms_refused": False}
    return said


def _hold_hub_names(before: list, ds) -> None:
    """Hold back the names kept for a hub (hub_export.hold) when a file just
    stored reads as another dataset than the newest of its name and target.
    Another target's are kept apart from its own already."""
    from app.core import hub_export
    own = ds.meta.get("target")
    prev = next((d for d in before if d.meta.get("target") == own), None)
    if prev is not None and _another(prev, ds):
        hub_export.hold(ds.name, own or "")


def dataset_rows() -> list:
    """The Data tab's list: one row per stored dataset; "earlier" is when
    a file was stored that a newer one of the same name follows, else '';
    "before": it is the newest of a name with files before it."""
    out = []
    try:
        items = _D().list_datasets()
    except Exception:
        return out
    earlier = earlier_files(items)
    followed = {_name_of(ds) for ds in items if ds.id in earlier}
    for ds in items:
        m = ds.meta
        try:
            weeks = len(ds.weeks())
        except Exception:
            weeks = 0
        out.append({
            "id": ds.id, "name": ds.name, "groups": len(ds.groups),
            "group_names": ds.groups, "weeks": weeks,
            "first": m["date_range"][0], "last": m["date_range"][-1],
            "kind": ds.kind, "population": ds.has_population,
            "vintages": ds.has_as_of, "n_vintages": len(ds.vintages()),
            "national": ds.national_group, "pf": ds.pf_eligible,
            "format": m.get("format"), "target": m.get("target"),
            "warnings": m.get("warnings") or [],
            "earlier": (stored_when(ds) or "earlier")
            if ds.id in earlier else "",
            "before": ds.id not in earlier and _name_of(ds) in followed,
            "busy": busy_with(ds.id)})
    return out


def max_mb() -> int:
    return _D().DEFAULT_LIMITS.max_bytes // (1024 * 1024)


def choices() -> list:
    """(id, name) for the data-source selectors; [] without datasets. A
    dataset whose files are incomplete is left out (the Data tab's list
    keeps it, with its Delete). A file a newer one of its name follows
    says so, after the newest of every name."""
    try:
        return _named([ds for ds in _D().list_datasets()
                       if not damaged(ds)])
    except Exception:
        return []


def _named(items) -> list:
    """[(id, name)] of stored datasets as a picker lists them: the newest
    of every name, then the files before them, each with when it was
    stored."""
    earlier = earlier_files(items)
    return ([(ds.id, ds.name) for ds in items if ds.id not in earlier]
            + [(ds.id, f"{ds.name} (earlier file"
                + (f", {when}" if (when := stored_when(ds)) else "") + ")")
               for ds in items if ds.id in earlier])


def damaged(ds) -> str:
    """Why a stored dataset cannot be opened ('' when it can): a partial
    copy of the state folder can lose the snapshot files every page of it
    reads. The Data tab's list still shows it, with its Delete."""
    try:
        for v in ds.vintages():
            ds.vintage_path(v)
    except (FileNotFoundError, _D().DatasetError):
        return (f"{ds.name} cannot be opened: its stored files are "
                "incomplete. Delete it on the Data tab and upload it again.")
    return ""


def busy_with(ds_id: str) -> str:
    """Why a dataset cannot be deleted now ('' when it can): a console run
    or a replay is using it."""
    # a replay first: it sets the console's claim and dataset too
    if _REPLAY.get("id") == ds_id:
        return "a replay on it is in progress"
    if (ui_state._status.get("running")
            and ui_state._status.get("dataset_id") == ds_id):
        return "a run on it is in progress"
    return ""


# ------------------------------------------------------------- Data tab

def data_context(ds, loc: str = "", vintage: str = "") -> dict:
    """The Data tab's browser for one dataset: the vintage-browser keys
    (data.html's chart and table) filled from the dataset, truncated at the
    chosen vintage so final data never shows later weeks."""
    ctx = {"ds": {"id": ds.id, "name": ds.name, "kind": ds.kind,
                  "vintage_true": ds.vintage_true,
                  "national": ds.national_group,
                  "unit": "count" if ds.kind == "count" else "value"},
           "view_note": ""}
    vs = ds.vintages()
    sel_v = vintage if vintage in vs else vs[-1]
    if vintage and sel_v != vintage:
        ctx["view_note"] = (f"No snapshot for {vintage}; showing the latest, "
                            f"{sel_v}.")
    names = ds.groups
    sel = loc if loc in names else (names[0] if names else "")
    s = ds.series(sel, sel_v if ds.vintage_true else None) if sel else {}
    dates, values = list(s.get("dates") or []), list(s.get("values") or [])
    ctx.update({
        "vintages": list(reversed(vs)), "sel_vintage": sel_v,
        "sel_loc": sel, "loc_names": names,
        "sel_summary": None, "series_n": len(dates),
        "series_table": list(zip(dates, values))[-12:][::-1],
        "peak": (max(zip(dates, values), key=lambda p: p[1])
                 if values else None),
        "series_json": (templating._script_json({"dates": dates,
                                                 "values": values})
                        if values else "null")})
    return ctx




def _render_data(request, _code: int = 200, **extra):
    """data.html with a refused store's report inline (not the one-slot
    flash); its result box says nothing was stored ("refused"), which a
    check, storing nothing by design, never says."""
    up = extra.get("upload")
    if up and up.get("chk"):
        extra["upload"] = {**up, "chk": {**up["chk"], "refused": True}}
    ctx = {**data_routes._data_context(), **source.page(source.OWN)}
    ctx.update(extra)
    return templating.templates.TemplateResponse(request, "data.html", ctx,
                                                 status_code=_code)




def donor_unit(groups: int) -> str:
    """What a donor count counts, in words: the Groundhog's 30 are of
    group and week pairs, so with several groups a week counts once in
    each ("group-weeks"); one group's are plain weeks."""
    return "weeks" if groups <= 1 else "group-weeks"


def groundhog_notice(donors: dict, groups: int) -> str:
    """The check's Groundhog notice (shown, never stored) from the newest
    week's donor weeks (checks.groundhog_donors), '' when every horizon
    has enough. It quotes the counts the badge and the fix go by: the
    fewest, and the most when the horizons differ. Several groups count
    one per group and week, so the words say group-weeks."""
    from app.core.datasets.checks import TOO_LITTLE_HISTORY
    counts, need = donors["counts"], donors["need"]
    lo, hi, k = min(counts), max(counts), donors["enough"]
    if lo >= need:
        return ""
    unit = donor_unit(groups)
    found = (f"{lo} {unit}" if lo == hi else
             f"{lo} to {hi} {unit}")
    by = "" if lo == hi else ", depending on the horizon,"
    if not k:
        return (f"{TOO_LITTLE_HISTORY}: at the newest week it finds {found} "
                f"like it in earlier seasons{by} and needs {need}, so it "
                "will not forecast this data on its own.")
    return (f"{TOO_LITTLE_HISTORY} at some horizons: at the newest week it "
            f"finds {found} like it in earlier seasons{by} and needs {need} "
            f"at each, so it will forecast {k} of its {len(counts)} "
            "horizons on its own.")


def model_view(rep, chk: dict, kind: str = "") -> dict:
    """What a check's preview says of each model on a valid file: one
    badge apiece ("models": [(name, state, word)]), the Groundhog's
    notice ("groundhog", groundhog_notice) and how to fix it
    ("groundhog_fix"): about N more earlier seasons, or, for counts
    without a population, a population column (and the engine when it is
    not ready) so the Liu-West filter can fit it. No N when a horizon
    finds no week like it although the file's earlier seasons hold the
    weeks it reads and show it (no_more_seasons): more such seasons would
    not help, or, where some groups have no season that shows it or show
    it through one season only, more seasons may. No N either where the
    file holds earlier seasons and none of them speaks for such a
    horizon: more seasons may (an N only for a file of the newest season
    only).
    The Groundhog's badge, notice and fix go by one count, its donor
    weeks at the newest week's scarcest horizon
    (checks.groundhog_donors), as the Forecast tab's line
    does (donor_weeks): "ready" only when every horizon has enough, "some
    horizons only" when some do. Shown in the check only: the notice
    dataset_checks stores (horizon 1) is unchanged."""
    from app.core.datasets.checks import groundhog_donors
    s = rep.summary or {}
    count = (kind or s.get("inferred_kind")) == "count"
    pop = bool(s.get("has_population"))
    ready = pipeline._pf_engine_state() == "ready"
    pf = (("neutral", "counts only") if not count else
          ("warn", "needs a population" + ("" if ready else " and the engine"))
          if not pop else
          ("warn", "needs the engine") if not ready else ("ok", "ready"))
    donors = groundhog_donors(rep)
    if donors is None:          # not a valid file of two weeks: as stored
        gh = (("warn", "too little history") if chk.get("groundhog")
              else ("ok", "ready"))
        models = [(GROUNDHOG, *gh), (FILTER, *pf)]
        return {"models": models, "groundhog_fix": "",
                "outcome": outcome_line(models)}
    short = donors["n"] < donors["need"]
    gh = (("ok", "ready") if not short else
          ("warn", "some horizons only") if donors["enough"] else
          ("warn", "too little history"))
    out = {"models": [(GROUNDHOG, *gh), (FILTER, *pf)],
           "groundhog": groundhog_notice(
               donors, len(s.get("groups") or ())),
           "groundhog_fix": ""}
    out["outcome"] = None       # set below, once the fix is known
    if short:
        k = donors["seasons"]
        pf_fix = ("Add a population column"
                  # which names its locations: a file of one series has none
                  f"{'' if rep.series else ' or a locations file'}"
                  f"{'' if ready else ' and set up the engine'}"
                  f" so {FILTER} can fit it" if count and not pop else
                  f"Set up the engine so {FILTER} can fit it"
                  if count and not ready else "")
        if k is None:
            # a horizon the file's own seasons give nothing: no figure
            several = len(s.get("groups") or ()) > 1
            named = (donors.get("open_group") if donors.get("open")
                     else donors.get("one_group"))
            nothing = no_more_seasons(
                donors["counts"], donors.get("open", 0),
                donors.get("open_new", False), donors.get("one_season", 0),
                group=named if several else None,
                unspoken=donors.get("unspoken", 0))
            out["groundhog_fix"] = (f"{nothing} {pf_fix}." if pf_fix
                                    else nothing)
        else:
            more = (f"about {k} more earlier season{'' if k == 1 else 's'}"
                    " of data")
            out["groundhog_fix"] = (f"{pf_fix}, or give {more}." if pf_fix
                                    else f"Give {more}.")
    out["outcome"] = outcome_line(out["models"], out["groundhog_fix"])
    return out


def outcome_line(models, fix: str = "") -> tuple[str, str]:
    """What the check's preview says first: (state, sentence). Which models
    can forecast the file, from model_view's badges ([(name, state, word)]):
    "Can forecast with A and B." (ok); "Can forecast some horizons only,
    with A." (warn, then the fix); or "Can't forecast yet." (warn, then the
    fix). A model whose badge is neutral (the filter on rates) is left
    out: it was never one this file could use."""
    full = [n for n, st, w in models if st == "ok"]
    part = [n for n, st, w in models if w == "some horizons only"]
    tail = f" {fix}" if fix else ""
    if full:
        text = f"Can forecast with {' and '.join(full)}."
        if part:
            text += (f" {' and '.join(part)} can forecast some horizons "
                     "only.")
        return "ok", text
    if part:
        return "warn", (f"Can forecast some horizons only, with "
                        f"{' and '.join(part)}.{tail}")
    return "warn", f"Can't forecast yet.{tail}"


def no_more_seasons(counts, open_groups: int = 0,
                    open_new: bool = False, one_season: int = 0, *,
                    group: str | None = None, unspoken: int = 0) -> str:
    """The check's words for a horizon at 0 donor weeks although earlier
    seasons in the file hold the weeks it reads (checks.groundhog_donors
    gives no "seasons" figure then). Where every group's seasons show it
    through two seasons or more (`open_groups` and `one_season` 0): more
    seasons like the file's give that horizon nothing. Where `open_groups`
    groups have no season that shows it, none at all when `open_new`: the
    earlier seasons in the file give no week like it there, and seasons
    of those groups may, with neither a figure nor "would not help"
    (review of #93 at d5a7eb16, findings 1 and 2). Where every group's
    seasons show it but `one_season` groups' through one season only: the
    same, one season being too few to say more would not help (at
    42db2a82, finding 2). One such group in a file of several is named
    (`group`), one with no season that shows it as well as one that
    shows it through one season only; a file of one group, a single
    series with no group column say, names none (review of #93 at
    ac51731d, finding 4, and at f2fd03ef).

    `unspoken` of the horizons at 0 have no earlier season with a case
    holding the weeks they read (weeks not reported, or after the newest
    week): they are not counted with the others, which the file's seasons
    do speak for, and a sentence of their own says more seasons may there
    (at ac51731d, finding 3: two unreported horizons were counted in
    "would not help there"). Where every horizon at 0 is one of them, in
    a file that holds earlier seasons, that sentence is the whole of it
    (at f2fd03ef: such a file said "about 6 more earlier seasons", which
    seasons like its own never reach)."""
    z = sum(1 for c in counts if not c) - unspoken
    if unspoken and not z:
        if unspoken == len(counts):
            return ("No earlier season in the file has a week like it at "
                    "any horizon, but the earlier seasons in the file show "
                    "nothing either way, and more seasons may.")
        return (f"At {unspoken} horizon{'' if unspoken == 1 else 's'} no "
                "earlier season in the file has a week like it, but the "
                "earlier seasons in the file show nothing either way "
                "there, and more seasons may.")
    tail = ("" if not unspoken else
            f" At {unspoken} more horizon{'' if unspoken == 1 else 's'} "
            "there is none either, but the earlier seasons in the file "
            "show nothing either way there, and more seasons may.")
    if open_groups or one_season:
        if open_groups == 1 and group is not None:
            but = (f"but earlier seasons of group '{group}', which has "
                   "none in the file, may." if open_new else
                   f"but more seasons of group '{group}', whose seasons "
                   "show nothing either way, may.")
        elif open_groups:
            who = ("the group" if open_groups == 1
                   else f"the {open_groups} groups")
            but = (f"but earlier seasons of {who} without any may."
                   if open_new else
                   f"but more seasons of {who} whose seasons show nothing "
                   "either way may.")
        elif one_season == 1:
            but = ((f"but for group '{group}' only one season says so, "
                    if group is not None else
                    "but only one season says so, ")
                   + "and more seasons may.")
        else:
            but = (f"but for {one_season} groups only one season says so, "
                   "and more seasons may.")
        if z == len(counts):
            return ("No earlier season in the file has a week like it at "
                    f"any horizon, {but}")
        return (f"At {z} horizon{'' if z == 1 else 's'} the earlier "
                f"seasons in the file give no week like it, {but}{tail}")
    if z == len(counts):
        return ("No earlier season in the file has a week like it at any "
                "horizon, so more seasons like these would not help.")
    return (f"At {z} horizon{'' if z == 1 else 's'} no earlier season in "
            "the file has a week like it, so more seasons like these would "
            f"not help there.{tail}")


def _names_of(form, fs) -> list:
    """The names an upload may be stored under: the one typed, else those it
    takes with none typed, for the target named (default_name adds it when
    the file holds several) and without one."""
    D = _D()
    called = str(form.get("name") or "").strip()
    if called:
        return [called]
    if len(fs) > 1:
        return [D.default_snapshot_name([str(f.filename) for f in fs])]
    fname = Path(str(fs[0].filename)).name

    def said(key):
        return [v for k in (key, f"{key}_before")
                if (v := str(form.get(k) or "").strip())] + [None]
    return [D.default_name(fname, (t, ""), t, p)
            for t in said("target") for p in said("part")]


def part_of(ds) -> str:
    """The value of an extra column a dataset was read for ("0-4"), or ""."""
    part = (ds.meta.get("options") or {}).get("part")
    return str(part.get("label") or "") if isinstance(part, dict) else ""


def _chosen_of(run, form) -> tuple:
    """(report, target, part) of run(target, part) for the target and the
    extra column's value the form names. One it does not name is the one
    the file before was read for (the Next file box), where this file holds
    it too."""
    def said(key):
        return str(form.get(key) or "").strip() or None
    pick = {k: said(k) or said(f"{k}_before") for k in ("target", "part")}
    lost = ""
    while True:
        rep = run(**pick)
        gone = next((k for k in pick if pick[k] and not said(k)
                     and f"{k}_unknown" in rep.codes), None)
        if gone is None:
            break
        if gone == "part":
            lost = pick[gone]
        pick[gone] = None
    if lost:
        rep.warnings.append(f"The file before was read for {lost}, which "
                            "this file does not hold.")
    if len(rep.targets) < 2 and not said("target"):
        pick["target"] = None
    return rep, pick["target"], pick["part"]


def _stored_for(store, form):
    """store(target, part)'s dataset, for the choices _chosen_of reads."""
    held = []

    def run(**pick):
        try:
            held.append(store(**pick))
        except _D().DatasetError as e:
            if e.report is None:
                raise
            held.append(e)
            return e.report
        from app.core.datasets.report import Report
        return Report()
    _chosen_of(run, form)
    if isinstance(held[-1], Exception):
        raise held[-1]
    return held[-1]


@router.post("/data/datasets/check")
async def check(request: Request):
    """Check one upload and store nothing: JSON with the result box's HTML
    and what the form needs (the inferred kind, the targets, whether a
    column mapping is asked for). A file with several targets shows the
    picker and no preview until one is chosen. Several files are checked
    together as one dataset's snapshots (datasets.validate_snapshots)."""
    D = _D()
    where = str(request.query_params.get("where") or "data")
    where = where if where in NEXT_PAGES else "data"
    # the Data tab opened from a Forecast or Retrospective form ("Upload a
    # dataset"): the button back to that form is the primary one
    then = str(request.query_params.get("then") or "")
    then = then if then in UPLOAD_THEN else ""

    def answer(chk, code=200, **extra):
        return JSONResponse({"ok": chk["ok"],
                             "html": render_check(chk, where, then),
                             "status": check_status(chk), **extra},
                            status_code=code)
    if not request.headers.get("content-type", "").startswith(
            "multipart/form-data"):
        return answer(_message_view("Expected a multipart/form-data upload."),
                      400)
    try:
        form = await _capped_form(request,
                                  D.DEFAULT_LIMITS.max_bytes + FORM_SLACK)
    except Exception:
        return answer(_message_view("The upload could not be read; choose "
                                    "the file again."), 400)
    if form is None:
        return answer(_message_view(
            f"The file is larger than the {max_mb()} MB limit; nothing was "
            "read."), 413)
    if form is TOO_MANY_FILES:
        return answer(_message_view(_too_many_message()), 413)
    fs, why, as_snaps = _files_of(form)
    if not fs:
        return answer(_message_view(why), 400)
    kind = _kind_field(form)
    if kind is None:
        return answer(_message_view("Say whether the values are counts or "
                                    "rates."), 400)
    columns = _form_columns(form)
    try:
        def both():
            places = _places_of(form, *_names_of(form, fs))

            def run(target, part):
                for f in fs:
                    f.file.seek(0)
                return D.validate_snapshots(
                    [(str(f.filename), f.file) for f in fs],
                    kind=kind or None, target=target, columns=columns,
                    places=places, part=part)
            return _chosen_of(run, form)
        rep, target, part = await run_in_threadpool(both)
    except D.DatasetError as e:             # the locations file itself
        rep, target, part = e.report, None, None
    finally:
        for f in fs + _chosen(form, "locations"):
            try:
                await f.close()
            except Exception:
                pass
    chk = check_view(rep, kind=kind, columns=columns, files=len(fs),
                     target=target or "")
    if chk.get("preview"):
        chk.update(await run_in_threadpool(model_view, rep, chk, kind))
    lone = _lone_snapshot(rep, as_snaps, len(fs))
    if lone:
        chk["notices"] = [lone] + chk["notices"]
    # the name a store takes when none is typed
    name = (D.default_name(Path(str(fs[0].filename)).name, rep.targets,
                           target, rep.part.get("label")) if len(fs) == 1 else
            D.default_snapshot_name([str(f.filename) for f in fs]))
    return answer(chk, inferred_kind=(rep.summary or {}).get("inferred_kind"),
                  target=target or "", targets=rep.targets,
                  part=part or "", parts=rep.parts,
                  needs_mapping=rep.needs_mapping, name=name)


@router.post("/data/datasets")
async def upload(request: Request):
    """Validate and store one CSV (or several, one dataset's snapshots),
    then open it where `next` says (the Data tab, the Forecast tab, or the
    Retrospective tab's Your data). Problems are shown inline on the Data
    tab (every one at once) and nothing is stored."""
    D = _D()
    cap = D.DEFAULT_LIMITS.max_bytes + FORM_SLACK
    ctype = request.headers.get("content-type", "")
    if not ctype.startswith("multipart/form-data"):
        return PlainTextResponse("Expected a multipart/form-data upload.\n",
                                 status_code=400)
    # the form the Data tab was opened from: in the box's address too, so a
    # refusal before the form is read still keeps it
    then_q = str(request.query_params.get("then") or "")
    then_q = then_q if then_q in UPLOAD_THEN else ""
    try:
        form = await _capped_form(request, cap)
    except Exception:
        # a malformed body or too many fields: said as the check says it
        return _render_data(request, upload={
            "name": "", "kind": "", "then": then_q, "chk": _message_view(
                "The upload could not be read; choose the file again.")},
            _code=400)
    mb = D.DEFAULT_LIMITS.max_bytes // (1024 * 1024)
    if form is None:
        return _render_data(request, upload={
            "name": "", "kind": "", "then": then_q, "chk": _message_view(
                f"The upload is larger than the {mb} MB limit; nothing was "
                "read or stored.")}, _code=413)
    if form is TOO_MANY_FILES:
        return _render_data(request, upload={
            "name": "", "kind": "", "then": then_q, "chk": _message_view(
                _too_many_message())}, _code=413)
    fs, why, as_snaps = _files_of(form)
    name = str(form.get("name") or "").strip()
    kind = _kind_field(form)
    target = str(form.get("target") or "").strip() or None
    columns = _form_columns(form)
    nxt = str(form.get("next") or "data")
    then = str(form.get("then") or "")
    back = {"name": name, "kind": kind or "", "target": target or "",
            "then": then if then in UPLOAD_THEN else then_q,
            "target_before": str(form.get("target_before") or "").strip(),
            "part_before": str(form.get("part_before") or "").strip()}
    if not fs:
        return _render_data(request, upload={
            **back, "chk": _message_view(why)}, _code=400)
    if kind is None:
        return _render_data(request, upload={
            **back, "chk": _message_view("Say whether the values are counts "
                                         "or rates.")}, _code=400)
    t0 = time.time()
    try:
        places = await run_in_threadpool(_places_of, form,
                                         *_names_of(form, fs))

        def store(target, part):
            for f in fs:
                f.file.seek(0)
            if len(fs) == 1:
                return D.ingest(fs[0].file, name[:80] or None,
                                kind=kind or None, target=target,
                                filename=Path(str(fs[0].filename)).name,
                                columns=columns, places=places, part=part)
            return D.ingest_snapshots(
                [(str(f.filename), f.file) for f in fs], name[:80] or None,
                kind=kind or None, target=target, columns=columns,
                places=places, part=part)
        ds = await run_in_threadpool(_stored_for, store, form)
    except D.DatasetError as e:
        chk = (check_view(e.report, kind=kind, columns=columns,
                          files=len(fs),
                          target=target or back["target_before"])
               if e.report is not None else _message_view(str(e)))
        return _render_data(request, upload={**back, "chk": chk}, _code=422)
    finally:
        for f in fs + _chosen(form, "locations"):
            try:
                await f.close()
            except Exception:
                pass
    shared._invalidate_scans()
    warn = list(ds.meta.get("warnings") or [])
    if as_snaps and len(fs) == 1 and not ds.vintage_true:
        warn.insert(0, _LONE)
    ng, nw = len(ds.groups), len(ds.weeks())
    counts = (f"{ng} group{'s' if ng != 1 else ''}, "
              f"{nw} week{'s' if nw != 1 else ''}.")
    # the same bytes under a name with the same id (its letters dropped
    # by the id's slug), or under its own, open the dataset already
    # stored: said, by its name, with any national row read otherwise now
    before = _stored_before(ds, t0)
    again = before or (bool(name) and ds.name != name[:80])
    if before and (moved := _read_before(ds)):
        warn.append(moved)
    done = (f"This file is already stored as {ds.name}: {counts}" if again
            else f"Stored the dataset {ds.name}: {counts}")
    # the same name as a stored dataset: this week's file after last week's
    since = ""
    if again:
        if ds.id in await run_in_threadpool(_earlier_ids):
            since = "A newer file of that name is stored."
    else:
        since, lost = await run_in_threadpool(_after_the_file_before, ds)
        warn = lost + warn
    done += f" {since}" if since else ""
    snaps = ""
    if ds.meta.get("snapshot_files"):
        vs = ds.vintages()
        snaps = f"{len(vs)} snapshots, as_of {vs[0]} to {vs[-1]}."
        done += " " + snaps
    if nxt == "replay":
        # said in the replay form's settings card, not at the page top;
        # #main replaces the form's #datasets, which a redirect keeps
        _STORED.clear()
        _STORED[ds.id] = {"text": done, "warnings": list(warn)}
        ui_state._status["log"].append(" ".join([done] + warn))
        return RedirectResponse(f"/retro?dataset={ds.id}#main",
                                status_code=303)
    # the counts on the line; the snapshots and any warnings in its tip
    shared._flash((f"This file is already stored as {ds.name}: {counts}"
                   if again else f"Stored {ds.name}: {counts}")
                  + (f" {since}" if since else "")
                  + (f" {len(warn)} warning{'' if len(warn) == 1 else 's'}."
                     if warn else ""),
                  "warn" if warn else "ok",
                  detail=" ".join(([snaps] if snaps else []) + warn))
    if nxt == "forecast":
        return RedirectResponse(f"/forecast?source={ds.id}", status_code=303)
    # #main, where the notice is: the form's #datasets, which a redirect
    # without a fragment keeps, scrolled it out of view
    return RedirectResponse(f"/data?source={ds.id}#main", status_code=303)


def _delete_confirmed(ds_id: str, confirm: str) -> None:
    """Delete a dataset with everything its Storage size counts when the
    name confirms it and no run or replay uses it; the flash says what
    happened either way (both delete routes)."""
    ds = get_dataset(ds_id)
    if ds is None:
        shared._flash("Not deleted: no such dataset.", "warn")
        return
    why = busy_with(ds.id)
    if why:
        shared._flash(f"{ds.name} not deleted: {why}.", "warn")
        return
    if confirm != ds.name:
        shared._flash(f"Not deleted: the confirmation did not name {ds.name}.",
                      "warn")
        return
    from app.core import custom_retro as _cx
    replays = len(_cx.list_replays(ds))       # counted before they go
    msg, kind, detail = deleted_message(ds, *delete_everything(ds),
                                        replays=replays)
    shared._flash(msg, kind, detail=detail)


@router.post("/data/datasets/{ds_id}/delete")
def delete(request: Request, ds_id: str, confirm: str = Form("")):
    _delete_confirmed(ds_id, confirm)
    # #main, where the notice is (the delete form's #datasets would keep
    # it out of view)
    return RedirectResponse("/data?tab=own#main", status_code=303)


def api_series(ds, locs: str) -> dict:
    """/api/series for a dataset: the newest data per group."""
    out = {}
    for n in [l for l in locs.split("|") if l][:8]:
        if n in ds.groups:
            out[n] = ds.series(n)
    return out


# ----------------------------------------------------------- Forecast tab

def _dataset_view(ds) -> dict:
    state = pipeline._pf_engine_state()
    return {"id": ds.id, "name": ds.name, "kind": ds.kind,
            "groups": ds.groups, "national": ds.national_group,
            "vintage_true": ds.vintage_true, "pf_eligible": ds.pf_eligible,
            "pf_state": state,
            "pf_ok": ds.pf_eligible and state == "ready",
            "pf_why": ("" if ds.pf_eligible and state == "ready" else
                       "the dataset needs counts and a population"
                       if not ds.pf_eligible else
                       "the particle-filter engine is not installed"
                       if state == "absent" else
                       "the particle-filter engine install is incomplete")}


#: each dataset's Groundhog donor weeks per forecast week (donor_weeks), by
#: id and digest (a dataset's files never change under its id): counted
#: once per console and kept in memory only, never in the dataset's folder
_DONORS: dict = {}
#: the datasets whose counts are kept at once
DONOR_CACHE = 8


def donor_weeks(ds) -> dict:
    """{forecast week (ISO): the fewest donor weeks the Groundhog finds at
    any of its four horizons}, for every forecast week of `ds`, at the
    shipped donor window (checks.donor_counts; it forecasts each horizon
    that has MIN_DONORS and skips the rest, so a week under it at its
    fewest is not forecast in full). One count per group and week
    (donor_unit). Counted on the final data: a vintage-true dataset's
    earlier snapshots may hold fewer weeks, so a week there can count more
    than its replay finds. The upload check's badge goes by the same
    fewest count (model_view)."""
    return _donor_entry(ds)["weeks"]


def donor_best(ds) -> dict:
    """{forecast week (ISO): the most donor weeks the donor model finds at
    any of its four horizons}: under donor_need() there, it forecasts no
    horizon of that week at all (donor_weeks is the fewest, under which it
    forecasts some horizons only). Counted as donor_weeks is."""
    return _donor_entry(ds)["best"]


def _donor_entry(ds) -> dict:
    """The cached {"weeks": donor_weeks, "best": donor_best, "cells": the
    final data's values} of `ds`, counted on first use."""
    key = (ds.id, ds.meta.get("digest"))
    hit = _DONORS.get(key)
    if hit is None:
        from datetime import date
        from app.core.datasets.checks import donor_counts
        truth = ds.truth()
        bank = {(g, date.fromisoformat(d)): v for (g, d), v in truth.items()}
        weeks = [date.fromisoformat(w) for w in ds.forecast_dates()]
        counts = donor_counts(bank, weeks)
        hit = {"weeks": {w.isoformat(): min(c) for w, c in counts.items()},
               "best": {w.isoformat(): max(c) for w, c in counts.items()},
               "cells": len(truth)}
        while len(_DONORS) >= DONOR_CACHE:
            _DONORS.pop(next(iter(_DONORS)), None)
        _DONORS[key] = hit
    return hit


def future_week(dates, today=None) -> dict | None:
    """{"week": the newest week, "before": the newest week that has ended
    by `today`, or ""} when the newest of `dates` (ISO week-ending days,
    ascending) ends after `today`: a week whose last day has not come yet,
    which an upload of Monday-dated rows gives, may be incomplete. None
    otherwise."""
    from datetime import date
    if not dates:
        return None
    today = today or date.today()
    newest = dates[-1]
    try:
        ahead = date.fromisoformat(newest) > today
    except ValueError:
        return None
    if not ahead:
        return None
    done = [d for d in dates if d <= today.isoformat()]
    return {"week": newest, "before": done[-1] if done else ""}


def donor_need() -> int:
    """The donor weeks the Groundhog needs at every horizon."""
    from flubnf import analogue as AN
    return int(AN.MIN_DONORS)


def _ledger_for(ds_id: str, n: int = 5) -> list:
    """The newest ledger rows of runs on this dataset."""
    out = []
    # filtered by the id in SQL: hub runs never push these out of the window
    for r in Ledger().rows_mentioning(ds_id, 200):
        try:
            x = (json.loads(r.get("spec") or "{}").get("extra") or {})
        except Exception:
            continue
        if (x.get("dataset") or {}).get("id") == ds_id:
            out.append(r)
            if len(out) >= n:
                break
    return out


def latest_results_for(ds_id: str):
    """(run_id, results) of the newest stored run on this dataset."""
    for f in shared._workroot_results():
        try:
            res = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        if (res.get("dataset") or {}).get("id") == ds_id:
            return f.parent.name, res
    return None, None


#: knobs a dataset form never shows or records: its FluSurv-NET box
#: decides the Groundhog's auxiliary bank
AUX_KEYS = ("groundhog.aux", "groundhog.aux_weight")
def _refused() -> dict:
    """{knob: why} of the settings a dataset form does not show and refuses
    when a form or a stored record sends one changed."""
    from app.core.custom_run import POOLED, UNREAD
    return {**dict.fromkeys(UNREAD, "applies to FluSight runs only; a run on "
                            "your data would record it and not use it"),
            **dict.fromkeys(POOLED, "applies to FluSight runs only; on your "
                            "data donor weeks are drawn from every group, "
                            "unweighted")}


#: knobs that apply to counts alone (a rate dataset is never floored), with
#: the help their hint carries on a dataset
COUNT_ONLY = {"output.floor_lam": "Poisson noise floor so no cell is a "
                                  "point mass; applied to counts only."}
#: a dataset panel's group titles
PANEL_GROUPS = {"data": "Fit window", "fit": FILTER,
                "groundhog": GROUNDHOG, "output": "Output"}
#: what the panel's "i" says a change does, on a run and on a replay
PANEL_ABOUT = {
    "forecast": ("Every value starts at its default. Changing any of "
                 "them marks the run modified wherever it appears, and its "
                 "export files are named <model>_mod."),
    "replay": ("Every value starts at its default. Changing any of "
               "them marks the replay modified wherever it is listed, and "
               "the values are recorded with it."),
}


def dataset_panel(panel, *, kind: str = "", where: str = "forecast",
                  prefix: str = "", engine: str = ""):
    """The Model settings panel (forms._knob_panel) as a dataset run or
    replay reads it: no Oracle step (it does not run on
    custom data), no auxiliary-bank rows, no optional hub rows (no hub
    file is written), none of the settings only FluSight runs use
    (_refused), no partial-week rule (missing.HUB_ONLY_KEYS: its
    floor assumes admission counts), no hub-name override (there is none), the groups named as the members run on the data.

    `kind`: the dataset's kind; a rate dataset has no floor row, and ''
    (a form that picks among datasets) keeps it marked counts-only for the
    page to hide. `where`: "forecast" or "replay". `prefix` and `engine`:
    a second panel's id prefix and the id of its model select."""
    if not panel:
        return panel
    from app.core import missing as _missing
    by_key, refused = forms._knobs.BY_KEY, _refused()
    groups = []
    for g in panel["groups"]:
        if g["id"] == "step":
            continue
        rows = []
        for r in g["rows"]:
            r = dict(r)
            if r["key"] in AUX_KEYS or r["key"] in forms._knobs.OPTIONAL_KEYS:
                continue            # no hub files on custom data
            if r["key"] in refused:
                continue
            if r["key"] in _missing.HUB_ONLY_KEYS:
                continue            # its floor assumes admission counts
            if r["key"] in COUNT_ONLY:
                if kind and kind != "count":
                    continue
                r = {**r, "only": "count", "hint": r["hint"].replace(
                    by_key[r["key"]].help, COUNT_ONLY[r["key"]])}
            rows.append(r)
        if not rows:
            continue
        groups.append({**g, "title": PANEL_GROUPS.get(g["id"], g["title"]),
                       "rows": rows,
                       "affects": " ".join(sorted(
                           {m for r in rows for m in r["affects"].split()}))})
    # marked again on what is left: with no bank row, the page's script
    # never turns the donor weights off
    modified = forms._knobs.mark_changed(
        groups, panel.get("members", forms._knobs.BOTH))
    return {**panel, "groups": groups, "modified": modified,
            "override": False, "about": PANEL_ABOUT[where],
            "scope": panel["scope"] if where == "forecast"
            else "dataset-replay",
            "prefix": prefix, "engine": engine}


def _shown_engine(form: dict, view: dict) -> str:
    """The engine a dataset's Forecast form shows as it draws (forecast.html,
    its model rows): the remembered one, or the first choice that can run
    (where the particle filter cannot run on the data, or its engine has
    gone since, only the choice that runs the analogue alone)."""
    K = forms._knobs
    can = [e for e in ui_state.ENGINES if view.get("pf_ok")
           or K.ENGINE_MEMBERS[e] == K.GH_ONLY]
    return form.get("engine") if form.get("engine") in can else can[0]


def knob_values(ds, knob_fields, knobs_json) -> dict:
    """The knob channel's raw values as a dataset form posts them, less
    what a dataset never records: the auxiliary-bank knobs, and the
    counts-only knobs on a rate dataset, and the optional hub rows. A
    setting only FluSight runs use is dropped at its default and refused
    (KnobError) changed."""
    K = forms._knobs
    fields = {} if knob_fields is None else knob_fields  # keeps .repeated
    raw = forms._knob_raw(fields, knobs_json)
    for k, why in _refused().items():
        # read alone, not by resolve: a setting of the cap is refused here
        # with or without a cap
        if k in raw and K.non_default(K.parse({k: raw.pop(k)}, "all")):
            raise K.KnobError(f"{k}: {why}")
    return {k: v for k, v in raw.items()
            if k not in AUX_KEYS and k not in K.OPTIONAL_KEYS
            and not (k in COUNT_ONLY and ds.kind != "count")}


def forecast_page(request: Request, ds):
    """The Forecast tab with a dataset as the data source: forecast.html
    with the dataset's groups, weeks, fans and runs."""
    from app.core.runs import spec_settings
    view = _dataset_view(ds)
    # each week's Groundhog donor weeks, for the page's warning on a week
    # too thin to forecast (the Forecast tab renders it), and what they
    # count with several groups (donor_unit)
    view.update(donor_weeks=donor_weeks(ds), donor_best=donor_best(ds),
                donor_need=donor_need(),
                donor_unit=donor_unit(len(ds.groups)))
    dates = ds.forecast_dates()
    newest = dates[-1] if dates else ""
    # a newest week that ends after today may still be filling in: said on
    # the form, with the week before it offered (future_week)
    view["future_week"] = future_week(dates)
    form = dict(_LAST.get(ds.id) or {
        "forecast_date": newest, "locations": ["all"],
        "engine": "all" if view["pf_ok"] else "analogue",
        "weeks_to_drop": 0, "replicates": 3, "season_start": "",
        "flusurv": False})
    # a week of the dataset named in the address (the future-week note's
    # "Forecast from" link) opens the form on it, in Vintage mode
    asked = str(request.query_params.get("forecast_date") or "")
    if asked in dates:
        form["forecast_date"] = asked
    # a refusal over the model settings opens the panel on this page
    # only; a later visit shows it as the user left it
    (_LAST.get(ds.id) or {}).pop("ms_refused", None)
    rid, res = latest_results_for(ds.id)
    fanq = {}
    if res:
        # the stored convention, as the hub's forecast_page passes it: the
        # fan script places stored horizon h at the as-of + 7h
        from app.core.horizons import stored_models
        for m, md in stored_models(res).items():
            good = {n: qs for n, qs in md.items()
                    if isinstance(qs, dict)
                    and all(isinstance(v, dict) for v in qs.values())}
            if good:
                fanq[m] = good
        # the 95% ranges from the run's export files (results.json keeps
        # 10% to 90%), as the hub's page reads its report's
        fanq = _fa.widen_fans(
            fanq, _fa.wide_levels(_runs.APP_STATE / "workroots" / rid, ds)
            if rid else {}, res.get("forecast_date", ""))
    sel = [g for g in form["locations"] if g in ds.groups][:8] or ds.groups[:1]
    series = {n: ds.series(n) for n in sel}
    rows = _ledger_for(ds.id)
    for r in rows:
        r["label"] = shared._run_label(r["run_id"], r.get("spec", ""),
                                       outcome=r.get("outcome"))
        # the run's name as the card shows it (tips.runname)
        r["name"] = shared._run_name(r["run_id"], r.get("spec", ""),
                                     r.get("outcome"), hub=False)
        r["modified"] = _runs.is_modified(r.get("spec", ""))
        r["settings"] = spec_settings(r.get("spec", ""))
        r["has_report"] = False
        if r["status"] == "running" and not (
                ui_state._status.get("running") or "").endswith(r["run_id"]):
            r["status"] = "interrupted"
    anchor, _ = forms.resolve_anchor(form.get("forecast_date", ""), dates)
    ok = anchor in dates
    note = (f"Anchor week: {anchor}." if ok
            else "No week of this dataset on or before that date.")
    return templating.templates.TemplateResponse(request, "forecast.html", {
        **source.page(source.OWN, ds.id),
        "active": "Forecast", "engines": ui_state.ENGINES,
        "status": ui_state._status,
        "ledger": rows, "all_locs": ds.groups,
        "vintage_dates": list(reversed(dates)), "anchor_note": note,
        "anchor_week": anchor if ok else "",
        # what the date gives, in the words a run is named by (no round:
        # a run on your own data never names one)
        "week_info": _fa.week_info(anchor) if ok else {},
        "default_date": newest, "locations_error": "", "form": form,
        "knob_panel": dataset_panel(
            forms._knob_panel("forecast", form,
                              season_auto=forms._season_auto(
                                  form.get("forecast_date", ""), anchor),
                              engine=_shown_engine(form, view)),
            kind=ds.kind),
        "mr": _fa.member_rows(_shown_engine(form, view), dataset=True,
                              fits=view["pf_ok"],
                              flusurv=bool(form.get("flusurv"))),
        "elapsed0": shared._console_elapsed(),
        "series_json": templating._script_json(series),
        "fanq_json": templating._script_json(fanq),
        # the chart's axis words, value kind, first group and drawing
        # order (forecast_aids.fan_chart)
        "fan_chart_json": templating._script_json(_fa.fan_chart(
            fanq, label=_fa.dataset_value_label(ds, res), kind=ds.kind,
            national=ds.national_group or "", dataset=ds.name)),
        "model_names_json": templating._script_json(
            {**templating._model_names(), **MEMBER_NAMES}),
        "member_colors_json": templating._script_json(
            templating._member_colors()),
        "season_colors_json": templating._script_json(
            templating._season_colors()),
        "run_obs_json": templating._script_json(
            (res or {}).get("observed", {})),
        # the weeks each member set aside, as the hub's page passes them:
        # forecast.html's inline script reads RASIDE, and an empty value
        # there is a syntax error that stops every chart script on the page
        "run_aside_json": templating._script_json(shared._run_aside(rid)),
        "fc_date": (res or {}).get("forecast_date", ""),
        "fc_run": rid or "",
        # the drawn run by its name (tips.runname), as the hub's card has it
        "fc_name": (shared._run_name(rid, (res or {}).get("spec", ""),
                                     hub=False) if rid else None),
        "dataset": view, "source_choices": choices(),
        "engine_names": ENGINE_NAMES})


def outcome_chips(outcome_json) -> str:
    """A dataset run's ledger chips: fixed phrases and numbers only; relWIS
    always names the in-house persistence baseline."""
    from app.core.custom_run import BASELINE, export_gaps
    try:
        o = (json.loads(outcome_json) if isinstance(outcome_json, str)
             else outcome_json) or {}
    except Exception:
        return ""
    bits = []
    from app.core.custom_run import earlier_baseline
    old = " under an earlier rule" if earlier_baseline(o) else ""
    if "pf_cells" in o:
        n = int(o["pf_cells"])
        bits.append(f"PF {n} fit{'s' if n != 1 else ''}")
    if o.get("pf_failures"):
        nf = len(o["pf_failures"])
        bits.append(f'<span class="bad">{nf} failure{"s" if nf != 1 else ""}'
                    '</span>')
    if o.get("exports"):
        n = len(o["exports"])
        bits.append(f"{n} export file{'s' if n != 1 else ''}")
    bits += [f'<span class="bad">{word}</span>'
             for word, _tip in export_gaps(o)]
    for m, sc in sorted((o.get("custom_scores") or {}).items()):
        v = sc.get("relwis")
        if v is None:
            continue
        cells = int(sc.get("cells") or 0)
        bits.append(f'{MEMBER_NAMES.get(m, m)} relWIS <span class="relwis '
                    f'{"ok" if float(v) < 1 else "bad"}">{float(v):.3f}</span>'
                    f" vs {BASELINE}{old} ({cells} cell{'s' if cells != 1 else ''})")
    if o.get("error"):
        bits.append('<span class="bad">failed</span>; the full error is on '
                    'the run page')
    return " · ".join(bits)


async def _knob_fields(request: Request) -> dict:
    """The Model settings panel's knob.<key> fields (forms._knob_form)."""
    return await forms._knob_form(request)


@router.post("/run/dataset")
def run_dataset(request: Request, background: BackgroundTasks,
                dataset: str = Form(...),
                forecast_date: str = Form(""),
                locations: list = Form([]),
                engine: str = Form("analogue"),
                mode: str = Form("realtime"),
                flusurv: str = Form(""),
                # as typed: the knob parser refuses a non-number in words
                weeks_to_drop: str = Form("0"),
                replicates: str = Form("3"),
                particles: str = Form("10000"),
                season_start: str = Form(""),
                drop_same_day: int = Form(0),
                knob_fields: dict = Depends(_knob_fields),
                knobs: str = Form("")):
    """Start a forecast on a dataset (the Forecast tab's dataset form)."""
    return _start_run(request, background, dataset, forecast_date,
                      locations, engine, mode, flusurv, weeks_to_drop,
                      replicates, particles, season_start, drop_same_day,
                      knobs, knob_fields)


def _flusurv_extra() -> dict:
    """The spec fields that give the Groundhog the FluSurv-NET donor bank
    (a run's or a replay's FluSurv-NET box)."""
    from app.core.engines import analogue as _an
    fn = _an.aux_preset("flusurv")
    return {"aux_pools": fn(None, 0, None)["aux_pools"],
            "analogue_aux": fn.__name__.split(":", 1)[1]}


def _start_run(request, background, ds_id, forecast_date, locations, engine,
               mode, flusurv, weeks_to_drop, replicates, particles,
               season_start, drop_same_day, knobs_json, knob_fields=None):
    from app.core.runs import RunSpec, starting_settings
    ds = get_dataset(ds_id)
    if ds is None:
        shared._flash("Not run: that dataset no longer exists.", "warn")
        return RedirectResponse("/forecast?tab=own", status_code=303)
    here = f"/forecast?source={ds.id}"
    dates = ds.forecast_dates()
    fd = forms._str_field(forecast_date).strip()
    if not fd:
        # a cleared date field: said as such (FastAPI's raw 422 page before)
        shared._flash("Not run: give a forecast date.", "warn")
        return RedirectResponse(here, status_code=303)
    pick, _ = forms.resolve_anchor(fd, dates)
    fd = pick or fd
    if fd not in dates:
        earlier = [d for d in dates if d <= fd]
        near = earlier[-1] if earlier else (dates[0] if dates else "")
        shared._flash(
            f"Not run: {ds.name} has no week {fd}."
            + (f" Nearest earlier week: {near}." if earlier else
               f" First forecastable week: {near}." if near else ""), "warn")
        return RedirectResponse(here, status_code=303)
    if engine not in ENGINE_NAMES:
        shared._flash(f"Not run: '{engine}' is not a model choice.", "warn")
        return RedirectResponse(here, status_code=303)
    view = _dataset_view(ds)
    if engine in ("all", "pf") and not view["pf_ok"]:
        shared._flash(f"Not run: {FILTER} cannot run on "
                      f"{ds.name}.", "warn",
                      detail=f"{view['pf_why']}. {GROUNDHOG} runs without it.")
        return RedirectResponse(here, status_code=303)
    groups = [x.strip() for l in locations for x in str(l).split("|")
              if x.strip()]
    if any(g.lower() == "all" for g in groups):
        groups = list(ds.groups)
    unknown = [g for g in groups if g not in ds.groups]
    groups = [g for g in ds.groups if g in groups]      # dataset order
    if unknown:
        shared._flash(f"Not run: not groups of {ds.name}: "
                      f"{', '.join(unknown[:5])}.", "warn")
        return RedirectResponse(here, status_code=303)
    if not groups:
        shared._flash("Not run: select at least one group.", "warn")
        return RedirectResponse(here, status_code=303)
    want_fs = forms._str_field(flusurv).lower() in ("1", "on", "true", "yes")
    season_start = forms._str_field(season_start).strip()
    try:
        kraw = knob_values(ds, knob_fields, knobs_json)
    except ValueError as e:                  # KnobError is a ValueError
        shared._flash(f"Not run: {forms._refusal_words(str(e))}", "warn")
        return RedirectResponse(here, status_code=303)
    _LAST[ds.id] ={"forecast_date": fd, "locations": groups
                    if len(groups) < len(ds.groups) else ["all"],
                    "engine": engine, "weeks_to_drop": weeks_to_drop,
                    "replicates": replicates, "particles": particles,
                    "season_start": season_start,
                    "drop_same_day": forms._int_field(drop_same_day),
                    "flusurv": want_fs,
                    "knobs": {k: v for k, v in kraw.items()
                              if isinstance(v, str)}, "ms_refused": False}
    if shared._refuse_if_restart_pending("Not run"):
        return RedirectResponse(here, status_code=303)
    try:
        nd = forms._knobs.resolve(
            kraw, engine, scope="forecast", forecast_date=fd,
            oracle_step=False,
            legacy={"particles": particles, "replicates": replicates,
                    "season_start": season_start,
                    "weeks_to_drop": weeks_to_drop,
                    "drop_same_day": bool(forms._int_field(drop_same_day))})
        mode = "realtime" if fd == dates[-1] else "vintage"
        extra = {"mode": mode, "oracle": "none", "dataset": ds.ref(),
                 "dataset_final": not ds.vintage_true}
        if want_fs:
            extra.update(_flusurv_extra())
        forms._knobs.write_extra(nd, extra)
        # the partial-week rule assumes admission counts: refused here
        from app.core import missing as _missing
        _missing.refuse_on_dataset(extra, ds.name)
    except ValueError as e:
        # the panel opens on its error, the reason under its head; no
        # second notice for it
        _LAST[ds.id]["ms_refused"] = str(e) or True
        return RedirectResponse(here, status_code=303)
    kspec = forms._knobs.spec_fields(nd)
    # built before the claim: nothing between the claim and the queued
    # worker can fail and leave the console wedged
    spec = RunSpec(engine=engine, forecast_date=fd, locations=groups,
                   season_start=kspec.get("season_start", ""),
                   weeks_to_drop=int(kspec.get("weeks_to_drop", 0)),
                   drop_same_day=bool(kspec.get("drop_same_day", False)),
                   replicates=int(kspec.get("replicates", RunSpec.replicates)),
                   particles=int(kspec.get("particles", RunSpec.particles)),
                   **({"jitter": float(kspec["jitter"])}
                      if "jitter" in kspec else {}),
                   extra=extra)
    with ui_state._engine_lock:
        if ui_state._status.get("running"):
            shared._flash("Not run: a run is already in progress.", "warn")
            return RedirectResponse(here + "#results", status_code=303)
        live = sorted(x for x in retro_seasons._known_seasons()
                      if retro_seasons._season_status(x)
                      in retro_seasons._RETRO_ACTIVE)
        if live:
            shared._flash("Not run: a replay holds the engine ("
                          + ", ".join(live) + ").", "warn",
                          detail="Stop or pause it from the Retrospective "
                          "tab first.")
            return RedirectResponse(here, status_code=303)
        # the sandbox's claim, as /run reads it (its middleware guard
        # covers /run and /retro/run only)
        sb = shared._sandbox_live_reason()
        if sb:
            shared._flash(f"Not run: {sb}.", "warn",
                          detail="Stop it from the Sandbox first.")
            return RedirectResponse(here, status_code=303)
        ui_state._status["running"] = "starting"
        ui_state._status.pop("stop_requested", None)
        ui_state._status["dataset_id"] = ds.id
        shared._invalidate_scans()
        ui_state._status["started_utc"] = time.time()
        ui_state._status["run_label"] = f"{fd} · {ds.name} · queued"
    ui_state._status["workroot"] = None
    ui_state._status["expected_total"] = (len(groups) * spec.replicates
                                          if engine in ("all", "pf") else None)
    ui_state._status["settings"] = starting_settings(spec)
    background.add_task(run_worker, spec)
    return RedirectResponse(here + "#results", status_code=303)


def _release(guard) -> None:
    """End a worker: stop the sleep guard, drop the scan caches and clear
    the console status a run or a replay held."""
    if guard is not None:
        try:
            guard.terminate()
        except Exception:
            pass
    shared._invalidate_scans()
    for k in ("running", "workroot", "expected_total", "started_utc",
              "dataset_id"):
        ui_state._status[k] = None
    ui_state._status["phase"] = ""
    ui_state._status["run_label"] = ""


@run_marker.marks(
    "own-data run",
    label=lambda spec: ((spec.extra or {}).get("dataset") or {}).get("name"))
def run_worker(spec) -> None:
    """The dataset run: _run_all's claim, ledger, lease and release around
    custom_run.run (hub-only steps are not in it). Every name the handlers
    and the finally read is bound before the try and all setup is inside
    it, so a raise in setup releases the route's "starting" claim."""
    ledger = None
    run_id = None
    outcome: dict = {}
    guard = None
    ref: dict = {}
    try:
        ref = (spec.extra or {}).get("dataset") or {}
        from app.core import custom_run
        from app.core.runs import Ledger, lease_workroot, starting_settings
        ledger = Ledger()
        guard = pipeline._sleep_guard()
        if not ui_state._status.get("started_utc"):
            ui_state._status["started_utc"] = time.time()
        ui_state._status["run_label"] = (
            f"{spec.forecast_date} · {ref.get('name', '')}"
            f" · {len(spec.locations)} group{'s' if len(spec.locations) != 1 else ''}")
        ui_state._status["settings"] = starting_settings(spec)
        ui_state._status["dataset_id"] = ref.get("id")
        ds = _D().from_spec(spec)
        run_id = ledger.open_run(
            spec, Path("pending"),
            versions._engine_versions_for_ledger("pf,analogue"))
        workroot = lease_workroot(run_id)
        ledger.set_workroot(run_id, workroot)
        if shared._name_workroot(workroot, f"dataset:{run_id}"):
            # Stop pressed while starting: end as stopped, nothing fitted
            from app.core.engines.pf import RunStopped
            raise RunStopped("stopped before fitting")
        state = (pipeline._pf_engine_state() if spec.engine in ("all", "pf")
                 else "absent")
        outcome, fails = custom_run.run(spec, ds, workroot,
                                        phase=shared._phase, pf_state=state)
        # no export file: every group abstained (or every export failed),
        # never a green "ok" with no forecast; the Results rows say why
        ledger.close_run(run_id, "partial" if fails or not outcome.get(
            "exports") else "ok", outcome)
        if not fails:
            try:
                from app.core import reclaim
                reclaim.prune_workroot(workroot)
            except Exception:
                pass
        ui_state._status["log"].append(
            f"{run_id}: dataset {ref.get('name')} done")
    except Exception as e:
        if run_id is None:
            # no ledger row yet (run_id comes from it): the log and a flash
            ui_state._status["log"].append(f"run setup failed: {str(e)[:200]}")
            shared._flash(f"Could not start the run on "
                          f"{ref.get('name', 'the dataset')}: {str(e)[:200]}",
                          "error")
        else:
            from app.core.engines.pf import RunStopped
            if isinstance(e, (RunStopped, custom_run.Stopped)):
                ledger.close_run(run_id, "stopped", outcome)
            else:
                ledger.close_run(run_id, "error",
                                 {"error": str(e)[:300], **outcome})
                ui_state._status["log"].append(f"{run_id}: ERROR {e}")
    finally:
        _release(guard)
        ui_state._status.pop("stop_requested", None)
        ui_state._status["settings"] = []


def run_page_extra(workroot: Path, res: dict) -> dict:
    """run.html's dataset block: exports, fans and member names."""
    from app.core import custom_run, hub_export
    from app.core.horizons import models_to_canonical
    fd = str(res.get("forecast_date", ""))
    ds_name = str((res.get("dataset") or {}).get("name") or "")
    hub = hub_export.names(ds_name, workroot)
    why = hub_export.why_not(workroot, hub)
    ready = not why
    week = hub_export.first_week(workroot)
    after = {}
    exports = custom_run.export_files(workroot)
    ds = get_dataset((res.get("dataset") or {}).get("id"))
    if ds is not None and fd:
        # what the dataset holds after the as-of, five weeks out (if any)
        import datetime as _dt
        try:
            lim = (_dt.date.fromisoformat(fd)
                   + _dt.timedelta(days=35)).isoformat()
            for n in (res.get("observed") or {}):
                s = ds.series(n)
                after[n] = [[d, v] for d, v in zip(s["dates"], s["values"])
                            if fd < d <= lim]
        except Exception:
            after = {}
    return {"dataset": res.get("dataset"),
            "dataset_members": MEMBER_NAMES,
            "exports": exports, "export_days": _export_days(exports, ds),
            # the names a hub knows the files by, and the files the zip
            # holds once both are typed
            # and, once a team is typed, what still keeps it back
            "hub_names": {**hub, "ready": ready,
                          "why": why if hub["team"] else "",
                          # the first week forecast's end, and the hub's
                          # date for the round
                          "week": week, "round": hub_export.round_date(
                              week, hub["days"]) if week else "",
                          "files": [
                n for n, _ in hub_export.files(workroot, hub["team"],
                                               hub["models"], hub["days"])]
                if ready else [],
                          "rules": _hub_rules(workroot, ds_name, hub, ready)},
            "fans_json": templating._script_json({
                "models": models_to_canonical(
                    res.get("models") or {}, res.get("horizon_convention")),
                "observed": res.get("observed") or {},
                "after": after, "date": fd, "names": MEMBER_NAMES,
                "colors": templating._member_colors()})}


def _hub_rules(workroot: Path, ds_name: str, hub: dict,
               ready: bool) -> dict | None:
    """The hub's rules kept for a run's dataset, None for none: {"since"}
    and, once the names are typed, what they say of the files
    ({"problems", "notes", "fewer"}; none for files that cannot be
    read)."""
    from app.core import hub_export
    kept = hub_export.rules(ds_name, hub_export.own_target(workroot))
    if kept is None:
        return None
    said = {}
    if ready:
        try:
            got = hub_export.found(workroot, hub, kept["tasks"])
            said = {k: got[k] for k in ("problems", "notes", "fewer")}
        except (OSError, ValueError, KeyError, StopIteration):
            pass                                # the download says so
    return {"since": kept["since"], **said}


def _export_days(exports: list, ds) -> str:
    """Which day of the week a run's export files are dated, when that is
    not a Saturday or the upload's own dates were not (``ds`` None once the
    dataset is deleted); "" when both are."""
    import datetime as _dt
    from app.core.datasets.checks import WEEKDAYS
    try:
        day = WEEKDAYS[_dt.date.fromisoformat(
            exports[0]["name"][:10]).weekday()]
    except (IndexError, ValueError):
        return ""
    said = f"Dated by week-ending {day}s"
    if day != "Saturday":
        return said + ", as your file's weeks end."
    shift = ((ds.meta.get("options") or {}).get("date_shift_days")
             if ds is not None else 0)
    return (f"{said}; your file's dates are {WEEKDAYS[(5 - shift) % 7]}s."
            if shift else "")


# ----------------------------------------------------------- Storage tab

def spec_dataset(spec) -> str:
    """The id of the dataset a run's spec (a ledger row's JSON) names; ''
    for a hub run or an unreadable spec."""
    try:
        d = json.loads(spec) if isinstance(spec, str) else (spec or {})
        ref = (d.get("extra") or {}).get("dataset") or {}
        return str(ref.get("id") or "") if isinstance(ref, dict) else ""
    except Exception:
        return ""


def storage_rows(workroots: list) -> list:
    """The Storage tab's rows for the stored datasets, newest first: each
    one's size with everything it holds (the upload, its replays, its runs'
    workroots) and the parts ("parts": the upload's data, replays and runs,
    each only when there are replays or runs to set it apart from; "goes":
    what a delete takes with it, '' for the upload alone). `workroots`: the
    panel's workroot rows, each with "bytes" and the "dataset" its spec
    names; a row on a stored dataset gets "dataset_name". "own_bytes" (the
    upload and replays) is what the panel's total adds: the runs are
    counted there as workroots."""
    from app.core import custom_retro as CX
    from app.core import retro
    try:
        items = _D().list_datasets()
    except Exception:
        return []
    out, earlier = [], earlier_files(items)
    for ds in items:
        own = storage_routes._tree_size(str(ds.path))
        rep = storage_routes._tree_size(str(CX.replay_root(ds)))
        runs = [w for w in workroots if w.get("dataset") == ds.id]
        for w in runs:
            w["dataset_name"] = ds.name
        run_b = sum(int(w.get("bytes") or 0) for w in runs)
        n_rep = len(CX.list_replays(ds))
        n_run = len(runs)
        # no "0 replays 0 B": a part shows only when it holds something
        parts, goes = [], []
        if n_rep or n_run:
            parts.append(f"data {retro.human_bytes(own - rep)}")
        if n_rep:
            parts.append(f"{n_rep} replay{'' if n_rep == 1 else 's'} "
                         f"{retro.human_bytes(rep)}")
            goes.append(f"its {n_rep} replay{'' if n_rep == 1 else 's'}")
        if n_run:
            parts.append(f"{n_run} run{'' if n_run == 1 else 's'} "
                         f"{retro.human_bytes(run_b)}")
            goes.append(f"its {n_run} run workroot"
                        f"{'' if n_run == 1 else 's'}")
        out.append({"id": ds.id, "name": ds.name, "own_bytes": own,
                    "earlier": (("stored " + stored_when(ds)).strip()
                                if ds.id in earlier else ""),
                    "bytes": own + run_b,
                    "size_h": retro.human_bytes(own + run_b),
                    "data_h": retro.human_bytes(own - rep),
                    "replays": n_rep, "replays_h": retro.human_bytes(rep),
                    "runs": n_run, "runs_h": retro.human_bytes(run_b),
                    "parts": parts,
                    "goes": ("With it go " + " and ".join(goes)
                             + ("; the runs' ledger rows are kept."
                                if n_run else ".")) if goes else "",
                    "busy": busy_with(ds.id)})
    return out


def delete_everything(ds) -> tuple:
    """Delete a dataset with everything its Storage size counts: the upload,
    its replays and its runs' workroots (their ledger rows are kept, as a
    workroot delete keeps them). Both delete routes use this, so the Data
    and Storage tabs free the same bytes. Returns (freed, gone, kept)."""
    from app.core import retro
    freed, gone, kept = 0, 0, 0
    for w in storage_routes._storage_inventory({})["workroots"]:
        if w.get("dataset") != ds.id:
            continue
        # the workroot delete's own checks: never a live or protected tree
        p, _why = storage_routes._storage_target("workroot", w["id"])
        if p is None:
            kept += 1
            continue
        try:
            size = retro.dir_size(p)
            retro.delete_tree(p)
            freed, gone = freed + size, gone + 1
        except Exception:
            kept += 1
    freed += retro.dir_size(ds.path)
    _D().delete(ds.id)
    _LAST.pop(ds.id, None)
    shared._invalidate_scans()
    return freed, gone, kept


def deleted_message(ds, freed: int, gone: int, kept: int,
                    replays: int = 0) -> tuple:
    """(message, kind, detail) of a dataset delete's notice; the detail
    names only what the dataset had (its replays, its runs' workroots),
    sentence by sentence, so it never starts with a space or says "the
    rest" when nothing went."""
    from app.core import retro
    went = [f"{n} {w}{'' if n == 1 else 's'}" for n, w in
            ((replays, "replay"), (gone, "run workroot")) if n]
    parts = []
    if went:
        parts.append(f"Its {' and '.join(went)} went with it"
                     + ("; the runs' ledger rows are kept." if gone else "."))
    if kept:
        # the workroots that could not be deleted: "the rest" only beside
        # the ones that went
        parts.append("The rest stay under Run workroots." if gone else
                     "The run workroot stays under Run workroots."
                     if kept == 1 else
                     f"The {kept} run workroots stay under Run workroots.")
        return ((f"Deleted {ds.name}, but {kept} run workroot"
                 f"{'' if kept == 1 else 's'} could not be deleted."), "warn",
                " ".join(parts))
    return (f"Deleted {ds.name}: {retro.human_bytes(freed)} freed.", "ok",
            " ".join(parts))


@router.post("/storage/datasets/{ds_id}/delete")
def storage_delete(request: Request, ds_id: str, confirm: str = Form("")):
    """Delete a dataset from the Storage tab with everything its size there
    counts: the upload, its replays and its runs' workroots (their ledger
    rows are kept, as a workroot delete keeps them). The name confirms it;
    refused while a run or replay uses it."""
    back = shared._back(request, "/storage")
    shared._invalidate_scans()
    _delete_confirmed(ds_id, confirm)
    return back


# -------------------------------------------------------- Retrospective

#: a replay's default weeks: the flu-season months (October to June)
REPLAY_MONTHS = (10, 11, 12, 1, 2, 3, 4, 5, 6)


def replay_window(dates: list) -> tuple:
    """(first, last) a replay offers by default: the flu-season weeks
    (October to June) of the newest season (August to July) holding 8 or
    more of them, so a summer tail is never the default; the whole range
    when the data span one season or no season holds 8 such weeks."""
    if not dates:
        return "", ""

    def season(d):
        y, m = int(d[:4]), int(d[5:7])
        return y if m >= 8 else y - 1
    if len({season(d) for d in dates}) < 2:
        return dates[0], dates[-1]
    by = {}
    for d in dates:
        if int(d[5:7]) in REPLAY_MONTHS:
            by.setdefault(season(d), []).append(d)
    for k in sorted(by, reverse=True):
        if len(by[k]) >= 8:
            return by[k][0], by[k][-1]
    return dates[0], dates[-1]


#: a Groundhog-only replay reads "under a minute" only up to this many
#: weeks x groups x data cells. The 200-group review file (104,000 cells)
#: replayed at 15.8 s a week on the lab Mac (2026-11-10), most of it the
#: persistence baseline reading the data again for every group, so about
#: 8e7 is a minute there; a quarter of that leaves a slower computer room.
#: Past it the line says nothing rather than guess (the cost model prices
#: fits only: app/core/estimates.py). static/dataset_replay.js reads it
#: from the form.
GROUNDHOG_QUICK = 20_000_000


def donor_line(weeks, counts: dict, need: int) -> tuple:
    """The Replay form's donor badge for `weeks` (ISO): (state, text), as
    static/dataset_replay.js donorBadge words it; ('', '') with no week.
    Informs only: Replay stays on, a week without donors ends "no
    forecast", and the count is at the shipped donor window."""
    if not weeks:
        return "", ""
    ok = sum(1 for w in weeks if counts.get(w, 0) >= need)
    return ("ok" if ok == len(weeks) else "warn",
            f"Groundhog donors: enough in {ok} of {len(weeks)} "
            f"week{'' if len(weeks) == 1 else 's'}")


def replay_estimate(weeks, groups: int, engine: str, *, replicates=None,
                    particles=None, season_start: str = "",
                    cells: int = 0) -> str:
    """The time line beside Replay, as static/dataset_replay.js computes
    it in the browser: with the filter, the cost model's span for `weeks`
    (ISO) of `groups` x Independent Runs fits each (app/core/estimates.py:
    the fits alone, at this console's width, 1 to 4 times the model before
    a recorded ratio), "about 1.2 to 4.8 h"; the Groundhog alone "under a
    minute" up to GROUNDHOG_QUICK; '' for nothing to say. Blank
    `replicates` and `particles` are the shipped values, a blank
    `season_start` each week's August 1."""
    from app.core import estimates as ES
    if not weeks:
        return ""
    if engine != "all":
        return ("under a minute"
                if len(weeks) * groups * cells <= GROUNDHOG_QUICK else "")
    K = forms._knobs.BY_KEY
    reps = int(replicates or K["pf.replicates"].default)
    parts = int(particles or K["pf.particles"].default)
    try:
        nobs = [ES.n_obs_for(w, season_start) for w in weeks]
    except ValueError:
        return ""
    lo, hi = ES.span(ES.run_seconds(nobs, groups * reps, parts))
    return ES.human(lo, hi)


def replay_facts(ds, dates: list, first: str, last: str) -> dict:
    """What the Replay form's two read-only lines need: the donor weeks
    of every forecast week (donor_weeks) and the estimate's data-est-*
    attributes (estimates.page_params) for the page's script, and both
    lines for the default range (all groups, the Groundhog alone, as the
    form opens), so they read right without script."""
    from app.core import estimates as ES
    entry, need = _donor_entry(ds), donor_need()
    counts, cells = entry["weeks"], entry["cells"]
    weeks = [w for w in dates if first <= w <= last]
    state, text = donor_line(weeks, counts, need)
    return {"est": {**ES.page_params(None), "data-cells": str(cells),
                    "data-gh-quick": str(GROUNDHOG_QUICK)},
            "donors_json": templating._script_json(
                {"need": need, "weeks": {w: counts.get(w, 0)
                                         for w in dates}}),
            "donor_state": state, "donor_text": text,
            "est_text": replay_estimate(weeks, len(ds.groups), "analogue",
                                        cells=cells)}


def retro_context(selected: str = "") -> dict:
    """The Retrospective tab's "Your data" tab: the stored datasets (for
    its picker) and the one it shows (``selected``, else the first), with
    that dataset's weeks, groups and replays, all rendered by the server
    so the form works without script; an upload's "Replay this" names the
    dataset, whose store confirmation and notices the tab shows once
    ("stored")."""
    from app.core import custom_retro as CX
    try:
        # a dataset whose files are incomplete is left out, as choices()
        items = [d for d in _D().list_datasets() if not damaged(d)]
    except Exception:
        items = []
    ds = next((d for d in items if d.id == selected), None) or (
        items[0] if items else None)
    view = None
    if ds is not None:
        reps = []
        for stamp, meta in CX.list_replays(ds)[:6]:
            st = meta.get("status") or "unknown"
            if st == "running" and _REPLAY.get("stamp") != stamp:
                st = "interrupted"
            summ = meta.get("summary") or {}
            rels = {m: (s.get("pooled") or {}).get("relwis")
                    for m, s in summ.items()}
            reps.append({"stamp": stamp, "status": st,
                         "kind": meta.get("replay_kind", ""),
                         "modified": bool(meta.get("knobs")),
                         # scored before the baseline was fixed
                         "old_rule": bool(rels) and not meta.get(
                             "baseline_rule"),
                         "first": meta.get("first"), "last": meta.get("last"),
                         "done": meta.get("weeks_completed", 0),
                         "total": meta.get("total_weeks", 0),
                         # the weeks the filter's step raised (contained)
                         "pf_failed": len(meta.get("pf_errors") or {}),
                         "rels": {m: v for m, v in rels.items()
                                  if v is not None}})
        dates = ds.forecast_dates()
        w0, w1 = replay_window(dates)
        view = {"id": ds.id, "name": ds.name, "groups": ds.groups,
                "vintage_true": ds.vintage_true, "pf": ds.pf_eligible,
                "kind": ds.kind, "snapshots": len(ds.vintages())
                if ds.vintage_true else 0,
                "first": dates[0] if dates else "",
                "last": dates[-1] if dates else "",
                "default_first": w0, "default_last": w1,
                "dates": dates, "replays": reps,
                "two_rules": len({r["old_rule"] for r in reps
                                  if r["rels"]}) > 1}
        view.update(replay_facts(ds, dates, w0, w1))
    # the Model settings panel of the tab's form (ids prefixed dsr-),
    # following the form's own model select; the counts-only rows hide
    # for a rate dataset (the page sets its kind)
    sel = view["id"] if view and view["id"] == selected else ""
    stored = _STORED.pop(sel, None) if sel else None
    if stored:
        stored = {"text": _whole_dates(stored["text"]),
                  "warnings": [_whole_dates(w) for w in stored["warnings"]]}
    panel = (dataset_panel(forms._knob_panel("forecast"),
                           where="replay", prefix="dsr-",
                           engine="dsr-engine") if view else None)
    return {"dataset_replay": {"datasets": _named(items),
                               "ds": view,
                               "pf_state": pipeline._pf_engine_state(),
                               "running": dict(_REPLAY),
                               "names": MEMBER_NAMES,
                               "engine_names": REPLAY_ENGINE_NAMES,
                               "knob_panel": panel,
                               "selected": view["id"] if view else "",
                               "stored": stored}}


@router.post("/retro/dataset/run")
def replay_start(background: BackgroundTasks, dataset: str = Form(...),
                 first: str = Form(""), last: str = Form(""),
                 groups: list = Form([]), engine: str = Form("analogue"),
                 weeks_to_drop: str = Form(""), flusurv: str = Form(""),
                 particles: str = Form(""), replicates: str = Form(""),
                 season_start: str = Form(""), drop_same_day: str = Form(""),
                 knob_fields: dict = Depends(_knob_fields),
                 knobs: str = Form("")):
    """Replay a week range of a dataset (the Retrospective tab's card),
    with the Model settings panel's values (dataset_panel): resolved as a
    dataset run resolves them, recorded with the replay when any is off
    the shipped value, and none that does not apply."""
    from app.core import custom_retro as CX
    ds = get_dataset(dataset)
    # back to the replay form, on this dataset while it exists
    back = RedirectResponse(f"/retro?dataset={ds.id}" if ds is not None
                            else "/retro?tab=own", status_code=303)
    if ds is None:
        shared._flash("Not started: that dataset no longer exists.", "warn")
        return back
    if shared._refuse_if_restart_pending():
        return back
    if engine not in CX.ENGINES:
        shared._flash(f"Not started: choose {GROUNDHOG}, alone or with "
                      f"{FILTER}.", "warn")
        return back
    if engine == "all" and not (ds.pf_eligible
                                and pipeline._pf_engine_state() == "ready"):
        shared._flash(f"Not started: {FILTER} cannot replay "
                      f"{ds.name}.", "warn",
                      detail=f"{_dataset_view(ds)['pf_why']}.")
        return back
    weeks = CX.weeks_between(ds, forms._str_field(first).strip(),
                             forms._str_field(last).strip())
    if not weeks:
        shared._flash(f"Not started: no weeks of {ds.name} fall in that "
                      "range.", "warn")
        return back
    pick = [g for g in groups if g in ds.groups]
    if not pick or "all" in groups:
        pick = list(ds.groups)
    # the panel's values: the older field names ride as legacy fields; a
    # fixed season start must precede every replayed week (check_dates)
    legacy = {f: forms._str_field(v).strip() for f, v in (
        ("particles", particles), ("replicates", replicates),
        ("season_start", season_start), ("weeks_to_drop", weeks_to_drop),
        ("drop_same_day", drop_same_day)) if forms._str_field(v).strip()}
    try:
        nd = forms._knobs.resolve(
            knob_values(ds, knob_fields, knobs), engine, scope="forecast",
            forecast_date=weeks[0], oracle_step=False, legacy=legacy,
            check_dates=tuple(weeks[-1:]))
        extra = {}
        if forms._str_field(flusurv).lower() in ("1", "on", "true", "yes"):
            extra = _flusurv_extra()
        forms._knobs.write_extra(nd, extra)
        # the partial-week rule assumes admission counts: refused here
        from app.core import missing as _missing
        _missing.refuse_on_dataset(extra, ds.name)
    except ValueError as e:                  # KnobError is a ValueError
        # the setting by the panel's label and its value in plain words,
        # as the dataset's Forecast form says it; never the knob's key
        shared._flash(f"Not started: {forms._refusal_words(str(e))}", "warn")
        return back
    kspec = forms._knobs.spec_fields(nd)
    k = int(kspec.pop("weeks_to_drop", 0))
    with ui_state._engine_lock:
        if ui_state._status.get("running") or _REPLAY:
            shared._flash("Not started: a run or replay holds the engine.",
                          "warn", detail="Wait for it or stop it first.")
            return back
        live = sorted(x for x in retro_seasons._known_seasons()
                      if retro_seasons._season_status(x)
                      in retro_seasons._RETRO_ACTIVE)
        if live:
            shared._flash("Not started: a season replay holds the engine ("
                          + ", ".join(live) + ").", "warn",
                          detail="Stop or pause it first.")
            return back
        sb = shared._sandbox_live_reason()
        if sb:
            shared._flash(f"Not started: {sb}.", "warn",
                          detail="Stop it from the Sandbox first.")
            return back
        stamp = CX.new_stamp(ds)
        _REPLAY.update({"id": ds.id, "stamp": stamp})
        ui_state._status["running"] = f"dataset-replay:{stamp}"
        ui_state._status["dataset_id"] = ds.id
        ui_state._status["started_utc"] = time.time()
        ui_state._status["run_label"] = (f"replay of {ds.name}: {weeks[0]} to "
                                         f"{weeks[-1]} · queued")
        ui_state._status["settings"] = []
        ui_state._status["workroot"] = None
        ui_state._status["expected_total"] = None
    # knob keywords only when set: a shipped replay's call is as before
    background.add_task(replay_worker, ds.id, stamp, weeks, pick, engine, k,
                        extra, **kspec)
    return RedirectResponse(f"/retro/dataset/{ds.id}/{stamp}",
                            status_code=303)


@run_marker.marks(
    "dataset replay", ident=lambda ds_id, stamp, *a, **k: stamp,
    label=lambda *a, **k: str(ui_state._status.get("run_label") or "")
    .replace(" · queued", ""))
def replay_worker(ds_id, stamp, weeks, groups, engine, k, extra,
                  **kspec) -> None:
    """One dataset replay (custom_retro.run) holding the engine claim;
    `kspec`: the knobs' RunSpec fields (particles, replicates, jitter,
    season_start, drop_same_day), only those set."""
    from app.core import custom_retro as CX
    guard = pipeline._sleep_guard()
    try:
        ds = _D().get(ds_id)
        out = CX.replay_dir(ds, stamp)
        state = pipeline._pf_engine_state() if engine == "all" else "absent"

        def progress(asof, i, n):
            ui_state._status["phase"] = f"replayed {asof} ({i} of {n} weeks)"
            ui_state._status["run_label"] = (
                f"replay of {ds.name}: week {i} of {n}")

        def on_wr(wr):
            ui_state._status["workroot"] = str(wr)
        stop = out / "STOP"
        CX.run(ds, weeks, groups, engine=engine, weeks_to_drop=k,
               extra=extra, out_dir=out, pf_state=state, progress=progress,
               stop_file=stop, on_workroot=on_wr, **kspec)
    except Exception as e:
        ui_state._status["log"].append(f"dataset replay {stamp}: ERROR {e}")
    finally:
        _REPLAY.clear()
        _release(guard)


def stop_replay(ds_id: str, stamp: str) -> bool:
    """Ask the live dataset replay to stop after its current group (its
    STOP file, and its filter workroot's); False when it is not the one
    running."""
    from app.core import custom_retro as CX
    ds = get_dataset(ds_id)
    if ds is None or not CX.valid_stamp(stamp) or \
            _REPLAY.get("stamp") != stamp:
        return False
    (CX.replay_dir(ds, stamp) / "STOP").touch()
    w = ui_state._status.get("workroot")
    if w:
        (Path(w) / "STOP").touch()
    return True


@router.post("/retro/dataset/{ds_id}/{stamp}/stop")
def replay_stop(ds_id: str, stamp: str):
    stop_replay(ds_id, stamp)
    return RedirectResponse(f"/retro/dataset/{ds_id}/{stamp}",
                            status_code=303)


def _baseline_words(meta: dict) -> str:
    """A replay's baseline and the weeks it was built from; one stored
    before the rule was recorded keeps its numbers, and says which it had
    (custom_run.BASELINE_RULE)."""
    from app.core.custom_run import BASELINE, earlier_baseline
    base = meta.get("baseline") or BASELINE
    if not meta.get("summary"):
        return base
    was = earlier_baseline(meta, meta.get("weeks_to_drop"))
    if was and meta.get("pf"):
        was += ("; the particle filter's forecasts near zero also lacked "
                "the floor a run gives them")
    return f"{base} ({was or meta['baseline_rule']})"


def _late_weeks(meta: dict) -> str:
    """How many group-weeks of a replay each model forecast from an earlier
    week, or not at all, because the newest was not reported: the engines'
    notes (custom_retro); "" for none."""
    from app.core import runs as runs_mod
    said = []
    for m, key in runs_mod.ANCHOR_NOTE_KEYS:
        notes = [str(v) for wk in (meta.get(key) or {}).values()
                 for v in wk.values()]
        notes = [v for v in notes
                 if not v.startswith(runs_mod._OWN_ROW_PREFIXES)]
        out = sum(v.startswith("abstained") for v in notes)
        bits = [f"{n:,} group-week{'' if n == 1 else 's'} {what}"
                for n, what in ((len(notes) - out, "anchored earlier"),
                                (out, "abstained")) if n]
        if bits:
            said.append(f"{MEMBER_NAMES.get(m, m)}: {', '.join(bits)}")
    return "; ".join(said)


@router.get("/retro/dataset/{ds_id}/{stamp}", response_class=HTMLResponse)
def replay_page(request: Request, ds_id: str, stamp: str, h: str = "0"):
    """One dataset replay: pooled relWIS vs the persistence baseline (named),
    the national group beside it, WIS by horizon and group, coverage, and a
    fan-over-time per group at one horizon."""
    from app.core import custom_retro as CX
    from app.core import horizons as hz
    ds = get_dataset(ds_id)
    if ds is None or not CX.valid_stamp(stamp) \
            or not CX.replay_dir(ds, stamp).is_dir():
        # a page of the console (the Retrospective tab lists the replays)
        from app.ui.routes import output as output_routes
        return output_routes._notice(
            request, 404, "empty", "No such replay",
            action=((f"/retro?dataset={ds.id}" if ds else "/retro?tab=own"),
                    "Open Retrospective"),
            active="Retrospective", heading="Replay")
    meta, fc, cells, cov = CX.load(CX.replay_dir(ds, stamp))
    status = meta.get("status") or "unknown"
    live = _REPLAY.get("stamp") == stamp
    if status == "running" and not live:
        status = "interrupted"
    h = h if h in hz.HORIZONS else "0"
    # per group: the final series, and each week's forecast at horizon h
    fans = {}
    for g in (meta.get("groups") or []):
        s = ds.series(g)
        per = {}
        for m in ("analogue", "pf"):
            pts = []
            for asof, mm in sorted(fc.items()):
                q = ((mm.get(m) or {}).get(g) or {}).get(h)
                if not q:
                    continue
                lv = {float(L): v for L, v in q.items()}
                import pandas as _pd
                end = (_pd.Timestamp(asof)
                       + _pd.Timedelta(days=7 * (int(h) + 1))).date()
                pts.append([end.isoformat(), lv.get(0.5), lv.get(0.25),
                            lv.get(0.75), lv.get(0.025), lv.get(0.975)])
            if pts:
                per[m] = pts
        fans[g] = {"series": s, "fc": per}
    from app.core import missing as _missing
    summ = meta.get("summary") or {}
    abst = meta.get("abstained") or {}
    # a replay stored before the filter had one name holds an older one
    pf = FILTER if meta.get("pf") else ("not run: " + meta["pf_skipped"]
                                        if meta.get("pf_skipped")
                                        else "not run")
    settings = [
        ("data", f"{ds.name} ({meta.get('replay_kind', '')})"),
        ("weeks", f"{meta.get('total_weeks', 0)} ({meta.get('first')} to "
                  f"{meta.get('last')})"),
        ("groups", ", ".join(meta.get("groups") or [])),
        # the donors (a replay recorded before the own-data label
        # carries only the full label)
        (GROUNDHOG, meta.get("analogue_donors") or meta.get("analogue")
         or ""),
        ("particle filter", pf),
        ("weeks dropped", str(meta.get("weeks_to_drop", 0))),
        ("baseline", _baseline_words(meta)),
        ("newest week unreported", _late_weeks(meta)),
        # recorded only with a missing-data rule on ("" otherwise)
        ("flagged weeks", _missing.replay_count(meta.get("data_flags")))]
    if meta.get("knobs"):
        # recorded only off the shipped values, as a hub replay's is; in
        # words, less the weeks dropped listed above
        try:
            from app.core import custom_run
            K = forms._knobs
            settings.append(("model settings", K.words(
                K.from_record(meta["knobs"]), skip={"run.weeks_to_drop"},
                notes=custom_run.KNOB_NOTES)))
        except Exception:
            settings.append(("model settings",
                             "modified (unreadable record)"))
    return templating.templates.TemplateResponse(request, "retro_dataset.html", {
        **source.page(source.OWN, ds.id),
        "active": "Retrospective", "ds": ds, "stamp": stamp, "meta": meta,
        "status": status, "live": live, "h": h,
        "horizons": list(hz.HORIZONS), "summary": summ,
        "abstained": {m: sum(len(v) for v in d.values())
                      for m, d in abst.items()},
        # the weeks the filter's step raised (custom_retro contained it):
        # {asof: "<step>: <reason>"}, and the member's name for the badge
        "pf_errors": meta.get("pf_errors") or {},
        "pf_name": MEMBER_NAMES[forms._knobs.MEMBERS[0]],
        "member_names": MEMBER_NAMES, "settings": settings,
        "fans_json": templating._script_json(fans),
        "names_json": templating._script_json(MEMBER_NAMES),
        "member_colors_json": templating._script_json(
            templating._member_colors())})

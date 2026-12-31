"""Data (GET /data): the vintage browser and the freshness panel, the hub
pull (POST /data/pull) and the freshness check (POST /freshness).

The vintage readers are TTL-cached per path. _data_context also builds
datasets_ui's dataset view, and the Forecast tab and the startup warm pass
read _vintage_frame here. An APIRouter server.py includes.
"""
from __future__ import annotations

import time

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from app.core import ttlcache
from app.ui import state
from app.ui.shared import _flash, _invalidate_scans
from app.ui.state import _engine_lock, _status
from app.ui.templating import _script_json, _season_colors, templates

router = APIRouter()


# === Data (/data): read-only vintage views -> data.html ===
# Archived vintage CSVs (~600 KB) are immutable: long TTL, keyed by path +
# date; the hub pull calls _invalidate_scans().

VINTAGE_TTL_S = 300.0


@ttlcache.ttl_cache(ttl_s=VINTAGE_TTL_S)
def _vintage_frame(path: str):
    """A vintage CSV parsed once and shared, keyed by path. Callers must
    not mutate the frame."""
    import pandas as pd
    tdf = pd.read_csv(path, dtype={"location": str})
    tdf["location"] = tdf["location"].str.zfill(2)
    return tdf


# the readers take the file's path: an archived vintage's, or the live
# target file's when the browser shows the week the archive lacks
@ttlcache.ttl_cache(ttl_s=VINTAGE_TTL_S)
def _vintage_summary(path: str, date: str) -> dict:
    return state.data_mod.vintage_summary(date, path)


@ttlcache.ttl_cache(ttl_s=VINTAGE_TTL_S)
def _vintage_locations(path: str, date: str) -> tuple:
    return tuple(state.data_mod.vintage_location_names(date, path))


@ttlcache.ttl_cache(ttl_s=VINTAGE_TTL_S)
def _vintage_series(path: str, date: str, loc: str) -> dict:
    return state.data_mod.vintage_series(date, loc, path)


@ttlcache.ttl_cache(ttl_s=VINTAGE_TTL_S)
def _twin_words(date: str) -> str:
    """How the hub archive's own file for a shipped week compares with the
    snapshot runs read; "" for a week with no such file."""
    try:
        twin = state.data_mod.archive_twin(date)
    except Exception as e:
        return f"could not be compared ({type(e).__name__})"
    if twin is None:
        return ""
    if not twin["differ"]:
        return "the same values"
    return (f"{twin['differ']:,} of {twin['values']:,} values differ; runs "
            "read the snapshot")


def trims_of(knobs) -> tuple:
    """(weeks to drop, the same-day week dropped) of a form's settings by
    key, as its fields hold them (" 1" is 1, as a run reads it); a value
    that is no whole number is 0."""
    try:
        drop = max(int(str((knobs or {}).get("run.weeks_to_drop") or 0)), 0)
    except ValueError:
        drop = 0
    return (drop,
            str((knobs or {}).get("run.drop_same_day") or "").lower()
            in ("1", "true", "on", "yes"))


def _newest_report(knobs=None):
    """Did every jurisdiction report the newest week (app/core/reported.py),
    judged with the "Newest weeks reading 0" setting the Forecast form
    opens with; None without hub data, and a report with an `error` when the
    check fails. `knobs` (settings by key: the Forecast
    tab's box, a run) judges it with those settings instead, the trims and
    the "Collapsed newest week" setting included."""
    from app.core import reported
    from app.ui.state import _last_form
    if isinstance(knobs, dict):
        drop, same_day = trims_of(knobs)
        return reported.check(
            str(knobs.get("data.trailing_zero")
                or reported.MS.TRAILING_ZERO),
            weeks_to_drop=drop, drop_same_day=same_day,
            partial_rule=str(knobs.get("data.partial_week") or ""))
    from app.ui.forecast_aids import opening_form
    knobs = opening_form(_last_form, str).get("knobs") or {}
    rule = str(knobs.get("data.trailing_zero") or "") if isinstance(
        knobs, dict) else ""
    return reported.check(rule or reported.MS.TRAILING_ZERO)


#: the clone's state a pull just established, for the page the pull
#: reloads, with the monotonic time it was set ("at"). One-shot, and only
#: within PULLED_TTL_S: later visits read "not checked" until a check, so
#: no "up to date" outlives the moment it was true (a pull whose page was
#: left before the answer must not say it on a visit hours later)
_pulled: dict = {}

#: how long a pull's "up to date" waits for the page the pull reloads
PULLED_TTL_S = 60.0

#: the clock _pulled is timed by (a test sets its own)
_clock = time.monotonic


def _take_pulled():
    """The freshness a pull just established, taken once; None when there
    is none or it is older than PULLED_TTL_S."""
    f, at = _pulled.pop("freshness", None), _pulled.pop("at", None)
    if f is None or at is None or not 0 <= _clock() - at <= PULLED_TTL_S:
        return None
    return f


def _data_context(loc: str = "", vintage: str = "", freshness=None) -> dict:
    """Data page context: the latest vintage's freshness panel and the
    vintage browser's selection. Read-only; bad selections fall back to the
    defaults with a note, never an error page."""
    import re as _re
    vs = state.data_mod.vintages()
    # the weeks served from the shipped snapshots (data/vintages/), not the
    # hub archive: the page marks them so a reader can tell the two apart
    try:
        shipped = [w for w in state.data_mod.shipped_weeks()
                   if state.data_mod.vintage_source(w)["kind"] == "shipped"]
    except Exception:
        shipped = []
    ctx = {"active": "Data", "latest_vintage": vs[-1] if vs else "none",
           "n_vintages": len(vs), "freshness": freshness,
           "shipped": shipped, "n_shipped": len(shipped),
           "shipped_labels": {w: state.data_mod.vintage_source(w)["label"]
                              for w in shipped},
           # shipped weeks the archive has since gained a file for, with
           # other values: a run reads the shipped one
           "revised": [w for w in shipped if "differ" in _twin_words(w)],
           "latest": None, "vintages": list(reversed(vs)),
           "sel_vintage": "", "sel_loc": "", "loc_names": [],
           # the live target file's newest week, when the archive has not
           # caught up: the browser offers it first (a real-time run reads it)
           "live_entry": None,
           "sel_summary": None, "series_table": [], "series_n": 0,
           "series_json": "null", "peak": None, "view_note": "",
           # season-over-season chart palette (fallback for --season-N)
           "season_colors_json": _script_json(_season_colors())}
    ctx["vintage_rows"] = _vintage_rows(vs)
    _set_season_vars(ctx, [])
    # the live target file: its newest week is what a real-time run reads
    # when the hand-kept archive has not caught up yet
    try:
        ctx["live_week"] = state.data_mod.live_newest_week()
    except Exception:
        ctx["live_week"] = None
    ctx["live_age"] = _data_age(ctx["live_week"])
    lw = ctx["live_week"]
    if lw and (not vs or lw > vs[-1]):
        ctx["live_entry"] = lw
        ctx["vintages"] = [lw] + ctx["vintages"]
    ctx["hub_new"] = _new_data(freshness)
    # no clone at all: the card says so and what fetches it (nothing on
    # this page can; Update data pulls an existing clone)
    ctx["hub_missing"] = state.data_mod.hub_missing()
    ctx["example_weeks"] = state.data_mod.example_weeks()
    # no folder at all: a pull is refused (_pull), so it is never primary
    ctx["hub_absent"] = bool(state.data_mod.hub_missing(data=False))
    # the newest week's reporting, from the file a real-time run reads
    ctx["newest_report"] = _newest_report()
    # the hub models runs are compared against (an older sparse clone may
    # lack them; Update data adds them)
    ctx["comparators"] = state.data_mod.comparators()
    ctx["comparators_missing"] = [k for k, ok in ctx["comparators"].items()
                                  if not ok]
    # a target file that is there but cannot be read (absent is no data
    # yet): the card warns of it, and Update data's notice does too
    try:
        ctx["live_problem"] = state.data_mod.live_read_problem()
    except Exception:
        ctx["live_problem"] = ""
    # what the last check found, in one plain line (none before a check)
    ctx["hub_outcome"] = _hub_outcome(
        freshness, [] if ctx["hub_absent"] else ctx["comparators_missing"])
    # the "Your datasets" card (built here so /freshness keeps it)
    from app.ui import datasets_ui as _dsu
    ctx.update({"datasets": _dsu.dataset_rows(), "upload": None, "ds": None})
    live = ctx["live_entry"]
    if not vs and not live:
        return ctx
    if vs:
        latest = vs[-1]
        try:
            ctx["latest"] = _vintage_summary(
                str(state.data_mod.vintage_path(latest)), latest)
        except Exception as e:
            ctx["view_note"] = ("Could not read the latest vintage "
                                f"({type(e).__name__}). The archive may still "
                                "be updating; try again shortly.")
            return ctx
    # the browser opens on the newest data: the live week when the archive
    # lacks it, else the latest vintage
    newest = live or latest
    sel_v = (vintage if _re.fullmatch(r"\d{4}-\d{2}-\d{2}", vintage or "")
             and (vintage in vs or vintage == live) else newest)
    if vintage and sel_v != vintage:
        ctx["view_note"] = (f"No archived vintage for {vintage}; showing "
                            f"the latest, {newest}.")
    try:
        pv = str(state.data_mod.live_path() if sel_v == live
                 else state.data_mod.vintage_path(sel_v))
        names = list(_vintage_locations(pv, sel_v))
        sel_loc = loc if loc in names else (names[0] if names else "")
        if loc and sel_loc != loc:
            note = (f"{ctx['view_note']} " if ctx["view_note"] else "")
            ctx["view_note"] = (note + "That location is not in the "
                                f"{sel_v} vintage; showing {sel_loc}.")
        ctx["sel_vintage"], ctx["sel_loc"] = sel_v, sel_loc
        ctx["loc_names"] = names
        ctx["sel_summary"] = _vintage_summary(pv, sel_v)
        ctx["sel_twin"] = _twin_words(sel_v)
        series = _vintage_series(pv, sel_v, sel_loc) if sel_loc else {}
        dates = list(series.get("dates") or [])
        values = list(series.get("values") or [])
        ctx["series_n"] = len(dates)
        # recent weeks, newest first
        ctx["series_table"] = list(zip(dates, values))[-12:][::-1]
        if values:
            pk = max(range(len(values)), key=lambda i: values[i])
            ctx["peak"] = (dates[pk], values[pk])
        # the full series for the Plotly chart
        if values:
            ctx["series_json"] = _script_json(
                {"dates": [str(d)[:10] for d in dates],
                 "values": [float(v) for v in values]})
        # the chart's seasons share the strip's colours
        _set_season_vars(ctx, [_season_label(d) for d in dates])
    except Exception as e:
        ctx["view_note"] = (f"Could not read the {sel_v} vintage "
                            f"({type(e).__name__}).")
    return ctx


def _set_season_vars(ctx: dict, more) -> None:
    """The page's season colours (_season_vars) over the strip's seasons and
    `more` (the chart's), onto each strip row and for the chart's script."""
    sv = _season_vars([r["season"] for r in ctx["vintage_rows"]]
                      + list(more))
    ctx["season_vars"] = sv
    for r in ctx["vintage_rows"]:
        r["var"] = sv.get(r["season"], "")


#: days past a week's Saturday after which its data counts as overdue: the
#: hub adds each week on the Wednesday after it (4 days), so a week's data
#: is due by day 11 at the latest
STALE_AFTER_DAYS = 11


def _data_age(week, today=None) -> dict | None:
    """The "Data through" week's age as a badge: {"text": "9 days",
    "state": neutral, or warn past STALE_AFTER_DAYS}; None without a
    readable week."""
    from datetime import date as _d
    try:
        wk = _d.fromisoformat(str(week)[:10])
    except (TypeError, ValueError):
        return None
    days = ((today or _d.today()) - wk).days
    if days < 0:
        return None
    text = "today" if days == 0 else f"{days} day{'s' if days != 1 else ''}"
    return {"text": text,
            "state": "warn" if days > STALE_AFTER_DAYS else "neutral"}


def _new_data(f) -> bool:
    """Whether a freshness check found flu data the clone lacks (the
    outcome line's rule, _hub_outcome): a newer week in the hub's target
    file, a newer archived week, or a target file on disk that is not the
    hub's. Update data is then the page's primary action. Commits that
    bring no new week are not new data. False when unchecked or offline."""
    try:
        o = _hub_outcome(f)
    except Exception:
        return False
    return bool(o and o["new"])


def _day(iso) -> str:
    """A week's date as a reader says it: "Nov 21" (no year; the Data
    through row above gives it in full)."""
    from datetime import date as _d
    d = _d.fromisoformat(str(iso)[:10])
    return f"{d:%b} {d.day}"


def _new_weeks(local, remote) -> str:
    """The weeks a pull brings, in words: "the week ending Nov 28 is",
    "the weeks ending Nov 28 and Dec 5 are", "the weeks ending Nov 28 to
    Dec 12 are"; "weeks through Nov 28 are" with no local week."""
    from datetime import date as _d, timedelta
    r = _d.fromisoformat(str(remote)[:10])
    if not local:
        return f"weeks through {_day(r)} are"
    first = _d.fromisoformat(str(local)[:10]) + timedelta(days=7)
    n = max(1, (r - first).days // 7 + 1)
    if n == 1:
        return f"the week ending {_day(r)} is"
    joiner = "and" if n == 2 else "to"
    return f"the weeks ending {_day(first)} {joiner} {_day(r)} are"


def _git_reason(words: str) -> str:
    """git's (or the system's) reason as a reader takes it: without its
    "fatal:" or "error:" lead, an error number ("[Errno 20]"), or a
    closing full stop."""
    import re
    words = re.sub(r"^(fatal|error):\s*", "", (words or "").strip())
    words = re.sub(r"^\[(Errno|WinError) \d+\]\s*", "", words)
    return words.rstrip(". ") or "git gave no reason"


def _hub_outcome(f, missing=()) -> dict | None:
    """The FluSight hub card's plain outcome after Check for new data:
    {"state": a tips.alert kind, "text": one line, "new": whether Update
    data is the next step}; None only before a check, so every check ends
    in a line the card shows and its status line speaks ("same_as": the
    id of the card's alert that already shows the line, where the card
    draws it once). Commits and origin stay in the card's "Hub clone
    details" fold; this line says what they mean, from what the commits
    change in the folders FluBNF reads (f.changed). `missing`: the
    comparator folders the clone lacks (a pull adds them)."""
    if f is None:
        return None
    detail = f.detail or ""
    reason = detail.split(": ", 1)[1] if ": " in detail else ""
    if detail.startswith("no hub clone"):
        # the card's own no-data sentence (data.html, id="hub-missing")
        from app.ui.templating import hub_setup_text
        return {"state": "warn", "new": False, "same_as": "hub-missing",
                "text": ((f"No FluSight data: {reason}." if reason
                          else "No FluSight data.")
                         + f" To fetch it, {hub_setup_text()}.")}
    if detail.startswith("fetch failed"):
        if f.offline:
            return {"state": "warn", "new": False,
                    "text": ("Could not reach the FluSight hub: check the "
                             "internet connection and try again")}
        # git refused the clone itself (dubious ownership, not a git
        # repository, a file at the hub path): no connection cures that,
        # so the line gives git's reason
        return {"state": "warn", "new": False,
                "text": f"Could not check the FluSight hub: {_git_reason(reason)}"}
    try:
        if f.remote_live and (not f.local_live or f.remote_live > f.local_live):
            return {"state": "info", "new": True,
                    "text": ("New flu data: "
                             f"{_new_weeks(f.local_live, f.remote_live)} "
                             "ready to update")}
        if (f.remote_latest and f.local_latest
                and f.remote_latest > f.local_latest):
            return {"state": "info", "new": True,
                    "text": ("New flu data: the archived week ending "
                             f"{_day(f.remote_latest)} is ready to update")}
        since = f.local_live or f.local_latest
        lead = f"No new flu data since {_day(since)}" if since else "No new flu data"
    except (TypeError, ValueError):
        return {"state": "warn", "new": False,
                "text": ("Could not read the hub clone: a week in the flu "
                         "data is not a date")}
    if f.tree_stale:                     # True; None is "git could not say"
        return {"state": "info", "new": True,
                "text": ("Your copy of the flu data differs from the "
                         "hub's: Update data replaces it")}
    if f.behind and not f.remote_live:
        # commits came, but the hub's file could not be read to say
        # whether they hold a new week
        return {"state": "info", "new": True,
                "text": "The hub has changed since your last update: "
                        "Update data brings the changes in"}
    if f.behind is None and not f.is_fresh:
        # nothing compared: git could not count the commits between the
        # clone and the hub (check_freshness's "could not compare")
        why = (_git_reason(reason)
               if detail.startswith("could not compare") else "")
        return {"state": "warn", "new": False,
                "text": "Could not read the hub clone"
                        + (f": {why}" if why else "")}
    if missing:
        return {"state": "info", "new": True,
                "text": (f"{lead}, but the hub's {' and '.join(missing)} "
                         "forecasts are missing: Update data adds them")}
    if f.behind:
        # commits with no newer week: what they change in the folders the
        # sparse clone holds and FluBNF reads (most are teams' forecasts,
        # which it never holds). Nothing there makes the pull the next step
        if f.changed is None:
            return {"state": "info", "new": False,
                    "text": (f"{lead}. The hub has changed since your last "
                             "update; Update data brings the changes in.")}
        news = _hub_news(f.changed)
        if news:
            return {"state": "info", "new": False,
                    "text": (f"{lead}. The hub has {news}; Update data "
                             "brings them in.")}
        # commits that change nothing FluBNF reads: up to date for its
        # data, once git has said the file on disk is origin's
        if f.tree_stale is False:
            return {"state": "ok", "new": False,
                    "text": f"{lead}: you are up to date"}
    elif f.is_fresh:
        return {"state": "ok", "new": False, "text": f"{lead}: you are up to date"}
    # level by the count, but git did not confirm the rest (data._not_level)
    if (f.detail or "").startswith("the hub clone's commit"):
        return {"state": "warn", "new": False,
                "text": (f"{lead}, but the hub clone holds commits the hub "
                         "does not have")}
    return {"state": "warn", "new": False,
            "text": (f"{lead}, but FluBNF could not confirm your copy of "
                     "the flu data is the hub's")}


#: what a change in one of the folders FluBNF reads brings, as the object
#: of "The hub has ...", in the order said; the comparators' folders are
#: named from data.COMPARATORS (_hub_news)
_HUB_DIR_NEWS = (("target-data", "revised flu data"),
                 ("auxiliary-data", "updated archive files"))


def _hub_news(changed) -> str:
    """What a check's commits change in the folders FluBNF reads (a
    Freshness's `changed`), in words: "new FluSight baseline and ensemble
    forecasts", "revised flu data", "updated archive files", joined with
    "and"; "" for none."""
    comp = state.data_mod.COMPARATORS
    names = [name for name, sub in comp if sub in changed]
    parts = [f"new FluSight {' and '.join(names)} forecasts"] if names else []
    parts += [words for d, words in _HUB_DIR_NEWS if d in changed]
    known = {sub for _n, sub in comp} | {d for d, _w in _HUB_DIR_NEWS}
    parts += [f"new files in {d}" for d in changed if d not in known]
    if len(parts) < 2:
        return "".join(parts)
    return ", ".join(parts[:-1]) + " and " + parts[-1]


def _season_vars(labels) -> dict:
    """{season label: colour token}: the newest season --gold, the older
    ones --season-1, -2, ... by rank, as the season-over-season chart draws
    them. One map for the Archive strip and the chart, so a season keeps
    one colour on the page."""
    n = len(_season_colors() or []) or 1
    out = {}
    for k, s in enumerate(sorted(set(labels), reverse=True)):
        out[s] = "--gold" if k == 0 else f"--season-{(k - 1) % n + 1}"
    return out


def _season_label(day) -> str:
    """A date's season (August to July), as the strip and the chart name
    it: 2025-26."""
    from datetime import date as _d
    d = _d.fromisoformat(str(day)[:10])
    y = d.year if d.month >= 8 else d.year - 1
    return f"{y}-{str(y + 1)[2:]}"


def _vintage_rows(vs) -> list:
    """The archive as rows: one per season (August to July), each vintage
    a (week offset from August 1, date) point, newest season first."""
    from datetime import date as _d
    rows = {}
    for v in vs:
        try:
            d = _d.fromisoformat(str(v)[:10])
        except ValueError:
            continue
        y = d.year if d.month >= 8 else d.year - 1
        off = (d - _d(y, 8, 1)).days // 7
        rows.setdefault(y, []).append((off, str(v)[:10]))
    pal = _season_colors() or []          # the player's palette: a list
    out = []
    for i, y in enumerate(sorted(rows, reverse=True)):
        label = f"{y}-{str(y + 1)[2:]}"
        if isinstance(pal, dict):
            color = pal.get(label, "currentColor")
        elif pal and isinstance(pal[0], (list, tuple)):
            color = dict(pal).get(label, "currentColor")
        else:
            color = pal[i % len(pal)] if pal else "currentColor"
        out.append({"season": label, "points": sorted(rows[y]), "color": color})
    return out


@router.get("/data", response_class=HTMLResponse)
def data_page(request: Request, loc: str = "", vintage: str = "",
              source: str = "", then: str = "", tab: str = "",
              update: str = ""):
    """The FluSight hub's cards and vintages, or your data (tab=own, a
    dataset named by source, or the upload box a form's "Upload a dataset"
    opens, then=): the upload box and the stored datasets, with one of
    them in the browser. ``update`` names a stored dataset whose next file
    is to be uploaded: the box opens with its name."""
    from app.ui import datasets_ui as _dsu, source as _source
    # opened from a Forecast or Retrospective form's "Upload a dataset":
    # the upload box's button back to that form is the primary one
    upload_then = then if then in _dsu.UPLOAD_THEN else ""
    if not (source or upload_then or update or tab == "own"):
        return templates.TemplateResponse(
            request, "data.html",
            {**_data_context(loc, vintage, freshness=_take_pulled()),
             **_source.page(_source.HUB)})
    # the dataset named, else on the tab itself the one last opened; none
    # beside a form's "Upload a dataset" (a foreign Host never gets here:
    # shared._same_host_guard)
    ds = _dsu.get_dataset(source) if source else None
    why = _dsu.damaged(ds) if ds is not None else ""
    if source and (ds is None or why):
        _flash(why or "That dataset is not stored.", "warn")
        ds = None
    nxt = _dsu.get_dataset(update) if update else None
    if update and nxt is None:
        _flash("That dataset is not stored.", "warn")
    if ds is None and not upload_then:
        ds = nxt if nxt is not None and not _dsu.damaged(nxt) else \
            _dsu.get_dataset(
            _source.pick(i for i, _ in _dsu.choices()))
    ctx = {**_data_context(), "upload_then": upload_then,
           **_source.page(_source.OWN, ds.id if ds is not None else "")}
    if nxt is not None:
        # Values as chosen for the file before; left to the numbers
        # ("detect") when they were then
        how = nxt.meta.get("options") or {}
        ctx["upload"] = {"name": nxt.name, "then": upload_then, "chk": None,
                         "target_before": nxt.meta.get("target") or "",
                         "part_before": _dsu.part_of(nxt),
                         "kind": nxt.kind if how.get("kind_from")
                         == "declared" else ""}
        ctx["upload_next"] = nxt.name
    if ds is not None:
        ctx.update(_dsu.data_context(ds, loc, vintage))
        _dataset_season_vars(ctx, ds)
    return templates.TemplateResponse(request, "data.html", ctx)


def _dataset_season_vars(ctx: dict, ds) -> None:
    """A dataset's page: its chart's season colours from the dataset's own
    seasons (the newest --gold, each season its own token, the same for
    every group and snapshot), not the hub's map, which ranks the hub's
    seasons and gave two of the dataset's seasons one colour. The hub's
    Archive strip above is another source's seasons: it keeps its plain
    palette, so no token stands for one season there and another in the
    chart."""
    try:
        labels = [_season_label(w) for w in ds.weeks()]
    except Exception:
        labels = []
    ctx["season_vars"] = _season_vars(labels)
    for r in ctx.get("vintage_rows") or []:
        r["var"] = ""


# === Console controls on the Data tab: /data/pull, /freshness ===
# Both answer JSON when asked (Accept: application/json): the page's script
# posts them that way, shows a progress bar meanwhile, and reloads or
# updates the card. A plain form post (no script) gets the page as before.

def _wants_json(request: Request) -> bool:
    return "application/json" in (request.headers.get("accept") or "")


def _pull_clause(rep, comp: dict) -> str:
    """At most one short clause for what matters after a pull: states not
    reported, a comparator missing, or states reading 0 (counts, never
    names: the card names them). A check that failed says so; a file no
    run may read is _pull's own clause."""
    if rep is not None and rep.error and not rep.refused:
        return rep.problem[0].lower() + rep.problem[1:]
    if rep is not None and rep.unreported:
        n = len(rep.unreported)
        return f"{n} state{'s' if n != 1 else ''} not reported"
    missing = [k for k, ok in comp.items() if not ok]
    if missing:
        return ("comparators missing" if len(missing) > 1
                else f"{missing[0]} comparator missing")
    if rep is not None and rep.zeros:
        n = len(rep.zeros)
        return f"{n} state{'s' if n != 1 else ''} read{'s' if n == 1 else ''} 0"
    return ""


def _live_values():
    """{(date, location): value} of the live target file, or None when it
    is absent or unreadable (read before and after a pull, to count what
    the pull revised)."""
    try:
        import pandas as pd
        p = state.data_mod.live_path()
        if not p.is_file():
            return None
        df = pd.read_csv(p, usecols=["date", "location", "value"],
                         dtype={"date": str, "location": str})
        vals = pd.to_numeric(df["value"], errors="coerce")
        return {(str(d)[:10], str(l).zfill(2)): (None if pd.isna(v) else float(v))
                for d, l, v in zip(df["date"], df["location"], vals)}
    except Exception:
        return None


def _live_refusal() -> str:
    """Why no run may read the live target file (app/core/target_file.py);
    "" for a whole one, an absent one, or a check that fails (the newest
    week's own check says that)."""
    from app.core import target_file as _tf
    try:
        p = state.data_mod.live_path()
        return _tf.refusal(p) if p.is_file() else ""
    except Exception:
        return ""


def _pull_changes(before, after, vals_before, vals_after) -> list:
    """The flash's change clauses after a pull: "+N weeks" when the data
    moved on, "N revised values" when values already held changed, "N
    values gone" when the new file no longer reports them; [] when nothing
    is known to have changed."""
    out = []
    from datetime import date as _d
    try:
        n = (_d.fromisoformat(after) - _d.fromisoformat(before)).days // 7
    except (TypeError, ValueError):
        n = 0
    if n > 0:
        out.append(f"+{n} week{'s' if n != 1 else ''}")
    if vals_before and vals_after:
        gone = {k for k, v in vals_before.items()
                if v is not None and vals_after.get(k) is None}
        rev = sum(1 for k, v in vals_before.items()
                  if k in vals_after and vals_after[k] != v
                  and k not in gone)
        if rev:
            out.append(f"{rev:,} revised value{'s' if rev != 1 else ''}")
        if gone:
            out.append(f"{len(gone):,} value{'s' if len(gone) != 1 else ''} "
                       "gone")
    return out


def _pull() -> tuple:
    """Run the hub pull and flash its outcome; (ok, message)."""
    # server-side mirror of /api/busy under _engine_lock: refuse only while a
    # run starts or reads hub files (materializing/preparing)
    with _engine_lock:
        running = _status.get("running")
        phase = (_status.get("phase") or "").lower()
        if running and (running == "starting"
                        or "materializing" in phase
                        or "preparing" in phase):
            msg = ("Not pulled: a run is reading the hub files ("
                   + (_status.get("run_label") or str(running)) + ").")
            why = ("Updating data would change those files mid read. Try "
                   "again once fitting starts or the run finishes.")
            _flash(msg, "warn", detail=why)
            return False, f"{msg} {why}"
    # no folder to pull: the setup step fetches a clone
    why = state.data_mod.hub_missing(data=False)
    if why:
        from app.ui.templating import hub_setup_text
        msg = f"Could not update the hub clone: {why}."
        _flash(msg, "error", detail=f"To fetch it, {hub_setup_text()}.")
        return False, f"{msg} To fetch it, {hub_setup_text()}."
    try:
        before = state.data_mod.newest_week()
    except Exception:
        before = None
    # the live file's values, to say what the pull changed (None: unread)
    values_before = _live_values()
    comp_before = state.data_mod.comparators()
    ok, msg = state.data_mod.pull_hub()
    _invalidate_scans()
    if not ok:
        # the reason, then (after a newline) what to do, with the command:
        # both in the notice itself, where the command can be copied
        reason, _nl, advice = msg.partition("\n")
        msg = ("Could not update the hub clone: "
               + (reason[:300].rstrip(". ")
                  or "git exited nonzero with no message")
               + "." + (f" {advice.strip()}" if advice.strip() else ""))
        # a clone the merge already moved (data._pull_hub's last check)
        # holds the hub's new files: its archive is not "unchanged"
        moved = reason.startswith("it moved to the hub's newest commit")
        tail = "" if moved else "The local archive is unchanged."
        _flash(msg, "error", detail=tail)
        return False, msg + (f" {tail}" if tail else "")
    try:
        after = state.data_mod.newest_week()
    except Exception:
        after = None
    if after and after != before:
        # new data: the Forecast tab's date follows it (a stale remembered
        # date would otherwise hold the form on last week)
        from app.ui.state import _last_form
        if _last_form:
            _last_form["forecast_date"] = after
    # a plain lead, never git's own transcript (fast-forward listings, file
    # counts): whether the data moved is what the user needs; then at most
    # one clause that matters, and any repair the pull made
    # "up to date" only when git says the file on disk is origin's and
    # HEAD is origin/main's commit (data.fresh_after_pull)
    fresh = state.data_mod.fresh_after_pull()
    if after and before and after != before:
        was = before[5:] if before[:4] == after[:4] else before
        lead = f"New data: through {after} (was {was})"
    elif after:
        lead = (f"Up to date · data through {after}" if fresh.is_fresh
                else f"Updated · data through {after}")
    else:
        lead = "Updated"
    bits = [lead]
    # a target file no run may read (app/core/target_file.py): its changes
    # are not counted
    bad = _live_refusal()
    # what changed, in counts: weeks added, earlier values revised or gone
    values_after = None if bad else _live_values()
    bits += _pull_changes(before, after, values_before, values_after)
    comp_after = state.data_mod.comparators()
    rep = _newest_report()
    clause = _pull_clause(rep, comp_after)
    if clause:
        bits.append(clause)
    # the comparator folders a sparse clone lacked and this pull added
    added = [k for k, ok in comp_after.items() if ok and not comp_before.get(k)]
    if added:
        bits.append(f"{' and '.join(added)} comparator"
                    f"{'s' if len(added) > 1 else ''} added")
    # every repair the pull made, each restore and each discarded edit
    # (decision D17: an edit under the folders FluBNF reads is undone and
    # named); git's own line (the first) is not said
    notes = msg.split(" · ")[1:]
    bits += notes
    kind = "warn" if any(n.startswith("discarded") for n in notes) else "ok"
    # the submitted record: the hub's own NAU files and the stored runs
    # they match, then each week's archive put on that run
    sub, sub_warn = _submitted_notes()
    bits += sub
    if sub_warn:
        kind = "warn"
    if not fresh.is_fresh:
        bits.append(_not_level_words(fresh.detail))
        kind = "warn"
    # a target file that is there but cannot be read: warned, not refused
    why = state.data_mod.live_read_problem()
    if why:
        bits.append(f"the hub's target file could not be read: {why}")
        kind = "warn"
    elif bad:
        from app.core import target_file as _tf
        bits.append(f"the hub's target file cannot be used: {bad}. "
                    f"{_tf.ADVICE}")
        kind = "warn"
    elif rep is not None and rep.lost_words:
        if rep.lost:             # in place of the pull's own count of them
            bits = [b for b in bits if not b.endswith(" gone")]
        bits.append(rep.lost_words)
        kind = "warn"
    elif rep is not None and rep.error:
        kind = "warn"
    _flash(" · ".join(bits), kind)
    # what the pull left, as git reads it: the page it reloads says so, if
    # it comes within PULLED_TTL_S
    _pulled.update(freshness=fresh, at=_clock())
    return True, " · ".join(bits)


def _submitted_notes() -> tuple:
    """After a pull: make the submitted record (app/core/submitted) from
    the hub's NAU files, then put each week's archive on the run they match
    (pipeline.archive_submitted), never while a console run is on (the
    next update does it). (notice clauses, warn): a clause per archive
    changed; one, a warning, when the hub listed NAU's files but they
    could not be read or matched. A hub clone FluBNF cannot list them in
    says nothing: the record and the archive stay as they were."""
    from app.core import submitted as _sub
    got = _sub.refresh()
    if not got.get("ok"):
        if got.get("listed"):
            return [f"NAU's files on the hub could not be read: "
                    f"{str(got.get('error') or '')[:160]}"], True
        return [], False
    from app.ui import pipeline
    # held through the archive, so no console run starts meanwhile
    with _engine_lock:
        if _status.get("running"):
            return [], False
        try:
            return pipeline.archive_submitted(), False
        except Exception as e:
            return [f"the archive was not checked against the hub's files: "
                    f"{(str(e) or type(e).__name__)[:160]}"], True


def _not_level_words(detail: str) -> str:
    """The notice's clause when a pull left the clone not level with
    origin (data._not_level's detail)."""
    if detail.startswith("the target file on disk"):
        return "the target file on disk is still not the hub's"
    if detail.startswith("the hub clone's commit"):
        return "the hub clone is not on the hub's newest commit"
    return "could not confirm the files match the hub's"


@router.post("/data/pull")
def data_pull(request: Request):
    """Explicit hub update -- looking never pulls; pulling is a button."""
    ok, msg = _pull()
    if _wants_json(request):
        return JSONResponse({"ok": ok, "message": msg})
    return RedirectResponse("/data", status_code=303)


@router.post("/freshness", response_class=HTMLResponse)
def freshness(request: Request):
    f = state.data_mod.check_freshness()
    if _wants_json(request):
        cls, words = f.pill()
        # "new_data": Update data is the page's primary (flu data the
        # clone lacks, or comparator folders a pull adds; never commits
        # alone), never with no hub folder, where a pull is refused.
        # "outcome": the plain line the card shows above its fold
        absent = bool(state.data_mod.hub_missing(data=False))
        missing = [] if absent else [
            k for k, ok in state.data_mod.comparators().items() if not ok]
        outcome = _hub_outcome(f, missing)
        new = (_new_data(f) or bool(missing)) and not absent
        return JSONResponse({"ok": True, "fresh": f.is_fresh, "pill": cls,
                             "words": words, "detail": f.detail,
                             "new_data": new, "outcome": outcome})
    from app.ui import source as _source
    return templates.TemplateResponse(
        request, "data.html", {**_data_context(freshness=f),
                               **_source.page(_source.HUB)})


"""The weekly report's "All locations" pages: every location's forecast at
a glance, before the files go to the hub.

One small panel per location (US first, then the states and territories
by name), three across: the last weeks observed, both models' forecasts
for horizons 0 to 3 (the median and the 95% interval, one colour per
model) and last season's counts over the same weeks of the year, shifted
52 weeks forward, dashed. The national panel also sits, larger, under
the map (us_feature_html). Printed, each page holds 3 by 5 panels, so the 53
locations fill four pages; a browser's or the window's Print, Save as PDF
gives the PDF.

Panels are inline SVG drawn here (no plotly): 53 of them load at once and
print exactly as they look. Colours come from the page's tokens (the
observed counts, last season, the axes) and the members' colours (the
fans), so both themes and print read.

Two data steps: grid_data() (at run time, in ui/pipeline.py) reduces the
run to the bundle's "grid" field (version 8); grid_html() draws it
(render_bundle). An older bundle has no "grid" and its report has no
such pages.
"""
from __future__ import annotations

import html as _html
from datetime import date, timedelta

#: observed weeks a panel shows before the as-of (the as-of's included)
OBS_WEEKS = 10
#: the quantile levels a panel keeps (it draws the 95% band and median)
LEVELS = (0.025, 0.25, 0.5, 0.75, 0.975)
#: the models a panel draws, in drawing order (the Oracle SIHRS on top)
MODELS = ("analogue", "pf")
#: panels per printed page (3 across, 5 down)
PER_PAGE = 15
#: last season = 52 weeks earlier: the same weekday, the same week of the
#: year within one (a 53-week MMWR year moves it by one week)
SHIFT = timedelta(days=364)


def season_label(d: date) -> str:
    """The flu season (August to July) a date falls in: '2025-26'."""
    y = d.year if d.month >= 8 else d.year - 1
    return f"{y}-{(y + 1) % 100:02d}"


def _q(qmap: dict, level: float) -> float:
    """One quantile from a {level: value} map whose keys may be floats or
    strings."""
    for k, v in qmap.items():
        try:
            if abs(float(k) - level) < 1e-9:
                return float(v)
        except (TypeError, ValueError):
            continue
    best = min(qmap, key=lambda k: abs(float(k) - level))
    return float(qmap[best])


def _h(qd: dict, h: int):
    return (qd or {}).get(str(h), (qd or {}).get(h))


def _whole(v: float) -> float:
    """A value as the CSV writes it: whole admissions, half to even
    (submit._hub_values' np.rint)."""
    return float(round(v))


def model_fan(qd: dict, times: list) -> dict | None:
    """One model's panel fan: {"times": the four target dates, "q": per
    horizon [q2.5, q25, q50, q75, q97.5]} in whole admissions, the values
    the submitted CSV carries (so the panel and its flags read the file,
    not the unrounded forecast); None without all four horizons."""
    rows = []
    for h in range(4):
        g = _h(qd, h)
        if not isinstance(g, dict) or not g:
            return None
        row = [_whole(_q(g, L)) for L in LEVELS]
        for i in range(1, len(row)):          # monotone, as submitted
            row[i] = max(row[i], row[i - 1])
        rows.append(row)
    return {"times": list(times), "q": rows}


def file_fans(rows, f2k: dict) -> dict:
    """A hub file's rows (dicts of text) as location key -> target date ->
    {level: value}: the admissions quantiles. A location with a value that
    is no number is left out whole. `f2k`: {location code: its key}."""
    by, bad = {}, set()
    for r in rows:
        if (r.get("output_type") != "quantile"
                or r.get("target") != "wk inc flu hosp"):
            continue
        k = f2k.get(str(r.get("location")))
        if not k:
            continue
        try:
            level, v = float(r["output_type_id"]), float(r["value"])
        except (TypeError, ValueError):
            bad.add(k)
            continue
        by.setdefault(k, {}).setdefault(
            str(r["target_end_date"]), {})[str(level)] = v
    return {k: q for k, q in by.items() if k not in bad}


def location_keys() -> dict:
    """{location code: its key in file_fans}: "US" or the abbreviation."""
    from flubnf.settings import load_locations
    locs = load_locations()
    return dict(zip(locs.location.astype(str), locs.abbreviation))


def submitted_fans(folder) -> dict:
    """This run's files: the CSVs it wrote, beside its report
    (submission/<hub id>[-suffix]/, in the workroot and the archive alike,
    or the member's export where it wrote that instead: the filter's of a
    run without the Oracle step, archive_record.export_member),
    after the whole output stage, the upper-tail cap included, as model ->
    location key ("US" or the abbreviation) -> target date -> {level:
    value}. A location with a value that is no number is left out whole. {}
    without files (an older run, a site build)."""
    import csv
    from pathlib import Path

    from app.core.archive_record import export_member
    from app.core.custom_run import EXPORT_DIR
    from app.core.submit import hub_model_id
    dirs, own = ([d for d in root.iterdir() if d.is_dir()]
                 if root.is_dir() else []
                 for root in (Path(folder) / "submission",
                              Path(folder) / EXPORT_DIR))
    if not dirs and not own:
        return {}
    try:
        f2k = location_keys()
    except Exception:
        return {}
    out = {}
    for m in MODELS:
        hub = hub_model_id(m)
        files = sorted((f for d in ([d for d in dirs if d.name == hub
                                     or d.name.startswith(hub + "-")]
                                    or [d for d in own
                                        if export_member(d.name) == m])
                        for f in d.glob("*.csv")),
                       key=lambda f: f.stat().st_mtime)
        if not files:
            continue
        try:
            with open(files[-1], newline="", encoding="utf-8") as fh:
                out[m] = file_fans(csv.DictReader(fh), f2k)
        except (OSError, KeyError, ValueError):
            continue
    return out


def _moved(filed: list, own: list) -> bool:
    """Whether a file's fan differs from the model's own: exactly, for a
    grid kept in whole admissions (model_fan); by more than one admission
    for an older bundle's grid, which kept the quantiles unrounded (to two
    decimals), so no file matches it exactly."""
    if all(float(v).is_integer() for r in own for v in r):
        return filed != own
    return any(abs(a - b) > 1.0
               for ra, rb in zip(filed, own) for a, b in zip(ra, rb))


def attach_submitted(grid: dict | None, sub: dict) -> dict | None:
    """The grid with each panel's submitted fans ("submitted": model ->
    {"times", "q"}) where the file differs from the panel's own, the
    model's before the upper-tail cap (Ely, 2026-10-28). Unchanged where
    nothing moved, rounding to whole admissions included: only a location
    the cap changed carries a "cap applied" link. A model drawn on a panel
    whose own file has no row for the location is in the panel's
    "no_rows"; a drawn model with no file at all, when the run wrote the
    other's, is in the grid's "no_file": neither is drawn from a file."""
    if not grid or not sub:
        return grid
    panels, no_file = [], set()
    for p in grid.get("panels") or []:
        s, none = {}, []
        for m, f in (p.get("models") or {}).items():
            by_t = (sub.get(m) or {}).get(p.get("key"))
            if m not in sub:
                no_file.add(m)
            elif not by_t:
                none.append(m)
            if not by_t or not all(str(x) in by_t for x in f["times"]):
                continue
            q = [[_whole(_q(by_t[str(x)], L)) for L in LEVELS]
                 for x in f["times"]]
            if _moved(q, f["q"]):
                s[m] = {"times": list(f["times"]), "q": q}
        panels.append(dict(p, **({"submitted": s} if s else {}),
                           **({"no_rows": none} if none else {})))
    return dict(grid, panels=panels,
                **({"no_file": [m for m in MODELS if m in no_file]}
                   if no_file else {}))


#: a panel's word for each mark of the cap's record (tailcap.FLAGS), and
#: what it means on the panels' key
CAP_WORDS = {
    "thin_upper": ("thin", "the upper-tail cap cut most of a model's "
                           "range above its median"),
    "floor_bound": ("least exponent", "the cap's exponent is the smallest "
                                      "allowed, so a model's upper levels "
                                      "stay at or over the limit"),
    "median_over_limit": ("over the cap", "a model's upper levels stay at or "
                          "over the cap's limit, its median there too, or 0"),
    "median_not_positive": ("over the cap", ""),
    "no_level": ("no cap", "the cap had no level to work from there")}
NO_ROWS = ("not in the file", "the location is not in a model's file")
RESCALED = ("rescaled", "the filter's level was multiplied by less than 0.8 "
                        "or more than 1.25 to meet the newest report")


def attach_cap(grid: dict | None, rec: dict | None,
               dropped: dict | None = None,
               rescaled: dict | None = None) -> dict | None:
    """The grid with what the run's record marked on each panel: "marks",
    [(word, title)], from the cap's record per location (`rec`: the
    bundle's tail_cap, whose "by_location" holds tailcap.cap_record per
    model), from the locations a file lacks ("no_rows",
    attach_submitted; `dropped`: the bundle's submission_dropped, for the
    reason) and from the rescale to the newest report (`rescaled`:
    app/core/rescale.py's record, per model), a factor outside its band.
    Unchanged for a run that recorded none."""
    from app.core import rescale
    from flubnf import tailcap
    if not grid:
        return grid
    by = (rec or {}).get("by_location") or {}
    far = {m: dict(rescale.outside(d)) for m, d in
           rescale.of({"rescale": rescaled}).items()}
    mode = str((rec or {}).get("mode") or "")
    panels, seen = [], set()
    for p in grid.get("panels") or []:
        # the record names a location as the run did; a panel's name reads
        # "United States" for the national series
        names = [p.get("loc"), p.get("name"), p.get("key")]
        marks: dict = {}
        for m in MODELS:
            if m not in (p.get("models") or {}):
                continue
            r = next(((by.get(m) or {})[n] for n in names
                      if n in (by.get(m) or {})), None)
            for f, words in (tailcap.flag_notes(r, mode) if r else {}).items():
                marks.setdefault(CAP_WORDS[f][0], []).append(
                    f"{short(p, m)}: {words}")
                seen.add(f)
            e = next(((far.get(m) or {})[n] for n in names
                      if n in (far.get(m) or {})), None)
            if e:
                marks.setdefault(RESCALED[0], []).append(
                    f"{short(p, m)}: {rescale.words(e)}")
            if m in (p.get("no_rows") or ()):
                why = next((d[n] for k, d in (dropped or {}).items()
                            if _is_model(k, m) for n in names if n in d), "")
                marks.setdefault(NO_ROWS[0], []).append(
                    f"{short(p, m)}: left out of this run's file"
                    + (f" ({why})" if why else ""))
        panels.append(dict(p, marks=[(w, "; ".join(t))
                                     for w, t in marks.items()])
                      if marks else p)
    return dict(grid, panels=panels)


def _is_model(folder: str, m: str) -> bool:
    """Whether a submission folder's name (<hub id>[-suffix]) is `m`'s."""
    from app.core.submit import hub_model_id
    hub = hub_model_id(m)
    return folder == hub or str(folder).startswith(hub + "-")


def left_out_html(line: str | None) -> str:
    """The line for a hub file without the horizon that set the cap's
    exponent (report_v2.cap_left_out), under the panels' key; "" without
    one."""
    return (f'<p class="g-tailkey" data-left-out>{_html.escape(line)}</p>'
            if line else "")


def marks_key(grid: dict | None) -> str:
    """What the marks on the panels mean ("" for none), each word once."""
    words = {w for p in (grid or {}).get("panels") or []
             for w, _ in p.get("marks") or ()}
    out = [f"{w}: {why}" for w, why in CAP_WORDS.values()
           if why and w in words]
    for word, why in (RESCALED, NO_ROWS):
        if word in words:
            out.append(f"{word}: {why}")
    return " \u00b7 ".join(out)


def any_capped(grid: dict | None) -> bool:
    """Whether the cap changed any location's file (the report-wide
    Submitted / Before cap switch shows only then)."""
    return any(p.get("submitted") for p in (grid or {}).get("panels") or [])


def shown(panel: dict) -> dict:
    """The panel as it opens: the submitted fans where they differ, the
    model's own kept under "before" (tail_ratios reads both)."""
    s = panel.get("submitted")
    if not s:
        return panel
    return dict(panel, models={**(panel.get("models") or {}), **s},
                before=panel.get("before") or panel.get("models") or {})


def last_season(history: list, first: str, last: str) -> list:
    """history: [(iso date, value)] for one location, any span. The
    counts 52 weeks before [first, last], dated 52 weeks later so they sit
    on this season's axis."""
    lo = date.fromisoformat(first) - SHIFT
    hi = date.fromisoformat(last) - SHIFT
    out = []
    for d, v in history:
        try:
            dd = date.fromisoformat(str(d)[:10])
        except ValueError:
            continue
        if lo <= dd <= hi and v is not None:
            out.append([(dd + SHIFT).isoformat(), float(v)])
    return sorted(out)


def grid_data(asof: str, locations: list, keys: dict, names: dict,
              obs: dict, model_q: dict, history: dict,
              left_out: dict | None = None) -> dict:
    """The bundle's "grid" field.

    locations: the run's location names; keys: name -> the report's key
    ("US" or a state's abbreviation); names: name -> the panel title.
    obs: name -> [(iso date, value)], the run's observed series.
    model_q: model -> name -> horizon -> {level: value}.
    history: name -> [(iso date, value)], settled counts reaching back a
    season (empty when no vintage could be read).
    left_out: model -> name -> the weeks of `obs` that model left out of its
    fit. A panel holds those it draws under "left_out", for its models
    with a forecast, and no such key without one."""
    base = date.fromisoformat(asof)
    times = [(base + timedelta(days=7 * (h + 1))).isoformat()
             for h in range(4)]
    panels = []
    for loc in locations:
        o = [[str(d)[:10], float(v)] for d, v in (obs.get(loc) or [])
             if v is not None][-OBS_WEEKS:]
        first = o[0][0] if o else (base - timedelta(
            days=7 * (OBS_WEEKS - 1))).isoformat()
        fans = {}
        for m in MODELS:
            f = model_fan((model_q.get(m) or {}).get(loc), times)
            if f:
                fans[m] = f
        shown = {d for d, _ in o}
        out = {m: ws for m in fans if (ws := [
            w for w in ((left_out or {}).get(m) or {}).get(loc) or ()
            if w in shown])}
        panels.append({"key": keys.get(loc, loc),
                       "name": names.get(loc, loc),
                       "observed": o,
                       "last_season": last_season(history.get(loc) or [],
                                                  first, times[-1]),
                       "models": fans,
                       **({"left_out": out} if out else {})})
    # US first, then by name
    panels.sort(key=lambda p: (p["key"] != "US", p["name"]))
    return {"asof": asof, "times": times,
            "last_season_label": season_label(base - SHIFT),
            "panels": panels}



# ------------------------------------------------------------- the flags
_SHORT = {"pf": "Oracle SIHRS", "analogue": "Groundhog"}


def named(grid: dict | None, names: dict) -> dict | None:
    """The grid with the run's own name for each member it draws (`names`:
    report_v2.run_names): on the grid, and on each panel for what is drawn
    from a panel alone. Unchanged where the run's names are the usual
    ones (_SHORT)."""
    own = {m: names.get(m, _SHORT[m]) for m in MODELS}
    if not grid or own == _SHORT:
        return grid
    return dict(grid, names=own, panels=[
        dict(p, names=own) for p in grid.get("panels") or []])


def short(p: dict | None, m: str) -> str:
    """Member `m`'s name on a grid or one of its panels (named)."""
    return ((p or {}).get("names") or _SHORT).get(m, m)


def _md(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.strftime('%b')} {d.day}"


def _last_target(panel: dict) -> str:
    """The panel's last target week as "Oct 31" ("" without a fan)."""
    for f in (panel.get("models") or {}).values():
        ts = f.get("times") or []
        if ts:
            try:
                return _md(ts[-1])
            except (TypeError, ValueError):
                return ""
    return ""


def used(panel: dict, model: str) -> list:
    """The panel's observed rows that `model` fitted: those it left out
    (grid_data's left_out) are drawn, and nothing is measured from them."""
    from app.core.fitted import split
    return split(panel.get("observed"), 0,
                 (panel.get("left_out") or {}).get(model))[0]


def flags(panel: dict) -> list:
    """What makes a panel worth a second look, in a few words each:
    a model whose 4-week-ahead median (horizon 3) is below the latest
    count, and two models whose medians for the last target week fall
    outside each other's 95% intervals."""
    out = []
    fans = panel.get("models") or {}
    last = {m: (used(panel, m) or [[None, 0]])[-1][1] for m in MODELS}
    low = [m for m in MODELS
           if m in fans and 0 < last[m] and fans[m]["q"][3][2] < last[m]]
    if low:
        out.append(("falls", "4-week-ahead median below the latest "
                    "count (" + ", ".join(short(panel, m) for m in low)
                    + ")"))
    if all(m in fans for m in MODELS):
        a, p = fans["analogue"]["q"][3], fans["pf"]["q"][3]
        if not (a[0] <= p[2] <= a[4]) or not (p[0] <= a[2] <= p[4]):
            when = _last_target(panel) or "the last target week"
            out.append(("disagree", f"by {when} one model's median is "
                        "outside the other's 95% interval"))
    return out


#: the line a run with no cap reads its tail figures against: horizon 3's
#: 97.5% quantile over the recent level above which a panel's figure turns
#: red (Ely, 2026-10-28; the upper-tail cap's 15 times). A capped run's
#: line is its own cap: the figure is over the level its cap multiplies,
#: red above its n (cap_settings; decided 2026-11-27).
TAIL_X = 15.0

#: the level a figure is a multiple of (flubnf.tailcap.LEVELS; a run with
#: no cap: "mean"), in the legend's words (tail_key) and in each figure's
#: own (tail_words)
LEVEL_WORDS = {"mean": "the average of the last three weeks of data",
               "last": "the last week of data",
               "larger": "the larger of the last week and the average of "
                         "the last three weeks"}
_LEVEL_SHORT = {"mean": "the last three weeks' average",
                "last": "the last week's count",
                "larger": "the larger of the last week and the three-week "
                          "average"}


#: the cap's level and form before their knobs existed (output.tail_level
#: came on 2026-11-11, output.tail_mode before it): a run that records a cap
#: but not these capped on the mean of the last three weeks, by clipping
_LEVEL_BEFORE_KNOB, _MODE_BEFORE_KNOB = "mean", "clip"


def cap_of_record(rec) -> dict | None:
    """A run's upper-tail cap from what the run recorded ({"n", "level",
    "mode"}, as the pipeline's outcome["tail_cap"] or a knobs.json's
    values): {"n", "level", "levels": {member: level}
    (flubnf.tailcap.member_levels), "mode"}. A cap the run did not record
    is none, and a level or form it did not record is the one in force
    before their knobs, never today's default. None for no cap (0, absent,
    or a value that does not read). Never raises."""
    import math
    try:
        from flubnf import tailcap
        if not rec:
            return None
        n = float(rec.get("n", rec.get("output.tail_cap")) or 0)
        if not (math.isfinite(n) and n > 0):
            return None
        level = str(rec.get("level", rec.get("output.tail_level"))
                    or _LEVEL_BEFORE_KNOB)
        levels = tailcap.member_levels(level)
        mode = str(rec.get("mode", rec.get("output.tail_mode"))
                   or _MODE_BEFORE_KNOB)
    except Exception:
        return None
    return {"n": n, "level": level, "levels": levels, "mode": mode}


def cap_settings(folder) -> dict | None:
    """The run's own upper-tail cap, as the knobs.json beside its report
    records it (app.core.knobs.read_record: the values the run used, written
    for a modified run and carried into an archived week), through
    cap_of_record. None for a run with no cap: no file (a shipped run), no
    cap recorded, a cap of 0, or a file or value that does not read. Never
    raises. It reads the file only: report_v2.render_bundle reads a
    bundle's own recorded cap ("tail_cap") first and comes here only for an
    older bundle."""
    try:
        from app.core.knobs import read_record
        return cap_of_record(read_record(folder))
    except Exception:
        return None


def _line(cap: dict | None) -> float:
    """The red line: the run's own cap (cap_settings), else TAIL_X."""
    return float(cap["n"]) if cap else TAIL_X


def _x(n: float) -> str:
    """A red line as the words print it: 15x, 10x, 12.5x."""
    return f"{n:g}\u00d7"


def _level_of(cap: dict | None, m: str) -> str:
    """The level member `m`'s figure is a multiple of: its cap's level on a
    capped run, the mean of the last three weeks without one (tail_ratios:
    flubnf.tailcap.recent_level)."""
    if not cap:
        return "mean"
    from flubnf.tailcap import LEVEL_PRODUCTION
    return (cap.get("levels") or {}).get(m, LEVEL_PRODUCTION)


def tail_ratios(panel: dict, cap: dict | None = None) -> dict:
    """Each member's horizon-3 97.5% quantile over the location's level,
    as {model: (ratio, over, filed)}: `ratio` the model's own, before the
    output stage's upper-tail cap (ui/pipeline.py hands the grid those;
    Ely, 2026-10-28, "I would still like to see the growth itself"),
    `over` that above the red line (_above), `filed` the submitted file's
    ratio where it differs, else None. Without a cap the level is the
    upper-tail cap's registered one (flubnf.tailcap.recent_level: the mean
    of the last three reported weeks) and the line TAIL_X; with the run's
    cap (`cap`, cap_settings) the level is the one that member's cap
    multiplies (tailcap.cap_level: the mean, the last week or the larger)
    and the line the cap's n, so red is where the cap acts (rounding to
    whole admissions, or a median already above the line, can leave the
    file as it was; `filed` says where it changed). A member whose level is
    0 or unknown has no figure."""
    from flubnf.tailcap import cap_level, recent_level
    line = _line(cap)
    own = panel.get("before") or panel.get("models") or {}
    filed = panel.get("submitted") or {}
    out = {}
    for m in MODELS:
        f = own.get(m)
        if not f:
            continue
        vals = [v for _, v in used(panel, m)]      # as the cap's level
        r = cap_level(vals, _level_of(cap, m)) if cap else recent_level(vals)
        if not r > 0:
            continue
        q = float(f["q"][3][4])
        s = filed.get(m)
        qs = float(s["q"][3][4]) if s else q
        out[m] = (q / r, _above(q / r, line), qs / r if qs != q else None)
    return out


def _above(x: float, line: float = TAIL_X) -> bool:
    """Whether a tail ratio is above the red line (TAIL_X, or a capped
    run's n), within the figure's last decimal (_tail_times prints two at
    most): a ratio on the line is not above it, float noise included (245
    over the level of 16, 16, 17 is 15.000000000000002), nor one that
    still reads 15.00 (15.003)."""
    return round(x, 2) > line


def _times(x: float) -> str:
    """A ratio as the figure prints it: 8.3x below ten, 15x from ten up
    (9.97 too: never "10.0x")."""
    return f"{x:.1f}\u00d7" if round(x, 1) < 10 else f"{x:.0f}\u00d7"


def _tail_times(x: float, over: bool, line: float = TAIL_X) -> str:
    """A model's own tail figure (_times), never reading against the red
    line (TAIL_X, or a capped run's n): `over` is decided on the ratio to
    two decimals (_above), so where the whole number would read as the
    line itself or on its wrong side (15.18 and 14.58 both "15x", one red)
    the figure gets one decimal (15.2x, 14.6x), a second only while a red
    one still reads 15.0 (15.04x), never more. Every other figure prints
    as _times does."""
    s = _times(x)
    v = float(s[:-1])
    if v != line and (v > line) == over:
        return s
    for d in (1, 2):
        s = f"{x:.{d}f}\u00d7"
        if not over or float(s[:-1]) > line:
            break
    return s


def flag_key(when: str = "the last target week") -> str:
    """The flag words, explained once per page. `when`: the last target
    week ("Oct 31"). The tail figures have their own line (tail_key)."""
    return ("falls: a 4-week-ahead median below the latest count · "
            f"disagree: by {when} one model's median is outside the "
            "other's 95% interval")


def tail_key(when: str = "the last target week",
             capped: bool = False, cap: dict | None = None,
             models=MODELS, grid: dict | None = None) -> str:
    """The one legend line for the figures beside each location's name
    (_tail), in plain words under the legend: what "h3 97.5%" and each
    model's figure are, what it is a multiple of, when one turns red, and
    (`capped`: the cap changed some location's file) what the arrow is.
    `when`: the last target week ("Dec 19"). `cap`: the run's own cap
    (cap_settings): the figures are over the level it multiplies, each
    drawn member's (`models`) named (as on `grid`) where they differ, red
    above its n; None: over the last three weeks' average, red above
    TAIL_X."""
    arrow = (' <b class="g-tail-f">\u2192</b> marks the same figure in '
             "this run's file, after the cap." if capped else "")
    head = ('<p class="g-tailkey"><b>h3 97.5%</b> is the top of each '
            "model's 95% range for the last forecast week (h3, ending "
            f"{_html.escape(when)})")
    red = '<span class="g-tail-over">red</span> above '
    if not cap:
        before = ", before the cap" if capped else ""
        return (f"{head}, as a multiple of {LEVEL_WORDS['mean']}{before}; "
                f"{red}{_x(TAIL_X)}.{arrow}</p>")
    lv = ([(m, _level_of(cap, m)) for m in reversed(MODELS) if m in models]
          or [(m, _level_of(cap, m)) for m in reversed(MODELS)])
    if len({v for _m, v in lv}) == 1:
        of = f"{LEVEL_WORDS[lv[0][1]]}, the level the run's cap multiplies"
    else:
        of = ("the level the run's cap multiplies ("
              + "; ".join(f"{_html.escape(short(grid, m))}: "
                          f"{LEVEL_WORDS[v]}" for m, v in lv) + ")")
    return (f"{head}, before the cap, as a multiple of {of}; "
            f"{red}{_x(_line(cap))}, the run's cap.{arrow}</p>")


#: the flag key without a date (kept for callers that have no grid)
FLAG_KEY = flag_key()

# ------------------------------------------------------------- drawing
W, H = 300, 200
#: a 95% band may stretch the scale to this many times the rest of the
#: panel (counts, last season, medians); beyond, it runs off the top
CLIP_X = 1.6
ML, MR, MT, MB = 36, 8, 8, 18
#: the national panel under the map: wide and short, its axis text the
#: grid panels' size where both render at their usual widths
FEATURE_W, FEATURE_H, FEATURE_FS = 900, 280, 13


def _num(v: float) -> str:
    if v < 100 and v != int(v):
        return f"{v:.1f}"                     # a half-way tick of 15: 7.5
    if v >= 10_000:
        return f"{v / 1000:.0f}k"
    if v >= 1000:
        return f"{v / 1000:.1f}k".replace(".0k", "k")
    return f"{v:.0f}"


def _nice(v: float) -> float:
    """A round axis top at or above v."""
    if v <= 5:
        return 5.0
    import math
    e = 10 ** math.floor(math.log10(v))
    for m in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if m * e >= v:
            return m * e
    return 10 * e


def model_color(m: str, colors: dict) -> str:
    """A member's colour as the page token (--model-pf, --model-analogue:
    report_v2's stylesheet sets them per theme) with the player's literal
    as the fallback."""
    return f"var(--model-{m}, {colors.get(m, '#888888')})"


def _fmt(v: float) -> str:
    return f"{v:,.0f}"


def panel_label(panel: dict, cap: dict | None = None) -> str:
    """A panel's spoken summary: the name, the latest count, each model's
    median and 95% interval for the last target week, its tail figure
    (tail_ratios; `cap`: the run's own cap, cap_settings), and the
    flags."""
    name = str(panel.get("name") or panel.get("key") or "")
    o = panel.get("observed") or []
    fans = panel.get("models") or {}
    bits = [name]
    if o:
        bits.append(f"latest {_fmt(o[-1][1])} admissions in the week "
                    f"ending {_md(o[-1][0])}{_left_words(panel)}")
    else:
        bits.append("no data")
    when = _last_target(panel)
    for m in reversed(MODELS):
        f = fans.get(m)
        if f:
            r = f["q"][3]
            bits.append(f"{short(panel, m)} median for {when} {_fmt(r[2])}, "
                        f"95% interval {_fmt(r[0])} to {_fmt(r[4])}")
    if o and not fans:
        bits.append("no forecast")
    of = "the cap's level" if cap else "the recent level"
    for m, (x, over, filed) in sorted(tail_ratios(panel, cap).items(),
                                      key=lambda kv: kv[0] != "pf"):
        bits.append(f"{short(panel, m)} 4-week-ahead 97.5% quantile "
                    f"{x:.1f} times {of}"
                    + (f", above {_line(cap):g}" if over else "")
                    + (f", {filed:.1f} in this run's file"
                       if filed is not None else ""))
    fl = flags(panel)
    if fl:
        bits.append("flagged: " + "; ".join(why for _w, why in fl))
    return ". ".join(bits)


def _scale(panel: dict, whole: bool = False):
    """(top, first date, last date, clipped) for one panel: the counts,
    last season and the medians in full; the 95% bands up to CLIP_X times
    that, clipped beyond (a Groundhog band can reach ten times its median
    and would flatten the rest). `whole`: the 95% bands in full too, the
    live charts' first view (Ely, 2026-10-28: they zoom; paper cannot).
    None without any date."""
    o = panel.get("observed") or []
    ls = panel.get("last_season") or []
    fans = panel.get("models") or {}
    times = next((f["times"] for f in fans.values()), None)
    xs = [d for d, _ in o] + [d for d, _ in ls] + list(times or [])
    if not xs:
        return None
    d0 = min(date.fromisoformat(x) for x in xs)
    d1 = max(date.fromisoformat(x) for x in xs)
    core = [v for _, v in o] + [v for _, v in ls]
    wide = []
    for f in fans.values():
        for r in f["q"]:
            core.append(r[2])
            wide.append(r[4])
    top = max(core + [1.0])
    if wide and max(wide) > top:
        top = max(wide) if whole else min(max(wide), top * CLIP_X)
    top = _nice(top * 1.05)
    return top, d0, d1, bool(wide) and max(wide) > top


def panel_svg(panel: dict, idx: int, colors: dict, w: int = W, h: int = H,
              fs: float = 9, cap: dict | None = None) -> tuple:
    """One location's panel as inline SVG, and whether a 95% band runs
    off its scale. `w`, `h`: the viewBox (the national panel under the map
    is wide and short); `fs`: the axis text size in viewBox units, the
    margins scaled with it; `cap`: the run's own cap (its spoken summary,
    panel_label)."""
    k = fs / 9.0
    ml, mr, mt, mb = ML * k, MR * k, MT * k, MB * k
    o = panel.get("observed") or []
    ls = panel.get("last_season") or []
    fans = panel.get("models") or {}
    sc = _scale(panel)
    if sc is None:
        return (f'<svg class="g-svg" viewBox="0 0 {w} {h}" role="img" '
                'aria-label="no data"><text x="{:.0f}" y="{:.0f}" '
                'text-anchor="middle" class="g-ax" font-size="{}">no data'
                '</text></svg>'.format(w / 2, h / 2, fs), False)
    top, d0, d1, clipped = sc
    span = max((d1 - d0).days, 1)

    def X(iso):
        return ml + (w - ml - mr) * (date.fromisoformat(iso) - d0).days / span

    def Y(v):
        return mt + (h - mt - mb) * (1 - min(max(v, 0.0), top * 1.2) / top)

    cid = f"gclip{idx}"
    parts = [f'<svg class="g-svg" viewBox="0 0 {w} {h}" role="img" '
             f'aria-label="{_html.escape(panel_label(panel, cap))}">',
             f'<defs><clipPath id="{cid}"><rect x="{ml:.1f}" y="{mt:.1f}" '
             f'width="{w - ml - mr:.1f}" height="{h - mt - mb + 3 * k:.1f}"/>'
             '</clipPath>'
             '</defs>']
    # axes: 0, half and the top
    for v in (0, top / 2, top):
        y = Y(v)
        parts.append(f'<line class="g-grid" x1="{ml:.1f}" x2="{w - mr:.1f}" '
                     f'y1="{y:.1f}" y2="{y:.1f}"/>'
                     f'<text class="g-ax" font-size="{fs}" '
                     f'x="{ml - 4 * k:.1f}" y="{y + fs / 3:.1f}" '
                     f'text-anchor="end">{_num(v)}</text>')
    if o:
        xa = X(o[-1][0])
        parts.append(f'<line class="g-asof" x1="{xa:.1f}" x2="{xa:.1f}" '
                     f'y1="{mt:.1f}" y2="{h - mb:.1f}"/>')
    ticks = [d0.isoformat()] + ([o[-1][0]] if o else []) + [d1.isoformat()]
    seen = set()
    for i, t in enumerate(ticks):
        if t in seen:
            continue
        seen.add(t)
        anchor = "start" if i == 0 else ("end" if t == d1.isoformat()
                                         else "middle")
        parts.append(f'<text class="g-ax" font-size="{fs}" x="{X(t):.1f}" '
                     f'y="{h - 5 * k:.1f}" '
                     f'text-anchor="{anchor}">{_md(t)}</text>')
    body = [f'<g clip-path="url(#{cid})">']
    if ls:
        pts = " ".join(f"{X(d):.1f},{Y(v):.1f}" for d, v in ls)
        body.append(f'<polyline class="g-last" data-s="last" '
                    f'points="{pts}"/>')
    # one band per model, the 95% interval, filled in the member's colour:
    # both bands first, then both medians, so no band tints the other
    # model's median line
    for m in MODELS:
        f = fans.get(m)
        if not f:
            continue
        c = colors.get(m, "#888888")
        ts, q = f["times"], f["q"]
        up = " ".join(f"{X(t):.1f},{Y(r[4]):.1f}" for t, r in zip(ts, q))
        dn = " ".join(f"{X(t):.1f},{Y(r[0]):.1f}"
                      for t, r in reversed(list(zip(ts, q))))
        body.append(f'<polygon class="g-band" data-s="{m}" '
                    f'points="{up} {dn}" style="fill:{c}"/>')
    for m in MODELS:
        f = fans.get(m)
        if not f:
            continue
        c = model_color(m, colors)
        ts, q = f["times"], f["q"]
        med = [(t, r[2]) for t, r in zip(ts, q)]
        if mine := used(panel, m):
            med = [(mine[-1][0], mine[-1][1])] + med
        pts = " ".join(f"{X(t):.1f},{Y(v):.1f}" for t, v in med)
        body.append(f'<polyline class="g-med" data-s="{m}" points="{pts}" '
                    f'fill="none" style="stroke:{c}" '
                    f'stroke-width="{1.8 * k:.1f}"/>')
    if o:
        pts = " ".join(f"{X(d):.1f},{Y(v):.1f}" for d, v in o)
        body.append(f'<polyline class="g-obs" data-s="obs" points="{pts}"/>')
        body += [f'<circle class="g-dot" data-s="obs" cx="{X(d):.1f}" '
                 f'cy="{Y(v):.1f}" r="{2 * k:.1f}"/>' for d, v in o]
    body.append("</g>")
    parts += body
    parts.append("</svg>")
    return "".join(parts), clipped


def _legend(colors: dict, label: str, models=MODELS,
            grid: dict | None = None) -> str:
    """The panels' key: each model `models` drew (a Groundhog-only run
    lists no Oracle SIHRS) under its name on `grid`, observed and last
    season."""
    def key(s, inner, title=""):
        t = f' title="{_html.escape(title)}"' if title else ""
        return (f'<span class="g-key" data-s="{s}" role="button" '
                f'tabindex="0" aria-pressed="true"{t}>{inner}</span>')
    sw = "".join(
        key(m, f'<i class="g-k-{m}" style="background:'
               f'{model_color(m, colors)}"></i>{short(grid, m)}')
        for m in reversed(MODELS) if m in models)
    return (sw + key("obs", '<i class="g-k-obs"></i>observed')
            + key("last", '<i class="g-k-last"></i>last season',
                  f"{label}, same weeks"))


def _left_by(p: dict) -> list:
    """The models that left the latest week out of their fit."""
    o = p.get("observed") or []
    return [m for m, ws in (p.get("left_out") or {}).items()
            if o and o[-1][0] in ws]


def _left_words(p: dict) -> str:
    """", left out" after a latest count no model drawn used; the name of
    the one that left it out too when the other used it; "" when all did."""
    by = _left_by(p)
    if not by:
        return ""
    return ", left out" + (
        "" if len(by) == len(p.get("models") or {})
        else " by " + " and ".join(short(p, m) for m in by))


def _latest(p: dict) -> str:
    """The latest week's count, in full: 'latest 2,515'; where a model left
    that week out of its fit, 'latest 5, left out' (_left_words)."""
    o = p.get("observed") or []
    if not o:
        return ""
    v = o[-1][1]
    by = _left_by(p)
    title = "latest week" + ("" if not by else ", left out of the fit by "
                             + " and ".join(short(p, m) for m in by))
    return (f'<span class="g-cur" title="{title}">latest {v:,.0f}'
            f'{_left_words(p)}'
            '</span>')


def tail_words(m: str, x: float, over: bool, filed,
               cap: dict | None = None, panel: dict | None = None) -> str:
    """One model's figure spelled out (M-E12's form): "97.5% at h3 = 24x
    the last three weeks' average (name), above 15x, this run's file
    11x", the
    model's own figure as the token beside the name prints it
    (_tail_times: 15.2x above 15x, 14.6x below). `cap`: the run's own cap
    (cap_settings): the figure is over the level that member's cap
    multiplies and the line is its n ("... 12x the last week's count
    (name), above 10x"). `panel`: whose names to use (short)."""
    line = _line(cap)
    return (f"97.5% at h3 = {_tail_times(x, over, line)} "
            f"{_LEVEL_SHORT[_level_of(cap, m)]} ({short(panel, m)})"
            + (f", above {_x(line)}" if over else "")
            + (f", this run's file {_times(filed)}" if filed is not None
               else ""))


def _tail(p: dict, colors: dict, cap: dict | None = None) -> str:
    """Beside the name: each model's horizon-3 97.5% quantile over its
    level (tail_ratios; `cap`: the run's own cap, cap_settings), after its
    colour's dot, red above the line (TAIL_X, or the cap's n; _tail_times:
    the figure never reads against it), then the submitted file's where
    the cap moved it. Each figure carries its words for assistive tech
    (tail_words; the marks are hidden from it) and the hover says them
    all. A legend switch hides its model's figure. "" without a level."""
    rs = tail_ratios(p, cap)
    line = _line(cap)
    if not rs:
        return ""
    vals, why = [], []
    for m in reversed(MODELS):
        if m not in rs:
            continue
        x, over, filed = rs[m]
        words = tail_words(m, x, over, filed, cap, p)
        then = (f'<span class="g-tail-f" aria-hidden="true">'
                f'\u2192{_times(filed)}</span>'
                if filed is not None else "")
        vals.append(f'<span class="g-tail-v" data-s="{m}">'
                    f'<span class="uk-sr">{_html.escape(words)}</span>'
                    f'<i aria-hidden="true" style="'
                    f'background:{model_color(m, colors)}"></i>'
                    f'<span class="{"g-tail-over" if over else "g-tail-own"}"'
                    f' aria-hidden="true">{_tail_times(x, over, line)}</span>'
                    f'{then}</span>')
        why.append(words)
    return (f'<span class="g-tail" title="{_html.escape("; ".join(why))}">'
            '<span class="g-tail-l" aria-hidden="true">h3 97.5%</span>'
            f'{"".join(vals)}</span>')


def cap_switch(no_file=(), why: str = "", grid: dict | None = None) -> str:
    """The report-wide switch (the kit's segmented switch): every chart
    shows this run's file (as it opens) or each model's own forecast
    before the upper-tail cap (Ely, 2026-10-28: to review how much the
    output stage moves the width). report_v2's handler moves every
    location's charts and detail parts. The file is the one this run
    wrote, never called the one sent: the report cannot know what the
    hub took (app/core/submitted records that, on Output). `no_file`: the
    drawn models this run wrote no file for (attach_submitted), named
    beside the switch, since their charts are never a file's; `why`: the
    run's own words for it (submission_withheld), on the hover; `grid`:
    whose names to use (short)."""
    none = ""
    if no_file:
        names = " or ".join(short(grid, m) for m in no_file)
        none = (f' <span class="rp-lbl" title="{_html.escape(why)}">'
                f'no {names} file</span>')
    return ('<span class="uk-seg" id="capswitch" role="group" '
            'aria-label="Charts: this run&#x27;s file, or each model&#x27;s '
            'own forecast before the cap">'
            '<button type="button" data-ba-all="s" aria-pressed="true" '
            'title="the file this run wrote, after the cap">'
            'This run&#x27;s file</button>'
            '<button type="button" data-ba-all="b" aria-pressed="false" '
            'title="each model&#x27;s own forecast, before the upper-tail '
            f'cap">Before cap</button></span>{none}')


def cap_moves(panel: dict) -> list:
    """Each model the cap moved on this panel, in the figures' order, as
    (model, its own h3 97.5%, the submitted file's): [] where the file
    is the model's own."""
    s = panel.get("submitted") or {}
    own = panel.get("before") or panel.get("models") or {}
    return [(m, float(own[m]["q"][3][4]), float(s[m]["q"][3][4]))
            for m in reversed(MODELS) if m in s and m in own]


def cap_parts(panel: dict, uid: str, cap: dict | None = None) -> tuple:
    """A changed location's "cap applied" link and its line, ("", "") for
    a location the cap did not change. The link shows the location before
    the cap (report_v2's handler: every link for one location moves
    together, whatever the report-wide switch says); the line gives each
    moved model's h3 97.5% before and after, in admissions and as a
    multiple of its level (tail_ratios: the last three weeks' average, or
    with `cap`, the run's own cap from cap_settings, the level that
    member's cap multiplies), the multiples printed as the figures beside
    the name print them (_tail: a 15.18 reads 15.2x in both). `uid`:
    unique per place (the panel, the feature, a detail section)."""
    moves = cap_moves(panel)
    if not moves:
        return "", ""
    key = _html.escape(str(panel.get("data_key", panel.get("key", ""))))
    lid = "gcap-" + _html.escape(str(uid))
    rs = tail_ratios(panel, cap)
    bits = []
    for m, b, a in moves:
        name = short(panel, m)
        if b == a:
            bits.append(f"{name} {_fmt(b)}, unchanged")
            continue
        x = ""
        if m in rs:                                 # no level, no multiples
            own, over, filed = rs[m]
            x = (f" ({_tail_times(own, over, _line(cap))} \u2192 "
                 f"{_times(filed)})")
        bits.append(f"{name} {_fmt(b)} \u2192 {_fmt(a)}{x}")
    where = _html.escape(str(panel.get("name") or panel.get("key") or ""))
    link = (f'<button type="button" class="g-capbtn" data-cap-key="{key}" '
            f'aria-expanded="false" aria-controls="{lid}">cap applied'
            + (f'<span class="uk-sr"> to {where}</span>' if where else "")
            + "</button>")
    line = (f'<p class="g-capline" id="{lid}" data-cap-line="{key}" hidden>'
            "Shown before the cap. h3 97.5%, before \u2192 this run's "
            "file: "
            + _html.escape("; ".join(bits)) + ".</p>")
    return link, line


def _figure(p: dict, title: str, fl: str, idx: int, colors: dict,
            cls: str = "gpanel", anchor: bool = True,
            cap: dict | None = None, **size) -> str:
    """One panel: the name and latest count, the tail figures, a "cap
    applied" link where the file differs from the model's own, then the
    flags at the right and the link's line (closed), then the chart (the
    drawing as it opens, the submitted fans). `cap`: the run's own cap
    (cap_settings), which the figures are read against. `anchor` is kept
    for callers."""
    svg, _clipped = panel_svg(shown(p), idx, colors, cap=cap, **size)
    key = _html.escape(str(p.get("key", "")))
    flags_html = f'<span class="g-flags">{fl}</span>' if fl else ""
    data_key = str(p.get("data_key", p.get("key", "")))
    link, line = cap_parts(dict(p, data_key=data_key), p.get("key", ""),
                           cap)
    return (f'<figure class="{cls}" id="g-{key}" '
            f'data-key="{_html.escape(data_key)}">'
            f'<figcaption><b>{title}</b>{_latest(p)}{_tail(p, colors, cap)}'
            f'{link}{flags_html}{line}'
            f'</figcaption>{svg}</figure>')


def _flag_spans(p: dict) -> str:
    fl = "".join(
        f'<span class="g-flag g-flag--{"warn" if w == "falls" else "bad"}" '
        f'title="{_html.escape(why)}">{w}</span>'
        for w, why in flags(p))
    fl += "".join(f'<span class="g-flag g-flag--warn" '
                  f'title="{_html.escape(why)}">{_html.escape(w)}</span>'
                  for w, why in p.get("marks") or ())
    if not p.get("models"):
        # nothing reported: "no data"; data but no fan: "no forecast"
        word = "no forecast" if p.get("observed") else "no data"
        fl += f'<span class="g-flag g-none">{word}</span>'
    return fl


def reference_date(asof: str) -> str:
    """The hub's reference date for an as-of: the Saturday a week later
    (submit.hub_reference_date), "" when the as-of does not parse."""
    try:
        return (date.fromisoformat(str(asof)[:10])
                + timedelta(days=7)).isoformat()
    except ValueError:
        return ""


def _when(grid: dict | None) -> str:
    """The grid's last target week as "Dec 19"."""
    times = (grid or {}).get("times") or []
    try:
        return _md(times[-1]) if times else "the last target week"
    except (TypeError, ValueError):
        return "the last target week"


def _drawn(panels) -> tuple:
    """The models with a fan in any of these panels, in MODELS order."""
    return tuple(m for m in MODELS
                 if any((p.get("models") or {}).get(m) for p in panels))


def us_feature_html(grid: dict | None, colors: dict,
                    cap: dict | None = None) -> str:
    """The national panel at a larger size, for the space under the map
    ("" when the run has no US panel). `cap`: the run's own cap
    (cap_settings), which its figures are read against."""
    us = next((p for p in (grid or {}).get("panels") or []
               if p.get("key") == "US"), None)
    if not us:
        return ""
    head = ('<div class="g-head">'
            + _legend(colors, (grid or {}).get("last_season_label", ""),
                      _drawn([us]), grid)
            + "</div>")
    return ('<aside class="rp-usfeature" id="us-feature" '
            'aria-label="United States forecast">'
            + _figure(dict(us, key="US-feature", data_key="US"),
                      "United States",
                      _flag_spans(shown(us)), 999, colors,
                      cls="gpanel g-feature", anchor=False, cap=cap,
                      w=FEATURE_W, h=FEATURE_H, fs=FEATURE_FS)
            + head + "</aside>")


def grid_html(grid: dict | None, colors: dict, details=(),
              cap: dict | None = None) -> str:
    """The "All locations" section ("" without a grid). `details`: report
    keys that have a detail section (their panel title opens it). `cap`:
    the run's own cap (cap_settings): the tail figures and their legend
    line are read against it; None: against TAIL_X."""
    if not grid or not grid.get("panels"):
        return ""
    panels = grid["panels"]
    label = grid.get("last_season_label", "")
    when = _when(grid)
    pages = [panels[i:i + PER_PAGE] for i in range(0, len(panels), PER_PAGE)]
    drawn = _drawn(panels)
    # the tail figures' legend line, once, on the first page
    key_line = (tail_key(when, any_capped(grid), cap, drawn, grid)
                if any(tail_ratios(shown(p), cap) for p in panels) else "")
    keyed = " \u00b7 ".join(x for x in (flag_key(when), marks_key(grid)) if x)
    out = ['<section class="card rp-grid" id="all-locations" '
           'aria-labelledby="h-grid">',
           '<div class="uk-heading"><h2 id="h-grid">All locations</h2></div>']
    for k, page in enumerate(pages, 1):
        out.append('<div class="gpage">'
                   f'<div class="g-head" title="{_html.escape(keyed)}">'
                   f'{_legend(colors, label, drawn, grid)}'
                   f'{key_line if k == 1 else ""}'
                   f'{left_out_html(grid.get("left_out")) if k == 1 else ""}'
                   '</div>'
                   '<div class="g-cells">')
        for i, p in enumerate(page):
            key = str(p.get("key", ""))
            name = _html.escape(p.get("name", key))
            title = (f'<a href="#st-{key}" onclick="if(window.showState)'
                     f'{{showState(\'st-{key}\');return false;}}">{name}</a>'
                     if key in details else name)
            fl = _flag_spans(shown(p))
            out.append(_figure(p, title, fl, (k - 1) * PER_PAGE + i,
                               colors, cap=cap))
        out.append("</div></div>")
    out.append("</section>")
    return "".join(out)


def grid_css() -> str:
    """The section's style (report_v2.page_style appends it; braces are
    literal here, not format fields)."""
    return """
 .gpage{margin-bottom:1rem}
 .g-head{display:flex;flex-wrap:wrap;gap:.3rem 1rem;align-items:center;
   font-size:var(--fs-label);color:var(--mut);margin:0 0 .4rem}
 .g-key{display:inline-flex;align-items:center;gap:.3rem}
 /* the legend keys switch a series on or off in every panel */
 .g-key[data-s]{cursor:pointer;border-radius:4px;padding:0 .15rem;
   user-select:none}
 .g-key[data-s]:hover{color:var(--ink)}
 .g-key[data-s]:focus-visible{outline:2px solid var(--gold);outline-offset:1px}
 .g-key[aria-pressed="false"]{opacity:.45;text-decoration:line-through}
 html.g-off-pf .g-svg [data-s="pf"],html.g-off-analogue .g-svg [data-s="analogue"],
 html.g-off-obs .g-svg [data-s="obs"],html.g-off-last .g-svg [data-s="last"]{
   display:none}
 /* on screen a live chart stands in for the drawing (paper keeps it) */
 .g-plot{width:100%;aspect-ratio:300/200}
 .g-feature .g-plot{aspect-ratio:900/280}
 @media screen{.g-live > .g-svg{display:none}}
 .g-key i{display:inline-block;width:14px;height:8px;border-radius:2px;
   -webkit-print-color-adjust:exact;print-color-adjust:exact}
 .g-key i.g-k-obs{background:var(--ink);height:3px}
 .g-key i.g-k-last{height:0;border-top:2px dashed var(--mut);
   background:none;opacity:.8}
 .g-cells{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));
   gap:.5rem}
 @media(max-width:820px){.g-cells{grid-template-columns:repeat(2,minmax(0,1fr))}}
 @media(max-width:520px){.g-cells{grid-template-columns:minmax(0,1fr)}}
 .gpanel{margin:0;border:1px solid var(--line);border-radius:8px;
   padding:.3rem .4rem .1rem;break-inside:avoid;scroll-margin-top:4.2rem}
 .gpanel figcaption{display:flex;flex-wrap:wrap;align-items:baseline;
   gap:.1rem .45rem;font-size:var(--fs-label);line-height:1.3}
 .gpanel figcaption a{color:inherit}
 .gpanel:target{outline:2px solid var(--gold);outline-offset:2px}
 .g-cur{color:var(--mut);font-size:var(--fs-label)}
 /* horizon 3's 97.5% over the recent level, each model's dot, red over */
 .g-tail{display:inline-flex;align-items:baseline;gap:.35rem;
   color:var(--mut);font-size:var(--fs-label);cursor:help}
 .g-tail-v{display:inline-flex;align-items:baseline;gap:.2rem;
   font-variant-numeric:tabular-nums}
 .g-tail-v i{display:inline-block;width:7px;height:7px;border-radius:50%;
   align-self:center;-webkit-print-color-adjust:exact;print-color-adjust:exact}
 .g-tail-over{color:var(--bad);font-weight:700}
 .g-tail-f{color:var(--mut)}
 /* the legend line for those figures, on a line of its own */
 .g-tailkey{flex-basis:100%;margin:.15rem 0 0;color:var(--mut);
   font-size:var(--fs-label);line-height:1.4}
 .g-tailkey b{color:var(--ink);font-weight:650}
 /* a location the cap changed: a text link that shows it before the
    cap, and its line of figures under the name (closed until then) */
 .g-capbtn{background:none;border:0;padding:0;margin:0;font:inherit;
   font-size:var(--fs-micro);font-weight:650;color:var(--gold);
   text-decoration:underline;text-underline-offset:2px;cursor:pointer;
   white-space:nowrap}
 .g-capbtn:hover{color:var(--ink)}
 .g-capline{flex-basis:100%;margin:.1rem 0 .15rem;color:var(--mut);
   font-size:var(--fs-micro);line-height:1.35;
   font-variant-numeric:tabular-nums}
 html.g-off-pf .g-tail [data-s="pf"],
 html.g-off-analogue .g-tail [data-s="analogue"]{display:none}
 /* a panel's flag: its word in its state's color with no box, as the
    console's marks; the title says why */
 .g-flag{font-size:var(--fs-micro);font-weight:650;color:var(--bad);
   cursor:help}
 .g-flag--warn{color:var(--warn)}
 .g-flag--bad{color:var(--bad)}
 .g-flag.g-none{color:var(--mut)}
 .g-flags{margin-left:auto;display:inline-flex;flex-wrap:wrap;gap:.25rem}
 .g-svg{display:block;width:100%;height:auto}
 /* the members' 95% bands, each filled in its own colour (--rp-band-a:
    stronger on dark cards) */
 .g-band{stroke:none;fill-opacity:var(--rp-band-a,.22)}
 /* the national panel, larger, under the map */
 .rp-usfeature{margin:1rem auto 0;padding-top:.8rem;
   border-top:1px solid var(--line);max-width:1100px}
 .rp-usfeature .g-feature{border:0;padding:0}
 .rp-usfeature .g-feature figcaption{font-size:var(--fs-sub);
   margin-bottom:.3rem}
 .rp-usfeature .g-head{margin-top:.4rem}
 .g-grid{stroke:var(--line);stroke-width:1}
 .g-ax{fill:var(--mut)}
 .g-asof{stroke:var(--mut);stroke-width:1;stroke-dasharray:3 3}
 .g-last{fill:none;stroke:var(--mut);stroke-width:1.5;opacity:.8;
   stroke-dasharray:4 3}
 .g-obs{fill:none;stroke:var(--ink);stroke-width:1.4}
 .g-dot{fill:var(--ink)}
 @media print{
  @page{size:letter portrait;margin:9mm}
  .g-plot{display:none!important}
  .g-key[aria-pressed="false"]{display:none}
  .rp-mapcard{break-inside:avoid}
  .rp-usfeature{margin-top:3mm;padding-top:2mm;max-width:none}
  .rp-usfeature .g-svg{max-height:50mm}
  .rp-grid{break-before:page;border:0;padding:0;margin:0}
  .rp-grid > .uk-heading{display:none}
  .gpage{break-after:page;margin:0}
  .gpage:last-child{break-after:auto}
  .g-head{font-size:6.6pt;margin-bottom:1.5mm;gap:.5mm 2.2mm}
  .g-head .g-key{white-space:nowrap}
  .g-cells{grid-template-columns:repeat(3,minmax(0,1fr));gap:2mm}
  .gpanel{padding:1mm 1.5mm 0;border-radius:2mm}
  .gpanel figcaption{font-size:8pt}
  .g-cur,.g-flag,.g-tail{font-size:7pt}
  .g-tailkey{font-size:6.6pt}
  /* paper keeps the submitted drawing: no link, no before line */
  .g-capbtn,.g-capline{display:none!important}
  .g-svg{width:100%;height:auto}
  .g-flag{cursor:auto}
 }
"""


# ------------------------------------------------------------- live charts
def grid_payload(grid: dict | None) -> dict:
    """What the live charts draw, by panel key: the observed weeks, last
    season, each member's times and five levels, and the first view's
    scale (top, first and last date): the drawing's, with the 95% bands in
    full."""
    out = {}
    for p in (grid or {}).get("panels") or []:
        sc = _scale(shown(p), whole=True)
        if sc is None:
            continue
        top, d0, d1, _c = sc
        d = out[str(p.get("key", ""))] = {
            "o": p.get("observed") or [],
            "ls": p.get("last_season") or [],
            "m": {m: {"t": f["times"], "q": f["q"]}
                  for m, f in (p.get("models") or {}).items()},
            "top": top, "d0": d0.isoformat(), "d1": d1.isoformat()}
        if p.get("submitted"):
            # the submitted fans ("s", as it opens) and the model's own
            # view's top ("topb", the Before cap side of the switch)
            d["s"] = {m: {"t": f["times"], "q": f["q"]}
                      for m, f in p["submitted"].items()}
            d["topb"] = _scale(p, whole=True)[0]
    return out


def grid_js(grid: dict | None, colors: dict) -> str:
    """The panels as live charts on screen (the drawings stay for paper
    and for a page without plotly.js): the whole 95% band in the first
    view, hover for the values, drag to zoom, double-click to go back. The legend keys switch a series
    on or off in every panel, the drawings too, and the choice is kept."""
    data = grid_payload(grid)
    if not data:
        return ""
    import json as _json
    payload = _json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    hexes = _json.dumps({m: colors.get(m, "#888888") for m in MODELS})
    names = _json.dumps({m: short(grid, m) for m in MODELS})
    return ('<script type="application/json" id="grid-data">' + payload
            + "</script><script>(function(){\n"
            "var HEX=" + hexes + ",NAME=" + names + ";\n" + _GRID_JS
            + "\n})();</script>")


_GRID_JS = r"""
var el = document.getElementById('grid-data');
if (!el) return;
var D = JSON.parse(el.textContent);
var ON = {pf: true, analogue: true, obs: true, last: true};
try {
  var saved = JSON.parse(localStorage.getItem('rpGridOn') || 'null');
  if (saved) for (var s in ON) if (s in saved) ON[s] = !!saved[s];
} catch (e) {}
var de = document.documentElement;
function marks() {
  for (var s in ON) {
    if (ON[s]) de.classList.remove('g-off-' + s);
    else de.classList.add('g-off-' + s);
  }
  var ks = document.querySelectorAll('.g-key[data-s]');
  for (var i = 0; i < ks.length; i++)
    ks[i].setAttribute('aria-pressed', String(!!ON[ks[i].getAttribute('data-s')]));
}
marks();
if (!window.Plotly) return;
function css(n, fb) {
  var v = getComputedStyle(de).getPropertyValue(n).trim();
  return v || fb;
}
function rgba(hex, a) {
  var h = hex.replace('#', '');
  return 'rgba(' + parseInt(h.slice(0, 2), 16) + ',' + parseInt(h.slice(2, 4), 16)
    + ',' + parseInt(h.slice(4, 6), 16) + ',' + a + ')';
}
function day(iso, n) {
  var t = new Date(iso + 'T00:00:00Z');
  t.setUTCDate(t.getUTCDate() + n);
  return t.toISOString().slice(0, 10);
}
var MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep',
  'Oct', 'Nov', 'Dec'];
function md(iso) { return MON[+iso.slice(5, 7) - 1] + ' ' + (+iso.slice(8, 10)); }
// the drawing's ticks: the first week, the latest observed, the last target
function ticks(p) {
  var t = [p.d0];
  if (p.o.length && t.indexOf(p.o[p.o.length - 1][0]) < 0) t.push(p.o[p.o.length - 1][0]);
  if (t.indexOf(p.d1) < 0) t.push(p.d1);
  return t;
}
function col(p, i) { return p.map(function (r) { return r[i]; }); }
var BA = {};
function fan(p, m) {
  return (BA[p.k] !== 'b' && p.s && p.s[m]) || p.m[m];
}
function traces(p) {
  var ink = css('--ink', '#000F7E'), mut = css('--mut', '#5B5F7A');
  var a = parseFloat(css('--rp-band-a', '.22')) || 0.22, t = [];
  if (p.ls.length) t.push({x: col(p.ls, 0), y: col(p.ls, 1), mode: 'lines',
    line: {color: mut, width: 1.5, dash: 'dash'}, meta: 'last',
    name: 'last season', hovertemplate: '%{y:,.0f}<extra>last season</extra>'});
  ['analogue', 'pf'].forEach(function (m) {
    var f = fan(p, m); if (!f) return;
    var up = col(f.q, 4), dn = col(f.q, 0).slice().reverse();
    t.push({x: f.t.concat(f.t.slice().reverse()), y: up.concat(dn),
      fill: 'toself', fillcolor: rgba(HEX[m], a), line: {width: 0},
      mode: 'lines', hoverinfo: 'skip', meta: m, name: NAME[m] + ' 95%'});
  });
  ['analogue', 'pf'].forEach(function (m) {
    var f = fan(p, m); if (!f) return;
    var x = f.t.slice(), y = col(f.q, 2), cd = f.q.map(function (r) {
      return [r[0], r[4]]; });
    var tpl = f.t.map(function () {
      return '%{y:,.0f} (95%: %{customdata[0]:,.0f} to %{customdata[1]:,.0f})'
        + '<extra>' + NAME[m] + '</extra>'; });
    if (p.o.length) {
      var last = p.o[p.o.length - 1];
      x.unshift(last[0]); y.unshift(last[1]); cd.unshift([last[1], last[1]]);
      tpl.unshift('<extra></extra>');
    }
    t.push({x: x, y: y, customdata: cd, hovertemplate: tpl, mode: 'lines',
      line: {color: css('--model-' + m, HEX[m]), width: 2}, meta: m,
      name: NAME[m]});
  });
  if (p.o.length) t.push({x: col(p.o, 0), y: col(p.o, 1),
    mode: 'lines+markers', line: {color: ink, width: 1.4},
    marker: {size: 4, color: ink}, meta: 'obs', name: 'observed',
    hovertemplate: '%{y:,.0f}<extra>observed</extra>'});
  t.forEach(function (tr) { tr.visible = ON[tr.meta] ? true : false; });
  return t;
}
function layout(p) {
  var mut = css('--mut', '#5B5F7A'), line = css('--line', '#DCD8E9');
  var top = BA[p.k] === 'b' && p.topb ? p.topb : p.top;
  var lay = {margin: {l: 36, r: 8, t: 6, b: 24}, showlegend: false,
    hovermode: 'x unified', paper_bgcolor: 'rgba(0,0,0,0)',
    plot_bgcolor: 'rgba(0,0,0,0)', font: {size: 10, color: mut},
    hoverlabel: {font: {size: 11, color: css('--ink', '#000F7E')},
      bgcolor: css('--card', '#FFFFFF'), bordercolor: line},
    xaxis: {type: 'date', range: [day(p.d0, -2), day(p.d1, 2)],
      tickvals: ticks(p), ticktext: ticks(p).map(md), showgrid: false,
      zeroline: false, linecolor: line},
    yaxis: {range: [0, top], rangemode: 'tozero', tickformat: top >= 1000 ? '~s' : ',~g',
      nticks: 4, gridcolor: line, zeroline: false}};
  if (p.o.length) {
    var x0 = p.o[p.o.length - 1][0];
    lay.shapes = [{type: 'line', xref: 'x', yref: 'paper', x0: x0, x1: x0,
      y0: 0, y1: 1, line: {color: mut, width: 1, dash: 'dot'}}];
  }
  return lay;
}
var CFG = {displayModeBar: false, scrollZoom: false, responsive: true,
  doubleClick: 'reset+autosize'};
var live = [];
function draw(fig) {
  if (fig._gplot) return;
  var p = D[fig.getAttribute('data-key')];
  if (!p) return;
  p.k = fig.getAttribute('data-key');
  var div = document.createElement('div');
  div.className = 'g-plot';
  fig.appendChild(div);
  fig.classList.add('g-live');
  fig._gplot = div;
  Plotly.newPlot(div, traces(p), layout(p), CFG);
  live.push([div, p]);
}
var figs = document.querySelectorAll('figure.gpanel[data-key]');
if ('IntersectionObserver' in window) {
  var io = new IntersectionObserver(function (es) {
    es.forEach(function (e) {
      if (e.isIntersecting) { io.unobserve(e.target); draw(e.target); }
    });
  }, {rootMargin: '400px'});
  for (var i = 0; i < figs.length; i++) io.observe(figs[i]);
} else {
  for (var j = 0; j < figs.length; j++) draw(figs[j]);
}
function flip(s) {
  ON[s] = !ON[s];
  try { localStorage.setItem('rpGridOn', JSON.stringify(ON)); } catch (e) {}
  marks();
  live.forEach(function (lp) {
    var g = lp[0], idx = [], vis = [];
    g.data.forEach(function (tr, k) {
      if (tr.meta === s) { idx.push(k); vis.push(ON[s]); }
    });
    if (idx.length) Plotly.restyle(g, {visible: vis}, idx);
  });
}
document.addEventListener('click', function (e) {
  var k = e.target.closest && e.target.closest('.g-key[data-s]');
  if (k) flip(k.getAttribute('data-s'));
});
document.addEventListener('keydown', function (e) {
  if (e.key !== 'Enter' && e.key !== ' ') return;
  var k = e.target.closest && e.target.closest('.g-key[data-s]');
  if (k) { e.preventDefault(); flip(k.getAttribute('data-s')); }
});
// a location's switch (report_v2 sends rp-ba): its live charts redraw
addEventListener('rp-ba', function (e) {
  var k = e.detail && e.detail.key;
  if (!k || !D[k]) return;
  BA[k] = e.detail.mode;
  live.forEach(function (lp) {
    if (lp[1].k === k) Plotly.react(lp[0], traces(lp[1]), layout(lp[1]), CFG);
  });
});
addEventListener('themechange', function () {
  live.forEach(function (lp) { Plotly.react(lp[0], traces(lp[1]), layout(lp[1]), CFG); });
});
"""

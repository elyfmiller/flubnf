"""A FluSight run's forecasts as its files hold them.

results.json and the weekly report's bundle keep each model's own forecast.
The files the run wrote come after the historical ceiling, the upper-tail
cap and the rounding to whole admissions, so above the median they can be
much narrower. The pages draw the files: `fans` puts them into the charts,
`cards` into the outlook maps. Where a file has no row for a location the
model's own forecast stays, and the page says so.

The files are read by report_grid.submitted_fans (the weekly report's own
reader), so stored runs read as new ones do and nothing is kept twice."""
from __future__ import annotations

import html as _html
from datetime import date, timedelta

from app.core import fitted, knobs

#: the levels a chart draws beside those results.json keeps
WIDE = ("0.025", "0.975")


def tail_words(outcome: dict | None) -> str:
    """What narrowed the files above the median, in words: the upper-tail
    cap, else the historical ceiling; "" for a run with neither."""
    o = outcome if isinstance(outcome, dict) else {}

    def on(key, field):
        try:
            return float((o.get(key) or {}).get(field) or 0) > 0
        except (AttributeError, TypeError, ValueError):
            return False
    if on("tail_cap", "n"):
        return "the upper-tail cap"
    return "the historical ceiling" if on("tail_hist", "level") else ""


def has_files(folder) -> bool:
    """Whether a run's folder still holds a file it wrote."""
    from pathlib import Path
    return any((Path(folder) / "submission").glob("*/*.csv"))


def week_words(iso) -> str:
    """"Jan 2" for an ISO date; "" for anything else."""
    try:
        d = date.fromisoformat(str(iso)[:10])
    except ValueError:
        return ""
    return f"{d.strftime('%b')} {d.day}"


def _keys() -> dict:
    """{location name: its key in the files as read} (the abbreviation)."""
    from flubnf.settings import load_locations
    locs = load_locations()
    return dict(zip(locs.location_name, locs.abbreviation))


# ------------------------------------------------------------- the charts
def fans(fanq: dict, filed: dict, asof: str) -> tuple:
    """(fans, kept): `fanq` ({model: {location: {h: {level: value}}}}, h in
    weeks after `asof`) with each location's values read from the model's
    file, its 95% range included. A location the file lacks a week or a
    level of keeps the model's own, and is named in `kept` ({model:
    [locations]})."""
    from app.core import us_national
    try:
        base = date.fromisoformat(str(asof)[:10])
        keys = _keys() if filed else {}
    except (ValueError, OSError):
        base, keys = None, {}
    out, kept = {}, {}
    for m, by_loc in (fanq or {}).items():
        have = (filed or {}).get(m) or {}
        out[m] = {}
        for loc, hs in by_loc.items():
            rows = have.get("US" if us_national.is_us(loc)
                            else keys.get(loc, loc)) or {}
            new = {}
            for h, q in hs.items():
                try:
                    week = rows[(base + timedelta(days=7 * int(h)))
                                .isoformat()]
                    new[h] = {k: week[k] for k in (*q, *WIDE)}
                except (KeyError, TypeError, ValueError):
                    new = {}
                    break
            out[m][loc] = new or hs
            if not new:
                kept.setdefault(m, []).append(loc)
    return out, kept


# --------------------------------------------------------------- the maps
def hover(name: str, latest: float, note: str, median: float, week: str,
          probs: dict | None = None) -> str:
    """A map card's words (HTML; the name is escaped here, as they reach
    innerHTML): the latest count, the median for the week forecast and the
    likely categories."""
    from app.core.report_v2 import CATS
    ends = week_words(week)
    lines = [f"<b>{_html.escape(name)}</b>",
             f"latest: {latest:,.0f}" + (f" {note.strip()}" if note else ""),
             (f"median, week ending {ends}" if ends else "median")
             + f": {median:,.0f}"]
    lines += [f"{c.replace('_', ' ')}: {probs[c]:.0%}" for c in CATS
              if (probs or {}).get(c, 0) >= 0.005]
    return "<br>".join(lines)


def cards(bundle: dict, filed: dict) -> dict:
    """The weekly report's bundle with the categories of its maps and of
    its locations' pages read from the run's files: the files' quantiles
    for the first week against the newest count the model used. A card the
    file has no row for keeps the model's own. A bundle with no grid, or a
    run with no files, comes back as it was."""
    grid = bundle.get("grid") or {}
    panels = {p.get("key"): p for p in grid.get("panels") or []
              if isinstance(p, dict)}
    times = grid.get("times") or []
    if not filed or not panels or not times:
        return bundle
    from app.core.categorical import probs_from_quantiles
    from flubnf.settings import load_locations
    try:
        locs = load_locations()
        people = dict(zip(locs.abbreviation, locs.population.astype(float)))
    except Exception:
        return bundle
    week = str(times[0])[:10]

    def read(model, key):
        """(probabilities, latest count, its words, median) or None."""
        q = ((filed.get(model) or {}).get(key) or {}).get(week)
        p, n = panels.get(key), people.get(key)
        if not q or not p or not n:
            return None
        latest, note = fitted.latest(p.get("observed") or [],
                                     (p.get("left_out") or {}).get(model))
        if latest is None or "0.5" not in q:
            return None
        probs = probs_from_quantiles(q, latest, int(n), 0)
        return (probs, latest, note, q["0.5"]) if probs else None

    def card(c, model):
        if not isinstance(c, dict) or not c.get("probs"):
            return c
        key = c.get("abbr")
        got = read(model, key)
        if not got:
            return c
        probs, latest, note, median = got
        return dict(c, probs=probs, hover_html=hover(
            str(c.get("name") or key), latest, note, median, week,
            None if key == "US" else probs))

    main = bundle.get("cards_model") or knobs.MEMBERS[0]
    out = dict(bundle)
    if isinstance(bundle.get("cards"), dict):
        out["cards"] = {k: card(c, main) for k, c in bundle["cards"].items()}
    if isinstance(bundle.get("cards_by_model"), dict):
        out["cards_by_model"] = {
            m: {k: card(c, m) for k, c in (cs or {}).items()}
            for m, cs in bundle["cards_by_model"].items()}
    if isinstance(bundle.get("national_map_cards"), dict):
        out["national_map_cards"] = {
            m: card(c, m) for m, c in bundle["national_map_cards"].items()}
    if bundle.get("national_map_card"):
        out["national_map_card"] = card(bundle["national_map_card"], main)
    if isinstance(bundle.get("details"), dict):
        details = {}
        for key, d in bundle["details"].items():
            got = (read(d.get("model") or main, key)
                   if isinstance(d, dict) and d.get("cat_probs") else None)
            details[key] = dict(d, cat_probs=got[0]) if got else d
        out["details"] = details
    return out

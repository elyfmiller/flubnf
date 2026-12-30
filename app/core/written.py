"""A FluSight run's forecasts as its files hold them.

results.json and the weekly report's bundle keep each model's own forecast.
The files the run wrote come after the historical ceiling, the upper-tail
cap and the rounding to whole admissions, so above the median they can be
much narrower. The pages draw the files: `fans` puts them into the charts,
`cards` into the outlook maps. Where a file has no row for a location the
model's own forecast stays, and the page says so.

The files are read by report_grid.submitted_fans (the weekly report's own
reader), so stored runs read as new ones do and nothing is kept twice. A map
card read from a file is marked ("filed"): what a page says of its map
(`source`) counts the marks, never the files."""
from __future__ import annotations

import html as _html
from datetime import date, timedelta
from pathlib import Path

from app.core import fitted, knobs

#: the levels a chart draws beside those results.json keeps
WIDE = ("0.025", "0.975")


def tail_words(outcome: dict | None) -> str:
    """What narrowed the files above the median, in words: the historical
    ceiling, the upper-tail cap or both; "" for a run with neither."""
    o = outcome if isinstance(outcome, dict) else {}

    def on(key, field):
        try:
            return float((o.get(key) or {}).get(field) or 0) > 0
        except (AttributeError, TypeError, ValueError):
            return False
    return " and ".join(
        words for key, field, words in (
            ("tail_hist", "level", "the historical ceiling"),
            ("tail_cap", "n", "the upper-tail cap")) if on(key, field))


def files_mtime(folder) -> float:
    """When the files a run wrote last changed: an edit, or one added or
    removed (which moves its folder's time). 0.0 for a run with none."""
    from app.core.custom_run import EXPORT_DIR
    try:
        return max((p.stat().st_mtime
                    for root in (Path(folder) / "submission",
                                 Path(folder) / EXPORT_DIR) if root.is_dir()
                    for p in (root, *root.glob("*"), *root.glob("*/*.csv"))),
                   default=0.0)
    except OSError:
        return 0.0


def week_words(iso) -> str:
    """"Jan 2" for an ISO date; "" for anything else."""
    try:
        date.fromisoformat(str(iso)[:10])
    except ValueError:
        return ""
    return fitted.named(iso)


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
def hover(name: str, basis: fitted.Basis, median: float, week: str,
          probs: dict | None = None) -> str:
    """A map card's words (HTML; the name is escaped here, as they reach
    innerHTML): the count the change is measured from, the median for the
    week forecast and the likely categories."""
    from app.core.report_v2 import CATS
    ends = week_words(week)
    lines = [f"<b>{_html.escape(name)}</b>",
             basis.words,
             (f"median, week ending {ends}" if ends else "median")
             + f": {median:,.0f}"]
    lines += [f"{c.replace('_', ' ')}: {probs[c]:.0%}" for c in CATS
              if (probs or {}).get(c, 0) >= 0.005]
    return "<br>".join(lines)


def of_bundle(bundle: dict, folder) -> tuple:
    """(the bundle with its maps read from the files in `folder`, those
    files as read, what narrowed them in words): how the weekly report and
    Home both read a stored bundle."""
    from app.core import report_grid
    filed = report_grid.submitted_fans(folder)
    # a bundle from before they were recorded in it: the run's knobs.json
    cap = (bundle.get("tail_cap") if "tail_cap" in bundle
           else report_grid.cap_settings(folder))
    hist = bundle.get("tail_hist") or {
        "level": knobs.read_record(folder).get("output.tail_hist")}
    tail = tail_words({"tail_cap": cap, "tail_hist": hist})
    return cards(bundle, filed, tail), filed, tail


def source(card_sets, tail: str) -> str:
    """What maps read, in words after "Categories": the run's files where
    the cap or the ceiling (`tail`) narrowed them, the forecast before it,
    or some of each; "" for a run with neither, or for no forecast."""
    drawn = [bool(c.get("filed")) for cs in card_sets
             for c in (cs or {}).values()
             if isinstance(c, dict) and c.get("probs")]
    if not tail or not drawn:
        return ""
    if not any(drawn):
        return f"before {tail}"
    return f"from the run's files, after {tail}" + (
        "" if all(drawn) else "; a state not in them says so when hovered")


def cards(bundle: dict, filed: dict, tail: str = "") -> dict:
    """The weekly report's bundle with the categories of its maps and of
    its locations' pages read from the run's files: the files' quantiles
    for the first week against the newest count the model used. Each card
    so read is marked "filed". A card the file has no row for keeps the
    model's own, and says it is from before `tail`. A bundle with no grid,
    or a run with no files, comes back as it was."""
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
        """(probabilities, the fitted.Basis, median) or None."""
        q = ((filed.get(model) or {}).get(key) or {}).get(week)
        p, n = panels.get(key), people.get(key)
        if not q or not p or not n:
            return None
        b = fitted.basis(p.get("observed"),
                         (p.get("left_out") or {}).get(model),
                         grid.get("asof"))
        if b.value is None or "0.5" not in q:
            return None
        probs = probs_from_quantiles(q, b.value, int(n), b.horizon)
        return (probs, b, q["0.5"]) if probs else None

    def card(c, model):
        if not isinstance(c, dict) or not c.get("probs"):
            return c
        key = c.get("abbr")
        got = read(model, key)
        if not got:
            return dict(c, hover_html=f"{c.get('hover_html') or ''}<br>"
                                      f"before {tail}") if tail else c
        probs, b, median = got
        return dict(c, filed=True, probs=probs, hover_html=hover(
            str(c.get("name") or key), b, median, week,
            None if key == "US" else probs), **b.span)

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
            details[key] = (dict(d, filed=True, cat_probs=got[0],
                                 **got[1].span)
                            if got else d)
        out["details"] = details
    return out

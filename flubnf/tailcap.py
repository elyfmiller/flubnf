"""The upper-tail cap: a limit on the upper tail of both members' hub rows.

Spencer Fox's red-flag rule (2026-10-21) reads each forecast's 97.5% quantile
against the jurisdiction's recent level and flags a horizon-3 value above
about 30 times it. Both members' far-horizon upper tails in small-count
states failed it on the 2026-10-24 round (the Oracle SIHRS's from the
filter's early-season tail, the Groundhog's from erratic own-state donor
histories), while the medians sat with the other members'.

The limit is `n` times the recent level, the mean of the last
`RECENT_WEEKS` reported weeks at the forecast date (or, by the knob
output.tail_level, the last reported week or the larger of the two;
LEVELS). By the knob output.tail_mode (MODES) the cap clips every quantile
ABOVE THE MEDIAN of a (location, horizon) block there, or pulls the levels
above the median in, at every horizon of the location by one exponent, until
the worst horizon's 97.5% quantile meets it; the 99% can then stay above.
A run that writes horizon -1 rows caps them too, so that week's quantiles
can be the ones that set the exponent of the scored horizons.
Either way the median and every lower quantile are untouched, order is
preserved, no level goes below the block's own median, and a location whose
recent level is 0 or unknown is left alone.

It is not only a backstop for implausible values. In runs of the 2026-11-28
and 2026-12-19 rounds, at 10 times the larger level, the shrink form pulled
in all 53 locations of one member, and 37 and then 6 of the other's. A run
records what it did to each (cap_record).

It runs on the hub rows at the output stage, after
the Oracle step, the narrowing and the output floor, so the run record and
the files agree. Each member's level reads the weeks that member fitted
(app/core/fitted.py): a week set aside in the Data issues box,
treated as unreported by a missing-data rule, or trimmed by weeks_to_drop
is left out of it. The rows arrive in whole admissions (app.core.submit), so
the levels the cap moves are rounded back to whole admissions and the block
kept monotone: the limit is met to within half an admission, unless the
shrink form's floor holds the exponent.

Screened post hoc on the stored replays (docs/team/submission.md,
2026-10-22): on the Oracle member's 44 stage-rule weeks a cap at 15-20x
left pooled relative WIS and coverage within a thousandth and removed every
horizon-3 cell above 30x; on the Groundhog's three retro seasons it was
free season-wide and a gain in September-October weeks. CAP_PRODUCTION = 0
(no cap) is the registered form; a run at another value is a modified run
with an override reason, as for the narrowing, until a card sentence
changes the default.
"""
from __future__ import annotations

import math
from typing import Iterable, Mapping

#: the registered form: no cap (knob output.tail_cap; 0 = off)
CAP_PRODUCTION = 0.0
#: how the cap is applied (knob output.tail_mode): "clip" clips every level
#: above the median at the limit (levels tie there); "shrink" is the
#: location-wide form (Ely, 2026-10-22): the exponent the worst horizon
#: needs to bring its 97.5% quantile to the limit is applied to every
#: horizon of the location above the median, q' = m (q/m)^k, so the band
#: keeps its shape across horizons and only the worst horizon touches the
#: limit. On the replays the clip scores a little better over whole seasons,
#: the shrink better in September-October weeks (docs/team/submission.md).
MODE_PRODUCTION = "clip"
MODES = ("clip", "shrink")
#: the shrink form's floor (knob output.tail_floor): the exponent never goes
#: under it, so a location whose median nears the limit keeps some of its
#: upper range and stays over the limit instead. A location with a median at
#: or over the limit takes the floor itself, where without one it is left
#: alone: for those a small floor narrows most. 0 is no floor, the registered
#: form. The clip form has no exponent and ignores it.
FLOOR_PRODUCTION = 0.0
#: the recent level is the mean of this many newest reported weeks
RECENT_WEEKS = 3
#: the level the cap's limit multiplies (knob output.tail_level; the Model
#: lane's cap screen of 2026-11-11, docs/team/model-cap-both-halves-2026-11):
#: "mean" the mean of the last RECENT_WEEKS reported weeks, the registered
#: form; "last" the last reported week; "larger" the larger of the two, so a
#: jump in the newest week raises the limit with it (Delaware on 2026-11-07:
#: 48 against a three-week mean of 23, so 10x is 230 on the mean and 480 on
#: the larger). The limit is n times the level either way.
LEVEL_PRODUCTION = "mean"
LEVELS = ("mean", "last", "larger")
#: the knob's choices, each a level per member ("pf" the Oracle SIHRS,
#: "analogue" the Groundhog, as app/ui/pipeline.py names them): one level for
#: both, or "larger_groundhog", the per-member form, the Groundhog's limit on
#: the larger level and the Oracle SIHRS's on the mean (the screen scored the
#: Groundhog only)
LEVEL_CHOICES = {
    "mean": {"pf": "mean", "analogue": "mean"},
    "last": {"pf": "last", "analogue": "last"},
    "larger": {"pf": "larger", "analogue": "larger"},
    "larger_groundhog": {"pf": "mean", "analogue": "larger"},
}
#: the historical ceiling (knob output.tail_hist; Spencer Fox's bound read
#: on our data, 2026-10-25): per horizon, the upper quantiles are clipped at
#: the recent level times a quantile of the growth history has produced,
#: y[W+h+1] / recent(W), over every jurisdiction's weeks within HIST_WINDOW
#: epiweeks of the forecast date in strictly earlier seasons whose recent
#: level was at least HIST_FLOOR. The knob is that quantile level: 1.0 the
#: maximum (nothing history never did), 0.975 the 97.5th percentile; 0 is
#: off, the registered form. It runs before the n-cap, as a clip.
HIST_PRODUCTION = 0.0
HIST_WINDOW = 2
HIST_FLOOR = 10.0
HORIZONS = (0, 1, 2, 3)
#: an exponent under this leaves a location's upper half thin: more than
#: seven tenths of the range above the median, on the log scale, is gone at
#: the horizon that needed the pull (at the far end, Delaware on 2026-11-07:
#: a horizon-3 median of 225 under a limit of 230, an exponent of 0.012, so
#: its 90% and 97.5% levels fell within 3% of the median). It marks a location in the run's record (cap_record) and
#: changes no value.
THIN_K = 0.3
#: what cap_record marks, in the order pages list them
FLAGS = ("thin_upper", "floor_bound", "median_over_limit",
         "median_not_positive", "no_level")
#: the hub target the cap applies to
TARGET = "wk inc flu hosp"

#: the key a hub row carries when its block's values had width before they
#: were moved and hold one value since: added where the values are rounded to
#: whole admissions (app.core.submit's row builders) and where the cap or the
#: ceiling moves them (_flattened, below). submit's writer keeps such a block,
#: with a flag, and leaves the key out of the file; a block of one value above
#: 0 without the key is a defect there
FLATTENED = "_flattened"
#: the least share of its highest quantile that a block's range may be and
#: still count as width: 7 to 7.4 has it and 500 to 500.3 does not. A range
#: that rounds to one whole number is under 1, so above 100 none has it
WIDTH_SHARE = 0.01


def has_width(values: Iterable[float]) -> bool:
    """Whether a block's quantiles span at least WIDTH_SHARE of the highest."""
    v = [float(x) for x in values]
    return max(v) - min(v) >= WIDTH_SHARE * abs(max(v)) > 0


def recent_level(values: Iterable[float], weeks: int = RECENT_WEEKS) -> float:
    """Mean of the last `weeks` finite values (the newest reported weeks,
    oldest to newest); NaN when there are none."""
    v = [float(x) for x in values if x is not None and math.isfinite(float(x))]
    if not v:
        return float("nan")
    tail = v[-weeks:]
    return float(sum(tail) / len(tail))


def last_level(values: Iterable[float]) -> float:
    """The last finite value (the newest reported week); NaN when none."""
    v = [float(x) for x in values if x is not None and math.isfinite(float(x))]
    return v[-1] if v else float("nan")


def cap_level(values: Iterable[float], level: str = LEVEL_PRODUCTION,
              weeks: int = RECENT_WEEKS) -> float:
    """The level the cap's limit multiplies, by `level` (LEVELS): the mean of
    the newest `weeks` finite values, the newest one, or the larger of the
    two; NaN when there are none."""
    if level not in LEVELS:
        raise ValueError(f"tail cap level must be one of {LEVELS}, got {level!r}")
    v = list(values)
    if level == "mean":
        return recent_level(v, weeks)
    if level == "last":
        return last_level(v)
    r, last = recent_level(v, weeks), last_level(v)
    if not math.isfinite(r):
        return last
    if not math.isfinite(last):
        return r
    return max(r, last)


def member_levels(choice: str = LEVEL_PRODUCTION) -> dict:
    """{"pf": level, "analogue": level} for a knob choice (LEVEL_CHOICES)."""
    if choice not in LEVEL_CHOICES:
        raise ValueError(f"tail cap level must be one of "
                         f"{tuple(LEVEL_CHOICES)}, got {choice!r}")
    return dict(LEVEL_CHOICES[choice])


def limit_for(n: float, values: Iterable[float], weeks: int = RECENT_WEEKS,
              level: str = LEVEL_PRODUCTION) -> float:
    """The cap for one location: n times its level (cap_level: the recent
    level by default); NaN (no cap) when n is 0 or the level is unknown
    or 0."""
    if not n or n <= 0:
        return float("nan")
    r = cap_level(values, level, weeks)
    if not math.isfinite(r) or r <= 0:
        return float("nan")
    return float(n) * r


def cap_block(values_by_level: Mapping[float, float], limit: float) -> dict:
    """One (location, horizon) block {level: value}: levels above 0.5 are
    clipped at max(limit, the block's median); everything else is returned
    as given. A NaN limit returns the block unchanged."""
    out = dict(values_by_level)
    if limit is None or not math.isfinite(limit):
        return out
    med = out.get(0.5)
    if med is None or not math.isfinite(float(med)):
        return out
    top = max(float(limit), float(med))
    for level, v in out.items():
        if float(level) > 0.5 and math.isfinite(float(v)) and float(v) > top:
            out[level] = top
    return out


def exponent_needed(values_by_level: Mapping[float, float], limit: float) -> float:
    """The exponent k <= 1 that brings a block's 97.5% quantile to `limit`
    about its median (1.0 when the block is already under it, has no
    positive median, or the limit is at or below the median)."""
    if limit is None or not math.isfinite(limit):
        return 1.0
    m = values_by_level.get(0.5); q = values_by_level.get(0.975)
    if m is None or q is None or not (float(m) > 0) or float(q) <= float(m):
        return 1.0
    if float(q) <= float(limit) or float(limit) <= float(m):
        return 1.0
    return math.log(float(limit) / float(m)) / math.log(float(q) / float(m))


def shrink_block(values_by_level: Mapping[float, float], k: float) -> dict:
    """One block narrowed above its median by exponent k (q' = m (q/m)^k for
    levels above 0.5; everything else as given; k >= 1 returns the block)."""
    out = dict(values_by_level)
    m = out.get(0.5)
    if k is None or k >= 1 or m is None or not (float(m) > 0):
        return out
    for level, v in out.items():
        if float(level) > 0.5 and math.isfinite(float(v)) and float(v) > 0:
            out[level] = float(m) * (float(v) / float(m)) ** k
    return out


def _blocks(rows: list) -> dict:
    """The rows' indices by (location, horizon), as text, over TARGET's
    quantile rows, in the rows' order."""
    out: dict = {}
    for i, r in enumerate(rows):
        if r.get("target") == TARGET and r.get("output_type") == "quantile":
            out.setdefault((str(r["location"]), str(r["horizon"])), []).append(i)
    return out


def _levels_of(rows: list, idx: list) -> dict:
    """One block's {level: value}."""
    return {float(rows[i]["output_type_id"]): float(rows[i]["value"])
            for i in idx}


def _median_over(values_by_level: Mapping[float, float], limit: float) -> bool:
    """Whether a block's positive median is at or over the limit and its
    97.5% quantile over it: no exponent brings that quantile down to it."""
    m, q = values_by_level.get(0.5), values_by_level.get(0.975)
    return (limit is not None and math.isfinite(limit) and m is not None
            and q is not None and float(m) > 0
            and float(q) > float(limit) and float(m) >= float(limit))


def exponents(rows: list, limit_by_fips: Mapping[str, float],
              floor: float = FLOOR_PRODUCTION) -> dict:
    """{location: (k, horizon)}: the smallest exponent any of a location's
    horizons needs (exponent_needed), never under `floor`, and the horizon
    that needs it, as text; (1.0, None) where none does. With a floor, a
    horizon whose median is at or over the limit needs the floor (without
    one it asks for nothing). The shrink form applies k to every horizon of
    the location (cap_rows), and the run's record names both (cap_record)."""
    out: dict = {}
    for (fips, h), idx in _blocks(rows).items():
        lim = limit_by_fips.get(fips, float("nan"))
        block = _levels_of(rows, idx)
        k = floor if floor > 0 and _median_over(block, lim) \
            else exponent_needed(block, lim)
        if fips not in out:
            out[fips] = (1.0, None)
        if k < out[fips][0]:
            out[fips] = (k, h)
    if floor > 0:
        out = {f: (max(k, floor), h if max(k, floor) < 1 else None)
               for f, (k, h) in out.items()}
    return out


def _horizon(h):
    """A horizon as a number where it reads as one."""
    try:
        return int(h)
    except (TypeError, ValueError):
        return h


def cap_record(rows: list, limit_by_fips: Mapping[str, float],
               level_by_fips: Mapping[str, float],
               mode: str = MODE_PRODUCTION,
               floor: float = FLOOR_PRODUCTION) -> dict:
    """What the cap did to each location of `rows`, the rows as cap_rows
    was given them: {location: {"level", "limit", "k", "horizon",
    "flags"}}. `level` is what the limit multiplies and `limit` the limit,
    each None where there is none. `k` is the exponent the shrink form
    applied to every horizon of the location (1.0: it moved none) and
    `horizon` the one that needed it (None at 1.0); under the clip form,
    which works horizon by horizon, both are None.

    `flags` maps each mark (FLAGS) to the horizons it is about:
      thin_upper           a horizon needed an exponent under THIN_K to
                           come down to the limit, so little is left of its
                           range above the median; under the shrink form
                           that exponent is every horizon's (with a floor,
                           a floor under THIN_K that the horizon takes)
      floor_bound          the shrink form's exponent is its floor, more
                           than the horizon needed to come down to the
                           limit, so its 97.5% level stays at or over it
      median_over_limit    the median is at or over the limit and the
                           97.5% level is over it: the shrink form asks no
                           exponent of that horizon (with a floor, the
                           floor), and the clip form leaves its upper
                           levels at the median
      median_not_positive  the median is 0 and the 97.5% level is over the
                           limit: the shrink form cannot narrow it
      no_level             the location has no level, or a level of 0, so
                           the cap has no limit for it ([], the location's)
    A location with nothing to say has no flags ({})."""
    if mode not in MODES:
        raise ValueError(f"tail cap mode must be one of {MODES}, got {mode!r}")
    floor = float(floor) if mode == "shrink" else 0.0

    def _num(x):
        ok = x is not None and math.isfinite(float(x))
        return round(float(x), 4) if ok else None
    out: dict = {}
    for fips, (k, h) in exponents(rows, limit_by_fips, floor).items():
        lim = _num(limit_by_fips.get(fips))
        out[fips] = {"level": _num(level_by_fips.get(fips)), "limit": lim,
                     "k": round(float(k), 4) if mode == "shrink" else None,
                     "horizon": _horizon(h) if mode == "shrink" else None,
                     "flags": {} if lim is not None else {"no_level": []}}
    for (fips, h), idx in _blocks(rows).items():
        lim = limit_by_fips.get(fips, float("nan"))
        block = _levels_of(rows, idx)
        m, q = block.get(0.5), block.get(0.975)
        if (lim is None or not math.isfinite(lim) or m is None or q is None
                or not q > lim):
            continue
        marks = []
        if not m > 0:
            if mode == "shrink":    # the clip form clips it as any other
                marks = ["median_not_positive"]
        elif m >= lim:
            marks = (["median_over_limit"] + ["floor_bound"] * (floor > 0)
                     + ["thin_upper"] * (0 < floor < THIN_K))
        else:
            k = exponent_needed(block, lim)
            marks = (["thin_upper"] * (max(k, floor) < THIN_K)
                     + ["floor_bound"] * (k < floor))
        for mark in marks:
            out[fips]["flags"].setdefault(mark, []).append(_horizon(h))
    for rec in out.values():
        rec["flags"] = {f: rec["flags"][f] for f in FLAGS if f in rec["flags"]}
    return out


def cap_line(by_location: Mapping | None, mode: str = MODE_PRODUCTION) -> str:
    """One model's record (cap_record, by location) in a line: "pulled in at
    37 of 53 locations, median exponent 0.84, smallest 0.47 (Minnesota)",
    the median over the locations pulled in. The clip form has no exponent,
    so its line is ""; so is an empty record's."""
    if not by_location or mode != "shrink":
        return ""
    ks = sorted((float(r["k"]), str(loc)) for loc, r in by_location.items()
                if r.get("k") is not None and float(r["k"]) < 1)
    of = len(by_location)
    where = f"{of} location{'' if of == 1 else 's'}"
    if not ks:
        return f"pulled in at none of {where}"
    n = len(ks)
    mid = (ks[(n - 1) // 2][0] + ks[n // 2][0]) / 2
    # (never "1", which is no pull at all)
    mid, least = (min(k, 0.99) for k in (mid, ks[0][0]))
    return (f"pulled in at {n} of {where}, median exponent {mid:.2g}, "
            f"smallest {least:.2g} ({ks[0][1]})")


def _limit_word(v) -> str:
    """A limit in words: whole admissions from 100 on, else to a tenth."""
    return f"{v:,.0f}" if v >= 100 or float(v).is_integer() else f"{v:,.1f}"


def exponent_word(k) -> str:
    """An exponent under 1 in words; never "1" or "0", which would say the
    cap did nothing, or left nothing."""
    k = float(k)
    return ("under 0.001" if k < 0.001 else f"{k:.2g}" if k < 0.0995
            else f"{min(k, 0.99):.2f}")


def flag_notes(rec: Mapping, mode: str = MODE_PRODUCTION) -> dict:
    """{flag: sentence}, in FLAGS' order, for one location of a run's
    record (cap_record): the words the run page, Output and the weekly
    report share."""
    fl, lim = rec.get("flags") or {}, rec.get("limit")
    limit = "the limit" if lim is None else f"the limit of {_limit_word(lim)}"
    shrink = mode == "shrink"
    out = {}
    for f in FLAGS:
        if f not in fl:
            continue
        if f == "no_level":
            out[f] = ("no observed week to take a level from, so the cap "
                      "was not applied" if rec.get("level") is None else
                      "its recent level is 0, so the cap has no limit for it")
            continue
        hs = [str(h) for h in fl[f]]
        one = len(hs) == 1
        whose = (f"horizon {hs[0]}'s median" if one else
                 f"the medians of horizons {', '.join(hs[:-1])} and {hs[-1]}")
        medians = f"{whose} {'is' if one else 'are'}"
        if f == "thin_upper":
            out[f] = f"{limit} cuts most of the range above {whose}"
            if shrink and rec.get("k") is not None:
                out[f] += (f"; the exponent, {exponent_word(rec['k'])}, "
                           "narrows every horizon")
        elif f == "floor_bound":
            at = rec.get("k")
            out[f] = ("the exponent is the smallest allowed"
                      + (f", {float(at):g}" if at is not None else "")
                      + f", so the 97.5% level{'' if one else 's'} of "
                      f"horizon{'' if one else 's'} "
                      + (hs[0] if one else f"{', '.join(hs[:-1])} and {hs[-1]}")
                      + f" stay{'s' if one else ''} at or over {limit}")
        elif f == "median_over_limit":
            out[f] = f"{medians} at or over {limit}"
            if not (shrink and "floor_bound" in fl):    # which says the rest
                out[f] += ", so " + (
                    "the levels above stay at or over it" if shrink else
                    "every level above was set to the median")
        else:
            out[f] = (f"{medians} 0, which an exponent cannot narrow, so the "
                      f"levels above stay over {limit}")
    return out


def whole_block(capped: Mapping[float, float], block: Mapping[float, float]) -> dict:
    """`capped` in whole admissions, as the hub rows came (app.core.submit
    rounds every quantile and keeps the block monotone): the levels that
    differ from `block` are rounded half to even, then the block is made
    monotone in level order; levels the cap left alone are returned as
    given, so an untouched block is unchanged."""
    out: dict = {}
    top = -math.inf
    for level in sorted(capped):
        v = capped[level]
        if math.isfinite(float(v)):
            if v != block[level]:
                v = int(round(float(v)))
            if v < top:
                v = top
            top = v
        out[level] = v
    return out


def _flattened(rows: list, idx: list, before: Mapping[float, float],
               after: Mapping[float, float]) -> None:
    """Mark (FLATTENED) the rows `idx` of a block that had width before it
    was moved (has_width) and holds one value after."""
    if len(set(after.values())) == 1 and has_width(before.values()):
        for i in idx:
            rows[i][FLATTENED] = True


def _epiweek(d: "date") -> int:
    return int(d.isocalendar()[1])


def _season_of(d: "date") -> int:
    return d.year if d.month >= 8 else d.year - 1


def history_ratios(series_by_fips: Mapping[str, Iterable], asof: "date | str",
                   level: float = 1.0, window: int = HIST_WINDOW,
                   floor: float = HIST_FLOOR, weeks: int = RECENT_WEEKS,
                   horizons: Iterable[int] = HORIZONS) -> dict:
    """{horizon: ratio}: the `level` quantile (1.0 = the maximum) of
    y[W+h+1] / recent(W) over every series' weeks W within `window`
    epiweeks of `asof` in strictly earlier seasons, recent(W) the mean of
    the `weeks` values ending at W and at least `floor`. `series_by_fips`
    maps a jurisdiction to (date, value) pairs, dates ISO strings or dates,
    oldest first; the national row should not be among them. A horizon
    with no history gives NaN."""
    from datetime import date as _date, timedelta
    asof_d = asof if isinstance(asof, _date) else _date.fromisoformat(str(asof)[:10])
    ew, se = _epiweek(asof_d), _season_of(asof_d)
    hs = [int(h) for h in horizons]
    pools: dict = {h: [] for h in hs}
    for _fips, pairs in series_by_fips.items():
        pts = []
        for d, v in pairs:
            dd = d if isinstance(d, _date) else _date.fromisoformat(str(d)[:10])
            if v is not None and math.isfinite(float(v)):
                pts.append((dd, float(v)))
        pts.sort()
        by_date = dict(pts)
        for i, (w, _v) in enumerate(pts):
            if _season_of(w) >= se:
                continue
            dw = abs(_epiweek(w) - ew)
            if min(dw, 52 - dw) > window:
                continue
            base_vals = [x for (_d, x) in pts[max(0, i - weeks + 1): i + 1]]
            base = sum(base_vals) / len(base_vals)
            if not (base >= floor):
                continue
            for h in hs:
                y = by_date.get(w + timedelta(days=7 * (h + 1)))
                if y is not None:
                    pools[h].append(y / base)
    out = {}
    for h in hs:
        r = sorted(pools[h])
        if not r:
            out[h] = float("nan")
        elif level >= 1.0:
            out[h] = float(r[-1])
        else:
            # the quantile by linear interpolation, as numpy's default
            pos = (len(r) - 1) * float(level)
            lo = int(math.floor(pos)); hi = min(lo + 1, len(r) - 1)
            out[h] = float(r[lo] + (r[hi] - r[lo]) * (pos - lo))
    return out


def ratios_behind(series_by_fips: Mapping[str, Iterable], asof,
                  behind: int = 0, level: float = 1.0,
                  horizons: Iterable[int] = HORIZONS) -> dict:
    """{horizon: ratio} for a recent level that ends `behind` weeks before
    `asof` (a member that left its newest weeks out): history's growth from
    that earlier week to the same target week, so horizon h reads
    history_ratios at horizon h + behind from it. 0 is history_ratios."""
    from datetime import date as _date, timedelta
    k = int(behind)
    hs = [int(h) for h in horizons]
    if not k:
        return history_ratios(series_by_fips, asof, level=level, horizons=hs)
    asof_d = asof if isinstance(asof, _date) else _date.fromisoformat(str(asof)[:10])
    got = history_ratios(series_by_fips, asof_d - timedelta(days=7 * k),
                         level=level, horizons=[h + k for h in hs])
    return {h: got[h + k] for h in hs}


def history_limits(ratios: Mapping[int, float], recent: float) -> dict:
    """{horizon: limit}: the recent level times each horizon's ratio; NaN
    (no ceiling) where either is unknown or the recent level is 0."""
    if recent is None or not math.isfinite(float(recent)) or float(recent) <= 0:
        return {int(h): float("nan") for h in ratios}
    return {int(h): (float(recent) * float(r) if r is not None and math.isfinite(float(r))
                     else float("nan")) for h, r in ratios.items()}


def clip_rows_by_horizon(rows: list, limits_by_fips: Mapping[str, Mapping[int, float]]) -> tuple:
    """The historical ceiling on hub quantile rows: each (location,
    horizon) block of TARGET clipped above its median at that location's
    limit FOR THAT HORIZON (cap_block, then whole_block), levels below or at
    the median untouched. Returns (rows, cells changed)."""
    blocks: dict = {}
    for i, r in enumerate(rows):
        if r.get("target") == TARGET and r.get("output_type") == "quantile":
            blocks.setdefault((str(r["location"]), int(r["horizon"])), []).append(i)
    out = [dict(r) for r in rows]
    cells = 0
    for (fips, h), idx in blocks.items():
        lim = (limits_by_fips.get(fips) or {}).get(h, float("nan"))
        if lim is None or not math.isfinite(float(lim)):
            continue
        block = {float(out[i]["output_type_id"]): float(out[i]["value"]) for i in idx}
        capped = whole_block(cap_block(block, float(lim)), block)
        changed = False
        for i in idx:
            level = float(out[i]["output_type_id"])
            if capped[level] != block[level]:
                out[i]["value"] = capped[level]
                changed = True
        _flattened(out, idx, block, capped)
        cells += int(changed)
    return out, cells


def cap_rows(rows: list, limit_by_fips: Mapping[str, float],
             mode: str = MODE_PRODUCTION,
             floor: float = FLOOR_PRODUCTION) -> tuple:
    """Apply the cap to hub quantile rows (app.core.submit's dicts) in place
    of value: rows of TARGET with output_type "quantile" are grouped by
    (location, horizon), each block capped with its location's limit by
    `mode` ("clip" or "shrink", MODES) and the moved levels rounded back to
    whole admissions (whole_block). `floor` is the shrink form's smallest
    exponent (exponents; 0: none). Returns (rows, cells) where cells counts
    the blocks that changed."""
    blocks = _blocks(rows)
    if mode not in MODES:
        raise ValueError(f"tail cap mode must be one of {MODES}, got {mode!r}")
    cells = 0
    out = [dict(r) for r in rows]
    # the location-wide exponent: the worst horizon's, for the shrink form
    k_loc = ({f: k for f, (k, _h)
              in exponents(rows, limit_by_fips, floor).items()}
             if mode == "shrink" else {})
    for (fips, _h), idx in blocks.items():
        lim = limit_by_fips.get(fips, float("nan"))
        if lim is None or not math.isfinite(lim):
            continue
        block = {float(out[i]["output_type_id"]): float(out[i]["value"]) for i in idx}
        capped = cap_block(block, lim) if mode == "clip" else shrink_block(block, k_loc.get(fips, 1.0))
        capped = whole_block(capped, block)
        changed = False
        for i in idx:
            level = float(out[i]["output_type_id"])
            if capped[level] != block[level]:
                out[i]["value"] = capped[level]
                changed = True
        _flattened(out, idx, block, capped)
        cells += int(changed)
    return out, cells

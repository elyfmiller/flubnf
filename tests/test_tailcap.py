"""The upper-tail cap (flubnf.tailcap): the median and the lower quantiles
untouched, levels above the median clipped at n times the recent level and
never below the median, order kept, unknown or zero recent levels left
alone, and the hub rows of both members capped block by block."""
import math

import pytest

from flubnf import tailcap as TC


LEVELS = (0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95, 0.975, 0.99)


def _block(med, spread):
    """A monotone block about `med` with a long upper tail."""
    import numpy as np
    z = {0.01: -2.33, 0.025: -1.96, 0.05: -1.64, 0.1: -1.28, 0.25: -0.67,
         0.5: 0.0, 0.75: 0.67, 0.9: 1.28, 0.95: 1.64, 0.975: 1.96, 0.99: 2.33}
    return {l: float(med * np.exp(spread * z[l])) for l in LEVELS}


def test_registered_form_is_no_cap():
    assert TC.CAP_PRODUCTION == 0.0
    assert math.isnan(TC.limit_for(TC.CAP_PRODUCTION, [10, 12, 14]))


def test_recent_level_is_the_mean_of_the_newest_weeks():
    assert TC.recent_level([1, 2, 3, 10, 20, 30]) == 20.0
    assert TC.recent_level([5]) == 5.0
    assert TC.recent_level([float("nan"), 4, None, 8]) == 6.0
    assert math.isnan(TC.recent_level([]))
    assert TC.limit_for(15, [1, 2, 3, 10, 20, 30]) == 300.0


def test_zero_or_unknown_recent_level_means_no_cap():
    assert math.isnan(TC.limit_for(15, [0, 0, 0]))
    assert math.isnan(TC.limit_for(15, []))
    b = _block(5, 1.0)
    assert TC.cap_block(b, float("nan")) == b


def test_cap_clips_only_above_the_median_and_keeps_order():
    b = _block(10, 1.2)          # 97.5% is 10 * e^(2.35) = 105x the median
    c = TC.cap_block(b, 50.0)
    for l in LEVELS:
        if l <= 0.5:
            assert c[l] == b[l]
        else:
            assert c[l] == min(b[l], 50.0)
    vals = [c[l] for l in LEVELS]
    assert vals == sorted(vals)
    assert c[0.975] == 50.0 and c[0.99] == 50.0 and c[0.75] == b[0.75]


def test_cap_never_falls_below_the_median():
    b = _block(100, 0.5)
    c = TC.cap_block(b, 20.0)    # a limit under the median: the median holds
    assert c[0.5] == 100.0
    assert all(c[l] == 100.0 for l in LEVELS if l > 0.5)
    assert all(c[l] == b[l] for l in LEVELS if l < 0.5)


def test_cap_rows_caps_each_block_with_its_locations_limit():
    from app.core.submit import quantile_rows, rows_from_quantiles, QUANTILES
    import numpy as np
    rng = np.random.default_rng(1)
    samples = {str(h): np.exp(np.log(20) + (0.3 + 0.4 * h) * rng.standard_normal(4000))
               for h in range(4)}
    rows = quantile_rows(samples, "33", "2026-10-17")
    q = {str(h): {float(l): v for l, v in zip(QUANTILES, np.quantile(samples[str(h)], QUANTILES))}
         for h in range(4)}
    rows += rows_from_quantiles(q, "48", "2026-10-17")
    lim = {"33": TC.limit_for(15, [8, 10, 12]), "48": float("nan")}
    capped, cells = TC.cap_rows(rows, lim)
    assert len(capped) == len(rows)
    # New Hampshire ("33"): the far horizons are clipped at 150, the median is not
    by = {}
    for r in capped:
        by.setdefault((r["location"], int(r["horizon"])), {})[float(r["output_type_id"])] = float(r["value"])
    assert by[("33", 3)][0.975] == 150.0 and by[("33", 3)][0.5] < 150.0
    assert all(by[("33", h)][0.5] == {float(r["output_type_id"]): float(r["value"])
                                       for r in rows if r["location"] == "33" and int(r["horizon"]) == h}[0.5]
               for h in range(4))
    for key, block in by.items():
        vals = [block[l] for l in sorted(block)]
        assert vals == sorted(vals), key
    # Texas ("48") has no limit: untouched
    tx = [r for r in capped if r["location"] == "48"]
    tx0 = [r for r in rows if r["location"] == "48"]
    assert [r["value"] for r in tx] == [r["value"] for r in tx0]
    assert 1 <= cells <= 4


def test_cap_rows_leaves_other_targets_alone():
    rows = [{"target": "wk flu hosp rate change", "output_type": "pmf", "location": "33",
             "horizon": 3, "output_type_id": "large_increase", "value": 0.9}]
    capped, cells = TC.cap_rows(rows, {"33": 1.0})
    assert capped == rows and cells == 0


def test_exponent_needed_lands_the_tail_on_the_limit():
    b = _block(10, 1.2)
    k = TC.exponent_needed(b, 50.0)
    assert 0 < k < 1
    c = TC.shrink_block(b, k)
    assert abs(c[0.975] - 50.0) < 1e-9
    assert c[0.5] == b[0.5] and all(c[l] == b[l] for l in LEVELS if l < 0.5)
    assert c[0.99] > 50.0                    # the 99% keeps the shape above the target
    vals = [c[l] for l in LEVELS]
    assert vals == sorted(vals)
    assert TC.exponent_needed(b, 1e9) == 1.0 and TC.exponent_needed(b, 5.0) == 1.0
    assert TC.shrink_block(b, 1.0) == b


def test_shrink_rows_uses_the_worst_horizons_exponent_for_every_horizon():
    from app.core.submit import quantile_rows
    import numpy as np
    rng = np.random.default_rng(2)
    samples = {str(h): np.exp(np.log(20) + (0.3 + 0.5 * h) * rng.standard_normal(6000)) for h in range(4)}
    rows = quantile_rows(samples, "33", "2026-10-17")
    lim = {"33": TC.limit_for(15, [8, 10, 12])}      # 150
    shrunk, cells = TC.cap_rows(rows, lim, mode="shrink")
    by0, by1 = {}, {}
    for r, s in zip(rows, shrunk):
        by0.setdefault(int(r["horizon"]), {})[float(r["output_type_id"])] = float(r["value"])
        by1.setdefault(int(s["horizon"]), {})[float(s["output_type_id"])] = float(s["value"])
    ks = {h: TC.exponent_needed(by0[h], 150.0) for h in range(4)}
    kloc = min(ks.values())
    assert kloc < 1 and ks[3] == kloc              # horizon 3 is the worst
    assert abs(by1[3][0.975] - 150.0) <= 0.5        # the worst horizon lands on the limit
    for h in range(3):
        if by0[h][0.975] > by0[h][0.5]:
            # every other horizon shrunk by the same exponent: below the limit, not on it
            # (to within the rounding back to whole admissions)
            expect = by0[h][0.5] * (by0[h][0.975] / by0[h][0.5]) ** kloc
            assert abs(by1[h][0.975] - expect) <= 0.5
            assert by1[h][0.975] <= 150.0 or by0[h][0.975] <= by0[h][0.5]
    for h in range(4):
        assert by1[h][0.5] == by0[h][0.5]
        vals = [by1[h][l] for l in sorted(by1[h])]
        assert vals == sorted(vals)
    assert cells == 4
    # the clip and the shrink agree on the worst horizon's 97.5%, differ below it
    clipped, _ = TC.cap_rows(rows, lim, mode="clip")
    c3 = {float(r["output_type_id"]): float(r["value"]) for r in clipped if int(r["horizon"]) == 3}
    assert abs(c3[0.975] - by1[3][0.975]) < 1e-6 and c3[0.9] == 150.0 and by1[3][0.9] < 150.0


@pytest.mark.parametrize("mode", TC.MODES)
def test_capped_rows_stay_whole_admissions(mode):
    # the hub rows arrive as whole admissions; a limit that is not a whole
    # number (2.5 x 49 = 122.5) must not leave decimals in the file
    import numpy as np
    import pandas as pd
    from app.core.submit import quantile_rows
    rng = np.random.default_rng(3)
    samples = {str(h): np.exp(np.log(20) + (0.3 + 0.5 * h) * rng.standard_normal(6000)) for h in range(4)}
    rows = quantile_rows(samples, "33", "2026-10-17")
    lim = {"33": TC.limit_for(2.5, [49, 49, 49])}
    assert lim["33"] == 122.5
    capped, cells = TC.cap_rows(rows, lim, mode=mode)
    assert cells >= 1
    assert all(type(r["value"]) is int for r in capped)
    assert pd.DataFrame(capped)["value"].dtype.kind == "i"     # the CSV writes '14', never '14.0'
    by = {}
    for r in capped:
        by.setdefault(int(r["horizon"]), {})[float(r["output_type_id"])] = r["value"]
    for h, block in by.items():
        vals = [block[l] for l in sorted(block)]
        assert vals == sorted(vals), h
    assert abs(by[3][0.975] - 122.5) <= 0.5
    assert TC.whole_block({0.5: 10.0, 0.9: 12.0}, {0.5: 10.0, 0.9: 12.0}) == {0.5: 10.0, 0.9: 12.0}


def test_cap_rows_refuses_an_unknown_mode():
    with pytest.raises(ValueError):
        TC.cap_rows([], {}, mode="chop")


# ---- the historical ceiling (knob output.tail_hist)

def _history():
    """Two states, weekly from 2022-08-06 to 2026-10-17. Ohio is flat at 20
    except for one two-week spike of 320 at epiweeks 45-46 of 2022 (16x);
    the anchors within two epiweeks of epiweek 42 (40-44) all sit before
    it, so every horizon's maximum ratio is 16 and most ratios are 1.
    Idaho (2 to 10 a week, a three-week mean under 10) sits under the
    floor in every season and contributes nothing."""
    from datetime import date, timedelta
    oh, idh = [], []
    d = date(2022, 8, 6)
    while d <= date(2026, 10, 17):
        yr = d.year if d.month >= 8 else d.year - 1
        ew = d.isocalendar()[1]
        v = 320.0 if (yr == 2022 and ew in (45, 46)) else 20.0
        oh.append((d.isoformat(), v)); idh.append((d.isoformat(), 2.0 * (ew % 5 + 1)))
        d += timedelta(days=7)
    return {"39": oh, "16": idh}


def test_history_ratios_take_the_maximum_over_earlier_seasons_in_the_window():
    r = TC.history_ratios(_history(), "2026-10-17", level=1.0)
    # the 2022 spike: an anchor at epiweek 41-44 (recent level 20) reaches
    # 320 at some horizon, a 16x rise, and the window around epiweek 42
    # holds those anchors
    assert all(r[h] == pytest.approx(16.0) for h in range(4))
    # a lower quantile never exceeds the maximum, and far enough down the
    # pool (most ratios are 1) it sits at 1
    q = TC.history_ratios(_history(), "2026-10-17", level=0.975)
    assert all(1.0 <= q[h] <= 16.0 for h in range(4))
    assert all(TC.history_ratios(_history(), "2026-10-17", level=0.5)[h] == pytest.approx(1.0) for h in range(4))
    # Idaho's weeks are under the floor: raising the floor above Ohio's base removes everything
    none = TC.history_ratios(_history(), "2026-10-17", level=1.0, floor=1000.0)
    assert all(math.isnan(v) for v in none.values())


def test_history_ratios_ignore_the_current_season_and_far_calendar_weeks():
    h = _history()
    # far from the spike's calendar position every ratio is 1
    r = TC.history_ratios(h, "2027-03-13", level=1.0)
    assert all(r[hh] == pytest.approx(1.0) for hh in range(4))
    # an as-of in 2023 sees 2022's spike; 2023's own weeks never enter
    r23 = TC.history_ratios(h, "2023-10-21", level=1.0)
    assert r23[3] == pytest.approx(16.0)
    r22 = TC.history_ratios(h, "2022-10-22", level=1.0)
    assert all(math.isnan(v) for v in r22.values())      # no earlier season at all


def test_history_limits_scale_by_the_recent_level_and_refuse_a_zero_level():
    lim = TC.history_limits({0: 2.0, 3: 16.0}, 50.0)
    assert lim == {0: 100.0, 3: 800.0}
    assert all(math.isnan(v) for v in TC.history_limits({0: 2.0, 3: 16.0}, 0.0).values())
    assert math.isnan(TC.history_limits({3: float("nan")}, 50.0)[3])


def test_clip_rows_by_horizon_uses_each_horizons_own_limit():
    rows = []
    for h in range(4):
        for l, v in _block(100.0, 0.6 + 0.3 * h).items():
            rows.append({"target": TC.TARGET, "output_type": "quantile", "location": "39",
                         "horizon": str(h), "output_type_id": str(l), "value": int(round(v))})
    rows.append({"target": "peak inc flu hosp", "output_type": "quantile", "location": "39",
                 "horizon": "3", "output_type_id": "0.975", "value": 99999})
    limits = {"39": {0: 200.0, 1: 400.0, 2: 800.0, 3: float("nan")}}
    out, cells = TC.clip_rows_by_horizon(rows, limits)
    by = {}
    for r in out:
        if r["target"] == TC.TARGET:
            by.setdefault(int(r["horizon"]), {})[float(r["output_type_id"])] = r["value"]
    assert by[0][0.975] == 200 and by[1][0.975] == 400 and by[2][0.975] == 800
    assert by[3][0.975] == int(round(_block(100.0, 1.5)[0.975]))         # NaN limit: untouched
    for h in range(4):
        assert by[h][0.5] == 100 and by[h][0.025] == int(round(_block(100.0, 0.6 + 0.3 * h)[0.025]))
        vals = [by[h][l] for l in sorted(by[h])]; assert vals == sorted(vals)
    assert cells == 3
    assert [r for r in out if r["target"] != TC.TARGET][0]["value"] == 99999
    assert all(type(r["value"]) is int for r in out)


def test_registered_form_has_no_historical_ceiling():
    assert TC.HIST_PRODUCTION == 0.0


# ---- the level the limit multiplies (knob output.tail_level)

def test_the_registered_level_is_the_three_week_mean():
    assert TC.LEVEL_PRODUCTION == "mean"
    assert TC.LEVEL_CHOICES[TC.LEVEL_PRODUCTION] == {"pf": "mean", "analogue": "mean"}
    v = [1, 2, 3, 10, 20, 30]
    assert TC.limit_for(15, v) == TC.limit_for(15, v, level="mean") == 300.0


def test_each_level_on_a_plain_series():
    rising, falling = [1, 2, 3, 10, 20, 30], [5, 30, 20, 10]
    assert TC.cap_level(rising, "mean") == 20.0
    assert TC.cap_level(rising, "last") == 30.0
    assert TC.cap_level(rising, "larger") == 30.0
    assert TC.cap_level(falling, "mean") == 20.0
    assert TC.cap_level(falling, "last") == 10.0
    assert TC.cap_level(falling, "larger") == 20.0       # the mean, when the newest week fell
    # unknown values are skipped, as for the mean
    assert TC.cap_level([4, float("nan"), 8, None], "last") == 8.0
    assert TC.cap_level([5], "larger") == 5.0


def test_delawares_jump_raises_the_limit_on_the_larger_level():
    de = [9, 8, 13, 48]          # Delaware, weeks ending 2026-10-10 to 2026-10-31
    assert TC.cap_level(de, "mean") == 23.0
    assert TC.limit_for(10, de, level="mean") == 230.0
    assert TC.limit_for(10, de, level="last") == 480.0
    assert TC.limit_for(10, de, level="larger") == 480.0


@pytest.mark.parametrize("level", TC.LEVELS)
def test_zero_or_unknown_level_means_no_cap_on_every_level(level):
    assert math.isnan(TC.limit_for(10, [0, 0, 0], level=level))
    assert math.isnan(TC.limit_for(10, [], level=level))
    assert math.isnan(TC.limit_for(10, [float("nan")], level=level))
    assert math.isnan(TC.limit_for(TC.CAP_PRODUCTION, [8, 13, 48], level=level))


def test_a_last_week_of_zero_means_no_cap_on_last_only():
    assert math.isnan(TC.limit_for(10, [6, 3, 0], level="last"))
    assert TC.limit_for(10, [6, 3, 0], level="mean") == 30.0
    assert TC.limit_for(10, [6, 3, 0], level="larger") == 30.0


def test_unknown_levels_and_choices_are_refused():
    with pytest.raises(ValueError):
        TC.cap_level([1, 2, 3], "median")
    with pytest.raises(ValueError):
        TC.limit_for(10, [1, 2, 3], level="larger_groundhog")   # a choice, not a level
    with pytest.raises(ValueError):
        TC.member_levels("max")


def test_member_levels_give_each_member_its_level():
    assert TC.member_levels() == {"pf": "mean", "analogue": "mean"}
    assert TC.member_levels("larger") == {"pf": "larger", "analogue": "larger"}
    assert TC.member_levels("larger_groundhog") == {"pf": "mean", "analogue": "larger"}
    assert set(TC.LEVEL_CHOICES) >= set(TC.LEVELS)
    for choice in TC.LEVEL_CHOICES:
        assert set(TC.member_levels(choice).values()) <= set(TC.LEVELS)


def _de_rows(med=100.0, spread=0.6):
    """Delaware's four horizons as hub rows, the 97.5% quantile well above
    230 and below 480."""
    rows = []
    for h in TC.HORIZONS:
        for level, v in _block(med, spread).items():
            rows.append({"target": TC.TARGET, "output_type": "quantile",
                         "location": "10", "horizon": h,
                         "output_type_id": level, "value": float(round(v))})
    return rows


@pytest.mark.parametrize("mode", TC.MODES)
def test_the_larger_level_spares_a_block_the_mean_would_cut(mode):
    de = [9, 8, 13, 48]
    rows = _de_rows()
    top = max(r["value"] for r in rows if r["output_type_id"] == 0.975)
    assert 230 < top < 480
    on_mean, cells_mean = TC.cap_rows(rows, {"10": TC.limit_for(10, de)}, mode=mode)
    on_larger, cells_larger = TC.cap_rows(
        rows, {"10": TC.limit_for(10, de, level="larger")}, mode=mode)
    assert cells_mean > 0 and cells_larger == 0
    assert on_larger == rows
    assert max(r["value"] for r in on_mean if r["output_type_id"] == 0.975) <= 230.5
    # the median and the lower half are untouched either way
    for a, b in zip(on_mean, rows):
        if a["output_type_id"] <= 0.5:
            assert a["value"] == b["value"]


# ------------------------------------------- the record of what it did

def _hub_rows(blocks: dict) -> list:
    """Hub rows from {(location, horizon): {level: value}}."""
    return [{"location": f, "horizon": h, "target": TC.TARGET,
             "output_type": "quantile", "output_type_id": q, "value": v}
            for (f, h), b in blocks.items() for q, v in b.items()]


def _three(med, top) -> dict:
    return {0.025: med / 4, 0.5: med, 0.975: top}


#: Delaware (10) as the 2026-11-07 round's run had it: a level of 23, so a
#: limit of 230 at 10 times, and a horizon-3 median of 225; Idaho (16) with
#: room to spare; Alaska (02) never over its limit
ROUND = {("10", 0): _three(77, 260), ("10", 3): _three(225, 1405),
         ("16", 0): _three(40, 192), ("16", 3): _three(100, 900),
         ("02", 0): _three(10, 60), ("02", 3): _three(12, 90)}
LEVEL = {"10": 23.0, "16": 30.0, "02": 40.0}
LIMIT = {f: 10 * v for f, v in LEVEL.items()}


def test_the_record_says_which_horizon_set_the_exponent_and_how_hard():
    got = TC.cap_record(_hub_rows(ROUND), LIMIT, LEVEL, "shrink")
    assert got["10"] == {"level": 23.0, "limit": 230.0, "k": 0.012,
                         "horizon": 3, "flags": {"thin_upper": [3]}}
    k = math.log(300 / 100) / math.log(900 / 100)
    assert got["16"] == {"level": 30.0, "limit": 300.0, "k": round(k, 4),
                         "horizon": 3, "flags": {}}
    assert got["02"] == {"level": 40.0, "limit": 400.0, "k": 1.0,
                         "horizon": None, "flags": {}}


def test_delaware_on_2026_11_07():
    """The run's own medians and 97.5% levels: horizons 2 and 3 are thin,
    and horizon 3 sets the exponent every horizon takes."""
    rows = _hub_rows({("10", 0): _three(77, 250), ("10", 1): _three(109, 472),
                      ("10", 2): _three(156, 802),
                      ("10", 3): _three(225, 1334)})
    assert TC.cap_record(rows, LIMIT, LEVEL, "shrink")["10"] == {
        "level": 23.0, "limit": 230.0, "k": 0.0123, "horizon": 3,
        "flags": {"thin_upper": [2, 3]}}
    out, _ = TC.cap_rows(rows, LIMIT, mode="shrink")
    assert [r["value"] for r in out if r["output_type_id"] == 0.975] == [
        78, 111, 159, 230]


def test_a_location_is_thin_under_three_tenths():
    """The mark's level, just under it and just over."""
    for k, thin in ((0.29, True), (0.31, False)):
        q = 100 * math.exp(math.log(3) / k)
        rec = TC.cap_record(_hub_rows({("16", 0): _three(100, q)}), LIMIT,
                            LEVEL, "shrink")["16"]
        assert rec["k"] == pytest.approx(k, abs=1e-4)
        assert ("thin_upper" in rec["flags"]) == thin


def test_the_recorded_exponent_is_the_one_the_rows_took():
    """The record and the files cannot disagree: each level above the
    median is the median times its ratio to the power the record gives."""
    rows = _hub_rows(ROUND)
    ks = TC.exponents(rows, LIMIT)
    out, _ = TC.cap_rows(rows, LIMIT, mode="shrink")
    for was, now in zip(rows, out):
        k = ks[was["location"]][0]
        med = ROUND[was["location"], was["horizon"]][0.5]
        if was["output_type_id"] == 0.975 and k < 1:
            assert now["value"] == round(med * (was["value"] / med) ** k)
        else:
            assert now["value"] == was["value"]


def test_the_record_changes_no_row():
    rows = _hub_rows(ROUND)
    before = [dict(r) for r in rows]
    TC.cap_record(rows, LIMIT, LEVEL, "shrink")
    assert rows == before


def test_a_median_at_or_over_the_limit_is_marked_with_its_horizon():
    """One admission over the limit, the exponent asked of that horizon
    jumps back to 1: the shrink form leaves it alone, over the limit."""
    for med in (230, 231):
        rows = _hub_rows({("10", 0): _three(77, 90),
                          ("10", 3): _three(med, 1405)})
        got = TC.cap_record(rows, LIMIT, LEVEL, "shrink")["10"]
        assert got["k"] == 1.0 and got["horizon"] is None
        assert got["flags"] == {"median_over_limit": [3]}
        assert TC.cap_rows(rows, LIMIT, mode="shrink")[0] == rows
    # over the limit, with a 97.5% that is not: nothing to say
    rows = _hub_rows({("10", 3): _three(200, 230)})
    assert TC.cap_record(rows, LIMIT, LEVEL, "shrink")["10"]["flags"] == {}


def test_a_median_of_zero_is_marked_only_where_the_cap_was_needed():
    rows = _hub_rows({("10", 1): _three(0, 300), ("10", 2): _three(0, 100)})
    got = TC.cap_record(rows, LIMIT, LEVEL, "shrink")["10"]
    assert got["flags"] == {"median_not_positive": [1]}
    # the clip form clips it like any other
    assert TC.cap_record(rows, LIMIT, LEVEL, "clip")["10"]["flags"] == {}


@pytest.mark.parametrize("level,recorded", [(0.0, 0.0),
                                            (float("nan"), None)])
def test_a_location_without_a_level_is_marked_and_has_no_limit(level,
                                                               recorded):
    got = TC.cap_record(_hub_rows(ROUND), {**LIMIT, "02": float("nan")},
                        {**LEVEL, "02": level}, "shrink")["02"]
    assert got == {"level": recorded, "limit": None, "k": 1.0,
                   "horizon": None, "flags": {"no_level": []}}
    words = TC.flag_notes(got, "shrink")["no_level"]
    assert ("level is 0" in words) == (level == 0.0)


def test_the_clip_form_records_no_exponent():
    got = TC.cap_record(_hub_rows(ROUND), LIMIT, LEVEL, "clip")
    assert got["10"] == {"level": 23.0, "limit": 230.0, "k": None,
                         "horizon": None, "flags": {"thin_upper": [3]}}
    over = TC.cap_record(_hub_rows({("10", 3): _three(300, 900)}), LIMIT,
                         LEVEL, "clip")["10"]
    assert "set to the median" in TC.flag_notes(over, "clip")[
        "median_over_limit"]
    with pytest.raises(ValueError):
        TC.cap_record([], {}, {}, "squeeze")


def test_only_the_hub_targets_quantiles_are_recorded():
    rows = _hub_rows({("10", 3): _three(20, 40)})
    rows += [{**rows[0], "target": "wk flu hosp rate change",
              "output_type": "pmf", "output_type_id": "stable",
              "location": "44"}]
    assert set(TC.cap_record(rows, LIMIT, LEVEL)) == {"10"}


def test_the_marks_read_as_sentences():
    rec = TC.cap_record(_hub_rows(ROUND), LIMIT, LEVEL, "shrink")["10"]
    assert TC.flag_notes(rec, "shrink") == {"thin_upper":
        "the limit of 230 cuts most of the range above horizon 3's "
        "median; the exponent, 0.012, narrows every horizon"}
    rec = {"level": 2.3, "limit": 23.3333, "k": 1.0, "horizon": None,
           "flags": {"median_not_positive": [1],
                     "median_over_limit": [0, 2, 3]}}
    got = TC.flag_notes(rec, "shrink")
    assert list(got) == ["median_over_limit", "median_not_positive"]
    assert got["median_over_limit"] == (
        "the medians of horizons 0, 2 and 3 are at or over the limit of "
        "23.3, so the levels above stay at or over it")
    assert got["median_not_positive"] == (
        "horizon 1's median is 0, which an exponent cannot narrow, so the "
        "levels above stay over the limit of 23.3")
    assert TC.flag_notes({"flags": {}}) == {}


# ------------------------------- the shrink exponent's floor (tail_floor)

def _values(rows, loc, h) -> dict:
    return {r["output_type_id"]: r["value"] for r in rows
            if (r["location"], r["horizon"]) == (loc, h)}


def test_no_floor_is_the_registered_form():
    """0 is the default; what the default does is every test above's."""
    assert TC.FLOOR_PRODUCTION == 0.0
    rows = _hub_rows({**ROUND, ("30", 2): _three(500, 900)})
    lim = {**LIMIT, "30": 300.0}
    for mode in TC.MODES:
        assert TC.cap_rows(rows, lim, mode=mode, floor=0.0) \
            == TC.cap_rows(rows, lim, mode=mode)
        assert TC.cap_record(rows, lim, {**LEVEL, "30": 30.0}, mode,
                             floor=0.0) \
            == TC.cap_record(rows, lim, {**LEVEL, "30": 30.0}, mode)


def test_a_floor_keeps_delawares_upper_range():
    """Its horizon 3 needs 0.012. Held at 0.4, every horizon keeps a range
    and horizon 3 stays over the limit; the other states do not move."""
    rows = _hub_rows(ROUND)
    free, _ = TC.cap_rows(rows, LIMIT, mode="shrink")
    held, _ = TC.cap_rows(rows, LIMIT, mode="shrink", floor=0.4)
    assert _values(free, "10", 0) == {0.025: 77 / 4, 0.5: 77, 0.975: 78}
    assert _values(held, "10", 0)[0.975] == round(77 * (260 / 77) ** 0.4)
    assert _values(held, "10", 3)[0.975] == round(225 * (1405 / 225) ** 0.4)
    assert _values(held, "10", 3)[0.975] > 230
    for loc in ("16", "02"):
        for h in (0, 3):
            assert _values(held, loc, h) == _values(free, loc, h)
    got = TC.cap_record(rows, LIMIT, LEVEL, "shrink", floor=0.4)
    assert got["10"] == {"level": 23.0, "limit": 230.0, "k": 0.4,
                         "horizon": 3, "flags": {"floor_bound": [3]}}
    assert got["16"]["flags"] == {} and got["02"]["k"] == 1.0
    assert TC.flag_notes(got["10"], "shrink") == {"floor_bound":
        "the exponent is the smallest allowed, 0.4, so the 97.5% level of "
        "horizon 3 stays at or over the limit of 230"}


def test_the_exponent_no_longer_jumps_as_the_median_passes_the_limit():
    """One admission under the limit, at it and over it: held at 0.3 each
    time, where it was 0.002, then 1 and 1. Never clipped to the median."""
    tops = []
    for med in (229, 230, 231):
        rows = _hub_rows({("10", 0): _three(77, 260),
                          ("10", 3): _three(med, 1405)})
        assert TC.exponents(rows, LIMIT, 0.3)["10"][0] == 0.3
        out, _ = TC.cap_rows(rows, LIMIT, mode="shrink", floor=0.3)
        v = _values(out, "10", 3)
        assert v[0.5] == med < v[0.975] == round(med * (1405 / med) ** 0.3)
        assert _values(out, "10", 0)[0.975] == round(77 * (260 / 77) ** 0.3)
        tops.append(v[0.975])
        flags = TC.cap_record(rows, LIMIT, LEVEL, "shrink",
                              floor=0.3)["10"]["flags"]
        assert flags["floor_bound"] == [3] and "thin_upper" not in flags
        assert ("median_over_limit" in flags) == (med >= 230)
    assert tops == sorted(tops) and tops[-1] - tops[0] <= 3


def test_a_block_that_ends_at_the_limit_asks_nothing_of_a_floor():
    """Median and 97.5% level both at the limit: over nothing."""
    rows = _hub_rows({("10", 0): _three(77, 200),
                      ("10", 3): _three(230, 230)})
    assert TC.exponents(rows, LIMIT, 0.3)["10"] == (1.0, None)
    assert TC.cap_record(rows, LIMIT, LEVEL, "shrink",
                         floor=0.3)["10"]["flags"] == {}


def test_a_floor_under_the_thin_mark_leaves_it_marked():
    """On both sides of the limit: the files are nearly the same."""
    for med, over in ((229, {}), (231, {"median_over_limit": [3]})):
        got = TC.cap_record(
            _hub_rows({("10", 0): _three(77, 260), ("10", 3): _three(med, 1405)}),
            LIMIT, LEVEL, "shrink", floor=0.125)["10"]
        assert got["k"] == 0.125
        assert got["flags"] == {"thin_upper": [3], "floor_bound": [3], **over}
        said = TC.flag_notes(got, "shrink")
        assert "narrows every horizon" in said["thin_upper"]
        assert "smallest allowed, 0.125, so" in said["floor_bound"]
    # the floor's sentence says where the levels end, so this one does not
    assert said["median_over_limit"] == ("horizon 3's median is at or over "
                                         "the limit of 230")


def test_the_floors_words_name_each_horizon():
    rec = {"limit": 230.0, "k": 0.3, "flags": {"floor_bound": [1, 2, 3]}}
    assert TC.flag_notes(rec, "shrink") == {"floor_bound":
        "the exponent is the smallest allowed, 0.3, so the 97.5% levels of "
        "horizons 1, 2 and 3 stay at or over the limit of 230"}
    assert TC.flag_notes({**rec, "k": None}, "shrink")["floor_bound"] \
        .startswith("the exponent is the smallest allowed, so")


def test_a_floor_asks_nothing_where_nothing_is_over_the_limit():
    """A median over the limit whose 97.5% is too, or neither: only the
    first needs it. A median of 0 and the clip form have no exponent."""
    rows = _hub_rows({("10", 0): _three(20, 40), ("16", 0): _three(0, 900),
                      ("02", 0): _three(500, 500)})
    ks = TC.exponents(rows, LIMIT, 0.3)
    assert {f: k for f, (k, _h) in ks.items()} == {"10": 1.0, "16": 1.0,
                                                   "02": 0.3}
    assert TC.cap_rows(rows, LIMIT, mode="shrink", floor=0.3)[0] == rows
    rows = _hub_rows(ROUND)
    assert TC.cap_rows(rows, LIMIT, mode="clip", floor=0.4) \
        == TC.cap_rows(rows, LIMIT, mode="clip")
    assert TC.cap_record(rows, LIMIT, LEVEL, "clip", floor=0.4) \
        == TC.cap_record(rows, LIMIT, LEVEL, "clip")
    # a floor of 1 is no shrink at all, so no horizon set it
    assert TC.cap_rows(rows, LIMIT, mode="shrink", floor=1.0) == (rows, 0)
    got = TC.cap_record(rows, LIMIT, LEVEL, "shrink", floor=1.0)["10"]
    assert (got["k"], got["horizon"]) == (1.0, None)

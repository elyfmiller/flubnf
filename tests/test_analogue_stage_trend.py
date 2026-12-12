"""The Groundhog's stage and trend weights (RESEARCH, the base screen,
docs/team/model-groundhog-base-screen-2026-12): off by default, and then
the shipped forecast exactly; on, they weight both pools inside each class,
under the effective-donor floor."""
from datetime import date, timedelta
import math
import random
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from flubnf import analogue as AN

LEVELS = (0.025, 0.25, 0.5, 0.75, 0.975)
ASOF = date(2026, 12, 12)


def _bank(locations, seasons, growth_by_loc, seed):
    """Weekly series per location and season, each growing by its own
    factor: a rising location is early in its season (a small share of its
    total) and a falling one late."""
    rng = random.Random(seed)
    bank = {}
    for s in seasons:
        for loc in locations:
            d = date(s, 8, 1)
            d += timedelta(days=(5 - d.weekday()) % 7)      # a Saturday
            v = 50.0
            for _ in range(52):
                v = max(v * growth_by_loc[loc] * (1 + rng.uniform(-0.05, 0.05)), 1.0)
                bank[(loc, d)] = v
                d += timedelta(days=7)
    return bank


BANK = _bank(["A", "B", "C", "D", "E", "F"], range(2016, 2026),
             {"A": 1.15, "B": 0.95, "C": 0.95, "D": 1.0, "E": 1.0, "F": 1.0},
             seed=20261203)
AUX = _bank(["a", "b", "c", "d"], range(2012, 2026),
            {"a": 1.2, "b": 0.9, "c": 0.9, "d": 1.0}, seed=7)
SHIPPED = dict(own_share=AN.SHIPPED_OWN_SHARE,
               anchor_weight=AN.SHIPPED_ANCHOR_WEIGHT,
               kernel_sd=AN.SHIPPED_KERNEL_SD, ess_floor=AN.SHIPPED_ESS_FLOOR)
EW, SE = AN.epiweek(ASOF), AN.season_of(ASOF)


def _splice():
    return AN.DonorSplice(pools=(AN.AuxPool(bank=AUX, weight=0.5, shrink=None,
                                            label="aux"),))


def _featured(bank, span, local, t_stage, t_trend, **kw):
    """By hand: the selection's ratios, locations, anchors and the stage
    and trend factor (keep, f)."""
    r, locs, v0, dts = AN.keyed_ratios(bank, EW, SE, 2, with_anchor=True,
                                       with_dates=True, **kw)
    st, tr = AN.donor_stage_trend(bank, locs, dts, v0,
                                  AN.season_totals(bank, span))
    keep, f = AN.stage_trend_factor(local, st, tr, t_stage, t_trend)
    return r[keep], locs[keep], v0[keep], f[keep]


def test_the_weights_are_off_by_default_and_validated():
    assert AN.SHIPPED_STAGE_SD == 0 and AN.SHIPPED_TREND_SD == 0
    lp = AN.LocalPooling()
    assert lp.stage_sd == 0 and lp.trend_sd == 0
    for bad in (-0.1, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            AN.LocalPooling(stage_sd=bad)
        with pytest.raises(ValueError):
            AN.LocalPooling(trend_sd=bad)


def test_off_or_unreadable_the_forecast_is_the_shipped_one():
    sp = _splice()
    tgt = {"expected_total": 5000.0, "trend": 0.2}
    base = {}
    for loc in ("A", "B"):
        base[loc] = AN.forecast(100.0, ASOF, 2, BANK, LEVELS, splice=sp,
                                local=AN.LocalPooling(**SHIPPED), location=loc)
        got = AN.forecast(100.0, ASOF, 2, BANK, LEVELS, splice=sp,
                          local=AN.LocalPooling(**SHIPPED), location=loc,
                          target=tgt)
        assert got == base[loc]
    # on, with nothing of the target readable: the shipped forecast too
    on = AN.LocalPooling(**SHIPPED, stage_sd=0.5, trend_sd=0.1)
    for t in (None, {}, {"expected_total": None, "trend": None},
              {"expected_total": 0.0, "trend": float("nan")}):
        assert AN.forecast(100.0, ASOF, 2, BANK, LEVELS, splice=sp, local=on,
                           location="A", target=t) == base["A"]
    # a stage target with only the trend weight on reads nothing
    trend_only = AN.LocalPooling(**SHIPPED, trend_sd=0.1)
    assert AN.forecast(100.0, ASOF, 2, BANK, LEVELS, splice=sp,
                       local=trend_only, location="A",
                       target={"expected_total": 5000.0}) == base["A"]


def test_season_totals_need_the_span():
    d0 = date(2020, 8, 1)
    bank = {("X", d0 + timedelta(days=7 * i)): 2.0 for i in range(40)}
    bank.update({("Y", d0 + timedelta(days=7 * i)): 3.0 for i in range(10)})
    s = AN.season_of(d0)
    assert AN.season_totals(bank, 35) == {("X", s): 80.0}
    assert AN.season_totals(bank, 10) == {("X", s): 80.0, ("Y", s): 30.0}


def test_a_donors_stage_and_trend():
    d = date(2021, 1, 2)
    back = d - timedelta(days=21)
    assert AN.season_of(back) == AN.season_of(d)
    bank = {("X", back): 10.0, ("X", d): 80.0}
    totals = {("X", AN.season_of(d)): 1000.0}
    st, tr = AN.donor_stage_trend(bank, np.array(["X", "X"], dtype=object),
                                  np.array([d, back], dtype=object),
                                  np.array([80.0, 10.0]), totals)
    assert st[0] == pytest.approx(math.log(0.08))
    assert tr[0] == pytest.approx(math.log(8.0) / AN.TREND_WEEKS)
    assert st[1] == pytest.approx(math.log(0.01))
    assert math.isnan(tr[1])                     # nothing three weeks before
    st2, _ = AN.donor_stage_trend(bank, np.array(["X"], dtype=object),
                                  np.array([d], dtype=object),
                                  np.array([80.0]), {})
    assert math.isnan(st2[0])                    # no total, no stage


def test_the_factor_and_the_unreadable_donor_rule():
    n = AN.MIN_DONORS + 10
    stage = np.full(n, -4.0)
    trend = np.linspace(-0.2, 0.2, n)
    trend[:5] = np.nan
    lp = AN.LocalPooling(trend_sd=0.1)
    keep, f = AN.stage_trend_factor(lp, stage, trend, None, 0.0)
    assert keep.sum() == n - 5 and not keep[:5].any()
    assert f[keep] == pytest.approx(np.exp(-0.5 * (trend[keep] / 0.1) ** 2))
    # the stage weight is off (width 0): a target stage changes nothing
    keep2, f2 = AN.stage_trend_factor(lp, stage, trend, -1.0, 0.0)
    assert np.array_equal(keep, keep2) and np.allclose(f, f2)
    # fewer than MIN_DONORS readable: all stay, unweighted by the trend
    trend[: n - AN.MIN_DONORS + 1] = np.nan
    assert AN.stage_trend_factor(lp, stage, trend, None, 0.0) == (None, None)
    # both on: the factors multiply; no target value, no weight
    both = AN.LocalPooling(stage_sd=0.5, trend_sd=0.1)
    st = np.linspace(-6.0, -2.0, n)
    tr = np.linspace(-0.2, 0.2, n)
    k3, f3 = AN.stage_trend_factor(both, st, tr, -4.0, 0.0)
    assert k3.all()
    assert f3 == pytest.approx(np.exp(-0.5 * ((st + 4.0) / 0.5) ** 2)
                               * np.exp(-0.5 * (tr / 0.1) ** 2))
    assert AN.stage_trend_factor(both, st, tr, None, None) == (None, None)


def test_the_factor_keeps_the_class_shares_and_the_guard():
    locs = np.array(["A"] * 3 + ["R"] * 40, dtype=object)
    v0 = np.full(43, 100.0)                      # the size kernel reads 1
    ex = np.r_[[1.0, 0.5, 0.1], [1.0] + [1e-6] * 39]
    lp = AN.LocalPooling(**SHIPPED, stage_sd=0.5)
    w = AN.local_weights(locs, "A", lp, anchors=v0, target_anchor=100.0,
                         extra=ex)
    assert w.sum() == pytest.approx(1.0)
    assert w[:3].sum() == pytest.approx(0.5)     # the own share holds
    assert w[0] / w[1] == pytest.approx(2.0)     # a class under the floor: weighted
    assert np.allclose(w[3:], 0.5 / 40)          # one donor carrying 40: uniform


def test_the_admissions_pool_is_the_hand_computation():
    lp = AN.LocalPooling(**SHIPPED, stage_sd=0.5, trend_sd=0.1)
    got = AN.forecast(100.0, ASOF, 2, BANK, LEVELS, local=lp, location="D",
                      target={"expected_total": 4000.0, "trend": 0.05})
    r, locs, v0, f = _featured(BANK, AN.STAGE_SPAN_WEEKS, lp,
                               math.log(100.0 / 4000.0), 0.05)
    wq = AN.weighted_quantile(r, AN.local_weights(
        locs, "D", lp, anchors=v0, target_anchor=100.0, extra=f), LEVELS)
    assert got == pytest.approx({L: 100.0 * wq[L] for L in LEVELS})


def test_a_state_draws_on_donors_at_its_stage_and_trend():
    plain = AN.forecast(100.0, ASOF, 2, BANK, LEVELS, local=AN.LocalPooling(),
                        location="Z")
    tr = AN.LocalPooling(trend_sd=0.02)
    up = AN.forecast(100.0, ASOF, 2, BANK, LEVELS, local=tr, location="Z",
                     target={"trend": math.log(1.15)})
    down = AN.forecast(100.0, ASOF, 2, BANK, LEVELS, local=tr, location="Z",
                       target={"trend": math.log(0.95)})
    assert up[0.5] > 120.0 and down[0.5] < 95.0
    assert up[0.5] > plain[0.5] > down[0.5]
    # the rising location sits early in its season: a small share of it
    st = AN.LocalPooling(stage_sd=0.5)
    early = AN.forecast(100.0, ASOF, 2, BANK, LEVELS, local=st, location="Z",
                        target={"expected_total": 100.0 * math.exp(6.6)})
    late = AN.forecast(100.0, ASOF, 2, BANK, LEVELS, local=st, location="Z",
                       target={"expected_total": 100.0 * math.exp(3.9)})
    assert early[0.5] > 120.0 and early[0.5] > late[0.5]


def test_the_aux_pool_is_weighted_only_when_on():
    sp = _splice()
    pool = sp.pools[0]
    t_trend = math.log(1.2)
    lp = AN.LocalPooling(trend_sd=0.02)
    got = AN.forecast(100.0, ASOF, 2, BANK, LEVELS, splice=sp, local=lp,
                      location="Z", target={"trend": t_trend})
    r, locs, v0, f = _featured(BANK, AN.STAGE_SPAN_WEEKS, lp, None, t_trend)
    qp = AN.weighted_quantile(r, AN.local_weights(
        locs, "Z", lp, anchors=v0, target_anchor=100.0, extra=f), LEVELS)
    ra, _la, _va, fa = _featured(AUX, AN.STAGE_SPAN_WEEKS_AUX, lp, None,
                                 t_trend, exclude_seasons=pool.exclude_seasons)
    qa = AN.weighted_quantile(ra, fa, LEVELS)
    assert got == pytest.approx(
        {L: 100.0 * (0.5 * qp[L] + 0.5 * qa[L]) for L in LEVELS})
    plain = AN.forecast(100.0, ASOF, 2, BANK, LEVELS, splice=sp,
                        local=AN.LocalPooling(), location="Z")
    assert got[0.5] > plain[0.5]                 # its rising site carries it
    # the same floor on the aux pool: a weight concentrated on a few donors
    # gives way to uniform weights over the kept donors
    g = AN.LocalPooling(trend_sd=0.001, ess_floor=30)
    gg = AN.forecast(100.0, ASOF, 2, BANK, LEVELS, splice=sp, local=g,
                     location="Z", target={"trend": t_trend})
    r, _l, _v, f = _featured(BANK, AN.STAGE_SPAN_WEEKS, g, None, t_trend)
    ra, _la, _va, fa = _featured(AUX, AN.STAGE_SPAN_WEEKS_AUX, g, None,
                                 t_trend, exclude_seasons=pool.exclude_seasons)
    wn = fa / fa.sum()
    assert 1.0 / (wn ** 2).sum() < 30 <= ra.size
    qp = AN.weighted_quantile(r, np.ones(r.size), LEVELS)
    qa = AN.weighted_quantile(ra, np.ones(ra.size), LEVELS)
    assert gg == pytest.approx(
        {L: 100.0 * (0.5 * qp[L] + 0.5 * qa[L]) for L in LEVELS})


# --- the engine ---------------------------------------------------------------

LOCATIONS_CSV = """abbreviation,location,location_name
US,US,US
TX,48,Texas
NY,36,New York
GA,13,Georgia
"""


def test_the_knobs_reach_the_engine_and_the_record(tmp_path, monkeypatch):
    from app.core import knobs as K, runs
    from app.core.engines import analogue as eng
    csv = tmp_path / "locations.csv"
    csv.write_text(LOCATIONS_CSV, encoding="utf-8")
    monkeypatch.setattr(eng, "LOCATIONS", csv)
    extra = K.write_extra({"groundhog.stage_sd": 0.5, "groundhog.trend_sd": 0.1},
                          {"local_pools": eng.shipped_local_pools()})
    cfg = eng.effective_local_pools(extra)
    assert cfg == {**eng.SHIPPED_LOCAL_POOLS, "stage_sd": 0.5, "trend_sd": 0.1}
    lp = eng.local_args(SimpleNamespace(extra=extra))
    assert (lp.stage_sd, lp.trend_sd, lp.own_share) == (0.5, 0.1, 0.5)
    assert runs.local_pools_label(extra).endswith(
        "size-matched donors, stage-matched donors s=0.5, "
        "trend-matched donors s=0.1")
    # 0 is off: the shipped form, as is a record without the knobs
    off = {"local_pools": eng.shipped_local_pools(),
           "knobs": {"groundhog.stage_sd": 0, "groundhog.trend_sd": 0}}
    assert eng.effective_local_pools(off) == eng.SHIPPED_LOCAL_POOLS
    shipped = eng.local_args(SimpleNamespace(
        extra={"local_pools": eng.shipped_local_pools()}))
    assert shipped.stage_sd == 0 and shipped.trend_sd == 0
    # the knob table reads what the engine ran
    rows = {r["key"]: r for r in K.effective(
        {"engine": "analogue", "forecast_date": "2026-11-28", "extra": extra})}
    assert rows["groundhog.stage_sd"]["value"] == 0.5
    assert rows["groundhog.stage_sd"]["modified"]
    assert rows["groundhog.trend_sd"]["value"] == 0.1
    rows = {r["key"]: r for r in K.effective(
        {"engine": "analogue", "forecast_date": "2026-11-28",
         "extra": {"local_pools": eng.shipped_local_pools()}})}
    assert rows["groundhog.stage_sd"]["value"] == 0
    assert not rows["groundhog.stage_sd"]["modified"]


def _vintage(tmp_path):
    rows = []
    for loc, base in (("36", 40.0), ("13", 8.0)):
        d = date(2022, 8, 6)
        v = base
        for _ in range(130):
            rows.append({"date": d.isoformat(), "location": loc,
                         "location_name": loc, "value": v})
            v *= 1.02
            d += timedelta(days=7)
    p = tmp_path / "truth.csv"
    pd.DataFrame(rows).to_csv(p, index=False)
    return p


def test_the_walk_reads_the_target_only_when_on(tmp_path, monkeypatch):
    from app.core.engines import analogue as eng
    csv = tmp_path / "locations.csv"
    csv.write_text("abbreviation,location,location_name,population\n"
                   "NY,36,New York,1000000\nGA,13,Georgia,500000\n",
                   encoding="utf-8")
    monkeypatch.setattr(eng, "LOCATIONS", csv)
    truth = _vintage(tmp_path)
    monkeypatch.setattr(eng, "_source", lambda spec: (truth, csv, {}))
    seen = []
    real = AN.forecast

    def spy(*a, **kw):
        seen.append(kw.get("target", "absent"))
        return real(*a, **kw)

    monkeypatch.setattr(AN, "forecast", spy)
    spec = SimpleNamespace(forecast_date="2024-12-28", season_start="2024-08-01",
                           locations=["New York"], weeks_to_drop=0,
                           drop_same_day=False,
                           extra={"local_pools": eng.shipped_local_pools()})
    for _loc, _a, _d, _lag, fc in eng._walk(spec):
        fc(0)
    assert seen == ["absent"]                    # off: the shipped call
    seen.clear()
    spec.extra = {"local_pools": eng.shipped_local_pools(),
                  "knobs": {"groundhog.stage_sd": 0.5}}
    for _loc, anchor, _d, _lag, fc in eng._walk(spec):
        fc(0)
    (tgt,) = seen
    # 2024-12-28 is week 125 of the series; the completed seasons are
    # 2022-23 (weeks 0-51) and 2023-24 (weeks 52-103), the median of two
    # per-capita totals times the population is their mean
    assert anchor == pytest.approx(40.0 * 1.02 ** 125)
    e = 40.0 * (sum(1.02 ** i for i in range(52))
                + sum(1.02 ** i for i in range(52, 104))) / 2
    assert tgt["expected_total"] == pytest.approx(e)
    assert tgt["trend"] == pytest.approx(math.log(1.02))


def test_the_target_without_a_population_or_a_week_three_back():
    from app.core.engines import analogue as eng
    t = pd.DataFrame({"location": ["36"] * 3,
                      "date": pd.to_datetime(["2024-12-14", "2024-12-21",
                                              "2024-12-28"]),
                      "value": [5.0, 6.0, 9.0]})
    locs = pd.DataFrame({"location": ["36"], "location_name": ["New York"]})
    spec = SimpleNamespace(season_start="2024-08-01", forecast_date="2024-12-28")
    got = eng._target_of(t, t, locs, "36", 9.0, pd.Timestamp("2024-12-28"), spec)
    assert got == {"expected_total": None, "trend": None}
    t2 = pd.concat([t, pd.DataFrame({"location": ["36"],
                                     "date": [pd.Timestamp("2024-11-30")],
                                     "value": [0.0]})])
    got = eng._target_of(t2, t2, locs, "36", 9.0, pd.Timestamp("2024-12-21"),
                         spec)
    assert got["trend"] is None                  # a zero three weeks back

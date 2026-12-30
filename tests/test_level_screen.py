"""The level screen's research knobs (docs/team/model-level-screen-2026-12):
the Groundhog's one-sided stage weight (groundhog.stage_side) and the
Oracle's stage-matched donor draw (oracle.stage_sd, oracle.stage_side).
Off, each is the shipped form exactly."""
import csv
import json
import math
from datetime import date, timedelta
from types import SimpleNamespace

import numpy as np
import pytest

from flubnf import analogue as AN
from flubnf import oracle as OR

# ------------------------------------------------------------ the weighted draw


def test_equal_weights_draw_as_the_registered_floor():
    rng = np.random.default_rng(7)
    for n in (1, 2, 30, 37, 251):
        u = rng.random(20_000)
        d0, g0 = OR.donor_index(u, n)
        d1, g1 = OR.weighted_index(u, np.ones(n))
        d2, g2 = OR.weighted_index(u, np.full(n, 0.3))
        assert np.array_equal(d0, d1) and np.array_equal(d0, d2) and g0 == g1 == g2 == 0
    # at a bin's edge the cumulative shares can round across it; equal
    # weights must still be floor(u n)
    u = np.array([0.8333333333333333, 5 / 6, np.nextafter(5 / 6, 0)])
    assert np.array_equal(OR.weighted_index(u, np.ones(6))[0], OR.donor_index(u, 6)[0])


def test_a_zero_weight_is_never_drawn_and_the_shares_follow_the_weights():
    rng = np.random.default_rng(3)
    d, g = OR.weighted_index(rng.random(200_000), np.array([0.0, 1.0, 0.0, 3.0, 0.0]))
    assert set(np.unique(d).tolist()) == {1, 3} and g == 0
    assert abs((d == 3).mean() - 0.75) < 0.005


def test_a_uniform_past_the_last_share_takes_the_last_drawable_donor():
    d, g = OR.weighted_index(np.array([0.2, 1.0]), np.array([1.0, 1.0, 0.0]))
    assert d.tolist() == [0, 1] and g == 1


@pytest.mark.parametrize("bad", [[], [0.0, 0.0], [1.0, -1.0], [1.0, np.nan]])
def test_bad_weights_are_refused(bad):
    with pytest.raises(ValueError):
        OR.weighted_index(np.array([0.5]), np.array(bad, dtype=float))


def _halves(seed=11, na=41, nx=33):
    rng = np.random.default_rng(seed)
    return (rng.random((na, 4)) + 0.5, np.ones(na, bool),
            rng.random((nx, 4)) + 0.5, np.ones(nx, bool), na, nx, rng)


def test_mixture_rows_with_equal_weights_are_the_registered_rows():
    Fa, va, Fx, vx, na, nx, rng = _halves()
    u, v = rng.random(5000), rng.random(5000)
    for wa in (0.0, 0.5, 1.0):
        a = OR.mixture_rows(Fa, va, Fx, vx, u, v, wa, na, nx)
        b = OR.mixture_rows(Fa, va, Fx, vx, u, v, wa, na, nx,
                            p_adm=np.ones(na), p_aux=np.ones(nx))
        assert np.array_equal(a[0], b[0]) and np.array_equal(a[1], b[1])
        assert a[2:] == b[2:]


def test_mixture_rows_follow_each_halfs_weights_and_keep_the_coin():
    Fa, va, Fx, vx, na, nx, rng = _halves()
    u, v = rng.random(4000), rng.random(4000)
    pa, px = np.zeros(na), np.zeros(nx)
    pa[4], px[7] = 1.0, 1.0
    rows, sel, ab, g = OR.mixture_rows(Fa, va, Fx, vx, u, v, 0.5, na, nx,
                                       p_adm=pa, p_aux=px)
    assert np.array_equal(sel, v < 0.5)
    assert (rows[~sel] == Fa[4]).all() and (rows[sel] == Fx[7]).all()
    assert ab == 0 and g == 0
    # one half weighted, the other registered
    rows2, sel2, _, _ = OR.mixture_rows(Fa, va, Fx, vx, u, v, 0.5, na, nx, p_aux=px)
    ref, _, _, _ = OR.mixture_rows(Fa, va, Fx, vx, u, v, 0.5, na, nx)
    assert np.array_equal(rows2[~sel2], ref[~sel2]) and (rows2[sel2] == Fx[7]).all()


def _cell(n=300, seed=5):
    rng = np.random.default_rng(seed)
    x0 = rng.gamma(30.0, 3.0, n)
    return x0, [x0 * np.exp(0.08 * (h + 1)) * rng.lognormal(0, 0.05, n) for h in range(4)]


def _pool(n, seed):
    rng = np.random.default_rng(seed)
    return {"n": n, "rule": 1, "rule_text": "donor",
            "G_mid": OR.GAMMA + rng.normal(0.1, 0.2, (n, 4))}


def test_the_member_draws_as_registered_without_weights_and_refuses_a_bad_length():
    x0, xh = _cell()
    pool, aux = _pool(40, 1), _pool(35, 2)
    T = date(2025, 1, 4)
    a = OR.member_for_cell(x0, xh, pool, T, "39", w=0.25, aux_pool=aux)
    b = OR.member_for_cell(x0, xh, pool, T, "39", w=0.25, aux_pool=aux,
                           p_adm=None, p_aux=None)
    for s in a.q_seed:
        assert np.array_equal(a.q_seed[s], b.q_seed[s])
    c = OR.member_for_cell(x0, xh, pool, T, "39", w=0.25, aux_pool=aux,
                           p_adm=np.ones(40), p_aux=np.ones(35))
    for s in a.q_seed:
        assert np.array_equal(a.q_seed[s], c.q_seed[s])
    with pytest.raises(ValueError, match="one weight per donor"):
        OR.member_for_cell(x0, xh, pool, T, "39", aux_pool=aux, p_adm=np.ones(39))


def test_weights_on_low_growth_donors_lower_the_member():
    x0, xh = _cell()
    pool = _pool(60, 3)
    T = date(2025, 1, 4)
    g = pool["G_mid"].mean(axis=1)
    p = (g < np.median(g)).astype(float)                # the slower half only
    a = OR.member_for_cell(x0, xh, pool, T, "39", w=0.25)
    b = OR.member_for_cell(x0, xh, pool, T, "39", w=0.25, p_adm=p)
    s = OR.SUBMITTED_SEED
    assert (b.q_seed[s][3] < a.q_seed[s][3]).all()      # h4 lower at every level


# --------------------------------------------------- the one-sided stage weight


def test_the_one_sided_weight_reaches_only_donors_below_the_target():
    x = np.linspace(-5.0, -1.0, 40)
    t, nan = -3.0, np.full(40, np.nan)
    both = SimpleNamespace(stage_sd=0.5, trend_sd=0.0, stage_side="both")
    below = SimpleNamespace(stage_sd=0.5, trend_sd=0.0, stage_side="below")
    k1, f1 = AN.stage_trend_factor(both, x, nan, t, None)
    k2, f2 = AN.stage_trend_factor(below, x, nan, t, None)
    assert k1.all() and k2.all()
    assert np.allclose(f1, np.exp(-0.5 * ((x - t) / 0.5) ** 2))
    assert (f2[x >= t] == 1.0).all()
    assert np.array_equal(f2[x < t], f1[x < t])
    # a LocalPooling defaults to both, the base screen's form, and refuses
    # any other side
    assert AN.LocalPooling().stage_side == AN.SHIPPED_STAGE_SIDE == "both"
    with pytest.raises(ValueError, match="stage_side"):
        AN.LocalPooling(stage_sd=0.5, stage_side="above")


def test_the_one_sided_groundhog_is_neither_the_two_sided_nor_the_plain():
    import random
    rng = random.Random(20261205)
    bank = {}
    for s in range(2016, 2026):
        for loc, g in (("A", 1.15), ("B", 0.95), ("C", 0.95), ("D", 1.0),
                       ("E", 1.0), ("F", 1.0)):
            d = date(s, 8, 1)
            d += timedelta(days=(5 - d.weekday()) % 7)
            v = 50.0
            for _ in range(52):
                v = max(v * g * (1 + rng.uniform(-0.05, 0.05)), 1.0)
                bank[(loc, d)] = v
                d += timedelta(days=7)
    asof = date(2026, 12, 12)
    levels = (0.025, 0.25, 0.5, 0.75, 0.975)
    tgt = {"expected_total": 4000.0, "trend": None}
    both = AN.forecast(100.0, asof, 2, bank, levels, location="C",
                       local=AN.LocalPooling(stage_sd=0.5), target=tgt)
    below = AN.forecast(100.0, asof, 2, bank, levels, location="C",
                        local=AN.LocalPooling(stage_sd=0.5, stage_side="below"),
                        target=tgt)
    plain = AN.forecast(100.0, asof, 2, bank, levels, location="C",
                        local=AN.LocalPooling())
    assert below != both and below != plain


LOCATIONS_CSV = """abbreviation,location,location_name
US,US,US
TX,48,Texas
NY,36,New York
"""


def test_the_groundhog_side_reaches_the_engine_only_beside_a_width(tmp_path, monkeypatch):
    from app.core import knobs as K, runs
    from app.core.engines import analogue as eng
    loc = tmp_path / "locations.csv"
    loc.write_text(LOCATIONS_CSV, encoding="utf-8")
    monkeypatch.setattr(eng, "LOCATIONS", loc)
    extra = K.write_extra({"groundhog.stage_sd": 0.5, "groundhog.stage_side": "below"},
                          {"local_pools": eng.shipped_local_pools()})
    cfg = eng.effective_local_pools(extra)
    assert cfg == {**eng.SHIPPED_LOCAL_POOLS, "stage_sd": 0.5, "stage_side": "below"}
    lp = eng.local_args(SimpleNamespace(extra=extra))
    assert (lp.stage_sd, lp.stage_side) == (0.5, "below")
    assert runs.local_pools_label(extra).endswith("stage-matched donors s=0.5 (below only)")
    rows = {r["key"]: r for r in K.effective(
        {"engine": "analogue", "forecast_date": "2026-11-28", "extra": extra})}
    assert rows["groundhog.stage_side"]["value"] == "below"
    assert rows["groundhog.stage_side"]["modified"]
    # without a width the side is not kept, and the run is the shipped form
    alone = K.write_extra({"groundhog.stage_side": "below"},
                          {"local_pools": eng.shipped_local_pools()})
    assert eng.effective_local_pools(alone) == eng.SHIPPED_LOCAL_POOLS
    assert eng.local_args(SimpleNamespace(extra=alone)).stage_side == "both"
    with pytest.raises(ValueError, match="stage_side"):
        eng.effective_local_pools({"local_pools": {"stage_sd": 0.5, "stage_side": "up"}})


def test_the_three_knobs_are_registered_off():
    from app.core import knobs as K
    assert OR.SHIPPED_STAGE_SD == 0.0
    sd, side, gside = (K.BY_KEY[k] for k in ("oracle.stage_sd", "oracle.stage_side",
                                             "groundhog.stage_side"))
    assert sd.default == 0.0 and sd.stage == "step" and sd.affects == K.PF_ONLY
    assert side.default == gside.default == "both"
    assert side.choices == gside.choices == AN.STAGE_SIDES
    assert side.stage == "step" and gside.stage == "groundhog"
    assert K.step_values({"knobs": {"oracle.stage_sd": 1.0, "oracle.stage_side": "below",
                                    "groundhog.stage_side": "below"}}) == {
        "oracle.stage_sd": 1.0, "oracle.stage_side": "below"}


# ------------------------------------------------------- the Oracle's week


ASOF = "2098-01-04"                                        # a Saturday
FIPS = {"Ohio": "39", "Utah": "49", "California": "06", "Texas": "48"}


def _saturdays(first, last):
    d = first
    while d.weekday() != 5:
        d += timedelta(days=1)
    out = []
    while d <= last:
        out.append(d)
        d += timedelta(days=7)
    return out


@pytest.fixture
def week(tmp_path, monkeypatch):
    """A tiny hub (two donor seasons and the target season) and a synthetic
    FluSurv-NET bank, the step pointed at them (app/tests/test_oracle_step.py's
    form)."""
    from flubnf import bank as BK
    from flubnf import oracle_mix as MX
    from app.core import oracle as OM
    loc = tmp_path / "locations.csv"
    with open(loc, "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["location", "abbreviation", "location_name", "population"])
        for name, f in FIPS.items():
            w.writerow([f, name[:2].upper(), name, 5_000_000])
        w.writerow(["US", "US", "US", 330_000_000])
    T = date.fromisoformat(ASOF)
    vf = tmp_path / f"target-hospital-admissions_{ASOF}.csv"
    with open(vf, "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["date", "location", "location_name", "value"])
        for i, d in enumerate(_saturdays(date(2095, 8, 1), T)):
            for j, (name, f) in enumerate(list(FIPS.items()) + [("US", "US")]):
                v = 80.0 + 50.0 * np.sin(2 * np.pi * (i + 6 * j) / 52.0) + 3 * j
                w.writerow([d.isoformat(), f, name, round(v, 3)])
    b = {}
    for i, d in enumerate(_saturdays(date(2095, 8, 1), T)):
        for j, site in enumerate(("ca", "co", "network_all")):
            b[(site, d)] = round(1.9 + 0.8 * np.sin(2 * np.pi * (i + 5 * j) / 52.0)
                                 + 0.05 * ((i * 7 + j) % 5), 4)
    man = {"stream": "flusurv", "digest": BK.digest(b), "cells": len(b)}
    monkeypatch.setattr(MX, "read_bank", lambda banks_dir=None: (b, man))
    monkeypatch.setattr(OM, "LOCATIONS", loc)
    monkeypatch.setattr(OM, "vintage_path", lambda d: vf)
    return OM


def _samples(locs=("Ohio", "Utah", "US"), n=400, seed=1):
    from app.core import horizons as hz
    rng = np.random.default_rng(seed)
    out = {}
    for loc in locs:
        x0 = rng.gamma(30.0, 3.0, n)
        out[loc] = {hz.ORIGIN: x0.tolist(),
                    **{h: (x0 * np.exp(0.08 * (int(h) + 1))
                           * rng.lognormal(0, 0.05, n)).tolist() for h in hz.HORIZONS}}
    return out


def _knobs(**kv):
    return {"knobs": {f"oracle.{k}": v for k, v in kv.items()}}


def test_off_the_week_is_the_shipped_week_and_records_nothing_new(week, tmp_path):
    raw = _samples()
    a, pa = week.apply_week(raw, ASOF, tmp_path / "a")
    b, pb = week.apply_week(raw, ASOF, tmp_path / "b", extra=_knobs(stage_sd=0.0))
    c, pc = week.apply_week(raw, ASOF, tmp_path / "c", extra=_knobs(stage_side="below"))
    assert a == b == c
    for p in (pa, pb, pc):
        assert all("stage_draw" not in e for e in p["locations"].values())


def test_on_the_draw_is_weighted_and_recorded(week, tmp_path):
    raw = _samples()
    a, _ = week.apply_week(raw, ASOF, tmp_path / "a")
    b, pb = week.apply_week(raw, ASOF, tmp_path / "b", extra=_knobs(stage_sd=2.0))
    c, pc = week.apply_week(raw, ASOF, tmp_path / "c",
                            extra=_knobs(stage_sd=2.0, stage_side="below"))
    assert a != b and b != c
    for loc in ("Ohio", "Utah", "US"):
        rec = pb["locations"][loc]["stage_draw"]
        assert rec["sd"] == 2.0 and rec["side"] == "both"
        assert rec["t_stage"] is not None and math.isfinite(rec["t_stage"])
        for half in ("adm", "aux"):
            assert rec[half]["n"] >= rec[half]["kept"] >= AN.MIN_DONORS
        assert pc["locations"][loc]["stage_draw"]["side"] == "below"


def test_the_stage_inputs_are_the_hand_computation(week, tmp_path):
    from flubnf import oracle_bank as OB
    from flubnf import oracle_mix as MX
    from flubnf import sihrs_priors as SP
    import pandas as pd
    T = date.fromisoformat(ASOF)
    vf = week.vintage_path(ASOF)
    pops = OB.load_populations(week.LOCATIONS)
    built = OB.build_pool(ASOF, vf, pops, tmp_path / "bank", built_utc="")
    pool, vb = built["pool"], built["vintage"]
    mix = MX.build_week(ASOF, vb.count_bank, out_dir=None)
    got = week._stage_inputs(vb, pool, mix["pool"], None, pops, T)
    # one admissions donor by hand
    i = 0
    loc, wk, s = str(pool["loc"][i]), date.fromisoformat(str(pool["week"][i])), int(pool["season"][i])
    tot = sum(v for (l, d), v in vb.count_bank.items() if l == loc and AN.season_of(d) == s)
    assert got["adm"][i] == pytest.approx(math.log(vb.count_bank[(loc, wk)] / tot))
    # one FluSurv-NET donor by hand
    bank = MX.read_bank()[0]
    ap = mix["pool"]
    loc, wk, s = str(ap["loc"][0]), date.fromisoformat(str(ap["week"][0])), int(ap["season"][0])
    tot = sum(v for (l, d), v in bank.items() if l == loc and AN.season_of(d) == s)
    assert got["aux"][0] == pytest.approx(math.log(bank[(loc, wk)] / tot))
    # Ohio's target: the newest count over the median per-capita total of
    # the completed seasons times the population
    truth = pd.DataFrame([(l, pd.Timestamp(d), v) for (l, d), v in vb.raw.items()],
                         columns=["location", "date", "value"])
    pc, _ = SP.expected_total_per_capita(truth, "39", 5_000_000, "2097-08-01", ASOF)
    assert got["target"]["39"] == pytest.approx(
        math.log(vb.y_T()["39"] / (pc * 5_000_000)))


def _cells(d, **k):
    d.mkdir(parents=True, exist_ok=True)
    (d / "cells.json").write_text(json.dumps([
        {"location": loc, "weeks_dropped": n} for loc, n in k.items()]))
    return d


def test_the_stage_is_read_at_the_week_the_fits_ended_on(week, tmp_path):
    """Ohio's fits left out its newest week (dropped, set aside or a
    partial one): that report must not set the donors' weights."""
    raw = _samples()
    on = _knobs(stage_sd=2.0)
    vf = week.vintage_path(ASOF)
    lines = vf.read_text().splitlines()
    week_ago = (date.fromisoformat(ASOF) - timedelta(days=7)).isoformat()
    value = {ln.split(",")[0]: float(ln.split(",")[3])
             for ln in lines[1:] if ln.split(",")[1] == "39"}

    def run(name, newest, k):
        """Ohio with `newest` as its last report (None: no row)."""
        vf.write_text("\n".join(
            ln if not ln.startswith(f"{ASOF},39,") else f"{ASOF},39,Ohio,{newest}"
            for ln in lines
            if newest is not None or not ln.startswith(f"{ASOF},39,")) + "\n")
        m, p = week.apply_week(raw, ASOF, _cells(tmp_path / name, **k), extra=on)
        return m, p["locations"]
    whole, pw = run("whole", value[ASOF], {})
    cut, pc = run("cut", value[ASOF] / 10, {})
    drop, pd_ = run("drop", value[ASOF] / 10, {"Ohio": 1})
    drop2, pd2 = run("drop2", value[ASOF], {"Ohio": 1})
    gone, pg = run("gone", None, {"Ohio": 1})
    t = {n: p["Ohio"]["stage_draw"]["t_stage"]
         for n, p in (("whole", pw), ("cut", pc), ("drop", pd_),
                      ("drop2", pd2), ("gone", pg))}
    assert t["cut"] == pytest.approx(t["whole"] + math.log(0.1), abs=1e-3)
    # left out, the partial report moves nothing: the week before is read
    assert t["drop"] == t["drop2"] == t["gone"] == pytest.approx(
        t["whole"] + math.log(value[week_ago] / value[ASOF]), abs=1e-3)
    assert pd_["Ohio"]["stage_draw"]["weeks_back"] == 1
    assert "weeks_back" not in pd_["Utah"]["stage_draw"]
    assert "weeks_back" not in pw["Ohio"]["stage_draw"]
    # and no other location's target or draw moves
    for loc in ("Utah", "US"):
        assert pw[loc]["stage_draw"] == pd2[loc]["stage_draw"]


def test_without_the_cells_the_stage_reads_the_weeks_the_spec_drops(week, tmp_path):
    raw = _samples()
    _, p = week.apply_week(raw, ASOF, tmp_path / "a", weeks_to_drop=2,
                           extra=_knobs(stage_sd=2.0))
    _, q = week.apply_week(raw, ASOF, _cells(tmp_path / "b", Ohio=2, Utah=2, US=2),
                           extra=_knobs(stage_sd=2.0))
    for loc in raw:
        assert p["locations"][loc]["stage_draw"] == q["locations"][loc]["stage_draw"]
        assert p["locations"][loc]["stage_draw"]["weeks_back"] == 2


@pytest.mark.parametrize("back", [0, 1, 3])
def test_donor_and_location_are_read_the_same_weeks_back(week, tmp_path, back):
    from flubnf import oracle_bank as OB
    from flubnf import oracle_mix as MX
    T = date.fromisoformat(ASOF)
    pops = OB.load_populations(week.LOCATIONS)
    built = OB.build_pool(ASOF, week.vintage_path(ASOF), pops, tmp_path / "bank",
                          built_utc="")
    pool, vb = built["pool"], built["vintage"]
    auxp = MX.build_week(ASOF, vb.count_bank, out_dir=None)["pool"]
    now = week._stage_inputs(vb, pool, auxp, None, pops, T)
    got = week._stage_inputs(vb, pool, auxp, None, pops, T, back)
    ago = timedelta(weeks=back)
    for half, p, bank in (("adm", pool, vb.count_bank), ("aux", auxp, MX.read_bank()[0])):
        for i in (0, int(p["n"]) - 1):
            loc, wk = str(p["loc"][i]), date.fromisoformat(str(p["week"][i]))
            assert got[half][i] - now[half][i] == pytest.approx(
                math.log(bank[(loc, wk - ago)] / bank[(loc, wk)]))
    assert got["target"]["39"] - now["target"]["39"] == pytest.approx(
        math.log(vb.raw[("39", T - ago)] / vb.raw[("39", T)]))


def test_the_draw_falls_back_where_it_cannot_read():
    from app.core import oracle as OM
    n = AN.MIN_DONORS + 5
    x = np.linspace(-6.0, -2.0, n)
    st = {"adm": x, "aux": None, "target": {"39": -4.0, "49": None}}
    kw, rec = OM._stage_draw(st, "49", 0.5, "both")         # no target stage
    assert kw == {} and rec["adm"] == "registered draw" and rec["aux"] is None
    kw, rec = OM._stage_draw(st, "39", 5.0, "both")
    assert set(kw) == {"p_adm"} and rec["adm"]["kept"] == n
    assert not rec["adm"]["fallback"]
    # a narrow width leaves under 30 effective donors: the registered draw,
    # recorded as a fallback
    kw, rec = OM._stage_draw(st, "39", 0.01, "both")
    assert kw == {} and rec["adm"]["fallback"] and rec["adm"]["ess"] < AN.SHIPPED_ESS_FLOOR
    # with unreadable donors too: still the registered draw over all of them
    z = x.copy()
    z[:3] = np.nan
    kw, rec = OM._stage_draw({"adm": z, "aux": None, "target": {"39": -4.0}}, "39",
                             0.01, "both")
    assert kw == {} and rec["adm"]["fallback"] and rec["adm"]["kept"] == n - 3
    # too few readable donors: the registered draw for that half
    y = x.copy()
    y[: n - AN.MIN_DONORS + 1] = np.nan
    kw, rec = OM._stage_draw({"adm": y, "aux": None, "target": {"39": -4.0}}, "39",
                             0.5, "both")
    assert kw == {} and rec["adm"].startswith("registered draw")

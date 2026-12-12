"""The attack rate and s0 (research knobs pf.attack_rate and pf.s0):
resolve_state takes them, the shipped values where absent (the numbers
before the knobs, bit for bit); the pin divides by the attack rate, so i0
scales with it; s0 reaches the model's {{S0FRAC}}; prepare() passes both
on, records each in the cell only when set, bounds fit_i0 by the run's own
s0 and refuses fit_i0 beside an attack rate; the knobs round-trip through
the registry within the sourced ranges.

Hub-free: prepare() runs on test_seed_denominator's fakes.
"""
import json
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np                                       # noqa: E402
import pandas as pd                                      # noqa: E402
import pytest                                            # noqa: E402

from app.core import knobs as K                          # noqa: E402
from app.core.engines import pf                          # noqa: E402
from app.core.runs import RunSpec, derive_seed           # noqa: E402
from flubnf import sihrs_fit as SF                       # noqa: E402
from flubnf.sihrs_priors import (ATTACK_RATE_RANGE, S0_DEFAULT, S0_RANGE,  # noqa: E402
                                 gamma_per_week, initial_infected_fraction,
                                 pin_rho_mult)

POP = 1_000_000
FD = "2098-11-07"
TEMPLATE = Path(SF.__file__).resolve().parent / "templates" / "SIHRS_pop.bngl"


def _truth(tmp_path):
    vals = [5.0, 8.0, 12.0, 20.0, 31.0, 45.0, 60.0, 80.0, 90.0, 95.0]
    d = pd.date_range("2025-08-02", periods=len(vals), freq="7D")
    pd.DataFrame({"date": d.strftime("%Y-%m-%d"), "location": "39",
                  "value": vals}).to_csv(tmp_path / "truth.csv", index=False)
    (tmp_path / "locs.csv").write_text(
        "location,abbreviation,location_name,population\n"
        f"39,OH,Ohio,{POP}\n")
    return dict(truth_csv=tmp_path / "truth.csv",
                locations_csv=tmp_path / "locs.csv",
                season_start="2025-08-01", as_of="2025-10-04"), vals


# ------------------------------------------------------------- resolve_state

def test_the_defaults_are_the_shipped_numbers(tmp_path):
    """Neither set: the attack rate is the range's midpoint and s0 is
    S0_DEFAULT, and i0 and rho*mult are what the code computed before."""
    kw, vals = _truth(tmp_path)
    s = SF.resolve_state("Ohio", **kw)
    assert SF.ATTACK_RATE_DEFAULT == float(np.mean(ATTACK_RATE_RANGE))
    assert SF.S0_SHIPPED == float(S0_DEFAULT)
    assert (s.attack_rate, s.s0) == (SF.ATTACK_RATE_DEFAULT, float(S0_DEFAULT))
    rhomult = pin_rho_mult(sum(vals) / POP, float(np.mean(ATTACK_RATE_RANGE)))
    i0 = initial_infected_fraction(vals[0], POP, rhomult, gamma_per_week())
    assert (s.rhomult, s.i0) == (rhomult, i0)
    named = SF.resolve_state("Ohio", attack_rate=SF.ATTACK_RATE_DEFAULT,
                             s0=SF.S0_SHIPPED, **kw)
    assert (named.rhomult, named.i0, named.s0) == (s.rhomult, s.i0, s.s0)


def test_i0_scales_with_the_attack_rate_and_s0_does_not_touch_it(tmp_path):
    kw, _ = _truth(tmp_path)
    base = SF.resolve_state("Ohio", **kw)
    us = SF.resolve_state("Ohio", attack_rate=0.124, **kw)
    assert us.attack_rate == 0.124
    assert us.i0 / base.i0 == pytest.approx(0.124 / SF.ATTACK_RATE_DEFAULT,
                                            rel=1e-12)
    assert us.rhomult / base.rhomult == pytest.approx(
        SF.ATTACK_RATE_DEFAULT / 0.124, rel=1e-12)
    low = SF.resolve_state("Ohio", s0=0.7, **kw)
    assert low.s0 == 0.7 and (low.i0, low.rhomult) == (base.i0, base.rhomult)


def test_s0_reaches_the_model(tmp_path):
    kw, _ = _truth(tmp_path)
    for s0, text in ((None, f"{S0_DEFAULT:g}"), (0.7, "0.7"), (0.95, "0.95")):
        s = SF.resolve_state("Ohio", s0=s0, **kw)
        out = SF.materialize_model(s, TEMPLATE, tmp_path / f"m{s0}.bngl", "x")
        line = next(l for l in out.read_text().splitlines()
                    if l.strip().startswith("s0 "))
        assert line.split()[1] == text


@pytest.mark.parametrize("bad", [0.0, 1.0, -0.1, float("nan")])
def test_a_value_outside_zero_to_one_is_refused(tmp_path, bad):
    kw, _ = _truth(tmp_path)
    with pytest.raises(ValueError, match="attack_rate must be between"):
        SF.resolve_state("Ohio", attack_rate=bad, **kw)
    with pytest.raises(ValueError, match="s0 must be between"):
        SF.resolve_state("Ohio", s0=bad, **kw)


# ------------------------------------------------------------------ prepare()

def _spec(extra=None):
    return type("S", (), {
        "forecast_date": FD, "season_start": "2098-08-01",
        "weeks_to_drop": 0, "drop_same_day": False,
        "locations": ["Ohio"], "replicates": 1,
        "particles": 100, "jitter": 0.3,
        "observable_mode": "integrated", "extra": extra})()


class _State:
    def __init__(self, attack_rate=None, s0=None):
        ar, sv = SF.seeding_inputs(attack_rate, s0)
        self.times, self.observed = [12, 13, 14], [4.0, 5.0, 6.0]
        self.n_obs, self.last_week_offset = 3, 14
        self.population, self.attack_rate, self.gamma = POP, ar, 7.0 / 3.2
        self.s0 = sv
        self.seed_denominator, self.expected_total_pc = "to_date", None
        self.seed_record = {}
        self.rhomult, self.i0, self.seed_factor = SF.pin_from(
            self.observed, POP, ar, None, self.gamma)


def _prep_env(monkeypatch, tmp_path):
    """test_seed_denominator's fakes, with a resolve_state that honours
    the two inputs; returns the (attack_rate, s0) each call was given."""
    import app.core.data as data
    asked = []

    def fake_resolve(loc, **kw):
        asked.append((kw.get("attack_rate"), kw.get("s0")))
        return _State(kw.get("attack_rate"), kw.get("s0"))

    def fake_materialize(s, template, out_path, suffix, extra_tokens=None, **kw):
        p = Path(out_path)
        p.write_text("begin parameters\nend parameters\n")
        return p

    def fake_netgen(cmd, **kw):
        (Path(kw.get("cwd") or tmp_path) / "m.net").write_text("# net\n")
        return types.SimpleNamespace(stdout="", returncode=0)

    monkeypatch.setattr(SF, "resolve_state", fake_resolve)
    monkeypatch.setattr(SF, "materialize_model", fake_materialize)
    monkeypatch.setattr(SF, "write_exp", lambda s, p: Path(p).write_text("# t v\n"))
    vfile = tmp_path / "vintage.csv"
    vfile.write_text("date,location,location_name,value\n")
    monkeypatch.setattr(data, "vintage_path", lambda d: str(vfile))
    monkeypatch.setattr(pf.subprocess, "run", fake_netgen)
    return asked


def test_the_shipped_prepare_records_neither(monkeypatch, tmp_path):
    """Without the keys the cell carries neither: cells.json as before."""
    asked = _prep_env(monkeypatch, tmp_path)
    c = pf.prepare(_spec(None), tmp_path / "wr")[0]
    assert asked == [(None, None)]
    assert "attack_rate" not in c and "s0" not in c
    assert c["i0"] == _State().i0 and c["seed"] == derive_seed("Ohio", FD, 0)


def test_prepare_passes_both_on_and_records_each_when_set(monkeypatch, tmp_path):
    asked = _prep_env(monkeypatch, tmp_path)
    c = pf.prepare(_spec({"attack_rate": 0.124, "s0": 0.7}), tmp_path / "wr")[0]
    assert asked == [(0.124, 0.7)]
    assert (c["attack_rate"], c["s0"]) == (0.124, 0.7)
    assert c["i0"] == _State(0.124).i0
    assert c["seed"] == derive_seed("Ohio", FD, 0)
    only = pf.prepare(_spec({"s0": 0.95}), tmp_path / "wr2")[0]
    assert only["s0"] == 0.95 and "attack_rate" not in only
    cells = json.loads((tmp_path / "wr" / "cells.json").read_text())
    assert (cells[0]["attack_rate"], cells[0]["s0"]) == (0.124, 0.7)


def test_fit_i0_is_bounded_by_the_runs_s0_and_refused_beside_an_attack_rate(
        monkeypatch, tmp_path):
    _prep_env(monkeypatch, tmp_path)
    # 1 - 0.95 = 0.05: an upper bound of 0.06 would start R() negative
    with pytest.raises(ValueError, match="below 1 - s0 = 0.05"):
        pf.prepare(_spec({"s0": 0.95, "fit_i0": [1e-6, 0.06]}), tmp_path / "a")
    with pytest.raises(ValueError, match="fit_i0 and attack_rate"):
        pf.prepare(_spec({"attack_rate": 0.124, "fit_i0": [1e-6, 1e-3]}),
                   tmp_path / "b")
    with pytest.raises(ValueError, match="s0 must be between"):
        pf.prepare(_spec({"s0": 1.5}), tmp_path / "c")


# ------------------------------------------------------------------ the knobs

def test_the_knobs_round_trip_through_the_registry():
    form = {"pf.attack_rate": 0.124, "pf.s0": 0.7}
    nd = K.resolve(form, "all", forecast_date=FD)
    assert nd == form
    assert K.resolve(form, "all", scope="retro", forecast_date=FD) == nd
    extra = K.write_extra(nd, {})
    assert (extra["attack_rate"], extra["s0"]) == (0.124, 0.7)
    spec = RunSpec("pf", FD, ["Ohio"], extra=extra)
    rows = {r["key"]: r for r in K.effective(spec)}
    assert rows["pf.attack_rate"]["value"] == 0.124 and rows["pf.attack_rate"]["modified"]
    assert rows["pf.s0"]["value"] == 0.7 and rows["pf.s0"]["modified"]
    assert K.modified(spec)
    # fit-stage knobs: a retro week's fit manifest keeps them
    assert K.fit_extra(extra)[K.RECORD_KEY] == form
    shipped = {r["key"]: r for r in K.effective(RunSpec("pf", FD, ["Ohio"]))}
    assert shipped["pf.attack_rate"]["value"] == SF.ATTACK_RATE_DEFAULT
    assert shipped["pf.s0"]["value"] == SF.S0_SHIPPED
    assert not shipped["pf.attack_rate"]["modified"] and not shipped["pf.s0"]["modified"]


def test_the_knobs_stay_in_the_sourced_ranges():
    for key, (lo, hi) in (("pf.attack_rate", ATTACK_RATE_RANGE),
                          ("pf.s0", S0_RANGE)):
        for ok in (lo, hi):
            assert K.resolve({key: ok}, "all", forecast_date=FD) == {key: ok}
        for bad in (lo - 0.01, hi + 0.01):
            with pytest.raises(K.KnobError, match="is outside"):
                K.resolve({key: bad}, "all", forecast_date=FD)

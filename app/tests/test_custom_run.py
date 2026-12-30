"""A console forecast on a custom dataset (app/core/custom_run.py).

The Groundhog runs for real on small fixtures; the particle filter is faked
at prepare/execute/collect (the test_oracle_step pattern: no engine in CI).
What is held: exports (hubverse, the dataset's own key column, non-hub
names, never under submission/), the count-only floor and rounding, the
in-house persistence baseline named everywhere, the national group beside
the pooled figure, and the run's research containment.
"""
from __future__ import annotations

import csv
import json
import re
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from app.core import custom_run as CR
from app.core import datasets as D
from app.core import horizons as hz
from app.core import runs as R
from app.core import submit as SB
from app.core.runs import RunSpec

from test_dataset_engines import _saturdays, grouped_bytes  # noqa: E402

FD = "2023-12-02"


@pytest.fixture(autouse=True)
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(D, "ROOT", tmp_path / "datasets")
    return tmp_path / "datasets"


def spec_for(ds, engine="analogue", fd=FD, **kw):
    extra = {"dataset": ds.ref(), "oracle": "none",
             "dataset_final": not ds.vintage_true, **kw.pop("extra", {})}
    return RunSpec(engine=engine, forecast_date=fd,
                   locations=kw.pop("locations", ds.groups), extra=extra, **kw)


def hub_ts(groups=("01", "US"), names=("Alabama", "US"), rate=False) -> bytes:
    """A hubverse time series (no as_of) with a national row."""
    lines = ["target_end_date,location,location_name,observation,population"]
    for i, d in enumerate(_saturdays(date(2019, 8, 3), date(2024, 2, 24))):
        for j, (g, n) in enumerate(zip(groups, names)):
            v = (40 + 30 * np.sin(2 * np.pi * (i + 5 * j) / 52.0)) * (1 + 9 * j)
            v = round(v / 7.0, 3) if rate else round(v)
            lines.append(f"{d.isoformat()},{g},{n},{v},{1000000 * (1 + j)}")
    return ("\n".join(lines) + "\n").encode()


# ------------------------------------------------------------------ export

def test_grouped_export_is_keyed_by_target_group_and_valid(tmp_path):
    ds = D.ingest(grouped_bytes(), "wave", kind="count")
    q = {"0": {float(L): 10.0 + i for i, L in enumerate(SB.QUANTILES)}}
    rows = CR.export_rows({"Adult": q}, ds, FD, integer=True)
    df = pd.DataFrame(rows)
    assert list(df.columns) == ["reference_date", "target", "horizon",
                                "target_end_date", "target_group",
                                "output_type", "output_type_id", "value"]
    assert set(df.reference_date) == {"2023-12-09"}          # as-of + 7
    assert set(df.target_end_date) == {"2023-12-09"}         # horizon 0
    assert set(df.target) == {"custom"}
    assert SB.validate(df, key_col="target_group") == []
    p = CR.write_export(rows, "FluBNF-Groundhog", tmp_path, "target_group")
    assert p == tmp_path / "export" / "FluBNF-Groundhog" / \
        "2023-12-09-FluBNF-Groundhog.csv"
    assert not (tmp_path / "submission").exists()
    assert open(p).readline().strip().split(",")[4] == "target_group"


def test_exports_are_lf_on_every_platform(tmp_path, monkeypatch):
    """pandas writes os.linesep: a Windows machine wrote CRLF exports while
    the submission writer writes LF (the hub's files are LF)."""
    import os
    monkeypatch.setattr(os, "linesep", "\r\n")          # as on Windows
    ds = D.ingest(grouped_bytes(), "wave", kind="count")
    q = {"0": {float(L): 10.0 + i for i, L in enumerate(SB.QUANTILES)}}
    rows = CR.export_rows({"Adult": q}, ds, FD, integer=True)
    p = CR.write_export(rows, "FluBNF-Groundhog", tmp_path, "target_group")
    assert b"\r" not in p.read_bytes()
    hub = SB.write_submission(SB.rows_from_quantiles(q, "01", FD), "analogue",
                              FD, tmp_path / "hub")
    assert b"\r" not in hub.read_bytes()


def test_hubverse_export_keeps_the_uploaded_location_keys():
    ds = D.ingest(hub_ts(), "hub", kind="count")
    q = {h: {float(L): 5.0 + i for i, L in enumerate(SB.QUANTILES)}
         for h in hz.HORIZONS}
    rows = CR.export_rows({"US": q, "Alabama": q}, ds, FD, integer=True)
    assert {r["location"] for r in rows} == {"US", "01"}
    assert sorted({r["horizon"] for r in rows}) == [0, 1, 2, 3]


def test_validate_keeps_its_hub_default():
    df = pd.DataFrame(SB.rows_from_quantiles(
        {"0": {float(L): 1.0 + i for i, L in enumerate(SB.QUANTILES)}},
        "01", FD))
    assert SB.validate(df) == []
    with pytest.raises(KeyError):
        SB.validate(df.rename(columns={"location": "target_group"}))


def test_rates_keep_decimals_counts_are_whole():
    ds = D.ingest(hub_ts(rate=True), "r", kind="rate")
    q = {"0": {float(L): 1.2345678 + 0.01 * i
               for i, L in enumerate(SB.QUANTILES)}}
    v = [r["value"] for r in CR.export_rows({"Alabama": q}, ds, FD,
                                            integer=False)]
    assert v[0] == 1.234568 and all(isinstance(x, float) for x in v)
    w = [r["value"] for r in CR.export_rows({"Alabama": q}, ds, FD,
                                            integer=True)]
    assert all(isinstance(x, int) for x in w)


# ----------------------------------------------------------------- scoring

def test_score_uses_the_persistence_baseline_and_the_cell_rule():
    ds = D.ingest(grouped_bytes(), "wave", kind="count")
    truth = ds.truth()
    s = ds.series("Adult", FD)
    last = s["values"][-1]
    q = {h: {float(L): last * (0.5 + L) for L in SB.QUANTILES}
         for h in hz.HORIZONS}
    cells = CR.score({"Adult": q}, ds, FD, truth=truth)
    assert len(cells) == 4 and (cells.base_wis > 0).all()
    base = CR.baseline_quantiles(ds, "Adult", FD)
    from flubnf.wis import wis
    end = "2023-12-09"
    assert cells.iloc[0].base_wis == pytest.approx(
        wis(base["0"], truth[("Adult", end)]).wis)
    # a forecast of 0 is scored like any other (scoring.py's rule, FluSight's)
    z = {h: {float(L): 0.0 for L in SB.QUANTILES} for h in hz.HORIZONS}
    zc = CR.score({"Adult": z}, ds, FD, truth=truth)
    assert len(zc) == 4 and (zc.wis > 0).all()
    # a forecast with a non-finite quantile is not
    bad = {h: {**q[h], 0.5: float("nan")} for h in hz.HORIZONS}
    assert CR.score({"Adult": bad}, ds, FD, truth=truth).empty


def test_a_flat_series_never_divides_by_a_zero_baseline():
    lines = ["date,target_group,value"] + [
        f"{d.isoformat()},Flat,5" for d in _saturdays(date(2023, 8, 5),
                                                      date(2024, 1, 27))]
    ds = D.ingest(("\n".join(lines) + "\n").encode(), "flat", kind="count")
    q = {h: {float(L): 5.0 for L in SB.QUANTILES} for h in hz.HORIZONS}
    assert CR.score({"Flat": q}, ds, "2023-12-02").empty


def test_the_national_group_is_scored_beside_never_inside():
    ds = D.ingest(hub_ts(), "hub", kind="count")
    assert ds.national_group == "US"
    q = {n: {h: {float(L): v * (0.6 + 0.8 * L) for L in SB.QUANTILES}
             for h in hz.HORIZONS}
         for n, v in (("US", ds.series("US", FD)["values"][-1]),
                      ("Alabama", ds.series("Alabama", FD)["values"][-1]))}
    cells = CR.score(q, ds, FD)
    s = CR.summarize(cells)
    al = cells[cells.location == "Alabama"]
    assert s["relwis"] == round(float(al.wis.sum() / al.base_wis.sum()), 3)
    assert s["cells"] == len(al)
    assert s["national"]["cells"] == int((cells.location == "US").sum())


# --------------------------------------------------------------------- run

def test_groundhog_run_writes_results_exports_and_scores(tmp_path):
    ds = D.ingest(grouped_bytes(), "wave", kind="count")
    w = tmp_path / "w"
    w.mkdir()
    outcome, fails = CR.run(spec_for(ds), ds, w)
    assert fails == {}
    res = json.loads((w / "results.json").read_text())
    assert res["research"] is True and res["oracle"] == "none"
    assert res["dataset"]["id"] == ds.id and res["baseline"] == CR.BASELINE
    assert set(hz.models_to_canonical(res["models"])["analogue"]) == set(ds.groups)
    assert list(outcome["exports"]) == ["FluBNF-Groundhog"]
    assert Path(outcome["exports"]["FluBNF-Groundhog"]).is_file()
    sc = outcome["custom_scores"]["analogue"]
    assert sc["cells"] > 0 and sc["relwis"] > 0
    assert outcome["archived"].startswith("skipped")
    assert not (w / "submission").exists() and not (w / "report.html").exists()
    # observed tail: as of the forecast date, never later weeks
    assert max(d for d, _ in res["observed"]["Adult"]) == FD


def test_the_newest_week_the_forecasts_use_is_recorded(tmp_path):
    """Beside the data's own newest: a week dropped, or treated as
    unreported, is not one the forecasts use."""
    ds = D.ingest(grouped_bytes(), "wave", kind="count")
    got = []
    for k in (0, 1):
        w = tmp_path / str(k)
        w.mkdir()
        outcome, _ = CR.run(spec_for(ds, weeks_to_drop=k), ds, w)
        got.append(outcome["data_through"])
    assert got == [FD, "2023-11-25"]
    # a newest week that reads 0 in every group, treated as unreported
    low = re.sub(r"(?m)^(12/2/23,[^,]*),[^,]*", r"\1,0",
                 grouped_bytes().decode()).encode()
    ds = D.ingest(low, "zeros", kind="count")
    extra = {"knobs": {"data.trailing_zero": "missing"}}
    (tmp_path / "p").mkdir()
    outcome, _ = CR.run(spec_for(ds, extra=extra), ds, tmp_path / "p")
    assert {r["week"] for r in outcome["data_flags"]["analogue"]} == {FD}
    assert outcome["data_through"] == "2023-11-25"


def test_the_data_through_week_counts_the_groups_with_a_forecast(tmp_path):
    """The one group with a newest week reads 0 in it, so it gets no
    forecast: the forecasts use no week that new."""
    from app.core import run_label as RL
    raw = grouped_bytes(end=date(2023, 11, 25))
    late = b"11/25/23,Late,16,100000\n12/2/23,Late,0,100000\n"
    ds = D.ingest(raw + late, "late", kind="count")
    outcome, _ = CR.run(spec_for(ds), ds, tmp_path)
    assert outcome["abstained"]["analogue"] == ["Late"]
    assert (outcome["file_through"], outcome["data_through"]) == (FD, "2023-11-25")
    assert RL.recorded_through(outcome) == FD


def test_a_same_day_week_the_run_drops_is_still_the_datas_newest(tmp_path):
    """The stored series leaves it out, so the run's name said the data
    ended a week early, or gave no second date."""
    from app.core import run_label as RL
    ds = D.ingest(grouped_bytes(), "wave", kind="count")
    for k, used in ((0, "Nov 25"), (1, "Nov 18")):
        w = tmp_path / str(k)
        w.mkdir()
        outcome, _ = CR.run(spec_for(ds, weeks_to_drop=k, drop_same_day=True), ds, w)
        assert outcome["file_through"] == FD
        got = RL.text(FD, RL.data_through(FD, outcome, w), today=FD,
                      fitted=RL.fitted_through(outcome))
        assert got.startswith(f"Data through {used} (file through Dec 2) ")


def test_thin_donor_pool_abstains_and_is_recorded(tmp_path):
    raw = grouped_bytes(start=date(2023, 8, 5), end=date(2024, 2, 24))
    ds = D.ingest(raw, "one season", kind="count")
    outcome, _ = CR.run(spec_for(ds), ds, tmp_path)
    assert outcome["abstained"]["analogue"] == sorted(ds.groups)
    assert outcome["exports"] == {}


def test_rate_dataset_skips_the_count_floor(tmp_path, monkeypatch):
    import app.core.floor as floor_mod
    ds = D.ingest(grouped_bytes(rate=True), "rates", kind="rate")
    monkeypatch.setattr(floor_mod, "floor_quantiles", lambda *a, **k: (
        _ for _ in ()).throw(AssertionError("floored a rate")))
    outcome, _ = CR.run(spec_for(ds), ds, tmp_path)
    p = outcome["exports"]["FluBNF-Groundhog"]
    vals = pd.read_csv(p).value
    assert (vals != vals.round()).any()                   # decimals kept


def _fake_pf(monkeypatch, names, seen=None):
    import app.core.engines.pf as PF
    rng = np.random.default_rng(3)
    samples = {n: {hz.ORIGIN: list(rng.poisson(30, 200).astype(float)),
                   **{h: list(rng.poisson(30 + 5 * int(h), 200).astype(float))
                      for h in hz.HORIZONS}} for n in names}

    def prepare(spec, w):
        if seen is not None:
            seen.append(spec)
        return []
    monkeypatch.setattr(PF, "prepare", prepare)
    monkeypatch.setattr(PF, "execute", lambda w: {f"{n}_r0": "ok" for n in names})
    monkeypatch.setattr(PF, "collect", lambda w: samples)


def test_pf_runs_plain_on_an_eligible_dataset(tmp_path, monkeypatch):
    ds = D.ingest(grouped_bytes(), "wave", kind="count")
    seen = []
    _fake_pf(monkeypatch, ds.groups, seen)
    outcome, fails = CR.run(spec_for(ds, engine="all"), ds, tmp_path,
                            pf_state="ready")
    assert seen and seen[0].extra["oracle"] == "none"
    assert set(outcome["exports"]) == {"FluBNF-Groundhog", "FluBNF-SIHRS"}
    assert outcome["oracle"] == "none" and outcome["pf_cells"] == 3
    assert not (tmp_path / "oracle.json").exists()
    res = json.loads((tmp_path / "results.json").read_text())
    assert set(res["models"]) == {"pf", "analogue"}
    pf = pd.read_csv(outcome["exports"]["FluBNF-SIHRS"])
    assert (pf.value == pf.value.round()).all()             # whole counts


def _width(q: dict) -> float:
    return q[0.975] - q[0.025]


def test_the_filters_narrowing_acts_on_a_run_of_your_own_data(tmp_path,
                                                              monkeypatch):
    """pf.narrow: the filter's file is narrower about the same median; the
    other model's file does not move, and the run's record says so."""
    ds = D.ingest(grouped_bytes(), "wave", kind="count")
    _fake_pf(monkeypatch, ds.groups)
    res = {}
    for name, extra in (("a", {}), ("b", {"knobs": {"pf.narrow": 0.5}})):
        (tmp_path / name).mkdir()
        o, _ = CR.run(spec_for(ds, engine="all", extra=extra), ds,
                      tmp_path / name, pf_state="ready")
        assert ("knobs" in o) is bool(extra)
        # a modified run's files say so in their names
        assert all(m.endswith("_mod") is bool(extra)
                   for m in o["exports"])
        res[name] = {m.replace("_mod", ""): pd.read_csv(f)
                     for m, f in o["exports"].items()}
    a, b = res["a"], res["b"]
    other, pf = "FluBNF-Groundhog", "FluBNF-SIHRS"
    pd.testing.assert_frame_equal(a[other], b[other])
    key = [c for c in a[pf].columns if c != "value"]
    m = a[pf].merge(b[pf], on=key, suffixes=("_a", "_b"))
    assert len(m) == len(a[pf])
    lvl = m.output_type_id.astype(float)
    assert (m.value_b <= m.value_a)[lvl > 0.5].all()
    assert (m.value_b >= m.value_a)[lvl < 0.5].all()
    assert (m.value_b != m.value_a).any()
    assert ((m.value_a - m.value_b).abs()[lvl == 0.5] <= 1).all()


def test_a_run_of_your_own_data_narrows_once_before_the_floor(tmp_path,
                                                              monkeypatch):
    """The floor is given the filter's samples narrowed by the exponent
    itself, once, and what it returns is what the quantiles are of."""
    from app.core import floor
    from flubnf import oracle as OR
    ds = D.ingest(grouped_bytes(), "wave", kind="count")
    _fake_pf(monkeypatch, ds.groups)
    seen, out, taken = [], [], []

    def keep(module, name, into, returned=False):
        real = getattr(module, name)

        def call(s, *a, **k):
            r = real(s, *a, **k)
            into.append(r if returned else s)
            return r
        monkeypatch.setattr(module, name, call)
    keep(floor, "floor_samples", seen)
    keep(floor, "floor_samples", out, returned=True)
    keep(CR, "quantiles_from_samples", taken)
    got = {}
    for name, extra in (("a", {}), ("b", {"knobs": {"pf.narrow": 0.5}})):
        (tmp_path / name).mkdir()
        seen.clear()
        CR.run(spec_for(ds, engine="pf", extra=extra), ds, tmp_path / name,
               pf_state="ready")
        got[name] = list(seen)
        assert [id(s) for s in taken[-len(seen):]] == [
            id(s) for s in out[-len(seen):]]
    assert len(got["a"]) == len(got["b"]) > 0
    for a, b in zip(got["a"], got["b"]):
        for h in ("0", "1", "2", "3"):
            np.testing.assert_allclose(b[h], OR.narrow(a[h], 0.5))


def test_pf_is_skipped_without_a_population_or_engine(tmp_path, monkeypatch):
    ds = D.ingest(grouped_bytes(pop=False), "nopop", kind="count")
    _fake_pf(monkeypatch, ds.groups)
    o, _ = CR.run(spec_for(ds, engine="all"), ds, tmp_path / "a",
                  pf_state="ready")
    assert "population" in o["pf_skipped"]
    assert list(o["exports"]) == ["FluBNF-Groundhog"]
    ds2 = D.ingest(grouped_bytes(), "pop", kind="count")
    o2, _ = CR.run(spec_for(ds2, engine="all"), ds2, tmp_path / "b",
                   pf_state="absent")
    assert "not installed" in o2["pf_skipped"]


def test_a_cell_collect_could_not_read_is_a_named_pf_failure(tmp_path,
                                                             monkeypatch):
    """A cell that execute reported ok but collect could not read (no
    forecast output) is recorded by collect in pf_status.json. The dataset
    run reads that file again after collect, so its failure record (the
    returned failures and outcome["pf_failures"]) names the cell with
    collect's reason, beside any cells execute failed."""
    import app.core.engines.pf as PF
    ds = D.ingest(grouped_bytes(), "wave", kind="count")
    _fake_pf(monkeypatch, ds.groups)
    lost, why = "Adult_r0", "FAIL: no forecast output (test)"
    rng = np.random.default_rng(3)
    samples = {n: {hz.ORIGIN: list(rng.poisson(30, 200).astype(float)),
                   **{h: list(rng.poisson(30 + 5 * int(h), 200).astype(float))
                      for h in hz.HORIZONS}}
               for n in ds.groups if n != "Adult"}

    def execute(w):
        status = {f"{n}_r0": "ok" for n in ds.groups}
        (Path(w) / "pf_status.json").write_text(json.dumps(status))
        return status

    def collect(w):
        # as the real collect records a cell it cannot read
        PF._record_collect_failure(w, lost, why)
        return samples
    monkeypatch.setattr(PF, "execute", execute)
    monkeypatch.setattr(PF, "collect", collect)
    outcome, fails = CR.run(spec_for(ds, engine="pf"), ds, tmp_path,
                            pf_state="ready")
    assert fails == {lost: why}
    assert outcome["pf_failures"] == {lost: why}


def test_a_group_with_bad_rows_costs_the_file_only_itself(tmp_path,
                                                          monkeypatch):
    ds = D.ingest(grouped_bytes(), "wave", kind="count")
    bad = sorted(ds.groups)[0]
    key = CR.source_keys(ds)[bad]
    rows_of = CR.export_rows

    def flat(q, ds, as_of, **kw):
        rows = rows_of(q, ds, as_of, **kw)
        for r in rows:
            if r[CR.key_col(ds)] == key and r["horizon"] == 1:
                r["value"] = 7                  # one value at every level
        return rows
    monkeypatch.setattr(CR, "export_rows", flat)
    o, _ = CR.run(spec_for(ds), ds, tmp_path)
    (f,) = o["exports"].values()
    got = set(pd.read_csv(f, dtype=str)[CR.key_col(ds)])
    assert got == {str(k) for n, k in CR.source_keys(ds).items() if n != bad}
    assert "export_errors" not in o
    (why,) = o["export_dropped"]["analogue"].values()
    assert list(o["export_dropped"]["analogue"]) == [bad]
    assert why == "h=1: degenerate (zero-width) distribution"
    from app.core.runs import dataset_results_html
    assert (f'file</th><td>{bad} (h=1: degenerate (zero-width) '
            "distribution)</td>") in dataset_results_html(o, {})
    # the lists of runs say so too
    from app.ui import shared
    from app.ui.datasets_ui import outcome_chips
    gap = "1 group left out of an export file"
    assert gap in outcome_chips(o)
    assert gap in [i["text"] for i in shared._outcome_items(o)]
    # groups are counted, not files: two of one file, one of them in both
    assert [t for t, _why in CR.export_gaps({"export_dropped": {
        "analogue": {"a": "x", "b": "x"}, "pf": {"a": "x"}}})] == [
        "2 groups left out of an export file"]
    # every group bad: no file, and the reason
    monkeypatch.setattr(CR, "export_rows", lambda *a, **k: [
        dict(r, value=7) for r in rows_of(*a, **k)])
    (tmp_path / "all").mkdir()
    o, _ = CR.run(spec_for(ds), ds, tmp_path / "all")
    assert not o["exports"] and "export_dropped" not in o
    assert "zero-width" in o["export_errors"]["FluBNF-Groundhog"]
    assert "1 export file refused" in outcome_chips(o)


def test_modified_settings_export_under_a_suffixed_non_hub_name(tmp_path):
    ds = D.ingest(grouped_bytes(), "wave", kind="count")
    spec = spec_for(ds, extra={"knobs": {"groundhog.bandwidth": 3}})
    o, _ = CR.run(spec, ds, tmp_path)
    assert list(o["exports"]) == ["FluBNF-Groundhog_mod"]
    assert o["knobs"]["files"] == "non-hub names (<model>_mod)"
    assert (tmp_path / "knobs.json").is_file()


# -------------------------------------------------- run records and labels

def test_a_dataset_run_is_research_and_described_as_one():
    ds_ref = {"id": "x-" + "0" * 12, "digest": "0" * 16, "name": "Kids"}
    spec = RunSpec(engine="all", forecast_date=FD, locations=["A", "B"],
                   extra={"dataset": ds_ref, "oracle": "none",
                          "dataset_final": True})
    assert R.is_research(spec) and R.is_contained(spec)
    got = dict(R.spec_settings(spec))
    assert got["data source"] == "Kids (your dataset; final data, not vintage-true)"
    assert got["groups"] == "2 groups: A, B"
    assert got["Oracle step"].startswith("off")
    assert "jurisdictions" not in json.dumps(got)
    html = R.results_html({"custom_scores": {"analogue": {
        "relwis": 0.9, "cells": 4, "national": {"relwis": 1.2, "cells": 2}}},
        "exports": {"FluBNF-Groundhog": "x"}}, spec)
    assert "in-house persistence baseline" in html
    assert "FluSight" not in html and "national group 1.200, beside" in html
    # the hub's own spec is unchanged
    hub = RunSpec(engine="all", forecast_date=FD, locations=["Ohio", "US"])
    assert not R.is_research(hub)
    assert "FluSight baseline" in R.results_html({"pf_relwis": 0.9}, hub)


def test_results_json_records_its_horizon_convention(tmp_path):
    ds = D.ingest(grouped_bytes(), "wave", kind="count")
    w = tmp_path / "w"
    w.mkdir()
    CR.run(spec_for(ds), ds, w)
    res = json.loads((w / "results.json").read_text())
    assert res[hz.CONVENTION_KEY] == hz.STORED


def test_a_stop_ends_a_dataset_forecast_between_its_groups(tmp_path,
                                                          monkeypatch):
    """DA-02 (2026-10-25): a large dataset's Groundhog takes seconds per
    group, and Stop was read only before it: the STOP file now ends the run
    at the next group, before any export is written."""
    from app.core.engines import analogue as EA
    ds = D.ingest(grouped_bytes(), "wave", kind="count")
    w = tmp_path / "w"
    w.mkdir()
    real, seen = EA._walk, []

    def walk(*a, **k):
        # a location's cost is its forecasts (the donor ratios), asked
        # after the walk yields it: record whose forecasts were asked for
        for loc, anchor, when, lag, forecast in real(*a, **k):
            def asked(*fa, _loc=loc, _f=forecast, **fk):
                seen.append(_loc)
                return _f(*fa, **fk)
            yield loc, anchor, when, lag, asked
            (w / CR.STOP).touch()          # Stop pressed during the first
    monkeypatch.setattr(EA, "_walk", walk)
    with pytest.raises(CR.Stopped):
        CR.run(spec_for(ds), ds, w)
    assert set(seen) == set(ds.groups[:1])
    assert not (w / "results.json").exists()
    assert not list(w.glob(f"{CR.EXPORT_DIR}/*/*.csv"))

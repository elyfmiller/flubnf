"""Partial submission files: a defect confined to one location's rows drops
that location, the file is written with the rest and checked again, and
the dropped location and its reason are recorded. A file-level defect, or
no valid location left, still refuses the whole file (app/core/submit.py
write_submission and _hub_gate)."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core import horizons as hz                          # noqa: E402
from app.core import hubcheck as HC                          # noqa: E402
from app.core import submit as SB                            # noqa: E402

from test_oracle_step import hubfiles                        # noqa: E402,F401
from test_optional_outputs import _default_run, pipeline_env  # noqa: E402,F401

#: a season week: its reference date 2026-10-10 is a FluSight round
ASOF = "2026-10-03"
REF = "2026-10-10"


def _fips() -> list:
    from flubnf.settings import load_locations
    return list(load_locations().location.astype(str).str.zfill(2))


def _rows(fips, seed=3) -> list:
    rng = np.random.default_rng(seed)
    rows = []
    for i, f in enumerate(fips):
        base = 20.0 + i
        s = {h: (base * (1 + 0.1 * int(h))
                 * rng.lognormal(0, 0.3, 300)).tolist() for h in hz.HORIZONS}
        rows += SB.quantile_rows(s, f, ASOF)
    return rows


def _flatten(rows, fips):
    """Every row of one location from a forecast of one value: a zero-width
    distribution, with nothing to say the rounding made it one."""
    return [{**r, "value": 7} if r["location"] == fips else r
            for r in rows]


def test_one_bad_location_is_dropped_and_the_rest_written(tmp_path):
    fips = _fips()
    assert len(fips) == 53
    bad = fips[5]
    dropped = {}
    p = SB.write_submission(_flatten(_rows(fips), bad), "pf", ASOF, tmp_path,
                            dropped=dropped)
    d = pd.read_csv(p, dtype=str)
    assert d.location.nunique() == 52
    assert bad not in set(d.location)
    assert list(dropped) == [bad]
    assert "zero-width" in dropped[bad]
    # the written file passes every check, the round included
    assert not HC.failures(HC.check_file(p), allow_round=False)
    assert p.name == f"{REF}-{SB.hub_model_id('pf')}.csv"


def test_a_location_only_the_hub_checks_catch_is_dropped_too(tmp_path):
    """A defect validate does not look at (a count above the plausibility
    bound) is traced to its location by the hub's own checks."""
    fips = _fips()
    bad = fips[7]
    rows = [dict(r, value=r["value"] + 10**9) if r["location"] == bad else r
            for r in _rows(fips)]
    dropped = {}
    p = SB.write_submission(rows, "analogue", ASOF, tmp_path, dropped=dropped)
    d = pd.read_csv(p, dtype=str)
    assert d.location.nunique() == 52 and bad not in set(d.location)
    assert list(dropped) == [bad]
    assert "population" in dropped[bad]
    assert not HC.failures(HC.check_file(p))


def test_every_location_bad_refuses_the_file(tmp_path):
    fips = _fips()[:3]
    rows = _rows(fips)
    for f in fips:
        rows = _flatten(rows, f)
    dropped = {}
    with pytest.raises(ValueError, match="failed validation"):
        SB.write_submission(rows, "pf", ASOF, tmp_path, dropped=dropped)
    assert not list(tmp_path.rglob("*.csv"))
    assert not list(tmp_path.rglob("*.tmp"))
    assert dropped == {}


def test_every_location_failing_the_hub_checks_refuses_the_file(tmp_path):
    rows = [dict(r, value=r["value"] + 10**9) for r in _rows(_fips()[:4])]
    with pytest.raises(ValueError, match="hub's checks"):
        SB.write_submission(rows, "pf", ASOF, tmp_path)
    assert not list(tmp_path.rglob("*.csv"))


def test_a_file_level_defect_still_refuses_the_whole_file(tmp_path):
    fips = _fips()
    # mixed reference dates: two as-ofs in one file
    rows = _rows(fips[:10]) + SB.quantile_rows(
        {h: list(np.linspace(5, 50, 200)) for h in hz.HORIZONS}, fips[20],
        "2026-09-26")
    with pytest.raises(ValueError, match="disagree"):
        SB.write_submission(rows, "pf", ASOF, tmp_path)
    # a reference date that is not a Saturday (a Friday as-of)
    with pytest.raises(ValueError, match="not a Saturday"):
        SB.write_submission(
            [r for f in fips[:5] for r in SB.quantile_rows(
                {h: list(np.linspace(5, 50, 200)) for h in hz.HORIZONS},
                f, "2026-10-02")], "pf", "2026-10-02", tmp_path)
    # and a defect in one location does not rescue a file-level one
    with pytest.raises(ValueError, match="disagree"):
        SB.write_submission(_flatten(rows, fips[3]), "pf", ASOF, tmp_path)
    assert not list(tmp_path.rglob("*.csv"))


# ------------------------------------ one value at every quantile

def _narrow(lo, hi, h_flat, fips):
    """One location's rows, horizon `h_flat` drawn between lo and hi."""
    s = {h: list(np.linspace(5, 50, 200)) for h in hz.HORIZONS}
    s[h_flat] = list(np.linspace(lo, hi, 200))
    return SB.quantile_rows(s, fips, ASOF)


def test_a_forecast_flat_only_once_rounded_is_kept_and_named(tmp_path):
    """7 to 7.4 is one count in whole admissions, and 0 to 0.4 is 0: the
    location stays in the file, and the run is told."""
    fips = _fips()[:4]
    keys = list(hz.HORIZONS)
    rows = (_narrow(7.0, 7.4, keys[2], fips[0])
            + _narrow(0.0, 0.4, keys[0], fips[1])
            + _narrow(7.0, 7.0, keys[1], fips[2]) + _rows(fips[3:]))
    dropped, flat = {}, {}
    p = SB.write_submission(rows, "pf", ASOF, tmp_path, dropped=dropped,
                            flat=flat)
    d = pd.read_csv(p, dtype=str)
    assert set(d.location) == {fips[0], fips[1], fips[3]}
    assert flat == {fips[0]: "horizon 2 is 7 at every quantile",
                    fips[1]: "horizon 0 is 0 at every quantile"}
    # a forecast with no width at all is still a defect
    assert list(dropped) == [fips[2]] and "zero-width" in dropped[fips[2]]
    # the mark never reaches the file
    assert SB.FLATTENED not in d.columns
    assert not HC.failures(HC.check_file(p))


def test_a_flat_block_that_nothing_vouches_for_is_a_defect(tmp_path):
    """The mark says a block had width once. Rows without it, or with it on
    some of a block only, are refused as a point mass is."""
    fips = _fips()[:4]
    k = list(hz.HORIZONS)[1]
    half = [({**r} if i % 2 else
             {a: b for a, b in r.items() if a != SB.FLATTENED})
            for i, r in enumerate(_narrow(7.0, 7.4, k, fips[1]))]
    bare = [{a: b for a, b in r.items() if a != SB.FLATTENED}
            for r in _narrow(7.0, 7.4, k, fips[0])]
    dropped, flat = {}, {}
    SB.write_submission(bare + half + _narrow(7.0, 7.4, k, fips[2])
                        + _rows(fips[3:]), "pf", ASOF, tmp_path,
                        dropped=dropped, flat=flat)
    assert set(dropped) == set(fips[:2]) and set(flat) == {fips[2]}


@pytest.mark.parametrize("lo, hi, kept", [
    (1.6, 2.48, True), (7.0, 7.4, True), (90.0, 90.4, False),
    (40.0, 40.45, True), (500.0, 500.3, False), (7.0, 7.0, False)])
def test_a_range_under_one_percent_is_no_width(tmp_path, lo, hi, kept):
    fips = _fips()[:2]
    dropped, flat = {}, {}
    SB.write_submission(
        _narrow(lo, hi, list(hz.HORIZONS)[0], fips[0]) + _rows(fips[1:]),
        "pf", ASOF, tmp_path, dropped=dropped, flat=flat)
    assert (fips[0] in flat) is kept and (fips[0] in dropped) is not kept


@pytest.mark.parametrize("move", ["ceiling", "clip", "shrink"])
def test_a_block_the_limits_flatten_is_kept_and_named(tmp_path, move):
    """A block whose lower half is one value: the historical ceiling, or
    the upper-tail cap in either form, brings the rest to it."""
    from flubnf import tailcap as TC
    f, g = _fips()[:2]
    rows = [{**r, "value": 9 if r["output_type_id"] <= 0.5 else 9 + i}
            if r["horizon"] == 2 else r
            for i, r in enumerate(_rows([f]))]
    if move == "ceiling":
        rows, _ = TC.clip_rows_by_horizon(rows, {f: {2: 9.0}})
    else:
        # (the shrink form takes one exponent for the whole location: its
        # other horizons, far over this limit, are left out of it here)
        moved, _ = TC.cap_rows([r for r in rows if r["horizon"] == 2],
                               {f: 9.2}, mode=move)
        rows = moved + [r for r in rows if r["horizon"] != 2]
    assert {r["horizon"] for r in rows if r.get(SB.FLATTENED)} == {2}
    dropped, flat = {}, {}
    SB.write_submission(rows + _rows([g]), "pf", ASOF, tmp_path,
                        dropped=dropped, flat=flat)
    assert dropped == {}
    assert flat == {f: "horizon 2 is 9 at every quantile"}


@pytest.mark.parametrize("move", ["ceiling", "clip"])
def test_the_one_percent_rule_holds_where_the_limits_flatten(tmp_path, move):
    """500 to 502 is a range of 0.4%: brought to one value by a limit far
    under it, the block is refused, as it is when the rounding does it."""
    from flubnf import tailcap as TC
    f, g = _fips()[:2]
    rows = [{**r, "value": 500 + 2 * (r["output_type_id"] > 0.5)}
            for r in _rows([f])]
    if move == "clip":
        rows, _ = TC.cap_rows(rows, {f: 100.0}, mode="clip")
    else:
        rows, _ = TC.clip_rows_by_horizon(
            rows, {f: {h: 100.0 for h in range(4)}})
    assert {r["value"] for r in rows} == {500}
    dropped = {}
    SB.write_submission(rows + _rows([g]), "pf", ASOF, tmp_path,
                        dropped=dropped)
    assert "zero-width" in dropped[f]


def test_a_point_mass_is_not_vouched_for_by_the_limits(tmp_path):
    """The ceiling and the cap mark a block they flattened, never one that
    came to them with no width."""
    from flubnf import tailcap as TC
    f, g = _fips()[:2]
    rows = _narrow(7.0, 7.0, list(hz.HORIZONS)[1], f)
    for lim in (3.0, 7.0, 40.0):
        rows, _ = TC.clip_rows_by_horizon(rows, {f: {h: lim for h in range(4)}})
        for mode in TC.MODES:
            rows, _ = TC.cap_rows(rows, {f: lim}, mode=mode)
    assert not any(r["horizon"] == 1 and r.get(SB.FLATTENED) for r in rows)
    dropped = {}
    SB.write_submission(rows + _rows([g]), "pf", ASOF, tmp_path,
                        dropped=dropped)
    assert "zero-width" in dropped[f]


def test_the_mark_is_set_from_the_values_before_rounding():
    fips = _fips()[0]
    h = list(hz.HORIZONS)[0]
    def marked(rows):
        return {r["horizon"] for r in rows if r.get(SB.FLATTENED)}
    assert marked(_narrow(7.0, 7.4, h, fips)) == {int(h)}
    assert marked(_narrow(7.3, 7.3, h, fips)) == set()
    # 7.3 to 7.7 rounds to 7 and 8: nothing was flattened
    assert marked(_narrow(7.3, 7.7, h, fips)) == set()
    q = {float(p): 7.0 + 0.4 * p for p in SB.QUANTILES}
    even = {float(p): 7.3 for p in SB.QUANTILES}
    grid = {k: q for k in hz.HORIZONS}
    every = {int(k) for k in hz.HORIZONS}
    assert marked(SB.rows_from_quantiles(grid, fips, ASOF)) == every
    assert marked(SB.rows_from_quantiles({**grid, h: even}, fips, ASOF)) == (
        every - {int(h)})
    # an ordinary row carries nothing beside the hub's columns
    assert not any(SB.FLATTENED in r for r in _rows([fips]))


def test_one_line_names_every_flat_horizon():
    assert SB.flat_note({3: 0, 0: 2, 2: 0}) == (
        "horizon 0 is 2 at every quantile; horizons 2 and 3 are 0 at every "
        "quantile")
    assert SB.flat_note({-1: 1234}) == (
        "horizon -1 is 1,234 at every quantile")
    assert SB.flat_note({0: 1, 1: 1, 2: 1, 3: 1}) == (
        "horizons 0, 1, 2 and 3 are 1 at every quantile")


def test_validate_alone_still_refuses_a_flat_block():
    """The own-data export's check (custom_run) has no whole admissions to
    round to: one value there is a defect, marked or not."""
    f = _fips()[0]
    rows = _narrow(7.0, 7.4, list(hz.HORIZONS)[1], f)
    problems = SB.validate(pd.DataFrame(rows))
    assert len(problems) == 1 and "zero-width" in problems[0]


# --------------------------------- a defect in the optional rows alone

def _with_optional(fips, bad_minus1=(), bad_pmf=()):
    """Whole rows with a horizon -1 block and rate-change rows for each."""
    from app.core.categorical import CATS
    rows = _rows(fips)
    ref = SB.hub_reference_date(ASOF)
    day = str(ref.date())
    for f in fips:
        for i, q in enumerate(SB.QUANTILES):
            r = SB._quantile_row(day, -1, pd.Timestamp(ASOF), f, q, 10 + i)
            if f in bad_minus1:
                r = {**r, "value": 7}
            rows.append(r)
        for h in range(4):
            for c in CATS:
                rows.append({
                    "reference_date": day,
                    "target": SB.RATE_CHANGE_TARGET, "horizon": h,
                    "target_end_date": str(
                        (ref + pd.Timedelta(weeks=h)).date()),
                    "location": f, "output_type": "pmf",
                    "output_type_id": c,
                    "value": "0.9" if f in bad_pmf else "0.2"})
    return rows


def _kinds(path) -> dict:
    d = pd.read_csv(path, dtype=str)
    return {f: (int((g.horizon == "-1").sum()),
                int((g.output_type == "pmf").sum()),
                sorted(set(g[g.output_type == "quantile"].horizon)
                       - {"-1"}))
            for f, g in d.groupby("location")}


def test_a_defect_in_the_optional_rows_costs_only_those(tmp_path):
    """A horizon -1 block of no width, and rate-change chances that do not
    sum to 1: horizons 0 to 3 of both locations are written."""
    fips = _fips()[:4]
    req = ["0", "1", "2", "3"]
    dropped, cut, flat = {}, {}, {}
    p = SB.write_submission(
        _with_optional(fips, bad_minus1=fips[:1], bad_pmf=fips[1:2]), "pf",
        ASOF, tmp_path, dropped=dropped, cut=cut, flat=flat)
    assert dropped == {} and flat == {}
    assert {f: list(k) for f, k in cut.items()} == {
        fips[0]: ["horizon -1"], fips[1]: ["rate change"]}
    assert "zero-width" in cut[fips[0]]["horizon -1"]
    assert _kinds(p) == {fips[0]: (0, 20, req), fips[1]: (23, 0, req),
                         fips[2]: (23, 20, req), fips[3]: (23, 20, req)}
    assert not HC.failures(HC.check_file(p))


def test_both_optional_kinds_can_go_and_a_real_defect_still_drops(tmp_path):
    fips = _fips()[:3]
    rows = _with_optional(fips, bad_pmf=fips[:2])
    # the first location's horizon -1, one value throughout, is refused by
    # the hub's checks too; the second's own horizon 2 is
    rows = [dict(r, value=10**9 + (r["value"] if int(r["horizon"]) == 2
                                   else 0))
            if (r["output_type"] == "quantile"
                and (r["location"], int(r["horizon"])) in (
                    (fips[0], -1), (fips[1], 2))) else r for r in rows]
    dropped, cut, flat = {}, {}, {}
    p = SB.write_submission(rows, "pf", ASOF, tmp_path, dropped=dropped,
                            cut=cut, flat=flat)
    # rows the file does not hold are not named as flat in it
    assert flat == {}
    assert set(cut) == {fips[0]}
    assert set(cut[fips[0]]) == {"horizon -1", "rate change"}
    assert list(dropped) == [fips[1]]
    got = _kinds(p)
    assert got[fips[0]][:2] == (0, 0) and got[fips[0]][2] == ["0", "1", "2",
                                                             "3"]
    assert fips[1] not in got and got[fips[2]][:2] == (23, 20)


def test_each_optional_kind_is_given_its_own_reason(tmp_path):
    fips = _fips()[:2]
    rows = [dict(r, value=r["value"] + 10**9)
            if (r["location"], r["output_type"], int(r["horizon"]))
            == (fips[0], "quantile", -1) else r
            for r in _with_optional(fips, bad_pmf=fips[:1])]
    cut = {}
    SB.write_submission(rows, "pf", ASOF, tmp_path, cut=cut)
    why = cut[fips[0]]
    assert "population" in why["horizon -1"]
    assert "sum" not in why["horizon -1"]
    assert "sum" in why["rate change"]
    assert "population" not in why["rate change"]


def test_a_file_level_hub_check_is_never_split(tmp_path):
    """_hub_gate refuses a name defect outright: no location is dropped
    for it."""
    rows = _rows(_fips()[:3])
    tmp = tmp_path / "f.csv"
    pd.DataFrame(rows).to_csv(tmp, index=False, lineterminator="\n")
    with pytest.raises(ValueError, match="file_location"):
        SB._hub_gate(tmp, f"{REF}-{SB.hub_model_id('pf')}.csv",
                     "NAU_PyBNF-GroundHogCGR", hub_named=True)


def test_a_clean_file_is_written_as_before(tmp_path):
    """No defect: nothing dropped, every row written in order."""
    fips = _fips()
    rows = _rows(fips)
    dropped = {}
    p = SB.write_submission(rows, "pf", ASOF, tmp_path, dropped=dropped)
    assert dropped == {}
    want = pd.DataFrame(rows).to_csv(index=False, lineterminator="\n")
    assert p.read_text() == want


def test_the_run_records_the_dropped_location(pipeline_env, monkeypatch):
    """Through the pipeline: the dropped location is named in the run
    outcome, by location name, under its file; the run and the other file
    are unaffected."""
    real = SB.write_submission

    def _corrupt(rows, model, *a, **k):
        rows = list(rows)
        if model == "pf":
            f = rows[0]["location"]
            rows = _flatten(rows, f)
        return real(rows, model, *a, **k)
    monkeypatch.setattr(SB, "write_submission", _corrupt)
    names = pipeline_env["names"]
    _spec, out = _default_run(names)
    # nothing else is recorded: no flat block, no optional rows left out
    assert "submission_flat" not in out and "submission_cut" not in out
    assert not out.get("submission_errors"), out
    drops = out["submission_dropped"]
    assert list(drops) == [SB.hub_model_id("pf")]
    (name, why), = drops[SB.hub_model_id("pf")].items()
    assert name in names and "zero-width" in why
    d = pd.read_csv(out["submissions"][SB.hub_model_id("pf")], dtype=str)
    assert d.location.nunique() == 3
    json.dumps(out)


# ------------------------------------------ coverage on the pages

def test_the_pages_say_how_many_locations_and_why_one_is_missing(
        pipeline_env, monkeypatch):
    """The Output page and the run page: "3 of 4 locations", the missing
    location named with its reason; the other file's badge reads 4 of the
    hub's 5 (the run asked for the four states, not the US)."""
    from fastapi.testclient import TestClient
    from app.core.runs import Ledger
    from app.ui import server as srv
    from app.ui import shared as ui_shared
    real = SB.write_submission

    def _corrupt(rows, model, *a, **k):
        rows = list(rows)
        if model == "pf":
            rows = _flatten(rows, rows[0]["location"])
        return real(rows, model, *a, **k)
    monkeypatch.setattr(SB, "write_submission", _corrupt)
    _spec, out = _default_run(pipeline_env["names"])
    (name, _why), = out["submission_dropped"][SB.hub_model_id("pf")].items()
    rid = next(iter(Ledger().rows(1)))["run_id"]
    ui_shared._invalidate_scans()
    client = TestClient(srv.app)
    for url in ("/output", f"/runs/{rid}"):
        html = client.get(url).text
        assert "3 of 4 locations" in html and "1 missing" in html, url
        assert (f"<b>{name}</b>: left out of the file, its rows failed a "
                "check:") in html, url
        assert "zero-width" in html
        assert '<span class="uk-badge-t">4 of 5 locations</span>' in html, url


def test_each_missing_reason_is_named():
    from app.core import coverage as C
    o = {"pf_failures": {"New_York_r0": "FAIL: runner died",
                         "Utah": "FAIL: prepare: no data",
                         "Iowa": "FAIL: prepare: Iowa: abstained: ..."},
         "pf_anchor_notes": {"Iowa": "abstained: newest reported week "
                                     "2026-09-12 is 3 weeks before the as-of",
                             "Ohio": "anchored on 2026-09-26: 1 newer "
                                     "week(s) unreported"},
         "analogue_anchor_notes": {"Utah": "no forecast: newest week reads 0"},
         "submission_dropped": {"X-pf": {"Texas": "h=0: zero-width"}},
         "data_flags": {"pf": [{"location": "Maine", "week": "2026-10-03",
                                "rule": "zero after nonzero",
                                "value": 0.0}], "analogue": []}}
    req = ["New York", "Utah", "Iowa", "Ohio", "Texas", "Maine"]
    c = C.file_coverage(o, "pf", "X-pf", req, {"Ohio", "Maine"},
                        hub_total=53)
    why = dict(c["missing"])
    assert c["n"] == 2 and c["of"] == 6 and c["not_requested"] == 47
    assert why["New York"] == "the fit failed: runner died"
    assert why["Utah"] == "the fit could not be prepared: no data"
    assert why["Iowa"].startswith("abstained: newest reported week")
    assert why["Texas"].startswith("left out of the file")
    moved = dict(c["moved"])
    assert moved["Ohio"].startswith("anchored on 2026-09-26")
    assert moved["Maine"] == ("newest week 2026-10-03 set aside "
                              "(zero after nonzero)")
    g = C.file_coverage(o, "analogue", "X-gh", ["Utah", "Ohio"], {"Ohio"})
    assert dict(g["missing"])["Utah"] == "no forecast: newest week reads 0"
    assert g["moved"] == [] and g["not_requested"] == 0


def test_rows_refused_at_every_location_are_said_to_be(
        pipeline_env, monkeypatch):                         # noqa: F811
    """No horizon -1 rows are left in the file: its note says the checks
    refused them, and does not say the model had none."""
    real = SB.write_submission

    def _odd(rows, model, *a, **k):
        return real([{**r, "value": 7} if str(r["horizon"]) == "-1" else r
                     for r in rows], model, *a, **k)
    monkeypatch.setattr(SB, "write_submission", _odd)
    _spec, out = _default_run(pipeline_env["names"],
                              knobs={"output.horizon_minus1": 1})
    said = out["optional_rows"][SB.hub_model_id("pf")]
    assert said["horizon -1"] == 0
    assert said["why"] == ("no horizon -1 rows: the file's checks refused "
                           "them for every location that had them")


def test_the_pages_name_flat_horizons_and_cut_optional_rows(
        pipeline_env, monkeypatch):                         # noqa: F811
    """The run page and Output flag both, by location name, in the file's
    own coverage list; the location still counts as in the file."""
    from fastapi.testclient import TestClient
    from app.core.runs import Ledger
    from app.ui import server as srv
    from app.ui import shared as ui_shared
    real = SB.write_submission

    def _odd(rows, model, *a, **k):
        rows = list(rows)
        if model == "pf":
            locs = list(dict.fromkeys(r["location"] for r in rows))
            rows = [{**r, "value": 7, SB.FLATTENED: True}
                    if (r["location"], str(r["horizon"]))
                    == (locs[0], "1") else r for r in rows]
            rows = [{**r, "value": 7}
                    if (r["location"], str(r["horizon"]))
                    == (locs[1], "-1") else r for r in rows]
        return real(rows, model, *a, **k)
    monkeypatch.setattr(SB, "write_submission", _odd)
    names = pipeline_env["names"]
    _spec, out = _default_run(names, knobs={"output.horizon_minus1": 1})
    mid = SB.hub_model_id("pf")
    assert "submission_dropped" not in out
    (flat_loc, flat_why), = out["submission_flat"][mid].items()
    (cut_loc, cut_why), = out["submission_cut"][mid].items()
    assert flat_why == "horizon 1 is 7 at every quantile"
    assert cut_why.startswith("no horizon -1 rows: ")
    assert {flat_loc, cut_loc} <= set(names) and flat_loc != cut_loc
    # the run's own count of the optional rows is the file's
    d = pd.read_csv(out["submissions"][mid], dtype=str)
    assert d[d.horizon == "-1"].location.nunique() == len(names) - 1
    assert out["optional_rows"][mid]["horizon -1"] == len(names) - 1
    rid = next(iter(Ledger().rows(1)))["run_id"]
    ui_shared._invalidate_scans()
    client = TestClient(srv.app)
    for url in ("/output", f"/runs/{rid}"):
        page = client.get(url).text
        assert "1 with no spread" in page, url
        assert "1 without optional rows" in page, url
        assert f"<b>{flat_loc}</b>: {flat_why}" in page, url
        assert f"<b>{cut_loc}</b>: no horizon -1 rows" in page, url
        assert "missing" not in page.split("uk-badge-t")[1][:40]
    json.dumps(out)

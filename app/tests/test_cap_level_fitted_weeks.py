"""The upper-tail cap's level reads the weeks each member fitted
(app/ui/pipeline.py _fitted_obs).

What is held here:
  * a state set aside in the Data issues box takes its limit from the
    weeks before the set-aside week, for both members, and the run record
    names the week (tail_cap["level_left_out"]);
  * a zero-anchor "level" state keeps its limit: the Groundhog's level rule
    forecasts from the 0 week and the filter fits it (the lane's toy:
    46.67, not 80.0);
  * two weeks set aside both leave, and each member reads its own weeks;
  * a location with no observed weeks is left alone, and the record names
    only the locations a member forecast (in a filter-only run that
    includes the Groundhog, which still runs for the pages);
  * weeks_to_drop leaves the newest rows out of every location's level;
  * a run with no choice, no rule and no weeks_to_drop takes its limits
    from the reported weeks as before, writes the same files and records
    tail_cap without the new key;
  * when the filter's rows exceed the limit, the Oracle SIHRS file is cut
    at the new limit, not the old one.

No hub and no engine: the console fixture of test_oracle_step, with fake
engines that trim and record as the real ones do (the filter's cells.json
data_flags, the Groundhog's flags list), the real Oracle step and the real
cap.
"""
import csv
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import app.core.runs as runs_mod                             # noqa: E402
import flubnf.tailcap as tc                                  # noqa: E402
from app.core import horizons as hz                          # noqa: E402
from app.core import knobs as K                              # noqa: E402
from app.core import missing as MS                           # noqa: E402
from app.core.runs import Ledger, RunSpec                    # noqa: E402
from app.ui import pipeline as ui_pipeline                   # noqa: E402
from app.ui.routes import forecast as ui_forecast            # noqa: E402

from test_oracle_step import ASOF, FIPS, console, hubfiles   # noqa: E402,F401

W1, W2, W3 = "2097-12-14", "2097-12-21", "2097-12-28"
OBS = {"Ohio": [[W1, 40.0], [W2, 60.0], [W3, 80.0], [ASOF, 5.0]],
       "Utah": [[W1, 10.0], [W2, 12.0], [W3, 14.0], [ASOF, 16.0]]}


def _outcome(**by_member) -> dict:
    """An outcome whose data_flags hold, per member, (location, week, rule)
    rows as the pipeline gathers them."""
    return {"data_flags": {m: [{"location": loc, "week": wk, "value": 0.0,
                                "rule": rule} for loc, wk, rule in rows]
                           for m, rows in by_member.items()}}


def _values(series, m, loc):
    return [v for _, v in series[m][loc]]


# ------------------------------------------------------------ _fitted_obs

@pytest.mark.parametrize("outcome", [{}, None, {"data_flags": {}},
                                     {"data_flags": {"pf": [], "analogue": []}}])
def test_no_choice_no_rule_no_trim_reads_the_reported_weeks(outcome):
    series, left = ui_pipeline._fitted_obs(OBS, 0, outcome)
    assert left == {}
    assert series == {"pf": OBS, "analogue": OBS}


def test_a_set_aside_week_leaves_that_states_level_for_both_members():
    out = _outcome(pf=[("Ohio", ASOF, MS.SET_ASIDE_RULE)],
                   analogue=[("Ohio", ASOF, MS.SET_ASIDE_RULE)])
    series, left = ui_pipeline._fitted_obs(OBS, 0, out)
    for m in ("pf", "analogue"):
        assert _values(series, m, "Ohio") == [40.0, 60.0, 80.0]
        assert series[m]["Utah"] == OBS["Utah"]
    assert left == {"pf": {"Ohio": [ASOF]}, "analogue": {"Ohio": [ASOF]}}
    # the limit: 10x the larger of (60, 80, 5)'s mean and 5 was 483.3;
    # on the weeks the members fitted it is 10x the larger of 60 and 80
    assert tc.limit_for(10, _values(series, "pf", "Ohio"),
                        level="larger") == 800.0
    assert round(tc.limit_for(10, [v for _, v in OBS["Ohio"]],
                              level="larger"), 1) == 483.3


def test_a_missing_data_rule_leaves_its_week_out_too():
    out = _outcome(pf=[("Ohio", ASOF, "partial week")],
                   analogue=[("Ohio", ASOF, "partial week")])
    series, left = ui_pipeline._fitted_obs(OBS, 0, out)
    assert _values(series, "analogue", "Ohio") == [40.0, 60.0, 80.0]
    assert left == {"pf": {"Ohio": [ASOF]}, "analogue": {"Ohio": [ASOF]}}


def test_a_zero_anchor_level_state_keeps_its_limit():
    """The lane's toy: weeks 4, 6, 8, 0 and the Groundhog's "level" rule.
    The Groundhog forecast from the 0 week and the filter fitted it, so
    neither member's level leaves it out: 46.67, not 80.0."""
    obs = {"Ohio": [[W1, 4.0], [W2, 6.0], [W3, 8.0], [ASOF, 0.0]]}
    out = _outcome(pf=[],
                   analogue=[("Ohio", ASOF, f"{MS.ZERO_ANCHOR_NOTE} level")])
    series, left = ui_pipeline._fitted_obs(obs, 0, out)
    assert left == {} and series == {"pf": obs, "analogue": obs}
    for m in ("pf", "analogue"):
        lim = tc.limit_for(10, _values(series, m, "Ohio"), level="larger")
        assert round(lim, 2) == 46.67
    # what leaving the 0 week out would have given (the prototype's flaw)
    assert tc.limit_for(10, [4.0, 6.0, 8.0], level="larger") == 80.0


def test_a_state_left_out_leaves_no_week_out():
    out = _outcome(pf=[("Ohio", ASOF, MS.LEFT_OUT_RULE)],
                   analogue=[("Ohio", ASOF, MS.LEFT_OUT_RULE)])
    series, left = ui_pipeline._fitted_obs(OBS, 0, out)
    assert left == {} and series == {"pf": OBS, "analogue": OBS}


def test_weeks_to_drop_leaves_the_newest_rows_of_every_location_out():
    series, left = ui_pipeline._fitted_obs(OBS, 1, {})
    for m in ("pf", "analogue"):
        assert _values(series, m, "Ohio") == [40.0, 60.0, 80.0]
        assert _values(series, m, "Utah") == [10.0, 12.0, 14.0]
    assert left == {m: {"Ohio": [ASOF], "Utah": [ASOF]}
                    for m in ("pf", "analogue")}


@pytest.mark.parametrize("k", [4, 5, 7])
def test_more_weeks_dropped_than_reported_leaves_no_level(k):
    """Four rows: dropping 4, 5 or 7 leaves none (5 and 7 lie between the
    row count and twice it, where a plain negative slice would keep rows)."""
    series, left = ui_pipeline._fitted_obs(OBS, k, {})
    assert series["pf"]["Ohio"] == [] and series["analogue"]["Utah"] == []
    assert left["pf"]["Ohio"] == [W1, W2, W3, ASOF]
    assert math.isnan(tc.limit_for(10, [], level="larger"))


def test_weeks_to_drop_and_a_set_aside_together():
    """The engines drop weeks_to_drop first; a set-aside then names the
    newest week left, and both leave the level, oldest first."""
    out = _outcome(pf=[("Ohio", W3, MS.SET_ASIDE_RULE)],
                   analogue=[("Ohio", W3, MS.SET_ASIDE_RULE)])
    series, left = ui_pipeline._fitted_obs(OBS, 1, out)
    assert _values(series, "pf", "Ohio") == [40.0, 60.0]
    assert left["pf"]["Ohio"] == [W3, ASOF] == left["analogue"]["Ohio"]
    assert left["pf"]["Utah"] == [ASOF]


def test_two_weeks_set_aside_both_leave():
    """The box sets aside up to two weeks (1 or 2 zeros after a week of 10
    or more): both leave each member's level."""
    rows = [("Ohio", W3, MS.SET_ASIDE_RULE), ("Ohio", ASOF, MS.SET_ASIDE_RULE)]
    series, left = ui_pipeline._fitted_obs(OBS, 0, _outcome(pf=rows,
                                                            analogue=rows))
    for m in ("pf", "analogue"):
        assert _values(series, m, "Ohio") == [40.0, 60.0]
    assert left == {m: {"Ohio": [W3, ASOF]} for m in ("pf", "analogue")}
    assert tc.limit_for(10, [40.0, 60.0], level="larger") == 600.0


def test_weeks_are_matched_on_their_date():
    """A week written with a time part matches the flag's date, and the
    record names the date."""
    obs = {"Ohio": [[f"{w}T00:00:00", v] for w, v in OBS["Ohio"]]}
    series, left = ui_pipeline._fitted_obs(
        obs, 0, _outcome(pf=[("Ohio", f"{ASOF} 00:00:00", MS.SET_ASIDE_RULE)]))
    assert _values(series, "pf", "Ohio") == [40.0, 60.0, 80.0]
    assert left == {"pf": {"Ohio": [ASOF]}}


def test_each_member_reads_its_own_weeks():
    out = _outcome(pf=[("Ohio", ASOF, "trailing zero")], analogue=[])
    series, left = ui_pipeline._fitted_obs(OBS, 0, out)
    assert _values(series, "pf", "Ohio") == [40.0, 60.0, 80.0]
    assert series["analogue"]["Ohio"] == OBS["Ohio"]
    assert left == {"pf": {"Ohio": [ASOF]}}


def test_a_flag_on_a_week_not_read_leaves_nothing_out():
    out = _outcome(pf=[("Ohio", "2097-11-30", MS.SET_ASIDE_RULE),
                       ("Texas", ASOF, MS.SET_ASIDE_RULE)])
    series, left = ui_pipeline._fitted_obs(OBS, 0, out)
    assert left == {} and series["pf"] == OBS


def test_scope_limits_what_the_record_names_not_the_series():
    series, left = ui_pipeline._fitted_obs(
        OBS, 1, {}, scope={"pf": {"Utah"}, "analogue": {"Ohio", "Utah"}})
    assert left == {"pf": {"Utah": [ASOF]},
                    "analogue": {"Ohio": [ASOF], "Utah": [ASOF]}}
    assert _values(series, "pf", "Ohio") == [40.0, 60.0, 80.0]
    _, none = ui_pipeline._fitted_obs(OBS, 1, {}, scope={})
    assert none == {}


def test_the_members_come_from_knobs_members(monkeypatch):
    """_fitted_obs reads the members from knobs.MEMBERS (the two storage
    keys), not from names of its own."""
    assert K.MEMBERS == ("pf", "analogue")
    monkeypatch.setattr(K, "MEMBERS", ("pf",))
    series, left = ui_pipeline._fitted_obs(OBS, 1, {})
    assert set(series) == {"pf"} and set(left) == {"pf"}


def test_obs_is_not_changed():
    before = json.dumps(OBS)
    ui_pipeline._fitted_obs(OBS, 2, _outcome(
        pf=[("Ohio", W2, MS.SET_ASIDE_RULE)]))
    assert json.dumps(OBS) == before


# ------------------------------------------------------- through _run_all

def _set_newest(src: Path, dst: Path, name: str, value: float) -> None:
    """Copy the fixture vintage with `name`'s as-of row set to `value`."""
    rows = list(csv.reader(open(src, newline="")))
    for r in rows[1:]:
        if r[0] == ASOF and r[2] == name:
            r[3] = str(value)
    with open(dst, "w", newline="") as fh:
        csv.writer(fh, lineterminator="\n").writerows(rows)


def _reported(vf: Path, name: str) -> list:
    """The pipeline's obs for one location: the newest 15 rows to ASOF."""
    t = pd.read_csv(vf, dtype={"location": str})
    g = t[t.location_name == name].sort_values("date")
    g = g[g.date <= ASOF].tail(15)
    return [float(v) for v in g.value if np.isfinite(v)]


@pytest.fixture
def engines(console, hubfiles, tmp_path, monkeypatch):
    """The console with fake engines that trim and record as the real ones
    do, wide forecasts from both (their upper tails reach past every limit
    here, their medians stay under them), and a spy on the cap. Returns
    {"set_ohio": a function that sets Ohio's newest week and returns the
    vintage, "seen": each cap_rows call's rows, limits and mode (the
    filter's first), "real_cap_rows": the unpatched cap_rows}."""
    import app.core.data as data_mod
    import app.core.engines.analogue as an_engine
    import app.core.engines.pf as pf_engine
    import flubnf.settings as fs
    from app.core import oracle as oracle_mod
    from app.core.submit import QUANTILES

    monkeypatch.setattr(fs, "LOCATIONS", hubfiles["locations"])
    vf = tmp_path / "changed" / f"target-hospital-admissions_{ASOF}.csv"
    vf.parent.mkdir()

    def set_ohio(value):
        _set_newest(hubfiles["vintage"], vf, "Ohio", value)
        monkeypatch.setattr(data_mod, "vintage_path", lambda d: vf)
        monkeypatch.setattr(oracle_mod, "vintage_path", lambda d: vf)
        return vf

    def flags_for(spec, loc, member):
        t = pd.read_csv(vf, dtype={"location": str})
        g = t[(t.location_name == loc) & (t.date <= spec.forecast_date)]
        g = g.sort_values("date")
        weeks, vals = list(g.date), [float(v) for v in g.value]
        k = int(spec.weeks_to_drop or 0)
        weeks, vals = weeks[:len(weeks) - k], vals[:len(vals) - k]
        got, _ = MS.trim_flags(weeks, vals, MS.rules_for(spec.extra, loc, member))
        rows = [{"week": weeks[i], "rule": why, "value": vals[i]}
                for i, why in got]
        za = MS.rules_for(spec.extra, loc, member).get(MS.ZERO_ANCHOR_KEY)
        if member == "analogue" and not got and za and vals and vals[-1] <= 0:
            rows.append({"week": weeks[-1], "value": vals[-1],
                         "rule": f"{MS.ZERO_ANCHOR_NOTE} {za}"})
        return rows

    # a Groundhog whose upper tail also reaches past the limits here
    an_q = {h: {float(L): 20.0 * 1.35 ** i + int(h)
                for i, L in enumerate(QUANTILES)}
            for h in hz.HORIZONS}

    def an_run(spec, flags=None, **kw):
        if flags is not None:
            for loc in spec.locations:
                flags.extend({"location": loc, **f}
                             for f in flags_for(spec, loc, "analogue"))
        return {loc: {h: dict(q) for h, q in an_q.items()}
                for loc in spec.locations}
    monkeypatch.setattr(an_engine, "run", an_run)

    def prepare(spec, w):
        Path(w).mkdir(parents=True, exist_ok=True)
        cells = []
        for loc in spec.locations:
            fl = flags_for(spec, loc, "pf")
            cells.append({"key": f"{loc}_r0", "location": loc, "replicate": 0,
                          "weeks_dropped": int(spec.weeks_to_drop or 0) + len(fl),
                          **({"data_flags": fl} if fl else {})})
        (Path(w) / "cells.json").write_text(json.dumps(cells))
        return cells
    monkeypatch.setattr(pf_engine, "prepare", prepare)

    rng = np.random.default_rng(7)
    wide = {}
    for loc in ("Ohio", "Utah"):
        x0 = 120.0 * rng.lognormal(0.0, 1.4, 400)
        wide[loc] = {hz.ORIGIN: x0.tolist(),
                     **{h: (x0 * np.exp(0.08 * (int(h) + 1))).tolist()
                        for h in hz.HORIZONS}}
    monkeypatch.setattr(pf_engine, "collect",
                        lambda w: {loc: {h: list(v) for h, v in s.items()}
                                   for loc, s in wide.items()})

    seen = []
    real_cap_rows = tc.cap_rows

    def cap_spy(rows, limits, mode=tc.MODE_PRODUCTION, floor=0.0):
        seen.append({"rows": [dict(r) for r in rows], "limits": dict(limits),
                     "mode": mode, "floor": floor})
        return real_cap_rows(rows, limits, mode=mode, floor=floor)
    monkeypatch.setattr(tc, "cap_rows", cap_spy)
    return {"set_ohio": set_ohio, "seen": seen, "real_cap_rows": real_cap_rows}


CAP = {"output.tail_cap": 10.0, "output.tail_level": "larger",
       "output.tail_mode": "shrink"}


def _run(choice=None, weeks_to_drop=0, knobs=CAP,
         locations=("Ohio", "Utah"), engine="all"):
    extra = K.write_extra(dict(knobs), ui_forecast._run_extra(2, "vintage"))
    if choice is not None:
        extra[MS.CHOICES_KEY] = {"states": {"Ohio": choice}}
    spec = RunSpec(engine=engine, forecast_date=ASOF, locations=list(locations),
                   weeks_to_drop=weeks_to_drop, extra=extra)
    ui_pipeline._run_all(spec)
    row = Ledger().rows(1)[0]
    out = json.loads(row["outcome"])
    assert row["status"] in ("ok", "partial"), out
    return spec, out


def _files(out) -> dict:
    return {mid: Path(p).read_bytes() for mid, p in out["submissions"].items()}


def _ohio_rows(rows) -> dict:
    """Ohio's quantile rows {(horizon, level): value}, from the writer's
    dicts or a file's (whose fields read as text)."""
    return {(int(r["horizon"]), float(r["output_type_id"])): float(r["value"])
            for r in rows if str(r["location"]) == FIPS["Ohio"]
            and r.get("output_type") == "quantile"
            and r.get("target") == tc.TARGET}


def _old_level(monkeypatch):
    """The cap's level as it was: every member reads obs as reported."""
    monkeypatch.setattr(ui_pipeline, "_fitted_obs",
                        lambda obs, k, outcome, scope=None:
                        ({m: obs for m in ("pf", "analogue")}, {}))


SET_ASIDE = {"choice": "set_aside", "issue": "collapsed", "week": ASOF,
             "reported": [[ASOF, 5.0]], "followed": True}


def test_a_set_aside_state_takes_its_limit_from_the_weeks_fitted(engines):
    vf = engines["set_ohio"](5.0)
    spec, out = _run(SET_ASIDE)
    assert out["tail_cap"]["level_left_out"] == {"pf": {"Ohio": [ASOF]},
                                                 "analogue": {"Ohio": [ASOF]}}
    reported = _reported(vf, "Ohio")
    assert reported[-1] == 5.0
    new = 10.0 * tc.cap_level(reported[:-1], "larger")
    old = 10.0 * tc.cap_level(reported, "larger")
    assert new > 1.2 * old
    pf_call, an_call = engines["seen"]
    for call in (pf_call, an_call):
        assert call["limits"][FIPS["Ohio"]] == new
        assert call["limits"][FIPS["Utah"]] == 10.0 * tc.cap_level(
            _reported(vf, "Utah"), "larger")
    # the engines set the week aside: both record it
    assert {f["week"] for m in ("pf", "analogue")
            for f in out["data_flags"][m]} == {ASOF}


def test_the_filters_rows_past_the_limit_are_cut_at_the_new_limit(engines):
    """The Oracle SIHRS file changes: its Ohio rows reach past both limits,
    and the file holds them at the new one."""
    vf = engines["set_ohio"](5.0)
    _, out = _run(SET_ASIDE)
    pf_call = engines["seen"][0]
    rows_in, lim = pf_call["rows"], pf_call["limits"]
    new, ohio = lim[FIPS["Ohio"]], _ohio_rows(pf_call["rows"])
    old = 10.0 * tc.cap_level(_reported(vf, "Ohio"), "larger")
    assert max(ohio.values()) > new > old
    assert out["tail_cap"]["cells"]["pf"] > 0
    pf_file = next(p for m, p in out["submissions"].items()
                   if "OracleSIHRS" in m)
    written = _ohio_rows(csv.DictReader(open(pf_file, newline="")))
    want, _ = engines["real_cap_rows"](rows_in, lim, mode="shrink")
    assert written == _ohio_rows(want)
    # the worst horizon's 97.5% meets the new limit, within half an admission
    top = max(v for (h, q), v in written.items() if q == 0.975)
    assert abs(top - new) <= 0.5
    was, _ = engines["real_cap_rows"](rows_in, {**lim, FIPS["Ohio"]: old},
                                      mode="shrink")
    assert written != _ohio_rows(was)
    assert max(v for (h, q), v in _ohio_rows(was).items()
               if q == 0.975) <= old + 0.5


def test_a_set_aside_run_writes_other_files_than_the_old_level(
        engines, monkeypatch):
    engines["set_ohio"](5.0)
    _, out_new = _run(SET_ASIDE)
    _old_level(monkeypatch)
    _, out_old = _run(SET_ASIDE)
    new, old = _files(out_new), _files(out_old)
    assert set(new) == set(old)
    assert all(new[m] != old[m] for m in new)
    assert "level_left_out" not in out_old["tail_cap"]


def test_a_run_with_no_choice_writes_what_it_wrote_before(engines,
                                                          monkeypatch):
    """Ohio's newest week is the same partial 5 and no state is set aside:
    the limits are read from the reported weeks, the files and the
    record are those of the old level."""
    vf = engines["set_ohio"](5.0)
    _, out_new = _run()
    assert "data_flags" not in out_new
    assert "level_left_out" not in out_new["tail_cap"]
    for call in engines["seen"]:
        for loc in ("Ohio", "Utah"):
            assert call["limits"][FIPS[loc]] == 10.0 * tc.cap_level(
                _reported(vf, loc), "larger")
    _old_level(monkeypatch)
    _, out_old = _run()
    assert _files(out_new) == _files(out_old)
    assert out_new["tail_cap"] == out_old["tail_cap"]


def test_a_zero_anchor_level_state_keeps_its_limit_in_a_run(engines):
    vf = engines["set_ohio"](0.0)
    choice = {"choice": "level", "issue": "zero", "week": ASOF,
              "reported": [[ASOF, 0.0]], "followed": True}
    _, out = _run(choice)
    # the Groundhog forecast from the 0 week (a zero-anchor row), the
    # filter fitted it (no row): neither level leaves it out
    assert [f["rule"] for f in out["data_flags"]["analogue"]] == [
        f"{MS.ZERO_ANCHOR_NOTE} level"]
    assert out["data_flags"]["pf"] == []
    assert "level_left_out" not in out["tail_cap"]
    reported = _reported(vf, "Ohio")
    assert reported[-1] == 0.0
    for call in engines["seen"]:
        assert call["limits"][FIPS["Ohio"]] == 10.0 * tc.cap_level(
            reported, "larger")


def test_weeks_to_drop_leaves_the_newest_week_out_of_every_level(engines):
    vf = engines["set_ohio"](5.0)
    _, out = _run(weeks_to_drop=1)
    assert out["tail_cap"]["level_left_out"] == {
        m: {"Ohio": [ASOF], "Utah": [ASOF]} for m in ("pf", "analogue")}
    for call in engines["seen"]:
        for loc in ("Ohio", "Utah"):
            assert call["limits"][FIPS[loc]] == 10.0 * tc.cap_level(
                _reported(vf, loc)[:-1], "larger")


def test_a_run_without_the_cap_records_none(engines):
    engines["set_ohio"](5.0)
    _, out = _run(SET_ASIDE, knobs={"oracle.w": 0.25})
    assert "tail_cap" not in out and engines["seen"] == []
    assert out["data_flags"]["pf"] and out["data_flags"]["analogue"]


def test_results_json_keeps_the_reported_weeks(engines):
    """The cap alone reads the fitted weeks here; results.json's observed
    weeks stay as reported (the ceiling, the report and Home are a later
    change)."""
    engines["set_ohio"](5.0)
    _, out = _run(SET_ASIDE)
    row = Ledger().rows(1)[0]
    res = json.loads((runs_mod.APP_STATE / "workroots" / row["run_id"]
                      / "results.json").read_text())
    assert res["observed"]["Ohio"][-1] == [ASOF, 5.0]


def test_two_weeks_set_aside_in_a_run(engines):
    """Ohio's newest two weeks read 0 and both are set aside: both limits
    come from the weeks before them."""
    vf = engines["set_ohio"](0.0)
    rows = list(csv.reader(open(vf, newline="")))
    for r in rows[1:]:
        if r[0] == W3 and r[2] == "Ohio":
            r[3] = "0.0"
    with open(vf, "w", newline="") as fh:
        csv.writer(fh, lineterminator="\n").writerows(rows)
    choice = {"choice": "set_aside", "issue": "zero", "week": ASOF,
              "reported": [[W3, 0.0], [ASOF, 0.0]], "followed": True}
    _, out = _run(choice)
    assert out["tail_cap"]["level_left_out"] == {
        m: {"Ohio": [W3, ASOF]} for m in ("pf", "analogue")}
    reported = _reported(vf, "Ohio")
    assert reported[-2:] == [0.0, 0.0]
    for call in engines["seen"]:
        assert call["limits"][FIPS["Ohio"]] == 10.0 * tc.cap_level(
            reported[:-2], "larger")


def test_each_member_takes_its_own_limit_in_a_run(engines, monkeypatch):
    """Only the filter records Ohio's set-aside week: the Oracle SIHRS
    limit leaves it out and the Groundhog's reads it."""
    import app.core.engines.analogue as an_engine
    vf = engines["set_ohio"](5.0)
    inner = an_engine.run
    monkeypatch.setattr(an_engine, "run",
                        lambda spec, flags=None, **kw: inner(spec, flags=None))
    _, out = _run(SET_ASIDE)
    assert out["tail_cap"]["level_left_out"] == {"pf": {"Ohio": [ASOF]}}
    reported = _reported(vf, "Ohio")
    pf_call, an_call = engines["seen"]
    assert pf_call["limits"][FIPS["Ohio"]] == 10.0 * tc.cap_level(
        reported[:-1], "larger")
    assert an_call["limits"][FIPS["Ohio"]] == 10.0 * tc.cap_level(
        reported, "larger")


def test_a_location_with_no_observed_weeks_is_left_alone(engines):
    """The filter forecasts Utah too, but the run's observed weeks hold
    Ohio only: Utah gets no limit and the run goes on."""
    engines["set_ohio"](5.0)
    _, out = _run(SET_ASIDE, locations=("Ohio",))
    for call in engines["seen"]:
        assert math.isnan(call["limits"][FIPS["Utah"]])
        assert not math.isnan(call["limits"][FIPS["Ohio"]])
    pf_call = engines["seen"][0]
    utah = [r for r in pf_call["rows"] if r["location"] == FIPS["Utah"]]
    capped, _ = engines["real_cap_rows"](utah, pf_call["limits"], mode="shrink")
    assert utah and capped == utah


def test_the_record_names_only_locations_a_member_forecast(engines,
                                                          monkeypatch):
    """California is in the run but neither member forecasts it: with
    weeks_to_drop it is not named. A Groundhog-only run names no filter
    weeks."""
    import app.core.engines.analogue as an_engine
    engines["set_ohio"](5.0)
    inner = an_engine.run

    def without_california(spec, flags=None, **kw):
        return {loc: q for loc, q in inner(spec, flags=flags).items()
                if loc != "California"}
    monkeypatch.setattr(an_engine, "run", without_california)
    _, out = _run(weeks_to_drop=1, locations=("Ohio", "Utah", "California"))
    assert out["tail_cap"]["level_left_out"] == {
        m: {"Ohio": [ASOF], "Utah": [ASOF]} for m in ("pf", "analogue")}
    del engines["seen"][:]
    _, out = _run(weeks_to_drop=1, engine="analogue")
    assert out["tail_cap"]["level_left_out"] == {
        "analogue": {"Ohio": [ASOF], "Utah": [ASOF]}}


def test_a_filter_only_run_names_the_groundhogs_weeks_too(engines):
    """In a filter-only run the Groundhog still runs, for the pages, and
    writes no file; the record names its weeks too, as tail_cap's cells
    already count its rows."""
    engines["set_ohio"](5.0)
    _, out = _run(weeks_to_drop=1, engine="pf")
    assert out["submissions"] and all(
        "OracleSIHRS" in m for m in out["submissions"])
    assert out["tail_cap"]["level_left_out"] == {
        m: {"Ohio": [ASOF], "Utah": [ASOF]} for m in ("pf", "analogue")}
    assert "analogue" in out["tail_cap"]["cells"]

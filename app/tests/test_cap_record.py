"""What the upper-tail cap did, recorded and said (flubnf.tailcap
.cap_record, app/ui/pipeline.py, coverage.py, report_grid.attach_cap).

What is held here:
  * a run records, per member and location, the cap's level, its limit, the
    exponent and the horizon that set it, read from the rows the cap was
    given, and the files are the ones the cap alone would write;
  * weeks that cannot be read are recorded (obs_error), the cap and the
    ceiling name the locations they could not act on, and such a run is
    not complete; the names come from the packaged list without a hub's;
  * the marked locations are named on the Output page, the run page and
    the report, with a location a file lacks and a file withheld;
  * where the hub's file was sent without the horizon that set the
    exponent, the run page and the report say so, the report once the
    submitted record is read.
"""
import csv
import html
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import app.core.runs as runs_mod                             # noqa: E402
import flubnf.settings as fs                                 # noqa: E402
import flubnf.tailcap as tc                                  # noqa: E402
from app.core import archive_record as AR                    # noqa: E402
from app.core import coverage as C                           # noqa: E402
from app.core import knobs as K                              # noqa: E402
from app.core import report_grid as G                        # noqa: E402
from app.core import report_v2, submitted                    # noqa: E402
from app.core import run_label as RL                         # noqa: E402
from app.core import submit as SB                            # noqa: E402
from app.core.runs import Ledger                             # noqa: E402

from test_cap_level_fitted_weeks import (                    # noqa: E402,F401
    CAP, FIPS, SET_ASIDE, _ohio_rows, _reported, _run, console, engines,
    hubfiles)
from test_oracle_step import ASOF                            # noqa: E402
from test_report_design_pass import _bundle                  # noqa: E402
from test_report_grid import _filed                          # noqa: E402

ROUND = "2098-01-10"          # the round of the report's bundle
OR, GH = SB.hub_model_id("pf"), SB.hub_model_id("analogue")


def _hub_holds(files: dict, rnd=ROUND) -> None:
    """The submitted record: {hub id: (runs, {code: [horizons]})}."""
    p = submitted.record_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"version": submitted.VERSION, "rounds": {rnd: {
        "runs": sorted({r for rs, _ in files.values() for r in rs}),
        "files": {m: {"runs": list(rs), "locations": sorted(hz),
                      "horizons": {tc.TARGET: hz}}
                  for m, (rs, hz) in files.items()}}}}), encoding="utf-8")


# ------------------------------------------------------------- the record

def test_a_run_records_what_the_cap_did_to_each_location(engines):  # noqa: F811
    vf = engines["set_ohio"](5.0)
    _, out = _run()
    rec = out["tail_cap"]
    assert set(rec["by_location"]) == {"pf", "analogue"}
    assert "unapplied" not in rec and "obs_error" not in out
    for m, call in zip(("pf", "analogue"), engines["seen"]):
        got = rec["by_location"][m]
        assert set(got) == {"Ohio", "Utah"}
        ks = tc.exponents(call["rows"], call["limits"])
        for loc, r in got.items():
            level = tc.cap_level(_reported(vf, loc), "larger")
            k, h = ks[FIPS[loc]]
            assert r["level"] == round(level, 4)
            assert r["limit"] == round(10 * level, 4)
            assert r["k"] == round(k, 4) < 1 and r["horizon"] == int(h)
    # and nothing it wrote moved: the files hold the cap's own rows
    f = next(p for m, p in out["submissions"].items() if "OracleSIHRS" in m)
    call = engines["seen"][0]
    want, _ = engines["real_cap_rows"](call["rows"], call["limits"],
                                       mode="shrink")
    assert _ohio_rows(csv.DictReader(open(f, newline=""))) == _ohio_rows(want)


def test_a_run_with_a_floor_holds_the_exponent_and_records_it(engines):  # noqa: F811
    engines["set_ohio"](5.0)
    _, out = _run()
    assert "floor" not in out["tail_cap"]
    assert [c["floor"] for c in engines["seen"]] == [0.0, 0.0]
    free = out["tail_cap"]["by_location"]
    assert free["analogue"]["Ohio"]["k"] < 0.6 < free["pf"]["Ohio"]["k"]
    engines["seen"].clear()
    _, out = _run(knobs={**CAP, "output.tail_floor": 0.6})
    assert out["tail_cap"]["floor"] == 0.6
    assert [c["floor"] for c in engines["seen"]] == [0.6, 0.6]
    held = out["tail_cap"]["by_location"]
    assert held["analogue"]["Ohio"]["k"] == 0.6
    assert "floor_bound" in held["analogue"]["Ohio"]["flags"]
    assert held["pf"]["Ohio"]["k"] == free["pf"]["Ohio"]["k"]
    # a run that names none takes the shipped one, whatever it is
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("flubnf.tailcap.FLOOR_PRODUCTION", 0.6)
        _, out = _run()
        assert out["tail_cap"]["floor"] == 0.6
        _, out = _run(knobs={**CAP, "output.tail_floor": 0.0})
        assert "floor" not in out["tail_cap"]
    # the clip form has no exponent, so no floor to record
    _, out = _run(knobs={**CAP, "output.tail_floor": 0.6,
                         "output.tail_mode": "clip"})
    assert "floor" not in out["tail_cap"]
    assert engines["seen"][-1]["floor"] == 0.0


def test_a_run_records_the_newest_week_its_forecasts_use(engines):  # noqa: F811
    engines["set_ohio"](5.0)
    _, out = _run()
    assert out["data_through"] == ASOF
    # Ohio's newest week set aside: the others still use it
    _, out = _run(SET_ASIDE)
    assert out["data_flags"]["pf"]
    assert out["data_through"] == ASOF
    # the newest week dropped everywhere: the week before
    _, out = _run(weeks_to_drop=1)
    before = (date.fromisoformat(ASOF) - timedelta(days=7)).isoformat()
    assert out["data_through"] == before
    assert RL.fitted_through(out) == before


def test_only_the_forecasts_a_run_writes_count_for_its_newest_week(
        engines, monkeypatch):  # noqa: F811
    """Ohio's newest week is set aside and Utah's is not: a run with no
    forecast for Utah uses no week as new as Utah's, and a run of the
    filter alone does not count the Groundhog the pages consult."""
    import app.core.engines.analogue as an_engine
    import app.core.engines.pf as pf_engine
    engines["set_ohio"](5.0)
    before = (date.fromisoformat(ASOF) - timedelta(days=7)).isoformat()
    both, an_run = pf_engine.collect, an_engine.run
    monkeypatch.setattr(pf_engine, "collect", lambda w: {"Ohio": both(w)["Ohio"]})
    _, out = _run(SET_ASIDE)
    assert out["data_through"] == ASOF            # the Groundhog has Utah
    _, out = _run(SET_ASIDE, engine="pf")
    assert out["data_through"] == before
    monkeypatch.setattr(an_engine, "run", lambda spec, **kw: {
        "Ohio": an_run(spec, **kw)["Ohio"]})
    _, out = _run(SET_ASIDE)
    assert out["data_through"] == before


def test_a_run_records_the_oracle_step_it_applied(engines):  # noqa: F811
    engines["set_ohio"](5.0)
    spec, out = _run(knobs={"oracle.w": 0.25, "oracle.narrow": 0.7})
    assert out["oracle_step"] == {"w": 0.25, "narrow": 0.7}
    said = dict(runs_mod.spec_settings(spec, out))
    assert said["Oracle step"] == "on, weight 0.25"
    # a run that named no weight records the shipped one, and keeps it
    spec, out = _run(knobs={})
    w = out["oracle_step"]["w"]
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("flubnf.oracle.W_PRODUCTION", 0.9)
        assert dict(runs_mod.spec_settings(spec, out))["Oracle step"] == \
            f"on, weight {w:g}" != "on, weight 0.9"


def test_an_older_runs_weight_is_the_one_its_files_hold(tmp_path, monkeypatch):
    """A run from before the record: its oracle.json, else the weight its
    settings named, else no number."""
    monkeypatch.setattr(runs_mod, "APP_STATE", tmp_path)
    rid = "20261125T221251-f9f105"
    ran = {"oracle": "admissions-fbase@x", "pf_cells": 3}

    def said(outcome=ran, knobs=None, run_id=rid):
        spec = {"engine": "all", "forecast_date": "2026-11-21",
                "extra": K.write_extra(dict(knobs or {}), {})}
        return dict(runs_mod.spec_settings(spec, outcome, run_id))["Oracle step"]
    assert said() == "on, weight not recorded"
    assert said(knobs={"oracle.w": 0.25}) == "on, weight 0.25"
    assert said(knobs={"oracle.narrow": 0.7}) == "on, weight not recorded"
    f = tmp_path / "workroots" / rid / "oracle.json"
    f.parent.mkdir(parents=True)
    f.write_text(json.dumps({"w": 0.5}))
    assert said() == "on, weight 0.5"
    assert said(knobs={"oracle.w": 0.25}) == "on, weight 0.5"   # its files first
    f.write_text("{")
    os.utime(f, (1, 1))
    assert said() == "on, weight not recorded"
    # what the outcome recorded comes first; an id that is not a run's opens
    # nothing
    f.write_text(json.dumps({"w": 0.5}))
    os.utime(f, (2, 2))
    assert said({**ran, "oracle_step": {"w": 1.0}}) == "on, weight 1"
    (tmp_path / rid).mkdir()
    (tmp_path / rid / "oracle.json").write_text(json.dumps({"w": 0.7}))
    assert said(run_id="../" + rid) == "on, weight not recorded"
    # a run that has not finished says what it will use
    assert said(outcome=None) == "on (console default)"


def test_the_results_say_how_far_the_cap_pulled_each_model_in():
    def rec(**ks):
        return {n: dict(THIN, k=k, flags={}) for n, k in ks.items()}
    out = {"tail_cap": {"mode": "shrink", "by_location": {
        "pf": rec(Ohio=0.4712, Utah=0.8, Iowa=0.9, Maine=1.0),
        "analogue": rec(Ohio=1.0, Utah=1.0)}}}
    spec = json.dumps({"engine": "all", "forecast_date": "2026-11-21"})
    page = html.unescape(runs_mod.results_html(out, spec))
    assert '<th scope="row">Upper-tail cap</th>' in page
    assert ("pulled in at 3 of 4 locations, median exponent 0.8, smallest "
            "0.47 (Ohio)") in page
    assert "pulled in at none of 2 locations" in page
    # an exponent just under 1 is not said as 1, which is no pull
    near = {"tail_cap": {"mode": "shrink", "by_location": {
        "pf": rec(Ohio=0.9961, Utah=1.0)}}}
    assert ("pulled in at 1 of 2 locations, median exponent 0.99, smallest "
            "0.99 (Ohio)") in html.unescape(runs_mod.results_html(near, spec))
    # one model's run says one line; the clip form and a run without the
    # record none
    one = html.unescape(runs_mod.results_html(out, json.dumps(
        {"engine": "analogue", "forecast_date": "2026-11-21"})))
    assert "none of 2" in one and "3 of 4" not in one
    for cap in ({"mode": "clip", "by_location": out["tail_cap"]["by_location"]},
                {"n": 10.0, "mode": "shrink"}, None):
        assert "Upper-tail cap</th>" not in runs_mod.results_html(
            {"tail_cap": cap}, spec)


def _first_call_fails(monkeypatch):
    """The run's first read of the location list fails: the one its
    observed weeks take."""
    real, calls = fs.load_locations, []

    def once(*a, **k):
        calls.append(1)
        if len(calls) == 1:
            raise OSError("the list is gone")
        return real(*a, **k)
    monkeypatch.setattr(fs, "load_locations", once)


def _complete(out) -> bool:
    row = Ledger().rows(1)[0]
    return AR.run_complete(
        out, row["spec"],
        runs_mod.APP_STATE / "workroots" / row["run_id"], row["status"])


def test_weeks_that_cannot_be_read_are_recorded_and_the_run_incomplete(
        engines, monkeypatch):  # noqa: F811
    engines["set_ohio"](80.0)
    both = {m: ["Ohio", "Utah"] for m in ("pf", "analogue")}
    monkeypatch.setattr(AR, "file_complete", lambda *a, **k: True)
    _, out = _run(knobs={**CAP, "output.tail_hist": 1.0})
    assert "obs_error" not in out and _complete(out)
    assert "unapplied" not in out["tail_cap"]
    assert "unapplied" not in out["tail_hist"]

    _first_call_fails(monkeypatch)
    _, out = _run(knobs={**CAP, "output.tail_hist": 1.0})
    assert "the list is gone" in out["obs_error"]
    assert out["tail_cap"]["unapplied"] == both
    assert out["tail_hist"]["unapplied"] == both
    assert set(out["tail_hist"]["ratios"].values()) == {None}
    assert not _complete(out)
    # either of the two alone, and neither
    for k in ("tail_cap", "tail_hist"):
        assert not _complete({x: v for x, v in out.items() if x != k})
    assert _complete({x: v for x, v in out.items()
                      if x not in ("tail_cap", "tail_hist")})
    r = out["tail_cap"]["by_location"]["pf"]["Ohio"]
    assert r["level"] is None and r["flags"] == {"no_level": []}
    from fastapi.testclient import TestClient
    from app.ui import server as srv
    from app.ui import shared as ui_shared
    ui_shared._invalidate_scans()
    page = html.unescape(TestClient(srv.app).get(
        f"/runs/{Ledger().rows(1)[0]['run_id']}").text)
    assert "the list is gone" in page
    assert "the historical ceiling had no recent level or no history" in page


def test_without_the_hubs_list_the_names_come_from_the_packaged_one(
        engines, monkeypatch, tmp_path):  # noqa: F811
    engines["set_ohio"](80.0)
    monkeypatch.setattr(fs, "LOCATIONS", tmp_path / "none" / "locations.csv")
    _, out = _run()
    assert "obs_error" not in out and "unapplied" not in out["tail_cap"]
    assert out["tail_cap"]["by_location"]["pf"]["Ohio"]["limit"]


def test_a_level_of_zero_is_marked_and_the_run_is_whole(
        engines, monkeypatch):  # noqa: F811
    """The cap has no limit for a level of 0 by its own rule: said, not
    counted as a step the run lacks."""
    vf = engines["set_ohio"](0.0)
    rows = list(csv.reader(open(vf, newline="")))
    ohio = [r for r in rows[1:] if r[2] == "Ohio" and r[0] <= ASOF]
    for r in sorted(ohio)[-15:]:
        r[3] = "0.0"
    with open(vf, "w", newline="") as fh:
        csv.writer(fh, lineterminator="\n").writerows(rows)
    monkeypatch.setattr(AR, "file_complete", lambda *a, **k: True)
    _, out = _run(knobs={**CAP, "output.tail_hist": 1.0})
    r = out["tail_cap"]["by_location"]["analogue"]["Ohio"]
    assert r["level"] == 0 and r["flags"] == {"no_level": []}
    assert "unapplied" not in out["tail_cap"] and _complete(out)
    # nor does the ceiling, whose limit is a multiple of it too
    assert "unapplied" not in out["tail_hist"]


# -------------------------------------------------------------- the pages

THIN = {"level": 23.0, "limit": 230.0, "k": 0.012, "horizon": 3,
        "flags": {"thin_upper": [3]}}
WELL = {"level": 40.0, "limit": 400.0, "k": 1.0, "horizon": None,
        "flags": {}}


def test_a_files_coverage_names_the_locations_the_cap_marked():
    o = {"tail_cap": {"mode": "shrink", "by_location": {
             "pf": {"Delaware": THIN, "Ohio": WELL, "Iowa": THIN}}},
         "tail_hist": {"unapplied": {"pf": ["Delaware", "Utah"]}}}
    c = C.file_coverage(o, "pf", "X", ["Delaware", "Ohio", "Utah", "Iowa"],
                        {"Delaware", "Ohio", "Utah"})
    cap = dict(c["cap"])
    assert set(cap) == {"Delaware", "Utah"}      # Iowa is not in the file
    assert "the exponent, 0.012, narrows every horizon; the historical" \
        in cap["Delaware"]
    assert cap["Utah"].startswith("the historical ceiling had no recent level")
    # the other model, and runs from before the record
    for o in (o, {}, {"tail_cap": {"n": 10.0}}, {"tail_cap": None}):
        assert C.file_coverage(o, "analogue", "X", ["Ohio"],
                               {"Ohio"})["cap"] == []


@pytest.mark.parametrize("hz,want", [
    ({"10": [0, 1]}, (1, [3])), ({"10": [0, 1, 2, 3]}, (0, [])),
    ({"02": [0, 1]}, (0, [])), ({}, (0, [])),
    ({"10": [0], "16": [0]}, (2, [2, 3]))])
def test_the_exponents_that_came_from_a_horizon_not_sent(hz, want):
    by = {"Delaware": THIN, "Idaho": dict(THIN, k=0.6, horizon=2, flags={}),
          "Alaska": WELL}
    codes = {"Delaware": "10", "Idaho": "16", "Alaska": "02"}
    assert C.cap_from_left_out(by, {"horizons": {tc.TARGET: hz}},
                               codes) == want
    assert C.cap_from_left_out(by, {}, codes) == (0, [])


def test_the_pages_name_the_marked_and_the_horizon_left_out(
        engines, monkeypatch):  # noqa: F811
    from fastapi.testclient import TestClient
    from app.ui import server as srv
    from app.ui import shared as ui_shared
    from app.ui.routes import output as O
    monkeypatch.setattr(tc, "THIN_K", 1.0)        # every narrowed location
    engines["set_ohio"](5.0)
    _, out = _run()
    rid = Ledger().rows(1)[0]["run_id"]
    ui_shared._invalidate_scans()
    client = TestClient(srv.app)
    for url in ("/output", f"/runs/{rid}"):
        page = html.unescape(client.get(url).text)
        # on Output with each file, on the run's page once for the run
        if url == "/output":
            assert "2 marked by the cap" in page
            assert "Marked by the upper-tail cap" in page
        else:
            assert "marked by the cap" not in page
            assert "Most of the upper range cut" in page
        assert ("<b>Ohio</b>: the limit of " if url == "/output" else
                "<b>Ohio</b> <span>Oracle SIHRS: the limit of ") in page, url
        assert "narrows every horizon" in page, url
    assert "the cap's exponent came from" not in page

    # the hub's file, sent without the horizon that set Ohio's exponent
    h = out["tail_cap"]["by_location"]["pf"]["Ohio"]["horizon"]
    rest = [x for x in range(4) if x != h]
    path = next(p for m, p in out["submissions"].items() if m.startswith(OR))
    _hub_holds({OR: ([rid], {FIPS["Ohio"]: rest,
                             FIPS["Utah"]: [0, 1, 2, 3]})},
               rnd=Path(path).name[:10])
    codes = {n: f for n, f in FIPS.items()}
    assert O._cap_left_out(path, out, "pf", codes) == (
        f"; the cap's exponent came from horizon {h}, left out, on 1 of them")
    assert O._cap_left_out(path, {"tail_cap": {}}, "pf", codes) == ""
    assert O._cap_left_out(path, {}, "pf", codes) == ""
    page = html.unescape(client.get(f"/runs/{rid}").text)
    assert f"the cap's exponent came from horizon {h}, left out" in page


# ------------------------------------------------------------- the report

def _marked(**kw):
    """The report's bundle for a run that marked Ohio (Oracle SIHRS)."""
    cap = {"n": 10.0, "level": "larger", "mode": "shrink",
           "by_location": {"pf": {"Ohio": THIN, "Alabama": WELL},
                           "analogue": {}}}
    return _bundle(**{"tail_cap": cap, "run_id": "R1", **kw})


def _write(tmp_path, b) -> str:
    return html.unescape(report_v2.render_bundle(
        b, tmp_path / "report.html").read_text(encoding="utf-8"))


def _panel(page, key) -> str:
    s = page[page.index(f'<figure class="gpanel" id="g-{key}"'):]
    return s[:s.index("</figure>")]


def test_the_report_marks_a_location_and_its_key_says_what_it_means(tmp_path):
    page = _write(tmp_path, _marked())
    assert ">thin</span>" in _panel(page, "OH")
    assert "Oracle SIHRS: the limit of 230 cuts most of" in _panel(page, "OH")
    assert ">thin</span>" not in _panel(page, "AL")
    assert "thin: the upper-tail cap cut most of a model's range" in page
    # a run that marked nothing, and one from before the record
    for rec in ({"n": 10.0, "level": "larger", "mode": "shrink",
                 "by_location": {"pf": {"Ohio": WELL}}},
                {"n": 10.0, "level": "larger", "mode": "shrink"}, None):
        page = _write(tmp_path, _marked(tail_cap=rec))
        assert ">thin</span>" not in page
        assert "thin: the upper-tail" not in page


@pytest.mark.parametrize("key,name", [("US", "US"),
                                      ("US", "United States")])
def test_the_national_panel_finds_its_record_under_either_name(key, name):
    grid = {"panels": [{"key": key, "name": name,
                        "models": {"pf": {"times": [], "q": []}}}]}
    got = G.attach_cap(grid, {"mode": "shrink",
                              "by_location": {"pf": {"US": THIN}}})
    ((word, _why),) = got["panels"][0]["marks"]
    assert word == "thin"


def test_a_floor_has_a_badge_and_a_line_in_the_key():
    r = dict(THIN, k=0.3, flags={"floor_bound": [3]})
    grid = {"panels": [{"key": "OH", "name": "Ohio",
                        "models": {"pf": {"times": [], "q": []}}}]}
    got = G.attach_cap(grid, {"mode": "shrink",
                              "by_location": {"pf": {"Ohio": r}}})
    ((word, why),) = got["panels"][0]["marks"]
    assert word == "least exponent" and "smallest allowed, 0.3" in why
    assert G.marks_key(got) == (
        "least exponent: the cap's exponent is the smallest allowed, so a "
        "model's upper levels stay at or over the limit")


def test_two_marks_of_one_word_share_a_badge():
    r = dict(THIN, k=1.0, horizon=None,
             flags={"median_over_limit": [3], "median_not_positive": [0]})
    grid = {"panels": [{"key": "OH", "name": "Ohio", "models": {
        m: {"times": [], "q": []} for m in ("pf", "analogue")}}]}
    got = G.attach_cap(grid, {"mode": "shrink", "by_location": {
        "pf": {"Ohio": r}, "analogue": {"Ohio": r}}})
    ((word, why),) = got["panels"][0]["marks"]
    assert word == "over the cap" and why.count("horizon 3's median") == 2
    assert why.count("horizon 0's median is 0") == 2
    assert G.marks_key(got) == ("over the cap: a model's upper levels stay "
                                "at or over the cap's limit, its median "
                                "there too, or 0")
    assert G.attach_cap(None, {}) is None
    assert G.marks_key(None) == ""


def test_a_location_a_file_lacks_and_a_model_without_one_are_said(tmp_path):
    b = _marked()
    oh = next(p for p in b["grid"]["panels"] if p["key"] == "OH")
    _filed(tmp_path, oh, top=30.0)
    b["submission_dropped"] = {OR + "-modified": {
        "Alabama": "h=0: zero-width interval"}}
    b["submission_withheld"] = "the Oracle step was not applied"
    page = _write(tmp_path, b)
    al = _panel(page, "AL")
    assert ">not in the file</span>" in al
    assert ("Oracle SIHRS: left out of this run's file (h=0: zero-width "
            "interval)") in al
    assert ">not in the file</span>" not in _panel(page, "OH")
    assert "not in the file: the location is not in a model's file" in page
    drawn = {m for p in b["grid"]["panels"] for m in p.get("models") or {}}
    assert "analogue" in drawn and "no Groundhog file" in page
    assert 'title="the Oracle step was not applied"' in page


def test_the_switch_names_each_model_without_a_file():
    assert "rp-lbl" not in G.cap_switch()
    got = html.unescape(G.cap_switch(["pf"], 'withheld: a "reason"'))
    assert ">no Oracle SIHRS file</span>" in got
    assert 'withheld: a "reason"' in got
    assert "no Oracle SIHRS or Groundhog file" in G.cap_switch(
        ["pf", "analogue"])


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(runs_mod, "APP_STATE", tmp_path / "state")


def test_the_report_says_when_the_hub_got_no_horizon_that_set_it(
        tmp_path, state):
    b = _marked()
    assert report_v2.cap_left_out(b) == ""       # nothing read of the hub yet
    code = "39"
    line = ("The Oracle SIHRS file on the hub leaves out horizon 3. At 1 "
            "location that horizon set the cap's exponent, which narrows "
            "the horizons sent too.")
    _hub_holds({OR: (["R1"], {code: [0, 1]})})
    assert report_v2.cap_left_out(b) == line
    assert line in _write(tmp_path, b)
    b2 = json.loads(json.dumps(b))
    b2["tail_cap"]["by_location"]["pf"]["Alabama"] = dict(THIN, horizon=2)
    _hub_holds({OR: (["R1"], {code: [0, 1], "01": [0, 1]})})
    assert report_v2.cap_left_out(b2).startswith(
        "The Oracle SIHRS file on the hub leaves out horizons 2 and 3. At 2 "
        "locations one of them set the cap's exponent")
    # another run's file, a file with the horizon, a run of no record
    _hub_holds({OR: (["R2"], {code: [0, 1]})})
    assert report_v2.cap_left_out(b) == ""
    _hub_holds({OR: (["R1"], {code: [0, 1, 2, 3]})})
    assert report_v2.cap_left_out(b) == ""
    assert "data-left-out" not in _write(tmp_path, b)
    _hub_holds({OR: (["R1"], {code: [0, 1]})})
    for gone in ("run_id", "tail_cap"):
        assert report_v2.cap_left_out(
            {k: v for k, v in b.items() if k != gone}) == ""


def test_a_stored_report_is_written_again_once_the_hub_is_read(
        tmp_path, state, monkeypatch):
    from app.ui.routes import output as O
    monkeypatch.setattr(report_v2, "builder_sources_mtime", lambda: 0.0)
    d = tmp_path / "run"
    d.mkdir()
    b = _marked()
    report_v2.save_bundle(b, d)
    was = report_v2.render_bundle(b, d / "report.html").read_text(
        encoding="utf-8")
    assert O._report_for_serving(d) == was

    def read_hub(hz, ahead):
        _hub_holds({OR: (["R1"], {"39": hz})})
        t = (d / "report.html").stat().st_mtime + ahead
        os.utime(submitted.record_path(), (t, t))
    read_hub([0, 1], -60)                 # an older record is not read again
    assert O._report_for_serving(d) == was
    read_hub([0, 1], 60)
    now = O._report_for_serving(d)
    assert "leaves out horizon 3" in now and now != was
    # the same line: the file is served as it stands
    os.utime(d / "report.html", (1, 1))
    assert O._report_for_serving(d) == now
    assert (d / "report.html").stat().st_mtime == 1
    # the hub's file was put right: the line goes
    read_hub([0, 1, 2, 3], 60)
    assert "data-left-out" not in O._report_for_serving(d)


def test_the_run_writes_the_record_into_the_report_bundle(tmp_path,
                                                          monkeypatch):
    from app.tests.test_outlook_toggle import _synth_run_all_models
    from app.ui import pipeline as ui_pipeline
    real = ui_pipeline._write_weekly_report
    more = {"tail_hist": {"unapplied": {"pf": ["Ohio"]}},
            "submission_withheld": "why", "submission_dropped": {"X": {}}}
    weeks = {"data_source": {"newest_week": "2098-01-03"},
             "data_through": "2097-12-27"}

    def capped(*a, **k):
        a[8].update(more, **weeks, tail_cap={
            "n": 10.0, "mode": "shrink", "level": "larger", "cells": {},
            "floor": 0.3,
            "by_location": {"pf": {"Ohio": THIN}},
            "unapplied": {"pf": ["Utah"]}})
        return real(*a, **k)
    monkeypatch.setattr(ui_pipeline, "_write_weekly_report", capped)
    _synth_run_all_models(tmp_path / "wr")
    b = json.loads((tmp_path / "wr" / report_v2.BUNDLE_NAME).read_text(
        encoding="utf-8"))
    assert b["run_id"] == "wr"
    assert b["tail_cap"] == {"n": 10.0, "level": "larger", "mode": "shrink",
                             "floor": 0.3,
                             "by_location": {"pf": {"Ohio": THIN}},
                             "unapplied": {"pf": ["Utah"]}}
    assert {k: b[k] for k in more} == more
    # the newest week the forecasts use, beside the file's own newest
    assert (b["data_through"], b["fitted_through"]) == ("2098-01-03",
                                                        "2097-12-27")
    line = report_v2.report_dates("2098-01-03", "2098-01-03",
                                  "2097-12-27")["line"]
    assert "(file through Jan 3)" in line or "(file through Jan 3," in line
    assert line in (tmp_path / "wr" / "report.html").read_text(
        encoding="utf-8")

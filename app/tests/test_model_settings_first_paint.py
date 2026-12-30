"""The Model settings panel as served counts a changed setting by its page
script's rule (knobs.mark_changed, model_settings.js isModified and
update).

The server marked a row changed when its text was off the default's, for
every row in scope, so the first paint could name a setting the script
then cleared: a remembered Oracle blend weight of "0.50" showed "1 changed
· Oracle blend weight 0.50" (its group open, its row before the "N more"
fold, the hub-names box shown), then the script said nothing changed.
Likewise a prior range "0.6,2.5", a row the chosen model does not run
(hidden by the script), a donor weight the bank "none" turns off, and a
value the control cannot hold (an on/off other than 0 or 1, a choice not
offered, a number box's "abc").

Each page here is rendered by the server, then the real model_settings.js
runs on it (served_dom): the summary's count and list, each group's "N
changed", the rows placed before the fold and the override box as served
are what the script shows before any change. The Forecast tab, the
Retrospective tab and a dataset's Forecast page; what a run records and
how its files are named (knobs.modified) are not read here.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

import pytest

from app.core import knobs as K
from app.ui import datasets_ui as DU
from app.ui import pipeline
from app.ui import state as ui_state
from app.ui.routes import retro as ui_retro

import served_dom as SD                                    # noqa: E402
from test_datasets_ui import (client, isolated,            # noqa: E402,F401
                              stored)
from test_forecast_runrow import one_series_bytes          # noqa: E402

needs_js = pytest.mark.skipif(not SD.HAVE_JS, reason="no JavaScript engine")
JS = Path(__file__).resolve().parents[1] / "ui" / "static" / \
    "model_settings.js"
FD = "2098-01-04"

#: what the page's window gives the script, and the panel as served
#: (before the script), read by the same selectors as after it
PRELUDE = r"""
var sessionStorage = {getItem: function () { return null; },
                      setItem: function () {}, removeItem: function () {}};
var location = {pathname: "/test"};
// a number box holds its served text only when that is HTML's valid
// floating-point number, else nothing (the browser's value sanitization)
document.querySelectorAll("input").forEach(function (el) {
  if (el.getAttribute("type") === "number" &&
      !/^-?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?$/.test(el.value))
    el.value = "";
});
function view(box) {
  var groups = {};
  box.querySelectorAll(".ms-group").forEach(function (g) {
    var c = g.querySelector(".ms-n");
    groups[g.id] = c && !c.hidden ? c.textContent : "";
  });
  var ovr = box.querySelector(".ms-override");
  return {state: box.querySelector("summary > .fc-ms-state").textContent,
          list: box.querySelector("summary > .fc-ms-list").textContent,
          groups: groups, override: ovr ? !ovr.hidden : null};
}
function knobOf(row) {
  return row.querySelector("[data-knob]").dataset.knob;
}
// the rows the server placed first in a group it opened (on a changed
// row): before its "N more" fold
function placed(box) {
  var out = [];
  box.querySelectorAll(".ms-group").forEach(function (g) {
    if (!g.open) return;
    g.querySelectorAll(".ms-row").forEach(function (r) {
      if (!r.closest(".ms-more")) out.push(knobOf(r));
    });
  });
  return out.sort();
}
var SERVED = document.querySelectorAll("details[data-scope]").map(function (b) {
  var v = view(b);
  v.placed = placed(b);
  return v;
});
"""
#: after the script: the same view, and the rows it marks changed that show
BODY = r"""
  return document.querySelectorAll("details[data-scope]").map(function (b, i) {
    var v = view(b), marked = [];
    b.querySelectorAll(".ms-row").forEach(function (r) {
      if (r.classList.contains("ms-changed") && !r.closest("[hidden]"))
        marked.push(knobOf(r));
    });
    v.placed = marked.sort();
    return {id: b.id, served: SERVED[i], script: v};
  });
"""


def _same(tmp_path, html) -> dict:
    """Each panel on the page as served, by its id, after asserting the
    script shows the same before any change."""
    got = SD.run(tmp_path, html, [JS], BODY, prelude=PRELUDE)
    assert got, "no panel on the page"
    for p in got:
        assert p["served"] == p["script"], p["id"]
    return {p["id"]: p["served"] for p in got}


def _label(key) -> str:
    return K.BY_KEY[key].label


def _forecast(knobs: dict, engine="all") -> str:
    ui_state._last_form.clear()
    ui_state._last_form.update({
        "forecast_date": FD, "locations": ["Ohio"], "engine": engine,
        "weeks_to_drop": 0, "replicates": 3, "members": 2,
        "season_start": "", "particles": 10000, "drop_same_day": 0,
        "knobs": knobs, "submit_modified": False, "modified_reason": "",
        "ms_refused": False})
    r = client.get("/forecast")
    assert r.status_code == 200, r.text[:500]
    return r.text


def _retro(knobs: dict, engine="pf") -> str:
    ui_retro._last_retro_form.clear()
    ui_retro._last_retro_form.update({
        "season": "", "locations": "panel6", "engine": engine,
        "knobs": knobs})
    r = client.get("/retro")
    assert r.status_code == 200, r.text[:500]
    return r.text


@pytest.fixture(autouse=True)
def _forms():
    fc, rt = dict(ui_state._last_form), dict(ui_retro._last_retro_form)
    dl = dict(DU._LAST)
    yield
    ui_state._last_form.clear(); ui_state._last_form.update(fc)
    ui_retro._last_retro_form.clear(); ui_retro._last_retro_form.update(rt)
    DU._LAST.clear(); DU._LAST.update(dl)


NONE_WORDS = K.choice_word("groundhog.aux", "none")

#: (knobs remembered, the select's engine, the summary's count, its list)
FORECAST = [
    # trailing zeros: the number the run reads is the default
    ({"oracle.w": "0.50"}, "all", "", ""),
    ({"oracle.narrow": "1.0"}, "all", "", ""),
    ({"pf.particles": "10000.0"}, "all", "", ""),
    # a prior range, each number the default's
    ({"pf.prior.Reff": "0.6,2.5"}, "all", "", ""),
    ({"pf.prior.Reff": "0.60 , 2.50"}, "all", "", ""),
    # JavaScript's spaces are not Python's: a pasted byte-order mark is
    # one, a control character is none
    ({"pf.prior.Reff": "0.6,\ufeff2.5"}, "all", "", ""),
    ({"pf.prior.Reff": "\ufeff0.5,2.5"}, "all",
     "1 changed · non-hub names", f"{_label('pf.prior.Reff')} 0.5,2.5"),
    ({"pf.prior.Reff": "0.6,\x1f2.5"}, "all",
     "1 changed · non-hub names", f"{_label('pf.prior.Reff')} 0.6,\x1f2.5"),
    # rows the chosen model does not run (the page hides them)
    ({"pf.particles": "2000"}, "analogue", "", ""),
    ({"groundhog.bandwidth": "3"}, "pf", "", ""),
    # the bank "none" turns the donor weights off: the bank alone counts
    ({"groundhog.aux": "none", "groundhog.own_share": "0.25",
      "groundhog.kernel_sd": "2"}, "all",
     "1 changed · non-hub names", f"{_label('groundhog.aux')} {NONE_WORDS}"),
    # what the control cannot hold: on/off reads off, the choice its first
    # option, the number box nothing
    ({"run.drop_same_day": "true"}, "all", "", ""),
    ({"output.tail_mode": "bogus"}, "all", "", ""),
    ({"pf.jitter": "abc"}, "all", "", ""),
    # a real change still counts, beside one that is not
    ({"oracle.w": "0.25"}, "all", "1 changed · non-hub names",
     f"{_label('oracle.w')} 0.25"),
    ({"pf.prior.Reff": "0.5,2.5", "oracle.w": "0.50"}, "all",
     "1 changed · non-hub names", f"{_label('pf.prior.Reff')} 0.5,2.5"),
    ({"pf.particles": "2000", "groundhog.bandwidth": "3"}, "pf",
     "1 changed · non-hub names", f"{_label('pf.particles')} 2000"),
    ({"pf.particles": "2000", "groundhog.bandwidth": "3"}, "analogue",
     "1 changed · non-hub names", f"{_label('groundhog.bandwidth')} 3"),
    ({"groundhog.aux": "iliplus", "groundhog.own_share": "0.25"}, "all",
     "2 changed · non-hub names",
     f"{_label('groundhog.aux')} {K.choice_word('groundhog.aux', 'iliplus')}"
     f" · {_label('groundhog.own_share')} 0.25"),
    ({"run.drop_same_day": "1"}, "all", "1 changed · non-hub names",
     f"{_label('run.drop_same_day')} on"),
]


@needs_js
@pytest.mark.parametrize("knobs,engine,word,items", FORECAST)
def test_the_forecast_panel_as_served_is_what_its_script_shows(
        tmp_path, pf_engine_ready, knobs, engine, word, items):
    served = _same(tmp_path, _forecast(knobs, engine))["model-settings"]
    assert (served["state"], served["list"]) == (word, items)
    assert served["override"] == bool(word)


@needs_js
def test_oracle_only_without_the_engine_shows_both(tmp_path, monkeypatch):
    """Oracle SIHRS only is off while the engine is not ready: the select
    shows Both, so the particle filter's rows count."""
    monkeypatch.setattr(pipeline, "_pf_engine_state", lambda: "absent")
    served = _same(tmp_path, _forecast(
        {"pf.particles": "2000", "groundhog.bandwidth": "3"}, "pf"))
    assert served["model-settings"]["state"] == "2 changed · non-hub names"


RETRO = [
    ({"pf.jitter": "0.3"}, "analogue", "", ""),
    ({"oracle.w": "0.50"}, "pf", "", ""),
    ({"groundhog.aux": "none", "groundhog.kernel_sd": "2"}, "pf",
     "1 changed", f"{_label('groundhog.aux')} {NONE_WORDS}"),
    # the Oracle preset runs both members
    ({"pf.jitter": "0.3", "groundhog.bandwidth": "3"}, "pf", "2 changed",
     f"{_label('pf.jitter')} 0.3 · {_label('groundhog.bandwidth')} 3"),
]


@needs_js
@pytest.mark.parametrize("knobs,engine,word,items", RETRO)
def test_the_retrospective_panel_as_served_is_what_its_script_shows(
        tmp_path, pf_engine_ready, knobs, engine, word, items):
    served = _same(tmp_path, _retro(knobs, engine))["model-settings"]
    assert (served["state"], served["list"]) == (word, items)


@needs_js
def test_the_retrospective_without_the_engine_shows_the_groundhog(
        tmp_path, monkeypatch):
    """No engine and no Oracle asked for: the select shows Groundhog only,
    so the particle filter's rows do not count."""
    monkeypatch.setattr(pipeline, "_pf_engine_state", lambda: "absent")
    served = _same(tmp_path, _retro({"pf.jitter": "0.3"}, engine=""))
    assert served["model-settings"]["state"] == ""


def _dataset_page(knobs: dict, engine="all", data=None) -> str:
    ds = stored(data or one_series_bytes(), "Flu")
    dates = ds.forecast_dates()
    DU._LAST[ds.id] = {"forecast_date": dates[-1], "locations": ["all"],
                       "engine": engine, "weeks_to_drop": 0,
                       "replicates": 3, "season_start": "",
                       "flusurv": False, "knobs": knobs}
    r = client.get(f"/forecast?source={ds.id}")
    assert r.status_code == 200, r.text[:500]
    return r.text


DATASET = [
    ({"pf.jitter": "0.150"}, "all", ""),
    ({"pf.particles": "2000"}, "analogue", ""),
    ({"pf.particles": "2000"}, "pf", "1 changed"),
    # a bank or a weight remembered from before a dataset's form lost them
    ({"groundhog.aux": "none", "groundhog.own_share": "0.25",
      "groundhog.bandwidth": "3"}, "all", "1 changed"),
]


@needs_js
@pytest.mark.parametrize("knobs,engine,word", DATASET)
def test_a_datasets_panel_as_served_is_what_its_script_shows(
        tmp_path, pf_engine_ready, knobs, engine, word):
    # with populations, so the filter can run
    from test_dataset_engines import grouped_bytes
    served = _same(tmp_path, _dataset_page(knobs, engine,
                                           grouped_bytes(pop=True)))
    assert served["model-settings"]["state"] == word


@needs_js
@pytest.mark.parametrize("engine,word", [
    ("", "1 changed"), ("bogus", "1 changed"), ("analogue", "1 changed"),
    # a remembered choice that cannot run now is not shown
    ("all", "1 changed"), ("pf", "1 changed"),
])
def test_a_dataset_without_the_engine_shows_the_first_choice_still_on(
        tmp_path, monkeypatch, engine, word):
    """The particle filter cannot run: its tick is off, so whatever was
    remembered the form shows the Groundhog alone, and the particle
    filter's rows do not count."""
    monkeypatch.setattr(pipeline, "_pf_engine_state", lambda: "absent")
    served = _same(tmp_path, _dataset_page(
        {"pf.particles": "2000", "groundhog.bandwidth": "3"}, engine))
    assert served["model-settings"]["state"] == word


# ------------------------------------------------------ the rule itself

def _row(key, value):
    p = K.panel("forecast", {key: value})
    return next(r for g in p["groups"] for r in g["rows"] if r["key"] == key)


@pytest.mark.parametrize("key,value,held,changed", [
    ("oracle.w", "0.50", "0.50", False),
    ("oracle.w", ".5", ".5", False),
    ("oracle.w", "5e-1", "5e-1", False),
    ("oracle.w", "0.25", "0.25", True),
    ("oracle.w", " 0.5", "", False),         # a number box holds no spaces
    ("oracle.w", "+0.5", "", False),
    ("oracle.w", "0.5.", "", False),
    ("pf.particles", "10000.0", "10000.0", False),
    ("pf.particles", "1e4", "1e4", False),
    ("pf.particles", "2000", "2000", True),
    ("pf.prior.Reff", "0.6,2.5", "0.6,2.5", False),
    ("pf.prior.Reff", " 0.6 ,2.50 ", "0.6 ,2.50", False),
    # JavaScript's spaces, not Python's
    ("pf.prior.Reff", "\ufeff0.6,\ufeff2.5\ufeff", "0.6,\ufeff2.5", False),
    ("pf.prior.Reff", "0.6,\x1f2.5", "0.6,\x1f2.5", True),
    ("pf.prior.Reff", "0.6,\x852.5", "0.6,\x852.5", True),
    ("pf.prior.Reff", "\x1f", "\x1f", True),
    ("pf.prior.Reff", "\u3000\ufeff", "", False),
    ("pf.prior.Reff", "0.6", "0.6", True),         # another count
    ("pf.prior.Reff", "0.6, 2.5, 3", "0.6, 2.5, 3", True),
    ("pf.prior.Reff", "0.6, x", "0.6, x", True),   # a part that is no number
    ("pf.prior.Reff", "0.6, 2.5x", "0.6, 2.5x", False),   # parseFloat's reading
    ("run.drop_same_day", "1", "1", True),
    ("run.drop_same_day", "true", "0", False),
    ("run.drop_same_day", "0", "0", False),
    ("output.tail_mode", "shrink", "shrink", False),    # the cap is at 0
    ("output.tail_mode", "bogus", "clip", False),
    ("run.season_start", "2097-09-15", "2097-09-15", True),
    ("run.season_start", "2097-02-30", "", False),
    ("run.season_start", "20970915", "", False),
])
def test_a_row_is_changed_by_what_its_control_holds(key, value, held,
                                                     changed):
    r = _row(key, value)
    assert (r["value"], r["held"], r["changed"]) == (value, held, changed)


def test_the_script_reads_numbers_as_parsefloat_does():
    assert K._js_float("2.5x") == 2.5
    assert K._js_float("  -.5e1") == -5.0
    assert K._js_float("1.e2") == 100.0
    assert K._js_float("1e") == 1.0
    assert K._js_float("Infinity") == math.inf
    assert math.isnan(K._js_float("x1"))
    assert math.isnan(K._js_float(""))


def test_every_range_is_a_prior_the_script_reads_part_by_part():
    """The script compares a range part by part only for pf.prior.* keys
    (model_settings.js isModified); the server's rule follows it, so every
    range knob is one."""
    ranges = [k.key for k in K.REGISTRY if k.kind == "range"]
    assert ranges and all(k.startswith("pf.prior.") for k in ranges)


def test_the_bare_rows_are_the_scripts():
    js = JS.read_text(encoding="utf-8")
    assert ("var BARE = ['groundhog.aux_weight', 'groundhog.own_share', "
            "'groundhog.kernel_sd'];") in js
    assert K.BARE_KEYS == ("groundhog.aux_weight", "groundhog.own_share",
                           "groundhog.kernel_sd")


@pytest.mark.parametrize("engine,counted", [
    (None, {"pf.particles", "groundhog.bandwidth"}),
    ("all", {"pf.particles", "groundhog.bandwidth"}),
    ("pf", {"pf.particles"}),
    ("analogue", {"groundhog.bandwidth"}),
])
def test_a_row_the_engine_does_not_run_is_no_change(engine, counted):
    p = K.panel("forecast", {"pf.particles": "2000",
                             "groundhog.bandwidth": "3"}, engine)
    got = {r["key"] for g in p["groups"] for r in g["rows"] if r["changed"]}
    assert got == counted
    assert p["modified"] is True


def test_the_bank_none_turns_the_donor_weights_off():
    vals = {k: "0.25" for k in K.BARE_KEYS}
    p = K.panel("forecast", {**vals, "groundhog.aux": "none"})
    got = {r["key"] for g in p["groups"] for r in g["rows"] if r["changed"]}
    assert got == {"groundhog.aux"}
    # another bank, or one the select cannot hold (its first option): on
    for bank in ("iliplus", "bogus"):
        p = K.panel("forecast", {**vals, "groundhog.aux": bank})
        got = {r["key"] for g in p["groups"] for r in g["rows"]
               if r["changed"]}
        assert set(K.BARE_KEYS) <= got


def test_the_caps_settings_count_only_with_a_cap():
    vals = {"output.tail_mode": "shrink", "output.tail_floor": "0.3",
            "output.tail_level": "larger"}
    def changed(extra):
        p = K.panel("forecast", {**vals, **extra})
        return p["modified"], {r["key"] for g in p["groups"]
                               for r in g["rows"] if r["changed"]}
    assert set(vals) == {k for k, n in K.NEEDS.items()
                         if n == "output.tail_cap"}
    for off in ({}, {"output.tail_cap": "0"}, {"output.tail_cap": "abc"}):
        assert changed(off) == (False, set()), off
    assert changed({"output.tail_cap": "10"}) == (
        True, {"output.tail_cap", *vals})
    js = (Path(__file__).resolve().parents[1] / "ui" / "static"
          / "model_settings.js").read_text(encoding="utf-8")
    listed = re.search(r"var NEEDS = \{([^}]*)\}", js).group(1)
    assert dict(re.findall(r"'([^']+)': '([^']+)'", listed)) == K.NEEDS


@pytest.mark.parametrize("model", ["oracle", "groundhog"])
def test_a_stage_weights_side_counts_only_with_a_width(model):
    side, sd = f"{model}.stage_side", f"{model}.stage_sd"

    def changed(vals):
        p = K.panel("forecast", vals)
        return p["modified"], {r["key"] for g in p["groups"]
                               for r in g["rows"] if r["changed"]}
    for off in ({}, {sd: "0"}):
        assert changed({side: "below", **off}) == (False, set()), off
        assert K.resolve({side: "below", **off}, "all",
                         forecast_date="2026-10-03") == {}
    assert changed({side: "below", sd: "0.5"}) == (True, {side, sd})
    assert K.resolve({side: "below", sd: "0.5"}, "all",
                     forecast_date="2026-10-03") == {side: "below", sd: 0.5}


def test_shipped_panels_read_shipped():
    for scope in ("forecast", "retro"):
        for engine in (None, "all", "pf", "analogue"):
            p = K.panel(scope, None, engine)
            assert p["modified"] is False
            assert not any(r["changed"] for g in p["groups"]
                           for r in g["rows"])

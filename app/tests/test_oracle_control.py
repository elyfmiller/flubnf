"""Forecast's Oracle step control (plan step 43), on Gate S's console.

  * it posts "on" or "none"; "on" leaves no key in the record, so a run
    with the step on has the spec it always had, byte for byte, and a post
    with no field has it on;
  * "none" runs the filter alone: a research run whose record holds none of
    the step's own settings;
  * off is one run's choice: a refused run keeps it for the next page
    only, and no run after it, no restart, no re-run and no Back button
    opens the form on it;
  * a run without the filter has no step to turn off.
"""
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core import knobs as K                              # noqa: E402
from app.core import runs                                    # noqa: E402
from app.ui import forecast_aids as FA                       # noqa: E402
from app.ui import state as ui_state                         # noqa: E402

import served_dom as SD                                     # noqa: E402
from test_gate_s import (WEEKLY_EXPECTED, _browser_form,     # noqa: E402
                         _client, _post, _saved_form, _start)
from test_gate_s import console, engine, started  # noqa: E402,F401

DIGEST = "/api/forecast/settings-digest"
STEP_KEYS = {k.key for k in K.REGISTRY if k.stage == "step"}


PANEL_JS = (Path(__file__).resolve().parents[1] / "ui" / "static"
            / "model_settings.js")
needs_js = pytest.mark.skipif(not SD.HAVE_JS, reason="no JavaScript engine")


def _step_rows(page: str) -> list:
    """The settings whose rows the page marks as the step's own."""
    return re.findall(r'<div class="ms-row[^>]* data-step="1"[^>]*>'
                      r'.*?data-knob="([\w.]+)"', page, re.S)


def _form(**fields) -> dict:
    return _browser_form(_saved_form(), **fields)


def _picked(page: str) -> str:
    """The field's value as the page opens, the tick saying the same."""
    got = re.search(r'<input type="hidden" name="oracle"[^>]*'
                    r' value="(\w+)"', page).group(1)
    tick = re.search(r'<input type="checkbox" id="fc-step"[^>]*>', page)
    assert (" checked" in tick.group(0)) == (got == "on")
    return got


def test_on_is_the_run_it_always_was(started):  # noqa: F811
    assert "oracle" not in _form()
    for fields in ({}, {"oracle": "on"}, {"oracle": ""}):
        assert _start(started, _form(**fields)).to_json() == WEEKLY_EXPECTED


def test_off_runs_the_filter_alone(started):  # noqa: F811
    on = json.loads(_start(started, _form(oracle="on")).to_json())
    off = json.loads(_start(started, _form(oracle="none")).to_json())
    assert off["extra"]["oracle"] == "none" and runs.is_research(off)
    # the step's settings go with it, and nothing else does
    assert STEP_KEYS & set(on["extra"]["knobs"])
    assert off["extra"]["knobs"] == {
        k: v for k, v in on["extra"]["knobs"].items() if k not in STEP_KEYS}
    assert {k: v for k, v in off.items() if k != "extra"} == {
        k: v for k, v in on.items() if k != "extra"}
    # the Run row's digest line says what each records
    for spec, pick in ((on, "on"), (off, "none")):
        got = _client().post(DIGEST, data=_form(oracle=pick)).json()
        assert got == {"digest": K.digest(K.record_of(spec)), "why": ""}


def test_an_unknown_value_is_refused(started):  # noqa: F811
    _post(_form(oracle="maybe"))
    assert not started and ui_state._status["running"] is None


def test_off_is_one_runs_choice(started):  # noqa: F811
    page = _client().get("/forecast?tab=hub").text
    assert _picked(page) == "on"
    # a refused run keeps it for the retry
    _post(_form(oracle="none", forecast_date=""))
    assert not started
    page = _client().get("/forecast?tab=hub").text
    assert _picked(page) == "none"
    assert not re.search(r'id="oracle-off"[^>]* hidden', page)
    # its donors and its time line say so before the script runs
    assert re.search(r'<span data-step="none">none\. Not yet measured', page)
    assert '<span data-step="on" hidden>' in page
    assert "<span>SIHRS (Liu-West filter) and Groundhog, " in page
    # for that page only: a later visit opens with it on
    page = _client().get("/forecast?tab=hub").text
    assert _picked(page) == "on"
    assert re.search(r'id="oracle-off"[^>]* hidden', page)
    # a run that started puts it back on, its other settings kept
    _start(started, _form(oracle="none"))
    page = _client().get("/forecast?tab=hub").text
    assert _picked(page) == "on"
    assert re.search(r'id="oracle-off"[^>]* hidden', page)
    kept = ui_state._last_form["knobs"]
    assert kept["oracle.w"] == _saved_form()["knobs"]["oracle.w"]
    assert _start(started, _form()).to_json() == WEEKLY_EXPECTED


def test_a_refusal_before_the_form_is_kept_does_not_bring_off_back(started):  # noqa: F811
    """On posted while another run goes is refused before the form is
    kept: the off of an earlier refusal must not answer for it."""
    _post(_form(oracle="none", forecast_date=""))
    assert _picked(_client().get("/forecast?tab=hub").text) == "none"
    ui_state._status["running"] = "20261230T120000-aaaaaa"
    _client().post("/run", data=_form(oracle="on"), follow_redirects=False)
    ui_state._status["running"] = None
    assert not started
    assert _picked(_client().get("/forecast?tab=hub").text) == "on"


def test_no_restart_opens_on_off(started, monkeypatch):  # noqa: F811
    _post(_form(oracle="none", forecast_date=""))
    assert "oracle" not in FA.load_last_form()
    # nor a file written by hand
    p = FA._last_form_path()
    p.write_text(json.dumps({**json.loads(p.read_text()), "oracle": "none"}))
    monkeypatch.setattr(FA, "_STARTED", p.stat().st_mtime + 1)
    monkeypatch.setitem(FA._restored, "done", False)
    ui_state._last_form.clear()
    page = _client().get("/forecast?tab=hub").text
    assert ui_state._last_form["knobs"] and _picked(page) == "on"


@pytest.mark.parametrize("origin", ["rerun", "quick", "research"])
def test_another_run_does_not_turn_it_off(started, origin):  # noqa: F811
    _start(started, _form())
    before = json.dumps(ui_state._last_form, sort_keys=True)
    spec = _start(started, _form(oracle="none", origin=origin))
    assert spec.extra["oracle"] == "none"
    assert json.dumps(ui_state._last_form, sort_keys=True) == before
    assert _picked(_client().get("/forecast?tab=hub").text) == "on"


def test_a_run_without_the_filter_has_no_step_to_turn_off(started):  # noqa: F811
    other = K.MEMBERS[1]
    on = _start(started, _form(engine=other))
    off = _start(started, _form(engine=other, oracle="none"))
    assert off.to_json() == on.to_json() and not runs.is_research(off)
    # a re-run of a row that says so still runs what the row says
    again = _start(started, _form(engine=other, oracle="none",
                                  origin="rerun"))
    assert again.extra["oracle"] == "none"


def test_the_steps_rows_are_marked_for_the_page(started):  # noqa: F811
    """static/model_settings.js hides these rows while the step is off."""
    page = _client().get("/forecast?tab=hub").text
    offered = set(re.findall(r'data-knob="([\w.]+)"', page))
    assert set(_step_rows(page)) == offered & STEP_KEYS != set()


def test_the_comparison_with_the_last_run_reads_it(started):  # noqa: F811
    for pick, says, more in (("on", "on", {}), ("none", "none", {}),
                             ("none", "", {"engine": K.MEMBERS[1]})):
        spec = _start(started, _form(oracle=pick, **more))
        row = {"run_id": "20261125T205457-e27e6e", "status": "ok",
               "spec": spec.to_json(), "outcome": "{}"}
        assert FA.last_run_values([row])["oracle"] == says


def test_without_the_engine_there_is_no_control(started, monkeypatch):  # noqa: F811
    from app.ui import pipeline
    monkeypatch.setattr(pipeline, "_pf_engine_state", lambda *a: "absent")
    assert 'name="oracle"' not in _client().get("/forecast?tab=hub").text


@needs_js
def test_the_page_follows_the_control(started, tmp_path):  # noqa: F811
    """The page's own script and the panel's, on the page as served: off
    hides the step's rows and says what the run will be; a run without the
    filter has no control; and values the browser puts back (Back, which
    fires no change event) are followed on pageshow."""
    page = _client().get("/forecast?tab=hub").text
    # the browser must not put an old "off" back by itself
    for field in ('type="hidden" name="oracle"', 'type="checkbox" id="fc-step"'):
        assert re.search(rf'<input {field}[^>]* autocomplete="off"', page)
    inline = [s for s in re.findall(r"<script>(.*?)</script>", page, re.S)
              if "fc-member-on" in s]
    assert len(inline) == 1
    (tmp_path / "inline.js").write_text(inline[0], encoding="utf-8")
    got = SD.run(tmp_path, page, [tmp_path / "inline.js", PANEL_JS], """
      var pick = document.getElementById("oracle-pick");
      var model = document.getElementById("model-pick");
      function view() {
        var rows = document.querySelectorAll(".ms-row[data-step]");
        return {row: !document.getElementById("oracle-row")
                       .closest(".fc-member-more").hidden,
                says: !document.getElementById("oracle-off").hidden,
                rows: rows.filter(function (r) { return !r.hidden; }).length};
      }
      function set(el, v) {
        el.value = v;
        el.fire("change");
      }
      var out = [view()];
      set(pick, "none"); out.push(view());
      set(model, "%s"); out.push(view().row);
      set(model, "all"); set(pick, "on"); out.push(view());
      document.getElementById("fc-step").checked = false;
      SHOWN.forEach(function (f) { f({}); });
      out.push(view());
      return out;""" % K.MEMBERS[1], prelude="""
      var location = {pathname: "/forecast"}, SHOWN = [];
      var sessionStorage = {getItem: function () { return null; }};
      function Event(type, init) {
        this.type = type; this.bubbles = !!(init || {}).bubbles; }
      function addEventListener(name, f) {
        if (name === "pageshow") SHOWN.push(f);
      }""")
    on = {"row": True, "says": False, "rows": len(_step_rows(page))}
    off = {"row": True, "says": True, "rows": 0}
    assert on["rows"] and got == [on, off, False, on, off]

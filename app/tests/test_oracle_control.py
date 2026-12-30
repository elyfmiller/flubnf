"""Forecast's Oracle step control (plan step 43), on Gate S's console.

  * it posts "on" or "none"; "on" leaves no key in the record, so a run
    with the step on has the spec it always had, byte for byte, and a post
    with no field has it on;
  * "none" runs the filter alone: a research run whose record holds none of
    the step's own settings;
  * off is one run's choice: no run after it, no restart and no re-run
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

from test_gate_s import (WEEKLY_EXPECTED, _browser_form,     # noqa: E402
                         _client, _post, _saved_form, _start)
from test_gate_s import console, engine, started  # noqa: E402,F401

DIGEST = "/api/forecast/settings-digest"
STEP_KEYS = {k.key for k in K.REGISTRY if k.stage == "step"}


def _form(**fields) -> dict:
    return _browser_form(_saved_form(), **fields)


def _picked(page: str) -> str:
    """The control's value as the page opens."""
    pick = re.search(r'<select name="oracle".*?</select>', page, re.S).group(0)
    got = re.search(r'value="(\w+)" selected', pick)
    return got.group(1) if got else re.search(r'value="(\w+)"', pick).group(1)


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
    # a run that started puts it back on, its other settings kept
    _start(started, _form(oracle="none"))
    page = _client().get("/forecast?tab=hub").text
    assert _picked(page) == "on"
    assert re.search(r'id="oracle-off"[^>]* hidden', page)
    kept = ui_state._last_form["knobs"]
    assert kept["oracle.w"] == _saved_form()["knobs"]["oracle.w"]
    assert _start(started, _form()).to_json() == WEEKLY_EXPECTED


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
    rows = [("data-step=" in tag, key) for tag, key in re.findall(
        r'<div class="ms-row([^>]*)>.*?data-knob="([\w.]+)"', page, re.S)]
    assert {key for mark, key in rows if mark} == {
        key for _m, key in rows if key in STEP_KEYS} != set()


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


def test_your_data_has_no_control(started):  # noqa: F811
    assert 'name="oracle"' not in _client().get("/forecast?tab=own").text

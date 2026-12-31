"""The FluSight preset (app/core/preset.py, plan step 42): the settings an
install sends to FluSight, kept beside its hub names, on Gate S's console.

  * an install that holds files under the first hub names has the settings
    of its December 27 run recorded at its first start; any other install
    has none until one is saved, and the page says so;
  * the Forecast form opens on the preset and on no earlier run: after an
    experiment, after a restart, with last_form.json gone. A refused run
    keeps what was typed;
  * posted as it stands, the form starts that run (its settings' digest
    9ba499d0, both models, all 53, 3 fits, 10,000 particles);
  * "Save as FluSight preset" records the form as it stands; one model
    alone, or the filter without the Oracle step, is refused;
  * the badge compares with the preset, and one link opens the form on the
    last run's settings;
  * a run records at its start whether it is on the preset. While the hub
    holds no file for the round, one that is stands for the week over a
    later run on other settings, whatever the names of their files;
    completeness and scope come first. A preset saved later changes
    neither a run nor an archive.
"""
import calendar
import itertools
import json
import os
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core import archive_record as AR                    # noqa: E402
from app.core import install_ids                             # noqa: E402
from app.core import knobs as K                              # noqa: E402
from app.core import preset as PR                            # noqa: E402
from app.core import runs                                    # noqa: E402
from app.core.submit import HUB_IDS                          # noqa: E402
from app.ui import forecast_aids as FA                       # noqa: E402
from app.ui import state as ui_state                         # noqa: E402

from test_gate_s import (WEEK, WEEKLY_KNOBS, WEEKLY_SPEC,  # noqa: E402
                         _browser_form, _client, _Fields, _load_ledger, _post, _rows,
                         _saved_form, _start)
from test_gate_s import console, engine, started  # noqa: E402,F401

pytestmark = pytest.mark.usefixtures("real_install_ids")

#: the eight settings of run 20261227T110558-c53ec2, as its record holds them
DEC27 = {"groundhog.trend_sd": 0.2, "oracle.narrow": 0.7,
         "oracle.stage_sd": 0.5, "oracle.w": 0.25, "output.tail_cap": 10.0,
         "output.tail_level": "larger", "output.tail_mode": "shrink",
         "pf.seed_denominator": "season_total_early"}
SUMMARY = 'id="ms-state" aria-live="polite">{} changed'


@pytest.fixture(autouse=True)
def _the_week(monkeypatch):
    """The preset's clock at noon UTC of the Wednesday the week's data is
    published."""
    monkeypatch.setattr(PR, "_clock", lambda: calendar.timegm(
        time.strptime("2026-11-25 12:00", "%Y-%m-%d %H:%M")))


@pytest.fixture
def nau(console):  # noqa: F811
    """An install that holds a file under the first hub names."""
    d = (runs.APP_STATE / "workroots" / "20261125T205457-e27e6e"
         / "submission" / "NAU_PyBNF-OracleSIHRS-modified")
    d.mkdir(parents=True)
    (d / "2026-11-28-NAU_PyBNF-OracleSIHRS-modified.csv").write_text("x\n")
    install_ids.ensure()
    assert PR.ensure() is not None
    return console


def _page(path="/forecast?tab=hub") -> str:
    return _client().get(path).text


def _shown(html) -> dict:
    """The form's fields as the page would post them, {name: [values]}."""
    f = _Fields("fcform")
    f.feed(html)
    body = {}
    for name, value in f.fields:
        body.setdefault(name, []).append(value)
    return body


def _assert_opens_on_dec27(html):
    assert SUMMARY.format(8) in html
    body = _shown(html)
    for key, v in DEC27.items():
        assert body[f"knob.{key}"] == [K._raw(K.BY_KEY[key], v)], key
    assert body["engine"] == ["all"] and "all" in body["locations"]
    assert body["replicates"] == ["3"] and body["particles"] == ["10000"]
    return body


# ------------------------------------------------------------ the record

def test_an_install_with_the_first_names_records_the_december_run(nau):
    rec = json.loads(PR.path().read_text(encoding="utf-8"))
    assert rec["from"] == PR.STORED
    p = PR.read()
    assert p["engine"] == "all" and p["locations"] == ["all"]
    # every setting is written down, so a default that moves later shows
    # as a change and never moves the preset
    assert set(p["knobs"]) == PR.keys()
    changed = {k: v for k, v in p["knobs"].items()
               if k in DEC27 or v != K._raw(K.BY_KEY[k],
                                            K.defaults(WEEK)[k])}
    assert changed == {k: K._raw(K.BY_KEY[k], v) for k, v in DEC27.items()}
    assert K.digest(DEC27) == "9ba499d0"


def test_no_other_install_gets_a_preset(console):  # noqa: F811
    assert PR.ensure() is None and PR.read() is None
    assert not PR.path().exists()
    # typed names are another matter: nothing was sent from here
    install_ids.enter(HUB_IDS["team"], HUB_IDS["models"])
    assert PR.ensure() is None and not PR.path().exists()


def test_a_saved_preset_is_never_replaced_at_a_start(nau):
    PR.save({"oracle.w": "0.4"}, ["all"])
    before = PR.path().read_bytes()
    assert PR.ensure()["knobs"]["oracle.w"] == "0.4"
    assert PR.path().read_bytes() == before
    # nor is one that cannot be read: the page says so
    PR.path().write_text("{", encoding="utf-8")
    assert PR.ensure() is None and PR.damaged()
    assert PR.path().read_text(encoding="utf-8") == "{"
    assert "The saved FluSight preset cannot be read" in _page()


def test_the_first_start_records_it(nau, monkeypatch):
    """The console's own start-up thread writes the record."""
    import threading
    from app.ui import server, versions
    PR.path().unlink()
    monkeypatch.setattr(versions, "_warm_versions", lambda *a, **k: None)
    ran = []

    class Now:
        def __init__(self, target=None, **_k):
            self.target = target

        def start(self):
            ran.append(self.target)
    monkeypatch.setattr(threading, "Thread", Now)
    server._start_background_warm()
    assert ran and not PR.path().exists()
    try:
        ran[0]()
    except Exception:       # what the thread warms after the two records
        pass
    assert json.loads(PR.path().read_text())["from"] == PR.STORED


@pytest.mark.parametrize("knobs, reads", [
    ({"oracle.w": 0.4, "output.tail_cap": 10}, ("0.4", "10")),
    ({"oracle.w": "0.4", "output.tail_cap": "10.0"}, ("0.4", "10")),
    # a newer setting is at its default, and one long gone is passed over
    ({"no.such": "1"}, ("0.5", "0")),
    ({"oracle.w": None}, None), ({"oracle.w": [0.4]}, None),
    ({"oracle.w": "seven"}, None), ({"oracle.w": 7}, None),
    ({"oracle.w": True}, None)])
def test_a_record_edited_by_hand(nau, knobs, reads):
    """A number reads as the panel writes it; a value that is none of a
    setting's is a record that cannot be read, never the default."""
    PR.path().write_text(json.dumps(
        {"v": 1, "locations": ["all"], "knobs": knobs}), encoding="utf-8")
    p = PR.read()
    assert PR.damaged() is (reads is None)
    if reads is None:
        assert p is None
    else:
        assert (p["knobs"]["oracle.w"], p["knobs"]["output.tail_cap"]
                ) == reads
        # no day and no source on it: the page says neither
        assert PR.origin() == ("", "") and _page()


def test_the_panel_says_where_the_preset_came_from(nau):
    assert "recorded on 2026-11-25 because this install holds" in _page()
    # the form saved untouched is the same preset, not a new one
    before = PR.path().read_bytes()
    _save(_shown(_page()))
    assert ui_state._status["flash"].startswith("FluSight preset saved")
    assert PR.path().read_bytes() == before
    PR.save({"oracle.w": "0.4"}, ["all"])
    html = _page()
    assert "was saved on 2026-11-25" in html
    assert "December 27, 2026" not in html
    # a day or a source that is none, edited in by hand, is not shown
    rec = json.loads(PR.path().read_text())
    for bad in ({"since": 5}, {"from": 5}, {"from": "elsewhere"}):
        PR.path().write_text(json.dumps({**rec, **bad}))
        assert PR.origin() == ("", "") and PR.read()
    assert "The one here was saved" not in _page()


# ----------------------------------------------------- what the form opens on

def test_the_form_opens_on_the_preset_and_starts_that_run(started, nau):  # noqa: F811
    body = _assert_opens_on_dec27(_page())
    spec = _start(started, body)
    assert K.record_of(spec) == DEC27
    assert K.digest(K.record_of(spec)) == "9ba499d0"
    assert K.settings_digest(K.record_of(spec)) == "f8aad484"
    # the weekly run's stored spec but for the settings, byte for byte
    assert spec.to_json() == _spec(**DEC27)
    assert spec.engine == "all" and len(spec.locations) == 53
    assert (spec.replicates, spec.particles) == (3, 10000)
    assert PR.matches(spec)


def test_it_opens_on_the_preset_after_an_experiment(started, nau):  # noqa: F811
    """The trap the step closes: one model, another weight, two states."""
    body = _shown(_page())
    body.update({"knob.oracle.w": ["0.5"], "engine": ["pf"],
                 "locations": ["Ohio", "Utah"], "replicates": ["1"]})
    spec = _start(started, body)
    assert spec.engine == "pf" and not PR.matches(spec)
    ui_state._status["running"] = None
    _assert_opens_on_dec27(_page())
    # the model pages open whole too
    assert _client().get("/model/pf").status_code == 200


def test_a_restart_opens_on_the_preset_not_on_the_kept_form(nau, monkeypatch):
    kept = runs.APP_STATE / FA.LAST_FORM_NAME
    old = time.time() - 3600
    for form in ({**_saved_form(), "engine": "pf"}, None):
        ui_state._last_form.clear()
        if form is None:
            kept.unlink()
        else:
            kept.write_text(json.dumps(form), encoding="utf-8")
            os.utime(kept, (old, old))
        monkeypatch.setattr(FA, "_STARTED", time.time())
        monkeypatch.setitem(FA._restored, "done", False)
        _assert_opens_on_dec27(_page())


def test_a_refused_run_keeps_what_was_typed(started, nau):  # noqa: F811
    body = _shown(_page())
    body["knob.oracle.w"] = ["7"]                    # outside its range
    n = len(started)
    _post(body)
    assert len(started) == n
    html = _page()
    assert _shown(html)["knob.oracle.w"] == ["7"]
    # put right, it runs, and the form goes back to the preset
    body["knob.oracle.w"] = ["0.6"]
    assert K.record_of(_start(started, body))["oracle.w"] == 0.6
    ui_state._status["running"] = None
    _assert_opens_on_dec27(_page())


def test_the_date_and_the_weeks_data_choices_outlast_a_run(started, nau):  # noqa: F811
    _page()
    ui_state._last_form["data_choices"] = {WEEK: {"39": "omit"}}
    _start(started, _shown(_page()))
    assert ui_state._last_form["forecast_date"] == WEEK
    assert ui_state._last_form["data_choices"] == {WEEK: {"39": "omit"}}
    assert "knobs" not in ui_state._last_form


def test_without_a_preset_the_form_keeps_its_memory(started):  # noqa: F811
    body = _browser_form(_saved_form())
    _start(started, body)
    ui_state._status["running"] = None
    assert SUMMARY.format(6) in _page()


def test_the_page_says_when_there_is_no_preset(console):  # noqa: F811
    # no hub names: the line about export files comes first, and alone
    assert "No FluSight preset is saved" not in _page()
    install_ids.enter("My_Team", {m: f"M{i}" for i, m in
                                  enumerate(HUB_IDS["models"])})
    html = _page()
    assert "No FluSight preset is saved on this install" in html
    PR.save({}, ["all"])
    assert "No FluSight preset is saved" not in _page()


# ------------------------------------------------------------- saving one

def _save(body):
    ui_state._status["flash"] = None
    return _client().post("/forecast/preset", data=body,
                          follow_redirects=False)


def test_the_form_as_it_stands_is_saved(started, nau):  # noqa: F811
    body = _shown(_page())
    body["knob.oracle.w"] = ["0.35"]
    body["knob.groundhog.trend_sd"] = ["0"]
    n = len(started)
    r = _save(body)
    assert r.status_code == 303 and len(started) == n
    assert ui_state._status["flash"].startswith("FluSight preset saved")
    p = PR.read()
    assert p["knobs"]["oracle.w"] == "0.35"
    assert p["knobs"]["groundhog.trend_sd"] == "0"
    html = _page()
    assert SUMMARY.format(7) in html
    assert _shown(html)["knob.oracle.w"] == ["0.35"]
    assert json.loads(PR.path().read_text())["from"] == PR.SAVED


def test_a_setting_that_does_nothing_is_saved_at_its_default(nau):
    """The cap's mode with the cap at 0: a run records neither, so a run
    of the preset still matches it."""
    body = _shown(_page())
    body["knob.output.tail_cap"] = ["0"]
    _save(body)
    k = PR.read()["knobs"]
    assert (k["output.tail_cap"], k["output.tail_mode"]) == ("0", "clip")


@pytest.mark.parametrize("change, why", [
    ({"engine": ["pf"]}, "both models"),
    ({"oracle": ["none"]}, "Oracle donor step"),
    ({"knob.oracle.w": ["7"]}, "Oracle blend weight"),
    ({"engine": ["nonsense"]}, "both models"),
])
def test_what_no_week_is_sent_from_is_not_saved(nau, change, why):
    before = PR.path().read_bytes()
    body = {**_shown(_page()), **change}
    _save(body)
    assert PR.path().read_bytes() == before
    said = (str(ui_state._status.get("flash") or "")
            + str(ui_state._status.get("flash_detail") or "")
            + str(ui_state._last_form.get("ms_refused") or ""))
    assert why in said or "oracle.w" in said
    # and the form still holds what was typed
    (field, value), = change.items()
    if field.startswith("knob."):
        assert _shown(_page())[field] == value


def test_the_button_asks_first_and_posts_the_form(nau):
    """The panel's button starts nothing by itself: it asks, then presses
    the form's own, which is after Run models, so that Enter in a field
    still runs."""
    html = _page()
    a, b = html.index('id="fc-run"'), html.index('id="fc-preset-save"')
    assert a < b < html.index("</form>", b)
    assert 'formaction="/forecast/preset" formnovalidate' in html[b:b + 90]
    button = html[html.index('id="ms-save"') - 40:][:80]
    assert 'type="button"' in button and "onclick" not in button
    assert "title: 'Save as FluSight preset?'" in html
    assert "Runs already made are not changed." in html


def test_what_is_for_this_run_alone_outlasts_a_save(nau, monkeypatch):
    """The season start and the file names' box are no part of a preset:
    the page after a save shows them once more, as typed."""
    body = {**_shown(_page()), "season_start": ["2026-09-01"],
            "submit_modified": ["1"], "modified_reason": ["a reason"]}
    _save(body)
    got = _shown(_page())
    assert got["season_start"] == ["2026-09-01"]
    assert got["modified_reason"] == ["a reason"]
    assert _shown(_page())["season_start"] == [""]
    assert "season_start" not in PR.path().read_text()
    # and the week's data choices, as after a run
    from app.ui.routes import forecast as F
    monkeypatch.setattr(F.state.data_mod, "newest_week", lambda *a: WEEK)
    _save({**_shown(_page()), "forecast_date": [WEEK], "gap._sha": ["x"],
           "gap.56": ["omit"]})
    assert ui_state._last_form["data_choices"] == {WEEK: {"56": "omit"}}


def test_a_save_changes_no_run_and_no_archive(nau):
    """Whatever the settings saved: those of the run kept out, or of none."""
    first = _stored_run("20261124T100000-aaaaaa", _spec(**DEC27),
                        K.MODIFIED_SUFFIX, on=True)
    second = _stored_run("20261124T110000-bbbbbb", _spec(**WEEKLY_KNOBS),
                         K.MODIFIED_SUFFIX, on=False)
    _archive(first)
    assert _archive(second).startswith("kept")

    def bytes_of():
        return {str(p): p.read_bytes() for p in runs.APP_STATE.rglob("*")
                if p.is_file() and p != PR.path()
                and "archive" in p.parts or p.name == "results.json"}
    before = bytes_of()
    assert before
    for w in ("0.25", "0.33"):
        _save({**_browser_form(_saved_form(), locations=["all"]),
               "knob.oracle.w": [w]})
        assert PR.read()["knobs"]["oracle.w"] == w
        assert bytes_of() == before and _listed() == {first.name}


def test_a_folder_that_cannot_be_written_is_said(nau, monkeypatch):
    def no(*_a, **_k):
        raise OSError("read-only")
    monkeypatch.setattr(PR, "_write", no)
    _save({**_shown(_page()), "knob.oracle.w": ["0.4"]})
    assert "could not be saved" in ui_state._status["flash"]


# ----------------------------------------------- the badge and the last run

def test_the_badge_compares_with_the_preset(nau):
    _load_ledger(runs.APP_STATE, _rows())
    html = _page()
    assert "Same as your FluSight preset" in html
    assert '"name": "your FluSight preset"' in html
    aids = FA.page_aids([], None, [], "US (national)", WEEK)
    assert aids["preset"]["knobs"]["oracle.w"] == "0.25"
    assert aids["preset"]["oracle"] == "on"
    # a season start typed for one run is a difference too
    assert "var start = LAST.name && form.querySelector(" in html


def test_one_link_opens_the_last_runs_settings(nau):
    _load_ledger(runs.APP_STATE, _rows())
    html = _page()
    assert "/forecast?tab=hub&amp;settings=last" in html
    there = _page("/forecast?tab=hub&settings=last")
    assert "Use your FluSight preset" in there
    assert "Use your FluSight preset" not in html
    got = _shown(there)
    last = FA.last_run_values(runs.Ledger().rows(5, hub_only=True))
    assert got["engine"] == [last["engine"]]
    for key, v in last["knobs"].items():
        name = next((f for f, k in K.LEGACY_FIELDS.items() if k == key),
                    f"knob.{key}")
        if name in got:
            assert got[name] == [v], key
    # for that page only
    _assert_opens_on_dec27(_page())


def test_the_last_run_had_the_oracle_step_off(nau):
    """Its settings open the form with the step off too, and what a
    refused run typed comes before them."""
    spec = json.loads(_spec(**DEC27))
    spec["extra"]["oracle"] = "none"
    _load_ledger(runs.APP_STATE, [{**_rows()[0], "run_id": "20261124T10-x",
                                   "spec_json": json.dumps(spec)}])
    assert "/forecast?tab=hub&amp;settings=last" in _page()
    link = "/forecast?tab=hub&settings=last"
    assert _shown(_page(link))["oracle"] == ["none"]
    assert _shown(_page())["oracle"] == ["on"]
    ui_state._last_form.update(engine="all", oracle="on",
                               knobs={"oracle.w": "0.31"})
    got = _shown(_page(link))
    assert got["knob.oracle.w"] == ["0.31"] and got["oracle"] == ["on"]


# ------------------------------------------------- which run is the week's

def _spec(**knobs) -> str:
    """The weekly run's stored spec with these settings in place of its
    own, written as /run writes them."""
    spec = json.loads(WEEKLY_SPEC)
    for key in ("knobs", "seed_denominator"):
        del spec["extra"][key]
    K.write_extra(knobs, spec["extra"])
    return json.dumps(spec, sort_keys=True)


def test_matches_reads_the_runs_own_record(nau):
    assert PR.matches(_spec(**DEC27))
    assert not PR.matches(_spec(**WEEKLY_KNOBS))
    assert not PR.matches(_spec())
    one = json.loads(_spec(**DEC27))
    one["replicates"] = 1
    assert not PR.matches(one)
    # an added output row and a week's own zero-anchor choice are no
    # change to the models
    extra = {"output.rate_change_pmf": True}
    got = json.loads(_spec(**DEC27))
    got["extra"]["knobs"].update(extra)
    assert PR.matches(got)
    # one model alone, or the filter without its step, is not the preset
    for key, v in (("engine", "pf"), ("engine", "analogue")):
        assert PR.matches({**json.loads(_spec(**DEC27)), key: v}) is False
    off = json.loads(_spec(**DEC27))
    off["extra"]["oracle"] = "none"
    assert PR.matches(off) is False
    # nor is a season start typed for the run, a week dropped, or no spec
    for change in ({"season_start": "2026-09-01"}, {"weeks_to_drop": 1}):
        assert PR.matches({**json.loads(_spec(**DEC27)), **change}) is False
    for bad in ("", "{", None, "[]"):
        assert PR.matches(bad) is False


def test_matches_says_nothing_without_a_preset(console):  # noqa: F811
    assert PR.matches(_spec(**DEC27)) is None
    assert PR.mark(_spec(**DEC27)) == {}


def test_a_replaced_preset_stays_on_file(nau):
    PR.save(WEEKLY_KNOBS, ["all"])
    assert not PR.matches(_spec(**DEC27))
    assert PR.matches(_spec(**WEEKLY_KNOBS))
    before = PR.path().read_bytes()
    PR.save(WEEKLY_KNOBS, ["all"])          # the same one is no change
    assert PR.path().read_bytes() == before
    PR.save({"oracle.w": "0.4"}, ["all"])   # another, the same day
    rec = json.loads(PR.path().read_text())
    assert [r["from"] for r in rec["earlier"]] == [PR.SAVED, PR.STORED]
    assert rec["earlier"][1]["knobs"]["groundhog.trend_sd"] == "0.2"


def _run(monkeypatch, spec: str, during=None) -> dict:
    """What the pipeline writes in results.json for a spec, with the
    filter's engine absent and a Groundhog that fits nothing."""
    from app.core.engines import analogue
    from app.ui import pipeline as P
    monkeypatch.setattr(P, "_sleep_guard", lambda: None)
    monkeypatch.setattr(P, "_pf_engine_state", lambda *a, **k: "absent")
    folder = runs.APP_STATE / "workroots"
    folder.mkdir(parents=True, exist_ok=True)
    had = {p.name for p in folder.iterdir()}

    def fits(_spec, *_a, **_k):
        if during:
            during()
        return {}
    monkeypatch.setattr(analogue, "run", fits)
    P._run_all(runs.RunSpec(**json.loads(spec)))
    new = [p for p in folder.iterdir() if p.name not in had
           and (p / "results.json").is_file()]
    assert len(new) == 1
    return json.loads((new[0] / "results.json").read_text())


@pytest.mark.parametrize("knobs, on", [(DEC27, True), ({}, False)])
def test_a_run_records_the_preset_it_started_under(nau, monkeypatch, knobs,
                                                   on):
    """And a preset saved while it runs does not change the answer."""
    got = _run(monkeypatch, _spec(**knobs),
               during=lambda: PR.save({} if on else DEC27, ["all"]))
    assert got["on_preset"] is on
    assert (PR.read()["knobs"]["oracle.w"] == "0.5") is on


def test_a_run_with_no_preset_records_nothing(console, monkeypatch):  # noqa: F811
    assert "on_preset" not in _run(monkeypatch, _spec(**DEC27))

    def broken(_spec):
        raise RuntimeError("no label is worth a run")
    monkeypatch.setattr(PR, "matches", broken)
    assert "on_preset" not in _run(monkeypatch, _spec(**DEC27))


def _c(i, **kw) -> dict:
    return {"run_id": f"20980103T1{i:05d}-x", "complete": True, "full": True,
            "realtime": True, "hub_names": True, "members": {"a", "b"},
            "submitted": None, "preset": True, **kw}


def test_the_preset_comes_before_the_names_and_after_the_rest():
    ours = _c(1, hub_names=False)
    stray = _c(2, preset=False)
    assert AR.held_after([ours, stray]) is ours
    assert AR.held_after([_c(1, preset=False), _c(2, hub_names=False)]
                         )["run_id"].endswith("00002-x")
    for worse in ({"complete": False}, {"full": False}, {"realtime": False},
                  {"members": {"a"}}, {"hub_names": None}):
        behind = {**ours, **worse}
        assert AR.held_after([behind, stray]) is stray, worse
    why = AR.held_reason(ours, True, True, True, True, {"a", "b"}, None,
                         False)
    assert "was not on your FluSight preset" in why and ours["run_id"] in why


def test_the_preset_has_no_say_once_the_hub_holds_a_file():
    ours, sent = _c(1, submitted=0), _c(2, preset=False, submitted=2)
    assert AR.held_after([ours, sent]) is sent
    # the hub's files match neither run: the names, then the later run
    a, b = _c(1, submitted=0), _c(2, submitted=0, preset=False)
    assert AR.held_after([a, b]) is b
    assert AR.choose([a, b]) is b


def test_an_install_with_no_preset_ranks_as_before():
    a, b = _c(1, preset=False, hub_names=False), _c(2, preset=False)
    assert AR.held_after([a, b]) is b
    assert AR.choose([a, b]) is b
    del a["preset"], b["preset"]
    assert AR.held_after([a, b]) is b and AR.choose([a, b]) is b
    # a run from before the install had one counts as not on it
    old = _c(1, preset=PR.marked({"spec": _spec(**DEC27)}))
    assert AR.held_after([old, _c(2, preset=False)])["run_id"].endswith(
        "2-x")
    assert AR.held_after([_c(1), {**old, "run_id": "20980103T100002-x"}]
                         )["run_id"].endswith("1-x")


def test_the_order_the_runs_ran_in_never_decides():
    kinds = [{"hub_names": n, "preset": p, "complete": c, "full": f}
             for n in (True, False) for p in (True, False)
             for c in (True, False) for f in (True, False)]

    def rank(c):
        return (c["full"], c["complete"], c["preset"], c["hub_names"])
    for trio in itertools.product(kinds, repeat=3):
        cands = [_c(i, **k) for i, k in enumerate(trio)]
        best = max(rank(c) for c in cands)
        want = [c for c in cands if rank(c) == best][-1]
        assert AR.held_after(cands) is want
        folder = [c for c in cands if c["hub_names"]]
        if folder:                    # one model's folder: one kind of name
            assert AR.choose(folder) is AR.held_after(folder)


def _stored_run(rid, spec, suffix="", on=None):
    """A finished run's folder and ledger row: both models' files. `on`:
    whether it was on the preset it started under."""
    wr = runs.APP_STATE / "workroots" / rid
    for m in HUB_IDS["models"].values():
        d = wr / "submission" / f"{HUB_IDS['team']}-{m}{suffix}"
        d.mkdir(parents=True)
        (d / f"2026-11-28-{d.name}.csv").write_text("location\n01\n")
    (wr / "results.json").write_text(json.dumps(
        {"forecast_date": WEEK, "spec": spec,
         **({} if on is None else {"on_preset": on})}))
    (wr / "report.html").write_text("report")
    _load_ledger(runs.APP_STATE, [
        {**_rows()[0], "run_id": rid, "spec_json": spec, "status": "ok",
         "workroot": str(wr), "outcome_json": "{}"}])
    from app.ui import shared
    shared._invalidate_scans()
    return wr


def _archive(wr) -> str:
    """The archive step of a stored run, as at its end."""
    from app.ui import pipeline as P
    spec = json.loads((wr / "results.json").read_text())["spec"]
    return P._archive_run(wr, WEEK, complete=AR.run_complete({}, spec, wr))


def _held_run() -> str:
    return AR.read_record(runs.APP_STATE / "archive" / WEEK)["run_id"]


def _listed() -> set:
    """The runs whose files Output lists, one pick per model's folder."""
    from app.ui.routes import output as O
    cands, _ = O._hub_candidates(runs.APP_STATE, runs.Ledger())
    return {AR.choose([c for c in cands if c["dir"] == d])["run_id"]
            for d in {c["dir"] for c in cands}}


def test_a_week_with_no_archive_stands_by_the_preset_run(nau):
    """Output's Archived weeks, for a week no folder holds."""
    from app.ui.routes import output as O
    ours = _stored_run("20261124T100000-aaaaaa", _spec(**DEC27),
                       K.MODIFIED_SUFFIX, on=True)
    _stored_run("20261124T110000-bbbbbb", _spec(), on=False)
    assert O._week_runs()[WEEK][0].name == ours.name


def test_the_hubs_own_files_come_before_the_preset(nau):
    """The run sent was not on the preset: once the hub holds its files,
    the archive and Output go to it."""
    from app.core import submitted as SUB
    from app.ui import pipeline as P
    ours = _stored_run("20261124T100000-aaaaaa", _spec(**DEC27),
                       K.MODIFIED_SUFFIX, on=True)
    sent = _stored_run("20261124T110000-bbbbbb", _spec(**WEEKLY_KNOBS),
                       K.MODIFIED_SUFFIX, on=False)
    _archive(ours)
    assert _archive(sent).startswith("kept") and _listed() == {ours.name}
    rnd = {"asof": WEEK, "runs": [sent.name], "files": {
        f"{HUB_IDS['team']}-{m}": {"runs": [sent.name]}
        for m in HUB_IDS["models"].values()}}
    SUB.record_path().write_text(json.dumps(
        {"version": SUB.VERSION, "rounds": {"2026-11-28": rnd}}))
    assert SUB.rank(WEEK, sent.name) == 2
    notes = P.archive_submitted()
    assert len(notes) == 1 and sent.name in notes[0]
    assert _held_run() == sent.name and _listed() == {sent.name}
    # and the preset's own run does not take it back
    assert _archive(ours).startswith("kept")


def test_the_archive_keeps_the_preset_run(nau):
    """The archive step on real folders: the week's preset run stays when
    a student's default run, under the hub names, follows it."""
    ours = _stored_run("20261124T100000-aaaaaa", _spec(**DEC27),
                       K.MODIFIED_SUFFIX, on=True)
    stray = _stored_run("20261124T110000-bbbbbb", _spec(), on=False)
    assert not _archive(ours).startswith("kept")
    got = _archive(stray)
    assert got.startswith("kept") and "FluSight preset" in got
    assert _held_run() == ours.name


def test_the_preset_run_takes_the_week_back(nau):
    """The other order: the stray run first, its files under the hub
    names, then the run on the preset."""
    stray = _stored_run("20261124T100000-aaaaaa", _spec(), on=False)
    ours = _stored_run("20261124T110000-bbbbbb", _spec(**DEC27),
                       K.MODIFIED_SUFFIX, on=True)
    assert not _archive(stray).startswith("kept")
    assert not _archive(ours).startswith("kept")
    assert _held_run() == ours.name
    # and a later run on other settings does not take it from there
    late = _stored_run("20261124T120000-cccccc", _spec(),
                       K.MODIFIED_SUFFIX, on=False)
    assert "FluSight preset" in _archive(late)

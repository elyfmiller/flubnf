"""The Forecast form's memory and its Run row (plan step 2, decision D9),
on the owner's weekly settings: Gate S's console at WEEK, with the saved
form holding the six (app/tests/test_gate_s.py).

  * a Re-run, a model page's Quick run and the research run leave the
    form as it was, refused or not (they post origin, RUN_ORIGINS); the
    form's own Run keeps writing it, refused or not (D9);
  * after a Re-run of the weekly run (weight 0.25, narrowing 0.7, cap 10)
    the page still reads "6 changed"; it used to read 3 (the Re-run
    wrote the form, numbers dropped);
  * the Quick run and research cards say their runs take the registered
    settings, and run them;
  * the Model settings summary lists the changed settings with values;
  * the Run row's badge names the run it compares with, and its digest
    line reads the form's settings digest from POST
    /api/forecast/settings-digest (read-only: the digest the run records)
    beside the newest archived round's run's (forecast_aids.archived_round);
  * week_info carries the round window's close, for the late warning
    (its words: test_forecast_runrow.py).
"""
import copy
import json
import sys
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core import archive_record as AR                    # noqa: E402
from app.core import knobs as K                              # noqa: E402
from app.core import runs                                    # noqa: E402
from app.ui import forecast_aids as FA                       # noqa: E402
from app.ui import state as ui_state                         # noqa: E402
from app.ui.routes import forecast as FC                     # noqa: E402

from test_gate_s import (REGISTERED_KNOBS, WEEK, WEEKLY_KNOBS,  # noqa: E402
                         WEEKLY_ROW, _browser_form, _client, _Fields,
                         _load_ledger, _post, _rows, _saved_form, _start)
from test_gate_s import console, engine, started  # noqa: E402,F401

DIGEST = "/api/forecast/settings-digest"
#: a week past WEEK: the hub holds no data for it, so a run is refused
LATER = (date.fromisoformat(WEEK) + timedelta(days=7)).isoformat()


# ------------------------------------------------------------------ helpers

class _CardFields(HTMLParser):
    """The fields the first form inside a card posts: the card is the
    element whose class holds `cls` or whose id is `cid`."""

    def __init__(self, cls="", cid=""):
        super().__init__()
        self.cls, self.cid = cls, cid
        self.card = self.form = self.done = False
        self.fields = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if self.done:
            return
        if not self.card:
            self.card = ((self.cls and self.cls in (a.get("class") or "")
                          .split()) or (self.cid and a.get("id") == self.cid))
            return
        if tag == "form":
            self.form = True
        elif self.form and tag == "input" and a.get("name"):
            self.fields.append((a["name"], a.get("value", "")))

    def handle_endtag(self, tag):
        if self.form and tag == "form":
            self.form, self.done = False, True


def _card(path, **kw) -> dict:
    p = _CardFields(**kw)
    p.feed(_client().get(path).text)
    assert p.done, path
    return dict(p.fields)


def _quick(path, **fields) -> dict:
    """A model page's Quick run as its card posts it, on WEEK, all 53."""
    body = _card(path, cls="md-quick")
    body.update({"forecast_date": WEEK, "locations": "all", **fields})
    return body


def _research(**fields) -> dict:
    body = _card("/model/pf2s", cid="research-run")
    body.update({"forecast_date": WEEK, "locations": "Ohio", **fields})
    return body


def _post_from(body, page):
    ui_state._status["running"] = None
    ui_state._status["flash"] = None
    return _client().post("/run", data=body, follow_redirects=False,
                          headers={"referer": f"http://testserver{page}"})


def _weekly_form_kept(started):
    """The form's own Run of the weekly form: the form holds the six.
    Returns (the form, last_form.json's bytes), once the page has been
    shown (it takes the form's one-shot refusal note, ms_refused)."""
    _start(started, _browser_form(_saved_form()))
    _client().get("/forecast")
    return (copy.deepcopy(ui_state._last_form),
            (runs.APP_STATE / FA.LAST_FORM_NAME).read_bytes())


def _assert_kept(before, kept_bytes):
    assert ui_state._last_form == before
    assert (runs.APP_STATE / FA.LAST_FORM_NAME).read_bytes() == kept_bytes
    page = " ".join(_client().get("/forecast").text.split())
    assert ('id="ms-state" aria-live="polite">6 changed · non-hub names'
            '</span>') in page
    assert 'name="engine" id="model-pick" value="all"' in page
    return page


def _weekly_row(**spec_fields) -> dict:
    row = dict(next(r for r in _rows() if r["run_id"] == WEEKLY_ROW))
    if spec_fields:
        spec = json.loads(row["spec_json"])
        spec.update(spec_fields)
        row["spec_json"] = json.dumps(spec)
    return row


# ------------------------------------------------------------------ re-run

def test_a_rerun_of_the_weekly_run_leaves_the_form_at_six_changed(started):
    """The plan's test: after a Re-run of a 0.25/0.7/10 run, the page
    reads "6 changed". What the Re-run runs is unchanged (its own row's
    settings, digest 60485607)."""
    before, kept = _weekly_form_kept(started)
    _load_ledger(runs.APP_STATE, [_weekly_row()])
    n = len(started)
    r = _client().post(f"/runs/{WEEKLY_ROW}/rerun", follow_redirects=False,
                       headers={"referer": "http://testserver/forecast"})
    assert r.status_code == 303 and len(started) == n + 1, \
        ui_state._status.get("flash")
    ui_state._status["running"] = None
    assert K.digest(K.record_of(started[-1])) == "60485607"
    _assert_kept(before, kept)


def test_a_refused_rerun_leaves_the_form(started):
    """A re-run refused at the data (its week is past the hub's) leaves
    the form's date and choices; it used to move the form's date."""
    before, kept = _weekly_form_kept(started)
    rid = "20261202T120000-abc123"
    row = _weekly_row(forecast_date=LATER)
    row["run_id"] = rid
    _load_ledger(runs.APP_STATE, [row])
    n = len(started)
    r = _client().post(f"/runs/{rid}/rerun", follow_redirects=False,
                       headers={"referer": "http://testserver/forecast"})
    assert r.status_code == 303 and len(started) == n
    assert ui_state._status["flash"].startswith(f"Not run: no data for {LATER}")
    _assert_kept(before, kept)


# --------------------------------------------------------- the model pages

def test_the_cards_post_their_origin_and_say_registered_settings(
        monkeypatch):
    # the Forecast form holds 1 replicate: the cards start at the
    # registered count all the same
    monkeypatch.setitem(ui_state._last_form, "replicates", "1")
    for path, kw, origin in (("/models", {"cls": "md-quick"}, "quick"),
                             ("/model/analogue", {"cls": "md-quick"},
                              "quick"),
                             ("/model/pf2s", {"cid": "research-run"},
                              "research")):
        body = _card(path, **kw)
        assert body["origin"] == origin and origin in FC.RUN_ORIGINS, path
        # the replicates start at the registered count, not the form's
        assert body["replicates"] == str(K.BY_KEY["pf.replicates"].default)
        assert not any(k.startswith(K.FORM_PREFIX) for k in body), path
    words = " ".join(_client().get("/models").text.split())
    assert ('<li>Registered settings; files take the hub names while '
            'Replicates stays at 3.</li>') in words
    words = " ".join(_client().get("/model/analogue").text.split())
    assert '<li>Registered settings; files take the hub names.</li>' in words
    words = " ".join(_client().get("/model/pf2s").text.split())
    assert ('<li>Registered settings, with the particles and replicates '
            'above.</li>') in words


@pytest.mark.parametrize("path,model", [("/models", "pf"),
                                        ("/model/analogue", "analogue")])
def test_a_quick_run_runs_the_registered_settings_and_leaves_the_form(
        started, path, model):
    before, kept = _weekly_form_kept(started)
    n = len(started)
    r = _post_from(_quick(path), path)
    assert r.status_code == 303 and len(started) == n + 1, \
        ui_state._status.get("flash")
    ui_state._status["running"] = None
    spec = started[-1]
    assert spec.engine == model
    assert K.record_of(spec) == {} and K.hub_names(spec)
    _assert_kept(before, kept)


def test_a_refused_quick_run_leaves_the_form_and_the_model_choice(started):
    """Refused at its date, at its settings, or while a run holds the
    console: the form, its file and its model choice stay; a refusal over
    the settings is said on the model page in one line, and the Forecast
    tab's panel does not open on it."""
    before, kept = _weekly_form_kept(started)
    n = len(started)
    r = _post_from(_quick("/models", forecast_date=LATER), "/models")
    assert r.headers["location"] == "/models" and len(started) == n
    assert ui_state._status["flash"].startswith(f"Not run: no data for {LATER}")
    _assert_kept(before, kept)
    r = _post_from(_quick("/models", replicates="0"), "/models")
    assert r.headers["location"] == "/models" and len(started) == n
    assert ui_state._status["flash"].startswith("Not run: Replicates")
    assert not ui_state._last_form.get("ms_refused")
    _assert_kept(before, kept)
    # from a page that lands on the Forecast tab, the line is said too
    r = _post_from(_quick("/models", replicates="0"), "/forecast")
    assert ui_state._status["flash"].startswith("Not run: Replicates")
    page = _assert_kept(before, kept)
    at = page.index('id="model-settings"')
    assert "data-refused" not in page[page.rindex("<details", 0, at):at]
    ui_state._status["running"] = "20261202T120000-abc123"
    ui_state._status["flash"] = None
    _client().post("/run", data=_quick("/models"), follow_redirects=False,
                   headers={"referer": "http://testserver/models"})
    assert ui_state._status["flash"] == "Not run: a run is already in progress."
    ui_state._status["running"] = None
    _assert_kept(before, kept)


def test_the_research_run_leaves_the_form(started):
    before, kept = _weekly_form_kept(started)
    n = len(started)
    r = _post_from(_research(), "/model/pf2s")
    assert r.status_code == 303 and len(started) == n + 1, \
        ui_state._status.get("flash")
    ui_state._status["running"] = None
    spec = started[-1]
    assert spec.extra.get("members") == 3 and K.record_of(spec) == {}
    _assert_kept(before, kept)


def test_runs_from_elsewhere_leave_the_forms_date_override_and_choices(
        started):
    """What the weekly form cannot show (its date is the hub's newest,
    its override is off, it has no data choices): a form dated an earlier
    week, with the override ticked and a data choice, keeps all three
    through a Quick run refused for a later week (which used to move the
    date to the newest), one refused for a week before the archive
    (moved to its first snapshot), one posting the Data issues box for
    the newest week (used to replace the choices), a started Quick run
    (used to untick the override) and a Re-run."""
    _weekly_form_kept(started)
    ui_state._last_form.update({
        "forecast_date": "2026-11-14", "submit_modified": True,
        "modified_reason": "the weekly six",
        "data_choices": {WEEK: {"39": "keep"}}})
    FA.save_last_form(ui_state._last_form)
    _client().get("/forecast")
    before = copy.deepcopy(ui_state._last_form)
    kept = (runs.APP_STATE / FA.LAST_FORM_NAME).read_bytes()
    assert before["forecast_date"] == "2026-11-14" and before["submit_modified"]

    def same():
        assert ui_state._last_form == before
        assert (runs.APP_STATE / FA.LAST_FORM_NAME).read_bytes() == kept

    n = len(started)
    _post_from(_quick("/models", forecast_date=LATER), "/models")
    assert ui_state._status["flash"].startswith(f"Not run: no data for {LATER}")
    same()
    _post_from(_quick("/models", forecast_date="2026-10-31"), "/models")
    assert ui_state._status["flash"].startswith(
        "Not run: no archived data for 2026-10-31")
    same()
    _post_from(_quick("/models", **{"gap._sha": "x", "gap.39": "drop"}),
               "/models")
    same()
    ui_state._status["running"] = None
    r = _post_from(_quick("/model/analogue"), "/model/analogue")
    assert r.status_code == 303 and len(started) > n, \
        ui_state._status.get("flash")
    ui_state._status["running"] = None
    same()
    _load_ledger(runs.APP_STATE, [_weekly_row()])
    _client().post(f"/runs/{WEEKLY_ROW}/rerun", follow_redirects=False,
                   headers={"referer": "http://testserver/forecast"})
    ui_state._status["running"] = None
    same()


def test_an_unknown_origin_is_refused(started):
    """Only blank (the Forecast form, which posts no origin) and
    RUN_ORIGINS start a run: a misspelt origin must not silently stop
    the form's memory."""
    before, kept = _weekly_form_kept(started)
    f = _Fields("fcform")
    f.feed(_client().get("/forecast").text)
    assert "origin" not in {name for name, _ in f.fields}
    n = len(started)
    body = _browser_form(_saved_form())
    body["origin"] = "forecast"
    r = _post(body)
    assert r.status_code == 303 and len(started) == n
    assert ui_state._status["flash"] == (
        "Not run: 'forecast' is not a form that can start a run.")
    _assert_kept(before, kept)


def test_the_forms_own_run_keeps_what_was_typed_refused_or_not(started):
    """D9: the Forecast form's own Run writes the form before its
    refusals, as it did."""
    _weekly_form_kept(started)
    body = _browser_form(_saved_form(), forecast_date=LATER)
    body["knob.oracle.w"] = "0.3"
    r = _post(body)
    assert r.status_code == 303
    assert ui_state._status["flash"].startswith(f"Not run: no data for {LATER}")
    assert ui_state._last_form["knobs"]["oracle.w"] == "0.3"
    assert FA.load_last_form()["knobs"]["oracle.w"] == "0.3"


# ------------------------------------------------- the summary and the badge

def test_the_summary_lists_the_changed_settings_with_their_values(started):
    _weekly_form_kept(started)
    html = _client().get("/forecast").text
    got = html.split('<span class="fc-ms-list" id="ms-list">', 1)[1]
    items = got.split("</span>", 1)[0].split(" · ")
    assert len(items) == 6, items
    # each of the six by its label, then its value as its row shows it
    for key in WEEKLY_KNOBS:
        lab = K.BY_KEY[key].label + " "
        assert sum(i.startswith(lab) for i in items) == 1, (key, items)
    assert "Oracle blend weight 0.25" in items
    assert "Spread narrowing 0.7" in items
    assert "Upper-tail cap 10" in items
    # the registered form lists nothing
    saved = _saved_form()
    saved["knobs"] = dict(REGISTERED_KNOBS)
    _start(started, _browser_form(saved))
    html = _client().get("/forecast").text
    assert '<span class="fc-ms-list" id="ms-list"></span>' in html


def test_the_badge_names_the_run_it_compares_with(started):
    _weekly_form_kept(started)
    _load_ledger(runs.APP_STATE, [_weekly_row()])
    html = " ".join(_client().get("/forecast").text.split())
    badge = html.split('id="fc-vs-last"', 1)[1].split("</span>", 1)[0]
    assert "Same as run e27e6e" in badge
    assert FA.short_id(WEEKLY_ROW) == "e27e6e"


# -------------------------------------------------------- the digest line

def test_the_digest_endpoint_gives_the_digest_the_run_records(started):
    """The page's form as served, posted to the digest endpoint and to
    /run: the endpoint's digest is the one the run records (60485607 for
    the weekly six; 44136fa3, the shipped set, for the registered form),
    and the endpoint keeps, runs and writes nothing."""
    _weekly_form_kept(started)
    for knobs_, want in ((None, "60485607"), (REGISTERED_KNOBS, "44136fa3")):
        if knobs_ is not None:
            saved = _saved_form()
            saved["knobs"] = dict(knobs_)
            _start(started, _browser_form(saved))
        f = _Fields("fcform")
        f.feed(_client().get("/forecast").text)
        body = {}
        for name, value in f.fields:
            body.setdefault(name, []).append(value)
        before = copy.deepcopy(ui_state._last_form)
        kept = runs.APP_STATE / FA.LAST_FORM_NAME
        stamp = (kept.read_bytes(), kept.stat().st_mtime_ns)
        n = len(started)
        got = _client().post(DIGEST, data=body).json()
        assert got == {"digest": want, "why": ""}
        assert len(started) == n and ui_state._last_form == before
        assert (kept.read_bytes(), kept.stat().st_mtime_ns) == stamp
        spec = _start(started, body)
        assert K.digest(K.record_of(spec)) == want


def test_the_digest_endpoint_reads_the_form_as_the_run_does(started):
    """A day that is not a Saturday snaps to its anchor week; a refused
    value and a missing date give no digest, with the refusal's words."""
    _weekly_form_kept(started)
    body = _browser_form(_saved_form())
    monday = (date.fromisoformat(WEEK) + timedelta(days=2)).isoformat()
    got = _client().post(DIGEST, data={**body, "forecast_date": monday})
    assert got.json()["digest"] == "60485607"
    got = _client().post(DIGEST, data={**body, "knob.oracle.w": "2"}).json()
    assert got["digest"] is None and got["why"].startswith(
        "Oracle blend weight")
    got = _client().post(DIGEST, data={**body, "forecast_date": ""}).json()
    assert got == {"digest": None, "why": "Give a forecast date."}
    got = _client().post(DIGEST, data={**body, "engine": "x"}).json()
    assert got["digest"] is None
    # the run's own field types: what /run answers 422, so does this
    for field in ("drop_same_day", "members"):
        bad = {**body, field: "on"}
        assert _client().post(DIGEST, data=bad).status_code == 422
        assert _post(bad).status_code == 422


def _archive(state: Path, day: str, run_id: str, modified=True,
             knobs_digest=None, record=None):
    """An archive folder: its record, and as asked a knobs.json digest
    and a results.json whose spec carries the knobs `record`."""
    d = state / "archive" / day
    d.mkdir(parents=True, exist_ok=True)
    AR.write_record(d, run_id, True, modified=modified,
                    hub_names=not modified)
    if knobs_digest:
        (d / "knobs.json").write_text(json.dumps({"digest": knobs_digest}))
    if record is not None:
        spec = {"engine": "all", "forecast_date": day,
                "extra": {K.RECORD_KEY: record} if record else {}}
        (d / "results.json").write_text(json.dumps(
            {"spec": json.dumps(spec), "forecast_date": day}))
    return d


def test_the_newest_archived_round_names_its_run_and_digest(
        tmp_path, monkeypatch):
    state = tmp_path / "state"
    monkeypatch.setattr(runs, "APP_STATE", state)
    assert FA.archived_round() is None                      # no archive
    d = _archive(state, "2026-11-14", "20261118T101010-8089f5",
                 modified=False)
    # nothing to read the settings from: no digest, never a guess
    assert FA.archived_round() == {"asof": "2026-11-14",
                                   "round": "2026-11-21",
                                   "run": "8089f5", "digest": None}
    # archived unmodified, yet with an optional setting on (no knobs.json
    # is written for it): its results.json spec, not the shipped set's
    rec = {"output.horizon_minus1": True}
    _archive(state, "2026-11-14", "20261118T101010-8089f5",
             modified=False, record=rec)
    assert K.digest(rec) != K.digest({})
    assert FA.archived_round()["digest"] == K.digest(rec)
    (d / "results.json").write_text("{not json")             # unreadable
    assert FA.archived_round()["digest"] is None
    _archive(state, "2026-11-14", "20261118T101010-8089f5",
             modified=False, record={})
    assert FA.archived_round()["digest"] == "44136fa3"      # the shipped set
    _archive(state, "2026-11-21", WEEKLY_ROW, knobs_digest="0badbeef")
    # no ledger row and no results.json: the folder's knobs.json
    assert FA.archived_round()["digest"] == "0badbeef"
    # the run's ledger row: the run page's digest
    _load_ledger(state, [_weekly_row()])
    assert FA.archived_round() == {"asof": "2026-11-21",
                                   "round": "2026-11-28",
                                   "run": "e27e6e", "digest": "60485607"}
    # a newer folder without its record is passed over
    (state / "archive" / "2026-11-28").mkdir()
    assert FA.archived_round()["asof"] == "2026-11-21"


def test_the_run_row_carries_the_digest_line_and_its_reference(started):
    _weekly_form_kept(started)
    html = _client().get("/forecast").text
    line = html.split('<div id="fc-digest"', 1)[1].split("</div>", 1)[0]
    assert "data-ref" not in line and " hidden>" in line
    _archive(runs.APP_STATE, "2026-11-21", WEEKLY_ROW)
    _load_ledger(runs.APP_STATE, [_weekly_row()])
    html = _client().get("/forecast").text
    line = html.split('<div id="fc-digest"', 1)[1].split("</div>", 1)[0]
    assert ('class="fc-est fc-digest" data-ref="60485607" '
            'data-ref-name="round 2026-11-28\'s run e27e6e" hidden>') in line
    # the line's words name it: no list label to read twice
    assert '<ul class="uk-meta">' in line and "aria-label" not in line


# ------------------------------------------------------------ the close time

def test_week_info_carries_the_windows_close():
    from app.core import hubcheck
    from app.ui.routes import output
    rounds = sorted(hubcheck.vendored_rules()["rounds"])
    ref = next(r for r in rounds if r >= "2026-11-28")
    week = (date.fromisoformat(ref) - timedelta(days=7)).isoformat()
    window = hubcheck.submission_window(ref)
    close = output._deadline_utc(window[1])
    now = close - timedelta(hours=30)
    wi = FA.week_info(week, now=now)
    assert wi["state"] == "due"
    assert wi["closes"] == close.strftime("%Y-%m-%dT%H:%M:%SZ")
    assert wi["closes_et"] == f"{window[1]:%a %Y-%m-%d}, 11 PM ET"
    # closed: nothing to warn about
    wi = FA.week_info(week, now=close + timedelta(hours=1))
    assert wi["state"] == "closed" and wi["closes"] == wi["closes_et"] == ""
    # the API carries it as the page's round row reads it
    got = _client().get(f"/api/forecast/week-info?week={week}").json()
    assert set(got) >= {"closes", "closes_et"}

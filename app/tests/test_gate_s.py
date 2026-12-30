"""Gate S: the owner's weekly model settings, pinned, so a later change can
show it left them alone.

The weekly run as of 2026-11-21 (ledger row 20261125T205457-e27e6e: 53
locations, both models) ran six settings off the shipped ones: Spread
narrowing 0.7, Oracle blend weight 0.25, Upper-tail cap 10, Upper-tail
level larger, Upper-tail form shrink and Seed denominator expected total
(early season). Held here:

  * the Forecast form for that week, posted to /run as the browser posts
    it, starts that run's spec byte for byte, and the console's own run
    records it so in the ledger, with the run's knobs record (stopped at
    its first fit: nothing fits); a step that adds to what the console
    records names each key it adds in ADDED_KEYS, and any other change
    fails;
  * that spec reads modified (digest 60485607, settings digest 4ba645b4),
    not research, under the non-hub names; the registered form (every
    setting at its shipped value) records no knobs (44136fa3, a86a7e3c);
  * the form as the console saved it restores into the Forecast tab with
    the Oracle step on and the panel reading "6 changed · non-hub names";
  * twelve real ledger rows read as they did: what the knobs, the run
    pages, Storage and Output say about each (a characterization: the
    readers' answers on flubnf-2.0 c49ae5b7, in ledger_readers.json).

The weekly run used the public engine (lanl/PyBNF's Liu-West filter, the
default); the suite pins the private one. Each form is posted under both:
the spec a form gives must not depend on the engine this computer has.

Fixtures, in fixtures/gate_s/:

  weekly_spec.json     the row's spec_json, byte for byte
  last_form.json       app/state/last_form.json as the console wrote it
                       (forecast_aids.save_last_form), holding the six
  ledger_rows.json     the rows, every column; machine paths read /state
                       (the console's state folder, at either of the two
                       places the clone has lived) and /hub (the hub clone)
  ledger_readers.json  the readers' answers. Regenerate only for a
                       deliberate change, and read its diff:

    python app/tests/test_gate_s.py --write-golden
"""
import json
import os
import re
import sys
import time
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

if __name__ == "__main__":
    # the golden regeneration runs without conftest: as it does, keep the
    # state folder and the hub out of the checkout and this machine's clone
    import atexit
    import shutil
    import tempfile
    _state = tempfile.mkdtemp(prefix="flubnf-golden-state-")
    atexit.register(shutil.rmtree, _state, True)
    os.environ.setdefault("FLUBNF_STATE_DIR", _state)
    os.environ.setdefault("FLUBNF_HUB", os.path.join(_state, "no-hub"))

import pytest                                                # noqa: E402

from app.core import archive_record                          # noqa: E402
from app.core import data                                    # noqa: E402
from app.core import knobs as K                              # noqa: E402
from app.core import run_label                               # noqa: E402
from app.core import runs                                    # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures" / "gate_s"
GOLDEN = FIX / "ledger_readers.json"
#: the weekly run's as-of (a Saturday) and its spec as the ledger holds it
WEEK = "2026-11-21"
WEEKLY_SPEC = (FIX / "weekly_spec.json").read_text(encoding="utf-8")
WEEKLY_ROW = "20261125T205457-e27e6e"
#: the six settings, as the run's knobs record holds them
WEEKLY_KNOBS = {"oracle.narrow": 0.7, "oracle.w": 0.25,
                "output.tail_cap": 10.0, "output.tail_level": "larger",
                "output.tail_mode": "shrink",
                "pf.seed_denominator": "season_total_early"}
#: the same six fields at their shipped values, as the panel's options
#: and inputs post them: the registered form
REGISTERED_KNOBS = {"oracle.narrow": "1", "oracle.w": "0.5",
                    "output.tail_cap": "0", "output.tail_level": "mean",
                    "output.tail_mode": "clip",
                    "pf.seed_denominator": "to_date"}

#: keys a later step adds to what the console records for the weekly form,
#: by their place in the spec ("extra.<key>", or a RunSpec field), each
#: with the value the step gives it there. The expected spec is the run's
#: with these put in; every other byte is the run's. Empty: the spec
#: exactly as it ran. A step's key the console writes as the run opens, and
#: not in the spec the form gives, goes in RECORDED_KEYS.
ADDED_KEYS: dict = {}
#: the same for the registered form, where a step's key may take another
#: value (by default the weekly form's)
REGISTERED_ADDED_KEYS: dict = dict(ADDED_KEYS)
#: the settings table (knobs.complete_record): what the weekly run ran at,
#: and the default of each of the six
RECORDED_KEYS: dict = {"extra.settings_table": {
    "values": {
        "data.partial_week": "keep", "data.trailing_zero": "keep",
        "groundhog.aux": "flusurv", "groundhog.aux_weight": 0.5,
        "groundhog.bandwidth": 2, "groundhog.kernel_sd": 1.0,
        "groundhog.min_donors": 30, "groundhog.own_share": 0.5,
        "groundhog.stage_sd": 0.0, "groundhog.stage_side": "both",
        "groundhog.trend_sd": 0.0,
        "oracle.bandwidth": 2, "oracle.count_floor": 10.0,
        "oracle.min_donor_seasons": 2, "oracle.min_paths": 30,
        "oracle.narrow": 0.7, "oracle.stage_sd": 0.0,
        "oracle.stage_side": "both", "oracle.submitted_seed": 2026091801,
        "oracle.w": 0.25, "oracle.w_aux": 0.5,
        "output.floor_lam": 0.35, "output.horizon_minus1": False,
        "output.rate_change_pmf": False, "output.tail_cap": 10.0,
        "output.tail_floor": 0.0, "output.tail_hist": 0.0,
        "output.tail_level": "larger", "output.tail_mode": "shrink",
        "pf.attack_rate": 0.18, "pf.initialization": "rand",
        "pf.jitter": 0.15, "pf.particles": 10_000,
        "pf.prior.Reff": [0.6, 2.5], "pf.prior.eps1": [0.0, 1.0],
        "pf.prior.mult": [0.002, 1.0], "pf.prior.phi1": [0.0, 52.0],
        "pf.prior.r": [0.1, 40.0], "pf.replicates": 3, "pf.s0": 0.85,
        "pf.seed_denominator": "season_total_early",
        "run.drop_same_day": False, "run.season_start": "2026-08-01",
        "run.weeks_to_drop": 0},
    "defaults": {
        "oracle.narrow": 1.0, "oracle.w": 0.5, "output.tail_cap": 0.0,
        "output.tail_level": "mean", "output.tail_mode": "clip",
        "pf.seed_denominator": "to_date"}}}

#: the day the golden's run names were read: the labels' year rule
#: (app/core/run_label.py) takes "this year" from it, not from the clock
TODAY = date(2026, 12, 3)


def _expected(spec: dict, added: dict) -> str:
    """The spec text a form must give: `spec` with the named keys put in,
    as RunSpec.to_json writes it."""
    spec = json.loads(json.dumps(spec))
    for path, value in added.items():
        *up, leaf = path.split(".")
        node = spec
        for p in up:
            node = node.setdefault(p, {})
        node[leaf] = value
    return json.dumps(spec, sort_keys=True)


#: the weekly spec as the weekly form must give it (the stored text itself
#: while no key is named)
WEEKLY_EXPECTED = (_expected(json.loads(WEEKLY_SPEC), ADDED_KEYS)
                   if ADDED_KEYS else WEEKLY_SPEC)
#: and as the ledger must hold it
WEEKLY_RECORDED = _expected(json.loads(WEEKLY_EXPECTED), RECORDED_KEYS)


def _registered_expected() -> str:
    """The registered form's spec: the weekly one without the knobs record
    and the seed rule's engine key, with REGISTERED_ADDED_KEYS put in."""
    want = json.loads(WEEKLY_SPEC)
    for key in ("knobs", "seed_denominator"):
        del want["extra"][key]
    return _expected(want, REGISTERED_ADDED_KEYS)


def _assert_weekly_settings(spec) -> None:
    """A spec carries the weekly settings: the six, their digests, and
    modified, not research, under the non-hub names."""
    rec = K.record_of(spec)
    assert rec == WEEKLY_KNOBS
    assert K.digest(rec) == "60485607"
    assert K.settings_digest(rec) == "4ba645b4"
    assert K.modified(spec) is True
    assert runs.is_research(spec) is False
    assert K.hub_names(spec) is False


# --------------------------------------------------------------- the console


@pytest.fixture(params=["public", "private"])
def engine(request, _engine_pinned_private, monkeypatch):
    """The engine the console runs: the public one (the weekly run's) and
    the private one (the suite's pin), each in turn."""
    monkeypatch.setenv("FLUBNF_ENGINE", request.param)
    return request.param


@pytest.fixture
def console(engine, tmp_path, monkeypatch, pf_engine_ready):
    """The console on a machine with the engine and a hub whose newest week
    is WEEK (live and archived; every location at 100 admissions, so Data
    issues has nothing to ask), its state folder in tmp_path."""
    from app.ui import retro_seasons as ui_retro_seasons
    from app.ui import shared as ui_shared
    from app.ui import state as ui_state
    from flubnf.settings import load_locations
    monkeypatch.setattr(runs, "APP_STATE", tmp_path / "state")
    hub = tmp_path / "hub"
    arch = hub / "auxiliary-data" / "target-data-archive"
    arch.mkdir(parents=True)
    (hub / "target-data").mkdir()
    weeks = [(date.fromisoformat(WEEK) - timedelta(days=7 * i)).isoformat()
             for i in range(7, -1, -1)]
    locs = load_locations()                  # the packaged table: no clone
    rows = ["date,location,location_name,value,weekly_rate"]
    rows += [f"{w},{c},{n},100,1.0" for w in weeks
             for c, n in zip(locs.location, locs.location_name)]
    text = "\n".join(rows) + "\n"
    (hub / data.LIVE_TARGET).write_text(text)
    (arch / f"target-hospital-admissions_{WEEK}.csv").write_text(text)
    monkeypatch.setattr(data, "HUB", hub)
    monkeypatch.setattr(data, "ARCHIVE", arch)
    monkeypatch.setattr(ui_state, "data_mod", data)
    monkeypatch.setattr(ui_retro_seasons, "RETRO_ROOT", tmp_path / "retro")
    monkeypatch.setattr(ui_retro_seasons, "RETRO_SEAL", tmp_path / "noseal")
    status, form = dict(ui_state._status), dict(ui_state._last_form)
    log = list(ui_state._status.get("log") or [])
    ui_state._last_form.clear()
    ui_shared._invalidate_scans()
    yield hub
    ui_state._status.clear()
    ui_state._status.update(status)
    ui_state._status["log"][:] = log
    ui_state._last_form.clear()
    ui_state._last_form.update(form)
    ui_shared._invalidate_scans()


@pytest.fixture
def started(console, monkeypatch):
    """The run itself stubbed: [the specs /run started]."""
    from app.ui import pipeline as ui_pipeline
    got = []
    monkeypatch.setattr(ui_pipeline, "_run_all", got.append)
    return got


def _client():
    from fastapi.testclient import TestClient
    from app.ui import server as srv
    return TestClient(srv.app)


def _saved_form() -> dict:
    return json.loads((FIX / "last_form.json").read_text(encoding="utf-8"))


def _browser_form(saved: dict, **fields) -> dict:
    """What the Forecast form posts for a saved form and WEEK: every panel
    field (knob.<key>, the older ones under their own names), the pick,
    and the Season start the page's script fills in (August 1 of the
    week's season)."""
    body = {f"{K.FORM_PREFIX}{k}": v for k, v in saved["knobs"].items()}
    for k, v in saved.items():
        if k != "knobs":
            body[k] = v if isinstance(v, list) else str(v)
    body.update(forecast_date=WEEK, mode="realtime",
                season_start="2026-08-01")
    body.update(fields)
    return body


def _post(body):
    """Post a form to /run from the Forecast tab."""
    from app.ui import state as ui_state
    ui_state._status["running"] = None
    ui_state._status["flash"] = None
    return _client().post("/run", data=body, follow_redirects=False,
                          headers={"referer": "http://testserver/forecast"})


def _start(started: list, body) -> runs.RunSpec:
    """Post a form to /run: the spec it started."""
    from app.ui import state as ui_state
    n = len(started)
    r = _post(body)
    flash = ui_state._status.get("flash")
    ui_state._status["running"] = None
    assert r.status_code == 303 and len(started) == n + 1, flash
    return started[-1]


def test_the_weekly_form_starts_the_weekly_spec_byte_for_byte(started):
    """The owner's form for the week, posted to /run, starts the spec the
    weekly run recorded, byte for byte: the weekly run's settings, which a
    step that changes them must name, key by key, in ADDED_KEYS."""
    spec = _start(started, _browser_form(_saved_form()))
    assert spec.to_json() == WEEKLY_EXPECTED
    _assert_weekly_settings(spec)
    # the Season start left blank (a re-run, an older page): the same run
    blank = _start(started, _browser_form(_saved_form(), season_start=""))
    assert blank.to_json() == spec.to_json()


def test_the_weekly_form_is_recorded_byte_for_byte(console, monkeypatch):
    """The console's own run of the weekly form (pipeline._run_all, as /run
    schedules it) writes the weekly spec into the ledger byte for byte,
    with its settings table (RECORDED_KEYS) and nothing else added, and
    the knobs record the weekly run wrote: its outcome's summary and
    knobs.json. The run is stopped at its first fit (the console's own
    Stop, which no step contains), so nothing fits; it ends stopped and
    leaves the console free."""
    from app.core.engines import pf as pf_engine
    from app.ui import pipeline as ui_pipeline
    from app.ui import state as ui_state
    from app.ui import versions as ui_versions

    reached = []

    def first_fit(spec, workroot):
        reached.append(spec.to_json())
        raise pf_engine.RunStopped("stopped at the first fit")
    monkeypatch.setattr(pf_engine, "prepare", first_fit)
    monkeypatch.setattr(pf_engine, "execute",
                        lambda w: pytest.fail("a fit ran"))
    monkeypatch.setattr(ui_pipeline, "_sleep_guard", lambda: None)
    monkeypatch.setattr(ui_versions, "_engine_versions_for_ledger",
                        lambda e: {})
    r = _post(_browser_form(_saved_form()))
    assert r.status_code == 303, ui_state._status.get("flash")
    assert reached == [WEEKLY_RECORDED]
    # the console is free again: no claim, the engine lock released
    assert ui_state._status["running"] is None
    assert ui_state._engine_lock.acquire(blocking=False)
    ui_state._engine_lock.release()
    rows = runs.Ledger().rows(5)
    assert len(rows) == 1
    row = rows[0]
    assert row["spec"] == WEEKLY_RECORDED
    _assert_weekly_settings(row["spec"])
    out = json.loads(row["outcome"])
    assert row["status"] == "stopped" and "error" not in out
    # the knobs record is the one the weekly run wrote, word for word
    weekly = next(x for x in _rows() if x["run_id"] == WEEKLY_ROW)
    assert out["knobs"] == json.loads(weekly["outcome_json"])["knobs"]
    kj = json.loads((runs.APP_STATE / "workroots" / row["run_id"]
                     / "knobs.json").read_text(encoding="utf-8"))
    assert kj["values"] == WEEKLY_KNOBS and kj["digest"] == "60485607"
    assert kj["override"] is None
    assert kj["files"] == "non-hub names (<hub id>-modified)"
    # the run read its week's live file, as the weekly run did
    assert out["data_source"]["kind"] == "live"
    assert out["data_source"]["newest_week"] == WEEK


def test_the_weekly_spec_reads_modified_under_the_non_hub_names():
    """The weekly settings' identity, as the run page, results.json and
    knobs.json record it: digest 60485607 (the run recorded the same in
    its outcome), settings digest 4ba645b4; modified, not research, its
    files under the non-hub names."""
    _assert_weekly_settings(WEEKLY_SPEC)
    # what the console wrote when the run ended (ledger outcome_json)
    row = next(r for r in _rows() if r["run_id"] == WEEKLY_ROW)
    assert json.loads(row["outcome_json"])["knobs"]["digest"] == "60485607"
    assert row["spec_json"] == WEEKLY_SPEC


def test_the_registered_form_records_no_knobs(started):
    """The same form with the six at their shipped values: a shipped run,
    no knobs record (digest 44136fa3, the first 8 hex of sha256("{}");
    settings digest a86a7e3c), not modified, not research, the hub names;
    its spec the weekly one without the record and the seed rule's
    engine key."""
    assert K.digest({}) == "44136fa3"
    assert K.settings_digest({}) == "a86a7e3c"
    saved = _saved_form()
    saved["knobs"].update(REGISTERED_KNOBS)
    spec = _start(started, _browser_form(saved))
    assert "knobs" not in spec.extra and K.record_of(spec) == {}
    assert K.digest(K.record_of(spec)) == "44136fa3"
    assert K.settings_digest(K.record_of(spec)) == "a86a7e3c"
    assert K.modified(spec) is False
    assert runs.is_research(spec) is False
    assert K.hub_names(spec) is True
    assert spec.to_json() == _registered_expected()


class _Fields(HTMLParser):
    """The fields one form posts (name, value), its disabled ones apart,
    as a browser sends them: checked boxes only, a select's selected
    option (else its first)."""

    def __init__(self, form_id):
        super().__init__()
        self.form_id, self.inside = form_id, False
        self.fields, self.disabled = [], set()
        self._select, self._opts = None, []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form":
            self.inside = a.get("id") == self.form_id
        if not self.inside or (not a.get("name") and tag != "option"):
            return
        if tag in ("input", "select", "textarea") and "disabled" in a:
            self.disabled.add(a["name"])
            return
        if tag == "input":
            if a.get("type") in ("checkbox", "radio"):
                if "checked" in a:
                    self.fields.append((a["name"], a.get("value", "on")))
            elif a.get("type") not in ("submit", "button"):
                self.fields.append((a["name"], a.get("value", "")))
        elif tag == "select":
            self._select, self._opts = a["name"], []
        elif tag == "option" and self._select is not None:
            self._opts.append((a.get("value", ""), "selected" in a))

    def handle_endtag(self, tag):
        if tag == "form":
            self.inside = False
        if tag == "select" and self._select is not None:
            picked = [v for v, s in self._opts if s] or [self._opts[0][0]]
            self.fields.append((self._select, picked[0]))
            self._select = None


def test_the_saved_form_restores_with_the_oracle_step_on(started,
                                                         monkeypatch):
    """The saved form, restored into the Forecast tab after a restart:
    the Oracle step on (its group open on its two changed rows, nothing
    turning it off), the panel reading "6 changed · non-hub names", and
    the page's form, posted as it stands, starting the weekly spec."""
    from app.ui import forecast_aids as FA
    from app.ui import state as ui_state
    kept = runs.APP_STATE / FA.LAST_FORM_NAME
    kept.parent.mkdir(parents=True, exist_ok=True)
    kept.write_bytes((FIX / "last_form.json").read_bytes())
    # written by an earlier process: restored once, dated the newest week
    old = time.time() - 3600
    os.utime(kept, (old, old))
    monkeypatch.setattr(FA, "_STARTED", time.time())
    monkeypatch.setitem(FA._restored, "done", False)
    html = _client().get("/forecast").text
    assert ui_state._last_form["knobs"] == _saved_form()["knobs"]
    assert ui_state._last_form["forecast_date"] == WEEK
    assert ('id="ms-state" aria-live="polite">6 changed · non-hub names'
            '</span>') in html
    # the Oracle step's group opens on its two changed rows
    step = html.split('id="ms-step"', 1)[1].split("</details>", 1)[0]
    assert step.startswith(" open>"), step[:40]
    assert '<span class="ms-n">2 changed</span>' in step
    f = _Fields("fcform")
    f.feed(html)
    posted = dict(f.fields)
    assert posted["knob.oracle.w"] == "0.25"
    assert posted["knob.oracle.narrow"] == "0.7"
    assert not {n for n in f.disabled if n.startswith("knob.")}
    # nothing on the form turns the step off (the plain filter is a
    # re-run's field, "none")
    assert posted.get("oracle", "") != "none"
    # posted as it stands, it starts the weekly run, the step's settings
    # recorded (they are dropped when the step is off)
    body = {}
    for name, value in f.fields:
        body.setdefault(name, []).append(value)
    spec = _start(started, body)
    assert spec.to_json() == WEEKLY_EXPECTED
    _assert_weekly_settings(spec)
    assert K.step_values(spec.extra) == {"oracle.narrow": 0.7,
                                         "oracle.w": 0.25}
    assert runs.oracle_label(spec.extra, spec) == "on, weight 0.25"


# ------------------------------------------------------------------ the ledger

_COLS = ("run_id", "created_utc", "spec_json", "flubnf_sha", "pybnf_sha",
         "engine_versions", "workroot", "status", "outcome_json",
         "finished_utc", "elapsed_s")


def _rows() -> list:
    return json.loads((FIX / "ledger_rows.json").read_text(encoding="utf-8"))


class _Today(date):
    """run_label's date with today fixed at TODAY (the year rule)."""

    @classmethod
    def today(cls):
        return cls(TODAY.year, TODAY.month, TODAY.day)


def _load_ledger(state: Path, rows: list) -> None:
    """The rows into the console's ledger in `state`, every column as it
    was."""
    led = runs.Ledger(state / "ledger.sqlite")
    led._db.executemany(
        f"INSERT INTO runs ({', '.join(_COLS)}) "
        f"VALUES ({', '.join('?' for _ in _COLS)})",
        [tuple(r[c] for c in _COLS) for r in rows])
    led._db.commit()


def _words(text) -> str:
    """A fact's words: its markup (a relWIS figure's span and verdict
    icon) left out."""
    return " ".join(re.sub(r"<[^>]+>", " ", str(text)).split())


def _readers(row: dict) -> dict:
    """What the console's readers say about one ledger row: the knobs
    record, every surface's research and modified tests, the settings the
    run page, the Forecast tab's latest-run card and the weekly report
    list, the run's name, Storage's facts and Output's reads. Run names
    and the data source are read from the console's ledger, as the pages
    read them."""
    from app.ui import shared as ui_shared
    from app.ui.routes import output as output_routes
    rid, spec, outcome = row["run_id"], row["spec_json"], row["outcome_json"]
    o = json.loads(outcome)
    extra = json.loads(spec).get("extra") or {}
    rec = K.record_of(spec)
    led = runs.Ledger().row(rid)
    out = {
        "knobs": {"digest": K.digest(rec),
                  "settings_digest": K.settings_digest(rec),
                  "label": K.label(K.from_record(rec)),
                  "modified": K.modified(spec),
                  "hub_names": K.hub_names(spec),
                  "override": K.override_reason(spec),
                  "optional_rows": K.optional_label(spec)},
        "runs": {"is_research": runs.is_research(spec),
                 "is_modified": runs.is_modified(spec),
                 "is_contained": runs.is_contained(spec),
                 "model_settings": runs.model_settings_label(spec),
                 "files": runs.files_label(spec),
                 "oracle": runs.oracle_label(extra, spec),
                 "groundhog_donors": runs.analogue_donors_label(extra),
                 "pf_member": runs.pf_member_name(o, rid),
                 "display": runs.run_display(rid, spec),
                 "settings": runs.spec_settings(spec, outcome, run_id=rid),
                 "report_settings": runs.report_settings(spec, outcome)},
        "name": ui_shared._run_name(rid, spec, today=TODAY),
        "label": ui_shared._run_label(rid, spec),
        "storage": {"pf_member": ui_shared._pf_member_label(o, rid),
                    "facts": [[_words(i["text"]), i["state"]] for i in
                              ui_shared._outcome_items(outcome, run_id=rid)]},
        "output": {"data_source": output_routes._run_data_source(rid),
                   "realtime": archive_record.realtime_of(spec),
                   "full_scope": archive_record.scope_of(spec),
                   "files_complete": {
                       m: output_routes._file_complete(led, m, None, spec)
                       for m in sorted(o.get("submissions") or {})}}}
    return json.loads(json.dumps(out))            # pairs as lists


def snapshot(mp, state: Path) -> dict:
    """The golden's object: every row loaded into a fresh ledger in
    `state` and read."""
    mp.setattr(runs, "APP_STATE", state)
    mp.setattr(run_label, "date", _Today)
    rows = _rows()
    _load_ledger(state, rows)
    return {"_about": ("what the console's readers say about each row of "
                       "ledger_rows.json, read on flubnf-2.0 c49ae5b7 for "
                       "test_gate_s.py; regenerate only for a deliberate "
                       "change: python app/tests/test_gate_s.py "
                       "--write-golden"),
            "rows": {r["run_id"]: _readers(r) for r in rows}}


def test_the_ledger_rows_keep_every_column(tmp_path, monkeypatch):
    """The rows go into the console's ledger and come back as they were:
    every column the run page and Storage read, newest first."""
    monkeypatch.setattr(runs, "APP_STATE", tmp_path)
    rows = _rows()
    _load_ledger(tmp_path, rows)
    led = runs.Ledger()
    for r in rows:
        got = led.row(r["run_id"])
        assert got == {"run_id": r["run_id"],
                       "created_utc": r["created_utc"],
                       "spec": r["spec_json"], "status": r["status"],
                       "outcome": r["outcome_json"],
                       "finished_utc": r["finished_utc"],
                       "elapsed_s": r["elapsed_s"],
                       "flubnf_sha": r["flubnf_sha"],
                       "engine_versions": r["engine_versions"]}, r["run_id"]
    newest_first = sorted(rows, key=lambda r: -r["created_utc"])
    assert [r["run_id"] for r in led.rows(50)] == [
        r["run_id"] for r in newest_first]
    # the weekly row's spec is the weekly spec
    assert led.row(WEEKLY_ROW)["spec"] == WEEKLY_SPEC
    # no machine path left in the fixture
    text = (FIX / "ledger_rows.json").read_text(encoding="utf-8")
    assert "/Users/" not in text and "\\Users\\" not in text


def test_the_ledger_rows_read_as_they_did(tmp_path, monkeypatch):
    """Each row reads as it did on flubnf-2.0 (ledger_readers.json, a
    characterization): modified or not, research or not, which names its
    files carry, its settings in words, its name and its member's. A
    change here is a change to what a past run says."""
    got = snapshot(monkeypatch, tmp_path)["rows"]
    want = json.loads(GOLDEN.read_text(encoding="utf-8"))["rows"]
    assert sorted(got) == sorted(want)
    for rid in want:
        assert got[rid] == want[rid], rid
    # the weekly row, by hand: modified, its files under the non-hub names
    week = got[WEEKLY_ROW]
    assert week["knobs"]["digest"] == "60485607"
    assert week["knobs"]["settings_digest"] == "4ba645b4"
    assert (week["runs"]["is_modified"], week["runs"]["is_research"],
            week["knobs"]["hub_names"]) == (True, False, False)
    # the row without knobs: the registered settings
    reg = got["20261014T132759-ee4188"]
    assert (reg["knobs"]["digest"], reg["knobs"]["settings_digest"]) == (
        "44136fa3", "a86a7e3c")
    assert (reg["runs"]["is_modified"], reg["runs"]["is_research"],
            reg["knobs"]["hub_names"]) == (False, False, True)


# ------------------------------------------------------------- regenerate

if __name__ == "__main__":
    if sys.argv[1:] != ["--write-golden"]:
        sys.exit(__doc__)
    import tempfile
    with tempfile.TemporaryDirectory() as d, \
            pytest.MonkeyPatch.context() as mp:
        obj = snapshot(mp, Path(d))
    GOLDEN.write_text(json.dumps(obj, indent=1, sort_keys=True,
                                 ensure_ascii=False) + "\n",
                      encoding="utf-8", newline="\n")
    print(f"wrote {GOLDEN.relative_to(REPO)}")

"""What a run's record means, whatever the defaults become.

A record made before 2026-12-30 says two things only by leaving them out:
that the Oracle step ran, and every setting at its default. Both keep the
meaning they had. A record made since holds every setting's value
(knobs.complete_record), the Oracle step's among them when it ran."""
import copy
import dataclasses
import json
from pathlib import Path

import pytest

from app.core import experiments as X
from app.core import knobs as K
from app.core import oracle as O
from app.core import runs as R
from app.core.engines import analogue as EA
from flubnf import analogue as AN

from test_oracle_step import _run, console, hubfiles             # noqa: E402,F401

#: a console run's spec as the ledger held it in November 2026: no `oracle`
#: key, no settings table, the settings off their defaults under `knobs`
STORED = {
    "engine": "all", "forecast_date": "2026-11-21",
    "locations": ["Alaska", "US"], "season_start": "2026-08-01",
    "weeks_to_drop": 0, "weeks_to_nowcast": 0, "drop_same_day": False,
    "replicates": 3, "particles": 10000, "jitter": 0.15,
    "extra": {
        "mode": "realtime",
        "aux_pools": [{"stream": "flusurv", "weight": 0.5}],
        "analogue_aux": "flusurv+flusurv@06eff6a7",
        "local_pools": {"own_share": 0.5, "anchor_weight": "kernel",
                        "kernel_sd": 1.0, "ess_floor": 30.0},
        "knobs": {"oracle.narrow": 0.7, "output.tail_cap": 10.0}}}


def _shipped():
    d = copy.deepcopy(STORED)
    del d["extra"]["knobs"]
    return d


def _move(monkeypatch, **defaults):
    """Move shipped defaults, as a later version would: the engine's
    constant and so the registry's."""
    reg = tuple(dataclasses.replace(k, default=defaults[k.key])
                if k.key in defaults else k for k in K.REGISTRY)
    monkeypatch.setattr(K, "REGISTRY", reg)
    monkeypatch.setattr(K, "BY_KEY", {k.key: k for k in reg})


def _rows(table):
    return {r["key"]: r for r in table}


MOVED = {"oracle.w": 0.25, "pf.seed_denominator": "season_total_early",
         "groundhog.trend_sd": 0.2, "output.floor_lam": 0.5,
         "output.horizon_minus1": True, "pf.prior.r": (0.1, 60.0)}


def _opened(tmp_path, spec):
    led = R.Ledger(tmp_path / "ledger.sqlite")
    rid = led.open_run(spec, Path("pending"), {})
    row = led._db.execute("SELECT spec_json FROM runs WHERE run_id=?",
                          (rid,)).fetchone()
    return json.loads(row[0])


# --- the Oracle step ---------------------------------------------------------

@pytest.mark.parametrize("extra", [{}, {"mode": "realtime"},
                                   {"oracle": None}, {"oracle": ""},
                                   {"oracle": "applied"}, None])
def test_only_none_leaves_the_step_out(extra):
    assert O.wanted(extra)
    assert not O.wanted({**(extra or {}), "oracle": "none"})


def test_a_record_without_the_key_took_the_step():
    for d in (STORED, _shipped()):
        assert "oracle" not in d["extra"]
        assert O.wanted(d["extra"])
        assert not R.is_research(d)
        assert R.oracle_label(d["extra"], d).startswith("on")
        assert all(r["applies"] for r in K.recorded(d)
                   if r["key"].startswith("oracle."))


def _step(d):
    return {k for k in d["extra"][K.TABLE_KEY]["values"]
            if k.startswith("oracle.")}


def test_a_new_runs_table_says_whether_it_took_the_step(tmp_path):
    asked = {"mode": "realtime"}
    d = _opened(tmp_path, R.RunSpec(engine="all", forecast_date="2026-11-21",
                                    extra=asked))
    assert _step(d) == {k.key for k in K.REGISTRY if k.stage == "step"}
    # one key is added, and the caller's own dictionary is left alone
    assert set(d["extra"]) == {"mode", K.TABLE_KEY}
    assert asked == {"mode": "realtime"}
    assert not R.is_research(d) and not K.modified(d)
    # the weight it asked for, before the run is done
    assert R.oracle_label(d["extra"], d) == "on, weight 0.5"
    # the step asked for in words reads the same; the filter alone, or a run
    # with no filter, holds none of the step's settings
    d = _opened(tmp_path, R.RunSpec(engine="all", forecast_date="2026-11-21",
                                    extra={"oracle": "applied"}))
    assert _step(d) and d["extra"]["oracle"] == "applied"
    assert R.oracle_label(d["extra"], d) == "on, weight 0.5"
    assert not R.is_research(d)
    for engine, extra in (("pf", {"oracle": "none"}), ("analogue", {})):
        d = _opened(tmp_path, R.RunSpec(
            engine=engine, forecast_date="2026-11-21", extra=dict(extra)))
        assert not _step(d) and d["extra"].get("oracle") == extra.get("oracle")


# --- the settings ------------------------------------------------------------

def test_a_new_run_records_every_setting_that_applies(tmp_path):
    spec = R.RunSpec(**copy.deepcopy(STORED))
    d = _opened(tmp_path, spec)
    now = _rows(K.effective(copy.deepcopy(STORED)))
    table = d["extra"][K.TABLE_KEY]
    assert table["values"] == K.jsonable(
        {k: r["value"] for k, r in now.items()
         if r["applies"] and r["value"] is not None})
    assert table["values"]["oracle.narrow"] == 0.7
    assert table["values"]["oracle.w"] == 0.5
    assert table["defaults"] == {"oracle.narrow": 1.0, "output.tail_cap": 0.0}
    # the spec the run carries on with holds the same
    assert spec.extra[K.TABLE_KEY] == table


def test_a_stored_run_reads_the_same_after_its_defaults_move(
        tmp_path, monkeypatch):
    old = (copy.deepcopy(STORED), _shipped())
    new = tuple(_opened(tmp_path, R.RunSpec(**copy.deepcopy(d)))
                for d in old)

    def read(d):
        # through JSON, as the ledger gives it
        d = json.loads(json.dumps(d))
        return {"table": K.recorded(d), "label": R.model_settings_label(d),
                "modified": K.modified(d), "research": R.is_research(d),
                "optional": K.optional_label(d),
                "digest": K.digest(K.record_of(d)),
                "settings_digest": K.settings_digest(K.record_of(d))}
    before = [read(d) for d in (*old, *new)]
    # a record says the same with a table and without one
    assert before[:2] == before[2:]
    assert "narrowing 0.7 (default 1)" in before[0]["label"]
    assert [b["modified"] for b in before[:2]] == [True, False]
    _move(monkeypatch, **MOVED, **{"oracle.narrow": 0.7})
    assert [read(d) for d in (*old, *new)] == before
    # a run about to start takes the new ones
    now = _rows(K.effective(_shipped()))
    assert {k: now[k]["value"] for k in MOVED if k != "groundhog.trend_sd"} \
        == {k: v for k, v in MOVED.items() if k != "groundhog.trend_sd"}
    assert not now["oracle.w"]["modified"]
    d = _opened(tmp_path, R.RunSpec(**_shipped()))
    assert d["extra"][K.TABLE_KEY]["values"]["oracle.w"] == 0.25


def test_the_table_is_no_setting_of_its_own(tmp_path):
    """Nothing that asks what a run changed, or whether it is research,
    reads the table; and a replayed week is not refitted for one."""
    for d in (copy.deepcopy(STORED), _shipped()):
        got = _opened(tmp_path, R.RunSpec(**copy.deepcopy(d)))
        for ask in (K.record_of, K.model_record, K.modified, K.hub_names,
                    R.is_research, R.is_modified, R.badged_research,
                    lambda s: K.digest(K.record_of(s)),
                    lambda s: K.settings_digest(K.record_of(s))):
            assert ask(got) == ask(d)
        assert K.TABLE_KEY not in K.fit_extra(got["extra"])
        assert R.Ledger.DATASET_MARK not in json.dumps(got)


def test_the_defaults_of_the_day_are_never_edited():
    """The table older records are read by. A default that moves changes the
    engine's constant alone: editing a value here would change what every run
    before 2026-12-30 says it ran at. A key is added only for a setting such
    runs were made with, or for a later one at the value that changes
    nothing."""
    assert K.digest(dict(K.DEFAULTS_BEFORE_TABLES)) == "be42a2e9"
    assert "groundhog.zero_anchor" not in K.DEFAULTS_BEFORE_TABLES


def test_settings_no_engine_reads_leave_the_run_to_say_so(tmp_path):
    d = _opened(tmp_path, R.RunSpec(
        engine="all", forecast_date="2026-11-21",
        extra={"local_pools": "yes"}))
    assert d["extra"] == {"local_pools": "yes"}


@pytest.mark.parametrize("engine, extra, says", [
    ("all", {}, "applied"), ("pf", {"oracle": "applied"}, "applied"),
    ("pf", {"oracle": "none"}, "none"), ("analogue", {}, None)])
def test_a_modified_runs_file_says_whether_it_takes_the_step(
        tmp_path, engine, extra, says):
    d = copy.deepcopy(STORED)
    d["engine"] = engine
    d["extra"].update(extra)
    spec = R.RunSpec(**d)
    K.write_record(tmp_path / "before.json", spec)
    K.complete_record(spec)
    K.write_record(tmp_path / "knobs.json", spec)
    body = json.loads((tmp_path / "knobs.json").read_text())
    assert body.get("oracle") == says
    # the table in the spec changes nothing in the file
    assert body == json.loads((tmp_path / "before.json").read_text())


# --- running a stored run again ----------------------------------------------

def test_a_moved_default_is_named(tmp_path, monkeypatch):
    new = _opened(tmp_path, R.RunSpec(**_shipped()))
    assert K.moved_defaults(_shipped()) == K.moved_defaults(new) == []
    _move(monkeypatch, **{"oracle.w": 0.25, "pf.particles": 20_000})
    want = [("Oracle blend weight", 0.5, 0.25)]    # particles: the row's own
    assert K.moved_defaults(_shipped()) == K.moved_defaults(new) == want
    # a run that set it, or had no use for it, is not moved by it
    for change in ({"knobs": {"oracle.w": 0.4}}, {"oracle": "none"}):
        d = _shipped()
        d["extra"].update(change)
        assert K.moved_defaults(d) == []
    d = _shipped()
    d["engine"] = "analogue"
    assert K.moved_defaults(d) == []


def test_a_table_older_than_a_setting_is_read_as_a_record_without_one(
        tmp_path, monkeypatch):
    """The setting did not exist when the run was made, so the run did what
    its unchanging value does, whatever the default is by now."""
    old = _shipped()
    old["extra"]["oracle"] = "none"             # which reads the narrowing
    new = _opened(tmp_path, R.RunSpec(**copy.deepcopy(old)))
    for part in new["extra"][K.TABLE_KEY].values():
        part.pop("pf.narrow", None)
    _move(monkeypatch, **{"pf.narrow": 0.9})
    for d in (old, new):
        assert K.moved_defaults(d) == [("Filter spread narrowing", 1.0, 0.9)]
        assert _rows(K.recorded(d))["pf.narrow"]["value"] == 1.0


@pytest.mark.parametrize("moved", [
    {"groundhog.aux": "both"}, {"groundhog.aux_weight": 0.25},
    {"groundhog.own_share": 0.3, "groundhog.kernel_sd": 2.0},
    {"groundhog.stage_sd": 0.5, "groundhog.stage_side": "below",
     "groundhog.trend_sd": 0.2}])
def test_a_run_that_never_used_a_default_is_not_moved_by_it(
        tmp_path, monkeypatch, moved):
    """The bare calendar analogue has no donors and no weighting; a run with
    donors is re-run on its own bank, whatever the default bank is."""
    bare = _shipped()
    for k in ("aux_pools", "analogue_aux", "local_pools"):
        del bare["extra"][k]
    rows = [(d, _opened(tmp_path, R.RunSpec(**copy.deepcopy(d))))
            for d in (bare, _shipped())]
    _move(monkeypatch, **moved)
    for d in rows[0]:
        assert K.moved_defaults(d) == []
    # nor a run without a stage weight by the side it would have reached
    want = {K.BY_KEY[k].label for k in moved
            if k not in ("groundhog.aux", "groundhog.stage_side")}
    for d in rows[1]:
        assert {m[0] for m in K.moved_defaults(d)} == want


def test_which_donors_a_stage_weight_reached_is_read_by_its_day(
        tmp_path, monkeypatch):
    """A run with a stage weight records the side only where it was not the
    shipped one, so its record says "both" after the shipped side moves."""
    old = _shipped()
    old["extra"]["local_pools"]["stage_sd"] = 0.5
    old["extra"]["knobs"] = {"groundhog.stage_sd": 0.5}
    new = _opened(tmp_path, R.RunSpec(**copy.deepcopy(old)))
    monkeypatch.setattr(AN, "SHIPPED_STAGE_SIDE", "below")
    _move(monkeypatch, **{"groundhog.stage_side": "below"})
    for d in (old, new):
        assert _rows(K.recorded(d))["groundhog.stage_side"]["value"] == "both"
        assert K.moved_defaults(d) == [
            ("Stage-matched donors reached", "both", "below")]


@pytest.mark.parametrize("where", ["knobs", "local_pools"])
def test_a_side_the_record_names_is_read_by_that_name(monkeypatch, where):
    """Whatever is shipped now: the engine's own form of the settings leaves
    out a side equal to the shipped one."""
    d = _shipped()
    d["extra"]["local_pools"]["stage_sd"] = 0.5
    d["extra"]["knobs"] = {"groundhog.stage_sd": 0.5}
    d["extra"][where][
        "groundhog.stage_side" if where == "knobs" else "stage_side"] = "below"
    before = K.recorded(d)
    assert _rows(before)["groundhog.stage_side"]["value"] == "below"
    monkeypatch.setattr(AN, "SHIPPED_STAGE_SIDE", "below")
    _move(monkeypatch, **{"groundhog.stage_side": "below"})
    assert K.recorded(d) == before
    assert _rows(before)["groundhog.stage_side"]["modified"]
    # beside no weight it reached no donor, whatever the record names
    d["extra"]["local_pools"]["stage_sd"] = 0.0
    d["extra"]["knobs"].pop("groundhog.stage_sd", None)
    assert _rows(K.recorded(d))["groundhog.stage_side"]["value"] == "both"


def test_a_setting_that_did_nothing_in_a_run_is_not_moved(monkeypatch):
    """The cap's own settings without a cap, a side without its weight."""
    capped, weighted = _shipped(), _shipped()
    capped["extra"]["knobs"] = {"output.tail_cap": 10.0}
    weighted["extra"]["knobs"] = {"oracle.stage_sd": 0.5}
    _move(monkeypatch, **{"output.tail_mode": "shrink",
                          "oracle.stage_side": "below"})
    assert K.moved_defaults(_shipped()) == []
    assert K.moved_defaults(capped) == [("Upper-tail form", "clip", "shrink")]
    assert K.moved_defaults(weighted) == [("Stage-matched donors reached",
                                           "both", "below")]
    # and so for a replay's record, resumed with nothing asked
    def moved(knobs):
        return [(k.key, a, b) for k, a, b in
                K.replay_differences({"knobs": knobs}, knobs)]
    assert moved({}) == []
    assert ("oracle.stage_side", "both", "below") in moved(
        {"oracle.stage_sd": 0.5})
    # a replay without the weight, resumed with it, differs by the weight
    assert [k.key for k, _, _ in K.replay_differences(
        {}, {"oracle.stage_sd": 0.5})] == ["oracle.stage_sd"]


def test_a_record_that_cannot_be_read_is_left_to_the_re_run(monkeypatch):
    _move(monkeypatch, **{"groundhog.own_share": 0.3})
    d = _shipped()
    d["extra"]["local_pools"] = "yes"
    assert K.moved_defaults(d) == []


# --- the local pools' form ---------------------------------------------------

def test_every_form_that_shipped_stays_a_shipped_one(monkeypatch):
    """Moving one of the constants in flubnf/analogue.py fails here until the
    form it leaves is in EARLIER_SHIPPED_LOCAL_POOLS."""
    forms = [{"own_share": 0.5, "anchor_weight": "kernel", "kernel_sd": 1.0,
              "ess_floor": 30.0}, {"own_share": 0.5}]
    says = [", own-state donors 0.50, size-matched donors",
            ", own-state donors 0.50"]

    def read():
        out = []
        for f in forms:
            d = _shipped()
            d["extra"]["local_pools"] = f
            out.append((R.is_research(d), R.local_pools_label(d["extra"])))
        return out
    assert read() == [(False, w) for w in says]
    # as a later version would: a new form ships, the old one is listed
    new = {**forms[0], "own_share": 0.3, "kernel_sd": 2.0}
    monkeypatch.setattr(EA, "SHIPPED_LOCAL_POOLS", new)
    assert read()[1] == (False, says[1])
    monkeypatch.setattr(EA, "EARLIER_SHIPPED_LOCAL_POOLS", (
        (forms[0], "2027-01-31"), *EA.EARLIER_SHIPPED_LOCAL_POOLS))
    forms.append(new)
    assert read() == [*((False, w) for w in says),
                      (False, ", own-state donors 0.30, size-matched donors")]


# --- a run about to start ----------------------------------------------------

def test_the_live_card_says_what_the_row_will(tmp_path, monkeypatch):
    """The card is made before the run's row: under today's defaults, in the
    row's words."""
    _move(monkeypatch, **MOVED)
    for d in (copy.deepcopy(STORED), _shipped()):
        spec = R.RunSpec(**copy.deepcopy(d))
        card = R.starting_settings(spec)
        assert spec == R.RunSpec(**d)              # the spec is left alone
        assert card == R.spec_settings(_opened(tmp_path, spec))
        assert dict(card)["Oracle step"] == "on, weight 0.25"
        assert dict(card)["optional hub rows"] == "Horizon -1 rows"


def test_a_run_whose_table_was_not_written_takes_todays_optional_rows(
        monkeypatch):
    _move(monkeypatch, **MOVED)
    d = _shipped()                                  # no table
    key = "output.horizon_minus1"
    assert K.optional_output(d, key) is False       # a run of its day
    assert K.optional_output(d, key, live=True) is True
    d["extra"]["knobs"] = {key: False}
    assert K.optional_output(d, key, live=True) is False


def test_the_run_being_made_reads_its_optional_rows_as_todays(
        console, monkeypatch):                                    # noqa: F811
    """The run itself asks for today's value, also where its table could
    not be written."""
    asked = []
    real = K.optional_output

    def optional_output(spec, key, *, live=False):
        asked.append((key, live))
        return real(spec, key, live=live)
    monkeypatch.setattr(K, "optional_output", optional_output)
    srv, _raw = console
    _run(srv)
    assert {k for k, live in asked if live} == set(K.OPTIONAL_KEYS)


def test_the_weight_is_read_from_the_table_when_nothing_else_has_it(tmp_path):
    d = _opened(tmp_path, R.RunSpec(**_shipped()))
    assert R.oracle_ran({}, "", d) == "on, weight 0.5"
    assert R.oracle_ran({}, "", _shipped()) == "on, weight not recorded"


# --- experiments -------------------------------------------------------------

@pytest.mark.parametrize("model, on", [("sihrs", True), ("beta2@3", False)])
def test_an_experiment_file_reads_the_same_after_the_form_changes(
        tmp_path, monkeypatch, model, on):
    base = {"model": model, "season": "2024-25"}
    f = tmp_path / "experiment.json"
    f.write_text(json.dumps(base))                # as files were written
    was = (X.read(f), X.experiment_id(base), X.fingerprint(base, "ab"))
    assert was[0]["oracle"] is on
    assert X.asked(base)["oracle"] is on
    monkeypatch.setattr(X, "ORACLE_ON_BY_DEFAULT",
                        () if on else (model,))
    assert (X.read(f), X.experiment_id(base),
            X.fingerprint(base, "ab")) == was
    # only a new start takes the form's default
    assert X.asked(base)["oracle"] is not on
    assert X.asked({**base, "oracle": on})["oracle"] is on
    # every file written now says it
    for said in (True, False):
        assert json.loads(X.settings_text({**base, "oracle": said})) == {
            **base, "oracle": said}

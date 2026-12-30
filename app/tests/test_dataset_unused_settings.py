"""Model settings a run on your own data does not use: its forms do not show
them, refuse a changed one in words, and a run or replay stored with one
says it was recorded and not applied (app/ui/datasets_ui._refused)."""
from __future__ import annotations

import inspect
import json

import pytest

from app.core import custom_retro as CX
from app.core import custom_run as CR
from app.core import datasets as D
from app.core import knobs as K
from app.core import missing as MS
from app.core import oracle as oracle_mod
from app.core.engines import analogue as AN
from app.core.engines import pf as PF
from app.core.runs import Ledger, RunSpec, spec_settings
from app.ui import datasets_ui as DU
from app.ui import forms

from test_datasets_ui import client, isolated, stored        # noqa: F401

CHANGED = {"output.tail_cap": "10", "output.tail_mode": "shrink",
           "output.tail_floor": "0.3",
           "output.tail_level": "last", "output.tail_hist": "0.99",
           "groundhog.own_share": "0.3", "groundhog.kernel_sd": "2",
           "groundhog.stage_sd": "0.5", "groundhog.stage_side": "below",
           "groundhog.trend_sd": "0.2"}
WEEK = "2024-01-06"


def _keys(kind, scope="forecast"):
    p = DU.dataset_panel(forms._knob_panel("forecast"),
                         kind=kind, where=scope)
    # a "later" row is not drawn and is refused changed on every form
    return [r["key"] for g in p["groups"] for r in g["rows"]
            if not r["later"]]


def test_the_refused_settings_are_the_ones_named():
    refused = set(DU._refused())
    assert refused == set(CHANGED) == {*CR.UNREAD, *CR.POOLED}
    # and one that acts only beside a refused one is refused with it
    assert {k for k, need in K.NEEDS.items() if need in refused} <= refused


@pytest.mark.parametrize("scope", ["forecast", "replay"])
@pytest.mark.parametrize("kind", ["count", "rate", ""])
def test_every_setting_a_dataset_form_shows_is_read_by_its_runs(kind, scope):
    shown = _keys(kind, scope)
    assert shown and not set(shown) & set(CHANGED)
    source = "".join(inspect.getsource(m) for m in (
        CR, CX, AN, PF, oracle_mod.narrow_filter))
    assert all("narrow_filter(samples" in inspect.getsource(m)
               for m in (CR, CX))
    # less the two lists of what is refused, which name the settings too
    lists = source[source.index("UNREAD = ("):source.index("KNOB_NOTES")]
    source = source.replace(lists, "")

    def read(key):
        nd = {key: (0.0, 1.0) if K.BY_KEY[key].kind == "range" else 1}
        return bool(K.spec_fields(nd)
                    or set(K.write_extra(nd, {})) - {K.RECORD_KEY}
                    or key in MS.KEYS or f'"{key}"' in source)
    assert [k for k in shown if not read(k)] == []
    assert not any(read(k) for k in CR.UNREAD)


def test_the_filters_own_narrowing_is_on_no_form(monkeypatch,
                                                 pf_engine_ready):
    """pf.narrow can only narrow, and scored worse at every value tried: no
    form offers it. A run given it still takes it (a record run again)."""
    ds = stored()
    page = client.get(f"/forecast?source={ds.id}").text
    assert "knob.pf.narrow" not in page and "knob.oracle" not in page
    page = client.get(f"/retro?tab=own&dataset={ds.id}").text
    assert "knob.pf.narrow" not in page and "knob.oracle" not in page
    for page in ("/forecast", "/retro"):
        assert "knob.pf.narrow" not in client.get(page).text
    ran = []
    monkeypatch.setattr(DU, "run_worker", lambda spec, *a, **k: ran.append(
        spec))
    client.post("/run/dataset", data={
        "dataset": ds.id, "forecast_date": WEEK, "locations": "all",
        "engine": "all", "knob.pf.narrow": "0.7"})
    assert ran and ran[0].extra["knobs"] == {"pf.narrow": 0.7}


@pytest.mark.parametrize("key", sorted(CHANGED))
def test_a_changed_one_is_refused_in_words(key, monkeypatch):
    ds = stored()
    monkeypatch.setattr(DU, "run_worker", lambda *a, **k: pytest.fail("ran"))
    monkeypatch.setattr(DU, "replay_worker",
                        lambda *a, **k: pytest.fail("ran"))
    label = K.BY_KEY[key].label
    form = {"dataset": ds.id, "forecast_date": WEEK, "locations": "all",
            "engine": "analogue", f"knob.{key}": CHANGED[key]}
    page = client.post("/run/dataset", data=form).text
    assert f"{label}: applies to FluSight runs only" in page
    assert key not in page
    assert not Ledger().rows(5) and ds.id not in DU._LAST
    # a stored record sent again, as well as the form's own field
    page = client.post("/run/dataset", data={
        **{k: v for k, v in form.items() if not k.startswith("knob.")},
        "knobs": json.dumps({key: CHANGED[key]})}).text
    assert f"{label}: applies to FluSight runs only" in page
    page = client.post("/retro/dataset/run", data={
        "dataset": ds.id, "first": WEEK, "last": "2024-01-20",
        "engine": "analogue", f"knob.{key}": CHANGED[key]}).text
    assert f"{label}: applies to FluSight runs only" in page
    assert CX.list_replays(D.get(ds.id)) == []


def test_one_at_its_default_is_dropped():
    """A page opened before these left the form posts all of them."""
    ds = stored()
    client.post("/run/dataset", data={
        "dataset": ds.id, "forecast_date": WEEK, "locations": "all",
        "engine": "analogue", "knob.groundhog.bandwidth": "3",
        **{f"knob.{k}": str(K.BY_KEY[k].default) for k in CHANGED}})
    (row,) = Ledger().rows(5)
    assert K.record_of(row["spec"]) == {"groundhog.bandwidth": 3}


def test_a_stored_run_says_which_it_did_not_apply():
    spec = RunSpec(engine="analogue", forecast_date=WEEK, locations=["Kids"],
                   extra={"dataset": {"id": "x", "name": "Kids"},
                          K.RECORD_KEY: {"output.tail_cap": 10.0,
                                         "output.tail_mode": "shrink",
                                         "groundhog.stage_sd": 0.5,
                                         "groundhog.own_share": 0.3,
                                         "groundhog.kernel_sd": 2.0,
                                         "groundhog.bandwidth": 3}})
    said = dict(spec_settings(spec))["model settings"]
    assert "Upper-tail cap 10 (recorded, not applied)" in said
    assert "Upper-tail form shrink (recorded, not applied)" in said
    # these acted on the run
    assert "Stage-matched donor weight 0.5 (default 0)" in said
    assert "Groundhog donor window 3 (default 2)" in said
    # and FluSight's defaults for these two are not a dataset run's
    assert "Own-state donor weight 0.3 (none by default on your data)" in said
    assert "Size-matched donor kernel 2 (none by default on your data)" in said
    # a FluSight run applied its cap
    hub = RunSpec(engine="analogue", forecast_date=WEEK, locations=["US"],
                  extra={K.RECORD_KEY: {"output.tail_cap": 10.0,
                                        "groundhog.own_share": 0.3}})
    said = dict(spec_settings(hub))["model settings"]
    assert "not applied" not in said and "0.3 (default 0.5)" in said


def test_a_stored_replay_says_so_too():
    ds = stored()
    client.post("/retro/dataset/run", data={
        "dataset": ds.id, "first": WEEK, "last": "2024-01-13",
        "engine": "analogue"})
    ((stamp, meta),) = CX.list_replays(D.get(ds.id))
    p = CX.replay_dir(ds, stamp) / "run_meta.json"
    p.write_text(json.dumps({**meta, "knobs": {
        "output.tail_cap": 10.0, "groundhog.own_share": 0.3}}))
    page = client.get(f"/retro/dataset/{ds.id}/{stamp}").text
    assert "Upper-tail cap 10 (recorded, not applied)" in page
    assert "Own-state donor weight 0.3 (none by default on your data)" in page

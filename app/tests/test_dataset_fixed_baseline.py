"""Own-data scores share one denominator: the persistence baseline of a
(dataset, forecast week, group) is built from every week reported by then,
whatever the run trimmed (custom_run.BASELINE_RULE); a replay floors a
collapsed cell as a run does and keeps the engines' notes; a replay stored
before the rule keeps its numbers and says so."""
from __future__ import annotations

import html
import json
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from app.core import custom_retro as CX
from app.core import custom_run as CR
from app.core import datasets as D
from app.core import horizons as hz
from app.core.runs import RunSpec, default_season_start
from flubnf.baseline_forecast import persistence_quantile_forecast as walk

from test_custom_run import _fake_pf
from test_dataset_engines import grouped_bytes
from test_datasets_ui import client, isolated            # noqa: F401

WEEK = "2023-12-02"
WEEKS = ["2023-12-02", "2023-12-09", "2023-12-16"]


@pytest.fixture
def ds():
    return D.ingest(grouped_bytes(), "wave", kind="count")


def _run(ds, tmp_path, **kw):
    spec = RunSpec(engine="analogue", locations=list(ds.groups),
                   forecast_date=WEEK, season_start=default_season_start(WEEK),
                   extra={"dataset": ds.ref(), "oracle": "none"}, **kw)
    w = tmp_path / f"run{len(list(tmp_path.glob('run*')))}"
    CR.run(spec, ds, w)
    return (json.loads((w / "results.json").read_text()),
            pd.read_json(w / "scores_custom.json"))


def _replay(ds, weeks=WEEKS, **kw):
    out = CX.replay_dir(ds, CX.new_stamp(ds))
    meta = CX.run(ds, weeks, ds.groups, out_dir=out, **kw)
    return out, meta, CX.load(out)[2]


def _base(cells):
    keys = [k for k in ("asof", "location", "horizon") if k in cells]
    return cells.set_index(keys).base_wis.sort_index()


def test_no_trim_moves_the_baseline(ds, tmp_path):
    _, plain = _run(ds, tmp_path)
    for kw in ({"weeks_to_drop": 1}, {"weeks_to_drop": 3},
               {"drop_same_day": True}):
        res, cells = _run(ds, tmp_path, **kw)
        assert res["baseline_rule"] == CR.BASELINE_RULE
        same = _base(plain).index.intersection(_base(cells).index)
        assert len(same) > 6
        assert _base(cells)[same].tolist() == _base(plain)[same].tolist(), kw
        # the forecast itself did move
        assert cells.wis.sum() != plain.wis.sum()


def test_nor_in_a_replay(ds):
    _, meta, plain = _replay(ds)
    assert meta["baseline_rule"] == CR.BASELINE_RULE
    for kw in ({"weeks_to_drop": 2}, {"drop_same_day": True}):
        _, _, cells = _replay(ds, **kw)
        same = _base(plain).index.intersection(_base(cells).index)
        assert len(same) > 18
        assert _base(cells)[same].tolist() == _base(plain)[same].tolist(), kw


def test_with_every_week_reported_it_is_the_baseline_it_was(ds):
    s = ds.series("Adult", WEEK)
    fc = walk(np.asarray(s["values"], float), [1, 2, 3, 4])
    got = CR.baseline_quantiles(ds, "Adult", WEEK)
    for j, h in enumerate(hz.HORIZONS):
        assert list(got[h].values()) == [float(x) for x in fc.quantiles[:, j]]


def test_a_week_not_yet_reported_is_a_step_more():
    """Each snapshot ends a week or two before its as_of."""
    asofs = [date(2025, 11, 1) + timedelta(weeks=i) for i in range(8)]
    rows = ["as_of,target_end_date,location,observation"]
    for i, a in enumerate(asofs):
        for j in range(60):
            d = date(2025, 10, 25) + timedelta(weeks=i - j)
            late = 7 if i % 2 else 0
            rows.append(f"{a},{d - timedelta(days=late)},A,{30 + (j * 7) % 11}")
    ds = D.ingest(("\n".join(rows) + "\n").encode(), "late", kind="count")
    for a, late in ((asofs[4], 1), (asofs[5], 2)):
        s = ds.series("A", str(a))
        assert (a - date.fromisoformat(s["dates"][-1])).days == 7 * late
        fc = walk(np.asarray(s["values"], float),
                  [1 + late, 2 + late, 3 + late, 4 + late])
        got = CR.baseline_quantiles(ds, "A", str(a))
        for j, h in enumerate(hz.HORIZONS):
            assert list(got[h].values()) == [float(x)
                                             for x in fc.quantiles[:, j]]


def test_a_replay_floors_a_collapsed_cell_as_a_run_does(monkeypatch,
                                                        tmp_path, ds):
    import app.core.engines.pf as PF
    _fake_pf(monkeypatch, ds.groups)
    nothing = {n: {h: [0.0] * 200 for h in (hz.ORIGIN, *hz.HORIZONS)}
               for n in ds.groups}
    monkeypatch.setattr(PF, "collect", lambda w: nothing)
    spec = RunSpec(engine="all", locations=list(ds.groups),
                   forecast_date=WEEK, season_start=default_season_start(WEEK),
                   extra={"dataset": ds.ref(), "oracle": "none"})
    CR.run(spec, ds, tmp_path / "r", pf_state="ready")
    res = json.loads((tmp_path / "r" / "results.json").read_text())
    out, _, _ = _replay(ds, [WEEK], engine="all", pf_state="ready")
    fc = CX.load(out)[1][WEEK]["pf"]
    for n in ds.groups:
        recent = [v for _, v in CR.observed(ds, WEEK, [n])[n]]
        assert np.mean(recent[-4:]) > 1
        # the recent level, not 0, and the run's own values
        assert fc[n]["0"]["0.5"] > 0
        same = hz.to_stored({h: {q: fc[n][h][q] for q in CR.FIVE}
                             for h in hz.HORIZONS})
        assert same == res["models"]["pf"][n]


def test_the_engines_notes_are_kept_for_their_week(ds, monkeypatch):
    import app.core.engines.pf as PF
    _fake_pf(monkeypatch, ds.groups)
    monkeypatch.setattr(PF, "read_anchor_notes", lambda w: (
        {"Adult": "anchored on 2023-12-02: 1 newer week(s) unreported",
         "Overall": "abstained: newest reported week 2023-11-04"}
        if w.name == WEEKS[1] else {}))
    out, meta, _ = _replay(ds, engine="all", pf_state="ready")
    assert list(meta["pf_anchor_notes"]) == [WEEKS[1]]
    assert set(meta["pf_anchor_notes"][WEEKS[1]]) == {"Adult", "Overall"}
    page = client.get(f"/retro/dataset/{ds.id}/{out.name}").text
    assert "1 group-week anchored earlier, 1 group-week abstained" in page
    out, meta, _ = _replay(ds)
    assert "pf_anchor_notes" not in meta
    assert "newest week unreported" not in client.get(
        f"/retro/dataset/{ds.id}/{out.name}").text


def test_the_groundhog_s_notes_too():
    rows = ["target_end_date,location,observation"]
    end = date(2025, 11, 29)
    for i in range(200):
        d = end - timedelta(weeks=i)
        rows.append(f"{d},A,{'' if i == 0 else 30 + (i * 7) % 11}")
        rows.append(f"{d},B,{40 + (i * 5) % 9}")
    ds = D.ingest(("\n".join(rows) + "\n").encode(), "gap", kind="count")
    out, meta, _ = _replay(ds, [str(end)])
    notes = meta["analogue_anchor_notes"][str(end)]
    assert set(notes) == {"A"} and "2025-11-22" in notes["A"]
    page = client.get(f"/retro/dataset/{ds.id}/{out.name}").text
    assert "1 group-week anchored earlier" in page


def _said(ds, out) -> str:
    return html.unescape(
        client.get(f"/retro/dataset/{ds.id}/{out.name}").text)


def test_a_replay_from_before_the_rule_says_so(ds):
    out, meta, _ = _replay(ds)
    assert f"in-house persistence baseline ({CR.BASELINE_RULE})" in _said(
        ds, out)
    listed = client.get(f"/retro?dataset={ds.id}").text
    assert "earlier baseline" not in listed.lower()
    # one stored before, with weeks dropped: its record names no rule
    old, was, _ = _replay(ds, weeks_to_drop=1)
    was.pop("baseline_rule")
    CX.write_meta(old, was)
    assert ("an earlier rule left the 1 dropped week out of the baseline "
            "too, so this relWIS does not compare with a newer one") in _said(
                ds, old)
    listed = client.get(f"/retro?dataset={ds.id}").text
    assert listed.count("earlier baseline") == 1
    assert "Earlier baseline: scored before" in listed
    # none dropped: the same but for unreported weeks; and a filter's floor
    CX.write_meta(old, {**was, "weeks_to_drop": 0, "pf": "plain"})
    page = _said(ds, old)
    assert "differs only where a group's newest week was not" in page
    assert "forecasts near zero also lacked the floor" in page
    # (its stored name for the filter is an older one: the page's is today's)
    assert "SIHRS (Liu-West filter)" in page and "plain" not in page
    # a record with a summary and no baseline at all is no blank row
    CX.write_meta(old, {k: v for k, v in was.items() if k != "baseline"})
    assert "in-house persistence baseline (an earlier rule" in _said(ds, old)
    # alone, it is compared with nothing
    CX.write_meta(out, {k: v for k, v in meta.items()
                        if k != "baseline_rule"})
    CX.write_meta(old, was)
    assert "earlier baseline" not in client.get(
        f"/retro?dataset={ds.id}").text.lower()


def test_so_does_a_forecast_run(ds, tmp_path):
    from app.core.runs import dataset_results_html
    from app.ui import datasets_ui as DU
    spec = RunSpec(engine="analogue", locations=list(ds.groups),
                   forecast_date=WEEK, season_start=default_season_start(WEEK),
                   weeks_to_drop=1,
                   extra={"dataset": ds.ref(), "oracle": "none"})
    o, _ = CR.run(spec, ds, tmp_path / "r")
    d = spec.to_json()
    d = json.loads(d) if isinstance(d, str) else d
    assert "earlier rule" not in dataset_results_html(o, d)
    assert "earlier rule" not in DU.outcome_chips(o)
    old = {k: v for k, v in o.items() if k != "baseline_rule"}
    assert "An earlier rule left the 1 dropped week out" in \
        dataset_results_html(old, d)
    assert "baseline under an earlier rule (" in DU.outcome_chips(old)
    # one with no score has no baseline to speak of
    old.pop("custom_scores")
    assert "earlier rule" not in dataset_results_html(old, d)

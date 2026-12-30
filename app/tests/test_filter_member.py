"""The Liu-West filter alone, scored beside the Oracle SIHRS.

The Oracle step blends each forecast path with a donor path; the filter's
own forecast before it is kept in each week's oracle.json
(quantiles.null). The Retrospective scores it as a third member
(retro_store.FILTER_MEMBER), so the step's effect shows, without a second
replay. Only weeks where the step ran carry it, and only weeks stored since
addendum A3 carry its US cell: the season page shows that US figure only
for a season whose every week has one."""
from __future__ import annotations

import json
import os
import re

import pandas as pd
import pytest
from markupsafe import escape

from app.core import retro
from app.core import retro_store as RS
from app.core import us_national as usn
from app.core.floor import floor_quantiles
from flubnf.quantiles import FLUSIGHT_QUANTILES as QL


def _null(center: float, half: float) -> dict:
    """oracle.json's null block for one location: 23 levels per horizon."""
    return {h: {"internal_h": int(h) + 1,
                "unrounded": [center + (L - 0.5) * 2 * half for L in QL]}
            for h in ("0", "1", "2", "3")}


def _write_oracle(wd, applied=True, null=None, k=None):
    prov = {"written_by": "test", "applied": applied}
    if applied:
        prov["quantiles"] = {"levels": list(QL), "null": null or {}}
    if k is not None:
        prov["narrowing"] = {"k": k, "applied": k != 1.0}
    (wd / RS.ORACLE_NAME).write_text(json.dumps(prov), encoding="utf-8")


@pytest.fixture()
def season(tmp_path, monkeypatch):
    """One stored week, two states, the Oracle step's record beside it."""
    from app.tests.test_us_national import _console_season
    root, name = _console_season(tmp_path, monkeypatch)
    monkeypatch.setattr("app.core.data.truth_mtime", lambda: 0.0)
    wd = next(root.glob("weeks/*"))
    _write_oracle(wd, null={"Ohio": _null(100.0, 30.0),
                            "Utah": _null(100.0, 30.0)})
    RS._FILTER_CACHE.clear()
    return root, name, wd


def test_the_filter_quantiles_are_oracle_json_null_with_the_floor(season):
    _root, _name, wd = season
    fq = RS.filter_quantiles(wd)
    assert set(fq) == {"Ohio", "Utah"}
    assert set(fq["Ohio"]) == {"0", "1", "2", "3"}
    want = floor_quantiles({"1": dict(zip(QL, _null(100.0, 30.0)["1"]["unrounded"]))})
    assert fq["Ohio"]["1"] == pytest.approx(want["1"])


def test_a_week_without_the_step_has_no_filter_member(season):
    root, _name, wd = season
    _write_oracle(wd, applied=False)                  # oracle = none
    RS._FILTER_CACHE.clear()
    assert RS.filter_quantiles(wd) is None
    (wd / RS.ORACLE_NAME).unlink()                    # a sealed record
    assert RS.filter_quantiles(wd) is None
    (wd / RS.QUANTILES_NAME).unlink(missing_ok=True)
    mq = RS.week_member_quantiles(root, wd.name)
    assert RS.FILTER_MEMBER not in mq and {"pf", "analogue"} <= set(mq)


def test_an_older_sidecar_gains_the_filter_once(season):
    root, _name, wd = season
    rec = RS.read_week_samples(root, wd.name)
    RS.write_week_quantiles(wd, RS.member_quantiles(rec))   # before this change
    st = (wd / RS.QUANTILES_NAME).stat()
    os.utime(wd / RS.QUANTILES_NAME, (st.st_atime + 5, st.st_mtime + 5))
    assert RS.FILTER_MEMBER not in RS.read_week_quantiles(wd)
    mq = RS.week_member_quantiles(root, wd.name)
    assert set(mq) == {"pf", RS.FILTER_MEMBER, "analogue"}
    assert RS.FILTER_MEMBER in RS.read_week_quantiles(wd)   # written back


def test_score_season_scores_the_filter_beside_the_members(season):
    root, name, _wd = season
    df = retro.score_season(root, name)
    assert set(df.model) == {"pf", RS.FILTER_MEMBER, "analogue"}
    f = df[df.model == RS.FILTER_MEMBER]
    assert set(f.location) == {"Ohio", "Utah"} and set(f.horizon) == {0, 1, 2, 3}
    # the same cells as the shipped member, so the two compare directly
    p = df[df.model == "pf"]
    key = ["location", "asof", "horizon"]
    assert set(map(tuple, f[key].values)) == set(map(tuple, p[key].values))


def test_scores_from_before_the_filter_are_rescored_once(season):
    root, name, _wd = season
    df = retro.score_season(root, name)
    old = df[df.model != RS.FILTER_MEMBER]
    old.to_json(root / "scores.json")
    assert retro.filter_scores_missing(root, old)
    assert not retro.scores_current(root)
    df.to_json(root / "scores.json")
    assert not retro.filter_scores_missing(root, df)
    assert retro.scores_current(root)


def test_a_root_without_the_step_is_not_asked_for_the_filter(season):
    root, name, wd = season
    (wd / RS.ORACLE_NAME).unlink()
    (wd / RS.QUANTILES_NAME).unlink(missing_ok=True)
    df = retro.score_season(root, name)
    assert RS.FILTER_MEMBER not in set(df.model)
    assert not retro.filter_scores_missing(root, df)


def test_the_season_page_shows_the_filter_as_its_own_model(season,
                                                          monkeypatch):
    from fastapi.testclient import TestClient

    from app.ui import retro_seasons as ui_retro_seasons
    from app.ui import server as srv
    root, name, _wd = season
    monkeypatch.setattr(ui_retro_seasons, "RETRO_ROOT", root.parent)
    monkeypatch.setattr(ui_retro_seasons, "RETRO_SEAL", root.parent / "noseal")
    html = TestClient(srv.app).get(f"/retro/{name}").text
    assert "preparing results" not in html
    assert "SIHRS (Liu-West filter)" in html         # its tile and column
    assert 'data-key="pf_filter"' in html            # a sortable table column
    scores = pd.read_json(root / "scores.json")
    assert RS.FILTER_MEMBER in set(scores.model)     # rescored in place


# ------------------------- a replay that narrowed the member beside it

BOTH = {"Ohio": _null(100.0, 30.0), "Utah": _null(100.0, 30.0)}


def _narrow_week(wd, k):
    _write_oracle(wd, null=BOTH, k=k)
    RS._FILTER_CACHE.clear()


def test_a_narrowed_week_scores_the_filter_both_ways(season):
    """The filter as it is keeps its scores to the last digit; narrowed as
    the week narrowed the member, it is scored on the same cells."""
    root, name, wd = season
    before = retro.score_season(root, name)
    _narrow_week(wd, 0.7)
    df = retro.score_season(root, name)
    pd.testing.assert_frame_equal(
        df[df.model != RS.NARROWED_MEMBER].reset_index(drop=True),
        before.reset_index(drop=True))
    f, n = (df[df.model == m] for m in (RS.FILTER_MEMBER, RS.NARROWED_MEMBER))
    key = ["location", "asof", "horizon"]
    assert len(n) == len(f) > 0
    assert set(map(tuple, n[key].values)) == set(map(tuple, f[key].values))
    assert (n.wis.values != f.wis.values).all()


def test_the_narrowed_filter_is_the_steps_own_narrowing_then_the_floor(season):
    from flubnf.oracle import narrow_quantiles
    _root, _name, wd = season
    _narrow_week(wd, 0.7)
    raw = BOTH["Ohio"]["2"]["unrounded"]
    want = floor_quantiles({"2": dict(zip(QL, narrow_quantiles(raw, 0.7)))})
    got = RS.narrowed_filter_quantiles(wd)["Ohio"]["2"]
    assert got == pytest.approx(want["2"])
    # by the week's own exponent
    _narrow_week(wd, 0.9)
    at9 = floor_quantiles({"2": dict(zip(QL, narrow_quantiles(raw, 0.9)))})
    assert RS.narrowed_filter_quantiles(wd)["Ohio"]["2"] == pytest.approx(
        at9["2"])
    # narrowed first, floored last: the floor's width is never narrowed
    small = [0.2 + 0.03 * i for i in range(23)]
    null = {"Ohio": {h: {"internal_h": int(h) + 1, "unrounded": small}
                     for h in ("0", "1", "2", "3")}}
    _write_oracle(wd, null=null, k=0.7)
    RS._FILTER_CACHE.clear()
    want = floor_quantiles({"2": dict(zip(QL, narrow_quantiles(small, 0.7)))})
    swapped = narrow_quantiles(list(floor_quantiles(
        {"2": dict(zip(QL, small))})["2"].values()), 0.7)
    small_got = RS.narrowed_filter_quantiles(wd)["Ohio"]["2"]
    assert small_got == pytest.approx(want["2"])
    assert list(small_got.values()) != pytest.approx(list(swapped))
    # a flat zero gets the floor's width, narrowed or not
    _write_oracle(wd, null={"Ohio": _null(0.0, 0.0)}, k=0.7)
    RS._FILTER_CACHE.clear()
    q = RS.narrowed_filter_quantiles(wd)["Ohio"]["2"]
    assert q[0.975] > q[0.025] == 0.0
    _narrow_week(wd, 0.7)
    assert got[0.5] == pytest.approx(raw[list(QL).index(0.5)])
    assert got[0.975] < RS.filter_quantiles(wd)["Ohio"]["2"][0.975]


@pytest.mark.parametrize("k", [None, 1.0])
def test_a_week_without_narrowing_has_one_filter(season, k):
    root, name, wd = season
    _narrow_week(wd, k)
    assert RS.narrowed_filter_quantiles(wd) is None
    df = retro.score_season(root, name)
    assert RS.NARROWED_MEMBER not in set(df.model)
    df.to_json(root / "scores.json")
    assert not retro.filter_scores_missing(root, df)
    assert retro.narrowed_filter_metrics(df) is None


@pytest.mark.parametrize("did", [
    {"k": "abc", "applied": True}, {"applied": True}, "0.7",
    {"k": float("inf"), "applied": True}, {"k": 2.0, "applied": True},
    {"k": 0, "applied": True}, {"k": 0.7, "applied": "false"}])
def test_a_narrowing_the_step_never_writes_is_passed_over(season, did):
    """The filter keeps its own figure whatever the record beside it says."""
    _root, _name, wd = season
    want = RS.filter_quantiles(wd)
    _write_oracle(wd, null=BOTH)
    prov = json.loads((wd / RS.ORACLE_NAME).read_text())
    (wd / RS.ORACLE_NAME).write_text(json.dumps({**prov, "narrowing": did}))
    RS._FILTER_CACHE.clear()
    assert RS.filter_quantiles(wd) == want
    assert RS.narrowed_filter_quantiles(wd) is None


def test_a_narrowed_season_scored_before_is_rescored_once(season):
    root, name, wd = season
    old = retro.score_season(root, name)
    _narrow_week(wd, 0.7)
    old.to_json(root / "scores.json")
    assert retro.filter_scores_missing(root, old)
    df = retro.score_season(root, name)
    df.to_json(root / "scores.json")
    assert not retro.filter_scores_missing(root, df)
    assert retro.scores_current(root)


def test_the_two_filter_figures_only_show_on_the_same_cells(season):
    root, name, wd = season
    _narrow_week(wd, 0.7)
    df = retro.score_season(root, name)
    m = retro.narrowed_filter_metrics(df)
    n = df[df.model == RS.NARROWED_MEMBER]
    assert m["rel"] == pytest.approx(n.wis.sum() / n.base_wis.sum())
    # a season narrowed in some of its weeks only: no second figure
    assert retro.narrowed_filter_metrics(df.drop(n.index[:1])) is None


def _page(monkeypatch, root, name, query=""):
    from fastapi.testclient import TestClient

    from app.ui import retro_seasons as ui_retro_seasons
    from app.ui import server as srv
    monkeypatch.setattr(ui_retro_seasons, "RETRO_ROOT", root.parent)
    monkeypatch.setattr(ui_retro_seasons, "RETRO_SEAL", root.parent / "noseal")
    return " ".join(TestClient(srv.app).get(f"/retro/{name}{query}")
                    .text.split())


def test_the_season_page_shows_the_figure_to_compare_with(season, monkeypatch):
    root, name, wd = season
    _narrow_week(wd, 0.7)
    html = _page(monkeypatch, root, name)
    rel = retro.narrowed_filter_metrics(
        pd.read_json(root / "scores.json", convert_dates=False))["rel"]
    m = re.search(r"<dt>with the same narrowing</dt>\s*<dd[^>]*>([0-9.]+)", html)
    assert m and m.group(1) == f"{rel:.3f}"
    assert html.count("with the same narrowing</dt>") == 1
    assert "compare it with the filter's figure" in html.replace("&#39;", "'")
    # its scores have no tile, column, line or player entry of their own
    assert RS.NARROWED_MEMBER not in html


def test_the_note_says_where_the_two_do_not_compare(season, monkeypatch):
    """Narrowed in some weeks only: no second figure, and the note says why.
    The pairwise view has no second figure either: it names the view that
    does."""
    root, name, wd = season
    _narrow_week(wd, 0.7)
    df = retro.score_season(root, name)
    df.to_json(root / "scores.json")
    from app.ui.routes import retro as R
    ctx = R.season_page_context(root, name, conv="ratio_of_sums")
    assert ctx["narrowed_filter"]["rel"] and "to compare" not in ctx[
        "filter_note"] and "narrowing\u201d." in ctx["filter_note"]
    assert R.season_page_context(root, name, conv="pairwise")[
        "narrowed_filter"] is None
    n = df[df.model == RS.NARROWED_MEMBER]
    df.drop(n.index[:1]).to_json(root / "scores.json")
    html = _page(monkeypatch, root, name)
    assert "with the same narrowing" not in html
    assert "do not compare like for like" in html
    assert "ratio of sums view" in retro.filter_note({}, "elsewhere")


def test_a_season_without_narrowing_shows_no_such_figure(season, monkeypatch):
    root, name, _wd = season
    html = _page(monkeypatch, root, name)
    assert "with the same narrowing" not in html
    assert "The Liu-West filter is scored from its stored quantiles" in html


@pytest.mark.parametrize("floor, said", [
    (retro.FLOOR_APPLIED, "had the floor on its forecasting sample."),
    (None, "was stored without it, in all of the weeks or some."),
    (retro.FLOOR_FROM_RESUME,
     "was stored without it, in all of the weeks or some.")])
def test_the_page_says_where_the_floor_acted(floor, said):
    s = {} if floor is None else {"output_floor": floor}
    note = retro.filter_note({"settings": s})
    assert note.endswith(said) and "with the output floor on them" in note
    assert "narrowed" not in note
    assert "narrowed the" in retro.filter_note({"settings": s}, "shown")
    assert retro.filter_note({}) and retro.filter_note(None)


# --------------------------------------- the US cell (addendum A3)

W_PRE, W_A3 = "2098-01-03", "2098-01-10"
#: the national cell's filter quantiles sit off its truth, so its relWIS
#: differs from the states' and a US row pooled in would move the figure
US_TRUTH, US_NULL = 200.0, 280.0


def _week_oracle(a3: bool) -> dict:
    """A stored week's oracle.json with the US cell as apply_week records
    it before addendum A3 (outside the member, not in quantiles.null) and
    since (stepped under the RNG key 0, its null quantiles kept)."""
    locs = {"Ohio": {"fips": "39", "rng_key": "39", "state": "both"},
            "Utah": {"fips": "49", "rng_key": "49", "state": "both"}}
    null = {"Ohio": _null(100.0, 30.0), "Utah": _null(100.0, 30.0)}
    if a3:
        locs["US"] = {"fips": "US", "rng_key": "0", "state": "both"}
        null["US"] = _null(US_NULL, 30.0)
    else:
        locs["US"] = {"fips": "US", "state": "outside", "reason":
                      "outside the registered member (no integer FIPS key)"}
    return {"written_by": "test", "applied": True,
            "cells": {"outside_member": [] if a3 else ["US"]},
            "locations": locs,
            "quantiles": {"levels": list(QL), "null": null}}


def _a3_season(tmp_path, monkeypatch, eras: dict):
    """A finished two-state season with a fitted US row, its weeks of the
    given eras ({asof: stored since addendum A3}), scored and warmed as the
    finalize job leaves it, so the real season route renders in one
    request."""
    from app.core import playback as _pb
    from app.core import scoring as _scoring
    from app.ui import retro_seasons as ui_retro_seasons

    season = "2098-99"
    n2f = {"Ohio": "39", "Utah": "49", "US": "US"}
    truth = {(f, pd.Timestamp(W_PRE) + pd.Timedelta(days=7 * k)):
             (US_TRUTH if f == "US" else 100.0)
             for f in n2f.values() for k in range(-8, 10)}

    def _bases(a, fips_set, _t):
        return {(f, a, h): 2.0 for f in fips_set for h in range(4)}

    for mod in (_pb, _scoring):
        monkeypatch.setattr(mod, "load_truth", lambda: (truth, dict(n2f)))
        monkeypatch.setattr(mod, "_baseline_cells", _bases)
    monkeypatch.setattr(_pb, "HUB", tmp_path / "hub")         # no officials
    monkeypatch.setattr("app.core.data.truth_mtime", lambda: 0.0)
    root = tmp_path / season
    for asof, a3 in eras.items():
        wd = root / "weeks" / asof
        wd.mkdir(parents=True)
        at = {loc: (US_TRUTH if loc == "US" else 100.0) for loc in n2f}
        pf = {loc: {str(h): [at[loc] - 1, at[loc], at[loc] + 1]
                    for h in range(5)} for loc in n2f}
        an = {loc: {str(h): {str(L): at[loc] + (L - 0.5) * 10 for L in QL}
                    for h in range(1, 5)} for loc in n2f}
        (wd / "samples.json").write_text(
            json.dumps({"asof": asof, "pf": pf, "analogue": an}))
        (wd / RS.ORACLE_NAME).write_text(json.dumps(_week_oracle(a3)))
    retro.write_meta(root, {"status": "done", "weeks_completed": len(eras),
                            "total_weeks": len(eras),
                            "settings": {"oracle": "applied"}})
    RS._FILTER_CACHE.clear()
    retro.finalize_season(root, season)
    monkeypatch.setattr(ui_retro_seasons, "RETRO_ROOT", tmp_path)
    monkeypatch.setattr(ui_retro_seasons, "RETRO_SEAL", tmp_path / "noseal")
    return root, season


def _season_page(season):
    """The real season route's page up to the player's host script, flat;
    its US tiles by member and the US table row."""
    from fastapi.testclient import TestClient

    from app.ui import server as srv
    html = TestClient(srv.app).get(f"/retro/{season}").text
    assert "preparing results" not in html and "Season player" in html
    page = " ".join(html.split("// live host for the shared player", 1)[0]
                    .split())
    # the US tiles sit in their own group (its heading and "fitted" tag),
    # each named by its member; keyed here as before, "US (fitted): <name>"
    us = page.split('<h3 id="rs-g-us">US national</h3>', 1)
    assert len(us) == 1 or '<span class="uk-tag">fitted</span>' in us[1][:200]
    group = us[1].split("</section>", 1)[0] if len(us) == 2 else ""
    tiles = {"US (fitted): " + name: body for name, body in
             re.findall(r"<h2>([^<]+)</h2>(.*?)</div></div>", group)}
    row = page.split('<tr class="usagg"', 1)[1].split("</tr>", 1)[0]
    return page, tiles, row


def _page_i(page):
    """The page's one "i" beside the title: its panel's lines."""
    return page.split('id="tt-rs-page">', 1)[1].split("</div>", 1)[0]


def _us_rel(df, model) -> float:
    us = df[(df.model == model) & df.location.map(usn.is_us)]
    return float(us.wis.sum() / us.base_wis.sum())


def test_an_a3_week_carries_the_filters_us_cell(tmp_path, monkeypatch):
    root, _s = _a3_season(tmp_path, monkeypatch, {W_PRE: False, W_A3: True})
    assert "US" not in RS.filter_quantiles(root / "weeks" / W_PRE)
    assert set(RS.filter_quantiles(root / "weeks" / W_A3)) == {"Ohio", "Utah", "US"}
    df = pd.read_json(root / "scores.json")
    f_us = df[(df.model == RS.FILTER_MEMBER) & df.location.map(usn.is_us)]
    assert set(f_us["asof"].astype(str).str[:10]) == {W_A3}
    # pooled figures never take it in, for the filter as for every member
    assert not usn.pooled_frame(df).location.map(usn.is_us).any()


def test_a_stepped_season_shows_the_filters_us_figure(tmp_path, monkeypatch):
    root, season = _a3_season(tmp_path, monkeypatch,
                              {W_PRE: True, W_A3: True})
    df = pd.read_json(root / "scores.json")
    want = _us_rel(df, RS.FILTER_MEMBER)
    assert want != pytest.approx(_us_rel(df, "pf"))   # its own figure
    page, tiles, row = _season_page(season)
    assert "US (fitted): SIHRS (Liu-West filter)" in tiles
    assert f"{want:.3f}" in tiles["US (fitted): SIHRS (Liu-West filter)"]
    assert f'data-pf_filter="{want:.6f}"' in row
    # the Oracle SIHRS US tile adds nothing under its title: the step
    # covers US (the group's "fitted" tag says the rest)
    assert "rt-tilenote" not in tiles["US (fitted): Oracle SIHRS"]
    assert usn.PF_US_SHORT not in page and usn.PF_US_SHORT_MIXED not in page
    assert str(escape(usn.PF_FILTER_US_WITHHELD)) not in page
    # the page's "i" says the US figure under that name carries the step
    assert usn.PF_US_NOTES[usn.STEPPED] in _page_i(page)
    assert usn.NOTES[usn.FITTED] in _page_i(page)
    # the pooled Liu-West tile is the two states' figure, US left out
    states = usn.pooled_frame(df[df.model == RS.FILTER_MEMBER])
    pooled = float(states.wis.sum() / states.base_wis.sum())
    f = df[df.model == RS.FILTER_MEMBER]
    leaked = float(f.wis.sum() / f.base_wis.sum())
    assert f"{pooled:.3f}" != f"{leaked:.3f}"
    tile = page.split("<h2>SIHRS (Liu-West filter)</h2>", 1)[1].split("</div></div>", 1)[0]
    assert f"{pooled:.3f}" in tile and f"{leaked:.3f}" not in tile


def test_a_filter_era_season_has_no_filter_us_figure(tmp_path, monkeypatch):
    root, season = _a3_season(tmp_path, monkeypatch,
                              {W_PRE: False, W_A3: False})
    df = pd.read_json(root / "scores.json")
    assert not (df[df.model == RS.FILTER_MEMBER].location
                .map(usn.is_us).any())
    page, tiles, row = _season_page(season)
    assert "US (fitted): SIHRS (Liu-West filter)" not in tiles
    assert 'data-pf_filter=""' in row
    # why it is n/a, and what the US figure under the Oracle SIHRS name is:
    # the page's "i", and a line under the tile's title
    assert str(escape(usn.PF_FILTER_US_WITHHELD)) in _page_i(page)
    assert (f'<p class="rt-tilenote">{usn.PF_US_SHORT}</p>'
            in tiles["US (fitted): Oracle SIHRS"])
    assert usn.PF_US_NOTES[usn.FILTER] in _page_i(page)


def test_a_mixed_season_withholds_the_filters_us_figure(tmp_path,
                                                        monkeypatch):
    root, season = _a3_season(tmp_path, monkeypatch,
                              {W_PRE: False, W_A3: True})
    df = pd.read_json(root / "scores.json")
    there = _us_rel(df, RS.FILTER_MEMBER)            # the A3 week alone
    page, tiles, row = _season_page(season)
    assert "US (fitted): SIHRS (Liu-West filter)" not in tiles
    assert 'data-pf_filter=""' in row and f"{there:.3f}" not in row
    assert str(escape(usn.PF_FILTER_US_WITHHELD)) in _page_i(page)
    assert (f'<p class="rt-tilenote">{usn.PF_US_SHORT_MIXED}</p>'
            in tiles["US (fitted): Oracle SIHRS"])
    assert (f"The filter alone: 1 week, {W_PRE}; the Oracle step: 1 week, "
            f"{W_A3}.") in _page_i(page)
    # the player hears it per week, from the same oracle.json
    from fastapi.testclient import TestClient

    from app.ui import server as srv
    c = TestClient(srv.app)
    pre = c.get(f"/api/retro/{season}/playback/{W_PRE}").json()
    a3 = c.get(f"/api/retro/{season}/playback/{W_A3}").json()
    assert (pre["us_step"], a3["us_step"]) == (usn.FILTER, usn.STEPPED)
    assert "US" not in pre["models"][RS.FILTER_MEMBER]
    assert "US" in a3["models"][RS.FILTER_MEMBER]


def test_the_season_report_says_what_the_page_says(tmp_path, monkeypatch):
    """The exported season report renders the same template: the same US
    tiles and row, and the player's payloads carry each week's era."""
    from app.core import report_season
    root, season = _a3_season(tmp_path, monkeypatch,
                              {W_PRE: False, W_A3: True})
    page, tiles, row = _season_page(season)
    rep = report_season.build_season_report(root, season).read_text(
        encoding="utf-8")
    flat = " ".join(rep.split())
    assert f'<p class="rt-tilenote">{usn.PF_US_SHORT_MIXED}</p>' in flat
    # the page's "i" less its glossary link, which the file cannot follow
    facts = re.sub(r' <span class="uk-gloss uk-tt-line">.*?</span>', "",
                   _page_i(page))
    assert facts != _page_i(page) and facts in flat
    assert row in flat
    for t in tiles.values():
        assert t in flat
    assert '"us_step":"filter"' in rep and '"us_step":"stepped"' in rep

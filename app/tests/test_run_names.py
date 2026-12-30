"""Every page and file names the filter's member as its run ran it: the
Oracle SIHRS where the run applied the Oracle step, the filter alone where
it did not (oracle = none, a step that failed, a run from before the step).

One test per surface, each on a run without the step and on one with it."""
from __future__ import annotations

import html as _html
import json
import re

import pytest

import app.core.runs as runs_mod
from app.core import report_grid, report_v2, retro, scoring, site_build
from app.core.site_build import PF_LABEL_FILTER, PF_LABEL_ORACLE
from app.ui import retro_seasons
from app.ui import shared as ui_shared
from app.ui.routes import home as ui_home

import test_filter_member as FM                               # noqa: E402
import test_outlook_toggle as OT                              # noqa: E402
from test_filter_member import season                         # noqa: E402,F401

RID = "20980103T000000-abcdef"
#: a run id from before runs recorded what they asked of the step
OLD_RID = "20260901T000000-abcdef"
CASES = [("standard", PF_LABEL_ORACLE, PF_LABEL_FILTER),
         ("none", PF_LABEL_FILTER, PF_LABEL_ORACLE),
         (runs_mod.ORACLE_FAILED, PF_LABEL_FILTER, PF_LABEL_ORACLE)]


@pytest.fixture()
def run(tmp_path, monkeypatch):
    """A function that stores a two-model run with the given record of the
    Oracle step, as the pipeline writes one, and returns its workroot."""
    monkeypatch.setattr(runs_mod, "APP_STATE", tmp_path)

    def make(oracle, rid=RID):
        w = tmp_path / "workroots" / rid
        OT._synth_run_all_models(w, oracle)
        ui_shared._invalidate_scans()
        return w
    yield make
    ui_shared._invalidate_scans()


def _words(page: str) -> str:
    """A page's text, its scripts and styles left out."""
    page = re.sub(r"<(script|style)\b.*?</\1>", " ", page, flags=re.S)
    return " ".join(_html.unescape(re.sub(r"<[^>]+>", " ", page)).split())


def _const(page: str, name: str):
    return json.loads(re.search(rf"\b{name}\s*=\s*(\{{.*?\}});", page,
                                re.S).group(1))


def test_a_run_on_your_own_data_is_the_filters(run):
    """It has no Oracle step to apply: its page never names the member that
    does, whatever its record says of the step."""
    from app.core.custom_run import MEMBER_LABELS
    from app.core.runs import Ledger, RunSpec
    from fastapi.testclient import TestClient
    from app.ui import server as srv
    assert MEMBER_LABELS["pf"] == PF_LABEL_FILTER
    ds = {"id": "kids-0123456789ab", "name": "Kids"}
    for said in ({}, {"oracle": "standard"}, {"oracle_wanted": True}):
        assert runs_mod.pf_member_name({"dataset": ds["id"], **said}) == \
            PF_LABEL_FILTER
    led = Ledger()
    rid = led.open_run(RunSpec(engine="all", forecast_date="2098-01-03",
                               locations=["A"], extra={"dataset": ds}),
                       runs_mod.APP_STATE / "workroots", {})
    w = runs_mod.APP_STATE / "workroots" / rid
    w.mkdir(parents=True)
    led.set_workroot(rid, w)
    led.close_run(rid, "error", {"error": "x", "dataset": ds["id"],
                                 "pf_failures": {"A_r0": "FAIL"}})
    words = _words(TestClient(srv.app).get(f"/runs/{rid}").text)
    assert f"{PF_LABEL_FILTER} fit that failed" in words
    assert "Oracle SIHRS" not in words


def test_a_results_file_names_its_member():
    named = runs_mod.results_pf_name
    pf = {"models": {"pf": {"Ohio": {}}}}
    for oracle, own, _other in CASES:
        assert named({**pf, "oracle": oracle}) == own
    # from before the step: its filter ran and nothing says what it asked
    assert named({**pf, "oracle": None}, OLD_RID) == PF_LABEL_FILTER
    # no filter in it: the member it was to run
    assert named({"models": {"analogue": {"Ohio": {}}}}) == PF_LABEL_ORACLE
    assert named(None) == named({}) == PF_LABEL_ORACLE


@pytest.mark.parametrize("oracle, own, other", CASES)
def test_the_weekly_report_names_it(run, oracle, own, other):
    w = run(oracle)
    said = _words((w / "report.html").read_text(encoding="utf-8"))
    assert own in said and other not in said
    page = (w / "report.html").read_text(encoding="utf-8")
    assert f'data-mapmodel-label>{own} categorical forecast' in page
    # and in what the page draws: a location's fan names its line
    drawn = " ".join(re.findall(r"<script\b.*?</script>", page, re.S))
    assert f'"name":"{own}' in drawn.replace('": "', '":"')
    assert f'"name":"{other}' not in drawn.replace('": "', '":"')


def test_a_report_drawn_again_reads_the_runs_own_record(run):
    """A bundle from before it kept the step's record (null here) is named
    by the results.json beside it."""
    w = run("none")
    f = w / report_v2.BUNDLE_NAME
    b = json.loads(f.read_text(encoding="utf-8"))
    assert b["oracle"] == "none"
    for gone in (True, False):
        if gone:
            b.pop("oracle")
        else:
            b["oracle"] = None
        assert report_v2.run_names(b, w)["pf"] == PF_LABEL_FILTER
        out = report_v2.render_bundle(b, w / "again.html")
        said = _words(out.read_text(encoding="utf-8"))
        assert PF_LABEL_FILTER in said and PF_LABEL_ORACLE not in said
    # nothing to read: the usual names
    assert report_v2.run_names({}, w / "nowhere") == report_v2.MODEL_SHORT


def test_the_state_grid_takes_the_runs_names():
    grid = {"panels": [{"key": "OH"}], "locations": 1}
    assert report_grid.named(grid, dict(report_v2.MODEL_SHORT)) is grid
    assert report_grid.named(None, {"pf": PF_LABEL_FILTER}) is None
    own = report_grid.named(grid, {"pf": PF_LABEL_FILTER})
    assert "names" not in grid and "names" not in grid["panels"][0]
    for at in (own, own["panels"][0]):
        assert report_grid.short(at, "pf") == PF_LABEL_FILTER
        assert report_grid.short(at, "analogue") == "Groundhog"
    assert report_grid.short(None, "pf") == PF_LABEL_ORACLE


def test_the_score_line_takes_the_runs_name():
    import pandas as pd
    say = scoring.summary_table_html
    assert PF_LABEL_FILTER in say(pd.DataFrame(), model="pf",
                                  name=PF_LABEL_FILTER)
    assert PF_LABEL_ORACLE in say(pd.DataFrame(), model="pf")


@pytest.mark.parametrize("bundle", [True, False],
                         ids=["with its report", "results.json alone"])
@pytest.mark.parametrize("oracle, own, other", CASES)
def test_homes_map_names_it(run, bundle, oracle, own, other):
    w = run(oracle)
    if not bundle:
        (w / report_v2.BUNDLE_NAME).unlink()
        ui_shared._invalidate_scans()
    rid, res = ui_shared._latest_results()
    _cards, meta = ui_home._outlook_cards(res, rid)
    assert meta["label"] == f"{own} categorical forecast"
    page = OT.client.get("/").text
    assert f'data-mapmodel-label>{own} categorical forecast' in page
    assert f"{other} categorical forecast" not in page
    button = re.search(r'<button[^>]*data-mmodel="pf"[^>]*>(.*?)</button>',
                       page, re.S).group(1)
    assert _words(button) == own


@pytest.mark.parametrize("oracle, own, other", CASES)
def test_the_fans_carry_its_name(run, oracle, own, other):
    run(oracle)
    for path in ("/forecast", "/model/pf"):
        assert _const(OT.client.get(path).text, "MNAMES")["pf"] == own, path


@pytest.mark.parametrize("oracle, own, other", CASES)
def test_the_models_page_says_when_its_run_had_no_step(run, oracle, own,
                                                       other):
    """The page describes the Oracle SIHRS; the forecasts it draws may be a
    run's without the step."""
    run(oracle)
    page = OT.client.get("/model/pf").text
    said = re.search(r'id="md-ranas">([^<]*)</span>([^<]*)<', page)
    assert (said and (said.group(1), said.group(2).strip())) == (
        None if own == PF_LABEL_ORACLE else
        (PF_LABEL_FILTER, "(this run did not apply the Oracle step)"))
    assert 'id="md-ranas"' not in OT.client.get("/model/analogue").text


@pytest.mark.parametrize("oracle, own, other", CASES)
def test_the_run_pages_medians_name_it(run, oracle, own, other):
    from pathlib import Path
    led = runs_mod.Ledger()
    rid = led.open_run(runs_mod.RunSpec(
        engine="all", forecast_date="2098-01-03", locations=["Ohio"]),
        Path("pending"), {})
    w = run(oracle, rid)
    led.set_workroot(rid, w)
    led.close_run(rid, "ok", {"oracle": oracle, "pf_cells": 2})
    ui_shared._invalidate_scans()
    page = OT.client.get(f"/runs/{rid}").text
    table = page.split('id="run-medians"', 1)[1].split("</section>", 1)[0]
    assert own in table and other not in table


@pytest.mark.parametrize("said, stored, own", [
    ("applied", True, PF_LABEL_ORACLE), ("none", True, PF_LABEL_FILTER),
    (None, True, PF_LABEL_FILTER), (None, False, PF_LABEL_ORACLE)])
def test_a_replays_settings_name_what_its_weeks_hold(tmp_path, said, stored,
                                                     own):
    """The preset is named for the member; a replay that ran the filter
    alone says so (one that has stored nothing yet keeps the preset's)."""
    root = tmp_path / "2024-25"
    if stored:
        wd = root / "weeks" / "2024-11-16"
        wd.mkdir(parents=True)
        (wd / "samples.json").write_text(json.dumps({"pf": {}}))
    from app.core.retro_settings import ENGINES
    settings = {"season": "2024-25", "engine": ENGINES[0]}
    if said:
        settings["oracle"] = said
    retro.write_meta(root, {"season": "2024-25", "settings": settings})
    got = dict(retro_seasons._tree_settings(root, retro.read_meta(root)))
    assert got["engine"] == f"{own} and the Groundhog"
    # the other presets keep their words
    settings["engine"] = ENGINES[1]
    retro.write_meta(root, {"season": "2024-25", "settings": settings})
    got = dict(retro_seasons._tree_settings(root, retro.read_meta(root)))
    assert got["engine"] == dict(retro.settings_summary(
        retro.read_meta(root)))["engine"]


def test_the_site_names_each_season_where_they_differ():
    from app.core import site_page
    row = {"weekly": [{"cum": {"pf": 0.8}}], "models": {
        "pf": {"rel": 0.8, "cells": 9}, "analogue": {"rel": 0.7, "cells": 9}}}
    seasons = [dict(row, season="2023-24", pf_label=PF_LABEL_FILTER),
               dict(row, season="2024-25", pf_label=PF_LABEL_ORACLE),
               dict(row, season="2025-26", weekly=[],
                    models={"analogue": row["models"]["analogue"]})]
    both = {"seasons": seasons, "pooled": {}, "model_order": ["pf"],
            "pf_label": site_build.PF_LABEL_MIXED}
    table, charts = site_page._season_table(both), site_page._cum_charts(both)
    assert f'<th class="n">{site_build.PF_LABEL_MIXED}</th>' in table
    for s in seasons[:2]:
        assert f"<td>{s['season']} ({s['pf_label']})</td>" in table
        assert f"<h3>{s['season']} ({s['pf_label']})</h3>" in charts
    assert "<td>2025-26</td>" in table
    # one name for all: said by the column, not the rows
    one = dict(both, seasons=seasons[1:], pf_label=PF_LABEL_ORACLE)
    assert f'<th class="n">{PF_LABEL_ORACLE}</th>' in \
        site_page._season_table(one)
    assert "<td>2024-25</td>" in site_page._season_table(one)
    assert PF_LABEL_FILTER.lower() not in site_page._season_table(one).lower()


@pytest.mark.parametrize("applied", [True, False])
def test_the_season_page_reads_what_its_weeks_store(season, applied):  # noqa: F811
    """The player's note on the US figure goes with the step: the page
    hands it the season tree's own answer."""
    from app.ui.routes import retro as ui_retro
    root, name, wd = season
    FM._write_oracle(wd, applied=applied)
    retro.score_season(root, name).to_json(root / "scores.json")
    ctx = ui_retro.season_page_context(root, name, conv="ratio_of_sums")
    assert ctx["us"]["pf_oracle"] is applied


def _site_payload(monkeypatch, tmp_path, oracle: dict, rel: dict) -> dict:
    """build_payload's own part over made-up seasons: season -> whether its
    tree applied the step, and the filter's score."""
    trees = {}
    for s, on in oracle.items():
        root = tmp_path / s
        (root / "weeks").mkdir(parents=True)
        retro.write_meta(root, {"season": s, "settings": {
            "oracle": "applied"} if on else {}})
        trees[s] = {"root": root}
    monkeypatch.setattr(scoring, "load_truth", lambda *a, **k: (None, {}))
    monkeypatch.setattr(site_build, "score_season", lambda s, *a, **k: {
        "season": s, "weekly": [], "_totals": {"pf": [rel[s], 1.0, 9]},
        "_weeks": {"pf": 1},
        "models": {"pf": {"rel": rel[s], "cells": 9}}})
    monkeypatch.setattr(site_build, "build_outlook",
                        lambda *a, **k: {"fans": {}, "hover": {}})
    monkeypatch.setattr(site_build, "gh_label", lambda s: "Groundhog")
    return site_build.build_payload(trees)


def test_the_site_holds_each_season_to_what_its_tree_stores(monkeypatch,
                                                            tmp_path):
    """The drift alarm: the Oracle SIHRS against the console's table, a
    filter alone against its own record, in one build."""
    filt = site_build.FILTER_RESEAL_REL
    table = {s: v["app_rel"] for s, v in site_build.harvest_placement(
        ).items() if v.get("app_rel") is not None}
    old = sorted(set(filt) & set(table))[0]
    new = sorted(set(table) - {old})[0]
    assert abs(filt[old] - table[old]) > site_build.CROSS_CHECK_TOLERANCE
    got = _site_payload(monkeypatch, tmp_path, {old: False, new: True},
                        {old: filt[old], new: table[new]})
    assert got["pf_label"] == site_build.PF_LABEL_MIXED
    assert got["consistency"] == [
        {"what": f"{old} {PF_LABEL_FILTER} relWIS", "computed": filt[old],
         "app": filt[old], "ok": True},
        {"what": f"{new} {PF_LABEL_ORACLE} relWIS", "computed": table[new],
         "app": table[new], "ok": True}]


@pytest.mark.parametrize("bad, compared, says, code", [
    ([{"what": "2024-25 x relWIS", "computed": 0.7, "app": 0.8}], 1,
     "2024-25 x relWIS: computed 0.7000", 1),
    ([], 2, "scores match the console's published figures", 0),
    ([], 0, "no season's score was compared with a published figure", 0)])
def test_the_build_command_names_the_member_and_says_what_was_compared(
        monkeypatch, bad, compared, says, code):
    from typer.testing import CliRunner

    from flubnf.cli import app as cli
    monkeypatch.setattr(site_build, "build", lambda **k: {
        "out": "x", "page_bytes": 1, "payload_bytes": 1, "plotly_bytes": 1,
        "outlook": {"label": "week"}, "locations": 53, "seasons": ["2024-25"],
        "pooled": [(PF_LABEL_FILTER, 0.81, "2024-25"),
                   ("Groundhog", 0.7, "2023-24 and 2024-25")],
        "pf_label": PF_LABEL_FILTER, "elapsed_s": 0.1,
        "mismatches": bad, "compared": compared, "engines_missing": [],
        "unchecked": [{"season": "2026-27", "why": "no published figure"}]})
    got = CliRunner().invoke(cli, ["site", "build", "--check"],
                             env={"COLUMNS": "200"})
    said = " ".join(got.output.split())
    assert f"pooled {PF_LABEL_FILTER} relWIS 0.8100 (2024-25)" in said
    assert "pooled Groundhog relWIS 0.7000 (2023-24 and 2024-25)" in said
    assert (f"compared {compared} of {compared + 1} "
            f"season{'s' if compared else ''} of "
            f"{PF_LABEL_FILTER}; not 2026-27 (no published figure)") in said
    assert says in said and got.exit_code == code, said
    if not compared:
        assert "match" not in said

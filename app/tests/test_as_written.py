"""The pages draw a FluSight run's forecasts as its files hold them
(app/core/written.py): after the upper-tail cap or the historical ceiling and
in whole admissions. The Forecast chart and the model pages, Home's map and
the weekly report's, and what each says when a file lacks a location.

results.json and the report's bundle keep each model's own forecast; the
files beside them hold what was sent. A level that differs between the two
must read as the file's."""
from __future__ import annotations

import csv
import json
import re
import subprocess
from datetime import date, timedelta

import pytest

import app.core.runs as runs_mod
from app.core import categorical as cat
from app.core import report_grid, report_v2, written
from app.core import horizons as hz
from app.core.submit import QUANTILES, hub_model_id
from app.ui import forecast_aids as FA
from app.ui import shared as ui_shared
from app.ui.routes import home

import test_fan_zero_anchor_start as ZS                        # noqa: E402
import test_forecast_chart_overlay as CH                       # noqa: E402
from test_cap_level_fitted_weeks import engines                 # noqa: F401
from test_datasets_ui import client, isolated                  # noqa: F401
from test_fitted_weeks_readers import seen                     # noqa: F401
from test_forecast_chart_overlay import FD, MEMBERS, OBS, TIMES  # noqa: E402
from test_oracle_step import console, hubfiles                 # noqa: F401

FIPS = {"Ohio": "39", "Utah": "49", "US": "US"}
KEY = {"Ohio": "OH", "Utah": "UT", "US": "US"}
CAP = {"tail_cap": {"n": 10.0}}
CAP_WORDS = "From the run's files, after the upper-tail cap"


def _filed_value(five: dict, level: float) -> float:
    """A file's level: the model's own median, half its spread above."""
    m = five["0.5"]
    top = (five["0.9"] - m) / 1.2816
    from statistics import NormalDist
    z = NormalDist().inv_cdf(level)
    return float(round(max(m + z * top * (0.5 if z > 0 else 0.3), 0)))


def _write(rid: str, models: dict, drop=()) -> dict:
    """The run's two files, narrower above the median than `models`;
    {(member, location, hub horizon, level): value}. `drop`: the
    (member, location, horizon, level) to leave out, None for any."""
    root = runs_mod.APP_STATE / "workroots" / rid / "submission"
    want = {}
    for m in MEMBERS:
        mid = hub_model_id(m)
        (root / mid).mkdir(parents=True, exist_ok=True)
        with open(root / mid / f"{TIMES[0]}-{mid}.csv", "w",
                  newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["reference_date", "target", "horizon",
                        "target_end_date", "location", "output_type",
                        "output_type_id", "value"])
            for loc, hs in models[m].items():
                for h, five in hs.items():
                    for lv in QUANTILES:
                        at = (m, loc, int(h) - 1, lv)
                        if any(all(d is None or d == a
                                   for d, a in zip(x, at)) for x in drop):
                            continue
                        want[at] = _filed_value(five, lv)
                        w.writerow([TIMES[0], "wk inc flu hosp", at[2],
                                    TIMES[at[2]], FIPS[loc], "quantile",
                                    lv, want[at]])
    ui_shared._invalidate_scans()
    return want


def _run(outcome=CAP, drop=(), files=True, narrow=False) -> tuple:
    """A stored run of both models with its files: (run id, its stored
    models, the files' values)."""
    rid, models = CH._hub_run(narrow=narrow)
    want = _write(rid, models, drop) if files else {}
    runs_mod.Ledger().close_run(rid, "ok", outcome)
    ui_shared._invalidate_scans()
    return rid, models, want


# ------------------------------------------------------------- the chart

def test_every_level_the_chart_draws_is_the_files():
    rid, models, want = _run()
    page = CH._page()
    fanq = CH._const(page, "FANQ")
    n = 0
    for (m, loc, h, lv), v in want.items():
        k = str(lv)
        if k not in ("0.025", "0.1", "0.25", "0.5", "0.75", "0.9", "0.975"):
            continue
        assert fanq[m][loc][str(h + 1)][k] == v, (m, loc, h, k)
        n += 1
    assert n == 2 * 3 * 4 * 7
    # the four-weeks-ahead 97.5% the cap acts on: not the model's own
    assert fanq["pf"]["Ohio"]["4"]["0.975"] < models["pf"]["Ohio"]["4"]["0.9"]
    assert CH._const(page, "FANC")["written"] == {
        "tail": "the upper-tail cap", "files": sorted(MEMBERS), "kept": {}}


@pytest.mark.parametrize("lacks", [
    ("pf", "Utah", None, None),              # the location
    ("pf", "Utah", 3, None),                 # its last week
    ("pf", "Utah", 1, 0.975)])               # one level of a week
def test_a_location_a_file_lacks_keeps_the_models_own(lacks):
    """Never half of one and half of the other."""
    rid, models, want = _run(drop=(lacks,))
    page = CH._page()
    fanq = CH._const(page, "FANQ")
    own = FA.widen_fans(models, FA.wide_levels(
        runs_mod.APP_STATE / "workroots" / rid), FD)
    assert fanq["pf"]["Utah"] == own["pf"]["Utah"]
    assert fanq["analogue"]["Utah"]["2"]["0.975"] == \
        want["analogue", "Utah", 1, 0.975]
    assert fanq["pf"]["US"]["2"]["0.975"] == want["pf", "US", 1, 0.975]
    assert CH._const(page, "FANC")["written"]["kept"] == {"pf": ["Utah"]}


def test_a_run_without_files_draws_as_before():
    rid, models, _ = _run(files=False)
    page = CH._page()
    assert CH._const(page, "FANQ") == FA.widen_fans(models, FA.wide_levels(
        runs_mod.APP_STATE / "workroots" / rid), FD)
    facts = CH._const(page, "FANC")["written"]
    assert facts["files"] == [] and facts["tail"] == "the upper-tail cap"
    assert facts["kept"] == {m: list(OBS) for m in MEMBERS}


def test_the_words_for_what_narrowed_the_files():
    tail = written.tail_words
    assert tail(CAP) == "the upper-tail cap"
    assert tail({"tail_hist": {"level": 1.0}}) == "the historical ceiling"
    assert tail({**CAP, "tail_hist": {"level": 1.0}}) == \
        "the historical ceiling and the upper-tail cap"
    for none in (None, {}, "x", {"tail_cap": None}, {"tail_cap": {"n": 0}},
                 {"tail_cap": {"n": "x"}}, {"tail_cap": 3},
                 {"tail_hist": {"level": 0}}):
        assert tail(none) == ""


NOTE = CH.NOTE.format("95%")


@CH.pytestmark_node
@pytest.mark.parametrize("kw, both, one", [
    # every fan is its file's, after the cap
    ({}, NOTE + "<br>" + CAP_WORDS, CAP_WORDS),
    # one file lacks the location: named beside the other
    ({"drop": (("pf", "Utah", None, None),)},
     NOTE + "<br>" + CAP_WORDS
     + "<br>{pf}: not in its file, so before the cap",
     "Shown before the cap: not in the run's files"),
    # no files at all
    ({"files": False},
     NOTE + "<br>Shown before the cap: not in the run's files",
     "Shown before the cap: not in the run's files"),
    # neither narrowed them: nothing to say but a missing location
    ({"outcome": {}}, NOTE, ""),
    ({"outcome": {}, "drop": (("pf", "Utah", None, None),)},
     NOTE + "<br>{pf}: not in its file", "Not in the run's files"),
    ({"outcome": {}, "files": False}, NOTE, "")])
def test_the_chart_says_whether_it_draws_the_files(tmp_path, kw, both, one):
    """In the legend's title: the card, the expanded view, the saved figure;
    `one`: the Oracle SIHRS alone."""
    _run(narrow=True, **kw)
    page = CH._page()
    names = CH._const(page, "MNAMES")
    got = CH._drive(tmp_path, page, "Utah")
    says = both.format(pf=names["pf"])
    # a tall band's own cut note comes before it, where there is one
    plain = [v["note"].replace(CH.CUT, "") for v in (
        got["views"]["both"], got["expanded"], got["saved"][0])]
    assert plain == [says] * 3
    assert got["views"]["pf"]["note"] == one


# ---------------------------------------------------------- the model pages

def _files_words(page: str, loc: str) -> str:
    """filesWords(loc) as the page's own script computes it."""
    fn = re.search(r"^ function filesWords\(loc\)\{.*?^ \}$", page,
                   re.S | re.M).group(0)
    js = (f"const FACTS={json.dumps(CH._const(page, 'FACTS'))},"
          f"MNAME={json.dumps(CH._const(page, 'MNAME'))};\n{fn}\n"
          f"console.log(filesWords({json.dumps(loc)}));")
    out = subprocess.run([ZS.NODE, "-e", js], capture_output=True, text=True,
                         timeout=60)
    assert out.returncode == 0, out.stderr
    return out.stdout.strip()


@CH.pytestmark_node
def test_a_models_page_draws_its_file_and_says_so():
    rid, models, want = _run(drop=(("pf", "Utah", None, None),))
    page = CH._page("/model/pf")
    fanq = CH._const(page, "FANQ")
    assert fanq["Ohio"]["4"]["0.9"] == want["pf", "Ohio", 3, 0.9]
    assert fanq["Utah"]["4"]["0.9"] == models["pf"]["Utah"]["4"]["0.9"]
    assert _files_words(page, "Ohio") == CAP_WORDS + "."
    assert _files_words(page, "Utah") == \
        "Shown before the cap: not in the run's files."
    assert 'id="md-files"' in page
    runs_mod.Ledger().close_run(rid, "ok", {})
    ui_shared._invalidate_scans()
    page = CH._page("/model/pf")
    assert _files_words(page, "Ohio") == ""
    assert _files_words(page, "Utah") == "Not in the run's files."


@pytest.mark.parametrize("canonical", [False, True])
def test_a_page_reads_the_horizons_the_run_recorded(canonical):
    """results.json written in either convention, h weeks after the as-of or
    the hub's own h: the same chart and the same table of medians."""
    rid, models, want = _run()
    f = runs_mod.APP_STATE / "workroots" / rid / "results.json"
    res = json.loads(f.read_text())
    if canonical:
        res["models"] = hz.models_to_canonical(res["models"], hz.STORED)
        res[hz.CONVENTION_KEY] = hz.CANONICAL
        f.write_text(json.dumps(res))
        ui_shared._invalidate_scans()
    assert hz.stored_models(res) == models
    page = CH._page()
    for h in (1, 2, 3, 4):
        assert CH._const(page, "FANQ")["pf"]["Ohio"][str(h)]["0.5"] == \
            want["pf", "Ohio", h - 1, 0.5]
    run = CH._page(f"/runs/{rid}")
    table = run[run.index('id="run-medians"'):]
    row = re.search(r"Ohio</t[hd]>(.*?)</tr>", table, re.S).group(1)
    cells = re.findall(r"<td[^>]*>\s*([\d,]+)\s*</td>", row)
    assert cells[:4] == [f"{models['pf']['Ohio'][str(h)]['0.5']:,.0f}"
                         for h in (1, 2, 3, 4)]


# ------------------------------------------------------------------ the maps

POP = {"OH": 11_800_000, "UT": 3_400_000, "US": 330_000_000}


def _bundle(left_out=None) -> dict:
    """The parts of a report's bundle the maps read: Ohio and the US from
    both models, cards from their own forecasts."""
    q = {"pf": {"Ohio": 150.0, "US": 9000.0},
         "analogue": {"Ohio": 260.0, "US": 16000.0}}

    def card(m, loc):
        return {"probs": {"stable": 1.0}, "name": loc, "abbr": KEY[loc],
                "fips": FIPS[loc], "hover_html": "own"}
    panels = [{"key": KEY[loc], "name": loc, "observed": OBS[loc],
               **({"left_out": left_out} if left_out else {}),
               "models": {}} for loc in ("Ohio", "US")]
    cbm = {m: {KEY[loc]: card(m, loc) for loc in q[m]} for m in q}
    return {"version": 8, "asof": FD, "cards_model": "pf",
            "cards": {**cbm["pf"], "UT": {"name": "Utah", "fips": "49"}},
            "cards_by_model": cbm,
            "national_map_card": card("pf", "US"),
            "national_map_cards": {m: card(m, "US") for m in q},
            "details": {KEY[loc]: {"name": loc, "model": "pf",
                                   "cat_probs": {"stable": 1.0}}
                        for loc in q["pf"]},
            "grid": {"asof": FD, "times": TIMES, "panels": panels}}


def _filed(**med) -> dict:
    """submitted_fans' shape: each model's first week for Ohio and the US,
    levels 2% apart around its median."""
    return {m: {k: {TIMES[0]: {str(lv): v * (1 + (lv - .5) / 25)
                               for lv in QUANTILES}}
                for k, v in by.items()} for m, by in med.items()}


FILED = _filed(pf={"OH": 300.0, "US": 12000.0},
               analogue={"OH": 104.0, "US": 25000.0})


def _want(model, key, loc) -> dict:
    return cat.probs_from_quantiles(FILED[model][key][TIMES[0]],
                                    OBS[loc][-1][1], _people()[key], 0)


def _people() -> dict:
    from flubnf.settings import load_locations
    t = load_locations()
    return {a: int(float(p)) for a, p in zip(t.abbreviation, t.population)}


def _most(probs) -> str:
    return max(probs, key=probs.get)


def test_the_maps_categories_come_from_the_files():
    b = _bundle()
    got = written.cards(b, FILED)
    for m in MEMBERS:
        for loc in ("Ohio", "US"):
            assert got["cards_by_model"][m][KEY[loc]]["probs"] == \
                _want(m, KEY[loc], loc)
        assert got["national_map_cards"][m]["probs"] == _want(m, "US", "US")
    assert _most(got["cards"]["OH"]["probs"]) == "increase"
    assert _most(got["cards_by_model"]["analogue"]["OH"]["probs"]) == \
        "decrease"
    assert got["national_map_card"]["probs"] == _want("pf", "US", "US")
    assert got["details"]["OH"]["cat_probs"] == _want("pf", "OH", "Ohio")
    # the words: the count, the file's median, the week it is for
    hover = got["cards"]["OH"]["hover_html"]
    assert hover.startswith("<b>Ohio</b><br>latest: 180<br>"
                            "median, week ending Oct 24: 300<br>")
    assert "increase: " in hover
    # a state no model forecast stays bare; nothing was changed in place
    assert got["cards"]["UT"] == {"name": "Utah", "fips": "49"}
    assert b == _bundle()


def test_a_map_keeps_a_card_its_file_lacks():
    short = _filed(pf={"OH": 300.0})
    got = written.cards(_bundle(), short)
    assert got["cards"]["US"]["hover_html"] == "own"
    assert got["cards_by_model"]["analogue"]["OH"]["hover_html"] == "own"
    assert got["cards"]["OH"]["hover_html"] != "own"
    # no files, or a bundle from before the panels: as it was
    assert written.cards(_bundle(), {}) == _bundle()
    old = _bundle()
    del old["grid"]
    assert written.cards(old, FILED) == old


def test_a_map_measures_from_the_week_its_model_used():
    """The Groundhog left Oct 17 out: two weeks from Oct 10's 150, 46 down to
    104, which the hub calls a decrease over one week (35 for Ohio) and
    stable over two (59)."""
    got = written.cards(_bundle(left_out={"analogue": [FD]}), FILED)
    card = got["cards_by_model"]["analogue"]["OH"]
    assert card["probs"] == cat.probs_from_quantiles(
        FILED["analogue"]["OH"][TIMES[0]], 150.0, _people()["OH"], 1)
    assert _most(card["probs"]) == "stable"
    assert (card["weeks"], card["since"]) == (2, "2026-10-10")
    assert "newest week used: 150 (Oct 10)<br>change over 2 weeks" in \
        card["hover_html"]
    assert "weeks" not in got["cards_by_model"]["pf"]["OH"]
    assert "weeks" not in got["details"]["OH"]


def test_the_report_and_home_draw_the_files(tmp_path):
    """A stored run whose bundle holds each model's own categories."""
    rid, models, want = _run()
    w = runs_mod.APP_STATE / "workroots" / rid
    b = _bundle()
    b["grid"] = {**b["grid"], "last_season_label": "",
                 "panels": CH._grid(models)["panels"]}
    for p in b["grid"]["panels"]:
        p["observed"], p["last_season"] = OBS[p["name"].replace(
            "United States", "US")], []
    (w / report_v2.BUNDLE_NAME).write_text(json.dumps(b))
    cards, src = home._outlook_cards(None, rid)
    med = want["pf", "Ohio", 0, 0.5]
    line = f"median, week ending Oct 24: {med:,.0f}<br>"
    assert line in cards["39"]["hover_html"] and not src["approx"]
    assert line in home._outlook_models(rid)["pf"]["39"]["hover_html"]
    out = report_v2.render_bundle(b, w / "report.html")
    assert line in out.read_text()


FROM = "from the run's files, after the upper-tail cap"
BEFORE = "before the upper-tail cap"


def _stored(**kw) -> tuple:
    """A stored run with the bundle its weekly report is built from, which
    holds each model's own categories: (run id, its folder)."""
    rid, models, _ = _run(**kw)
    w = runs_mod.APP_STATE / "workroots" / rid
    b = dict(_bundle(), tail_cap={"n": 10.0})
    b["grid"] = {**b["grid"], "last_season_label": "",
                 "panels": CH._grid(models)["panels"]}
    for p in b["grid"]["panels"]:
        p["observed"], p["last_season"] = OBS[p["name"].replace(
            "United States", "US")], []
    (w / report_v2.BUNDLE_NAME).write_text(json.dumps(b))
    return rid, w


def test_homes_tip_says_what_its_map_reads():
    assert home._first_week({"forecast_date": FD}) == TIMES[0]
    assert home._first_week({}) == home._first_week(None) == ""
    rid, w = _stored()
    assert home._outlook_block(rid)["from"] == FROM
    # as its report says it, whatever the ledger's row holds
    runs_mod.Ledger().close_run(rid, "ok", {})
    ui_shared._invalidate_scans()
    assert home._outlook_block(rid)["from"] == FROM
    # neither the cap nor the ceiling: nothing to say
    b = json.loads((w / report_v2.BUNDLE_NAME).read_text())
    (w / report_v2.BUNDLE_NAME).write_text(json.dumps(dict(b, tail_cap=None)))
    ui_shared._invalidate_scans()
    assert home._outlook_block(rid)["from"] == ""
    # a bundle from before the ceiling was recorded in it
    (w / "knobs.json").write_text(json.dumps(
        {"values": {"output.tail_hist": 0.95}}))
    ui_shared._invalidate_scans()
    assert home._outlook_block(rid)["from"] == \
        "from the run's files, after the historical ceiling"
    assert "after the historical ceiling" in report_v2.render_bundle(
        dict(b, tail_cap=None), w / "report.html").read_text()
    bare, _ = _stored(files=False)
    assert home._outlook_block(bare)["from"] == BEFORE
    # an older run's map, worked out from results.json beside its files
    old, _, _ = _run()
    assert home._outlook_block(old)["from"] == BEFORE
    # a bundle from before the panels is not read from the files either
    lone, w = _stored()
    b = json.loads((w / report_v2.BUNDLE_NAME).read_text())
    del b["grid"]
    (w / report_v2.BUNDLE_NAME).write_text(json.dumps(b))
    assert home._outlook_block(lone)["from"] == BEFORE


def test_a_state_the_files_lack_says_so_on_the_map():
    rid, w = _stored(drop=(("pf", "Ohio", None, None),))
    assert home._outlook_block(rid)["from"] == \
        FROM + "; a state not in them says so when hovered"
    by = home._outlook_models(rid)
    assert by["pf"]["39"]["hover_html"] == "own<br>" + BEFORE
    assert BEFORE not in by["analogue"]["39"]["hover_html"]
    # with neither cap nor ceiling the two differ by rounding alone
    got = written.cards(_bundle(), _filed(pf={"US": 300.0}))
    assert got["cards"]["OH"]["hover_html"] == "own"


def test_homes_map_follows_the_files_at_once():
    """Within the outlook's five minutes of cache."""
    rid, w = _stored()
    assert home._outlook_block(rid)["from"] == FROM
    first = home._outlook_block(rid)["map_svg"]
    for f in (w / "submission").glob("*/*.csv"):
        f.unlink()
    got = home._outlook_block(rid)
    assert got["from"] == BEFORE and got["map_svg"] != first


def test_the_report_says_what_its_categories_read():
    rid, w = _stored()
    b = json.loads((w / report_v2.BUNDLE_NAME).read_text())
    text = report_v2.render_bundle(b, w / "report.html").read_text()
    assert (f'<p class="hint rp-span" id="map-from">Categories {FROM}.</p>'
            ).replace("'", "&#x27;") in text
    # without the cap the files differ by rounding: the page as it was
    plain = report_v2.render_bundle(dict(b, tail_cap=None),
                                    w / "report.html").read_text()
    assert "map-from" not in plain and "run&#x27;s files" not in plain
    # the bundle without its cap recorded: the ceiling's words
    hist = report_v2.render_bundle(
        dict(b, tail_cap=None, tail_hist={"level": 0.95}),
        w / "report.html").read_text()
    assert "after the historical ceiling" in hist
    # a bundle from before the cap was recorded in it: the run's knobs.json
    del b["tail_cap"]
    (w / "knobs.json").write_text(json.dumps(
        {"values": {"output.tail_cap": 10}}))
    old = report_v2.render_bundle(b, w / "report.html").read_text()
    assert "after the upper-tail cap.</p>" in old


def test_a_stored_report_follows_an_edited_or_removed_file():
    import os
    from app.ui.routes import output
    rid, w = _stored()
    b = json.loads((w / report_v2.BUNDLE_NAME).read_text())
    f = report_v2.render_bundle(b, w / "report.html")
    now = f.stat().st_mtime
    csvs = sorted((w / "submission").glob("*/*.csv"))
    for p in (w / "submission", *(w / "submission").glob("*"), *csvs):
        os.utime(p, (now - 60, now - 60))
    f.write_text(f.read_text() + "<!-- stored -->")
    os.utime(f, (now, now))
    assert output._report_for_serving(w).endswith("<!-- stored -->")
    os.utime(csvs[0], (now + 60, now + 60))             # edited
    assert "<!-- stored -->" not in output._report_for_serving(w)
    # removed: its folder's time moves
    f.write_text(f.read_text() + "<!-- stored -->")
    os.utime(csvs[0], (now, now))
    csvs[0].unlink()
    os.utime(csvs[0].parent, (now + 120, now + 120))
    os.utime(f, (now + 60, now + 60))
    assert "<!-- stored -->" not in output._report_for_serving(w)
    # a file dated ahead of the clock: rebuilt once, not at every view
    os.utime(csvs[1], (now + 9e5, now + 9e5))
    assert "<!-- stored -->" not in output._report_for_serving(w)
    f.write_text(f.read_text() + "<!-- stored -->")
    assert output._report_for_serving(w).endswith("<!-- stored -->")
    # the whole folder gone: the report no longer says it reads them
    import shutil
    shutil.rmtree(w / "submission")
    text = output._report_for_serving(w)
    assert f"Categories {BEFORE}" in text and "stored" not in text[-20:]
    f.write_text(f.read_text() + "<!-- stored -->")
    assert output._report_for_serving(w).endswith("<!-- stored -->")
    # nothing to rebuild it from: served as it is
    (w / report_v2.BUNDLE_NAME).unlink()
    assert not output._files_changed(w, text.replace(BEFORE, FROM))


def test_a_value_that_is_no_number_costs_its_location_alone():
    rid, _, _ = _run()
    w = runs_mod.APP_STATE / "workroots" / rid
    f = next((w / "submission" / hub_model_id("pf")).glob("*.csv"))
    rows = f.read_text().splitlines()
    i = next(i for i, r in enumerate(rows) if ",49,quantile,0.5," in r)
    rows[i] = rows[i].rsplit(",", 1)[0] + ",n/a"
    f.write_text("\n".join(rows))
    got = report_grid.submitted_fans(w)
    assert sorted(got["pf"]) == ["OH", "US"]
    assert sorted(got["analogue"]) == ["OH", "US", "UT"]


# ------------------------------------------------------------ a whole run

def test_a_run_shows_what_it_wrote(seen):                      # noqa: F811
    """The console's run with the cap on: Home's cards, the report's and the
    chart against the two files it left."""
    seen["set_ohio"](70.0)
    from test_cap_level_fitted_weeks import _run as run_capped
    from test_oracle_step import ASOF
    run_capped(None)
    row = runs_mod.Ledger().rows(1)[0]
    w = runs_mod.APP_STATE / "workroots" / row["run_id"]
    res = json.loads((w / "results.json").read_text())
    filed = report_grid.submitted_fans(w)
    assert set(filed) == set(MEMBERS)
    first = (date.fromisoformat(ASOF) + timedelta(days=7)).isoformat()
    last = (date.fromisoformat(ASOF) + timedelta(days=28)).isoformat()
    by_model = home._outlook_models(row["run_id"])
    from flubnf.settings import load_locations
    t = load_locations()
    people = dict(zip(t.abbreviation, t.population.astype(float)))
    own = hz.stored_models(res)
    fans, facts = FA.written_fans(own, row["run_id"], ASOF)
    assert facts == {"tail": "the upper-tail cap",
                     "files": sorted(MEMBERS), "kept": {}}
    moved = 0
    for m in MEMBERS:
        for loc in ("Ohio", "Utah"):
            key = loc[:2].upper()
            q = filed[m][key]
            base = res["observed"][loc][-1][1]
            card = by_model[m][FIPS[loc]]
            assert card["probs"] == cat.probs_from_quantiles(
                q[first], base, int(people[key]), 0)
            assert fans[m][loc]["4"]["0.975"] == q[last]["0.975"]
            moved += abs(own[m][loc]["4"]["0.9"] - q[last]["0.9"]) > 1
    # the cap did act here: the model's own is another number
    assert moved
    # the report says so over each location's bar, which stays the file's
    # when its chart is switched to Before cap
    page = (w / "report.html").read_text()
    for key in ("OH", "UT"):
        part = page.split(f'id="st-{key}"')[1].split("<section")[0]
        assert part.count("From the run&#x27;s files, after the upper-tail "
                          "cap.</p>") == 1

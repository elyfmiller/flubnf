"""A replay's own Season start in what the console says it costs, and in
the dates a season takes.

  * The pace ("here"), a replay's first time left and the Retrospective
    option's cost count each week's data from the replay's Season start
    (run.season_start), not from August 1, when it has one.
  * The earliest Season start a season takes is fixed by the season (400
    days before its end), so a start a replay began with is not refused
    when the season has more weeks and the replay resumes.
  * The page script reads the Season start box as the server does.
  * On a page come back to, a Season start box holding the date filled in
    for one season follows when another is picked.

The weeks of data are written out by hand: from September 5 to October 3,
2098 is four weeks, so five Saturdays; from August 1, nine weeks and ten.
"""
import html
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import served_dom as SD                                    # noqa: E402
from app.core import estimates, retro                      # noqa: E402
from app.core.engines import pf                            # noqa: E402
from app.core.retro_settings import PANEL6                 # noqa: E402
from app.ui import retro_seasons as RS                     # noqa: E402
from app.ui import shared as ui_shared                     # noqa: E402
from app.ui import state as ui_state                       # noqa: E402
from app.ui.routes import retro as ui_retro                # noqa: E402

from test_retro_cost_refused import (                      # noqa: E402
    BASE, EST_JS, LOCS, PF_OPT, SAID, SEASON, TICKER_JS, WEEKS, client,
    needs_js, world)                                       # noqa: F401

MS_JS = EST_JS.with_name("model_settings.js")
LATE = "2098-09-05"
FROM_AUG, FROM_LATE = [10, 11, 12, 13], [5, 6, 7, 8]       # WEEKS, by hand
#: 400 days before June 15, 2099, and the day before it
FLOOR, UNDER = "2098-05-11", "2098-05-10"


def _words(ns, ratio=None) -> str:
    """The option's text for weeks holding `ns` weeks of data."""
    secs = estimates.run_seconds(ns, LOCS * 3, 10_000,
                                 pf.DEFAULT_SHARD_WIDTH)
    said = estimates.human(*estimates.span(secs, ratio))
    return f"{BASE} ({said}{' here' if ratio else ''})"


def _record(root: Path, start=None, seconds=None, season=SEASON) -> dict:
    """A finished one-stretch Oracle replay of the panel with US, with
    `start` as its Season start and `seconds` per week."""
    root.mkdir(parents=True)
    knobs = {"run.season_start": start} if start else {}
    meta = {"season": season, "status": "done", "total_weeks": len(WEEKS),
            "week_seconds": seconds or {},
            "settings": {"season": season, "engine": "pf",
                         "locations": [*PANEL6, "US"], "replicates": 3,
                         "particles": 10_000, "width": 4, "knobs": knobs,
                         "groundhog_local_pools":
                             retro.an_engine.shipped_local_pools()}}
    retro.write_meta(root, meta)
    ui_shared._invalidate_scans()
    return meta


def _page(**form) -> str:
    ui_retro._last_retro_form.clear()
    ui_retro._last_retro_form.update(season=SEASON, locations="panel6",
                                     engine="pf", **form)
    return client.get("/retro").text


def _option(start=None) -> str:
    knobs = {"run.season_start": start} if start else {}
    return PF_OPT.search(_page(knobs=knobs)).group(1)


@pytest.mark.parametrize("start,ns", [(None, FROM_AUG), (LATE, FROM_LATE)])
def test_the_pace_counts_each_week_from_the_replays_own_start(world, start,
                                                              ns):
    """Weeks timed at exactly the model's figure are a pace of 1."""
    secs = {w: estimates.run_seconds([n], LOCS * 3, 10_000, 4, "private")
            for w, n in zip(WEEKS, ns)}
    _record(world / SEASON, start, secs)
    assert RS._own_cost_ratio() == (1.0, 4)


@pytest.mark.parametrize("start,ns", [(None, FROM_AUG), (LATE, FROM_LATE)])
def test_a_first_time_left_counts_from_the_replays_own_start(world, start,
                                                             ns):
    meta = _record(world / SEASON, start)
    lo, _mid, hi, _basis = RS._seeded_eta(meta, SEASON, world / SEASON, None)
    assert (lo, hi) == estimates.span(
        estimates.run_seconds(ns, LOCS * 3, 10_000, 4))


def test_the_option_prices_the_season_start_on_the_form(world):
    assert _option() == _words(FROM_AUG)
    assert _option(LATE) == _words(FROM_LATE) != _words(FROM_AUG)
    assert _option(FLOOR) != BASE
    # a date the run refuses has no figure
    assert _option(UNDER) == _option(WEEKS[0]) == BASE


@needs_js
def test_the_script_prices_the_season_start_as_the_server(world, tmp_path):
    """Each value of the box, set on the page as served, against the page
    the server renders for it. 0002-08-01: a date box while its year is
    being typed."""
    typed = [LATE, FLOOR, UNDER, "2098-10-02", WEEKS[0], "2099-01-01",
             "0002-08-01", "12098-08-01", "2098-08-01", ""]
    got = SD.run(tmp_path, _page(), [EST_JS, TICKER_JS], SAID + """
      return T.map(function (t) { return set("season_start", t); });""",
                 prelude=f"var T = {json.dumps(typed)};")
    assert got == [_option(t) for t in typed]
    assert [g != BASE for g in got] == [True, True, False, True, False,
                                        False, False, False, True, True]


def test_the_earliest_start_is_the_seasons_not_the_newest_weeks(
        world, monkeypatch, pf_engine_ready):
    """The first weeks of a season take the same dates as the whole of it:
    a start accepted then still resumes, and one too early is refused from
    the first week on, by name and with the earliest date."""
    ui_state._status["running"] = None
    started = []
    monkeypatch.setattr(ui_retro, "_retro_bg",
                        lambda *a, **k: started.append(a[5]["knobs"]))
    year = WEEKS + ["2099-02-06", "2099-05-30"]

    def run(start, weeks):
        started.clear()
        RS._retro_status.clear()
        monkeypatch.setattr(retro, "season_vintages", lambda s: list(weeks))
        client.post("/retro/run", data={
            "season": SEASON, "locations": "panel6", "engine": "pf",
            "national": "0", "knob.groundhog.zero_anchor": "level",
            "season_start": start}, follow_redirects=False)
        return [k["run.season_start"] for k in started]
    for weeks in (WEEKS[:1], WEEKS, year):
        assert run(FLOOR, weeks) == [FLOOR]
        assert run(UNDER, weeks) == []
        assert (f"Season start: {UNDER} is before {FLOOR}, the earliest "
                f"start for {SEASON}") in html.unescape(
                    client.get("/retro").text)


def test_the_command_line_takes_the_same_dates(monkeypatch, tmp_path):
    from typer.testing import CliRunner

    from flubnf.cli import app
    from test_knobs_wiring import _cli_locations
    _cli_locations(monkeypatch, tmp_path)
    monkeypatch.setattr(retro, "season_vintages", lambda s: WEEKS[:1])
    ran = []
    monkeypatch.setattr(retro, "run_season",
                        lambda *a, **k: ran.append(k["settings"]) or [])

    def run(start):
        return CliRunner().invoke(app, [
            "retro", SEASON, "--locations", "Ohio", "--width", "1",
            "--root", str(tmp_path / SEASON),
            "--knob", f"run.season_start={start}"])
    r = run(FLOOR)
    assert r.exit_code == 0, r.output
    assert ran.pop()["knobs"] == {"run.season_start": FLOOR}
    assert run(UNDER).exit_code != 0 and ran == []


def _part_done(root: Path, start: str) -> None:
    """A replay of SEASON begun with `start` when only its first week was
    out: that week stored, the rest left to run."""
    _record(root, start)
    wd = root / "weeks" / WEEKS[0]
    wd.mkdir(parents=True)
    (wd / "samples.json").write_text(json.dumps({"asof": WEEKS[0], "pf": {}}))
    ui_shared._invalidate_scans()


def test_a_replay_begun_with_an_earlier_start_still_resumes(
        world, monkeypatch, pf_engine_ready):
    """The window once ended at the newest week, so a record may hold a
    start before the season's earliest. Its own date resumes it, priced on
    the form; another early date does not, nor does a new replay."""
    held = "2098-02-01"
    _part_done(world / SEASON, held)
    ui_state._status["running"] = None
    started = []
    monkeypatch.setattr(ui_retro, "_retro_bg",
                        lambda *a, **k: started.append(a[5]["knobs"]))

    def run(start, mode="resume"):
        started.clear()
        RS._retro_status.clear()
        client.post("/retro/run", data={
            "season": SEASON, "locations": "panel6", "engine": "pf",
            "mode": mode, "season_start": start,
            "knob.groundhog.zero_anchor": "abstain"}, follow_redirects=False)
        return started
    assert _option(held).endswith(", 3 weeks left)")
    assert _option("2098-01-31") == BASE
    assert run("2098-01-31") == []
    assert run(held, "archive") == []
    assert (world / SEASON / "weeks" / WEEKS[0]).is_dir()    # nothing moved
    assert run(held) == [{"run.season_start": held}]


def test_the_command_line_resumes_an_earlier_start(monkeypatch, tmp_path):
    from typer.testing import CliRunner

    from flubnf.cli import app
    from test_knobs_wiring import _cli_locations
    _cli_locations(monkeypatch, tmp_path)
    monkeypatch.setattr(retro, "season_vintages", lambda s: list(WEEKS))
    ran = []
    monkeypatch.setattr(retro, "run_season",
                        lambda *a, **k: ran.append(k["settings"]) or [])
    _part_done(tmp_path / "held", "2098-02-01")
    for tree, n in (("held", 1), ("new", 0)):
        r = CliRunner().invoke(app, [
            "retro", SEASON, "--locations", "Ohio", "--width", "1",
            "--root", str(tmp_path / tree),
            "--knob", "run.season_start=2098-02-01"])
        assert len(ran) == n, r.output
        ran.clear()


def test_a_record_without_a_week_is_a_new_replay(world, monkeypatch,
                                                 pf_engine_ready):
    """A replay that stopped in its first week has a record and nothing to
    resume: the season's earliest date holds."""
    _record(world / SEASON, "2098-02-01")
    ui_state._status["running"] = None
    started = []
    monkeypatch.setattr(ui_retro, "_retro_bg",
                        lambda *a, **k: started.append(a[5]["knobs"]))
    client.post("/retro/run", data={
        "season": SEASON, "locations": "panel6", "engine": "pf",
        "mode": "resume", "season_start": "2098-02-01",
        "knob.groundhog.zero_anchor": "abstain"}, follow_redirects=False)
    assert started == []
    assert "the earliest start" in str(ui_retro._last_retro_form["ms_refused"])


@needs_js
@pytest.mark.parametrize("held,then", [
    ("2097-08-01", "2098-08-01"), ("2097-09-06", "2097-09-06")])
def test_a_default_come_back_to_follows_the_season(world, monkeypatch,
                                                   tmp_path, held, then):
    """Back to the page: the browser puts the fields' values back after the
    scripts have run, so the date filled in for the season then picked is
    there without its mark (data-auto). Another season picked moves it, and
    the option is priced from the season's own start; a typed date stays."""
    monkeypatch.setattr(retro, "available_seasons",
                        lambda: [SEASON, "2097-98"])
    # the page binds the option's words inline, before the panel's script
    bind = tmp_path / "bind.js"
    bind.write_text("FluBNFRetroCost.bind("
                    "document.getElementById('rt-run-form'));")
    got = SD.run(tmp_path, _page(), [EST_JS, TICKER_JS, bind, MS_JS], """
      var fm = document.getElementById("rt-run-form");
      var s = fm.elements.namedItem("season");
      var b = fm.elements.namedItem("season_start");
      s.value = "2097-98"; b.value = %s;          // as the browser does
      s.value = "2098-99";
      s.fire("change");
      return [b.value, fm.querySelector(
        '#retro-engine option[value="pf"]').textContent];""" % json.dumps(held),
                 prelude="""
      var sessionStorage = {getItem: function () { return null; },
                            setItem: function () {}};
      var location = {pathname: "/retro"};
      // a control's name, as a browser's own controls have it
      document.querySelectorAll("select").forEach(function (c) {
        c.name = c.getAttribute("name"); });""")
    assert got == [then, _words(FROM_AUG) if then.endswith("-08-01")
                   else BASE]

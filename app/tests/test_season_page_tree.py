"""The Retrospective's pages say what they show: one tree's figures, facts,
settings and names on a page; a sealed record beside a replay run here; an
imported replay with the scores it came with until Rescore; how many weeks a
card's figures cover and their day once the truth moved past them; and the
cumulative chart with every line on one list of weeks."""
# ruff: noqa: F811  (the imported fixture is a test's argument)
from __future__ import annotations

import json
import os
import re
import shutil
import time

import pytest

from app.core import replay_bundle as rb
from app.core import retro
from app.ui import retro_prep as RP
from app.ui import retro_seasons as RS
from app.ui import shared as ui_shared
from app.ui import state as ui_state
from app.ui.routes import retro as R

from test_retro_pf_name import (                              # noqa: F401
    FILTER, ORACLE, OTHER, SEASON, W1, W2, _card, _page, _text, _tree,
    client, world)

STAMP = "20981201T120000Z"


@pytest.fixture
def truth_at(monkeypatch):
    """Sets when the truth data last changed (seconds from now)."""
    import app.core.data as data_mod

    def at(seconds):
        when = time.time() + seconds
        monkeypatch.setattr(data_mod, "truth_mtime", lambda: when)
        ui_shared._invalidate_scans()
    return at


def _imported(world, **more):
    """A replay as an import leaves it: archived, with its marker."""
    root = _tree(retro.archive_dir(world["live"], SEASON, STAMP))
    (root / rb.IMPORTED_MARK).write_text(json.dumps({
        "from": "lab", "exported_at": "2098-11-30T10:00:00Z",
        "imported_at": rb._utc_iso(), "source": "live", **more}))
    ui_shared._invalidate_scans()
    return root


# ------------------------------------------------- an imported replay

def test_an_imported_replay_keeps_its_scores_until_rescore(world, truth_at,
                                                           monkeypatch):
    """The scores it came with stay current when this computer's truth moves
    and when the page is opened; Rescore replaces them and keeps them."""
    root = _imported(world)
    came = (root / "scores.json").read_bytes()
    truth_at(3600)
    assert RP._results_pending(root) == "" and retro.scores_current(root)
    url = f"/retro/{SEASON}?archive={STAMP}"
    html = _page(SEASON, f"?archive={STAMP}")
    assert "Its scores are the ones it came with." in html
    assert (root / "scores.json").read_bytes() == came
    # Rescore is on, and says what becomes of the ones it came with
    assert R._rescore_refusal(root, SEASON, STAMP) == ("", False)
    form = html.split('class="rt-rescore"', 1)[1].split("</form>", 1)[0]
    assert "disabled" not in form and f'value="{STAMP}"' in form
    assert "The scores it came with are kept beside the new ones." in form
    real = retro.score_season
    monkeypatch.setattr(retro, "score_season", lambda *a, **k: real(
        *a, **k).assign(wis=1.5))
    for _again in range(2):
        r = client.post(f"/retro/{SEASON}/rescore", data={"archive": STAMP},
                        follow_redirects=False)
        assert r.headers["location"] == url
        assert RP._results_jobs[str(root)]["done"].wait(20)
        assert (root / rb.EXPORTED_SCORES).read_bytes() == came
        assert (root / "scores.json").read_bytes() != came
    ui_shared._invalidate_scans()
    today = time.strftime("%Y-%m-%d", time.gmtime())
    assert (f"Its scores were worked out on this computer on {today}; the "
            "ones it came with are kept beside them, in "
            "scores.exported.json.") in _page(SEASON, f"?archive={STAMP}")
    # its forecasts and its marker are otherwise as they came
    info = rb.imported_info(root)
    assert info["from"] == "lab" and rb.scored_here(root) == today
    # and the new scores stand until the next Rescore too
    truth_at(7200)
    assert RP._results_pending(root) == ""


def test_an_imported_replay_without_usable_scores_is_scored_here(world,
                                                                 truth_at):
    root = _imported(world)
    old = json.loads((root / "scores.json").read_text())
    old.pop("scores_v", None)
    (root / "scores.json").write_text(json.dumps(old))
    assert not retro.scores_current(root)
    assert RP._results_pending(root) == "scores stale"
    (root / "scores.json").unlink()
    assert not retro.scores_current(root)
    assert RP._results_pending(root) == "scores stale"
    retro.finalize_season(root, SEASON)
    assert rb.scored_here(root) and not (root / rb.EXPORTED_SCORES).exists()
    assert "worked out on this computer" in _page(SEASON, f"?archive={STAMP}")


def _bundled(world, tmp_path, scores=True):
    """A replay brought in from a bundle, two days ago by its marker."""
    src = _tree(tmp_path / "src" / SEASON)
    if not scores:
        (src / "scores.json").unlink()
    root = rb.import_bundle(rb.export_season(src, SEASON, tmp_path / "out"),
                            world["live"]).root
    info = rb.imported_info(root)
    info["imported_at"] = rb._utc_iso(time.time() - 2 * 86400)
    (root / rb.IMPORTED_MARK).write_text(json.dumps(info))
    ui_shared._invalidate_scans()
    return root


def test_a_copy_that_drops_file_times_keeps_whose_scores_they_are(
        world, tmp_path, monkeypatch):
    """The import's marker keeps the digest of the scores that came: a
    folder copied without its file times still says they are the ones it
    came with, and a rescore still keeps them."""
    first = _bundled(world, tmp_path)
    came = (first / "scores.json").read_bytes()
    root = first.with_name(first.name + "x")
    shutil.copytree(first, root, copy_function=shutil.copy)
    shutil.rmtree(first)
    root = root.rename(first)
    assert rb.scored_here(root) == ""
    # the marker cannot be written once the new scores are in: the pages
    # say whose they are all the same
    real = retro.score_season
    monkeypatch.setattr(retro, "score_season", lambda *a, **k: real(
        *a, **k).assign(wis=1.5))

    def full(_root):
        raise OSError("no space left")
    monkeypatch.setattr(rb, "note_scored_here", full)
    with pytest.raises(OSError):
        retro.finalize_season(root, SEASON, force=True)
    assert (root / rb.EXPORTED_SCORES).read_bytes() == came
    assert "scored_here_utc" not in rb.imported_info(root)
    assert rb.scored_here(root) == time.strftime("%Y-%m-%d", time.gmtime())


def test_an_import_that_came_without_scores_has_only_this_computers(
        world, tmp_path):
    root = _bundled(world, tmp_path, scores=False)
    assert rb.imported_info(root)["scores_sha256"] == ""
    assert rb.scored_here(root) == ""
    shutil.copy(_tree(tmp_path / "other" / SEASON) / "scores.json",
                root / "scores.json")
    assert rb.scored_here(root)
    rb.keep_exported_scores(root)
    assert not (root / rb.EXPORTED_SCORES).exists()


def test_scores_worked_out_here_before_the_marker_said_so(world):
    """An import from before the marker recorded it: its scores file's own
    time says it, and they are not kept as the ones it came with."""
    root = _imported(world, imported_at="2098-01-01T00:00:00Z")
    at = rb.datetime(2098, 1, 3, tzinfo=rb.timezone.utc).timestamp()
    os.utime(root / "scores.json", (at, at))
    assert rb.scored_here(root) == "2098-01-03"
    rb.keep_exported_scores(root)
    assert not (root / rb.EXPORTED_SCORES).exists()
    os.utime(root / "scores.json", (at - 2 * 86400, at - 2 * 86400))
    assert rb.scored_here(root) == ""
    # a run archived here is no import: nothing kept, nothing said
    mine = _tree(world["live"] / OTHER, season=OTHER)
    assert rb.scored_here(mine) == "" and rb.imported_facts(mine) == {}
    retro.finalize_season(mine, OTHER, force=True)
    assert not (mine / rb.EXPORTED_SCORES).exists()
    assert not (mine / rb.IMPORTED_MARK).exists()


def test_a_run_archived_here_still_follows_the_truth(world, truth_at):
    root = _tree(retro.archive_dir(world["live"], SEASON, STAMP))
    assert RP._results_pending(root) == ""
    truth_at(3600)
    assert RP._results_pending(root) == "scores stale"
    assert not retro.scores_current(root)


# --------------------------------------- one tree's figures, facts, names

def test_a_replay_run_here_is_the_page_and_the_seal_has_its_own(world):
    """A shorter replay run here beside a fuller sealed record: the page's
    weeks, settings and names are the replay's, with a way to the record,
    whose page shows its own."""
    seal = _tree(world["reseal"] / SEASON)
    live = _tree(world["live"] / SEASON, oracle="meta")
    retro.delete_tree(live / "weeks" / W2)
    retro.write_meta(live, {**retro.read_meta(live), "status": "stopped",
                            "elapsed_s": 60.0})
    meta = retro.read_meta(live)
    meta["settings"]["particles"] = 777
    retro.write_meta(live, meta)
    retro.finalize_season(live, SEASON, force=True)
    ui_shared._invalidate_scans()
    mine = _page(SEASON)
    assert f"<h2>{ORACLE}</h2>" in _text(mine) and "777 particles" in mine
    assert "stopped before the last week" in mine
    assert f'<a href="/retro/{SEASON}?archive=sealed">Open the sealed' in mine
    theirs = _page(SEASON, "?archive=sealed")
    assert f"<h2>{FILTER}</h2>" in _text(theirs)
    assert "777 particles" not in theirs
    assert "stopped before the last week" not in theirs
    assert 'id="sealed-banner"' in theirs
    assert f'<a href="/retro/{SEASON}">Open the live' in theirs
    # a run kept beside a season with no replay of its own has none to open
    stamp = "20980204T101500Z"
    retro.archive_run(live.parent, SEASON, stamp=stamp)
    ui_shared._invalidate_scans()
    kept = _page(SEASON, f"?archive={stamp}")
    assert 'id="archived-banner"' in kept and "Open the live" not in kept
    retro.archive_dir(live.parent, SEASON, stamp).rename(live)
    ui_shared._invalidate_scans()
    assert 'const ARCHIVE = "sealed";' in theirs
    pb = client.get(f"/api/retro/{SEASON}/playback/{W2}?archive=sealed")
    assert pb.status_code == 200
    assert client.get(
        f"/api/retro/{SEASON}/playback/{W2}").status_code == 404
    # it cannot be deleted or scored there
    assert "sealed validation record" in R._rescore_refusal(
        seal, SEASON, "sealed")[0]
    client.post(f"/retro/{SEASON}/archive/sealed/delete",
                data={"confirm": SEASON}, follow_redirects=False)
    assert "Not deleted" in ui_state._status["flash"]
    assert (seal / "weeks" / W2).is_dir()
    ui_state._status["flash"] = ""


def test_a_sealed_page_never_wears_the_live_replays_facts(world):
    """A replay stopped before its first week: the page still shows the
    sealed record, under the record's own settings and state."""
    _tree(world["reseal"] / SEASON)
    live = world["live"] / SEASON
    live.mkdir()
    retro.write_meta(live, {"season": SEASON, "status": "stopped",
                            "total_weeks": 2, "elapsed_s": 60.0,
                            "settings": {"season": SEASON, "engine": "pf",
                                         "particles": 777,
                                         "locations": ["Ohio"]}})
    ui_shared._invalidate_scans()
    html = _page(SEASON)
    assert f"<h2>{FILTER}</h2>" in _text(html)
    assert "777 particles" not in html
    assert "stopped before the last week" not in html
    # nor does its card, which still offers the replay's Resume
    prog = RS._retro_progress(SEASON)
    assert prog["sealed"] and prog["done"] == 2
    assert ("particles", "777") not in prog["settings"]
    assert prog["elapsed_s"] != 60.0
    card = client.get("/retro").text
    assert 'class="resume-run"' in card


def test_a_file_made_of_the_sealed_record_is_never_the_replays(world):
    """Both trees of a season hold the same weeks and file names: each
    page exports and reports its own, under a name that says which."""
    _tree(world["reseal"] / SEASON)
    live = _tree(world["live"] / SEASON)
    retro.finalize_season(live, SEASON, force=True)
    ui_shared._invalidate_scans()
    mine = R._export_bundle(SEASON, "")
    theirs = R._export_bundle(SEASON, "sealed")
    assert mine != theirs
    assert [rb.inspect_bundle(p)["source"] for p in (mine, theirs)] == [
        "live", "sealed"]
    # each is offered again, not made twice
    assert R._export_bundle(SEASON, "") == mine
    assert R._export_bundle(SEASON, "sealed") == theirs
    # with no replay here, the season's own address shows the record: its
    # files are the record's there too
    retro.delete_tree(live)
    ui_shared._invalidate_scans()
    assert R._export_bundle(SEASON, "") == theirs
    name = f"{SEASON}-FluBNF-season-report-sealed.html"
    for q in ("", "?archive=sealed"):
        got = client.get(f"/retro/{SEASON}/report{q}")
        assert name in got.headers["content-disposition"], q
        assert 'id="sealed-banner"' in got.text
        # and the page's own build names the file it will save
        job = client.post(f"/api/retro/{SEASON}/report_job{q}").json()
        until = time.time() + 20
        while job["state"] == "running" and time.time() < until:
            time.sleep(0.05)
            job = client.get(f"/api/retro/{SEASON}/report_status{q}").json()
        assert (job["state"], job["name"]) == ("done", name), q


@pytest.mark.parametrize("source, words", [
    ("live", "the live season"), ("sealed", "the sealed record"),
    ("20981101T120000Z", "an archived run")])
def test_an_imports_banner_names_the_tree_it_was_exported_from(
        world, source, words):
    _imported(world, source=source)
    assert (f"Exported there on 2098-11-30 from {words}."
            in _page(SEASON, f"?archive={STAMP}"))


def test_with_no_sealed_record_its_address_says_so(world):
    _tree(world["live"] / SEASON)
    r = client.get(f"/retro/{SEASON}?archive=sealed", follow_redirects=False)
    assert r.status_code == 303
    assert "no sealed record" in ui_state._status["flash"]
    ui_state._status["flash"] = ""
    assert "archive=sealed" not in _page(SEASON)


def test_a_modified_replay_keeps_its_own_names(world):
    root = _tree(world["live"] / SEASON, oracle="meta")
    meta = retro.read_meta(root)
    meta["settings"]["knobs"] = {"groundhog.trend_sd": 0.3, "oracle.w": 0.25}
    retro.write_meta(root, meta)
    ui_shared._invalidate_scans()
    from app.ui.templating import _names_for_root
    names = _names_for_root(root)
    assert names["analogue"] != "Groundhog" and "(" in names["pf"]
    card = _card(client.get("/retro").text, f'data-season="{SEASON}"')
    for m in ("pf", "analogue"):
        assert f"{names[m]} relWIS" in card
    row = _page(SEASON).split('<div class="rs-settings rt-settings">', 1)[
        1].split("</div>", 1)[0]
    assert f"{names['pf']} + Groundhog<" in row
    # an archived run's row too
    retro.archive_run(world["live"], SEASON, stamp=STAMP)
    ui_shared._invalidate_scans()
    rows = _text(client.get("/retro").text.split('<div class="archrow">')[1])
    assert f"{names['analogue']} relWIS" in rows


# ------------------------------------------------- a card's figures

def test_a_card_says_the_weeks_its_figures_cover_and_their_day(world,
                                                               truth_at):
    root = _tree(world["live"] / SEASON)
    truth_at(-3600)

    def fact():
        card = _card(client.get("/retro").text, f'data-season="{SEASON}"')
        return re.search(r"<dt>Weeks scored</dt><dd>(.*?)</dd>", card)[1]
    assert re.sub("<[^>]*>", "", fact()) == "2"
    day = time.strftime("%Y-%m-%d", time.gmtime())
    truth_at(3600)
    assert re.sub("<[^>]*>", "", fact()) == f"2 as of {day}"
    # a week no cell of which scored is not counted
    df = retro.pd.read_json(root / "scores.json")
    df[df["asof"].astype(str).str[:10] == W1].reset_index(
        drop=True).to_json(root / "scores.json")
    retro._SUMMARY_CACHE.clear()
    assert retro.run_summary(root)["scored_weeks"] == 1
    # a sealed record's scores stand
    _tree(world["reseal"] / OTHER, season=OTHER)
    ui_shared._invalidate_scans()
    assert "as of" not in _card(client.get("/retro").text,
                                f'data-season="{OTHER}"')


# ------------------------------------------------- the cumulative chart

def test_every_line_of_the_cumulative_chart_is_on_one_list_of_weeks():
    from test_design_batch3 import _season
    weeks = ["2098-11-07", "2098-11-14", "2098-11-21", "2098-12-05"]
    late = [(w, 0.8) for w in weeks[2:]]
    full = [(w, 0.9) for w in weeks]

    def places(curves):
        html = _season(curves=curves, curve=curves["pf"])
        svg = html.split('<svg class="cumchart"', 1)[1].split("</svg>", 1)[0]
        out = {}
        for line in svg.split("<polyline")[1:]:
            m = re.search(r'data-model="(\w+)"', line)[1]
            dots = re.findall(r'data-week="([^"]*)" cx="([\d.]+)"', line)
            pts = re.search(r'points="([^"]*)"', line)[1].split()
            assert [p.split(",")[0] for p in pts] == [x for _d, x in dots]
            out[m] = dict(dots)
        ends = re.findall(r'corner">([^<]*)<', svg)
        ticks = re.findall(r'<line x1="([\d.]+)" y1="254"', svg)
        return out, ends, ticks
    # the first model's line is the late one: the axis is still all weeks
    got, ends, ticks = places({"pf": late, "analogue": full})
    assert got["analogue"] == dict(zip(weeks, ("20.0", "223.3", "426.7",
                                               "630.0")))
    assert got["pf"] == {w: got["analogue"][w] for w in weeks[2:]}
    assert ends == [weeks[0], weeks[-1]] and ticks == ["630.0"]
    # lines that start together are where they were
    got, ends, _t = places({"pf": full, "analogue": full})
    assert got["pf"] == got["analogue"] and got["pf"][weeks[1]] == "223.3"

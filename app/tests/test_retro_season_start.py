"""The Retrospective's Season start reaches the replay.

The Retrospective tab's Model settings panel shows a Season start row
(run.season_start). Like the Forecast tab's, it posts under the knob's
older field name, season_start (knobs.LEGACY_FIELDS), and /retro/run
reads it beside particles and replicates: a typed date is checked against
the season's weeks, recorded with the replay and carried in each week's
extra, where retro.run_week reads it. The value the panel's script fills
in by itself (model_settings.js seasonDefault: August 1 of the chosen
season) is the default, so an untouched replay stays the shipped one and
the page does not keep that value as a typed one. A refused date stays on
the form, and the panel says why.
"""
import html
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core import knobs as K                              # noqa: E402
from app.core import retro                                   # noqa: E402
from app.ui import retro_seasons as ui_retro_seasons         # noqa: E402
from app.ui import server as srv                             # noqa: E402
from app.ui import state as ui_state                         # noqa: E402
from app.ui.routes import retro as ui_retro                  # noqa: E402

from test_knobs_panel import _panel_form                     # noqa: E402

client = TestClient(srv.app)
SEASON, W1, W2 = "2098-99", "2098-11-07", "2098-11-14"
AUTO = "2098-08-01"            # the panel script's own fill for SEASON
TYPED = "2098-09-05"
#: a fresh replay must say what the Groundhog does on a newest 0 (no default)
ZA = {"groundhog.zero_anchor": "level"}


@pytest.fixture(autouse=True)
def _isolated():
    status_before = dict(ui_state._status)
    retro_before = dict(ui_retro_seasons._retro_status)
    form_before = dict(ui_retro._last_retro_form)
    yield
    ui_state._status.clear(); ui_state._status.update(status_before)
    ui_retro_seasons._retro_status.clear()
    ui_retro_seasons._retro_status.update(retro_before)
    ui_retro._last_retro_form.clear()
    ui_retro._last_retro_form.update(form_before)


@pytest.fixture
def launched(tmp_path, monkeypatch, pf_engine_ready):
    """A season with two weeks and no worker: what /retro/run would
    start, as (args, kwargs) of _retro_bg."""
    monkeypatch.setattr(ui_retro_seasons, "RETRO_ROOT", tmp_path)
    monkeypatch.setattr(ui_retro_seasons, "RETRO_SEAL", tmp_path / "noseal")
    monkeypatch.setattr(retro, "available_seasons", lambda: [SEASON])
    monkeypatch.setattr(retro, "season_vintages", lambda s: [W1, W2])
    out = []
    monkeypatch.setattr(ui_retro, "_retro_bg",
                        lambda *a, **k: out.append((a, k)))
    ui_state._status["running"] = None
    return out


def _run(**fields):
    body = {"season": SEASON, "locations": "panel6", "engine": "pf",
            "national": "0", "knob.groundhog.zero_anchor": "level", **fields}
    return client.post("/retro/run", data=body, follow_redirects=False)


def _panel_season_start(page: str) -> str:
    return dict(_panel_form(page).fields)["season_start"]


def test_the_retro_panel_posts_season_start_under_its_older_name(launched):
    f = _panel_form(client.get("/retro").text)
    assert "season_start" in {n for n, _ in f.fields}
    assert "knob.run.season_start" not in {n for n, _ in f.fields}


def test_a_typed_season_start_reaches_the_replay(launched):
    r = _run(season_start=TYPED)
    assert r.status_code == 303
    assert len(launched) == 1, ui_state._status.get("flash")
    args, kw = launched[0]
    # recorded with the replay's settings (the resume check reads them)
    want = {**ZA, "run.season_start": TYPED}
    assert args[5]["knobs"] == want
    # and carried in every week's extra, where retro.run_week reads it
    assert kw["week_extra"].__name__.endswith("+knobs@" + K.digest(want))
    extra = kw["week_extra"](W1, 0, [W1])
    assert extra["season_start"] == TYPED
    assert extra["knobs"] == want
    # the page keeps it, marked as a change
    page = client.get("/retro").text
    assert _panel_season_start(page) == TYPED
    assert f"Season start {TYPED}" in page


def test_retro_run_week_fits_from_the_season_start_in_its_extra(
        tmp_path, monkeypatch, launched):
    """retro.run_week builds the week's RunSpec from the extra's season
    start (the Groundhog stands in for the filter: same RunSpec)."""
    _run(season_start=TYPED)
    (args, kw), = launched
    extra = kw["week_extra"](W1, 0, [W1])
    seen = []

    def fake_an(spec, **_kw):
        seen.append(spec.season_start)
        return {"Ohio": {h: {0.5: 5.0} for h in ("0", "1", "2", "3")}}
    monkeypatch.setattr(retro.an_engine, "run", fake_an)
    retro.run_week(tmp_path / "wk", SEASON, W1, ["Ohio"], engine="analogue",
                   extra=extra)
    assert seen == [TYPED]


@pytest.mark.parametrize("posted", [AUTO, "", "  "])
def test_the_filled_in_season_start_is_the_default(launched, posted):
    """The browser posts the box the script filled with every Run: that
    value (or a cleared box) is the default, neither recorded nor in any
    week's extra, and the page does not keep it as typed."""
    r = _run(season_start=posted)
    assert r.status_code == 303
    assert len(launched) == 1, ui_state._status.get("flash")
    args, kw = launched[0]
    assert args[5]["knobs"] == ZA
    assert "season_start" not in kw["week_extra"](W1, 0, [W1])
    page = client.get("/retro").text
    assert _panel_season_start(page) == ""
    assert "Season start " + AUTO not in page


@pytest.mark.parametrize("typed,why", [
    (W1, f"Season start: {W1} is not before the forecast date {W1}"),
    ("2097-07-01", "Season start: 2097-07-01 is not before the forecast "
                   f"date {W1} and within"),
    ("2098-13-01", "Season start: '2098-13-01' is not a date.")])
def test_a_season_start_the_replay_cannot_use_is_refused_and_kept(
        launched, typed, why):
    r = _run(season_start=typed)
    assert r.status_code == 303 and launched == []
    page = html.unescape(client.get("/retro").text)
    said = page.split('id="ms-refused">')[1].split("</div>")[0]
    assert "<strong>Not started.</strong>" in said
    assert why in said
    assert _panel_season_start(page) == typed


def test_the_typed_season_start_and_its_knob_field_are_one_channel(launched):
    """The older name and knob.run.season_start set one knob; two
    different dates are refused, the script's fill yields to a typed
    knob field."""
    _run(season_start="2098-09-12", **{"knob.run.season_start": TYPED})
    assert launched == []
    assert "give one" in str(ui_retro._last_retro_form.get("ms_refused"))
    _run(season_start=AUTO, **{"knob.run.season_start": TYPED})
    (args, _kw), = launched
    assert args[5]["knobs"] == {**ZA, "run.season_start": TYPED}


def test_groundhog_alone_takes_no_season_start(launched):
    """Season start sets the filter's first fitted week (PF only): a
    Groundhog-only replay runs without it, and the form keeps it."""
    _run(engine="analogue", season_start=TYPED)
    (args, kw), = launched
    assert args[5]["knobs"] == ZA
    assert "season_start" not in kw["week_extra"](W1, 0, [W1])
    assert _panel_season_start(client.get("/retro").text) == TYPED


def test_a_replay_with_a_typed_season_start_resumes_from_the_form(
        tmp_path, launched, monkeypatch):
    """A tree replayed with a typed Season start resumes when the form
    asks for it again; the default would mix two configurations."""
    root = tmp_path / SEASON
    (root / "weeks" / W1).mkdir(parents=True)
    retro.write_meta(root, {"season": SEASON, "status": "stopped",
                            "settings": {"season": SEASON, "engine": "pf",
                                         "groundhog_local_pools":
                                             retro.an_engine
                                             .shipped_local_pools(),
                                         "knobs": {**ZA, "run.season_start":
                                                   TYPED}}})
    monkeypatch.setattr(ui_retro_seasons, "_weeks_done", lambda p: 1)
    _run(mode="resume", season_start=AUTO)
    assert launched == []
    assert "other model settings" in ui_state._status.get("flash", "")
    ui_retro_seasons._retro_status.pop(SEASON, None)
    _run(mode="resume", season_start=TYPED)
    (args, _kw), = launched
    assert args[5]["knobs"] == {**ZA, "run.season_start": TYPED}

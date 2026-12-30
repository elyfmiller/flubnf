"""The run-settings block: one shared renderer (app.core.runs.settings_html)
emits a compact two-column dl.kv grid at body size, and every surface (the
forecast card, run page, retro index and season page, both exports)
renders through it.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core.runs import settings_html              # noqa: E402

UI = Path(__file__).resolve().parents[1] / "ui"
NAU = (UI / "static" / "nau.css").read_text()
FORECAST_T = (UI / "templates" / "forecast.html").read_text()
RUN_T = (UI / "templates" / "run.html").read_text()
RETRO_T = (UI / "templates" / "retro.html").read_text()
SEASON_T = (UI / "templates" / "retro_season.html").read_text()

PAIRS = [("forecast date", "2026-01-24"), ("engine", "all"),
         ("locations", "Ohio, US"), ("particles", "10,000")]


# ------------------------------------------------------------ the renderer

def test_renderer_emits_the_two_column_grid():
    html = settings_html(PAIRS)
    assert html.startswith('<div class="hint runsettings">')
    assert "<strong>Run settings</strong>" in html
    assert '<dl class="kv">' in html
    # label/value pairs in order, dt then dd
    assert re.search(r"<dt>forecast date</dt><dd>2026-01-24</dd>", html)
    assert re.search(r"<dt>particles</dt><dd>10,000</dd>", html)
    # the old one-line prose rendering is gone
    assert " · " not in html
    assert "Run settings:" not in html


def test_renderer_escapes_values_and_keeps_the_contracts():
    html = settings_html([("locations", '<b>&"x')], title="Settings",
                         cls="sub", el_id="rs")
    assert "&lt;b&gt;&amp;&quot;x" in html
    assert "<b>&" not in html
    # any caller-supplied class keeps the runsettings hook the grid styles
    # hang from, and the el_id survives
    assert 'class="sub runsettings"' in html
    assert 'id="rs"' in html
    # empty input still renders nothing at all
    assert settings_html([]) == ""
    assert settings_html([("a", ""), ("b", None)]) == ""


# ------------------------------------------------------------- the styles

def test_stylesheet_carries_the_grid_at_body_size():
    joined = " ".join(NAU.split())
    assert ".runsettings .kv{display:grid;" in joined
    assert "grid-template-columns:max-content max-content;" in joined
    # natural width, never page-wide
    assert "width:max-content" in joined.split(".runsettings .kv{")[1] \
        .split("}")[0]
    # standard body size, not the small print the hint class would give
    assert "font-size:var(--fs-body)" in joined.split(".runsettings .kv{")[1] \
        .split("}")[0]
    assert ".runsettings .kv dt{color:var(--mut)}" in joined
    # the weekly report restates the grid (the season report inlines
    # nau.css itself)
    for mod in ("report_v2",):
        src = (Path(__file__).resolve().parents[1] / "core"
               / f"{mod}.py").read_text()
        assert ".runsettings .kv" in src, mod


# ---------------------------------------------------------- the surfaces

def test_every_surface_renders_through_the_shared_renderer():
    # forecast running card AND latest-run card, run page (settings +
    # versions), retro index season cards, retro season page (live replay
    # + finished record)
    assert "settings_html(status.settings)" in FORECAST_T
    assert "settings_html(r.settings)" in FORECAST_T
    assert 'settings_html(settings, title="")' in RUN_T
    # the versions in a closed, remembered fold under the settings
    assert '{% set produced = settings_html(versions, title="") %}' in RUN_T
    assert ('{% call tips.fold("Software versions", id="run-versions", '
            'remember=True,') in RUN_T
    assert "settings_html(s.settings)" in RETRO_T
    # the live replay uses the shared renderer; the finished record shows
    # every pair in plain sight, one row of facts with no tip behind it
    # (test_season_run_marks renders it)
    assert SEASON_T.count("settings_html(prog.settings)") == 1
    # (the shown tree's own, never those of a replay going on beside it)
    assert "settings_line(line_settings)" in SEASON_T
    assert 'tips.tip("rs-settings"' not in SEASON_T


def test_forecast_poll_fallback_builds_the_same_markup():
    """The running card can render before the spec exists; the poll fills
    it in client-side with exactly the shared renderer's markup, values
    escaped (they include location names)."""
    seg = FORECAST_T.split("runsettings'", 1)[0]
    assert '<div class="hint runsettings"><strong>Run settings</strong>' \
        in FORECAST_T
    assert "'<dt>'+esc(p[0])+'</dt><dd>'+esc(p[1])+'</dd>'" in FORECAST_T
    assert "replace(/</g,'&lt;')" in FORECAST_T
    # the old prose fallback is gone
    assert "join(' · ')" not in FORECAST_T
    assert seg is not None

"""The Data page's read-only views (freshness panel, latest-vintage preview,
vintage browser), served from cached scans of immutable vintage files."""
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core import data as data_mod                # noqa: E402
from app.ui import server as srv                     # noqa: E402
from app.ui.routes import data as ui_data            # noqa: E402
from app.ui import shared as ui_shared               # noqa: E402

client = TestClient(srv.app)

NAU = (Path(__file__).resolve().parents[1]
       / "ui" / "static" / "nau.css").read_text()

V1, V2 = "2098-01-03", "2098-01-10"


def _write_vintage(root: Path, date: str, rows) -> None:
    p = root / f"target-hospital-admissions_{date}.csv"
    lines = ["date,location,location_name,value,weekly_rate"]
    lines += [f"{d},{f},{n},{v},0.0" for d, f, n, v in rows]
    p.write_text("\n".join(lines) + "\n")


@pytest.fixture()
def archive(tmp_path, monkeypatch):
    """Two vintages: the newer one adds a week and revises a value, exactly
    the situation the browser exists to show."""
    _write_vintage(tmp_path, V1, [
        ("2097-12-20", "39", "Ohio", 100), ("2097-12-27", "39", "Ohio", 140),
        ("2097-12-20", "49", "Utah", 8), ("2097-12-27", "49", "Utah", 11),
        ("2097-12-20", "US", "US", 900), ("2097-12-27", "US", "US", 1300),
        ("2097-12-27", "56", "Wyoming", ""),        # unreported: dropped
    ])
    _write_vintage(tmp_path, V2, [
        ("2097-12-20", "39", "Ohio", 100), ("2097-12-27", "39", "Ohio", 155),
        ("2098-01-03", "39", "Ohio", 190),
        ("2097-12-20", "49", "Utah", 8), ("2097-12-27", "49", "Utah", 11),
        ("2098-01-03", "49", "Utah", 15),
        ("2097-12-20", "US", "US", 900), ("2097-12-27", "US", "US", 1350),
        ("2098-01-03", "US", "US", 1600),
    ])
    monkeypatch.setattr(data_mod, "ARCHIVE", tmp_path)
    # the archive's clone is there (the page says so when it is not)
    monkeypatch.setattr(data_mod, "HUB", tmp_path)
    (tmp_path / "auxiliary-data").mkdir(exist_ok=True)
    ui_shared._invalidate_scans()
    yield tmp_path
    ui_shared._invalidate_scans()      # answers for this root must not outlive it


def test_freshness_panel_states_the_latest_vintages_own_numbers(archive):
    html = client.get("/data").text
    # the Archive card's tiles: one labelled value per fact
    assert ('<dt>Latest vintage</dt><dd><span class="uk-stat-v" '
            f'id="latest-vintage"><span class="dt-nw">{V2}</span></span>'
            ) in html
    joined = " ".join(html.split())
    # V2's own numbers: jurisdictions, reported rows, newest week
    assert ('<dt>Locations</dt><dd><span class="uk-stat-v" '
            'id="latest-locs">3</span>') in joined
    assert ('<dt>Rows</dt><dd><span class="uk-stat-v" id="latest-rows">9'
            '</span>') in joined
    assert ('<dt>Covers through</dt><dd><span class="uk-stat-v" '
            'id="latest-newest"><span class="dt-nw">2098-01-03</span>'
            ) in joined
    assert ('<dt>Vintages</dt><dd><span class="uk-stat-v" id="n-vintages">'
            '2</span></dd>') in joined
    # one badge per check, unchecked until the button is pressed
    assert ('<span class="uk-badge uk-badge--neutral" id="hub-pill" '
            'data-state="neutral">') in html
    assert html.split('id="hub-pill"')[1].split("</span></span>")[0] \
        .endswith('<span class="uk-badge-t">not checked')
    # the comparators row says what it is for
    assert "<dt>Scored against<" in html


def test_default_preview_is_the_latest_vintage(archive):
    html = client.get("/data").text
    # both vintages are offered; the latest is selected
    assert f"<option selected>{V2}</option>" in html.replace(' selected>',
                                                             ' selected>')
    assert V1 in html
    # US leads the location order
    joined = " ".join(html.split())
    assert joined.index(">US</option>") < joined.index(">Ohio</option>")
    # the vintage chart uses the forecast tab's plotly framework: sized like
    # its data panel, series as data, theme tokens resolved per draw and
    # redrawn on themechange
    assert '<script src="/static/plotly.min.js"></script>' in html
    assert '<div id="vintageplot" style="min-height:380px"></div>' in html
    assert "const VSERIES = {" in html
    assert '"dates":' in html and '"values":' in html
    assert "FluCharts.react(el,traces," in html   # Plotly.react + week ticks
    assert "css('--gold')" in html and "css('--card')" in html
    assert "addEventListener('themechange',()=>drawVintage())" in html
    assert "addEventListener('fontsizechange',()=>drawVintage())" in html
    # the old sparkline is gone
    assert "polyline" not in html


def test_vintage_chart_carries_the_season_mode_pair(archive):
    """The vintage browser's full-series / season-over-season toggle follows
    the forecast panel's conventions (aria-pressed quiet buttons, shared
    season palette, server month ticks, real per-season dates); full series
    is the default."""
    html = client.get("/data?loc=Ohio").text
    # the mode pair, above the chart, full series pressed by default
    assert 'id="vb-mode-raw" aria-pressed="false"' in html
    assert 'id="vb-mode-season" aria-pressed="false"' in html
    assert "drawVintage('raw');" in html              # the default draw
    assert html.index('id="vb-mode-raw"') < html.index('id="vintageplot"')
    # the switcher states its state exactly as the forecast panel's does
    assert "b.classList.toggle('gold', VMODE===m)" in html
    assert "b.setAttribute('aria-pressed', String(VMODE===m))" in html
    # season conventions: the shared palette tokens with the audited
    # fallback literals, newest season on the gold accent
    assert "const SCOLORS = [" in html
    assert "css('--season-' + ((i % SCOLORS.length) + 1))" in html
    assert "css('--gold')||SCOLORS[0]" in html
    # month ticks from the one server-side offset list
    assert "const SEASON_MONTHS = [" in html
    assert "L.xaxis.tickvals=SEASON_MONTHS.map(m=>m[1])" in html
    assert "L.xaxis.ticktext=SEASON_MONTHS.map(m=>m[0])" in html
    # per-season hover with real dates, never UTC-shifted Date parses
    assert "customdata:by[k].d" in html
    assert "%{customdata}" in html
    assert "ds.slice(0,10).split('-')" in html


def test_location_preview_shows_series_table_newest_first(archive):
    html = client.get("/data?loc=Ohio").text
    joined = " ".join(html.split())
    # newest week first in the recent-weeks table
    assert joined.index("2098-01-03") < joined.index("2097-12-27")
    assert "190" in html                              # Ohio's newest value
    # the series' own numbers, labelled beside the chart's toggle
    assert ('<dt>Peak</dt><dd><span class="uk-stat-v" id="vb-peak">190'
            '</span> <span class="uk-stat-u">admissions</span>') in joined
    assert ('<dt>Reported weeks</dt><dd><span class="uk-stat-v" id="vb-n">'
            '3</span>') in joined


def test_vintage_browser_shows_what_that_week_knew(archive):
    html = client.get(f"/data?vintage={V1}&loc=Ohio").text
    joined = " ".join(html.split())
    # the older vintage: no 2098-01-03 data row, and the UNREVISED value
    assert ('<dt>Source</dt><dd><span class="uk-stat-v" id="vb-source">'
            'hub archive</span>') in joined
    assert ('<dt>Weeks</dt><dd><span class="uk-stat-v" id="vb-weeks">'
            '<span class="dt-nw">2097-12-20</span> to <span class="dt-nw">'
            '2097-12-27</span>') in joined
    assert ">140<" in html                            # what V1 knew for Ohio
    assert ">155<" not in html and ">190<" not in html   # V2's revisions
    # Wyoming's unreported row was dropped, so V1 covers 3 jurisdictions
    assert ('<dt>Locations</dt><dd><span class="uk-stat-v" '
            'id="vb-locs">3</span>') in joined


def test_recent_weeks_reads_as_a_compact_instrument(archive):
    """The recent-weeks table keeps a compact width with right-set numbers
    and sits beside the chart at desktop widths."""
    html = client.get("/data?loc=Ohio").text
    # chart and table share the two-column layout
    assert 'class="vintagecols"' in html
    assert html.index('class="vintagecols"') < html.index('id="vintageplot"')
    # the table is compact (width:auto), header and values right-aligned
    assert '<table class="compact">' in html
    assert '<th class="num">admissions</th>' in html
    assert '<td class="num">' in html
    # the page-wide table wrapper is gone from the vintage browser
    assert '<div style="overflow-x:auto"><table>' not in html
    # the stylesheet carries the rules the classes rely on
    assert "table.compact{width:auto}" in " ".join(NAU.split())
    assert ".vintagecols{display:grid" in " ".join(NAU.split())
    assert "@media(max-width:900px){.vintagecols{grid-template-columns:1fr}}" \
        in " ".join(NAU.split())
    # the caption wraps at the instrument's width, not the card's
    assert ".vintagetable p.hint{max-width:24ch}" in " ".join(NAU.split())


def test_no_series_still_says_so_in_words(archive):
    # Wyoming's only row was unreported: the fallback note shows and the
    # fallback location's real series renders
    html = client.get(f"/data?vintage={V1}&loc=Wyoming").text
    joined = " ".join(html.split())
    assert "not in the" in joined and "showing US" in joined
    assert 'class="vintagecols"' in html          # the fallback's series


def test_bad_selections_fall_back_with_a_note_never_an_error(archive):
    r = client.get("/data?vintage=1999-01-01&loc=Nowhere")
    assert r.status_code == 200
    assert "No archived vintage for 1999-01-01" in r.text
    assert "not in the" in r.text                     # unknown location note
    # and the traversal-shaped inputs are refused by the same fallback
    assert client.get("/data?vintage=..%2F..&loc=x").status_code == 200


def test_data_page_stays_read_only(archive):
    """The only POST forms are the two hub controls on FluSight's page and
    the dataset upload on your data's; the browser and preview are pure
    GET."""
    own = client.get("/data?tab=own").text
    assert own.count('method="post"') == 1
    assert 'action="/data/datasets#datasets"' in own
    html = client.get("/data").text
    assert html.count('method="post"') == 2
    assert 'action="/freshness"' in html and 'action="/data/pull"' in html
    assert 'method="get" action="/data"' in html
    # the browser's heading says the card changes nothing, in quiet words
    vb = html.split('<h2 id="h-vb">Vintage browser</h2>', 1)[-1] \
        .split("</div>", 1)[0]
    assert (vb.startswith('<span class="uk-badge uk-badge--neutral" '
                          'data-state="neutral">')
            and vb.endswith('<span class="uk-badge-t">read-only</span></span>'))


def test_vintage_scans_are_ttl_cached():
    """The heavy per-vintage scans carry a long TTL (the files are
    immutable) and register with the shared invalidation."""
    for fn in (ui_data._vintage_summary, ui_data._vintage_locations,
               ui_data._vintage_series):
        assert hasattr(fn, "cache_clear")
        assert fn.ttl_s >= 60

"""Retrospective season player: the template renders the controls, both
views and the stats table; the shared player.js plus the page JS read only
playback-contract fields."""
import re
import sys
from pathlib import Path

from markupsafe import escape

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core import us_national                    # noqa: E402
from app.ui.server import templates                 # noqa: E402

PLAYER_JS = (Path(__file__).resolve().parents[1] / "ui" / "static"
             / "player.js").read_text(encoding="utf-8")

#: the server's resolved US answer, here the sum-of-states FALLBACK, which
#: must be labelled as a fallback
US_AGG = us_national.UsNational(
    us_national.AGGREGATED,
    scores={"pf": 0.9, "analogue": 1.05, "ensemble": 0.92},
    cells={"pf": 96, "analogue": 96, "ensemble": 96},
    n_states=52).as_dict()

CONTEXT = dict(
    active="Retrospective", season="2098-99",
    heads={"ensemble": 0.9},
    curve=[("2098-11-07", 0.95), ("2098-11-14", 0.9)],
    states=[{"name": "Ohio", "pf": 0.9, "analogue": 1.1, "ensemble": 0.95}],
    weeks=["2098-11-07", "2098-11-14"], week="2098-11-14",
    map_html="<div id='usmap-wrap'></div>",
    official_catalog=["FluSight-baseline"],
    us=US_AGG, us_row=US_AGG,
    pooled_note=us_national.POOLED_SCOPE_NOTE,
    n_weeks=2, score_error="")


def _render():
    return templates.env.get_template("retro_season.html").render(**CONTEXT)


def test_player_controls_present():
    html = _render()
    # player bar: prev / play-pause / next, speed select, scrubber
    for marker in ('id="pb-prev"', 'id="pb-play"', 'id="pb-next"',
                   'id="pb-speed"', 'id="pb-scrub"', 'id="pb-week"'):
        assert marker in html, marker
    for speed in ('value="500"', 'value="1000"', 'value="2000"'):
        assert speed in html, speed
    # scrubber bound to the week list: max = n-1, initial = index of week
    assert 'max="1"' in html and 'value="1"' in html
    # the page loads the shared player and hands it the live host config
    assert '<script src="/static/player.js"></script>' in html
    assert "FluBNFPlayer.init" in html
    # keyboard stepping lives in the shared player
    assert "ArrowLeft" in PLAYER_JS and "ArrowRight" in PLAYER_JS
    # view tabs and both views
    for marker in ('id="tab-map"', 'id="tab-fc"', 'id="view-map"',
                   'id="view-fc"', "Categorical forecast", "Forecast detail"):
        assert marker in html, marker
    # forecast detail: location select, model toggles, plot, US labeling
    for marker in ('id="fd-loc"', 'id="fd-models"', 'id="fd-plot"'):
        assert marker in html, marker
    # the US entry text follows the resolved provenance (all three states
    # spelled out in the player); fallbacks never read as fitted
    assert """'<option value="US">' + usLabel(cfg.us) + '</option>'""" \
        in PLAYER_JS
    assert "US (official models only)" in PLAYER_JS       # officials only
    assert "US national (fitted)" in PLAYER_JS            # a real US fit
    assert "US national (sum of states)" in PLAYER_JS     # the aggregate
    # the host resolves the provenance and hands it to the player, which
    # is how the page can label a fitted US differently from a fallback
    assert "us: {" in html
    assert "US national (sum of 52 states)" in html
    # official models are toggleable alongside ours
    assert "FluSight-baseline" in PLAYER_JS
    assert "FluSight-ensemble" in PLAYER_JS
    # live stats table and the baseline note
    assert 'id="pb-stats"' in html
    assert "beats the CDC FluSight baseline" in html
    # plotly config consistent across hosts, plus scroll zoom and
    # double-click reset
    assert "displaylogo: false" in PLAYER_JS
    assert "scrollZoom: true" in PLAYER_JS
    assert "doubleClick: 'reset'" in PLAYER_JS
    # the server-rendered map for the initial week is embedded
    assert "usmap-wrap" in html


def test_js_reads_only_contract_fields():
    html = _render()
    # the playback endpoint path matches the contract exactly
    assert "/api/retro/" in html and "/playback/" in html
    # every `pl.` field is a top-level contract key (page and player checked
    # together as one JS surface)
    both = html + PLAYER_JS
    contract = {"asof", "locations", "truth", "seen", "models", "official",
                "stats", "us_step", "no_round"}
    fields = set(re.findall(r"\bpl\.(\w+)", both))
    assert fields, "expected the player JS to read payload fields via pl.*"
    assert fields <= contract, fields - contract
    # stats entries are read only through the contract's keys
    # (playback.STATS_FIELDS, plus "debug")
    from app.core import playback
    stat_fields = set(re.findall(r"\bst\.(\w+)", both))
    assert stat_fields <= set(playback.STATS_FIELDS) | {"debug"}, stat_fields
    assert {"week_rel", "cum_rel"} <= stat_fields
    # our members and the officials all appear as model handles
    for m in ("ensemble", "pf", "analogue", "pf2s",
              "FluSight-baseline", "FluSight-ensemble"):
        assert m in both, m


def test_template_renders_shared_playback_state():
    html = _render()
    # one shared week list drives both views and the stats table
    assert 'const WEEKS = ["2098-11-07", "2098-11-14"]' in html
    assert 'const SEASON = "2098-99"' in html
    # graceful loading and unavailable states are wired in
    assert "unavailable" in html and "loading" in html
    # the live host feeds the player the fetch-backed payload getter and
    # keeps the map view and error text on its side of the config
    for marker in ("getPayload: ensurePayload", "payloadError:",
                   "isCached:", "detailVisible:", "onSeek:", "preload:"):
        assert marker in html, marker


def test_us_entry_names_its_provenance_and_flags_the_fallback():
    """Every US surface says whether it is a fitted forecast or the
    sum-of-states aggregate; a fallback is visibly a fallback."""
    # the aggregated case: tile, row and player entry carry the fallback
    # wording, and the pooled scope is stated
    fallback_claim = "the scores for this season hold no scored US fit"
    html = _render()
    assert "US (aggregated)" in html                 # tile and table row
    assert "US national (sum of 52 states)" in html  # the player entry
    assert fallback_claim in html
    assert "not a fitted national forecast" in html
    assert "never joins the pooled average" in html
    assert "US (fitted)" not in html

    # the fitted case: the same surfaces, no fallback claim anywhere
    fit = us_national.UsNational(
        us_national.FITTED,
        scores={"pf": 0.8, "analogue": 1.0, "ensemble": 0.85},
        cells={"pf": 96, "analogue": 96, "ensemble": 96},
        n_states=52).as_dict()
    ctx = dict(CONTEXT, us=fit, us_row=fit)
    html2 = templates.env.get_template("retro_season.html").render(**ctx)
    assert "US (fitted)" in html2
    assert "US national (fitted)" in html2           # the player entry
    assert fallback_claim not in html2
    assert "not a fitted national forecast" not in html2
    assert "US (aggregated)" not in html2
    # even fitted, US stays out of the pooled headline, and says so
    assert "never joins the pooled average" in html2

    # the officials-only case: no scores, so no tile and no row, and the
    # player entry says the officials are all there is
    off = us_national.UsNational(us_national.OFFICIALS_ONLY).as_dict()
    ctx = dict(CONTEXT, us=off, us_row=None)
    html3 = templates.env.get_template("retro_season.html").render(**ctx)
    assert "US (official models only)" in html3
    assert "US (aggregated)" not in html3
    assert "US (fitted)" not in html3


def test_template_passes_season_official_catalog():
    # the server-computed season catalog reaches the player before playback
    # starts, driving the two-tier official toggles
    html = _render()
    assert 'seasonOfficials: ["FluSight-baseline"]' in html
    # render sites that predate the catalog (and any error path that omits
    # it) degrade to an empty list, never a template crash
    ctx = {k: v for k, v in CONTEXT.items() if k != "official_catalog"}
    html2 = templates.env.get_template("retro_season.html").render(**ctx)
    assert "seasonOfficials: []" in html2


def test_template_passes_the_seasons_locations():
    # every location some stored week forecasts reaches the player, so the
    # list is the season's whichever week the page opens on
    html = templates.env.get_template("retro_season.html").render(
        **dict(CONTEXT, season_locations=["Iowa", "Ohio"]))
    assert 'seasonLocations: ["Iowa", "Ohio"]' in html
    # a render site without it (the replaying page's context, a test's)
    # hands over an empty list: the player builds from the payloads
    assert "seasonLocations: []" in _render()


# ------------------------------- live scores and the verdicts' new figures

def _page_i(html):
    """The page's one "i" beside the title: its panel's lines."""
    return html.split('id="tt-rs-page">', 1)[1].split("</div>", 1)[0]


def test_stats_card_hosts_the_players_table_and_switch():
    """The player writes the table head and the scale switch into the
    host's slots; the card's heading is the export's own
    (report_season.LIVE_HEADING). Its explanation and the coverage colors'
    key (LIVE_SCORES_NOTE, and COV_LEGEND, the line the player's covLegend
    writes) are the page's one "i", so the card carries no mark."""
    from app.core import report_season
    html = _render()
    card = html.split('<div class="playstats">', 1)[1].split("</div>\n </div>",
                                                             1)[0]
    assert f"<h2>{report_season.LIVE_HEADING}</h2>" in card
    assert '<div class="pbscale" id="pb-scale"></div>' in card
    # the table scrolls inside its own box, never widening the page
    assert ('<div class="statscroll"><table id="pb-stats" class="pbstats">'
            '<thead></thead>') in card
    assert "uk-tt-btn" not in card and "tipbtn" not in card
    page_i = _page_i(html)
    assert report_season.LIVE_SCORES_NOTE in page_i
    assert f'<span class="pblegend">{report_season.COV_LEGEND}</span>' in page_i
    # the player fills the slots it finds from its default ids; the legend
    # slot is optional, and this page has none
    assert "scale: 'pb-scale', legend: 'pb-legend'" in PLAYER_JS
    assert "if(el.legend) el.legend.innerHTML = covLegend();" in PLAYER_JS
    assert 'id="pb-legend"' not in html
    assert "paintStatsFrame();" in PLAYER_JS


def _figs(detail_cov=True):
    from app.core import relwis
    cov = {"50": 0.43, "80": 0.71, "95": 0.88}
    return relwis.Figures(
        convention=relwis.RATIO_OF_SUMS,
        values={"pf": 0.783, "analogue": 0.651},
        detail={"pf": {"n_cells": 4576, "log_rel": 0.835,
                       "cov": cov if detail_cov else None},
                "analogue": {"n_cells": 4524, "log_rel": None, "cov": None}},
        states=({"name": "Ohio", "pf": 0.9, "analogue": 1.1,
                 "detail": {"pf": {"n_cells": 80, "log_rel": 0.8,
                                   "cov": ({"50": 0.5, "80": 0.8,
                                            "95": 0.62} if detail_cov
                                           else None)},
                            "analogue": {"n_cells": 80, "log_rel": None,
                                         "cov": None}}},))


def _season(**kw):
    ctx = dict(CONTEXT, heads={"pf": 0.783, "analogue": 0.651},
               season_models=["pf", "analogue"], us=None, us_row=None)
    ctx.update(kw)
    ctx["states"] = list(ctx["figs"].states) if "figs" in kw else []
    return templates.env.get_template("retro_season.html").render(**ctx)


def test_verdict_tiles_carry_log_scale_and_coverage():
    html = _season(figs=_figs())
    # the tiles, the chart beside them and the notes under both
    tiles = html.split('<div class="verdict">', 1)[1].split(
        '<div class="card playcard">', 1)[0]
    pf = tiles.split("<h2>Groundhog</h2>", 1)[0]
    # the log-scale figure beside the natural one, in the same ok/bad rule
    # and with its verdict icon (never color alone)
    assert ('<dt>log scale</dt><dd class="ok">0.835<svg class="uk-icon rt-verdict"'
            in pf)
    # coverage as whole percentages, each read against its interval's level
    assert '<dt>coverage 50/80/95%</dt>' in pf
    assert '<span class="cov-low">43%</span>' in pf
    assert '<span class="cov-low">71%</span>' in pf
    assert '<span class="cov-low">88%</span>' in pf
    # the cells scored, in plain sight under the figures
    assert "<dt>cells</dt><dd>4,576</dd>" in pf
    # a member whose scores predate the figures shows none of them, only
    # its cells
    an = tiles.split("<h2>Groundhog</h2>", 1)[1].split("</dl></div></div>", 1)[0]
    assert "log scale" not in an and "coverage" not in an
    assert "<dt>cells</dt><dd>4,524</dd>" in an
    # the verdict names its convention once, in a tag, and carries no mark
    assert '<span class="uk-tag">ratio of sums</span>' in tiles
    assert "tipbtn" not in tiles and "uk-tt-btn" not in tiles
    # what the second lines hold and the coverage colors' key (the
    # player's legend line), once, in the page's "i"
    from app.core import report_season
    page_i = _page_i(html)
    assert f'<span class="pblegend">{report_season.COV_LEGEND}</span>' in page_i
    assert "The log scale scores log(x+1) counts" in page_i
    assert html.count(report_season.COV_LEGEND) == 1


def test_per_state_table_adds_95_coverage_when_the_scores_carry_it():
    html = _season(figs=_figs())
    body = html.split("Per-state scores")[1].split("</table>")[0]
    # two-row head: each member over its relWIS and 95% columns, all
    # sortable, the member named once over its pair
    assert '<table id="sf-table" class="pscov">' in html
    assert body.count('<th colspan="2" scope="colgroup" class="grp g1">') == 2
    for key in ("name", "pf", "pfCov", "analogue", "analogueCov"):
        assert f'data-key="{key}"' in body, key
    assert 'aria-label="Oracle SIHRS 95% coverage"' in body
    # rows carry the coverage the client sorts on; 62% of a 95% interval
    # is too narrow, and a member without the figure prints "n/a"
    assert 'data-pf-cov="0.620000"' in body
    assert 'data-analogue-cov=""' in body
    assert '<td class="num cov-low">62%</td>' in body
    assert '<td class="num hint">n/a</td>' in body
    # the column reads by the coverage colors' key in the page's "i"; the
    # summary names the convention in a tag and carries no mark
    from app.core import report_season
    assert report_season.COV_LEGEND in _page_i(html)
    summary = html.split('<details class="ledgerfold" id="statefold" open>',
                         1)[1].split("</summary>", 1)[0]
    assert '<span class="uk-tag">ratio of sums</span>' in summary
    assert "tipbtn" not in summary


def test_per_state_table_keeps_one_column_per_member_without_coverage():
    html = _season(figs=_figs(detail_cov=False))
    body = html.split("Per-state scores")[1].split("</table>")[0]
    assert 'class="pscov"' not in html
    assert body.count('class="thsort"') == 3
    assert "Cov" not in body and "95%" not in body


def _us_fit(step, weeks=None, pf_filter=None):
    """A fitted US row of the given era (us_national.STEPPED, FILTER,
    MIXED), with the Liu-West filter's own US figure when the weeks carry
    one (addendum A3)."""
    cov = {"50": 0.2, "80": 0.48, "95": 0.7}
    return {"pf_oracle": True, **us_national.UsNational(
        us_national.FITTED,
        scores={"pf": 0.9, "pf_filter": pf_filter, "analogue": 0.58},
        cells={"pf": 96, "pf_filter": 48 if pf_filter else 0,
               "analogue": 96}, n_states=52,
        log_scores={"pf": 0.75, "pf_filter": 0.8 if pf_filter else None,
                    "analogue": None},
        covs={"pf": cov, "pf_filter": cov if pf_filter else None,
              "analogue": None},
        pf_step=step, pf_weeks=weeks or {}).as_dict()}


def _us_page(fit, **kw):
    """The season page with a fitted US row, up to the player's host
    script (whose cfg.us carries the same words as data), whitespace
    flattened; the US tiles by member name and the US table row."""
    html = _season(figs=_figs(), us=fit, us_row=fit,
                   season_models=["pf", "pf_filter", "analogue"], **kw)
    page = " ".join(html.split("// live host for the shared player", 1)[0]
                    .split())

    # the US tiles sit in their own group, named by member alone
    us_group = page.split('<h3 id="rs-g-us">US national</h3>', 1)[1] \
        .split("</section>", 1)[0]

    def tile(name):
        h = f"<h2>{name}</h2>"
        return us_group.split(h, 1)[1].split("</div></div>", 1)[0] \
            if h in us_group else None

    row = page.split('<tr class="usagg"', 1)[1].split("</tr>", 1)[0]
    return page, tile, row


def test_a_filter_era_us_pf_says_it_is_the_filter_alone():
    """Weeks stored before addendum A3 kept US outside the step: under the
    Oracle SIHRS name the fitted US figure is the Liu-West filter without
    it, under the tile's title and in the page's "i", and the filter's own
    US figure does not exist (n/a, the "i" says why)."""
    page, tile, row = _us_page(_us_fit(us_national.FILTER))
    pf = tile("Oracle SIHRS")
    assert f'<p class="rt-tilenote">{us_national.PF_US_SHORT}</p>' in pf
    assert '<dd class="ok">0.750<svg class="uk-icon rt-verdict"' in pf
    assert '<span class="cov-low">20%</span>' in pf
    assert us_national.PF_US_SHORT not in tile("Groundhog")
    assert tile("SIHRS (Liu-West filter)") is None
    # the era's note is a line of the page's "i", after what the fitted
    # row is; the US row has no mark
    note = us_national.PF_US_NOTES[us_national.FILTER]
    page_i = _page_i(page)
    assert (f'<span class="uk-tt-line">{us_national.NOTES[us_national.FITTED]}'
            f' {note}</span>') in page_i
    assert "tipbtn" not in row
    # the US row's coverage joins the table beside its relWIS
    assert 'data-pf-cov="0.700000"' in row
    assert '<td class="num cov-low">70%</td>' in row
    # the filter's own column: n/a, and the "i" says why
    assert 'data-pf_filter=""' in row and 'data-pf_filter-cov=""' in row
    assert str(escape(us_national.PF_FILTER_US_WITHHELD)) in page_i
    # a tree without the step names pf for the filter: nothing to add
    plain, _t, _r = _us_page(
        dict(_us_fit(us_national.FILTER), pf_oracle=False),
        model_name=lambda m: {"pf": "SIHRS (Liu-West filter)",
                              "analogue": "Groundhog"}.get(m, m))
    assert note not in plain
    assert us_national.PF_US_SHORT not in plain


def test_a_stepped_us_pf_adds_nothing_and_the_filter_has_its_own_figure():
    """Every week stored since addendum A3: the US pf carries the step like
    the states, so the tile adds nothing, and the Liu-West filter's own US
    figure is shown beside it, tile and column."""
    page, tile, row = _us_page(_us_fit(us_national.STEPPED, pf_filter=0.85))
    pf = tile("Oracle SIHRS")
    # the group's tag says it is fitted; the tile adds nothing under its title
    assert '<h3 id="rs-g-us">US national</h3><span class="uk-tag">fitted</span>' in page
    assert "rt-tilenote" not in pf
    assert us_national.PF_US_SHORT not in page
    assert us_national.PF_US_SHORT_MIXED not in page
    lw = tile("SIHRS (Liu-West filter)")
    assert lw is not None and "0.850" in lw
    assert '<dd class="ok">0.800<svg' in lw
    assert 'data-pf_filter="0.850000"' in row and 'data-pf_filter-cov="0.700000"' in row
    assert str(escape(us_national.PF_FILTER_US_WITHHELD)) not in page
    # the page's "i" says what the fitted row is and that its Oracle SIHRS
    # figure carries the step, in one line
    note = (f"{us_national.NOTES[us_national.FITTED]} "
            f"{us_national.PF_US_NOTES[us_national.STEPPED]}")
    assert f'<span class="uk-tt-line">{note}</span>' in _page_i(page)


def test_a_mixed_season_says_which_weeks_and_withholds_the_filters_figure():
    """Some weeks stored before addendum A3, some since: the tile says the
    filter alone before A3 and the step since, the note names the weeks,
    and the Liu-West filter's US figure (A3 weeks only) is withheld."""
    weeks = {us_national.FILTER: ["2098-11-07"],
             us_national.STEPPED: ["2098-11-14"]}
    page, tile, row = _us_page(_us_fit(us_national.MIXED, weeks,
                                       pf_filter=0.85))
    assert (f'<p class="rt-tilenote">{us_national.PF_US_SHORT_MIXED}</p>'
            in tile("Oracle SIHRS"))
    assert tile("SIHRS (Liu-West filter)") is None
    assert 'data-pf_filter=""' in row and "0.850" not in row
    assert str(escape(us_national.PF_FILTER_US_WITHHELD)) in _page_i(page)
    assert ("The filter alone: 1 week, 2098-11-07; the Oracle step: 1 "
            "week, 2098-11-14.") in page

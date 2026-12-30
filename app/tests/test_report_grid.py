"""The weekly report's "All locations" pages (app/core/report_grid.py):
every location's forecast at a glance, both models in each panel, last
season's counts over the same weeks, 3 across and 5 down when printed."""
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core import report_grid as G                         # noqa: E402
from app.core import report_v2                                 # noqa: E402

ASOF = "2098-01-03"
COLORS = {"pf": "#1979FF", "analogue": "#FFC72C"}


def _fan(med, spread=0.2, growth=1.1):
    """horizon -> {level: value}, the members' shape (float level keys)."""
    out = {}
    for h in range(4):
        m = med * growth ** (h + 1)
        out[str(h)] = {L: m * (1 + spread * z) for L, z in
                       ((0.025, -1.9), (0.25, -0.7), (0.5, 0),
                        (0.75, 0.7), (0.975, 1.9))}
    return out


def _weeks(end: str, n: int, start_value=10.0):
    e = date.fromisoformat(end)
    return [((e - timedelta(days=7 * (n - 1 - i))).isoformat(),
             start_value + i) for i in range(n)]


def _grid(names=("Ohio", "US", "Alabama"), **kw):
    keys = {"Ohio": "OH", "US": "US", "Alabama": "AL"}
    titles = {"US": "United States"}
    obs = {n: _weeks(ASOF, 14) for n in names}
    hist = {n: _weeks(ASOF, 80, 1.0) for n in names}
    q = kw.get("model_q") or {"pf": {n: _fan(23.0) for n in names},
                               "analogue": {n: _fan(24.0, 0.5)
                                            for n in names}}
    return G.grid_data(ASOF, list(names), keys, titles, obs, q, hist)


def test_the_grid_holds_each_location_us_first_then_by_name():
    g = _grid()
    assert [p["key"] for p in g["panels"]] == ["US", "AL", "OH"]
    assert g["panels"][0]["name"] == "United States"
    assert g["times"] == ["2098-01-10", "2098-01-17", "2098-01-24",
                          "2098-01-31"]
    p = g["panels"][2]
    # the last OBS_WEEKS observed weeks, ending at the as-of
    assert len(p["observed"]) == G.OBS_WEEKS
    assert p["observed"][-1][0] == ASOF
    # both models, each four horizons of [2.5, 25, 50, 75, 97.5]
    assert set(p["models"]) == {"pf", "analogue"}
    for f in p["models"].values():
        assert f["times"] == g["times"] and len(f["q"]) == 4
        assert all(len(r) == 5 and r == sorted(r) for r in f["q"])
    # whole admissions, as the submitted CSV writes them
    assert p["models"]["pf"]["q"][0][2] == 25.0


def test_last_season_is_the_same_weeks_a_year_earlier():
    """52 weeks back (the same weekday), drawn on this season's dates."""
    g = _grid()
    assert g["last_season_label"] == "2096-97"
    ls = g["panels"][2]["last_season"]
    first = g["panels"][2]["observed"][0][0]
    assert ls[0][0] == first and ls[-1][0] == g["times"][-1]
    # each value is the count 364 days before its plotted date
    hist = dict(_weeks(ASOF, 80, 1.0))
    for d, v in ls:
        back = (date.fromisoformat(d) - timedelta(days=364)).isoformat()
        assert hist[back] == v
    assert G.season_label(date(2026, 9, 26)) == "2026-27"
    assert G.season_label(date(2027, 3, 6)) == "2026-27"
    assert G.season_label(date(2025, 10, 4)) == "2025-26"


def test_a_model_without_four_horizons_is_left_out():
    q = {"pf": {"Ohio": {"0": {0.5: 3.0}}},          # one horizon only
         "analogue": {"Ohio": _fan(20.0)}}
    p = _grid(("Ohio",), model_q=q)["panels"][0]
    assert set(p["models"]) == {"analogue"}
    none = _grid(("Ohio",), model_q={"pf": {}, "analogue": {}})["panels"][0]
    assert none["models"] == {}
    assert "no forecast" in G.grid_html({"panels": [none], "asof": ASOF},
                                        COLORS)


def test_flags_name_a_falling_median_and_models_that_disagree():
    obs = [[ASOF, 100.0]]
    ok = {"observed": obs, "models": {
        "pf": {"times": [], "q": [[80, 95, 110, 125, 150]] * 4},
        "analogue": {"times": [], "q": [[60, 90, 115, 140, 200]] * 4}}}
    assert G.flags(ok) == []
    falls = json.loads(json.dumps(ok))
    falls["models"]["pf"]["q"][3] = [50, 70, 80, 90, 120]
    assert [w for w, _ in G.flags(falls)] == ["falls"]
    assert "Oracle SIHRS" in G.flags(falls)[0][1]
    apart = json.loads(json.dumps(ok))
    apart["models"]["analogue"]["q"][3] = [300, 400, 500, 600, 900]
    assert [w for w, _ in G.flags(apart)] == ["disagree"]
    # one model alone cannot disagree; no counts, nothing falls
    assert G.flags({"observed": [], "models": {
        "pf": {"times": [], "q": [[1, 2, 3, 4, 5]] * 4}}}) == []


def test_the_panel_reads_the_submitted_integers():
    """The CSV holds whole admissions (submit._hub_values: np.rint, half
    to even, then monotone); the panel and its flags read the same values.
    On the 2026-10-03 dry run Rhode Island's Oracle h3 median was 2.89 and
    its latest count 3: the file says 3, so nothing falls."""
    import numpy as np
    from app.core.submit import _hub_values
    raw = [0.4, 1.5, 2.5, 2.89, 7.49]
    assert [G._whole(v) for v in raw] == [float(v) for v in
                                          _hub_values(raw)]
    q = {str(h): {0.025: 0.4, 0.25: 1.5, 0.5: 2.89, 0.75: 2.5, 0.975: 7.49}
         for h in range(4)}
    f = G.model_fan(q, ["t"] * 4)
    assert f["q"][3] == [0.0, 2.0, 3.0, 3.0, 7.0]      # monotone after rint
    p = {"observed": [[ASOF, 3.0]], "models": {"pf": f}}
    assert G.flags(p) == []
    assert np.rint(2.5) == G._whole(2.5) == 2.0


def test_the_pages_are_fifteen_panels_three_across():
    """53 locations: four pages of 15, 15, 15 and 8, each headed with the
    legend alone; print CSS makes each a Letter page."""
    names = [f"Place {i:02d}" for i in range(52)] + ["US"]
    keys = {n: ("US" if n == "US" else f"P{i:02d}")
            for i, n in enumerate(names)}
    q = {"pf": {n: _fan(20.0) for n in names},
         "analogue": {n: _fan(20.0, 0.4) for n in names}}
    obs = {n: _weeks(ASOF, 12) for n in names}
    g = G.grid_data(ASOF, names, keys, {"US": "United States"}, obs, q, {})
    html = G.grid_html(g, COLORS, details={"P00", "US"})
    pages = html.split('<div class="gpage">')[1:]
    assert [p.count('<figure class="gpanel"') for p in pages] == \
        [15, 15, 15, 8]
    assert "locations 1 to" not in html
    for p in pages:
        assert "Oracle SIHRS" in p and "Groundhog" in p and "last season" in p
    # a panel title opens the location's detail section where there is one
    assert "showState('st-P00')" in html and "showState('st-US')" in html
    assert "showState('st-P01')" not in html
    # every clip path is the panel's own
    ids = re.findall(r'clipPath id="(gclip\d+)"', html)
    assert len(ids) == 53 == len(set(ids))
    css = G.grid_css()
    assert "@page{size:letter portrait" in css
    assert "repeat(3,minmax(0,1fr))" in css and ".gpage{break-after:page" in css


def test_a_panel_is_plain_one_band_per_model():
    """One shaded band per model (the 95% interval), last season dashed,
    the latest count in full, the flags beside it; no off-scale note or
    mark, and a name is escaped."""
    p = {"key": "XX", "name": "<b>A&B</b>", "observed": [[ASOF, 2515.0]],
         "last_season": [[ASOF, 2000.0], ["2098-01-10", 2100.0]],
         "models": {"analogue": {"times": ["2098-01-10", "2098-01-17",
                                           "2098-01-24", "2098-01-31"],
                                 "q": [[1, 9, 2000, 11, 90000]] * 4}}}
    html = G.grid_html({"panels": [p], "asof": ASOF}, COLORS)
    assert "&lt;b&gt;A&amp;B&lt;/b&gt;" in html and "<b>A&B</b>" not in html
    assert "latest 2,515</span>" in html
    assert html.count("<polygon") == 1               # the 95% band alone
    assert "off scale" not in html
    assert "bands: 95% interval" not in html and "50%" not in html
    assert 'class="g-cont"' not in html
    assert "stroke-dasharray:4 3" in G.grid_css()    # last season, dashed
    # the flags sit in their own group at the right of the caption
    p["observed"] = [[ASOF, 5000.0]]
    assert '<span class="g-flags"><span class="g-flag g-flag--warn"' in G.grid_html(
        {"panels": [p], "asof": ASOF}, COLORS)
    assert "latest 1<" in G._latest({"observed": [[ASOF, 1.0]]})


def test_the_us_panel_sits_large_under_the_map(tmp_path):
    g = _grid()
    side = G.us_feature_html(g, COLORS)
    assert 'class="rp-usfeature"' in side and "United States" in side
    assert "Oracle SIHRS" in side and "last season" in side
    assert G.us_feature_html(_grid(("Ohio",)), COLORS) == ""
    b = {"version": report_v2.BUNDLE_VERSION, "asof": ASOF, "cards": {},
         "details": {}, "national": {}, "grid": g}
    html = report_v2.render_bundle(b, tmp_path / "r.html").read_text(
        encoding="utf-8")
    card = html.split('id="map-anchor"', 1)[1].split('id="all-locations"')[0]
    assert 'class="rp-usfeature"' in card and "rp-mapsplit" not in card
    # under the map and its legends, inside the map's card
    assert card.index('class="rp-legends"') < card.index("rp-usfeature")


def test_the_report_carries_the_pages_and_an_older_bundle_does_not(tmp_path):
    g = _grid()
    b = {"version": report_v2.BUNDLE_VERSION, "asof": ASOF, "cards": {},
         "details": {}, "national": {}, "grid": g}
    html = report_v2.render_bundle(b, tmp_path / "r.html").read_text(
        encoding="utf-8")
    assert 'id="all-locations"' in html and "All locations" in html
    assert "@page{size:letter portrait" in html
    # the pages sit under the map, before the detail sections
    assert html.index('id="map-anchor"') < html.index('id="all-locations"')
    b.pop("grid")
    b["version"] = 7
    old = report_v2.render_bundle(b, tmp_path / "o.html").read_text(
        encoding="utf-8")
    assert 'id="all-locations"' not in old and "@page" not in old


def test_the_weekly_run_writes_the_grid(tmp_path, monkeypatch):
    """Through the real build path: one panel per run location, both
    models where they ran, last season from the newest vintage."""
    from app.tests.test_report_bundle import _synth_run
    from app.ui import state
    vint = tmp_path / "vintage.csv"
    rows = ["date,location,value"] + [
        f"{d},{f},{v}" for f in ("39", "US")
        for d, v in _weeks("2097-02-07", 60, 5.0)]
    vint.write_text("\n".join(rows) + "\n")
    monkeypatch.setattr(state.data_mod, "vintages", lambda: ["2097-12-27"])
    monkeypatch.setattr(state.data_mod, "vintage_path", lambda v: vint)
    _synth_run(tmp_path / "w")
    bundle = json.loads((tmp_path / "w" / report_v2.BUNDLE_NAME).read_text(
        encoding="utf-8"))
    g = bundle["grid"]
    assert [p["key"] for p in g["panels"]] == ["US", "OH"]
    assert g["asof"] == "2098-01-03"
    for p in g["panels"]:
        assert set(p["models"]) == {"pf"}          # the PF-only fixture
        assert p["last_season"], p["key"]
        assert all(d >= p["observed"][0][0] for d, _ in p["last_season"])
    html = (tmp_path / "w" / "report.html").read_text(encoding="utf-8")
    assert 'id="all-locations"' in html


def test_print_keeps_the_key_and_explains_the_flags():
    """Browsers print without background colours by default: the legend
    swatches ask to be printed exactly. Each page head says what the flag
    words mean (a paper copy has no hover)."""
    css = G.grid_css()
    i_rule = css[css.index(".g-key i{"):].split("}", 1)[0]
    assert "print-color-adjust:exact" in i_rule
    assert "-webkit-print-color-adjust:exact" in i_rule
    html = G.grid_html(_grid(), COLORS)
    key = G.flag_key("Jan 31").replace("'", "&#x27;")   # the last target
    assert html.count(key) == 1                           # one page


def test_bands_first_then_medians_and_the_zero_line_draws_whole():
    """Both 95% bands go down before either median, so no band tints the
    other model's line; the clip reaches a little below zero, so a 0
    median or count is not cut in half; a half-way tick reads 7.5."""
    svg, _ = G.panel_svg(_grid()["panels"][2], 0, COLORS)
    polys = [m.start() for m in re.finditer("<polygon", svg)]
    meds = [m.start() for m in re.finditer('stroke-width="1.8"', svg)]
    assert len(polys) == 2 and len(meds) == 2 and max(polys) < min(meds)
    h = float(re.search(r'clipPath id="gclip0"><rect [^>]*height="([\d.]+)"',
                        svg).group(1))
    assert h > G.H - G.MT - G.MB
    assert G._num(7.5) == "7.5" and G._num(15.0) == "15"
    assert G._num(2500.0) == "2.5k"


def test_the_us_panel_carries_no_note():
    """The national panel is the figure and its legend (Ely, 2026-10-07:
    the figures speak for themselves), whatever the run's US era."""
    g = _grid()
    for step in ("stepped", "filter", None):
        g["us_step"] = step
        side = G.us_feature_html(g, COLORS)
        assert "g-usnote" not in side and "Oracle step" not in side


def test_bands_are_filled_in_each_members_colour():
    """Both 95% bands are fills in the member's own colour at one alpha
    (Ely's choice of 2026-10-01; no outline); the median lines take the
    page's --model-* tokens (a light card's Groundhog line is a darker
    gold)."""
    svg, _ = G.panel_svg(_grid()["panels"][2], 0, COLORS)
    bands = re.findall(r'<polygon class="g-band" data-s="\w+" '
                       r'points="[^"]*" style="fill:([^"]+)"/>', svg)
    assert bands == ["#FFC72C", "#1979FF"]          # Groundhog under
    assert "stroke:var(--model-pf, #1979FF)" in svg
    assert "stroke:var(--model-analogue, #FFC72C)" in svg
    assert "dasharray:3 2" not in G.grid_css()
    assert ".g-band{stroke:none;fill-opacity:var(--rp-band-a" in G.grid_css()


def test_flags_falls_in_the_warning_colour_disagree_in_red():
    p = {"key": "XX", "name": "X", "observed": [[ASOF, 100.0]], "models": {
        "pf": {"times": ["2098-01-31"] * 4, "q": [[10, 20, 30, 40, 50]] * 4},
        "analogue": {"times": ["2098-01-31"] * 4,
                     "q": [[300, 400, 500, 600, 900]] * 4}}}
    html = G.grid_html({"panels": [p], "asof": ASOF}, COLORS)
    assert 'g-flag g-flag--warn" title="4-week-ahead median below' in html
    assert 'g-flag g-flag--bad" title="by Jan 31 one model' in html
    assert ".g-flag--warn{color:var(--warn)}" in G.grid_css()
    # no reported data says so; data without a fan is "no forecast"
    assert "no data</span>" in G._flag_spans({"observed": [], "models": {}})
    assert "no forecast</span>" in G._flag_spans(
        {"observed": [[ASOF, 3.0]], "models": {}})


def test_a_flag_is_its_word_in_its_colour_with_no_box():
    """A panel's flag reads as the console's marks do: the word in its
    state's colour and weight, with no outline, pill or fill (its title
    says why)."""
    css = re.sub(r"/\*.*?\*/", "", G.grid_css(), flags=re.S)
    rules = [(sel, body) for sels, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)
             for sel in sels.split(",")
             if re.search(r"\.g-flag(?:--\w+)?(?![\w-])", sel)]
    assert len(rules) >= 4                    # the flag, its two states, print
    for sel, body in rules:
        assert not re.search(
            r"(?:^|;)\s*(?:border|outline|padding|background|box-shadow)"
            r"[\w-]*\s*:", body), (sel, body)
    flag = dict(d.split(":", 1) for d in
                [x.strip() for x in rules[0][1].split(";")] if d)
    assert rules[0][0].strip() == ".g-flag"
    assert flag["color"] == "var(--bad)" and flag["font-weight"] == "650"
    assert flag["cursor"] == "help"


def test_a_clipped_band_runs_off_the_top_without_a_mark():
    """Ely, 2026-10-01 and 2026-10-07: no off-scale note, no arrows."""
    p = {"key": "XX", "name": "X", "observed": [[ASOF, 20.0]],
         "models": {"analogue": {"times": ["2098-01-10", "2098-01-17",
                                           "2098-01-24", "2098-01-31"],
                                 "q": [[1, 9, 20, 30, 900]] * 4}}}
    svg, clipped = G.panel_svg(p, 0, COLORS)
    assert clipped and 'class="g-cont"' not in svg
    assert "continues above the scale" not in svg


def test_the_us_feature_is_wide_and_short_with_panel_sized_text():
    side = G.us_feature_html(_grid(), COLORS)
    assert f'viewBox="0 0 {G.FEATURE_W} {G.FEATURE_H}"' in side
    assert f'font-size="{G.FEATURE_FS}"' in side
    assert G.FEATURE_W / G.FEATURE_H > 3


def test_pages_carry_the_legend_and_the_panels_alone():
    html = G.grid_html(_grid(), COLORS)
    for gone in ("Reference date", "g-foot", "Every location", "g-anchor",
                 "g-lede", "flagged for a closer look"):
        assert gone not in html, gone
    # the flag words' meaning rides the page head's hover
    assert 'class="g-head" title="falls: ' in html
    # each panel keeps its spoken summary with each model's numbers
    assert "Oracle SIHRS median for Jan 31" in html


# ------------------------------------------------ live panels (2026-10-07)

def test_each_panel_goes_live_and_the_legend_switches_series():
    """Ely, 2026-10-07: every panel works like the national chart: hover
    for values, zoom, double-click for the whole band, and the legend keys
    switch a series on or off in every panel (the drawing too, so paper
    follows). The drawing stays for print and for a page without
    plotly.js."""
    g = _grid()
    html = G.grid_html(g, COLORS)
    # every figure names its data; the US panel under the map uses US's
    assert 'id="g-OH" data-key="OH"' in html
    side = G.us_feature_html(g, COLORS)
    assert 'id="g-US-feature" data-key="US"' in side
    # the legend keys are switches, one per series
    for s in ("pf", "analogue", "obs", "last"):
        assert (f'class="g-key" data-s="{s}" role="button" tabindex="0" '
                'aria-pressed="true"') in html, s
    # each drawn series carries its tag, so a switch hides it on paper too
    svg, _ = G.panel_svg(g["panels"][2], 0, COLORS)
    for s in ("pf", "analogue", "obs", "last"):
        assert f'data-s="{s}"' in svg, s
    css = G.grid_css()
    assert 'html.g-off-pf .g-svg [data-s="pf"]' in css
    assert ".g-live > .g-svg{display:none}" in css     # screen only
    assert ".g-plot{display:none!important}" in css     # print keeps SVG
    # the data: each panel's series and the first view's scale, the whole
    # band in frame
    data = G.grid_payload(g)
    oh = data["OH"]
    assert set(oh) == {"o", "ls", "m", "top", "d0", "d1"}
    top, d0, d1, _c = G._scale(g["panels"][2], whole=True)
    assert oh["top"] == top and oh["d0"] == d0.isoformat()
    assert oh["m"]["pf"]["q"] == g["panels"][2]["models"]["pf"]["q"]
    js = G.grid_js(g, COLORS)
    assert 'id="grid-data"' in js and "doubleClick: 'reset+autosize'" in js
    assert "Plotly.restyle" in js and "rpGridOn" in js
    assert G.grid_js({"panels": []}, COLORS) == ""


def test_the_report_carries_the_live_panels(tmp_path):
    from app.core import report_v2
    from app.tests.test_report_design_pass import _render
    html = _render(tmp_path)
    assert 'id="grid-data"' in html and "Plotly.newPlot(div" in html
    # the theme pass leaves the live panels to their own redraw
    assert "if(g.closest&&g.closest('.gpanel')) continue;" in html
    assert report_v2.BUNDLE_VERSION >= 8


# ------------------------------------------- Ely's report notes, 2026-10-28

def _wide(q975=900.0, obs=20.0):
    """A panel whose Groundhog band reaches far above everything else."""
    return {"key": "XX", "name": "X",
            "observed": [["2097-12-20", obs], ["2097-12-27", obs],
                         [ASOF, obs]],
            "models": {"analogue": {"times": ["2098-01-10", "2098-01-17",
                                              "2098-01-24", "2098-01-31"],
                                    "q": [[1, 9, 20, 30, q975]] * 4}}}


def test_the_live_view_starts_with_the_whole_band_and_paper_keeps_the_clip():
    """Wide forecasts open with the median and the whole 95% band in
    frame (the live charts zoom); the printed drawing keeps CLIP_X."""
    p = _wide()
    top_paper, _d0, _d1, clipped = G._scale(p)
    assert clipped and top_paper < 900
    data = G.grid_payload({"panels": [p]})
    assert data["XX"]["top"] >= 900
    assert "whole 95% band in the first" in G.grid_js.__doc__.replace("\n    ", " ")


def test_each_panel_names_its_h3_97_5_over_the_recent_level():
    """Beside the name: horizon 3's 97.5% quantile over the mean of the last
    three reported weeks (flubnf.tailcap's level), one figure per model."""
    p = _wide(q975=170.0, obs=20.0)                 # 8.5x
    rs = G.tail_ratios(p)
    assert set(rs) == {"analogue"}
    x, over, filed = rs["analogue"]
    assert abs(x - 8.5) < 1e-9 and not over and filed is None
    html = G._figure(p, "X", "", 0, COLORS)
    cap = html[html.index("<figcaption>"):html.index("</figcaption>")]
    assert 'class="g-tail"' in cap and "h3 97.5%" in cap
    assert ">8.5\u00d7</span>" in cap and "g-tail-over" not in cap
    assert 'data-s="analogue"' in cap               # the legend switch hides it
    assert "8.5 times the recent level" in G.panel_label(p)
    # one legend line says what the figure is; the flag key no longer does
    assert "h3 97.5%" in G.tail_key("Jan 31")
    assert "h3 97.5%" not in G.flag_key("Jan 31")


def test_over_fifteen_times_reads_red():
    """Red above 15x the level. The figure is the model's own growth, before
    the upper-tail cap (Ely: "I would still like to see the growth
    itself"); a capped run's own line is its cap
    (test_report_red_follows_cap)."""
    at = G.tail_ratios(_wide(q975=15 * 3, obs=3.0))["analogue"]
    assert not at[1] and G._times(at[0]) == "15\u00d7"
    over = G.tail_ratios(_wide(q975=15 * 3 + 1, obs=3.0))["analogue"]
    assert over[1]
    assert "red</span> above 15\u00d7" in G.tail_key("Jan 31")
    assert "before the cap" in G.tail_key("Jan 31", capped=True)
    html = G._figure(_wide(q975=600.0), "X", "", 0, COLORS)
    assert ('<span class="g-tail-over" aria-hidden="true">30\u00d7</span>'
            in html)
    css = G.grid_css()
    assert ".g-tail-over{color:var(--bad)" in css
    assert 'html.g-off-analogue .g-tail [data-s="analogue"]' in css
    # no level, no figure
    assert G._tail(_wide(obs=0.0), COLORS) == ""
    assert G.tail_ratios({"observed": [], "models": {}}) == {}


def test_a_figure_beside_the_red_line_never_reads_against_it():
    """Red is decided on the ratio to two decimals (_above), so a whole
    number that would read as 15x (15.18 red, 14.58 not, in one report) or
    on the wrong side of it gets one decimal, in the token and in its words
    alike, and a second while a red one still reads 15.0. Every other
    figure is as it was."""
    import html
    name = G._SHORT["analogue"]

    def shown(q975):                                # level 50
        p = _wide(q975=q975, obs=50.0)
        x, over, filed = G.tail_ratios(p)["analogue"]
        tail = G._tail(p, COLORS)
        cls = "g-tail-over" if over else "g-tail-own"
        tok = re.search(rf'<span class="{cls}" aria-hidden="true">'
                        r'([^<]+)</span>', tail).group(1)
        words = G.tail_words("analogue", x, over, filed)
        assert f'<span class="uk-sr">{html.escape(words)}</span>' in tail
        return over, tok, words

    over, tok, words = shown(759.0)                 # 15.18x
    assert over and tok == "15.2×"
    assert words == (f"97.5% at h3 = 15.2× the last three weeks' "
                     f"average ({name}), above 15×")
    over, tok, words = shown(729.0)                 # 14.58x
    assert not over and tok == "14.6×"
    assert words == (f"97.5% at h3 = 14.6× the last three weeks' "
                     f"average ({name})")
    # on the line itself, and just above it
    assert shown(750.0)[:2] == (False, "15.0×")
    assert shown(752.0)[:2] == (True, "15.04×")
    # away from the line the whole numbers stay
    assert shown(820.0)[:2] == (True, "16×")   # 16.4x
    assert shown(680.0)[:2] == (False, "14×")  # 13.6x
    assert shown(1200.0)[:2] == (True, "24×")


def test_a_figure_on_the_red_line_is_not_above_it_and_prints_no_float_noise():
    """245 over the level of 16, 16, 17 is 15.000000000000002 in floating
    point (and 245 > 15 x 16.333 holds): a figure on the line is not above
    it, so it is muted with no "above 15x", and no figure prints more than
    two decimals. One that still reads 15.00 at two decimals is on the
    line too; 15.01 is above it."""
    p = _wide(q975=245.0)
    p["observed"] = [["2097-12-20", 16.0], ["2097-12-27", 16.0], [ASOF, 17.0]]
    x, over, filed = G.tail_ratios(p)["analogue"]
    assert x != 15.0 and 245.0 > 15 * (49.0 / 3)    # the noise itself
    assert not over and filed is None
    tail = G._tail(p, COLORS)
    assert '<span class="g-tail-own" aria-hidden="true">15.0×</span>' in tail
    assert "g-tail-over" not in tail and "above" not in tail
    assert "15.00" not in tail
    assert "above" not in G.panel_label(p)
    # within the last decimal of the line (level 50: 750.15 is 15.003x)
    x, over, _ = G.tail_ratios(_wide(q975=750.15, obs=50.0))["analogue"]
    assert x > 15.0 and not over and G._tail_times(x, over) == "15.0×"
    # 750.3 is 15.006x: above, and it reads so
    x, over, _ = G.tail_ratios(_wide(q975=750.3, obs=50.0))["analogue"]
    assert over and G._tail_times(x, over) == "15.01×"
    # never more than two decimals, whatever `over` says
    for x in (15.000000000000002, 15.0001, 15.004, 14.9999):
        for over in (True, False):
            s = G._tail_times(x, over)
            assert len(s[:-1].partition(".")[2]) <= 2, s


# ---------------------- before and after the cap, per location (2026-10-28)

def _filed(tmp_path, panel, model="pf", hub="NAU_PyBNF-OracleSIHRS-modified",
           fips="39", top=None):
    """A panel's fan into its model's submitted CSV (appended, one file
    per model as a run writes), its 97.5% replaced by `top`."""
    from app.core.submit import hub_model_id
    assert hub.startswith(hub_model_id(model))
    d = tmp_path / "submission" / hub
    d.mkdir(parents=True, exist_ok=True)
    f = panel["models"][model]
    rows = ["reference_date,target,horizon,target_end_date,location,"
            "output_type,output_type_id,value"]
    for h, (x, q) in enumerate(zip(f["times"], f["q"])):
        for L, v in zip(G.LEVELS, q):
            if L == 0.975 and top is not None:
                v = top
            rows.append(f"2098-01-10,wk inc flu hosp,{h},{x},{fips},"
                        f"quantile,{L},{v:.0f}")
        rows.append(f"2098-01-10,wk flu hosp rate change,{h},{x},{fips},"
                    "pmf,increase,0.5")
    out = d / f"2098-01-10-{hub}.csv"                # one file per model
    if out.is_file():
        rows = out.read_text().splitlines() + rows[1:]
    out.write_text("\n".join(rows) + "\n")


def test_the_submitted_files_are_read_beside_the_report(tmp_path):
    """What went to the hub comes from the run's own CSVs (a suffixed
    directory too), keyed as the panels are, quantile rows only."""
    g = _grid()
    oh = next(p for p in g["panels"] if p["key"] == "OH")
    _filed(tmp_path, oh, top=30.0)
    sub = G.submitted_fans(tmp_path)
    assert set(sub) == {"pf"} and set(sub["pf"]) == {"OH"}
    assert sub["pf"]["OH"]["2098-01-31"]["0.975"] == 30.0
    assert G.submitted_fans(tmp_path / "nowhere") == {}


def test_a_location_opens_on_its_file_and_keeps_the_models_own(tmp_path):
    """Where the file differs (the cap moved it) the panel carries both:
    it opens on the file and its switch shows the model's own; where it
    does not, nothing changes."""
    g = _grid()
    oh = next(p for p in g["panels"] if p["key"] == "OH")
    al = next(p for p in g["panels"] if p["key"] == "AL")
    _filed(tmp_path, oh, top=30.0)
    _filed(tmp_path, al, fips="01")                     # the same numbers
    g2 = G.attach_submitted(g, G.submitted_fans(tmp_path))
    oh2 = next(p for p in g2["panels"] if p["key"] == "OH")
    al2 = next(p for p in g2["panels"] if p["key"] == "AL")
    assert "submitted" not in al2
    assert oh2["submitted"]["pf"]["q"][3][4] == 30.0
    assert oh2["models"]["pf"]["q"][3][4] == 46.0        # the model's own
    shown = G.shown(oh2)
    assert shown["models"]["pf"]["q"][3][4] == 30.0
    assert shown["before"]["pf"]["q"][3][4] == 46.0
    # no switch on the panel (one report-wide switch): a "cap applied"
    # link, closed; the drawing is the file's
    html = G._figure(oh2, "Ohio", "", 0, COLORS)
    assert "data-ba-key" not in html and ">Before cap<" not in html
    assert 'data-cap-key="OH" aria-expanded="false"' in html
    assert "data-cap-key" not in G._figure(al2, "Alabama", "", 0, COLORS)
    # the figure: the model's own, then the file's
    x, _over, filed = G.tail_ratios(shown)["pf"]
    assert filed is not None and filed < x
    assert "\u2192" in html and "in this run's file" in G.panel_label(shown)
    # the live charts: the file's fans and the model's own view's top
    d = G.grid_payload(g2)
    assert d["OH"]["s"]["pf"]["q"][3][4] == 30.0
    assert d["OH"]["m"]["pf"]["q"][3][4] == 46.0
    assert d["OH"]["topb"] >= 46 and "s" not in d["AL"]
    js = G.grid_js(g2, COLORS)
    assert "addEventListener('rp-ba'" in js and "p.topb" in js


def test_an_older_bundles_rounding_is_not_a_move(tmp_path):
    """An older bundle's grid kept unrounded quantiles (two decimals); a
    file that only rounds them to whole admissions (half to even, or a
    hair either way) is the model's own, so the location carries nothing
    to switch; on a grid in whole admissions one admission is a move."""
    g = _grid()
    oh = next(p for p in g["panels"] if p["key"] == "OH")
    oh["models"]["pf"]["q"] = [[r[0] + .5, r[1] + .4, r[2] - .45, r[3],
                                r[4] + .3] for r in oh["models"]["pf"]["q"]]
    _filed(tmp_path, dict(oh, models={"pf": {
        "times": oh["models"]["pf"]["times"],
        "q": [[float(round(v)) for v in r]
              for r in oh["models"]["pf"]["q"]]}}))
    g2 = G.attach_submitted(g, G.submitted_fans(tmp_path))
    assert not any(p.get("submitted") for p in g2["panels"])
    assert not G.any_capped(g2)                     # no switch, no link
    assert G.cap_parts(next(p for p in g2["panels"] if p["key"] == "OH"),
                       "OH") == ("", "")
    # whole-admission grids compare exactly: one admission at h3 is a move
    g = _grid()
    oh = next(p for p in g["panels"] if p["key"] == "OH")
    f = oh["models"]["pf"]
    q = [list(r) for r in f["q"]]
    q[3][4] -= 1
    _filed(tmp_path / "w", dict(oh, models={"pf": dict(f, q=q)}))
    g2 = G.attach_submitted(g, G.submitted_fans(tmp_path / "w"))
    oh2 = next(p for p in g2["panels"] if p["key"] == "OH")
    assert oh2["submitted"]["pf"]["q"][3][4] == f["q"][3][4] - 1
    assert G.cap_moves(oh2) == [("pf", f["q"][3][4], f["q"][3][4] - 1)]

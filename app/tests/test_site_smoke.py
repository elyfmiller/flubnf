"""The public site built from a small SYNTHETIC tree, so it runs in CI.

test_site_build.py holds the real record to its numbers and skips without
app/state; this module only checks that a build from any tree is a clean
public page: house wording (no en or em dashes, no "--" standing in for
one), nothing about the builder's machine ("not installed", local paths),
and one name for the mechanistic member (a tree replayed by the plain
filter never names the Oracle SIHRS outside Methods, which describes it).
The numbers are invented and asserted on nowhere.
"""
import html as html_mod
import json
import math
import random
import re
import shutil
import subprocess
import sys
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

pd = pytest.importorskip("pandas")
pytest.importorskip("fastapi")       # Methods renders through the console

from app.core import data as data_mod                  # noqa: E402
from app.core import playback, retro, scoring          # noqa: E402
from app.core import site_build as sb                  # noqa: E402
from app.core import site_page                         # noqa: E402

SEASONS = {"2023-24": "2023-12-30", "2024-25": "2025-02-01"}
WEEKS = 4


def _truth(peaks=None):
    from flubnf.settings import load_locations
    loc = load_locations()
    loc = loc[loc.location != "US"]
    n2f = dict(zip(loc.location_name, loc.location.str.zfill(2)))
    pop = dict(zip(loc.location_name, loc.population.astype(float)))
    rng = random.Random(3)
    truth = {}
    for season, peak in (peaks or SEASONS).items():
        pk = pd.Timestamp(peak)
        start = pd.Timestamp(f"{season[:4]}-10-05")
        start += pd.Timedelta(days=(5 - start.weekday()) % 7)
        for name, fips in n2f.items():
            amp = pop[name] / 1e5 * rng.uniform(4, 9)
            for k in range(40):
                d = start + pd.Timedelta(days=7 * k)
                w = (d - pk).days / 7
                truth[(fips, d)] = round(
                    amp * math.exp(-(w / 4.5) ** 2) + pop[name] / 1e6 * 2, 0)
    for d in sorted({k[1] for k in truth}):
        truth[("US", d)] = sum(v for (f, dd), v in truth.items()
                               if dd == d and f != "US")
    return truth, n2f


def _tree(root: Path, season: str, truth, n2f, oracle: bool, pf_on=None,
          status="done", total=WEEKS):
    """One replay of WEEKS weeks. `pf_on`: the locations the filter ran on
    (None: all; (): a Groundhog-only replay)."""
    from flubnf.quantiles import FLUSIGHT_QUANTILES as QL
    rng = random.Random(season)
    y = int(season[:4])
    start = pd.Timestamp(f"{y}-11-02")
    start += pd.Timedelta(days=(5 - start.weekday()) % 7)
    weeks = [(start + pd.Timedelta(days=7 * k)).date().isoformat()
             for k in range(WEEKS)]
    for asof in weeks:
        wd = root / "weeks" / asof
        wd.mkdir(parents=True, exist_ok=True)
        A = pd.Timestamp(asof)
        pf, an = {}, {}
        for name, fips in n2f.items():
            pf[name], an[name] = {}, {}
            for h in range(5):
                at = truth.get((fips, A + pd.Timedelta(days=7 * (h + 1))), 0)
                sd = 0.15 * (h + 1) * max(at, 1)
                pf[name][str(h)] = [max(0.0, rng.gauss(at, sd))
                                    for _ in range(30)]
                if h >= 1:
                    an[name][str(h)] = {str(L): max(0.0, at + (L - .5) * sd)
                                        for L in QL}
        if pf_on is not None:
            pf = {n: q for n, q in pf.items() if n in pf_on}
        (wd / "samples.json").write_text(json.dumps(
            {"asof": asof, "analogue": an, **({"pf": pf} if pf else {})}))
        (wd / "oracle.json").write_text(json.dumps({"applied": oracle}))
    retro.write_meta(root, {"season": season, "status": status,
                            "total_weeks": total, "weeks_completed": WEEKS,
                            # made the September after the season
                            "finished_utc": datetime(y + 1, 9, 9).timestamp(),
                            "settings": {"season": season, "engine": "pf",
                                         "locations": sorted(n2f)}})
    return weeks


class _Text(HTMLParser):
    """Visible text and attribute prose, per tab; code, BNGL and scripts
    are left out (a CLI flag's "--" is not a dash)."""
    SKIP = ("script", "style", "pre", "code")

    def __init__(self):
        super().__init__()
        self.skip = 0
        self.page = "head"
        self.text = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in self.SKIP:
            self.skip += 1
        if a.get("id", "").startswith("p-"):
            self.page = a["id"]
        if tag == "footer":
            self.page = "footer"
        for k in ("content", "title", "aria-label", "alt"):
            if a.get(k) and tag != "link":
                self.text.setdefault(self.page, []).append(a[k])

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.text.setdefault(self.page, []).append(data)


def _pages(html: str) -> dict:
    p = _Text()
    p.feed(html)
    return {k: " ".join(" ".join(v).split()) for k, v in p.text.items()}


def _world(mp, tmp, truth, n2f):
    """The settled truth, a baseline and a hub folder of the test's own."""
    n2f_all = dict(n2f, US="US")
    for mod in (scoring, playback):
        mp.setattr(mod, "load_truth", lambda: (truth, dict(n2f_all)))
        mp.setattr(mod, "_baseline_cells", lambda asof, fips_set, tr: {
            (f, asof, h): max(1.0, 0.2 * tr.get(
                (f, pd.Timestamp(asof) + pd.Timedelta(days=7 * (h + 1))),
                0) + 2)
            for f in fips_set for h in range(4)})
    mp.setattr(playback, "HUB", tmp / "hub")
    mp.setattr(data_mod, "truth_mtime", lambda: 0.0)

    def no_vintage(*_a, **_k):
        raise FileNotFoundError("no vintage")
    mp.setattr(data_mod, "load_vintage", no_vintage)
    mp.setattr(data_mod, "vintage_path", no_vintage)
    mp.setattr(sb, "_newest_run_source", lambda: (None, None, None))


@pytest.fixture(scope="module", params=[False, True],
                ids=["filter-tree", "oracle-tree"])
def site(request, tmp_path_factory):
    oracle = request.param
    mp = pytest.MonkeyPatch()
    truth, n2f = _truth()
    tmp = tmp_path_factory.mktemp("site_smoke")
    _world(mp, tmp, truth, n2f)
    # the builder here has no engine: the page must not say so
    # (the startup warm pass fills VERSIONS in place, so it finishes first)
    from app.ui import server, state
    assert state._WARM_DONE.wait(60)
    for k in sb.ENGINE_KEYS:
        mp.setitem(server.VERSIONS, k, "not installed")
    mp.setitem(server.VERSIONS, "perl", "/usr/bin/perl")

    seasons = {}
    for s in SEASONS:
        root = tmp / "trees" / s
        weeks = _tree(root, s, truth, n2f, oracle)
        seasons[s] = {"root": root, "origin": "lab run", "weeks": weeks}
    out = tmp / "out"
    try:
        res = sb.build(out_dir=out, seasons=seasons)
    finally:
        mp.undo()
    html = (out / sb.PAGE_NAME).read_text(encoding="utf-8")
    payload = json.loads((out / sb.PAYLOAD_NAME).read_text(encoding="utf-8"))
    return oracle, res, html, payload


def test_the_tree_decides_the_mechanistic_name(site):
    oracle, _res, _html, payload = site
    want = sb.PF_LABEL_ORACLE if oracle else sb.PF_LABEL_FILTER
    assert payload["pf_label"] == want
    assert payload["outlook"]["source"]["pf_label"] == want
    assert payload["outlook"]["labels"]["pf"].startswith(want)


def test_the_tree_decides_the_groundhog_name(site):
    """These trees' run records name no Groundhog form, as every record
    from before 2026-10-15: the site prints their Groundhog as the pooled
    form (the season table, the record card, the cumulative charts) and
    says what the shipped one weights."""
    _o, _res, html, payload = site
    assert payload["gh_label"] == sb.GH_LABEL_POOLED
    text = " ".join(_pages(html).values())
    assert f'<th class="n">{sb.GH_LABEL_POOLED}</th>' in html
    assert f"{sb.GH_LABEL_POOLED}, relWIS over 2023-24 and 2024-25" in text
    assert ("The Groundhog column is the pooled form these replays ran; "
            "since 2026-10-15 the shipped Groundhog gives each "
            "jurisdiction's own past weeks half of the donor weight, and "
            "since 2026-10-23 it gives donor weeks of a similar size the "
            "most weight.") \
        in text.replace("&#x27;", "'").replace("&#39;", "'")
    members = json.loads(html.split('data-members="', 1)[1].split('"', 1)[0]
                         .replace("&quot;", '"'))
    assert ["analogue", sb.GH_LABEL_POOLED] == members[1][:2]


def test_gh_label_names_the_form_every_published_tree_ran(tmp_path):
    """Each run record names its form (settings.groundhog_local_pools; no
    key is the pooled form); the plain name only when every season ran the
    shipped one, and the season table's note follows the name."""
    from app.core.engines.analogue import shipped_local_pools

    def tree(name, form=None, key=True):
        settings = {"season": name, "engine": "both"}
        if key:
            settings["groundhog_local_pools"] = form
        retro.write_meta(tmp_path / name, {"season": name,
                                           "settings": settings})
        return {"root": tmp_path / name}

    shipped = shipped_local_pools()
    assert sb.gh_label({"a": tree("a", shipped),
                        "b": tree("b", shipped)}) == sb.GH_LABEL_SHIPPED
    assert sb.gh_label({"c": tree("c", key=False),
                        "d": tree("d", None)}) == sb.GH_LABEL_POOLED
    assert sb.gh_label({"e": tree("e", shipped),
                        "f": tree("f", key=False)}) == sb.GH_LABEL_MIXED
    # trees of the own-state form of 2026-10-15 to 2026-10-23 are named so
    own = {"own_share": 0.5}
    assert sb.gh_label({"g": tree("g", own),
                        "h": tree("h", own)}) == sb.GH_LABEL_OWN
    assert sb.gh_label({"i": tree("i", own),
                        "j": tree("j", shipped)}) == sb.GH_LABEL_MIXED
    for label, says in (
            (sb.GH_LABEL_SHIPPED, None),
            (sb.GH_LABEL_POOLED, "is the pooled form these replays ran"),
            (sb.GH_LABEL_OWN, "is the own-state form these replays ran"),
            (sb.GH_LABEL_MIXED, "comes from more than one form across these replays")):
        out = site_page._season_table({"seasons": [], "pooled": {},
                                       "pf_label": sb.PF_LABEL_ORACLE,
                                       "gh_label": label})
        assert f'<th class="n">{label}</th>' in out
        if says:
            assert says in out
        else:
            assert "pooled form" not in out and "own-state form" not in out
    # a payload from before the key reads as the plain name, as it did
    assert '<th class="n">Groundhog</th>' in site_page._season_table(
        {"seasons": [], "pooled": {}, "pf_label": sb.PF_LABEL_ORACLE})


def test_no_dashes_in_any_visible_text(site):
    _o, _res, html, _payload = site
    for page, text in _pages(html).items():
        for bad in ("–", "—", "--"):
            assert bad not in text, (page, bad,
                                     text[max(0, text.find(bad) - 60):
                                          text.find(bad) + 60])


def test_nothing_about_the_builders_machine(site):
    _o, res, html, payload = site
    assert "not installed" not in html
    assert "/usr/bin" not in html
    assert set(res["engines_missing"]) == set(sb.ENGINE_KEYS)
    assert "perl" not in payload["build"]["versions"]
    assert all(v != "not installed"
               for v in payload["build"]["versions"].values())
    # Methods keeps its stack table, without the builder's Version column
    assert 'class="mt-stack"' in html
    assert "<th>Version</th>" not in html
    assert "Strawberry Perl" not in html
    # the Perl tip's console-only install advice is stripped
    assert "FluBNF.bat installs its own Perl" not in html


def test_a_filter_tree_never_names_the_oracle_sihrs(site):
    oracle, _res, html, _payload = site
    pages = _pages(html)
    outside_methods = " ".join(t for p, t in pages.items()
                               if p != "p-methods")
    if oracle:
        assert "Oracle SIHRS" in outside_methods
    else:
        assert "Oracle SIHRS" not in outside_methods
        assert "SIHRS (Liu-West filter)" in outside_methods


def test_home_carries_the_record_and_the_wording(site):
    _o, _res, html, payload = site
    home = _pages(html)["p-home"]
    assert "Retrospective record" in home
    assert "Live standing" not in home
    assert "below 1 beats the CDC baseline" in home
    assert ("Both are fitted only on the data that existed on each forecast "
            "date and scored against settled truth.") in home
    for m in ("pf", "analogue"):
        assert f'{payload["pooled"][m]["rel"]:.3f}' in home
    # the convention sits behind a disclosure, not in the lead
    assert re.search(r"<details><summary>How the pooled figure is computed"
                     r"</summary><p>Every relWIS here is a ratio of sums",
                     html)
    assert ("53 locations: 52 jurisdictions plus the national total"
            in _pages(html)["p-methods"])


def test_retrospectives_drop_the_withdrawn_column(site):
    _o, _res, html, payload = site
    retro_text = _pages(html)["p-retro"]
    assert "FluSight field" not in re.findall(r"<th[^>]*>([^<]*)</th>", html)
    assert retro_text.count("placement withdrawn") == 1
    assert "relWIS by member" not in html
    for s in payload["seasons"]:
        assert f'data-cum="{s["season"]}"' in html
        assert s["weekly"] and "pf" in s["weekly"][-1]["cum"]


def test_the_page_is_addressable_and_shareable(site):
    _o, _res, html, _payload = site
    assert re.search(r"<title>FluBNF: [^<]{10,}</title>", html)
    assert '<meta property="og:title"' in html
    assert '<meta property="og:description"' in html
    assert '<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,' \
        in html
    assert 'href="site.json" download' in html
    assert "#install-and-run" in html
    js = site_page.JS
    assert "'fan=' + encodeURIComponent" in js and "showTab(h)" in js
    assert "visible:'legendonly'" not in js
    assert "displayModeBar = false" in js


# the page's own parts for the map, run on stand-ins for its elements
MAP_JS = r"""
const X = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
let made = 0, picked = [], scrolled = 0, timers = [];
setTimeout = f => timers.push(f);        // the map waits out a double-click
clearTimeout = k => { if (k) timers[k - 1] = null; };
const wait = () => { const t = timers; timers = []; t.forEach(f => f && f()); };
function el(attrs, tag){
  const L = {};
  const me = {attrs, tag, style:{}, innerHTML:'', offsetWidth:90, offsetHeight:40,
    classList:{add(){}, remove(){}}, parentNode:null, kids:[],
    dataset:new Proxy({}, {get:(_, k) => attrs['data-' + k]}),
    getAttribute:k => k in attrs ? attrs[k] : null,
    setAttribute:(k, v) => { attrs[k] = String(v); },
    addEventListener:(t, f) => { (L[t] = L[t] || []).push(f); },
    fire:(t, e) => { (L[t] || []).forEach(f => f({
      clientX:5, clientY:5, preventDefault(){}, ...e})); },
    getBoundingClientRect:() => ({left:0, top:0, right:9, width:900, height:600}),
    querySelector:q => { const [, a, v] = /^\[([\w-]+)="(.*)"\]$/.exec(q);
      return me.kids.find(k => k.attrs[a] === v) || null; },
    querySelectorAll:q => q === 'button' ? me.kids : [],
    closest:q => q === '.card' ? {scrollIntoView(){ scrolled++; }}
      : q === 'button' ? me : (/\[(.*)\]/.exec(q)[1] in attrs ? me : null)};
  return me;
}
const svg = el({}, 'svg'), tip = el({}, 'div'), mt = el({}, 'div');
svg.kids = X.paths.map(a => el(a, 'path'));
mt.kids = X.payload.outlook.models.map(m => el({'data-m':m}, 'button'));
const ids = {'usmap':svg, 'usmap-wrap':el({}, 'div'), 'usmap-tip':tip,
             'mtoggle':mt, 'maplabel':el({}, 'p'), 'fan':el({}, 'div')};
const tallies = X.tallies.map(([m, hidden]) => Object.assign(
  el({'data-tally':m}, 'span'), {hidden}));
const document = {getElementById:i => ids[i] || null,
  querySelectorAll:q => q === '[data-tally]' ? tallies : [],
  createElement:() => { made++; return el({}, 'div'); },
  body:{appendChild(){}}};
const window = Object.assign(el({}, 'window'), {innerWidth:900, innerHeight:600});
const D = X.payload, F = D.fans, pick = n => picked.push(n);
(() => { eval(X.usmap); })();
(() => { eval(X.site); })();
const said = {}, counted = {};
for (const m of [null, ...D.outlook.models]) {
  if (m) mt.fire('click', {target:mt.kids.find(k => k.attrs['data-m'] === m)});
  counted[m || 'loaded'] = tallies.filter(t => !t.hidden)
    .map(t => t.attrs['data-tally']);
  said[m || 'loaded'] = Object.fromEntries(svg.kids.map(p => {
    svg.fire('mousemove', {target:p});
    return [p.attrs['data-fips'], [tip.innerHTML, tip.style.display,
                                   p.attrs['aria-label']]]; }));
}
const [a, b, bare] = svg.kids;
const press = (t, dx) => {               // down, moved by dx, up, click
  svg.fire('mousedown', {target:t});
  if (dx) window.fire('mousemove', {target:t, clientX:5 + dx});
  window.fire('mouseup', {target:t});
  svg.fire('click', {target:t, clientX:5 + dx}); };
const opens = f => { const n = picked.length; f(); wait();
                     return picked.slice(n); };
const did = {
  click:opens(() => press(a, 0)), nudge:opens(() => press(a, 3)),
  bare:opens(() => press(bare, 0)), drag:opens(() => press(a, 60)),
  after:opens(() => press(b, 0)),
  double:opens(() => { press(a, 0); press(a, 0);
                       svg.fire('dblclick', {target:a}); }),
  space:opens(() => svg.fire('keydown', {target:b, key:' '})),
  enter:opens(() => svg.fire('keydown', {target:b, key:'Enter'})),
  tab:opens(() => svg.fire('keydown', {target:b, key:'Tab'}))};
console.log(JSON.stringify({said, counted, made, did, picked, scrolled}));
"""


def _chances(card: str) -> dict:
    """{category: percent} as a card says them."""
    return {k: int(v) for k, v in re.findall(
        r"((?:large )?(?:decrease|increase)|stable): (\d+)%", card)}


def _states(svg: str) -> list:
    """The map's states as tags: a card's "<br>" stands inside one."""
    return [p for p in re.findall(r'<path (?:[^">]|"[^"]*")*>', svg)
            if "data-fips=" in p]


@pytest.mark.skipif(not shutil.which("node"), reason="no node")
def test_the_maps_card_is_the_chosen_models(site, tmp_path):
    """One card, the map's: it follows the model switch, and a click,
    Enter or Space on a state with a fan opens it; a drag that ends on
    one does not."""
    import html as h
    _o, _r, page, payload = site
    paths = [{k: h.unescape(v) for k, v in re.findall(
        r'([\w-]+)="([^"]*)"', p)} for p in _states(page)]
    # one as the map draws a state with no fan
    hinted = "<br>click for details"
    bare = paths[2]
    del bare["data-abbr"]
    bare["data-hover"] = bare["data-hover"].removesuffix(hinted)
    tallies = re.findall(
        r'<span data-tally="(\w+)"( hidden)?>(.*?)</span>', page)
    script = page[page.index("// ---- outlook model toggle"):]
    fan = script.index("// ---- the forecast fan")
    click = script.index("// ---- the map's click-through")
    end = script.index("// ---- accessibility pickers")
    (tmp_path / "run.js").write_text(MAP_JS, encoding="utf-8")
    (tmp_path / "x.json").write_text(json.dumps({
        "paths": paths, "payload": payload,
        "tallies": [(m, bool(off)) for m, off, _t in tallies],
        "usmap": re.search(r"<script>(\s*\(function\(\) \{\s*const svg.*?)"
                           r"</script>", page, re.S).group(1),
        "site": script[:fan] + script[click:end]}), encoding="utf-8")
    out = subprocess.run(
        [shutil.which("node"), str(tmp_path / "run.js"),
         str(tmp_path / "x.json")],
        capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert out.returncode == 0, out.stderr[-600:]
    got, ol = json.loads(out.stdout), payload["outlook"]
    assert len(paths) == 51 and len(ol["models"]) == 2
    f2n = payload["fips_to_name"]
    for m, cards in got["said"].items():
        fills = ol["fills"][ol["default_model"] if m == "loaded" else m]
        for fips, (card, shown, label) in cards.items():
            hint = "" if fips == bare["data-fips"] else hinted
            assert card == fills[fips]["h"] + hint and shown == "block"
            assert label == fills[fips]["a"]
    one, two = (got["said"][m] for m in ol["models"])
    assert one != two
    # and so does the sentence that counts the categories
    default = ol["default_model"]
    assert got["counted"] == {
        "loaded": [default], **{m: [m] for m in ol["models"]}}
    for m, _off, words in tallies:
        top = [max(c, key=c.get) for c in (
            _chances(f["h"]) for f in ol["fills"][m].values()) if c]
        n = {k: int(v) for v, k in re.findall(r"(\d+) ([a-z ]+)[,.]", words)}
        # Puerto Rico and US are counted and have no shape
        assert 0 <= sum(n.values()) - len(top) <= 2
        assert all(0 <= n[k] - top.count(k) <= 2 for k in set(top))
    assert len({words for _m, _off, words in tallies}) == 2
    assert got["made"] == 0                     # no second card
    a, b = (f2n[paths[k]["data-fips"]] for k in (0, 1))
    # a drag is no click, nor is the double-click that resets the zoom
    assert got["did"] == {
        "click": [a], "nudge": [a], "bare": [], "drag": [], "after": [b],
        "double": [], "space": [b], "enter": [b], "tab": []}
    assert got["scrolled"] == len(got["picked"]) == 5
    assert "#usmap-tip{background:var(--card)!important" in page


def test_a_state_with_no_fan_is_no_button():
    cards = {f: {"name": n, "abbr": a, "fips": f, "hover_html": n,
                 "probs": {"stable": 1.0}}
             for f, n, a in (("39", "Ohio", "OH"), ("48", "Texas", "TX"))}
    svg = sb._map_svg(cards, {"Texas": {}})
    ohio, texas = (next(p for p in _states(svg) if f'data-fips="{f}"' in p)
                   for f in ("39", "48"))
    assert 'role="button"' in texas and "click for details" in texas
    assert 'role="button"' not in ohio and "click for details" not in ohio


def _ensemble_files(hub, weeks, truth, n2f):
    """The hub's ensemble files for `weeks`: each week's outcome, a little
    off."""
    from flubnf.quantiles import FLUSIGHT_QUANTILES as QL
    d = hub / "model-output" / "FluSight-ensemble"
    d.mkdir(parents=True, exist_ok=True)
    for asof in weeks:
        ref = pd.Timestamp(asof) + pd.Timedelta(days=7)
        rows = ["location,horizon,target,output_type,output_type_id,value"]
        for i, fips in enumerate(sorted(n2f.values())):
            for h in range(4):
                at = truth[(fips, ref + pd.Timedelta(days=7 * h))]
                rows += [f"{fips},{h},{playback.TARGET},quantile,{L},"
                         f"{at * (1 + .02 * i) + (L - .5) * (1 + .3 * at)}"
                         for L in QL]
        (d / f"{ref.date()}-FluSight-ensemble.csv").write_text(
            "\n".join(rows) + "\n")


@pytest.fixture(scope="module")
def uneven(tmp_path_factory):
    """Three replays that do not match: the Groundhog alone, both models
    with the filter on fewer states, and the Groundhog alone again."""
    peaks = {"2022-23": "2022-12-31", "2023-24": "2023-12-30",
             "2024-25": "2025-02-01"}
    truth, n2f = _truth(peaks)
    tmp = tmp_path_factory.mktemp("site_uneven")
    few = sorted(n2f)[:20]
    mp = pytest.MonkeyPatch()
    _world(mp, tmp, truth, n2f)
    try:
        seasons = {}
        for s in peaks:
            weeks = _tree(tmp / s, s, truth, n2f, True,
                          pf_on=few if s == "2023-24" else ())
            _ensemble_files(tmp / "hub", weeks, truth, n2f)
            seasons[s] = {"root": tmp / s, "origin": "lab run",
                          "weeks": weeks}
        sb.build(out_dir=tmp / "out", seasons=seasons)

        def score(only):
            """Those seasons' payloads scored by hand: {model: [wis, base,
            cells]}, the ensemble cut to the filter's states when asked."""
            t = {}
            for s in only:
                for w in seasons[s]["weeks"]:
                    p = playback.build_week(tmp / s, s, w)
                    sb._accumulate(t, sb._score_payload(p, truth, n2f, {}))
                    q = {k: v for k, v in p["official"][
                        "FluSight-ensemble"].items() if k in few}
                    cut = sb._score_payload(
                        {"asof": w, "models": {"pf": q}}, truth, n2f, {})
                    sb._accumulate(t, {"few": cut["pf"]})
            return t
        by_hand = {"2023-24": score(["2023-24"]), "all": score(peaks)}
    finally:
        mp.undo()
    return ((tmp, truth, n2f), seasons, json.loads(
        (tmp / "out" / sb.PAYLOAD_NAME).read_text(encoding="utf-8")),
        (tmp / "out" / sb.PAGE_NAME).read_text(encoding="utf-8"), by_hand)


def _rows(html: str) -> list:
    """The season table's rows as lists of words."""
    table = html.split('<th>Season</th>', 1)[1].split("</table>", 1)[0]
    return [re.findall(r"<td[^>]*>([^<]*)</td>", r)
            for r in table.split("<tr")[1:]]


def test_each_model_is_pooled_over_its_own_seasons(uneven):
    _w, _s, payload, html, by_hand = uneven
    pf, gh = payload["pooled"]["pf"], payload["pooled"]["analogue"]
    assert set(payload["pooled"]) == {"pf", "analogue"}
    assert pf["seasons"] == ["2023-24"] and pf["weeks"] == WEEKS
    assert gh["seasons"] == ["2022-23", "2023-24", "2024-25"]
    assert gh["weeks"] == 3 * WEEKS and gh["cells"] > 3 * pf["cells"]
    # the ensemble beside each is on that model's cells
    one, every = by_hand["2023-24"], by_hand["all"]
    assert pf["rel"] == round(sb._rel(one["pf"]), 4)
    assert pf["beside"] == {"rel": round(sb._rel(one["few"]), 4),
                            "cells": pf["cells"]}
    assert gh["rel"] == round(sb._rel(every["analogue"]), 4)
    assert gh["beside"]["cells"] == gh["cells"]
    assert gh["beside"]["rel"] == round(
        sb._rel(every["FluSight-ensemble@analogue"]), 4)
    assert abs(pf["beside"]["rel"] - gh["beside"]["rel"]) > 0.01

    def n(v):
        return f"{v:.3f}"
    rows = _rows(html)
    assert [r[0] for r in rows] == [
        "2022-23", "2023-24", "2024-25",
        f"{sb.PF_LABEL_ORACLE}, 2023-24",
        f"{payload['gh_label']}, 2022-23 to 2024-25"]
    assert rows[3][1:] == [n(pf["rel"]), "", n(pf["beside"]["rel"]),
                           str(WEEKS), f"{pf['cells']:,}"]
    assert rows[4][1:] == ["", n(gh["rel"]), n(gh["beside"]["rel"]),
                           str(3 * WEEKS), f"{gh['cells']:,}"]
    # a season's row has the ensemble on the filter's cells where it ran
    mid = payload["seasons"][1]["models"]
    assert mid["FluSight-ensemble"] == pf["beside"]
    assert rows[1][1:] == [n(mid["pf"]["rel"]), n(mid["analogue"]["rel"]),
                           n(pf["beside"]["rel"]), f"{WEEKS} of {WEEKS}",
                           f"{pf['cells']:,}"]
    assert rows[0][1] == "not scored" and rows[0][2] == n(
        payload["seasons"][0]["models"]["analogue"]["rel"])
    # and the record card names the seasons of each figure
    home = _pages(html)["p-home"]
    assert f"{sb.PF_LABEL_ORACLE}, relWIS over 2023-24" in home
    assert (f"{payload['gh_label']}, relWIS over 2022-23 to 2024-25"
            in home)
    assert "The two cover different seasons" in home
    said = _pages(html)["p-retro"]
    assert "on the same cells, so" not in said and "Both members" not in said


@pytest.mark.parametrize("gap, cells, level", [
    (0.019, 9, True), (0.021, 9, False), (0.0, 8, False)])
def test_level_is_said_of_one_set_of_cells(gap, cells, level):
    """The gap between the filter and the ensemble on the filter's cells;
    an ensemble on fewer is not beside it either."""
    pay = {"seasons": [{"season": "2023-24", "models": {
        "pf": {"rel": .7, "cells": 9},
        "FluSight-ensemble": {"rel": .7, "cells": 9}}}],
        "pf_label": sb.PF_LABEL_MIXED, "pooled": {"pf": {
            "name": sb.PF_LABEL_ORACLE,
            "rel": .7, "cells": 9, "weeks": 5, "seasons": ["2023-24"],
            "beside": {"rel": round(.7 - gap, 4), "cells": cells}}}}
    out = site_page._season_table(pay)
    assert ("are level: a gap of 0.019 over 5 forecast weeks" in out) is level
    assert (f"the {sb.PF_LABEL_ORACLE} and the comparator are level"
            in out) is level
    assert "A bottom row pools one model" in out
    assert "A bottom row pools" not in site_page._season_table(
        dict(pay, pooled={}))
    foot = _rows(out)[-1]
    assert foot[3] == ("partly scored" if cells != 9 else f"{.7 - gap:.3f}")
    assert ("Partly scored: the ensemble's files leave out" in out) is (
        cells != 9)


def test_an_ensemble_on_fewer_cells_is_not_beside_a_model(
        uneven, tmp_path, monkeypatch):
    """Its files begin with the second season, and leave out states then."""
    (_tmp, truth, n2f), first, *_ = uneven
    _world(monkeypatch, tmp_path, truth, n2f)
    # trees of its own: a week once read keeps the hub files it was read with
    seasons = {s: dict(info, root=tmp_path / s, weeks=_tree(
        tmp_path / s, s, truth, n2f, True,
        pf_on=sorted(n2f)[:20] if s == "2023-24" else ()))
        for s, info in first.items()}
    _ensemble_files(tmp_path / "hub", seasons["2023-24"]["weeks"], truth,
                    dict(sorted(n2f.items())[:10]))
    _ensemble_files(tmp_path / "hub", seasons["2024-25"]["weeks"], truth, n2f)
    p = sb.build_payload(seasons)
    table = site_page._season_table(p)
    assert [r[3] for r in _rows(table)] == [
        "not scored", "partly scored",
        f"{p['seasons'][2]['models']['FluSight-ensemble']['rel']:.3f}",
        "partly scored", "partly scored"]
    assert "Partly scored: the ensemble's files leave out" in table


def test_a_week_without_a_baseline_has_no_score(uneven, monkeypatch):
    """The season still counts, and its row prints the weeks."""
    world, seasons, *_ = uneven
    _world(monkeypatch, *world)
    base = scoring._baseline_cells
    gone = seasons["2024-25"]["weeks"][-1]
    for mod in (scoring, playback):
        monkeypatch.setattr(mod, "_baseline_cells", lambda asof, f, tr: (
            {} if asof == gone else base(asof, f, tr)))
    p = sb.build_payload(seasons)
    s, gh = p["seasons"][2], p["pooled"]["analogue"]
    assert (s["scored_weeks"], s["season_weeks"]) == (WEEKS - 1, WEEKS)
    assert not s["short"] and "2024-25" in gh["seasons"]
    assert gh["weeks"] == 3 * WEEKS - 1
    says = "A replayed week has no score when FluSight has no baseline"
    table = site_page._season_table(p)
    assert says in table and _rows(table)[2][4] == f"{WEEKS - 1} of {WEEKS}"
    assert says not in site_page._season_table(uneven[2])


def test_a_rows_weeks_are_those_of_the_model_its_cells_are():
    """The filter missed two of the four weeks the Groundhog has."""
    truth, n2f = _truth()
    got = {"pf": 2, "analogue": 4}

    def models(k):
        return {m: {} for m, n in got.items() if k < n}
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(playback, "build_week", lambda root, season, asof: {
            "k": int(asof[-1])})
        mp.setattr(sb, "_score_payload", lambda p, *a: {
            m: [1.0, 2.0, 5] for m in models(p["k"])})
        s = sb.score_season("2023-24", {
            "root": Path("/nonexistent"), "origin": "lab run",
            "weeks": [f"2023-12-0{k}" for k in range(4)]}, truth, n2f)
    assert s["scored_weeks"] == 2 and s["models"]["pf"]["cells"] == 10
    assert s["_weeks"] == got


def test_a_pooled_row_has_the_name_of_its_own_seasons(uneven, tmp_path,
                                                      monkeypatch):
    """A filter-only season that is not complete is in the table's mixed
    column, and not in the pooled row nor its name."""
    (tmp, truth, n2f), seasons, *_ = uneven
    _world(monkeypatch, tmp, truth, n2f)
    weeks = _tree(tmp_path / "s", "2024-25", truth, n2f, False,
                  status="stopped")
    p = sb.build_payload({**seasons, "2024-25": {
        "root": tmp_path / "s", "origin": "lab run", "weeks": weeks}})
    assert p["pf_label"] == sb.PF_LABEL_MIXED
    pf = p["pooled"]["pf"]
    assert (pf["name"], pf["seasons"]) == (sb.PF_LABEL_ORACLE, ["2023-24"])
    foot = _rows(site_page._season_table(p))[3]
    assert foot[0] == f"{sb.PF_LABEL_ORACLE}, 2023-24"
    assert f"{sb.PF_LABEL_ORACLE}, relWIS over 2023-24" in \
        site_page._standing(p)


def test_the_groundhogs_name_is_of_the_seasons_it_was_scored_in(
        uneven, monkeypatch):
    world, seasons, *_ = uneven
    _world(monkeypatch, *world)
    asked = []
    monkeypatch.setattr(sb, "gh_label",
                        lambda s: asked.append(sorted(s)) or "Groundhog")
    real = sb.score_season

    def without(season, *a, **k):
        got = real(season, *a, **k)
        if season == "2022-23":
            for d in (got["models"], got["_totals"], got["_weeks"]):
                d.pop("analogue")
        return got
    monkeypatch.setattr(sb, "score_season", without)
    sb.build_payload(seasons)
    assert asked and all(s == ["2023-24", "2024-25"] for s in asked)


def test_the_page_says_what_was_compared_beside_a_mismatch():
    ok = {"what": "2023-24 x relWIS", "computed": .7, "app": .7, "ok": True}
    bad = {"what": "2024-25 x relWIS", "computed": .8, "app": .7, "ok": False}
    left = [{"season": "2026-27", "why": "no published figure"}]

    def note(checks, left):
        return site_page._consistency_note(
            {"consistency": checks, "unchecked": left})
    both = note([ok, bad], left)
    says = ("Seasons of the mechanistic model compared with the figure the "
            "console publishes: ")
    assert (says + "2 of 3, 1 matching. Not compared: 2026-27 (no published "
            "figure).") in html_mod.unescape(both)
    assert "Scores disagree with the console" in both
    one = html_mod.unescape(note([ok], []))
    assert says + "1 of 1, 1 matching." in one
    assert "Not compared" not in one and "disagree" not in one
    none = html_mod.unescape(note([], left))
    assert says + "0 of 1. Not compared: 2026-27" in none
    assert note([], []) == ""
    # which seasons those are
    whole = {"season": "2026-27", "models": {"pf": {"rel": .7}}}
    assert sb.unchecked([whole], lambda s: {}) == left
    assert sb.unchecked([whole], lambda s: {"2026-27": {
        "app_rel": .7}}) == []
    assert sb.unchecked([dict(whole, models={})], lambda s: {}) == []


@pytest.mark.parametrize("change", [
    {"status": "stopped"}, {"status": "running"}, {"total": WEEKS + 3}])
def test_part_of_a_season_is_in_no_pooled_figure(uneven, tmp_path,
                                                 monkeypatch, change):
    (tmp, truth, n2f), seasons, *_ = uneven
    _world(monkeypatch, tmp, truth, n2f)
    weeks = _tree(tmp_path / "s", "2023-24", truth, n2f, True, **change)
    info = {"root": tmp_path / "s", "origin": "lab run", "weeks": weeks}
    p = sb.build_payload({**seasons, "2023-24": info})
    s = p["seasons"][1]
    of = change.get("total", WEEKS)
    assert s["short"] and (s["scored_weeks"], s["season_weeks"]) == (WEEKS, of)
    assert "pf" in s["models"] and "pf" not in p["pooled"]
    whole = p["pooled"]["analogue"]
    assert whole["seasons"] == ["2022-23", "2024-25"]
    assert whole["cells"] == whole["beside"]["cells"] == sum(
        p["seasons"][k]["models"]["analogue"]["cells"] for k in (0, 2))
    # nor is it held to the figure published for the whole season
    assert p["consistency"] == []
    assert p["unchecked"] == [{"season": "2023-24", "why": (
        f"{WEEKS} of {of} weeks replayed" if of > WEEKS
        else "replay not finished")}]
    table = site_page._season_table(p)
    assert "<td>2023-24, replay not complete</td>" in table
    assert f"<td class=\"n\">{WEEKS} of {of}</td>" in table
    assert "2023-24: the replay is not complete, so no bottom row" in table
    # every week it has is scored: the rest were not replayed
    assert "A replayed week has no score" not in table
    assert "2022-23 and 2024-25</td>" in table


def test_a_week_that_cannot_be_read_stops_the_build(uneven, monkeypatch):
    world, seasons, *_ = uneven
    _world(monkeypatch, *world)
    real = playback.build_week

    def torn(root, season, asof):
        if asof == seasons["2022-23"]["weeks"][2]:
            raise ValueError("torn file")
        return real(root, season, asof)
    monkeypatch.setattr(playback, "build_week", torn)
    with pytest.raises(sb.BuildError, match="2022-23: week .* torn file"):
        sb.build_payload(seasons)


def test_a_seasons_ensemble_is_on_one_models_cells():
    """The filter's for the whole season, though it missed a week in which
    the ensemble stood on the Groundhog's."""
    a, b, c = [1., 2., 3], [4., 8., 9], [5., 10., 12]
    assert sb._as_published({
        "pf": a, "analogue": b, "FluSight-ensemble": c,
        "FluSight-ensemble@pf": a, "FluSight-ensemble@analogue": b}) == {
            "pf": a, "analogue": b, "FluSight-ensemble": a}
    assert sb._as_published({"analogue": b, "FluSight-ensemble": b,
                             "FluSight-ensemble@analogue": b}) == {
        "analogue": b, "FluSight-ensemble": b}


def test_seasons_in_words():
    for given, says in ((["2024-25"], "2024-25"),
                        (["2023-24", "2024-25"], "2023-24 and 2024-25"),
                        (["2025-26", "2023-24", "2024-25"],
                         "2023-24 to 2025-26"),
                        (["2022-23", "2023-24", "2025-26"],
                         "2022-23, 2023-24 and 2025-26")):
        assert sb.span(given) == says


def test_drift_alarm_reaches_home():
    payload = {"consistency": [{"what": "2024-25 Oracle SIHRS relWIS",
                                "computed": 0.8, "app": 0.7, "ok": False}]}
    alarm = site_page._drift_alarm(payload)
    assert "Scores disagree with the console" in alarm and "0.800" in alarm
    assert site_page._drift_alarm({"consistency": [
        {"what": "x", "computed": 0.7, "app": 0.7, "ok": True}]}) == ""


def test_timestamps_read_as_dates():
    assert site_page._when("2026-10-05T18:21:07+00:00") \
        == "5 October 2026, 18:21 UTC"


@pytest.fixture
def stored(tmp_path, monkeypatch):
    """store(run id, forecast date, extra) writes a run the home map can
    show, on a map that needs one location."""
    from app.core import report_v2, submitted
    monkeypatch.setattr(sb, "APP_STATE", tmp_path)
    monkeypatch.setattr(sb, "MIN_OUTLOOK_LOCATIONS", 1)
    monkeypatch.setattr(submitted, "week", lambda asof: None)

    def store(rid, asof="2098-01-04", extra=None, cards=True, **said):
        w = tmp_path / "workroots" / rid
        w.mkdir(parents=True)
        (w / report_v2.BUNDLE_NAME).write_text(json.dumps({
            "version": max(report_v2.SUPPORTED_BUNDLE_VERSIONS),
            "cards_by_model": {"pf": {"Ohio": {
                "fips": "39", "name": "Ohio",
                "probs": {"stable": 1.0}}} if cards else {}}}))
        (w / "results.json").write_text(json.dumps({
            "models": {"pf": {"Ohio": {}}}, "forecast_date": asof, **said,
            "spec": json.dumps({
                "engine": "all", "forecast_date": asof,
                "locations": ["Ohio"],
                "extra": {"mode": "realtime", **(extra or {})}})}))
        return rid
    return store


A, B, C = (f"20980105T1{n}0000-abcdef" for n in range(3))


def test_a_research_run_is_never_the_sites(stored):
    """The week's real-time run is the home map's, though a research run
    (the Oracle step off, one tick on Forecast) is newer."""
    stored(A)
    assert sb._newest_run_source()[0] == A
    stored(B, extra={"oracle": "none"})
    stored(C, research=True)
    assert sb._newest_run_source()[0] == A


def test_a_vintage_copy_with_a_newer_id_is_not_the_sites(stored):
    stored(A)
    stored(B, extra={"mode": "vintage"})
    # a vintage run of an older week, made last
    stored(C, "2097-12-28", extra={"mode": "vintage"})
    assert sb._newest_run_source()[0] == A


def test_two_runs_of_the_week_are_named_not_chosen(stored, monkeypatch):
    from app.core import submitted
    stored(A), stored(B), stored(C, "2097-12-28")
    with pytest.raises(sb.BuildError) as e:
        sb._newest_run_source()
    assert A in str(e.value) and B in str(e.value) and "--run" in str(e.value)
    assert C not in str(e.value)
    # with files of the round on the hub, those are what is shown
    # (test_site_sent_files.py): the run that wrote the most of them, the
    # newest of several, lends its observations
    monkeypatch.setattr(submitted, "week", lambda asof: {"files": {"x": {}}})
    monkeypatch.setattr(submitted, "rank", lambda asof, rid: 2 * (rid == A))
    assert sb._newest_run_source()[0] == A
    monkeypatch.setattr(submitted, "rank", lambda asof, rid: 1 + (rid == A))
    assert sb._newest_run_source()[0] == A
    for same in (2, 0):
        monkeypatch.setattr(submitted, "rank", lambda asof, rid: same)
        assert sb._newest_run_source()[0] == B


def test_a_week_with_no_run_to_show_stops_the_build(stored):
    """Never the week before in its place."""
    stored(A, "2097-12-28")
    stored(B, extra={"mode": "vintage"}), stored(C, cards=False)
    with pytest.raises(sb.BuildError) as e:
        sb._newest_run_source()
    said = str(e.value)
    assert "2098-01-04" in said and A not in said
    assert f"{B} (a vintage run)" in said
    assert f"{C} (0 locations, and the map needs 1)" in said


def test_a_run_on_your_own_data_is_no_week_of_the_sites(stored):
    stored(A)
    stored(B, "2098-02-01", extra={"dataset": "kids"})
    assert sb._newest_run_source()[0] == A
    with pytest.raises(sb.BuildError, match="own data"):
        sb._named_run_source(B)


def test_a_named_run_is_shown_and_recorded(stored, monkeypatch):
    from app.core import usmap
    monkeypatch.setattr(sb, "_run_files", lambda *a, **k: ({}, False))
    monkeypatch.setattr(sb, "_cards_from_files", lambda filed, runs, *a: (
        sb._usable_cards(runs[0][1])))
    monkeypatch.setattr(sb, "_fans_from_files", lambda *a: {})
    monkeypatch.setattr(usmap, "state_swap_payload", lambda c: dict(c))
    stored(A), stored(B)
    stored(C, "2097-12-28", extra={"mode": "vintage", "knobs": {
        "oracle.w": 0.25}})
    src = sb.build_outlook({}, run=A)["source"]
    assert src["run_id"] == A and src["pinned"] is True
    assert src["mode"] == "realtime" and src["modified"] is False
    assert src["label"] == ("Data through Jan 4, 2098 · forecasts for weeks "
                            "ending Jan 11 to Feb 1, 2098")
    old = sb.build_outlook({}, run=C)["source"]
    assert old["mode"] == "vintage" and old["origin"] == "vintage run"
    assert old["modified"] is True
    assert old["label"].endswith(
        " · model settings changed from the defaults")
    for bad in ("20980105T190000-abcdef", "../retro"):
        with pytest.raises(sb.BuildError, match="no stored run"):
            sb.build_outlook({}, run=bad)
    with pytest.raises(sb.BuildError, match="give one of them"):
        sb.build_outlook({}, pin=("2097-98", ""), run=A)


def _ledger(folder, **rows):
    """A ledger holding a row per run: (spec, status, outcome)."""
    import sqlite3
    con = sqlite3.connect(folder / "ledger.sqlite")
    con.execute("CREATE TABLE IF NOT EXISTS runs (run_id TEXT PRIMARY KEY, "
                "spec_json TEXT, status TEXT, outcome_json TEXT)")
    for rid, (spec, status, outcome) in rows.items():
        con.execute("INSERT INTO runs VALUES (?,?,?,?)",
                    (rid, json.dumps(spec), status, json.dumps(outcome)))
    con.commit()
    con.close()


def test_a_newer_week_with_no_results_stops_the_build(stored, tmp_path):
    """A run still going, or one that failed, is that week's run: the week
    before is not shown in its place."""
    stored(A)
    own = "20980112T100000-aaaaaa"
    _ledger(tmp_path, **{
        B: ({"forecast_date": "2097-12-28"}, "failed", {}),
        own: ({"forecast_date": "2098-01-11", "extra": {
            "dataset": "kids"}}, "running", {})})
    for rid in (B, own):
        (tmp_path / "workroots" / rid).mkdir()
    assert sb._newest_run_source()[0] == A
    _ledger(tmp_path, **{
        C: ({"forecast_date": "2098-01-11"}, "running", {})})
    # its row alone is what a deleted run leaves (Storage)
    assert sb._newest_run_source()[0] == A
    (tmp_path / "workroots" / C).mkdir()
    with pytest.raises(sb.BuildError) as e:
        sb._newest_run_source()
    said = str(e.value)
    assert "2098-01-11" in said and A not in said
    assert f"{C} (no stored results; its status is running)" in said
    assert sb._named_run_source(A)[0] == A


def test_a_cleared_ledger_does_not_bring_back_an_older_week(
        stored, tmp_path):
    """Clear ledger leaves a failed run's folder and its close record."""
    from app.core.runs import CLOSE_RECORD
    stored(A)
    w = tmp_path / "workroots" / C
    w.mkdir()
    (w / CLOSE_RECORD).write_text(json.dumps({
        "run_id": C, "status": "failed", "outcome": {},
        "spec": json.dumps({"forecast_date": "2098-01-11"})}))
    with pytest.raises(sb.BuildError, match="2098-01-11.*status is failed"):
        sb._newest_run_source()


def test_a_first_run_that_failed_stops_the_build(stored, tmp_path):
    """With no stored run a replay stands in, unless a run was tried."""
    from app.core.runs import CLOSE_RECORD
    w = tmp_path / "workroots" / A
    assert sb._newest_run_source() == (None, None, None)
    w.mkdir(parents=True)
    (w / CLOSE_RECORD).write_text(json.dumps({
        "run_id": A, "status": "failed", "outcome": {},
        "spec": json.dumps({"forecast_date": "2098-01-04"})}))
    with pytest.raises(sb.BuildError, match="2098-01-04.*status is failed"):
        sb._newest_run_source()


def test_a_run_folder_with_no_record_at_all_stops_the_build(
        stored, tmp_path):
    """Its week may be the newest: only a run stored since then says no,
    and none does where no run is stored."""
    (tmp_path / "workroots" / A).mkdir(parents=True)
    with pytest.raises(sb.BuildError, match=f"which week {A} was made for"):
        sb._newest_run_source()
    stored(B)
    assert sb._newest_run_source()[0] == B
    (tmp_path / "workroots" / C).mkdir()
    with pytest.raises(sb.BuildError, match=f"which week {C} was made for"):
        sb._newest_run_source()


def test_a_ledger_that_cannot_be_read_stops_the_build(stored, tmp_path):
    """It says which week is the newest: never the one before in silence."""
    stored(A)
    (tmp_path / "ledger.sqlite").write_text("not a ledger")
    with pytest.raises(sb.BuildError, match="newest week, .* not known"):
        sb._newest_run_source()


def test_a_folder_that_is_no_runs_is_not_read(stored):
    stored(A), stored(A + " copy"), stored("notarun", "2098-02-01")
    assert sb._newest_run_source()[0] == A


def test_a_build_reads_the_ledger_and_never_makes_one(stored, tmp_path):
    stored(A)
    assert sb._run_words(A, "2098-01-04", {})["label"].startswith(
        "Data through Jan 4, 2098 ·")
    assert not (tmp_path / "ledger.sqlite").exists()
    # the fits left the newest week out: the label says the week they used
    _ledger(tmp_path, **{A: ({"forecast_date": "2098-01-04"}, "ok", {
        "data_through": "2097-12-28",
        "data_source": {"newest_week": "2098-01-04"}})})
    assert sb._run_words(A, "2098-01-04", {})["label"].startswith(
        "Data through Dec 28, 2097 (file through Jan 4, 2098) ·")


def test_the_label_says_the_year_in_that_year_too(stored):
    y = date.today().year
    assert sb._run_words(A, f"{y}-06-06", {})["label"].startswith(
        f"Data through Jun 6, {y} ·")


@pytest.mark.parametrize("spoil", ["models", "version", "cards", "list",
                                   "extra", "date"])
def test_a_run_that_cannot_be_read_is_a_reason_not_a_crash(
        stored, tmp_path, spoil):
    from app.core import report_v2
    stored(A)
    w = tmp_path / "workroots" / A
    b, res = w / report_v2.BUNDLE_NAME, w / "results.json"
    bundle, results = json.loads(b.read_text()), json.loads(res.read_text())
    if spoil == "models":
        results["models"] = {"analogue": {"Ohio": {}}}
    elif spoil == "version":
        bundle["version"] = 0
    elif spoil == "cards":
        bundle["cards_by_model"] = {"pf": [1]}
    elif spoil == "extra":
        results["spec"] = json.dumps({"forecast_date": "2098-01-04",
                                      "extra": ["x"]})
    elif spoil == "date":
        results["forecast_date"] = "2098-13-45"
        results["spec"] = "{}"
    b.write_text(json.dumps(bundle))
    res.write_text(json.dumps([results] if spoil == "list" else results))
    if spoil == "extra":                  # nothing says it is not the week's
        assert sb._newest_run_source()[0] == A
        return
    with pytest.raises(sb.BuildError):
        sb._named_run_source(A)
    if spoil in ("list", "date"):         # not a week's run at all
        assert sb._newest_run_source() == (None, None, None)
    else:
        with pytest.raises(sb.BuildError, match=A):
            sb._newest_run_source()


def test_the_build_command_passes_the_run_on(monkeypatch):
    from typer.testing import CliRunner
    from flubnf.cli import app as cli
    got = {}

    def build(**kw):
        got.update(kw)
        raise sb.BuildError("stop here")
    monkeypatch.setattr(sb, "build", build)
    r = CliRunner().invoke(cli, ["site", "build", "--run", A])
    assert r.exit_code == 2 and got["run"] == A and got["pin"] is None
    CliRunner().invoke(cli, ["site", "build"])
    assert got["run"] is None


def test_the_page_names_the_run_it_shows(site):
    _o, _res, _html, payload = site
    src = {"kind": "run", "run_id": A, "asof": "2098-01-04", "season": None,
           "sent": False,
           "pinned": False, "mode": "realtime", "modified": False,
           "origin": "live run", "label": "Data through Jan 4, 2098",
           "pf_label": payload["outlook"]["source"]["pf_label"]}

    def text(**said):
        p = dict(payload, outlook=dict(payload["outlook"],
                                       source=dict(src, **said)))
        return " ".join(_pages(site_page.render_page(
            p, map_svg="<svg></svg>", methods_html="",
            bibliography=sb.harvest_bibliography(),
            bngl=sb.harvest_bngl())).values())
    now = text()
    assert "week of 2098-01-04" in now
    # the page stays up long after its week
    assert "this week" not in now.lower()
    assert "Data through Jan 4, 2098" in now
    assert f"run {A} · live weekly forecast" in now
    assert "week of 2098-01-04" in text(pinned=True)
    old = text(pinned=True, mode="vintage",
               label="Data through Jan 4, 2098 · settings changed")
    assert "week of 2098-01-04" in old and "settings changed" in old
    assert f"run {A} · vintage run, made later on the data of its week" in old


@pytest.mark.parametrize("today,made,later,early", [
    ("2024-01-10", "2024-01-09", [], True),       # under way
    ("2024-06-15", None, [], True),               # its last day, no record
    ("2024-09-01", "2024-01-09", ["2024-01-13"], True),
    ("2024-09-01", "2024-06-15", ["2024-06-15"], True),   # that day still
    ("2024-09-01", "2024-06-05", [], False),      # nothing came after it
    ("2024-09-01", "2024-07-01", ["2024-06-08"], False),  # shipped later
    ("2024-09-01", None, ["2024-01-13"], True),   # no time to go by
    ("2024-09-01", None, [], False)])
def test_a_replay_that_ends_before_its_season(uneven, tmp_path, monkeypatch,
                                              today, made, later, early):
    """Every week there was is replayed and the record says done: it is
    named with its last week, and in no pooled figure."""
    (tmp, truth, n2f), seasons, *_ = uneven
    _world(monkeypatch, tmp, truth, n2f)
    root = tmp_path / "s"
    weeks = _tree(root, "2023-24", truth, n2f, True)
    retro.write_meta(root, {**retro.read_meta(root), "finished_utc": (
        datetime.fromisoformat(made + "T12:00").timestamp() if made
        else None)})
    monkeypatch.setattr(sb, "_today", lambda: date.fromisoformat(today))
    monkeypatch.setattr(retro, "season_vintages", lambda s: (
        weeks + later if s == "2023-24" else seasons[s]["weeks"]))
    only = {"2022-23": seasons["2022-23"], "2023-24": {
        "root": root, "origin": "lab run", "weeks": weeks}}
    p = sb.build_payload(only)
    s = p["seasons"][1]
    assert not s["short"] and s["ends_early"] is early
    assert not p["seasons"][0]["ends_early"]
    assert ("pf" in p["pooled"]) is not early
    assert ("2023-24" in p["pooled"]["analogue"]["seasons"]) is not early
    # nor is it held to the figure published for the whole season
    assert bool(p["consistency"]) is not early
    assert p["unchecked"] == ([{"season": "2023-24", "why": (
        f"replayed to {weeks[-1]} only")}] if early else [])
    table = site_page._season_table(p)
    rows = {r[0]: r[4] for r in _rows(table)}
    assert rows.get(f"2023-24, to {weeks[-1]}") == (
        str(WEEKS) if early else None)
    assert rows.get("2023-24") == (None if early else f"{WEEKS} of {WEEKS}")
    assert (f"through the 2023-24 season, to {weeks[-1]}\"" in
            site_page._cum_charts(p)) is early
    assert (f"2023-24: the replay ends at {weeks[-1]}, before the season "
            "does, so no bottom row counts it." in table) is early
    assert "not complete" not in table


def test_a_stopped_replay_of_a_season_under_way_says_it_once(
        uneven, tmp_path, monkeypatch):
    (tmp, truth, n2f), *_ = uneven
    _world(monkeypatch, tmp, truth, n2f)
    weeks = _tree(tmp_path / "s", "2023-24", truth, n2f, True,
                  status="stopped")
    monkeypatch.setattr(sb, "_today", lambda: date(2024, 1, 10))
    p = sb.build_payload({"2023-24": {
        "root": tmp_path / "s", "origin": "lab run", "weeks": weeks}})
    table = site_page._season_table(p)
    assert _rows(table)[0][0] == "2023-24, replay not complete"
    assert "before the season does" not in table and not p["pooled"]


def test_no_weeks_or_no_season_ends_nothing_early(monkeypatch):
    monkeypatch.setattr(sb, "_today", lambda: date(2024, 1, 10))
    for season, weeks in (("2023-24", []), ("trial", ["2023-11-04"])):
        assert not sb.ends_early(season, {"root": Path("/nonexistent"),
                                          "weeks": weeks})

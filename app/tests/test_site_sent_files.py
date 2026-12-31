"""The public home page draws files, never a run's own forecast:

  * once the hub holds NAU's files for the week, the hub's own copies: a
    file can be put together from several runs or leave locations and weeks
    out, so the map, the counts and the fan hold what it holds, and each
    forecast is compared with the count its own run was made on;
  * with none on the hub the build stops, unless --run names the run: then
    its files whole, and the page says they are not matched to a hub file;
  * the fan's target weeks count from the forecast date, whatever week a
    location last reported.
"""
import csv
import html
import json
import re
import shutil
import subprocess
from datetime import date, timedelta

import pytest

from app.core import horizons as hz
from app.core import report_v2, scoring, site_build as sb, site_page, submitted
from app.core.submit import QUANTILES

ASOF = "2098-01-04"
WEEKS = [(date.fromisoformat(ASOF) + timedelta(days=7 * k)).isoformat()
         for k in (1, 2, 3, 4)]
BACK = [(date.fromisoformat(ASOF) - timedelta(days=7 * k)).isoformat()
        for k in (3, 2, 1, 0)]
KEY = {"Ohio": "OH", "Texas": "TX", "Puerto Rico": "PR", "US": "US"}
FIPS = {"Ohio": "39", "Texas": "48", "Puerto Rico": "72", "US": "US"}
A, B, C = (f"20980105T1{n}0000-abcdef" for n in range(3))
IDS = {"pf": "NAU_PyBNF-OracleSIHRS", "analogue": "NAU_PyBNF-GroundHogCGR"}


def _q(median: float) -> dict:
    return {str(lv): round(median * (0.5 + lv), 1) for lv in QUANTILES}


def _file(weeks=4, **medians) -> dict:
    """A file's forecasts: location -> its median, over the first `weeks`."""
    return {KEY[n.replace("_", " ")]: {
        w: _q(m + 10 * k) for k, w in enumerate(WEEKS[:weeks])}
        for n, m in medians.items()}


@pytest.fixture
def world(tmp_path, monkeypatch):
    """store(run id) writes a run whose own forecast is 999 everywhere and
    whose files say `files`; send(files) puts files on the hub."""
    monkeypatch.setattr(sb, "APP_STATE", tmp_path)
    monkeypatch.setattr(sb, "MIN_OUTLOOK_LOCATIONS", 1)
    truth = {(FIPS["Ohio"], WEEKS[0]): 321.0, ("US", WEEKS[0]): 654.0}
    import pandas as pd
    monkeypatch.setattr(scoring, "load_truth", lambda: (
        {(f, pd.Timestamp(w)): v for (f, w), v in truth.items()}, {}))
    hub: dict = {"week": None, "files": {}}
    monkeypatch.setattr(submitted, "week", lambda asof: hub["week"])
    monkeypatch.setattr(submitted, "forecasts", lambda asof: hub["files"])
    monkeypatch.setattr(submitted, "behind", lambda asof: False)

    def store(rid=A, asof=ASOF, places=tuple(KEY), late=(), files=None,
              knobs={"oracle.w": 0.25}, last=103.0, left_out=None,
              unseen=(), panels=True, **said):
        w = tmp_path / "workroots" / rid
        seen = {n: [[d, last if d == ASOF else 100.0 + k]
                    for k, d in enumerate(BACK)
                    if n not in late or d != ASOF] for n in places}
        own = {h: {str(lv): 999.0 for lv in QUANTILES} for h in hz.HORIZONS}
        w.mkdir(parents=True)
        (w / report_v2.BUNDLE_NAME).write_text(json.dumps({
            "version": max(report_v2.SUPPORTED_BUNDLE_VERSIONS),
            "asof": asof,
            "cards_by_model": {m: {KEY[n]: {
                "fips": FIPS[n], "name": n, "abbr": KEY[n],
                "probs": {"stable": 1.0}} for n in places} for m in IDS},
            "grid": {"asof": asof, "times": WEEKS, "panels": [
                {"key": KEY[n], "name": n, "observed": seen[n],
                 **({"left_out": left_out} if left_out else {}),
                 "models": {}} for n in places if panels]}}))
        (w / "results.json").write_text(json.dumps({
            "models": {m: {n: own for n in places} for m in IDS},
            hz.CONVENTION_KEY: hz.CANONICAL, "forecast_date": asof,
            "observed": {n: v for n, v in seen.items() if n not in unseen},
            **said, "spec": json.dumps({
                "engine": "all", "forecast_date": asof,
                "locations": list(places), "extra": {
                    "mode": "realtime",
                    **({"knobs": knobs} if knobs else {})}})}))
        for m, by in (files or {}).items():
            d = w / "submission" / IDS[m]
            d.mkdir(parents=True)
            with open(d / f"{WEEKS[0]}-{IDS[m]}.csv", "w", newline="") as fh:
                out = csv.writer(fh)
                out.writerow(["reference_date", "target", "horizon",
                              "target_end_date", "location", "output_type",
                              "output_type_id", "value"])
                back = {k: FIPS[n] for n, k in KEY.items()}
                out.writerows(
                    [WEEKS[0], "wk inc flu hosp", WEEKS.index(day), day,
                     back[k], "quantile", lv, v]
                    for k, days in by.items() for day, q in days.items()
                    for lv, v in q.items())
        return rid

    def send(runs=(), **files):
        hub["files"] = files
        hub["week"] = {"runs": list(runs), "files": {
            IDS[m]: {"runs": list(runs)} for m in files}}
    store.send = send
    return store


def _page(outlook) -> str:
    """The outlook on a page with no season to show."""
    return site_page.render_page(
        {"outlook": {k: v for k, v in outlook.items()
                     if k not in ("fans", "_cards")},
         "fans": outlook["fans"], "seasons": [], "pooled": {},
         "model_order": list(sb.MODEL_ORDER), "fips_to_name": {},
         "generated_utc": "2098-01-05T00:00:00+00:00",
         "build": {"sha": "0" * 40, "versions": {}}},
        map_svg="<svg></svg>", methods_html="",
        bibliography=sb.harvest_bibliography(), bngl=sb.harvest_bngl())


def test_the_map_and_the_fan_hold_what_the_hub_holds(world):
    """Two weeks of the Groundhog's file, Texas in its file alone: a line
    with no band, where the page used to say nothing of it."""
    world(), world.send(
        pf=_file(Ohio=300., Puerto_Rico=50., US=9000.),
        analogue=_file(2, Ohio=80., Texas=400., US=8000.))
    ol = sb.build_outlook({})
    assert ol["source"]["sent"] is True and ol["source"]["left_out"] is True
    fan = ol["fans"]["Ohio"]
    assert sorted(ol["fans"]) == ["Ohio", "Puerto Rico", "Texas", "US"]
    assert ol["fans"]["Texas"]["q"] == {}
    assert ol["fans"]["Texas"]["an"] == {"0": 400.0, "1": 410.0}
    assert {h: q["0.5"] for h, q in fan["q"].items()} == {
        "0": 300.0, "1": 310.0, "2": 320.0, "3": 330.0}
    assert fan["an"] == {"0": 80.0, "1": 90.0}
    assert "an" not in ol["fans"]["Puerto Rico"]
    assert "median, week ending Jan 11: 300" in ol["fills"]["pf"]["39"]["h"]
    assert "not in the file sent" in ol["fills"]["pf"]["48"]["h"]
    svg = sb._map_svg(ol["_cards"], ol["fans"])
    assert re.findall(r'data-abbr="(\w+)"', svg) == ["OH", "TX"]
    assert "400" in ol["fills"]["analogue"]["48"]["h"]
    # the national total is no jurisdiction, in the counts or the tally
    assert ol["counts"] == {
        "pf": {"forecast": 2, "drawn": 1, "unmapped": ["Puerto Rico"]},
        "analogue": {"forecast": 2, "drawn": 2, "unmapped": []}}
    assert {m: sum(t.values()) for m, t in ol["modal_tallies"].items()} == {
        "pf": 2, "analogue": 2}


def test_settled_counts_go_to_their_own_location(world):
    world(), world.send(pf=_file(Ohio=300., Texas=5., US=9000.))
    fans = sb.build_outlook({})["fans"]
    assert fans["Ohio"]["settled"] == [[WEEKS[0], 321.0]]
    assert fans["US"]["settled"] == [[WEEKS[0], 654.0]]
    assert fans["Texas"]["settled"] == []


def test_what_was_sent_is_named_for_the_runs_that_wrote_it(world):
    """The settings and the model step the page names are those of the runs
    whose own files hold what was sent, not the newest run's."""
    ohio, texas = _file(Ohio=300.), _file(Texas=5.)
    world(A, files={"pf": ohio}, knobs=None, oracle="flusurv@12345678")
    world(B, files={"pf": texas}, places=("Texas",),
          oracle="flusurv@12345678")
    world(C, files={"pf": _file(Ohio=1.)}, oracle="failed")

    def says(**pf):
        world.send(pf=_file(**pf))
        src = sb.build_outlook({})["source"]
        _data, _weeks, *words = src["label"].split(" · ")
        return src["written_by"], words, src["modified"], src["pf_label"]
    changed = "model settings changed from the defaults"
    member, plain = sb.PF_LABEL_ORACLE, sb.PF_LABEL_FILTER
    assert says(Ohio=300.) == ([A], [], False, member)
    assert says(Texas=5.) == ([B], [changed], True, member)
    assert says(Ohio=300., Texas=5.) == (
        [A, B], [changed + " for some locations"], True, member)
    assert says(Ohio=1.) == ([C], [changed], True, plain)
    assert says(Texas=5., US=77.) == (
        [B], [changed + " for some locations"], True, member)
    # a research run whose file holds the same is never named
    world("20980105T130000-abcdef", files={"pf": _file(Ohio=77.)},
          research=True)
    # no stored run wrote it: nothing to say but the hub's own name
    assert says(Ohio=77.) == ([], [], False, member)


def test_a_forecast_is_compared_with_the_count_its_run_was_made_on(world):
    """Ohio's was made again without the newest week, Texas's was not: the
    newest run's count and one week for both would be wrong for Ohio."""
    from app.core.categorical import probs_from_quantiles
    from flubnf.settings import load_locations
    loc = load_locations()
    people = dict(zip(loc.abbreviation, loc.population.astype(float)))
    pf = _file(Ohio=1200., Texas=2500.)
    world(A, files={"pf": {"OH": pf["OH"]}}, places=("Ohio",), last=900.,
          left_out={"pf": [ASOF]})
    world(B, files={"pf": {"TX": pf["TX"]}}, last=2000.)
    world(C, last=5.)
    world.send(pf=pf)
    ol = sb.build_outlook({})
    q = {k: pf[k][WEEKS[0]] for k in pf}
    cards = ol["_cards"]
    assert cards["39"]["probs"] == probs_from_quantiles(
        q["OH"], 102.0, int(people["OH"]), 1)
    assert cards["48"]["probs"] == probs_from_quantiles(
        q["TX"], 2000.0, int(people["TX"]), 0)
    assert ol["fans"]["Ohio"]["obs"][-1] == [ASOF, 900.0]
    assert ol["fans"]["Texas"]["obs"][-1] == [ASOF, 2000.0]


def test_a_run_that_matches_lends_its_observations(world):
    world(A), world(B), world(C)
    world.send(pf=_file(Ohio=300.))
    assert sb.build_outlook({})["source"]["run_id"] == C
    world.send([A], pf=_file(Ohio=300.))
    assert sb.build_outlook({})["source"]["run_id"] == A


def test_with_no_file_on_the_hub_the_run_must_be_named(world):
    files = {"pf": _file(Ohio=300., US=9000.),
             "analogue": _file(Ohio=80., US=8000.)}
    world(files=files)
    with pytest.raises(sb.BuildError) as e:
        sb.build_outlook({})
    assert ASOF in str(e.value) and f"--run {A}" in str(e.value)
    ol = sb.build_outlook({}, run=A)
    assert ol["source"]["sent"] is False
    assert ol["source"]["left_out"] is False
    assert ol["source"]["label"].endswith("settings changed from the defaults")
    # the file it wrote, not its own forecast (999)
    assert ol["fans"]["Ohio"]["q"]["0"]["0.5"] == 300.0
    assert ol["fans"]["Ohio"]["an"]["3"] == 110.0


def test_a_named_run_with_no_file_of_the_filters_stops(world):
    world(files={"analogue": _file(Ohio=80.)})
    with pytest.raises(sb.BuildError, match="no file of the filter's"):
        sb.build_outlook({}, run=A)
    world.send(analogue=_file(Ohio=80.))
    with pytest.raises(sb.BuildError, match="no file of the filter's"):
        sb.build_outlook({})


def test_a_named_run_that_was_not_sent_stops(world):
    """Before, --run showed any run as the week's forecast."""
    world(A), world(B)
    world.send([A], pf=_file(Ohio=300.))
    assert sb.build_outlook({}, run=A)["source"]["pinned"] is True
    with pytest.raises(sb.BuildError, match="not what was sent"):
        sb.build_outlook({}, run=B)


def test_files_that_cannot_be_read_stop_the_build(world, monkeypatch):
    world(), world.send(pf=_file(Ohio=300.))

    def torn(asof):
        raise OSError("the hub clone does not hold it")
    monkeypatch.setattr(submitted, "forecasts", torn)
    with pytest.raises(sb.BuildError, match=f"{ASOF} cannot be read .*Press"):
        sb.build_outlook({})
    monkeypatch.setattr(submitted, "behind", torn)
    with pytest.raises(sb.BuildError, match="Check the clone"):
        sb.build_outlook({})


def test_a_record_behind_the_hub_stops_the_build(world, monkeypatch):
    """A file sent again, or one Update data could not read: never the
    older file, and never a run in its place."""
    world(files={"pf": _file(Ohio=300.)})
    monkeypatch.setattr(submitted, "behind", lambda asof: asof == ASOF)
    for sent in (False, True):
        if sent:
            world.send([A], pf=_file(Ohio=300.))
        for run in (None, A):
            with pytest.raises(sb.BuildError, match="Press Update data"):
                sb.build_outlook({}, run=run)


def test_a_run_can_be_shown_with_no_hub_clone(world, monkeypatch):
    def gone(asof):
        raise OSError("no such folder")
    monkeypatch.setattr(submitted, "behind", gone)
    world(files={"pf": _file(Ohio=300.)})
    assert sb.build_outlook({}, run=A)["source"]["sent"] is False


def test_a_location_sent_is_never_dropped_in_silence(world):
    world(places=("Ohio", "US")), world.send(pf=_file(Ohio=300., Texas=5.))
    with pytest.raises(sb.BuildError, match="has a count for Texas"):
        sb.build_outlook({})
    # what the message says to do
    world(B)
    assert "Texas" in sb.build_outlook({})["fans"]


def test_a_location_with_no_history_stops_the_build(world):
    """It had a card and a place in the counts, and no chart."""
    world(unseen=("Texas",)), world.send(pf=_file(Ohio=300., Texas=5.))
    with pytest.raises(sb.BuildError, match="counts before .* of Texas"):
        sb.build_outlook({})
    world(B)
    assert "Texas" in sb.build_outlook({})["fans"]


def test_a_replay_week_of_the_groundhog_alone_has_its_charts():
    """A season with no filter in it counted its jurisdictions and drew
    nothing."""
    q = {str(h): _q(10.) for h in range(4)}
    seen = {n: [["2098-01-04", 7.]] for n in ("Ohio", "Texas")}
    fans = sb._fans_from_payload({"asof": ASOF, "truth": seen, "models": {
        "analogue": {"Ohio": q}, "pf": {"Texas": q}}})
    assert sorted(fans) == ["Ohio", "Texas"]
    assert fans["Ohio"]["q"] == {} and len(fans["Ohio"]["an"]) == 4
    assert len(fans["Texas"]["q"]) == 4 and "an" not in fans["Texas"]


def test_the_sentence_over_the_chart_names_the_model_it_draws(world):
    world()
    world.send([A], pf=_file(Ohio=300.),
               analogue=_file(Ohio=200., Texas=5.))
    ol = sb.build_outlook({})
    both = _text(ol)
    assert "then the Oracle SIHRS's next four as a median with 50% and" in both
    assert "2 jurisdictions, across both models" in both
    for f in ol["fans"].values():
        f["q"] = {}
    alone = _text(ol)
    assert "then the Groundhog's next four as a median (the" in alone
    assert "80% intervals" not in alone.split("Probabilistic forecast")[1][:400]


def test_a_report_from_before_the_counts_says_so(world):
    world(files={"pf": _file(Ohio=300.)}, panels=False)
    with pytest.raises(sb.BuildError, match="an older version of FluBNF"):
        sb.build_outlook({}, run=A)


def test_a_week_left_out_is_one_of_the_four_target_weeks(world):
    """A file with the week of the forecast date and three after it has four
    dates, and leaves the last target week out."""
    world()
    every = {n.replace(" ", "_"): 50. for n in sb._locations_frame()
             .location_name if n in KEY}
    pf = _file(**every)
    assert set(pf) == set(KEY.values())
    whole = {k: pf["OH"] for k in sb._locations_frame().abbreviation}
    assert sb._left_out({"pf": whole}, ASOF) is False
    late = {ASOF: _q(1.), **{w: _q(1.) for w in WEEKS[:3]}}
    assert sb._left_out({"pf": dict(whole, OH=late)}, ASOF) is True
    del whole["TX"]
    assert sb._left_out({"pf": whole}, ASOF) is True


def test_a_file_that_starts_a_week_later_has_a_fan_and_no_card(world):
    world()
    pf = _file(Ohio=300., Texas=5.)
    del pf["TX"][WEEKS[0]]
    world.send(pf=pf)
    ol = sb.build_outlook({})
    assert sorted(ol["fans"]["Texas"]["q"]) == ["1", "2", "3"]
    assert ol["counts"]["pf"]["forecast"] == 1


FAN_JS = r"""
const X = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
const D = X.payload, NARROW = false, FANNAME = 'Oracle SIHRS';
const el = () => ({appendChild(){}, addEventListener(){}, checked:false});
const document = {getElementById:() => el(), createElement:() => el(),
                  documentElement:{}};
const getComputedStyle = () => ({getPropertyValue:() => '#123456',
                                 fontSize:'16px'});
const setHash = () => {}, window = {}, drawn = {};
let now = null;
const Plotly = {react(_id, traces, lay){ drawn[now] = {
  x:Object.fromEntries(traces.filter(t => t.name).map(t => [t.name, t.x])),
  y:Object.fromEntries(traces.filter(t => t.name).map(t => [t.name, t.y])),
  line:lay.shapes[0].x0, says:lay.annotations[0].x};
  return {then(){}}; }};
eval(X.script + ';for (const n of NAMES){ now = n; draw(n); }');
console.log(JSON.stringify(drawn));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="no node")
def test_a_late_location_keeps_its_target_weeks(world, tmp_path):
    """Ohio's newest week is missing: its forecast was drawn a week early
    and the forecast date a week before the others'."""
    world(late=("Ohio",)), world.send(
        pf=_file(Ohio=300., Texas=5.),
        analogue=_file(2, Ohio=80., Puerto_Rico=7.))
    ol = sb.build_outlook({})
    assert ol["targets"] == WEEKS
    assert ol["fans"]["Ohio"]["obs"][-1][0] == BACK[-2]
    made = _page(ol)
    i = made.index("// ---- the forecast fan")
    (tmp_path / "run.js").write_text(FAN_JS, encoding="utf-8")
    (tmp_path / "x.json").write_text(json.dumps({
        "payload": {"outlook": {k: v for k, v in ol.items()
                                if k not in ("_cards", "fans")},
                    "fans": ol["fans"]},
        "script": made[i:made.index("// ---- the map's click-through")]}),
        encoding="utf-8")
    out = subprocess.run(
        [shutil.which("node"), str(tmp_path / "run.js"),
         str(tmp_path / "x.json")],
        capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    for name, last in (("Ohio", BACK[-2]), ("Texas", ASOF)):
        assert got[name]["line"] == got[name]["says"] == ASOF
        assert got[name]["x"]["Oracle SIHRS median"] == [last, *WEEKS]
    assert got["Ohio"]["y"]["Groundhog median"][1:] == [80, 90, None, None]
    assert "Groundhog median" not in got["Texas"]["x"]
    # in the Groundhog's file alone: its line, and no median or band
    assert sorted(got["Puerto Rico"]["x"]) == [
        "Groundhog median", f"observed (as of {ASOF})"]


def _text(ol):
    said = re.sub(r"<(script|style)\b.*?</\1>", " ", _page(ol), flags=re.S)
    said = re.sub(r"<[^>]+>", " ", said).replace("&middot;", "·")
    return html.unescape(" ".join(said.split()))


def test_the_page_says_whose_file_it_draws(world):
    world(files={"pf": _file(Ohio=300., Puerto_Rico=5.)})
    named = _text(sb.build_outlook({}, run=A))
    assert "the file this run wrote; not yet matched to a hub file" in named
    assert "file leaves out" not in named
    assert "Groundhog's median as a dashed line" not in named
    world.send([A], pf=_file(Ohio=300., Puerto_Rico=5.),
               analogue=_file(2, Ohio=80.))
    sent = _text(sb.build_outlook({}))
    assert "the file NAU sent, as the hub holds it" in sent
    # no stored run wrote the Groundhog's: none is named for the files
    assert A not in sent and "put together" not in sent
    assert "not yet matched" not in sent
    assert "a model's file leaves out is not drawn for that model" in sent
    assert "Groundhog's median as a dashed line" in sent
    assert "2 jurisdictions forecast, 1 drawn" in sent
    assert "Most likely category, week ending Jan 11, 2098: " in sent
    assert "week of 2098-01-04" in sent and "this week" not in sent.lower()
    assert "Puerto Rico is forecast but has no shape" in sent
    assert "every jurisdiction, every week" not in sent
    # the Groundhog's by another run, then all of it by the first
    world(B, files={"analogue": _file(Ohio=80.)})
    assert "put together from 2 runs" in _text(sb.build_outlook({}))
    world.send([A], pf=_file(Ohio=300.))
    assert f"holds it · run {A} · 1 jurisdiction " in _text(
        sb.build_outlook({}))
    world.send([A], pf=_file(Ohio=300., US=9000.))
    assert "1 jurisdiction and the nation" in _text(sb.build_outlook({}))

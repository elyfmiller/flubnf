"""The Forecast form's model rows (plan step 44, _member_rows.html).

A tick per model, each with its option and one Donors line, stands where
two selects stood. The ticks post nothing themselves: the page writes the
form's `engine` and `oracle` from them, so every choice the selects gave
still gives the run it gave, and nothing ticked is refused instead of
running both.
"""
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core import datasets                                # noqa: E402
from app.core import knobs as K                              # noqa: E402
from app.core import runs                                    # noqa: E402
from app.ui import datasets_ui                               # noqa: E402
from app.ui import forecast_aids as FA                       # noqa: E402
from app.ui import state as ui_state                         # noqa: E402

import served_dom as SD                                      # noqa: E402
from test_gate_s import (_browser_form, _client, _post,      # noqa: E402
                         _saved_form, _start)
from test_gate_s import console, engine, started  # noqa: E402,F401

PF, GH = K.MEMBERS
PANEL_JS = (Path(__file__).resolve().parents[1] / "ui" / "static"
            / "model_settings.js")
needs_js = pytest.mark.skipif(not SD.HAVE_JS, reason="no JavaScript engine")

#: ticks (the filter, its Oracle step, the Groundhog) and what the two
#: selects posted for that choice
CHOICES = [((True, True, True), ("all", "on")),
           ((True, False, True), ("all", "none")),
           ((True, True, False), (PF, "on")),
           ((True, False, False), (PF, "none")),
           ((False, True, True), (GH, "on")),
           ((False, False, True), (GH, "none"))]

PRELUDE = """
  var location = {pathname: "/forecast"}, SHOWN = [];
  var sessionStorage = {getItem: function () { return null; }};
  function Event(type, init) {
    this.type = type; this.bubbles = !!(init || {}).bubbles; }
  function CustomEvent(type, init) { Event.call(this, type, init); }
  function addEventListener(name, f) { if (name === "pageshow") SHOWN.push(f); }
"""
TOOLS = """
  function el(id) { return document.getElementById(id); }
  function tick(id, v) { el(id).checked = v; el(id).fire("change"); }
  function shown(n) {
    for (; n && n.closest; n = n.parentNode) if (n.hidden) return false;
    return true; }
  function said(row) {
    var out = [];
    document.querySelectorAll("#fc-models .fc-member")[row]
      .querySelectorAll(".fc-under span").forEach(function (s) {
        if ((s.hasAttribute("data-step") || s.hasAttribute("data-bank"))
            && shown(s)) out.push(s.textContent); });
    return out; }
"""


def _run(tmp_path, page: str, body: str):
    """`body` run on the served page with the rows' own script and the
    Model settings panel's."""
    inline = [s for s in re.findall(r"<script>(.*?)</script>", page, re.S)
              if "fc-member-on" in s]
    assert len(inline) == 1
    (tmp_path / "rows.js").write_text(inline[0], encoding="utf-8")
    return SD.run(tmp_path, page, [tmp_path / "rows.js", PANEL_JS],
                  TOOLS + body, prelude=PRELUDE)


def _hub() -> str:
    return _client().get("/forecast?tab=hub").text


def _dataset(monkeypatch, tmp_path, pop=True) -> str:
    """The page of a stored dataset of counts, with or without populations."""
    from test_dataset_engines import grouped_bytes
    monkeypatch.setattr(datasets, "ROOT", tmp_path / "datasets")
    r = _client().post("/data/datasets",
                       files={"file": ("kids.csv", grouped_bytes(pop=pop),
                                       "text/csv")},
                       data={"name": "Kids", "kind": "count"},
                       follow_redirects=False)
    ds = r.headers["location"].split("source=")[1].split("#")[0]
    return _client().get(f"/forecast?source={ds}").text


@needs_js
def test_every_choice_gives_the_run_it_gave(started, tmp_path):  # noqa: F811
    page = _hub()
    posted = _run(tmp_path, page, """
      return %s.map(function (t) {
        tick("fc-on-1", t[0]); tick("fc-on-2", t[2]); tick("fc-step", t[1]);
        return [el("model-pick").value, el("oracle-pick").value]; });
      """ % json.dumps([t for t, _ in CHOICES]))
    assert [tuple(p) for p in posted] == [w for _, w in CHOICES]
    for eng, step in posted:
        got = _start(started, _browser_form(_saved_form(), engine=eng,
                                            oracle=step))
        assert got.engine == eng
        assert got.extra.get("oracle") == (
            "none" if step == "none" and eng != GH else None)


@needs_js
@pytest.mark.parametrize("which", ["hub", "dataset"])
def test_nothing_ticked_is_refused(started, monkeypatch, tmp_path, which):  # noqa: F811
    """A blank field would run both, the form's default: the page posts a
    value the server refuses, and the browser asks for a tick first."""
    page = _hub() if which == "hub" else _dataset(monkeypatch, tmp_path)
    got = _run(tmp_path, page, """
      tick("fc-on-1", false); tick("fc-on-2", false);
      var none = [el("model-pick").value, el("fc-on-2").validationMessage];
      tick("fc-on-1", true);
      return [none, [el("model-pick").value, el("fc-on-2").validationMessage]];
      """)
    assert got == [["none", "Tick at least one model."], [PF, ""]]
    _post(_browser_form(_saved_form(), engine="none"))
    assert not started and "Not run" in ui_state._status["flash"]


def test_without_the_engine_the_form_posts_what_it_did(started, monkeypatch):  # noqa: F811
    from app.ui import pipeline
    monkeypatch.setattr(pipeline, "_pf_engine_state", lambda *a: "absent")
    for kept, posts in (("all", "all"), (PF, "all"), (GH, GH)):
        ui_state._last_form["engine"] = kept
        page = _hub()
        assert re.search(r'name="engine" id="model-pick" value="(\w+)"',
                         page).group(1) == posts
        filt, other = re.findall(r'<input type="checkbox" class="fc-member-on"'
                                 r'[^>]*>', page)
        assert " disabled" in filt and " checked" not in filt
        assert " checked" in other
        # its own reason, always in sight, describes the tick
        assert 'aria-describedby="fc-pf-off"' in filt
        assert page.count('id="fc-pf-off"') == 1
        assert f'data-alone="{posts}"' in page
        assert "Oracle donor step" not in page and 'name="oracle"' not in page
    # a broken install keeps the tick: its run says what is broken
    monkeypatch.setattr(pipeline, "_pf_engine_state", lambda *a: "incomplete")
    ui_state._last_form["engine"] = "all"
    page = _hub()
    assert not re.search(r'id="fc-on-1"[^>]* disabled', page)
    assert "engine install incomplete" in page
    # with no field posted the step is on, and the row says so
    assert 'name="oracle"' not in page
    assert "Donors: earlier seasons&#39; growth" in page


@needs_js
def test_the_bank_tick_is_model_settings_own_field(started, tmp_path):  # noqa: F811
    """Ticking sets the panel's donor bank and follows it, Reset included;
    without FluSurv-NET the run is the one that field gave."""
    page = _hub()
    assert "fc-bank" in page and not re.search(r'id="fc-bank"[^>]* name=', page)
    got = _run(tmp_path, page, """
      var f = document.querySelector('#fcform [data-knob="groundhog.aux"]');
      function view() { return [f.value, el("fc-bank").checked, said(1)]; }
      function set(v) { f.value = v; f.fire("change"); }
      var out = [view()];
      tick("fc-bank", false); out.push(view());
      tick("fc-bank", true); out.push(view());
      set("both"); out.push(view());
      tick("fc-bank", false); out.push(view());
      tick("fc-bank", true); out.push(view());
      set("none"); el("ms-reset").fire("click"); flush(); out.push(view());
      return out;""")
    words = FA.member_rows("all", dataset=False, fits=True)["bank_words"]
    want = lambda b, on: [b, on, [words[b]]]               # noqa: E731
    assert got == [want("flusurv", True), want("none", False),
                   want("flusurv", True), want("both", True),
                   want("iliplus", False), want("both", True),
                   want("flusurv", True)]
    # each bank named, and no other
    assert "FluSurv-NET" in words["flusurv"] and "ILI+" not in words["flusurv"]
    assert "ILI+" in words["iliplus"] and "FluSurv" not in words["iliplus"]
    saved = _saved_form()
    saved["knobs"] = {**saved["knobs"], "groundhog.aux": "none"}
    spec = _start(started, _browser_form(saved))
    assert not spec.extra.get("aux_pools") and K.modified(spec)
    # and the form opens on it
    assert not re.search(r'id="fc-bank"[^>]* checked', _hub())


@needs_js
def test_one_donors_line_a_row(started, monkeypatch, tmp_path):  # noqa: F811
    """Each ticked row says its donors once, as its options stand; an
    unticked row says nothing."""
    page = _hub()
    rows = FA.member_rows("all", dataset=False, fits=True)
    got = _run(tmp_path, page, """
      var out = [[said(0), said(1)]];
      tick("fc-step", false); out.push([said(0), said(1)]);
      tick("fc-on-1", false); out.push([said(0), said(1)]);
      tick("fc-on-1", true); tick("fc-on-2", false); out.push([said(0), said(1)]);
      return out;""")
    on, off = rows["step_words"]["on"], rows["step_words"]["none"]
    bank = rows["bank_words"]["flusurv"]
    assert got == [[[on], [bank]], [[off], [bank]], [[], [bank]], [[off], []]]
    assert on.endswith("This is the Oracle SIHRS")
    # the step's own bank has FluSurv-NET in it (oracle.w_aux), whatever
    # the Groundhog's tick says
    assert "FluSurv-NET" in on
    assert "Not yet measured as it ships" in off
    page = _dataset(monkeypatch, tmp_path)
    got = _run(tmp_path, page, """
      var out = [said(1)]; tick("fc-flusurv", true); out.push(said(1));
      return out;""")
    own = FA.member_rows("all", dataset=True, fits=True)["own_words"]
    assert got == [[own["off"]], [own["on"]]]
    assert "Oracle donor step" not in page
    assert re.search(r'Donors: none\.', page)


def test_the_rows_say_no_score(started):  # noqa: F811
    """Two models' figures stand side by side only where they share cells,
    rule and settings: the rows hold none, and name the baseline once."""
    page = _hub()
    box = page[page.index('id="fc-models"'):]
    box = re.sub(r"<!--.*?-->|<[^>]+>", " ", box[:box.index("<script>")])
    assert not re.search(r"relWIS|\d\.\d", box)
    assert box.count("Baseline: FluSight-baseline.") == 1
    assert runs.SIHRS_FILTER in box


@pytest.mark.parametrize("kept", ["1", ""])
def test_a_datasets_page_opens_on_the_donors_it_last_ran(started, monkeypatch,  # noqa: F811
                                                         tmp_path, kept):
    page = _dataset(monkeypatch, tmp_path)
    ds = re.search(r'name="dataset" value="([^"]+)"', page).group(1)
    monkeypatch.setitem(datasets_ui._LAST, ds, {
        "forecast_date": "", "locations": ["all"], "engine": "all",
        "weeks_to_drop": 0, "replicates": 3, "season_start": "",
        "flusurv": bool(kept)})
    page = _client().get(f"/forecast?source={ds}").text
    tick = re.search(r'<input type="checkbox" name="flusurv"[^>]*>', page)
    assert ("checked" in tick.group(0).split()[-1]) == bool(kept)
    said = re.findall(r'<span data-bank="(\w+)"( hidden)?>', page)
    assert [w for w, hidden in said if not hidden] == ["on" if kept else "off"]


@needs_js
@pytest.mark.parametrize("kept", ["all", PF, GH])
def test_a_dataset_that_lost_the_filter_opens_on_the_groundhog(
        started, monkeypatch, tmp_path, kept):  # noqa: F811
    """The form remembered the filter, and its engine has gone since: the
    page posts the one run the dataset can have, also after its tick is
    cleared and set again."""
    page = _dataset(monkeypatch, tmp_path)
    ds = re.search(r'name="dataset" value="([^"]+)"', page).group(1)
    monkeypatch.setitem(datasets_ui._LAST, ds, {
        "forecast_date": "", "locations": ["all"], "engine": kept,
        "weeks_to_drop": 0, "replicates": 3, "season_start": "",
        "flusurv": False})
    was = datasets_ui._dataset_view
    monkeypatch.setattr(datasets_ui, "_dataset_view", lambda d: {
        **was(d), "pf_ok": False, "pf_why": "the engine is not installed"})
    page = _client().get(f"/forecast?source={ds}").text
    got = _run(tmp_path, page, """
      var out = [el("model-pick").value];
      tick("fc-on-2", false); out.push(el("model-pick").value);
      tick("fc-on-2", true); out.push(el("model-pick").value);
      return [el("fc-on-1").disabled, out];""")
    assert got == [True, [GH, "none", GH]]


@needs_js
def test_the_ticks_tell_the_page(started, monkeypatch, tmp_path):  # noqa: F811
    """Everything else on the page (the time line, Model settings, the
    digest) follows the fields' change events, which the ticks send on;
    the one tick that is a field itself keeps its name."""
    got = _run(tmp_path, _hub(), """
      var heard = [];
      el("fcform").addEventListener("change", function (e) {
        heard.push(e.target.id); });
      function each(id, v) { heard = []; tick(id, v); flush(); return heard; }
      return [each("fc-on-1", false), each("fc-on-1", true),
              each("fc-step", false), each("fc-bank", false)];""")
    assert [set(h) >= want for h, want in zip(got, (
        {"model-pick"}, {"model-pick"}, {"oracle-pick"},
        {"ks-groundhog-aux"}))] == [True] * 4, got
    page = _dataset(monkeypatch, tmp_path)
    assert re.search(r'<input type="checkbox" name="flusurv" value="1" '
                     r'id="fc-flusurv"', page)
    # an option names its Donors line, hidden with it; a model's tick does
    # not, whose line is hidden while it is off
    for html, ticks in ((page, ["fc-flusurv"]), (_hub(), ["fc-step", "fc-bank"])):
        assert re.findall(r'<input type="checkbox"[^>]*id="([\w-]+)"[^>]*'
                          r'aria-describedby="fc-donors-\d"', html) == ticks
        assert set(re.findall(r'aria-describedby="(fc-donors-\d)"', html)) \
            <= set(re.findall(r'<p class="fc-under" id="([\w-]+)"', html))
    for html in (page, _hub()):
        assert re.search(r'name="engine" id="model-pick" value="\w+" '
                         r'autocomplete="off"', html)


@needs_js
@pytest.mark.parametrize("which", ["hub", "dataset"])
@pytest.mark.parametrize("engine_was,ticks", [
    ("all", [True, True]), (PF, [True, False]), (GH, [False, True])])
def test_the_ticks_open_on_the_remembered_choice(
        started, monkeypatch, tmp_path, which, engine_was, ticks):  # noqa: F811
    """The script writes the posted field from the ticks as the page loads,
    so the ticks as served must be the remembered choice's: a wrong one
    would start another run than the form was left on."""
    if which == "hub":
        assert _start(started, _browser_form(
            _saved_form(), engine=engine_was, oracle="on")).engine == engine_was
        page = _hub()
    else:
        page = _dataset(monkeypatch, tmp_path)
        ds = re.search(r'name="dataset" value="([^"]+)"', page).group(1)
        monkeypatch.setitem(datasets_ui._LAST, ds, {
            "forecast_date": "", "locations": ["all"], "engine": engine_was,
            "weeks_to_drop": 0, "replicates": 3, "season_start": "",
            "flusurv": False})
        page = _client().get(f"/forecast?source={ds}").text
    assert f'name="engine" id="model-pick" value="{engine_was}"' in page
    served = [re.search(rf'id="fc-on-{i}"[^>]*>', page).group(0)
              for i in (1, 2)]
    assert [" checked" in t for t in served] == ticks
    got = _run(tmp_path, page, """
      return [[el("fc-on-1").checked, el("fc-on-2").checked],
              el("model-pick").value];""")
    assert got == [ticks, engine_was]

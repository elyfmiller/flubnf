"""The Models tab reads as headings, values and controls.

Every sentence the model pages used to print is still on the page, moved
into a "?" or an "i" beside the thing it explains (docs/UI-KIT.md); the
equation panels wear names with their notes in tips on the console only,
and stay plain where the public site and Methods render them.
"""
import re
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core import oracle_text as ot                # noqa: E402
from app.ui import shared as ui_shared                # noqa: E402
from app.ui import state as ui_state                  # noqa: E402
from app.ui.server import app as srv                  # noqa: E402

client = TestClient(srv)
TEMPLATES = Path(__file__).resolve().parents[1] / "ui" / "templates"


def _text(html):
    return " ".join(html.split())


@pytest.fixture
def no_runs(monkeypatch):
    monkeypatch.setattr(ui_shared, "_latest_results",
                        lambda **kw: (None, None))


def _run(monkeypatch, models):
    res = {"forecast_date": "2098-11-14", "observed": {},
           "models": {m: {"Ohio": {"1": {"0.1": 1.0, "0.5": 2.0, "0.9": 3.0}}}
                      for m in models}}
    monkeypatch.setattr(ui_shared, "_latest_results",
                        lambda **kw: ("20981114T093100-abcdef", res))


# ------------------------------------------------------------ the header

def test_header_names_kind_status_and_links_methods():
    for path, kind, status, anchor in (
            ("/models", "Mechanistic", "Submitted to FluSight", "oracle"),
            ("/model/analogue", "Empirical", "Submitted to FluSight",
             "analogue"),
            ("/model/pf2s", "Mechanistic", "Research only", "two-strain")):
        t = client.get(path).text
        hero = t.split('class="card md-hero"', 1)[1].split("</section>", 1)[0]
        assert f'<span class="uk-tag">{kind}</span>' in hero, path
        assert f'<span class="uk-badge-t">{status}</span>' in hero, path
        assert f'href="/methods#{anchor}"' in hero, path
        # the full description is in the page, behind a closed fold
        assert '<details class="uk-fold md-about" id="md-about">' in hero


def test_the_record_sentences_ride_the_record_toggletip():
    """The relWIS sentences (the PF card's hint and its tip, the other
    descriptions' last sentence) are word for word in the Record "i"; the
    bars and facts show their numbers."""
    both = ot.RECORD["both"]
    wanted = {
        "/models": (
            ("relWIS vs the FluSight baseline (below 1 beats it), under "
             "the earlier cell rule: "
             f"{ot.fmt(both['oracle'])} against SIHRS (Liu-West filter)'s "
             f"{ot.fmt(both['filter'])} on the same "
             f"{ot.cells(both['cells'])} cells of 2024-25 and 2025-26."),
            ("a frozen-specification replication whose prospective "
             'test is the 2026-27 season (<a href="/methods#oracle">'
             "Methods</a>).")),
        "/model/analogue": (
            ("Three-season relWIS vs the FluSight baseline on "
             "17,116 cells, FluSight's cell rule: 0.680, 0.627 and "
             "0.645; 0.642 over the three seasons (0.660 without "
             "size-matched donors, submitted 2026-10-24; 0.670 for the "
             "pooled form submitted 2026-10-10 and 2026-10-17)."),),
        "/model/pf2s": (
            ("Adding it as a third equal member scored worse: relWIS "
             "0.719 for the ensemble in equal thirds against 0.704 for the "
             "50/50 blend of the Liu-West filter and the analogue (lower "
             "is better)."),
            ("Both figures: seal 2026-08-19, three seasons, before the "
             "donor-pool exclusion. The 50/50 figure is on 15,460 cells; "
             "the equal-thirds figure has no cell count."),
            "So it is kept for research runs only."),
    }
    for path, needles in wanted.items():
        t = client.get(path).text
        pop = _text(t.split('id="tt-md-rec"', 1)[1].split("</span></span>", 1)[0])
        for needle in needles:
            assert needle in pop, (path, needle)
        # one bar per compared score, each value as text beside it
        assert t.count('class="md-bar-track" aria-hidden="true"') == 2, path
    # the one relWIS rule: tabular, ok below 1, its verdict an icon too
    assert ('<span class="md-bar-v relwis ok">0.731<svg class="uk-icon '
            'md-verdict uk-c-ok"') in client.get("/models").text
    assert 'aria-label="beats the baseline"' in client.get("/models").text
    gh = client.get("/model/analogue").text
    assert re.search(r'uk-stat--ok"><dt>2023-24</dt><dd><span class="uk-stat-v">'
                     r'0\.680</span>', gh)
    pf2s = client.get("/model/pf2s").text
    # both bars beat the baseline (two checks): the words beside the
    # Record heading say how much worse the ensemble scored with the
    # two-strain added as a third member, from the two values. A settled
    # result asks nothing of the reader, so they are quiet words (the
    # neutral state), not a warning; the Record "i" beside them names the
    # comparison, so they have no "?"
    assert ('<span class="uk-badge uk-badge--neutral" id="md-behind" '
            'data-state="neutral">') in pf2s
    behind = pf2s.split('id="md-behind"', 1)[1].split("</span></span>", 1)[0]
    assert behind.endswith('<span class="uk-badge-t">0.015 worse as a third member')
    record = pf2s.split('class="md-record"', 1)[1].split("</section>", 1)[0]
    assert "uk-badge--warn" not in record and "uk-badge--error" not in record
    assert "scored worse" not in pf2s.split('id="tt-md-rec"', 1)[0]
    assert 'id="tip-md-behind"' not in pf2s
    rec = _text(pf2s.split('id="tt-md-rec"', 1)[1].split("</span></span>", 1)[0])
    assert "Adding it as a third equal member scored worse" in rec


# ------------------------------------------------- equations: kit and plain

def _notes(html):
    """The kit's visible equation notes, as text."""
    return [_text(n) for n in
            re.findall(r'<p class="eqnote md-eqnote">(.*?)</p>', html, re.S)]


def test_model_pages_name_each_equation_and_show_its_note():
    """Each equation wears its name chip with no "?"; its note, word for
    word, is muted text under it (the notes the Variables folds do not
    hold: the fallback, the fixed removal rate, the rescale's spread)."""
    t = client.get("/models").text
    for name in ("Growth blend", "Growth rate", "Sample rescale",
                 "Seasonal forcing", "Observation model"):
        assert f'<span class="uk-name">{name}</span>' in t, name
    assert 'id="tip-dg-' not in t
    notes = " ".join(_notes(t))
    assert "A week where neither stream supplies 30 donor paths" in notes
    assert "the fixed removal rate 7/3.2" in notes
    assert "keeping the filter's spread and adding the donors'" in notes
    # the chips show both parameter rows; the Variables fold's source
    # column says which fixed ones are sourced and which are assumptions
    assert "Fitted per state</dt>" in t and "Fixed, not fitted</dt>" in t
    assert "0.02, a working assumption" in t
    # the harmonic's caption is a badge that carries its values
    assert ('<span class="uk-badge-t">illustrative: <i>&#949;</i><sub>1</sub> '
            '= 0.35, <i>&#966;</i><sub>1</sub> = week 22</span>') in t
    p2 = client.get("/model/pf2s").text
    for name in ("Admissions channel", "Strain share channel"):
        assert f'<span class="uk-name">{name}</span>' in p2, name
    assert "typed specimens fit the A/B" in " ".join(_notes(p2))
    assert "= week 20, <i>&#966;</i><sub>B</sub> = week 30</span>" in p2


def test_methods_and_the_site_keep_the_plain_notes():
    """The public site renders Methods without the UI kit: its equation
    notes stay visible text, never a tip. The console's Methods tab names
    each equation with a chip and its note under it, as the model pages
    do. Home (console only) takes the harmonic's kit mode: its caption is
    a badge carrying the values."""
    from app.core import site_build
    versions = {k: "x" for k in ("pybnf", "bngsim", "bionetgen", "fastapi",
                                 "plotly")}
    site = site_build.harvest_methods(versions)
    assert 'class="eqnote"' in site
    # the console's tab links are console-only: no dead link on the site
    assert 'href="#methods"' not in site
    assert "uk-name" not in site and 'id="tip-dg-' not in site
    assert "Values shown are illustrative" in site
    tab = client.get("/methods").text
    assert 'class="eqnote"' not in tab        # the kit's notes instead
    for name in ("Growth blend", "Seasonal forcing", "Observation model",
                 "Admissions channel"):
        assert f'<span class="uk-name">{name}</span>' in tab, name
    assert "the curve the filter bends each week" in " ".join(_notes(tab))
    assert '<span class="uk-badge-t">illustrative: ' in tab
    assert '<link rel="stylesheet" href="/static/tabs/models.css">' in tab
    home = client.get("/").text
    assert 'class="eqnote"' not in home
    assert ('<span class="uk-badge-t">illustrative: <i>&#949;</i><sub>1</sub> '
            '= 0.35, <i>&#966;</i><sub>1</sub> = week 22</span>') in home


# --------------------------------------------------- forecasts card states

def test_no_run_shows_the_empty_state(no_runs):
    t = client.get("/models").text
    fc = t.split('class="card md-fc"', 1)[1]
    assert 'class="uk-empty"' in fc and "No forecasts from this model yet" in fc
    assert "Run details" not in fc


def test_a_run_without_this_model_names_itself_in_the_tip(monkeypatch):
    _run(monkeypatch, ["analogue"])
    t = client.get("/models").text
    assert "No forecasts from this model yet" in t
    # the run is the newest real-time one, and named so (G06, MO-06)
    assert ("The latest real-time run (2098-11-14 · 11-14 09:31:00) has none "
            "from this model.") in t


def test_the_latest_run_is_labelled_values_with_its_page_linked(monkeypatch):
    _run(monkeypatch, ["pf", "analogue"])
    t = client.get("/model/analogue").text
    facts = t.split('md-runfacts"', 1)[1].split("</dl>", 1)[0]
    # one fact: the run's forecast date and its clock time
    assert "<dt>Latest real-time run</dt>" in facts
    assert "2098-11-14 · 11-14 09:31" in facts
    assert "modified settings" not in facts
    assert 'href="/runs/20981114T093100-abcdef"' in facts
    assert "No forecasts from this model yet" not in t


def test_an_overridden_modified_run_is_badged(monkeypatch):
    """A modified run shows here only when an override exported it under
    the hub names; the card says so, as Storage and the run page do."""
    import json
    _run(monkeypatch, ["pf"])
    _rid, res = ui_shared._latest_results()
    res["spec"] = json.dumps({"extra": {"knobs": {"oracle.w": 0.25}}})
    t = client.get("/models").text
    facts = t.split('md-runfacts"', 1)[1].split("</dl>", 1)[0]
    assert '<span class="uk-badge-t">modified settings</span>' in facts


def test_the_research_view_has_no_forecasts_card_and_links_storage():
    t = client.get("/model/pf2s").text
    assert 'id="mfan"' not in t and 'class="card md-fc"' not in t
    card = t.split('id="research-run"', 1)[1]
    # straight to the run ledger, which lists research runs (it opens on
    # that anchor)
    assert 'href="/storage#ledgerfold"' in card
    runs_t = (Path(__file__).resolve().parents[1] / "ui" / "templates"
              / "runs.html").read_text()
    assert 'id="ledgerfold"' in runs_t
    assert "location.hash==='#ledgerfold'" in runs_t


# ------------------------------------------------------------- run forms

def _form_fields(html, start):
    form = html.split(start, 1)[1].split("</form>", 1)[0]
    return sorted(set(re.findall(r'name="(\w+)"', form)))


def test_quick_run_posts_the_same_fields_as_before():
    # and its origin: a Quick run leaves the Forecast form as it was
    # (routes/forecast.RUN_ORIGINS)
    base = ["engine", "forecast_date", "locations", "origin", "replicates",
            "weeks_to_drop", "weeks_to_nowcast"]
    for path, engine in (("/models", "pf"), ("/model/analogue", "analogue")):
        t = client.get(path).text
        assert _form_fields(t, 'class="card md-quick"') == base, path
        assert f'name="engine" value="{engine}"' in t, path
    # the Groundhog fits no replicates: the field posts hidden
    gh = client.get("/model/analogue").text
    assert '<input type="hidden" id="mf-reps" name="replicates"' in gh
    assert 'for="mf-reps"' not in gh
    # the format hint is the placeholder; the labels stand alone (the
    # Forecast tab and Methods hold the rest)
    pf = client.get("/models").text
    assert 'placeholder=\'state names, comma-separated, or "all"\'' in pf
    quick = pf.split('class="card md-quick"', 1)[1].split("</form>", 1)[0]
    assert 'title=' not in quick and "tipbtn" not in quick
    for fid, label in (("mf-date", "Forecast date"), ("mf-locs", "Locations"),
                       ("mf-reps", "Replicates")):
        assert f'<label for="{fid}">{label}</label>' in quick, fid


def test_the_quick_and_research_forms_take_the_replicates_the_setting_allows():
    """The forms' bounds are the pf.replicates knob's (1 to 10, as the
    Forecast tab and the server take), not a number of their own: after a
    10-replicate run both forms used to refuse to submit."""
    from app.core import knobs as K
    k = K.BY_KEY["pf.replicates"]
    for path, fid in (("/models", "mf-reps"), ("/model/pf2s", "rr-reps")):
        t = client.get(path).text
        m = re.search(rf'id="{fid}" name="replicates" type="number"[^>]*>', t)
        assert m, path
        assert f'min="{k.lo}"' in m.group(0) and f'max="{k.hi}"' in m.group(0), m.group(0)
        assert k.hi == 10 and 'max="9"' not in t, path


def test_research_form_fields_are_unchanged():
    t = client.get("/model/pf2s").text
    assert _form_fields(t, 'id="research-run"') == [
        "engine", "forecast_date", "locations", "members", "origin",
        "particles", "replicates", "weeks_to_drop", "weeks_to_nowcast"]


def test_a_run_in_progress_is_an_alert_on_the_card_with_the_run_button(
        monkeypatch):
    monkeypatch.setitem(ui_state._status, "running", "r1")
    for path, card in (("/models", 'class="card md-quick"'),
                       ("/model/pf2s", 'id="research-run"')):
        t = client.get(path).text
        body = t.split(card, 1)[1].split("</form>", 1)[0]
        assert 'class="uk-alert uk-alert--warn"' in body, path
        assert "A run is in progress." in body, path
        assert '<a href="/forecast">See the Forecast tab</a>' in body, path
        assert t.count("A run is in progress.") == 1, path


# ----------------------------------------------------------- the page rules

def test_model_pages_print_no_loose_hints():
    """No p.hint paragraph, .pill status or p.warn line is left on the
    tab's pages; the kit carries them."""
    for name in ("model.html", "research_run.html"):
        src = (TEMPLATES / name).read_text()
        assert '<p class="hint"' not in src, name
        assert 'class="pill' not in src, name
        assert '<p class="warn"' not in src, name
    for path in ("/models", "/model/analogue", "/model/pf2s"):
        t = client.get(path).text
        main = t.split('<main id="main"', 1)[1].split("</main>", 1)[0]
        assert '<p class="hint' not in main, path


def test_models_sheet_is_linked_and_scoped():
    t = client.get("/models").text
    assert '<link rel="stylesheet" href="/static/tabs/models.css">' in t
    css = (Path(__file__).resolve().parents[1] / "ui" / "static" / "tabs"
           / "models.css").read_text()
    body = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    for sel in re.findall(r"([^{}]+)\{", body):
        for part in sel.split(","):
            part = part.strip()
            if not part or part.startswith("@") or part in ("from", "to"):
                continue
            # every rule reaches an md- class (never a kit class alone)
            assert "md-" in part, part

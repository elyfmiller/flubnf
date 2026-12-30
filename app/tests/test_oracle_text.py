"""The Oracle SIHRS in words.

  * the donor-bank sentences live only in app/core/oracle_text, whose stream
    must match the library's; no template types the stream itself;
  * every Oracle SIHRS figure the pages print appears, to four places, in
    docs/ORACLE-SIHRS.md with its provenance;
  * the pipeline figure keeps the diagram rules and reaches the model tab
    and Methods, which say what the member is and how it differs from the
    Groundhog;
  * no rendered page names the model as bare SIHRS (except the compartment
    model, the two-strain variant, file names and the BNGL listing);
  * the public site names its mechanistic column for the stored trees.
"""
import json
import re
from html import unescape
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pytest                                              # noqa: E402
from fastapi.testclient import TestClient                  # noqa: E402
from markupsafe import escape                              # noqa: E402

from app.core import oracle_text as ot                     # noqa: E402
from app.core.runs import SIHRS_FILTER                      # noqa: E402
from app.ui import server as srv                           # noqa: E402

REPO = Path(__file__).resolve().parents[2]
DOC = REPO / "docs" / "ORACLE-SIHRS.md"
TEMPLATES = REPO / "app" / "ui" / "templates"
client = TestClient(srv.app)


# ------------------------------------------------------- the one marked place

def test_the_bank_words_follow_the_library_stream():
    from flubnf import oracle_mix
    assert ot.BANK_STREAM == oracle_mix.STREAM, (
        "the Oracle step's shipped donor bank changed: rewrite "
        "app/core/oracle_text.BANK_TEXT, then BANK_STREAM, together")
    # both streams are named wherever the bank is described
    for key in ("phrase", "diagram", "pool", "card"):
        assert "NHSN" in ot.BANK_TEXT[key] and "FluSurv-NET" in ot.BANK_TEXT[key], key
    assert "Groundhog's own" in ot.BANK_TEXT["pool"] and "half and half" in ot.BANK_TEXT["pool"]


def test_the_document_hashes_are_the_librarys():
    from flubnf import oracle
    assert ot.PREREG_SHA256 == oracle.PREREG_SHA256
    assert ot.B2_SHA256 == oracle.B2_SHA256
    assert ot.ADDENDUM_A2_SHA256 == oracle.ADDENDUM_A2_SHA256
    assert ot.ADDENDUM_A3_SHA256 == oracle.ADDENDUM_A3_SHA256


def test_no_template_types_the_bank_itself():
    """The pages name the donor pool's stream only through the global."""
    for name in ("diagrams.html", "methods.html", "model.html", "home.html"):
        src = (TEMPLATES / name).read_text(encoding="utf-8")
        assert ot.BANK_TEXT["diagram"] not in src, name
        assert ot.BANK_TEXT["pool"][:60] not in src, name


# --------------------------------------------------------- sourced figures

def test_every_record_figure_is_in_the_oracle_doc():
    doc = DOC.read_text(encoding="utf-8")
    for key, r in ot.RECORD.items():
        for field in ("oracle", "filter"):
            assert ot.fmt(r[field], 4) in doc, (key, field)
        assert ot.cells(r["cells"]) in doc, key
    assert ot.fmt(ot.RECORD_ADMISSIONS_ONLY["both"], 4) in doc
    lo, hi = ot.RECORD_B2_1["reading95"]
    assert f"{lo:+.4f} to {hi:+.4f}" in doc and ot.RECORD_B2_1["outcome"] in doc
    # the three-place figures the pages print are those, rounded
    assert ot.fmt(ot.RECORD["both"]["oracle"]) == "0.731"
    assert ot.fmt(ot.RECORD["both"]["filter"]) == "0.813"
    assert ot.fmt(ot.RECORD_ADMISSIONS_ONLY["both"]) == "0.741"


_B2_SCORES = (Path("~/Documents/FluBNF-local/research/groundhog-beta/oracle_member/b2/"
                   "results/screen_b2_scores.json").expanduser())


@pytest.mark.skipif(not _B2_SCORES.is_file(), reason="the B2 screen's scores are not on this machine")
def test_the_record_is_the_b2_screens_own_numbers():
    """RECORD is read from the B2 screen, never typed (shipped member LBGH,
    plain filter NULL, cell counts, member LB and claim B2-1)."""
    d = json.loads(_B2_SCORES.read_text())
    assert d["b2_frozen_sha256"] == ot.B2_SHA256
    rt, ps = d["relwis_tables"], d["per_season"]
    scope = {"2023-24": "2023-24", "2024-25": "2024-25", "2025-26": "2025-26",
             "both": "active2", "three": "pooled3"}
    for key, sc in scope.items():
        assert ot.RECORD[key]["oracle"] == rt["LBGH"]["common"][sc], key
        assert ot.RECORD[key]["filter"] == rt["NULL"]["common"][sc], key
        assert ot.RECORD[key]["cells"] == ps[sc]["cells_common"], key
    assert ot.RECORD_ADMISSIONS_ONLY["both"] == rt["LB"]["common"]["active2"]
    r = d["readings"]["claim_B2_1_BEATS_THE_FROZEN_MEMBER"]
    assert ot.RECORD_B2_1["point"] == r["point"] and ot.RECORD_B2_1["outcome"] == r["outcome"]
    assert list(ot.RECORD_B2_1["reading95"]) == r["reading95"]


# ----------------------------------------------------------- the pipeline

def _pipeline():
    return srv.templates.env.get_template("diagrams.html").module \
        .oracle_pipeline(uid="t")


def test_pipeline_figure_keeps_the_house_rules():
    html = str(_pipeline())
    assert 'role="img"' in html and 'aria-label="Oracle SIHRS pipeline' in html
    assert "<desc>" in html and "<title>" not in html
    assert 'stroke="currentColor"' in html          # ink follows the theme
    for token in ("var(--slate)", "var(--gold)", "var(--warn)"):
        assert token in html, token
    assert "var(--bad)" not in html                 # red stays semantic
    assert "svgt-sm" in html and 'font-size="' not in html
    # the stages, in order, and the donor pool's stream from the global
    stages = ["Weekly fit", "Filter forecast", "Growth blend",
              "Oracle SIHRS", "Donor pool"]
    drawing = html[html.index("</defs>"):]
    at = [drawing.index(s) for s in stages]
    assert at[:4] == sorted(at[:4])
    assert ot.BANK_TEXT["diagram"] in html
    # every label fits its 210-unit box at the A+ step (22 characters)
    for line in re.findall(r'class="svgt-sm"[^>]*>([^<]+)<', html):
        assert len(unescape(line)) <= 22, line


def test_pipeline_and_blend_equation_reach_the_model_tab_and_methods():
    for page in ("/models", "/methods"):
        t = client.get(page).text
        # the wide drawing once, and once the phone's top-to-bottom one
        # (nau.css shows one or the other), inside one scrolling region
        assert t.count('aria-label="Oracle SIHRS pipeline:') == 1, page
        assert t.count('<svg class="pipe-v"') == 1, page
        assert t.count('aria-label="Oracle SIHRS pipeline (scrolls)"') == 1, page
        assert "the growth blend" in t, page
    # the donor pool's full description lives on Methods
    assert str(escape(ot.BANK_TEXT["pool"])) in client.get("/methods").text


# ------------------------------------------------ what the pages now say

def test_model_tab_describes_the_member_as_it_is():
    t = " ".join(client.get("/models").text.split())
    for needle in ("SIHRS compartment model", "particle filter",
                   "August 1", "geometric mean", "same calendar week",
                   "one donor growth path", "own current state",
                   "calendar-donor principle the Groundhog uses",
                   "donor growth ratios to the last observed count",
                   "separate models", "frozen-specification replication",
                   "prospective test is the 2026-27 season",
                   "0.731 against SIHRS (Liu-West filter)'s 0.813",
                   "0.767 against 0.840 in 2023-24", "0.738 against 0.819",
                   "9,279 cells", "How the forecast is made",
                   "The compartment model the filter fits"):
        assert needle in t, needle


def test_methods_carries_the_oracle_step_card():
    t = " ".join(client.get("/methods").text.split())
    assert 'id="oracle"' in t
    for needle in ("The Oracle step", "One donor per sample",
                   "How it relates to the Groundhog",
                   # the why, in its own fold (it was a bold "Why." lead)
                   "Why blend in past seasons",
                   "past seasons at the same calendar week show how seasons",
                   "frozen by a pre-registration", ot.PREREG_SHA256[:16],
                   ot.B2_SHA256[:16],
                   "0.697", "0.794", "0.781", "0.843", "0.731", "0.813",
                   "0.767", "0.840", "0.738", "0.819", "0.741",
                   "only one earlier NHSN season (2022-23) is admissible",
                   "includes zero",
                   "flubnf retro --oracle none"):
        assert needle in t, needle
    # the three-season table's mechanistic row is the shipped member; the
    # filter alone is its ablation, in the row's "?"
    assert "(the Oracle SIHRS before its step)" not in t
    perf = t[t.index('<div class="card" id="performance">'):]
    perf = perf[:perf.index('id="stack"')]
    assert "<td>Oracle SIHRS" in perf
    for s in ("2023-24", "2024-25", "2025-26"):
        assert ot.fmt(ot.RECORD[s]["oracle"]) in perf, s
    assert ot.fmt(ot.RECORD["three"]["oracle"]) in perf
    assert "0.840, 0.797 and 0.846" in perf


# --------------------------------------- the member's name on every page

def test_the_filter_without_the_step_has_one_name():
    """Its earlier names are written nowhere a person reads: in no page's
    source outside a comment, and on no page as a label."""
    from app.core import custom_run, site_build
    from app.ui import datasets_ui
    pf = "pf"
    assert {SIHRS_FILTER, site_build.PF_LABEL_FILTER, datasets_ui.FILTER,
            datasets_ui.MEMBER_NAMES[pf], datasets_ui.PANEL_GROUPS["fit"],
            custom_run.MEMBER_LABELS[pf]} == {"SIHRS (Liu-West filter)"}
    root = Path(__file__).resolve().parents[2]
    old = re.compile(r"Particle filter alone|plain SIHRS")
    told = [str(f.relative_to(root))
            for d in ("app/core", "app/ui", "flubnf")
            for f in sorted((root / d).rglob("*"))
            if f.suffix in (".py", ".html", ".js", ".md")
            and old.search(f.read_text(encoding="utf-8"))]
    assert told == []
    # "plain filter" and "filter alone" stay words of comments, of the
    # command line and of a run's recorded setting, never of a page
    old = re.compile(r"plain\W+(particle )?filter|(particle|Liu-West) filter alone"
                     r"|>(Particle|The Liu-West) filter needs", re.I)
    ui = root / "app" / "ui"
    pages = {f.name: re.sub(r"\{#.*?#\}|<!--.*?-->", "",
                            f.read_text(encoding="utf-8"), flags=re.S)
             for f in sorted((ui / "templates").glob("*.html"))}
    site = (root / "app" / "core" / "site_page.py").read_text(encoding="utf-8")
    pages["site_page.py"] = re.sub(r"(?m)^\s*#.*$", "", site)
    pages["models"] = client.get("/models").text
    assert {n: m.group(0) for n, t in pages.items()
            if (m := old.search(t))} == {}
    assert f'>{SIHRS_FILTER}</th>' in pages["methods.html"]
    # (the Forecast form's rows take it from the code: test_member_rows)
    assert f"{SIHRS_FILTER}: median" in pages["sandbox.html"]
    assert 'filter_name ~ " needs' in pages["home_own.html"]
    assert SIHRS_FILTER in pages["models"]
    # the site's fan: its legend (script) and the sentence under it
    assert f": '{SIHRS_FILTER}';" in pages["site_page.py"]
    assert not re.search(r"""["']particle filter["']""", pages["site_page.py"])
    from app.core.site_page import _mech
    mech = _mech(site_build.PF_LABEL_FILTER)
    assert {mech["name"], mech["the"], mech["plain"]} == {SIHRS_FILTER}


#: what may still say SIHRS without "Oracle " on a page a person reads: the
#: compartment model the member is built on, the research two-strain
#: variant of it, file names, and the filter without the Oracle step by its
#: one name (runs.SIHRS_FILTER; exported as FluBNF-SIHRS)
_ALLOWED = re.compile(
    r"SIHRS compartment|[Tt]wo-strain SIHRS|SIHRS circuits|SIHRS_pop\w*"
    r"|ORACLE-SIHRS\.md|OracleSIHRS|FluBNF-SIHRS|"
    + re.escape(SIHRS_FILTER))


def test_no_page_names_the_model_as_bare_sihrs():
    pages = ("/", "/methods", "/models", "/model/analogue", "/model/pf2s",
             "/forecast", "/retro", "/runs", "/output", "/data", "/sandbox")
    for page in pages:
        html = client.get(page).text
        # the BNGL listing is the template file shown as stored: its bytes
        # are the record's and are not renamed
        html = re.sub(r"<pre>.*?</pre>", "", html, flags=re.S)
        text = " ".join(html.split())
        for m in re.finditer(r"(?<!Oracle )SIHRS", text):
            window = text[max(0, m.start() - 12):m.end() + 18]
            assert _ALLOWED.search(window), (page, window)


# ------------------------------------------ the public site's column name

def test_site_names_the_mechanistic_column_for_what_the_trees_store(tmp_path):
    from app.core import retro
    from app.core import site_build as sb
    plain = tmp_path / "2024-25"
    (plain / "weeks" / "2024-11-16").mkdir(parents=True)
    retro.write_meta(plain, {"settings": {"engine": "pf"}})
    member = tmp_path / "2025-26"
    (member / "weeks" / "2025-11-15").mkdir(parents=True)
    (member / "weeks" / "2025-11-15" / "oracle.json").write_text(
        json.dumps({"applied": True}))
    by_meta = tmp_path / "2026-27"
    (by_meta / "weeks").mkdir(parents=True)
    retro.write_meta(by_meta, {"settings": {"oracle": "applied"}})
    research = tmp_path / "2023-24"
    (research / "weeks" / "2023-11-04").mkdir(parents=True)
    (research / "weeks" / "2023-11-04" / "oracle.json").write_text("{}")
    retro.write_meta(research, {"settings": {
        "oracle": "none (the plain filter, a research run)"}})

    assert not sb.tree_carries_oracle(plain)
    assert sb.tree_carries_oracle(member)
    assert sb.tree_carries_oracle(by_meta)
    assert not sb.tree_carries_oracle(research)
    # no run record to say so: the week's own oracle.json decides, and a
    # plain-filter research week writes one with "applied": false
    unrecorded = tmp_path / "2022-23"
    (unrecorded / "weeks" / "2022-11-05").mkdir(parents=True)
    (unrecorded / "weeks" / "2022-11-05" / "oracle.json").write_text(
        json.dumps({"applied": False, "reason": "oracle = none"}))
    assert not sb.tree_carries_oracle(unrecorded)
    # a file that holds something else says nothing, and breaks no page
    broken = tmp_path / "2021-22"
    (broken / "weeks" / "2021-11-06").mkdir(parents=True)
    for held in ("[]", '"applied"', "null", "{"):
        (broken / "weeks" / "2021-11-06" / "oracle.json").write_text(held)
        assert not sb.tree_carries_oracle(broken)
    # the public site's per-week fan name reads the same flag (build_outlook)
    assert sb._week_applied(member / "weeks" / "2025-11-15")
    assert not sb._week_applied(unrecorded / "weeks" / "2022-11-05")
    assert not sb._week_applied(plain / "weeks" / "2024-11-16")
    assert sb.pf_label({"a": {"root": member}, "b": {"root": by_meta}}) \
        == sb.PF_LABEL_ORACLE
    assert sb.pf_label({"a": {"root": plain}, "b": {"root": research}}) \
        == sb.PF_LABEL_FILTER
    # seasons that differ: a column of neither name, each season named
    assert sb.pf_label({"a": {"root": member}, "b": {"root": plain}}) \
        == sb.PF_LABEL_MIXED
    assert [sb.season_pf_label(r) for r in (member, plain)] == \
        [sb.PF_LABEL_ORACLE, sb.PF_LABEL_FILTER]
    # no season scored the filter: the member, as an unfitted run's name
    assert sb.pf_label({}) == sb.PF_LABEL_ORACLE
    checks = sb.cross_check(
        [{"season": "2024-25", "models": {"pf": {"rel": 0.797}}}],
        {"2024-25": {"app_rel": 0.797}}, sb.PF_LABEL_FILTER)
    assert checks[0]["what"] == f"2024-25 {SIHRS_FILTER} relWIS"

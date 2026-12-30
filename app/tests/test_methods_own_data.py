"""Methods' card on your own data, and the research badge a run on your own
data no longer wears."""
import json
from pathlib import Path

from fastapi.testclient import TestClient

from app import ui
from app.core import runs as R
from app.ui import source
from app.ui.server import app

client = TestClient(app, base_url="http://127.0.0.1")

OWN = json.dumps({"forecast_date": "2098-01-10", "engine": "analogue",
                  "extra": {"dataset": {"id": "x-1", "name": "Clinic"}}})
PLAIN = json.dumps({"forecast_date": "2098-01-10", "engine": "both",
                    "extra": {"oracle": "none"}})


def _order(html: str) -> list:
    return [k for _, k in sorted((html.index(f'id="{k}"'), k)
                                 for k in ("own-data", "purpose", "sihrs"))]


def test_methods_opens_on_the_source_shown(monkeypatch, tmp_path):
    monkeypatch.setattr(R, "APP_STATE", tmp_path / "state")
    source.remember(source.OWN)
    html = client.get("/methods").text
    assert _order(html) == ["own-data", "purpose", "sihrs"]
    assert html.count('id="own-data"') == html.count('href="#own-data"') == 1
    assert "<h2>FluSight forecasts</h2>" in html
    assert '<a href="#purpose">FluSight forecasts</a>' in html
    source.remember(source.HUB)
    html = client.get("/methods").text
    assert _order(html) == ["purpose", "own-data", "sihrs"]
    assert html.count('id="own-data"') == html.count('href="#own-data"') == 1
    assert "<h2>Purpose</h2>" in html


def test_the_contents_row_lists_the_cards_in_their_order(monkeypatch,
                                                         tmp_path):
    monkeypatch.setattr(R, "APP_STATE", tmp_path / "state")
    for s in (source.OWN, source.HUB):
        source.remember(s)
        html = client.get("/methods").text
        toc = html[html.index('class="mt-toc"'):html.index("</nav>",
                                                html.index('class="mt-toc"'))]
        names = [p.split('"')[0] for p in toc.split('href="#')[1:]]
        at = [html.index(f'id="{n}"') for n in names]
        assert at == sorted(at), names


def test_the_public_site_keeps_its_page():
    from app.ui.templating import templates
    from app.ui.versions import VERSIONS
    html = templates.env.get_template("methods.html").render(
        versions=VERSIONS, settings_ref=[], settings_fixed=[])
    assert 'own-data' not in html and "<h2>Purpose</h2>" in html


def test_the_minimum_said_is_the_engines():
    from flubnf.analogue import MIN_DONORS
    card = (Path(ui.__file__).parent / "templates"
            / "_methods_own.html").read_text(encoding="utf-8")
    assert f"at least {MIN_DONORS} such weeks" in card


def test_a_run_on_your_own_data_is_not_badged_research():
    assert R.is_research(OWN) and not R.badged_research(OWN)
    assert R.is_research(PLAIN) and R.badged_research(PLAIN)
    for bad in ("", "{", "[]", '{"extra": 3}'):
        assert R.badged_research(bad) is False, bad
    from app.ui import shared
    assert "research" not in shared._run_label("20980110T120000-abcdef", OWN)
    assert "research" in shared._run_label("20980110T120000-abcdef", PLAIN)


def test_the_pages_badge_a_research_run_and_not_one_on_your_own_data(
        monkeypatch, tmp_path):
    monkeypatch.setattr(R, "APP_STATE", tmp_path / "state")
    led, ids = R.Ledger(), {}
    for name, extra in (("own", {"dataset": {"id": "x-1", "name": "Clinic"}}),
                        ("plain", {"oracle": "none"})):
        spec = R.RunSpec(engine="analogue", locations=["x"],
                         forecast_date="2098-01-10", extra=extra)
        ids[name] = led.open_run(spec, tmp_path / name, {})
    rows = client.get("/runs").text.split("<tr data-st=")[1:]
    assert len(rows) == 2
    for row in rows:
        own = f"/runs/{ids['own']}" in row
        assert ("data-research" in row.split(">", 1)[0]) is not own
    assert "research" not in _title(client.get(f"/runs/{ids['own']}").text)
    assert "research" in _title(client.get(f"/runs/{ids['plain']}").text)


def _title(html: str) -> str:
    """The run page's heading, its badges included."""
    return html.split("<h1", 1)[1].split("</div>", 1)[0]


def test_the_donors_are_said_to_be_earlier_seasons():
    from app.ui import state
    words = " ".join((state.UI_DIR / "templates" / "_methods_own.html")
                     .read_text(encoding="utf-8").split())
    assert "earlier seasons" in words and "earlier weeks" not in words

"""The header's switch between your data and the FluSight hub
(app/ui/source.py): which source each page shows, what the tab links carry,
what is remembered, and what a console with no memory opens on."""
import json
import re

import pytest

from app.core import datasets as D
from app.ui import source
from test_datasets_ui import client, isolated, stored        # noqa: F401

DEFAULT = source.default        # the real one: conftest stands in for it
TWO = ("/data", "/forecast", "/output", "/retro")
ONE = ("/storage", "/models", "/methods", "/sandbox")


def _header(html: str) -> dict:
    nav = html.split('aria-label="Data source">', 1)[1].split("</nav>", 1)[0]
    return {"now": re.search(r'aria-current="true">([^<]+)<', nav).group(1),
            "to": re.search(r'<a href="([^"]+)">([^<]+)</a>', nav).groups(),
            "tabs": re.findall(r'<a class="tab[^"]*" href="([^"]+)"', html)}


def _memory():
    try:
        return json.loads(source._path().read_text())
    except OSError:
        return {}


@pytest.mark.parametrize("path", TWO)
def test_each_tab_has_a_view_for_each_source(path):
    hub = _header(client.get(path).text)
    assert hub["now"] == "FluSight"
    assert hub["to"] == (f"{path}?tab=own", "Your data")
    assert hub["tabs"] == ["/", *TWO, *ONE]              # as they always were
    own = _header(client.get(f"{path}?tab=own").text)
    assert own["now"] == "Your data" and own["to"] == (path, "FluSight")
    assert own["tabs"] == ["/", *(f"{p}?tab=own" for p in TWO), *ONE]


def test_the_views_do_not_mix():
    own, hub = client.get("/data?tab=own").text, client.get("/data").text
    assert 'id="datasets"' in own and "data-dsup" in own
    assert "hubcard" not in own and 'id="archive-legend"' not in own
    assert "hubcard" in hub and 'id="datasets"' not in hub
    own, hub = client.get("/?tab=own").text, client.get("/?tab=hub").text
    assert "Forecast your own" in own and "hubverse format" in own
    assert "US categorical forecast" not in own
    assert "US categorical forecast" in hub


@pytest.mark.parametrize("path", ("/", *ONE))
def test_a_page_with_one_view_keeps_the_source_last_shown(path):
    client.get("/forecast?tab=own")
    got = _header(client.get(path).text)
    assert got["now"] == "Your data"
    assert got["to"] == ("/?tab=hub", "FluSight")
    client.get("/forecast")
    got = _header(client.get(path).text)
    assert got["now"] == "FluSight" and got["to"] == ("/?tab=own", "Your data")


def test_every_tab_opens_the_dataset_last_opened():
    a = stored(name="Alpha")
    b = D.ingest(b"date,target_group,value\n" + b"".join(
        b"2024-0%d-%02d,x,%d\n" % (m, d, m + d) for m, d in (
            (6, 1), (6, 8), (6, 15), (6, 22), (6, 29), (7, 6), (7, 13))),
        "Beta", kind="count")
    first = [d.id for d in D.list_datasets()][0]
    other = b if first == a.id else a

    def lands(path):
        return client.get(f"{path}?tab=own",
                          follow_redirects=False).headers.get("location")
    assert lands("/forecast") == f"/forecast?source={first}"
    client.get(f"/data?source={other.id}")
    assert lands("/forecast") == f"/forecast?source={other.id}"
    assert lands("/retro") == f"/retro?dataset={other.id}"
    assert f'name="source" value="{other.id}"' in \
        client.get("/data?tab=own").text
    assert f"{other.name}, through" in client.get("/?tab=own").text
    # the FluSight pages in between forget neither
    client.get("/forecast")
    assert lands("/forecast") == f"/forecast?source={other.id}"
    # a deleted one is not opened
    D.delete(other.id)
    assert lands("/forecast") == f"/forecast?source={first}"


def test_only_a_change_is_written(monkeypatch):
    client.get("/forecast")
    client.get("/data")
    assert _memory() == {}                # what this console shows anyway
    client.get("/data?tab=own")
    assert _memory() == {"source": "own"}
    before = source._path().stat().st_mtime_ns
    client.get("/output?tab=own")
    assert source._path().stat().st_mtime_ns == before
    client.get("/data")
    assert _memory() == {"source": "hub"}


def test_a_damaged_memory_is_no_memory():
    for text in ("", "[]", '{"source": 3, "dataset": ["x"]}', "{"):
        source._path().parent.mkdir(parents=True, exist_ok=True)
        source._path().write_text(text)
        assert source.current() == "hub" and source.dataset() == ""
        assert client.get("/").status_code == 200


def test_a_new_console_opens_on_your_data_and_one_with_runs_on_flusight(
        tmp_path, monkeypatch):
    from app.core import runs
    monkeypatch.setattr(source, "default", DEFAULT)
    monkeypatch.setattr(runs, "APP_STATE", tmp_path / "state")
    assert source.current() == "own"
    assert not (tmp_path / "state").exists()          # asking writes nothing
    assert "Forecast your own" in client.get("/").text
    led = runs.Ledger()

    def run(**extra):
        spec = runs.RunSpec(engine="analogue", locations=["x"],
                            forecast_date="2024-01-06", extra=extra)
        led.open_run(spec, tmp_path / "w", {})
    run(dataset={"id": "kids-1", "digest": "1", "name": "Kids"})
    assert source.current() == "own"                  # an own-data run
    run()
    assert source.current() == "hub"
    # the choice made since outranks it
    client.get("/data?tab=own")
    assert source.current() == "own"


def test_the_shortcuts_follow_the_source():
    """The keyboard's tab table is read by address: an own-data tab's
    carries ?tab=own, which the lookup drops."""
    html = client.get("/data?tab=own").text
    assert "KEYS[a.getAttribute('href').split('?')[0]]" in html


def test_a_runs_page_shows_the_runs_source(tmp_path, monkeypatch):
    from app.core import runs
    monkeypatch.setattr(runs, "APP_STATE", tmp_path / "state")
    led = runs.Ledger()
    ids = {}
    for key, extra in (("own", {"dataset": {"id": "kids-1", "digest": "1",
                                            "name": "Kids"}}),
                       ("hub", {})):
        spec = runs.RunSpec(engine="analogue", locations=["x"],
                            forecast_date="2024-01-06", extra=extra)
        ids[key] = led.open_run(spec, tmp_path / "w", {})
    assert _header(client.get(f"/runs/{ids['own']}").text)["now"] == \
        "Your data"
    assert _header(client.get(f"/runs/{ids['hub']}").text)["now"] == \
        "FluSight"

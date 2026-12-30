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
    said, nav = re.search(r'aria-label="Data source, now ([^"]+)">(.*?)</nav>',
                          html, re.S).groups()
    now = re.search(r'aria-current="true">([^<]+)<', nav).group(1)
    assert said == now              # read out with the switch's name
    return {"now": now,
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


def test_a_flusight_console_stays_on_flusight_when_its_ledger_is_cleared(
        tmp_path, monkeypatch):
    """What a console opens on is read from its ledger until a page has
    been shown; a new console's own opening is no choice."""
    monkeypatch.setattr(source, "default", lambda: "own")
    client.get("/")
    assert _memory() == {}
    monkeypatch.setattr(source, "default", lambda: "hub")
    client.get("/")
    assert _memory() == {"source": "hub"}
    monkeypatch.setattr(source, "default", lambda: "own")      # cleared
    assert source.current() == "hub"


def test_stop_returns_to_the_page_of_what_was_running(monkeypatch):
    from app.ui import state

    def lands():
        return client.post("/run/stop",
                           follow_redirects=False).headers["location"]
    ds = stored()
    monkeypatch.setitem(state._status, "workroot", None)
    monkeypatch.setitem(state._status, "stop_requested", False)
    monkeypatch.setitem(state._status, "running", "starting")
    monkeypatch.setitem(state._status, "dataset_id", ds.id)
    client.get("/forecast")
    assert lands() == f"/forecast?source={ds.id}#results"
    monkeypatch.setitem(state._status, "dataset_id", "")
    client.get("/data?tab=own")
    assert lands() == "/forecast#results"
    # nothing running any more: the source last shown
    monkeypatch.setitem(state._status, "running", "")
    assert lands() == "/forecast?tab=own#results"
    client.get("/data")
    assert lands() == "/forecast#results"


def test_a_shared_pages_way_to_forecast_keeps_the_source():
    client.get("/data?tab=own")
    assert 'href="/forecast?tab=own">Run a forecast' in \
        client.get("/runs").text
    client.get("/data")
    assert 'href="/forecast">Run a forecast' in client.get("/runs").text


def test_setup_is_on_both_homes_and_your_datas_asks_for_no_hub(monkeypatch):
    import flubnf.settings as st
    monkeypatch.setattr(st, "check", lambda verbose=True: [
        ("FLUBNF_HUB", "/x/hub", "hub"), ("perl", "perl", "Perl")])
    hub, own = client.get("/?tab=hub").text, client.get("/?tab=own").text
    for page in (hub, own):
        assert page.count('id="h-hm-setup"') == 1
        assert 'aria-label="Not installed on this machine"' in page
    assert "FluSight data</span>" in hub
    assert "FluSight data</span>" not in own and "Perl</span>" in own


def test_your_data_page_with_no_dataset_carries_no_hub_series(monkeypatch):
    from app.ui.routes import data
    real = data.templates.TemplateResponse
    monkeypatch.setattr(
        data.templates, "TemplateResponse",
        lambda req, name, ctx, **k: real(req, name, {
            **ctx, "series_json": '{"dates": []}', "sel_loc": "Arizona"}, **k))
    assert "const VSERIES" not in client.get("/data?tab=own").text


def test_a_damaged_dataset_is_not_stored_rather_than_an_error():
    ds = stored()
    (D.ROOT / ds.id / "meta.json").write_text("{")
    for url in (f"/data?source={ds.id}", f"/forecast?source={ds.id}",
                f"/retro?dataset={ds.id}", "/?tab=own"):
        assert client.get(url).status_code == 200, url


def test_the_newest_forecast_is_of_the_dataset_the_steps_name(monkeypatch):
    from app.ui.routes import output
    ds = stored(name="Alpha")
    row = {"run_id": "20240706T000000-aaaaaa", "asof": "2024-07-06",
           "name": {"text": "x"}, "files": []}
    row["dataset_id"] = "beta-000000000000"
    monkeypatch.setattr(output, "own_forecasts", lambda today=None: [
        {**row, "dataset": "Beta"}, {
            **row, "dataset": "Alpha", "dataset_id": ds.id,
            "run_id": "20240705T000000-bbbbbb"}])
    page = client.get("/?tab=own").text
    assert page.count("uk-step--done") == 2
    assert 'href="/runs/20240705T000000-bbbbbb">Open' in page
    monkeypatch.setattr(output, "own_forecasts", lambda today=None: [
        {**row, "dataset": "Beta"}])
    page = client.get("/?tab=own").text
    assert "<b>Beta</b>" in page                    # the newest there is
    assert page.count("uk-step--done") == 1         # Alpha has none


@pytest.mark.parametrize("path", ONE)
def test_any_first_page_of_a_flusight_console_is_remembered(path,
                                                            monkeypatch):
    monkeypatch.setattr(source, "default", lambda: source.HUB)
    monkeypatch.setattr(source, "from_ledger", lambda: source.HUB)
    client.get(path)
    assert _memory() == {"source": "hub"}
    source._path().unlink()
    monkeypatch.setattr(source, "default", lambda: source.OWN)
    client.get(path)
    assert _memory() == {}              # a new console: no choice made yet


def test_a_ledger_that_cannot_be_read_opens_on_flusight(tmp_path,
                                                        monkeypatch):
    from app.core import runs
    monkeypatch.setattr(runs, "APP_STATE", tmp_path)
    (tmp_path / "ledger.sqlite").write_bytes(b"not a database, 100 bytes" * 9)
    assert DEFAULT() == source.HUB
    # shown, and not kept: it says nothing of the console once read
    assert source.header()["source"] == source.HUB
    assert _memory() == {}


@pytest.mark.parametrize("meta", [
    "[]", "null", "{}", '{"name": 3}',
    # one of its parts gone, or not its own
    {"date_range": None}, {"id": None}, {"id": "other-000000000000"},
    {"vintages": []}, {"has_population": None}, {"has_as_of": None},
    {"groups": [{"key": "c01"}]}], ids=str)
def test_a_record_that_is_not_one_is_not_stored(meta):
    ds = stored()
    p = ds.path / "meta.json"
    if isinstance(meta, dict):
        m = {**json.loads(p.read_text(encoding="utf-8")), **meta}
        meta = json.dumps({k: v for k, v in m.items() if v is not None})
    p.write_text(meta, encoding="utf-8")
    for url in (f"/data?source={ds.id}", f"/forecast?source={ds.id}",
                f"/retro?dataset={ds.id}", "/?tab=own", "/data?tab=own"):
        assert client.get(url).status_code == 200, url
    assert D.list_datasets() == []


def test_a_page_keeps_its_scroll_for_each_source():
    def key(url):
        return re.search(r"const SCY=(.*?);", client.get(url).text).group(1)
    assert key("/data") != key("/data?tab=own")
    assert key("/data?tab=own").endswith('"own"')
    # a page saved to a file has no header and so no source
    from app.ui.templating import templates
    html = templates.env.get_template("base.html").render(export=True)
    assert "const SCY='scy:'+location.pathname+':'+\"\";" in html


def test_the_first_checks_reload_flusights_home():
    from app.ui import state
    html = (state.UI_DIR / "templates" / "home.html").read_text(
        encoding="utf-8")
    assert "location.replace('/?tab=hub')" in html


def test_your_datas_home_links_its_own_setup(monkeypatch):
    from app.ui.routes import home
    monkeypatch.setattr(home, "_start_pf_state", lambda: "missing")
    html = client.get("/?tab=own").text
    assert '<a href="#h-hm-setup">Setup</a>' in html
    assert 'id="h-hm-setup"' in html

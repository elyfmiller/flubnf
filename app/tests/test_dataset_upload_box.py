"""The upload box (templates/_dataset_upload.html, static/dataset_upload.js,
POST /data/datasets/check): on the Data tab, which the Forecast and
Retrospective tabs' "Upload a dataset" open; an instant check that stores
nothing and shows every problem, a column mapping or a preview led by what
can forecast it; "Save and set up forecast" and "Save and set up replay"
store the file and open it with sensible defaults.

No hub and no engine: FLUBNF_HUB=/nonexistent; the store lives in tmp_path.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.core.runs as runs_mod
from app.core import datasets as D
from app.ui import datasets_ui as DU
from app.ui import server as srv
from app.ui import retro_seasons as ui_retro_seasons
from app.ui import shared as ui_shared
from app.ui import state as ui_state

from test_dataset_engines import grouped_bytes         # noqa: E402

client = TestClient(srv.app)
STATIC = Path(__file__).resolve().parents[1] / "ui" / "static"
NODE = shutil.which("node") or "/opt/node22/bin/node"


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(D, "ROOT", tmp_path / "datasets")
    monkeypatch.setattr(runs_mod, "APP_STATE", tmp_path / "state")
    monkeypatch.setattr(ui_retro_seasons, "RETRO_ROOT", tmp_path / "retro")
    status = dict(ui_state._status)
    ui_state._status["running"] = None
    ui_state._status.pop("flash", None)
    DU._LAST.clear()
    DU._REPLAY.clear()
    DU._STORED.clear()
    ui_shared._invalidate_scans()
    yield
    ui_state._status.clear()
    ui_state._status.update(status)
    DU._LAST.clear()
    DU._REPLAY.clear()
    DU._STORED.clear()
    ui_shared._invalidate_scans()


def check(raw, name="kids.csv", where="data", **data):
    return client.post(f"/data/datasets/check?where={where}",
                       files={"file": (name, raw, "text/csv")}, data=data)


def store(raw, name="Kids", **data):
    return client.post("/data/datasets",
                       files={"file": ("kids.csv", raw, "text/csv")},
                       data={"name": name, **data}, follow_redirects=False)


def boxes(page):
    return re.findall(r'<form[^>]*data-dsup data-where="(\w+)"', page)


#: a check's preview is shown (it stores nothing); its outcome line says
#: which models can forecast the file (test_dataset_sufficiency)
READY = '>Preview</h3>'
#: the mark an unset column or target select once wore beside its label;
#: the select's own "choose…" says it
CHOOSE_MARK = '<span class="uk-badge-t">choose</span>'


def fact(html, label):
    """One of the preview's labelled values (tips.stat) as plain text:
    the value, its unit and any badge beside it."""
    m = re.search(r'<div class="uk-stat[^"]*"><dt>' + re.escape(label)
                  + r'(?:<span class="tip">.*?</span></span>)?</dt><dd>(.*?)'
                  r"</dd></div>", html, flags=re.DOTALL)
    assert m, label
    return " ".join(re.sub(r"<[^>]+>", " ", m.group(1)).split())


# -------------------------------------------------------- one shared box

def test_the_box_is_on_the_data_tab_and_the_forms_link_to_it():
    """One upload box, on the Data tab; the Forecast and Retrospective
    tabs' Your data link to it, and it comes back to them (the 2026-11-27
    user review, C7: two upload places, and a preview squeezed beside
    another dataset's form)."""
    for url, link in (("/forecast?tab=own", "/data?then=forecast#datasets"),
                      ("/retro?tab=own", "/data?then=replay#datasets")):
        page = client.get(url).text
        assert boxes(page) == [], url
        assert 'src="/static/dataset_upload.js"' not in page, url
        assert "No datasets yet" in page, url
        assert f'<a class="btn gold" href="{link}">Upload a dataset</a>' \
            in page, url
    for url in ("/data?tab=own", "/data?then=forecast", "/data?then=replay"):
        where = "data"
        page = client.get(url).text
        assert boxes(page) == [where], url
        assert page.count('src="/static/dataset_upload.js"') == 1, url
        # two zones side by side: one weekly CSV, and snapshot files
        assert (f'<label class="dsdrop" for="dsup-{where}-file" '
                'data-drop="one">') in page
        assert (f'<label class="dsdrop" for="dsup-{where}-snap" '
                'data-drop="snap">') in page
        assert page.index('data-drop="one"') < page.index('data-drop="snap"')
        # shown (instead of the title) while a file is dragged over
        assert '<span class="dsdrop-on" aria-hidden="true">Drop to check' \
            in page
        # not required: the other zone may hold the files (the server
        # asks for a file when neither does)
        assert (f'<input type="file" name="file" id="dsup-{where}-file" '
                'data-one accept=') in page
        assert (f'<input type="file" name="snapshots" id="dsup-{where}-snap" '
                'data-snap multiple accept=') in page
        assert "Drop a CSV here or" in page
        assert "Drop snapshots here or" in page
        assert 'accept=".csv,.tsv,.txt,' in page
        assert "dataset-template.csv" in page
        assert '<option value="" selected>detect</option>' in page
    # the old manual weekday option is gone from every page
    assert "week-start Sundays" not in client.get("/data?tab=own").text


def test_a_dataset_forecast_links_to_the_box_and_the_hub_is_unchanged():
    raw = grouped_bytes()
    loc = store(raw, next="data").headers["location"]
    ds_id = loc.split("source=")[1].split("#")[0]
    page = client.get(f"/forecast?source={ds_id}").text
    assert boxes(page) == []
    link = '<a class="srcpick-upload" href="/data?then=forecast#datasets">'
    assert link in page
    assert page.index(link) < page.index('id="fcform"')
    # a choice alone never loads a page: Use opens it (Run waits for it:
    # test_forecast_runrow), with or without script
    form = page[page.index('id="fc-srcform"'):]
    form = form[:form.index("</form>")]
    assert '<button class="quiet">Use</button>' in form
    assert "<noscript>" not in form and ".submit()" not in page.split(
        'id="fc-srcform"', 1)[1].split("</script>", 1)[0]
    # the hub tab carries no upload box: that is the Your data tab's
    hub = client.get("/forecast").text
    assert 'action="/run"' in hub and "all 53 locations" in hub
    assert boxes(hub) == []


def test_the_script_is_served_and_parses():
    r = client.get("/static/dataset_upload.js")
    assert r.status_code == 200 and "/data/datasets/check" in r.text
    if Path(NODE).exists():
        out = subprocess.run([NODE, "--check", str(STATIC /
                                                   "dataset_upload.js")],
                             capture_output=True, text=True, timeout=60)
        assert out.returncode == 0, out.stderr


#: a DOM just big enough for static/dataset_upload.js: one upload box
#: whose checks answer inferred kind 'count' (or the next of `kinds`, when
#: a step queues some); _drive runs the steps given, then prints what each
#: check posted and the kind select
DOM_STUB = r"""
function El(extra) {
  this.value = ''; this.dataset = {}; this.innerHTML = ''; this.files = null;
  this.on = {}; this.attrs = {};
  this.classList = {add: function () {}, remove: function () {}};
  Object.assign(this, extra || {});
}
El.prototype.addEventListener = function (t, f) {
  (this.on[t] = this.on[t] || []).push(f);
};
El.prototype.fire = function (t, e) {
  var self = this;
  (this.on[t] || []).forEach(function (f) {
    f(Object.assign({target: self, preventDefault: function () {},
                     stopPropagation: function () {}}, e || {}));
  });
};
El.prototype.setAttribute = function (k, v) { this.attrs[k] = v; };
El.prototype.removeAttribute = function (k) { delete this.attrs[k]; };
El.prototype.hasAttribute = function (k) { return k in this.attrs; };
El.prototype.contains = function () { return false; };
El.prototype.focus = function () {};
El.prototype.querySelector = function (q) { return (this.q || {})[q] || null; };
El.prototype.closest = function () { return null; };
var input = new El(), zone = new El(), snap = new El(), snapZone = new El(),
    name = new El(), kind = new El(), auto = new El(), out = new El(),
    status = new El(), go = new El();
var form = new El({q: {'[data-one]': input, '[data-drop="one"]': zone,
  '[data-snap]': snap, '[data-drop="snap"]': snapZone,
  '[data-name]': name, '[data-kind]': kind, '[data-kind-auto]': auto,
  '[data-result]': out, '[data-dsup-status]': status,
  '.dsup-go button': go}});
function FormData(f) {
  this.d = f ? {file: input.files && input.files[0],
                snapshots: snap.files && snap.files[0], name: name.value,
                kind: kind.value, kind_auto: auto.value} : {};
}
FormData.prototype.get = function (k) { return this.d[k]; };
FormData.prototype.set = function (k, v) { this.d[k] = v; };
FormData.prototype.delete = function (k) { delete this.d[k]; };
FormData.prototype.append = function (k, v, n) {
  (this.d[k + '[]'] = this.d[k + '[]'] || []).push(n);
};
var posted = [], kinds = [];
function fetch(url, opts) {
  posted.push({file: opts.body.d.file && opts.body.d.file.name,
               files: opts.body.d['snapshots[]'] || null,
               status: status.textContent,
               kind: opts.body.d.kind, kind_auto: opts.body.d.kind_auto});
  var k = kinds.length ? kinds.shift() : 'count';
  return Promise.resolve({json: function () {
    return Promise.resolve({html: '', status: '', inferred_kind: k});
  }});
}
var window = {addEventListener: function () {}};
var document = {readyState: 'complete', activeElement: null,
  getElementById: function () { return null; },
  querySelectorAll: function () { return [form]; }};
var settle = function () { return new Promise(function (r) { setTimeout(r, 0); }); };
"""


def _drive(steps: str) -> dict:
    """Run the upload box's script on DOM_STUB, then `steps` (an async
    body using input, zone, kind and settle()); what the checks posted
    and where the kind select ended."""
    src = (STATIC / "dataset_upload.js").read_text()
    prog = (DOM_STUB + src + "\n(async function () {\n" + steps
            + "\nawait settle();\nconsole.log(JSON.stringify({posted: "
            "posted, kind: kind.value, auto: auto.value}));\n})();\n")
    out = subprocess.run([NODE, "-e", prog], capture_output=True, text=True,
                         timeout=60, check=False)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout.strip().splitlines()[-1])


@pytest.mark.skipif(not Path(NODE).exists(), reason="node not available")
def test_a_new_file_forgets_the_kind_picked_for_the_last():
    """'Values are: rates' picked by hand for one file stayed picked (and
    was posted as declared) for the next file chosen or dropped."""
    got = _drive("""
      input.files = [{name: 'a.csv'}]; input.fire('change'); await settle();
      kind.value = 'rate'; kind.fire('change'); await settle();
      input.files = [{name: 'b.csv'}]; input.fire('change'); await settle();
      kind.value = 'rate'; kind.fire('change'); await settle();
      zone.fire('drop', {dataTransfer: {types: ['Files'],
                                        files: [{name: 'c.csv'}]}});
    """)
    posted = got["posted"]
    assert [p["file"] for p in posted] == ["a.csv", "a.csv", "b.csv",
                                           "b.csv", "c.csv"]
    assert posted[1]["kind"] == "rate" and posted[1]["kind_auto"] == ""
    # each new file is checked "from the values", then shows their kind
    for p in (posted[2], posted[4]):
        assert p["kind"] == "" and p["kind_auto"] == ""
    assert got["kind"] == "count" and got["auto"] == "1"


@pytest.mark.skipif(not Path(NODE).exists(), reason="node not available")
def test_a_kind_the_values_no_longer_say_is_cleared():
    """A kind filled in from the values (counts) stayed in the select when
    a re-check (a target or column chosen) found the values say nothing
    (kind_ambiguous): the problem asked to choose counts or rates while
    counts already showed, and picking it again fired no change."""
    recheck = """
      input.files = [{name: 'a.csv'}]; input.fire('change'); await settle();
      kinds.push(null);
      out.fire('change', {target: {hasAttribute: function () {
        return true; }}});
      await settle();
    """
    got = _drive(recheck)
    assert [p["kind"] for p in got["posted"]] == ["", "count"]
    assert got["posted"][1]["kind_auto"] == "1"
    assert got["kind"] == "" and got["auto"] == ""
    # a kind picked by hand stays, whatever the values say
    got = _drive("""
      input.files = [{name: 'a.csv'}]; input.fire('change'); await settle();
      kind.value = 'rate'; kind.fire('change'); await settle();
      kinds.push(null);
      out.fire('change', {target: {hasAttribute: function () {
        return true; }}});
    """)
    assert got["kind"] == "rate" and got["auto"] == ""


@pytest.mark.skipif(not Path(NODE).exists(), reason="node not available")
def test_several_files_are_checked_together_with_their_folder():
    """Snapshot files chosen in the snapshot zone are one check, each
    posted as "snapshots" under its folder path (the dataset takes the
    folder's name); several files dropped on the one-CSV zone go to the
    snapshot zone (only its tables) and the status line says so; one
    dropped there stays; one dropped on the snapshot zone is a snapshot."""
    got = _drive("""
      snap.files = [{name: '2024-10-05.csv',
                     webkitRelativePath: 'flu/2024-10-05.csv'},
                    {name: '2024-10-12.csv',
                     webkitRelativePath: 'flu/2024-10-12.csv'}];
      snap.fire('change'); await settle();
      zone.fire('drop', {dataTransfer: {types: ['Files'],
        files: [{name: 'a_2024-10-05.csv'}, {name: 'a_2024-10-12.csv'},
                {name: 'notes.md'}]}});
      await settle();
      zone.fire('drop', {dataTransfer: {types: ['Files'],
        files: [{name: 'b.csv'}]}});
      await settle();
      snapZone.fire('drop', {dataTransfer: {types: ['Files'],
        files: [{name: 'c_2024-10-05.csv'}]}});
    """)
    posted = got["posted"]
    assert [p["files"] for p in posted] == [
        ["flu/2024-10-05.csv", "flu/2024-10-12.csv"],
        ["a_2024-10-05.csv", "a_2024-10-12.csv"], None,
        ["c_2024-10-05.csv"]]
    assert [p.get("file") for p in posted] == [None, None, "b.csv", None]
    assert posted[1]["status"].startswith(
        "2 files: checked together as snapshots, in the snapshot box. "
        "Checking 2 files")
    assert posted[2]["status"] == "Checking b.csv…"


# ------------------------------------------------------------ the check

def test_a_valid_file_previews_and_stores_nothing():
    r = check(grouped_bytes())
    assert r.status_code == 200
    j = r.json()
    assert j["ok"] and j["inferred_kind"] == "count"
    assert not j["needs_mapping"] and j["targets"] == []
    html = j["html"]
    assert READY in html and "Nothing was stored" not in html
    assert fact(html, "Groups") == "3 Adult, Overall, Pediatric"
    assert fact(html, "Weeks").endswith("2019-08-03 to 2024-02-24")
    assert fact(html, "Values") == "counts detected"
    assert fact(html, "Population") == "yes"
    assert "comma-separated, UTF-8" in html
    assert html.count("<polyline") == 3                 # one per group
    assert 'aria-label="Adult: ' in html
    assert "First rows as read" in html
    # the date as written sits under its week
    assert ('<td class="wk">2019-08-03<span class="dsasw">8/3/19</span></td>'
            in html)
    assert ('<button class="gold" name="next" value="forecast">Save and set '
            'up forecast</button>') in html
    assert 'name="next" value="replay">Save and set up replay' in html
    assert "Forecast this" not in html and "Replay this" not in html
    assert D.list_datasets() == []


def test_the_replay_panel_leads_with_replay_this():
    html = check(grouped_bytes(), where="replay").json()["html"]
    assert ('<button class="gold" name="next" value="replay">Save and set up '
            'replay') in html
    assert "Save only" not in html


def test_the_data_tab_leads_with_the_form_it_was_opened_from():
    """Opened from a form's "Upload a dataset" (then=), the Data tab's box
    makes the button back to that form the primary one, keeps it through a
    refused store, and offers the way back."""
    for then in ("forecast", "replay"):
        page = client.get(f"/data?then={then}").text
        assert f'data-then="{then}"' in page
        assert f'<input type="hidden" name="then" value="{then}">' in page
        assert (f'<button class="gold" name="next"\n   value="{then}">Upload '
                'and check</button>') in page
        assert "dt-back" in page
        r = client.post(f"/data/datasets/check?where=data&then={then}",
                        files={"file": ("k.csv", grouped_bytes(),
                                        "text/csv")})
        html = r.json()["html"]
        assert (f'<button class="gold" name="next" value="{then}">Save and '
                'set up') in html
        assert 'value="data">Save only' in html
    # an unknown then= is ignored: the box is the plain Data tab's
    page = client.get("/data?then=elsewhere").text
    assert "data-then=" not in page and "dt-back" not in page
    # a refused store keeps where it was going back to, from the form's
    # field or, before the form is read, from the box's own address
    r = store(b"date,target_group,value\n2024-08-03,A,-1\n", then="replay")
    assert r.status_code == 422
    assert 'data-then="replay"' in r.text
    page = client.get("/data?then=replay").text
    assert 'action="/data/datasets?then=replay#datasets"' in page
    r = client.post("/data/datasets?then=forecast", content=b"--x\r\nbroken",
                    headers={"content-type":
                             "multipart/form-data; boundary=x"})
    assert r.status_code == 400
    assert 'data-then="forecast"' in r.text


def test_problems_come_grouped_by_kind_with_rows():
    raw = (b"date,target_group,value\n2024-08-03,A,1\n2024-08-10,A,-2\n"
           b"2024-08-19,A,3\nsoon,B:C,x\n")
    j = check(raw).json()
    assert not j["ok"]
    html = j["html"]
    # a check stores nothing by design, so it never says so
    assert "Nothing was stored" not in html
    assert ("<strong>6 problems to fix</strong> before this file can be "
            "stored:") in html
    assert j["status"] == "6 problems to fix."
    kinds = re.findall(r'<p class="dsp-kind">(\w+)</p>', html)
    assert kinds == ["Dates", "Values", "Groups", "Weeks"]
    # each example with its date and group
    assert ('(row 3; e.g., -2 (<span class="nw">2024-08-10</span>, A))'
            in html and "(row 4;" in html)
    assert "(row 5; e.g., soon (B:C))" in html
    assert READY not in html
    # a date stays on one line at phone width (it broke after a hyphen)
    assert '<span class="nw">2024-08-19</span> (A, Monday, row 4)' in html
    # a refused store does
    r = store(raw)
    assert r.status_code == 422
    assert "<strong>Nothing was stored.</strong> 6 problems to fix:" in r.text


def test_a_refused_store_without_script_lands_on_its_problems():
    """Without script a refused store reloaded the Data tab at its top,
    the problems far below and not announced."""
    page = client.get("/data?tab=own").text
    assert ('<form method="post" action="/data/datasets#datasets" '
            'enctype="multipart/form-data"') in page
    page = client.get("/data?then=forecast").text
    assert ('<form method="post" action="/data/datasets?then=forecast'
            '#datasets" enctype="multipart/form-data"') in page
    r = store(b"date,target_group,value\n2024-08-03,A,-1\n")
    assert r.status_code == 422
    assert '<div class="card" id="datasets">' in r.text
    box = r.text.split('<div class="card" id="datasets">')[1]
    assert '<div class="dsproblems" role="alert">' in box
    # a check is no alert: its status line speaks for it
    j = check(b"date,target_group,value\n2024-08-03,A,-1\n").json()
    assert '<div class="dsproblems">' in j["html"]
    assert 'role="alert"' not in j["html"]


def test_an_unmatched_column_asks_for_a_mapping_instead_of_an_error():
    raw = b"day,zone,amount\n2024-08-03,A,1\n2024-08-10,A,2\n"
    j = check(raw).json()
    assert j["needs_mapping"] and not j["ok"]
    html = j["html"]
    assert "Nothing was stored." not in html
    assert "Which column is which?" in html
    assert "Choose the column that holds the date, the group and the value." \
        in html
    assert '<select name="col_date" id="dsup-data-col-date" data-recheck>' \
        in html
    assert '<option value="#1">day</option>' in html
    assert '<option value="#2" selected>zone</option>' not in html
    j = check(raw, col_date="#1", col_group="#2", col_value="#3").json()
    assert j["ok"] and READY in j["html"]
    # the chosen columns stay offered, preselected
    assert '<option value="#3" selected>amount</option>' in j["html"]
    r = store(raw, col_date="#1", col_group="#2", col_value="#3")
    assert r.status_code == 303
    assert D.list_datasets()[0].meta["columns"]["value"] == "amount"


def test_a_file_with_several_targets_waits_for_a_choice():
    """Nothing is picked for the user: the picker offers every target,
    preselects none, and the preview (with its store buttons) comes only
    once one is chosen."""
    raw = (b"target_end_date,target,location,observation\n"
           b"2024-08-03,wk inc flu hosp,01,1\n"
           b"2024-08-10,wk inc flu hosp,01,2\n"
           b"2024-08-03,wk inc covid hosp,01,3\n")
    j = check(raw).json()
    assert not j["ok"] and j["target"] == ""
    assert j["targets"] == ["wk inc covid hosp", "wk inc flu hosp"]
    html = j["html"]
    assert '<select name="target" id="dsup-data-target" data-recheck>' in html
    assert '<option value="" selected>choose…</option>' in html
    # the select says it once: no "choose" mark beside its label
    assert CHOOSE_MARK not in html
    assert " selected>wk inc" not in html
    assert "Nothing was stored." not in html and READY not in html
    assert 'value="forecast"' not in html
    j = check(raw, target="wk inc flu hosp").json()
    assert j["ok"] and "<option selected>wk inc flu hosp</option>" in j["html"]
    assert READY in j["html"]
    single = b"target_end_date,target,location,observation\n2024-08-03,a,01,1\n"
    assert 'name="target"' not in check(single).json()["html"]
    # storing without a choice stores nothing and asks again
    r = store(raw, next="forecast")
    assert r.status_code == 422 and D.list_datasets() == []
    assert '<option value="" selected>choose…</option>' in r.text
    # the name a store takes by default carries the chosen target
    assert check(raw, name="hosp.csv").json()["name"] == "hosp"
    assert check(raw, name="hosp.csv", target="wk inc flu hosp").json()[
        "name"] == "hosp (wk inc flu hosp)"
    assert store(raw, name="", target="wk inc flu hosp").status_code == 303
    assert [d.name for d in D.list_datasets()] == ["kids (wk inc flu hosp)"]
    js = (STATIC / "dataset_upload.js").read_text()
    assert "name.value === autoName)) {\n            autoName = j.name;" in js


def test_blank_target_cells_are_a_problem_not_dropped_rows():
    """Rows with a blank target once vanished behind a lone named target
    (no picker, 'Ready to use'), then failed to store."""
    raw = (b"target_end_date,target,location,observation\n"
           b"2024-01-06,,US,5\n2024-01-06,wk inc flu hosp,US,5\n"
           b"2024-01-13,wk inc flu hosp,US,6\n")
    j = check(raw).json()
    assert not j["ok"] and READY not in j["html"]
    assert ("The &#39;target&#39; column is blank on 1 row(s) (row 2; e.g., "
            'row 2: <span class="nw">2024-01-06</span>, US), while the others '
            "name wk inc flu hosp.") in j["html"]
    assert 'name="target"' not in j["html"]
    rep = D.validate(raw, target="wk inc flu hosp")
    assert rep.codes == ["target_blank"]


def test_two_candidate_date_columns_say_why_they_ask():
    """The mapping step once said only 'Choose the column that holds the
    date.', dropping the reason; nothing is picked for the user."""
    rows = "\n".join(f"2024-01-{d + 2:02d},2024-01-{d:02d},Coast,{d}"
                     for d in (6, 13, 20))
    raw = f"date,week_ending,group,value\n{rows}\n".encode()
    j = check(raw).json()
    assert j["needs_mapping"] and not j["ok"]
    html = j["html"]
    assert ("Two columns could be the date: &#39;date&#39; and "
            "&#39;week_ending&#39;.") in html
    # the example is the column of week ends, not the Monday report date
    assert "Choose one (e.g., week_ending, the end of each week)" in html
    assert "Choose the column that holds the date." not in html
    assert '<option value="">choose…</option>' in html      # Date: unset
    # nothing is preselected for the date, and the reason is a problem
    date_sel = html.split('id="dsup-data-col-date"')[1].split("</select>")[0]
    assert " selected" not in date_sel
    assert '<div class="dsproblems"' in html
    assert html.index('class="dsproblems"') < html.index('class="dsmap"')
    assert html.count("Two columns could be the date") == 1
    assert j["status"] == "Choose which column is which. 1 problem to fix."
    j = check(raw, col_date="#2").json()
    assert j["ok"] and "Ignored column(s): date." in j["html"]
    # the notes sit in a fold whose summary counts them, in words alone
    fold = j["html"].split('id="dsup-data-notes"')[1].split("</summary>")[0]
    assert re.search(r'<span class="uk-fold-sum">\d+ notes? on how it was '
                     r'read</span>$', fold) and "<svg" not in fold


#: weekly counts with no group column, the count named anything
COUNTS = (b"week_ending,SARI_admissions\n2024-10-05,12\n2024-10-12,19\n"
          b"2024-10-19,25\n")


def test_a_date_and_count_file_is_ready_as_one_series():
    """Once refused for want of a group column, with nothing to choose."""
    j = check(COUNTS, name="county_cases.csv").json()
    assert j["ok"] and READY in j["html"] and not j["needs_mapping"]
    # three weeks are too few for any model: said, not "ready"
    assert j["status"] == "Can't forecast yet: 1 group, 3 weeks."
    assert fact(j["html"], "Groups") == "1 county_cases"
    # stored under the name typed, the series keeps the file's name
    r = client.post("/data/datasets",
                    files={"file": ("county_cases.csv", COUNTS, "text/csv")},
                    data={"name": "SARI"}, follow_redirects=False)
    assert r.status_code == 303
    (ds,) = D.list_datasets()
    assert ds.name == "SARI" and ds.groups == ["county_cases"]


def test_two_columns_of_numbers_ask_for_the_value_not_a_group():
    raw = b"week_ending,cases,deaths\n2024-10-05,12,1\n2024-10-12,19,2\n"
    j = check(raw).json()
    assert j["needs_mapping"] and not j["ok"]
    html = j["html"]
    assert ("Two columns could be the value: &#39;cases&#39; and "
            "&#39;deaths&#39;. Choose one (e.g., cases)") in html
    # a file of one series needs no group: optional, and not asked for
    grp = html.split('id="dsup-data-col-group"')[1].split("</select>")[0]
    assert '<option value="">none</option>' in grp
    assert "Choose the column that holds" not in html
    val = html.split('id="dsup-data-col-value"')[1].split("</select>")[0]
    assert '<option value="">choose…</option>' in val and " selected" not in val
    # the unset select says it once: no "choose" mark beside its label;
    # the optional role still says so beside its own
    assert CHOOSE_MARK not in html
    lbl = html.split('for="dsup-data-col-group"')[1].split("<select")[0]
    assert '<span class="uk-badge-t">optional</span>' in lbl
    j = check(raw, col_date="#1", col_value="#2").json()
    assert j["ok"] and READY in j["html"]
    assert "Ignored column(s): deaths." in j["html"]


def test_a_status_line_is_read_out_not_the_whole_result():
    """The result box was a live region, so every check (each column
    picked) read out the facts, the sparklines and the first rows again;
    a short status line says what the check found instead. The script
    keeps a focused column or target select focused across its re-check
    (it once replaced the result and dropped the focus to the page)."""
    page = client.get("/data?tab=own").text
    assert '<p class="dsup-status" data-dsup-status role="status"></p>' in page
    assert "<div class=\"dsup-result\" data-result>" in page
    # led by the outcome line, never "ready" for a file nothing can forecast
    assert check(grouped_bytes()).json()["status"].startswith(
        "Can forecast: 3 groups, ")
    assert check(b"day,area,amount\n2024-08-03,A,1\n").json()["status"] == \
        "Choose which column is which."
    two = (b"target_end_date,target,location,observation\n"
           b"2024-08-03,a,01,1\n2024-08-03,b,01,3\n")
    assert check(two).json()["status"] == "Choose the target."
    j = check(b"date,target_group,value\n2024-08-03,A,-1\nsoon,A,2\n").json()
    assert j["status"] == "2 problems to fix."
    assert 'role="alert"' not in j["html"]
    js = (STATIC / "dataset_upload.js").read_text()
    assert "if (keep !== null) refocus(keep);" in js
    assert "if (keep === null) {" in js       # a kept result is not blanked


def test_a_kind_filled_in_from_the_values_stays_from_the_values():
    """The box shows the inferred kind in its select (kind_auto=1 while
    it is not picked by hand); posting it must not turn it into a declared
    kind: the preview keeps '(detected)' and the store records
    kind_from 'values', as the CLI does."""
    j = check(grouped_bytes(), kind="count", kind_auto="1").json()
    assert fact(j["html"], "Values") == "counts detected"
    j = check(grouped_bytes(), kind="count").json()
    assert fact(j["html"], "Values") == "counts"
    assert store(grouped_bytes(), kind="count",
                 kind_auto="1").status_code == 303
    (ds,) = D.list_datasets()
    assert ds.kind == "count" and ds.meta["options"]["kind_from"] == "values"
    page = client.get("/data?tab=own").text
    assert '<input type="hidden" name="kind_auto" value="" data-kind-auto>' \
        in page


def test_the_check_reports_notices_and_the_declared_kind():
    raw = (b"Week;Region;Cases\n2024-08-04;A;1,5\n2024-08-11;A;2,5\n")
    j = check(raw).json()
    assert j["ok"] and j["inferred_kind"] == "rate"
    assert "Dates moved to week-ending Saturdays: +6 days" in j["html"]
    assert "decimal commas" in j["html"]
    assert "semicolon-separated" in j["html"]
    j = check(raw, kind="count").json()
    assert not j["ok"] and "not whole numbers" in j["html"]


def test_numbers_that_read_two_ways_leave_the_kind_to_the_user():
    """987, 1.234, 12.345 in a comma file were read as decimals and the
    kind filled in as rates; the check now asks, and fills in nothing."""
    raw = (b"date,group,value\n2024-01-06,Berlin,987\n"
           b"2024-01-13,Berlin,1.234\n2024-01-20,Berlin,12.345\n")
    j = check(raw).json()
    assert not j["ok"] and j["inferred_kind"] is None
    assert "Rates: choose rates. Counts: write them without" in j["html"]
    assert READY not in j["html"]
    j = check(raw, kind="rate").json()
    assert j["ok"] and fact(j["html"], "Values") == "rates"


def test_the_check_refuses_what_is_not_a_file(monkeypatch):
    r = client.post("/data/datasets/check", data={"kind": "count"},
                    files={"x": ("a", b"", "text/plain")})
    assert r.status_code == 400 and "Choose a CSV file" in r.json()["html"]
    r = check(grouped_bytes(), kind="percent")
    assert r.status_code == 400 and "counts or rates" in r.json()["html"]
    monkeypatch.setattr(D, "DEFAULT_LIMITS", D.Limits(max_bytes=2000))
    monkeypatch.setattr(DU, "FORM_SLACK", 0)
    r = check(b"date,target_group,value\n" + b"2024-08-03,A,1\n" * 500)
    assert r.status_code == 413 and "limit" in r.json()["html"]


def test_the_check_is_local_and_same_origin_only():
    r = client.post("/data/datasets/check",
                    files={"file": ("a.csv", grouped_bytes())},
                    headers={"host": "rebind.example"})
    assert r.status_code == 403
    r = client.post("/data/datasets/check",
                    files={"file": ("a.csv", grouped_bytes())},
                    headers={"origin": "http://evil.example"})
    assert r.status_code == 403


# --------------------------------------- "Save and set up forecast/replay"

def test_forecast_this_opens_the_forecast_tab_on_the_dataset():
    r = store(grouped_bytes(), next="forecast", kind="")
    assert r.status_code == 303
    (ds,) = D.list_datasets()
    assert r.headers["location"] == f"/forecast?source={ds.id}"
    page = client.get(r.headers["location"]).text
    assert f'name="dataset" value="{ds.id}"' in page
    newest = ds.forecast_dates()[-1]
    assert f'name="forecast_date" value="{newest}"' in page
    assert re.search(r'id="ck-all" value="all" name="locations"\s+checked',
                     page)


def test_replay_this_opens_the_replay_card_on_its_newest_season():
    other = store(grouped_bytes(groups=("A", "B")), name="Other")
    assert other.status_code == 303
    r = store(grouped_bytes(), name="Kids", next="replay")
    ds = next(d for d in D.list_datasets() if d.name == "Kids")
    # the Your data tab on it (#main: not the form's #datasets)
    assert r.headers["location"] == f"/retro?dataset={ds.id}#main"
    page = client.get(f"/retro?dataset={ds.id}").text
    assert f'<option value="{ds.id}" selected>Kids</option>' in page
    card = page[page.index('id="dataset-replay"'):]
    # its newest flu season's weeks, rendered without script
    first = card.split('id="dsr-first"')[1].split("</select>")[0]
    last = card.split('id="dsr-last"')[1].split("</select>")[0]
    assert "<option selected>2023-10-07</option>" in first
    assert "<option selected>2024-02-24</option>" in last
    # an unknown id (a dataset since deleted) says so and opens the one
    # last opened
    r = client.get("/retro?dataset=nope-000000000000",
                   follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"] == f"/retro?dataset={ds.id}"
    assert "That dataset is not stored." in client.get(
        r.headers["location"]).text


def test_replay_this_says_what_it_stored_in_the_card_it_opens():
    """The confirmation and its notices (a Windows-1252 file's) were
    flashed at the top of the page, out of sight of the replay card the
    page scrolls to."""
    raw = grouped_bytes().replace(b"Adult", "Adúlt".encode("cp1252"))
    r = store(raw, name="Kids", next="replay")
    assert r.status_code == 303
    (ds,) = D.list_datasets()
    page = client.get(r.headers["location"]).text
    top, card = page.split('id="dataset-replay"')
    # the confirmation as the card's alert, its notices folded under it
    note = card.split('<div class="dsr-stored rt-stored">')[1]
    note = note.split('<form method="get"')[0]
    assert f"Stored the dataset Kids: 3 groups, {len(ds.weeks())} weeks." \
        in note
    assert "Not UTF-8 text: read as Windows-1252" in note
    assert "Check these names: Adúlt" in note
    assert "Stored the dataset" not in top            # not at the page top
    assert card.index("dsr-stored") < card.index('id="dsr-form"')
    # said once; the other buttons still flash it at the top
    assert "dsr-stored" not in client.get(r.headers["location"]).text
    store(grouped_bytes(), name="Other", next="forecast")
    assert "Stored Other:" in client.get("/forecast").text


def test_the_data_list_replay_link_preselects():
    loc = store(grouped_bytes()).headers["location"]
    ds_id = loc.split("source=")[1].split("#")[0]
    page = client.get("/data?tab=own").text
    assert f'href="/retro?dataset={ds_id}">Replay</a>' in page


def _weeks(first, last):
    from datetime import date, timedelta
    d, out = date.fromisoformat(first), []
    while d <= date.fromisoformat(last):
        out.append(d.isoformat())
        d += timedelta(days=7)
    return out


@pytest.mark.parametrize("dates,want", [
    ([], ("", "")),
    (["2024-01-06", "2024-01-13"], ("2024-01-06", "2024-01-13")),
    # one season: all of it, summer weeks too
    (_weeks("2023-08-05", "2024-07-27"), ("2023-08-05", "2024-07-27")),
    # two seasons, the newest with 8+ flu-season weeks: its Oct..Jun weeks
    (_weeks("2022-08-06", "2024-02-24"), ("2023-10-07", "2024-02-24")),
    # the shipped template: its newest season is 8 summer weeks, so the
    # last full flu season, not the trough (once 2024-08-03..09-21)
    (_weeks("2022-01-01", "2024-09-21"), ("2023-10-07", "2024-06-29")),
    # the newest holds under 8 flu-season weeks: the season before
    (_weeks("2022-10-01", "2023-10-28"), ("2022-10-01", "2023-06-24")),
    # no season holds 8: the whole range
    (["2023-01-07", "2023-05-06", "2023-07-29", "2023-08-05", "2023-08-12"],
     ("2023-01-07", "2023-08-12")),
])
def test_replay_window(dates, want):
    assert DU.replay_window(dates) == want

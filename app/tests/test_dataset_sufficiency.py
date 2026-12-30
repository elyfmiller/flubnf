"""Own datasets the Groundhog cannot forecast, and stored datasets that
cannot be read (the 2026-10-25 bug hunt, G07).

  * the check says when even the newest week gives the Groundhog too few
    weeks like it in earlier seasons, and what would fix it, with a badge
    per model (UX review F54, P4); a dataset run that forecast no group
    is "partial", never a green "ok", and a replay that forecast no
    group-week ends "no forecast" (DA-01); the run page names the reason,
    not a newest week reading 0 (DA-03);
  * one week of data is refused: a forecast starts from the second (DA-08);
  * a dataset whose files went missing is named on its pages, not a 500
    (DA-12); an unreadable upload is said, not a 500 (DA-13); the same
    bytes under a name with the same id say where they are stored (DA-18).
"""
from __future__ import annotations

import json
import shutil
from datetime import date
from html import unescape

import pytest

import app.core.runs as runs_mod
from app.core import custom_retro as CX
from app.core import datasets as D
from app.ui import datasets_ui as DU
from app.ui import pipeline
from app.ui import state as ui_state

from test_dataset_engines import grouped_bytes         # noqa: E402
from test_datasets_ui import (TEMPLATE, client,        # noqa: E402,F401
                              isolated, stored, upload)


def short_bytes() -> bytes:
    """Two groups, two seasons before the newest week: 20 donor weeks."""
    return grouped_bytes(groups=("North", "South"), start=date(2023, 8, 5),
                         end=date(2025, 11, 15), pop=False)


def check(raw: bytes) -> dict:
    r = client.post("/data/datasets/check",
                    files={"file": ("d.csv", raw, "text/csv")},
                    data={"kind": "count"})
    return r.json()


# ----------------------------------------------- too little for the Groundhog

def test_the_check_says_when_the_data_are_too_short_for_the_groundhog(
        monkeypatch):
    monkeypatch.setattr(pipeline, "_pf_engine_state", lambda: "absent")
    j = check(short_bytes())
    assert j["ok"]
    html = " ".join(unescape(j["html"]).split())
    # the outcome first, with its fix (shown in the check; P4, F54; the
    # 2026-11-27 user review, B5), then the Groundhog's count under it;
    # two groups, so a donor week counts once in each (review 3, finding 14)
    assert ("Can't forecast yet. Add a population column or a locations file and set up the "
            "engine so SIHRS (Liu-West filter) can fit it, or give about 1 more "
            "earlier season of data.") in html
    assert html.index("Can't forecast yet.") < html.index(
        "Too little history for the Groundhog")
    assert ("Too little history for the Groundhog: at the newest week it "
            "finds 20 group-weeks like it in earlier seasons and needs 30, "
            "so it will not forecast this data on its own.") in html
    assert "Ready to use" not in html
    ok = " ".join(check(TEMPLATE.read_bytes())["html"].split())
    assert "Too little history" not in ok
    assert "Can forecast with" in ok


def _models(html: str) -> list:
    """The preview's model badges: [(model, state, word)]."""
    import re
    box = html[html.index('aria-label="Models"'):]
    box = box[:box.index("</dl>")]
    return re.findall(r'<dt>([^<]+)</dt><dd><span class="uk-stat-v"><span '
                      r'class="uk-badge uk-badge--(\w+)" data-state="\w+">'
                      r'<svg.*?</svg><span class="uk-badge-t">([^<]+)</span>',
                      box)


def _fix(html: str) -> str:
    """The fix: in the check's outcome line, after "Can't forecast yet."
    or "Can forecast some horizons only, with <model>."; or, when another
    model can forecast, after the Groundhog's count under it."""
    import re
    html = " ".join(unescape(html).split())
    m = (re.search(r"(?:Can't forecast yet\.|Can forecast some horizons "
                   r"only, with [^.<]+\.) ([^<]+)</span>", html)
         or re.search(r"will not forecast this data on its own\. "
                      r"([^<]+)</p>", html))
    return m.group(1).strip() if m else ""


def one_series_bytes() -> bytes:
    """One series, four seasons, no population: 15 to 17 donor weeks at
    every week of its newest season."""
    from datetime import timedelta
    d0, lines = date(2021, 8, 7), ["week_ending,cases"]
    for i in range(203):
        lines.append(f"{(d0 + timedelta(days=7 * i)).isoformat()},"
                     f"{20 + (i * 13) % 90}")
    return ("\n".join(lines) + "\n").encode()


def test_the_one_series_file_names_its_fix_and_a_badge_per_model(
        monkeypatch):
    monkeypatch.setattr(pipeline, "_pf_engine_state", lambda: "ready")
    html = check(one_series_bytes())["html"]
    assert _fix(html) == ("Add a population column so SIHRS (Liu-West filter) "
                          "can fit it, or give about 3 more earlier seasons "
                          "of data.")
    assert _models(html) == [("Groundhog (own data)", "warn",
                              "too little history"),
                             ("SIHRS (Liu-West filter)", "warn", "needs a population")]
    monkeypatch.setattr(pipeline, "_pf_engine_state", lambda: "absent")
    html = check(one_series_bytes())["html"]
    assert _models(html)[1] == ("SIHRS (Liu-West filter)", "warn",
                                "needs a population and the engine")


@pytest.mark.parametrize("pop, rate, state, fix, pf", [
    # a population already: never asked for again
    (True, False, "absent", "Set up the engine so SIHRS (Liu-West filter) can "
     "fit it, or give about 1 more earlier season of data.",
     ("warn", "needs the engine")),
    (True, False, "ready", "Give about 1 more earlier season of data.",
     ("ok", "ready")),
    # rates never run the filter: no population is suggested
    (False, True, "ready", "Give about 1 more earlier season of data.",
     ("neutral", "counts only")),
])
def test_the_fix_never_asks_for_what_cannot_help(monkeypatch, pop, rate,
                                                 state, fix, pf):
    monkeypatch.setattr(pipeline, "_pf_engine_state", lambda: state)
    raw = grouped_bytes(groups=("North", "South"), start=date(2023, 8, 5),
                        end=date(2025, 11, 15), pop=pop, rate=rate)
    j = client.post("/data/datasets/check",
                    files={"file": ("d.csv", raw, "text/csv")},
                    data={"kind": "rate" if rate else "count"}).json()
    assert _fix(j["html"]) == fix
    assert _models(j["html"])[1] == ("SIHRS (Liu-West filter)", *pf)


def test_a_rich_file_shows_no_notice_and_both_models_ready(monkeypatch):
    monkeypatch.setattr(pipeline, "_pf_engine_state", lambda: "ready")
    html = check(grouped_bytes())["html"]
    assert "Too little history" not in html
    assert _models(html) == [("Groundhog (own data)", "ok", "ready"),
                             ("SIHRS (Liu-West filter)", "ok", "ready")]


def test_the_stored_notice_keeps_its_words():
    """The fix is the check's: meta.json keeps the notice as before."""
    ds = stored(short_bytes(), "short")
    (w,) = [w for w in ds.meta["warnings"] if "Groundhog" in w]
    assert w == ("Too little history for the Groundhog: at the newest week "
                 "it finds 20 weeks like it in earlier seasons and needs 30, "
                 "so it will not forecast this data on its own.")


def test_replay_stays_on_where_the_groundhog_has_no_donors():
    """The Replay form says how many weeks have donors and leaves Replay
    on: a week without them ends "no forecast" (G07), and a wider donor
    window or a zero-anchor rule can still forecast."""
    ds = stored(one_series_bytes(), "Flu")
    html = " ".join(client.get(f"/retro?dataset={ds.id}").text.split())
    assert ">Groundhog donors: enough in 0 of 38 weeks<" in html
    assert '<button class="gold" id="dsr-run" aria-describedby="dsr-runwhy" data-guard="console-run">Replay</button>' \
        in html
    ok = stored(TEMPLATE.read_bytes(), "Kids")
    html = " ".join(client.get(f"/retro?dataset={ok.id}").text.split())
    assert '<button class="gold" id="dsr-run" aria-describedby="dsr-runwhy" data-guard="console-run">Replay</button>' \
        in html


def test_a_dataset_run_that_forecast_no_group_is_not_ok():
    ds = stored(short_bytes(), "short")
    client.post("/run/dataset", data={"dataset": ds.id,
                                      "forecast_date": "2025-11-15",
                                      "locations": "all",
                                      "engine": "analogue"})
    (row,) = runs_mod.Ledger().rows(5)
    assert row["status"] == "partial"
    o = json.loads(row["outcome"])
    assert o["exports"] == {}
    assert o["abstained"] == {"analogue": ["North", "South"]}
    page = " ".join(client.get(f"/runs/{row['run_id']}").text.split())
    # the reason is too few donors, not a newest week reading 0 (DA-03)
    assert "Too few donors" in page and "Groundhog (own data): 2 abstain" in page
    assert "Newest week reading 0" not in page


def test_a_replay_that_forecast_no_group_week_ends_no_forecast():
    ds = D.ingest(short_bytes(), "short", kind="count")
    weeks = CX.weeks_between(ds, "2025-09-06", "2025-11-08")
    out = CX.replay_dir(ds, CX.new_stamp(ds))
    meta = CX.run(ds, weeks, ds.groups, out_dir=out)
    assert meta["status"] == "no forecast"
    ok = D.ingest(TEMPLATE.read_bytes(), "template", kind="count")
    weeks = CX.weeks_between(ok, "2024-03-02", "2024-03-16")
    out = CX.replay_dir(ok, CX.new_stamp(ok))
    assert CX.run(ok, weeks, ok.groups, out_dir=out)["status"] == "done"


# ---------------------------------------------------------------- one week

def test_a_one_week_dataset_is_refused_at_the_check_and_the_store():
    raw = b"date,group,value\n2024-01-06,A,5\n"
    j = check(raw)
    assert not j["ok"]
    assert ("The data hold one week (<span class=\"nw\">2024-01-06</span>): "
            "a forecast starts from the week after the first, so at least "
            "two weeks are needed.") in " ".join(j["html"].split())
    r = upload(raw, "one")
    assert r.status_code == 422 and D.list_datasets() == []


def test_a_group_with_one_week_reads_one_week():
    raw = (b"date,group,value\n2024-01-06,A,5\n2024-01-13,A,6\n"
           b"2024-01-13,B,3\n")
    html = check(raw)["html"]
    assert "B: 1 week, peak" in html and "1 weeks" not in html


# --------------------------------------------------- a dataset's lost files

def test_a_dataset_whose_files_went_missing_is_named_not_a_500():
    whole = stored(name="Whole")
    ds = stored(TEMPLATE.read_bytes(), "Kids")
    shutil.rmtree(ds.path / "vintages")
    for page in (f"/data?source={ds.id}", f"/forecast?source={ds.id}",
                 f"/retro?dataset={ds.id}"):
        ui_state._status.pop("flash", None)
        r = client.get(page)
        assert r.status_code == 200, page
        assert ("Kids cannot be opened: its stored files are incomplete. "
                "Delete it on the Data tab and upload it again.") in r.text, page
    # the Data tab still lists it, with its Delete; the pickers leave it out
    # and the "Your data" tabs open the whole one
    assert f'action="/data/datasets/{ds.id}/delete"' in client.get("/data?tab=own").text
    assert DU.choices() == [(whole.id, "Whole")]
    r = client.get("/forecast?tab=own", follow_redirects=False)
    assert r.headers["location"] == f"/forecast?source={whole.id}"


# ------------------------------------------------------ an unreadable upload

def test_an_unreadable_upload_is_said_not_a_500():
    r = client.post("/data/datasets", content=b"garbage",
                    headers={"content-type": "multipart/form-data"})
    assert r.status_code == 400
    assert "The upload could not be read; choose the file again." in r.text
    r = client.post("/data/datasets",
                    files={"file": ("d.csv", grouped_bytes(), "text/csv")},
                    data={"kind": "count",
                          **{f"f{i}": "x" for i in range(25)}})
    assert r.status_code == 400 and "could not be read" in r.text
    assert D.list_datasets() == []


# ------------------------------------------- the same bytes, another name

def test_the_same_file_under_a_name_with_the_same_id_says_where_it_is():
    raw = grouped_bytes()
    first = upload(raw, "流感 data")
    ui_state._status.pop("flash", None)
    second = upload(raw, "流行 data")
    assert first.headers["location"] == second.headers["location"]
    assert ui_state._status["flash"].startswith(
        "This file is already stored as 流感 data: 3 groups")
    assert len(D.list_datasets()) == 1

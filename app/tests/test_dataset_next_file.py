"""This week's file after last week's: uploads under one name. The newest
stands for the dataset, the ones before it are kept and marked, and a store
says what changed."""
import csv
import io
import re
import time
from datetime import date, timedelta

from app.core import datasets as D
from app.ui import datasets_ui as DU
from app.ui import source
from test_datasets_ui import client, isolated        # noqa: F401

LAST = date(2026, 12, 12)


def _file(last=LAST, groups=("North", "South"), n=60, edit=None,
          value=lambda i, k: 40 + (i * 7 + k) % 30) -> bytes:
    """n weeks to ``last``; the value depends on the week alone, so two
    files agree on the weeks they share. ``edit``: {(group, day): value}."""
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["date", "target_group", "value"])
    for k, g in enumerate(groups):
        for j in range(n):
            d = last - timedelta(weeks=n - 1 - j)
            i = d.toordinal() // 7
            w.writerow([d, g, (edit or {}).get((g, d), value(i, k))])
    return out.getvalue().encode()


def _store(raw, name="Clinic", **data):
    r = client.post("/data/datasets", files={"file": ("clinic.csv", raw)},
                    data={"name": name, "next": "data", **data})
    assert r.status_code == 200, r.text[:300]
    return r.text


def _older(ds, days=7):
    """Set back when a dataset was stored, as a week between uploads is."""
    import json
    p = ds.path / "meta.json"
    m = json.loads(p.read_text(encoding="utf-8"))
    m["created"] = time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                 time.gmtime(time.time() - 86400 * days))
    p.write_text(json.dumps(m), encoding="utf-8")


def _two():
    a = D.ingest(_file(), "Clinic", kind="count")
    _older(a)
    b = D.ingest(_file(LAST + timedelta(weeks=1), n=61), "Clinic",
                 kind="count")
    return D.get(a.id), b


def test_a_store_says_what_changed_since_the_file_before():
    first = _store(_file())
    assert "Since the file before" not in first
    _older(D.list_datasets()[0])
    html = _store(_file(LAST + timedelta(weeks=1), n=61,
                        edit={("North", LAST): 7}))
    assert ("Since the file before: 1 new week (2026-12-19), "
            "1 earlier value changed.") in html
    # another name is another dataset
    assert "Since the file before" not in _store(_file(), "Elsewhere")


def test_the_same_file_again_changes_nothing():
    _store(_file())
    _older(D.list_datasets()[0])
    html = _store(_file())
    assert "already stored as Clinic" in html
    assert "Since the file before" not in html
    assert len(D.list_datasets()) == 1


def test_what_the_new_file_no_longer_holds_is_a_warning():
    old = D.ingest(_file(groups=("North", "South", "West")), "Clinic",
                   kind="count")
    new = D.ingest(_file(n=30, value=lambda i, k: 0.5 + (i + k) % 9),
                   "Clinic", kind="rate")
    said, warn = DU.what_changed(old, new)
    assert "new week" not in said and "60 earlier values changed" in said
    assert any("held 30 weeks this one does not" in w for w in warn)
    assert any(w.endswith("this one does not: West.") for w in warn)
    assert "Read as rates; the file before was counts." in warn
    said, warn = DU.what_changed(new, old)
    assert "1 new group" in said and "30 new weeks (" in said
    said, warn = DU.what_changed(old, old)
    assert said == "Since the file before: no earlier value changed."
    assert warn == []


def test_the_newest_file_stands_for_the_dataset():
    a, b = _two()
    lone = D.ingest(_file(groups=("East",)), "Other", kind="count")
    assert DU.earlier_files(D.list_datasets()) == {a.id}
    rows = {r["id"]: r["earlier"] for r in DU.dataset_rows()}
    assert rows[b.id] == rows[lone.id] == "" and rows[a.id]
    # every picker: the newest under its name alone, the earlier one after
    # them, told apart
    got = DU.choices()
    assert {i for i, _ in got[:2]} == {b.id, lone.id}
    assert dict(got)[b.id] == "Clinic" and got[-1][0] == a.id
    assert re.fullmatch(r"Clinic \(earlier file, \d{4}-\d\d-\d\d \d\d:\d\d\)",
                        got[-1][1])
    html = client.get("/data?tab=own").text
    main, fold = html.split('id="ds-earlier"')
    assert f"/data?update={b.id}#datasets" in main
    assert f"/data?update={a.id}" not in html          # only the newest
    assert f"source={a.id}" not in main.split('id="h-ds-stored"')[1]
    assert f"/forecast?source={a.id}" in fold          # and still usable
    # the newest deleted: the one before stands for the name again
    D.delete(b.id)
    assert dict(DU.choices())[a.id] == "Clinic"
    assert 'id="ds-earlier"' not in client.get("/data?tab=own").text


def test_next_file_opens_the_upload_box_with_the_name():
    a, b = _two()
    html = client.get(f"/data?update={b.id}").text
    assert "Next file for Clinic" in html
    assert re.search(r'name="name"[^>]*value="Clinic"', html)
    assert source.current() == source.OWN
    html = client.get("/data?update=nope").text
    assert "That dataset is not stored." in html
    assert "Next file for" not in html


def test_storage_marks_the_earlier_file():
    a, b = _two()
    html = client.get("/storage").text
    assert html.count("earlier file, stored") == 1
    at = html.index("earlier file, stored")
    assert html.rfind(f"source={a.id}", 0, at) > \
        html.rfind(f"source={b.id}", 0, at)              # on its own row


def test_a_record_with_no_time_is_still_listed():
    import json
    a, b = _two()
    p = a.path / "meta.json"
    m = json.loads(p.read_text(encoding="utf-8"))
    m["created"] = ""
    p.write_text(json.dumps(m), encoding="utf-8")
    assert DU.stored_when(D.get(a.id)) == ""
    assert DU.choices()[-1] == (a.id, "Clinic (earlier file)")
    html = client.get("/storage").text
    assert ">earlier file</span>" in html
    assert {r["id"]: r["earlier"] for r in DU.dataset_rows()}[a.id] \
        == "earlier"
    assert client.get("/data?tab=own").status_code == 200


def _hub(rows) -> bytes:
    """A hub's target data, the one form that may hold a missing value."""
    return ("target_end_date,location,location_name,observation\n"
            + "".join(f"{d},{k},{n},{v}\n" for d, k, n, v in rows)).encode()


def test_a_value_withdrawn_or_filled_in_is_said():
    days = [LAST - timedelta(weeks=k) for k in range(29, -1, -1)]
    full = [(d, k, n, 20 + i) for i, d in enumerate(days)
            for k, n in (("04", "Arizona"), ("06", "California"))]
    blank = [r if i != 40 else (*r[:3], "NA") for i, r in enumerate(full)]
    a = D.ingest(_hub(full), "Flu", kind="count")
    b = D.ingest(_hub(blank), "Flu", kind="count")
    said, warn = DU.what_changed(a, b)
    assert "no earlier value changed" not in said
    assert warn == ["1 value the file before held is missing from this one, "
                    "in weeks and groups both hold."]
    said, warn = DU.what_changed(b, a)
    assert said == "Since the file before: 1 earlier value filled in."
    assert warn == []


def test_populations_are_compared_too():
    def pop(n, held=True):
        head, *rows = _file(n=30).decode().split()
        return ("\n".join([head + ",population" * held]
                          + [r + f",{n}" * held for r in rows])
                + "\n").encode()
    a, b, none = (D.ingest(x, "Clinic", kind="count")
                  for x in (pop(1000), pop(2000), pop(0, held=False)))
    assert DU.what_changed(a, b)[0] == ("Since the file before: "
                                        "2 populations changed, "
                                        "no earlier value changed.")
    assert DU.what_changed(a, none)[1] == [
        "The file before had populations and this one has none: the "
        f"{DU.FILTER} cannot run on it."]


def test_the_weeks_named_are_a_run_or_the_first_and_last():
    many = [f"G{k}" for k in range(8)]
    old = D.ingest(_file(groups=many, n=30), "Clinic", kind="count")
    new = D.ingest(_file(LAST + timedelta(weeks=3), groups=many[:1], n=30),
                   "Clinic", kind="count")
    said, warn = DU.what_changed(old, new)
    assert "3 new weeks (2026-12-19 to 2027-01-02)" in said
    assert any("held 3 weeks this one does not (2026-05-23 to 2026-06-06)."
               in w for w in warn)
    assert any(w.endswith("does not: G1, G2, G3, G4, G5 and 2 more.")
               for w in warn)
    # weeks both sides of what the file before held are no run
    wide = D.ingest(_file(LAST + timedelta(weeks=1), n=32), "Clinic",
                    kind="count")
    said, _ = DU.what_changed(D.ingest(_file(n=30), "Clinic", kind="count"),
                              wide)
    assert "2 new weeks (2026-05-16 ... 2026-12-19)" in said


def test_a_store_compares_with_the_newest_readable_file_before():
    a = D.ingest(_file(LAST - timedelta(weeks=5), n=40), "Clinic",
                 kind="count")
    _older(a, 21)
    b = D.ingest(_file(), "clinic ", kind="count")      # the name, less case
    _older(b, 7)
    html = _store(_file(LAST + timedelta(weeks=1), groups=("North",), n=61))
    assert "1 new week (2026-12-19)" in html
    # what is gone is a warning, in the notice's detail
    assert "Groups the file before held and this one does not: South." in html
    # b damaged: the one before it is compared
    for f in b.path.rglob("*.csv"):
        f.write_text("x\n", encoding="utf-8")
    for d in D.list_datasets():
        if d.id not in (a.id, b.id):
            D.delete(d.id)
    html = _store(_file(LAST + timedelta(weeks=2), n=62))
    assert "Stored Clinic" in html
    assert len(D.list_datasets()) == 3


def test_a_store_never_fails_on_another_datasets_record():
    import json
    a, b = _two()
    for bad in (None, 7, ["x"]):
        p = a.path / "meta.json"
        m = json.loads(p.read_text(encoding="utf-8"))
        m["created"] = bad
        p.write_text(json.dumps(m), encoding="utf-8")
        assert {d.id for d in D.list_datasets()} == {a.id, b.id}
    (a.path / "meta.json").write_text("[]", encoding="utf-8")
    html = _store(_file(LAST + timedelta(weeks=2), n=62))
    assert "Stored Clinic" in html


def test_two_files_in_one_second_are_in_the_order_stored(monkeypatch):
    from app.core.datasets import store
    monkeypatch.setattr(store.time, "strftime",
                        lambda *a: "2026-12-29T00:00:00Z")
    ids = [D.ingest(_file(LAST + timedelta(weeks=k), n=60 + k), "Clinic",
                    kind="count").id for k in range(5)]
    assert [d.id for d in D.list_datasets()] == ids[::-1]


def test_next_file_of_a_damaged_dataset_is_a_page(monkeypatch):
    a, b = _two()
    monkeypatch.setattr(DU, "damaged",
                        lambda ds: "broken" if ds.id == b.id else "")
    r = client.get(f"/data?update={b.id}")
    assert r.status_code == 200 and "Next file for Clinic" in r.text
    assert f'source={b.id}&' not in r.text


def test_next_file_opens_the_dataset_named_and_keeps_its_values_choice():
    a, b = _two()
    lone = D.ingest(_file(groups=("East",)), "Other", kind="count")
    client.get(f"/data?source={lone.id}")
    html = client.get(f"/data?update={b.id}").text
    assert source.dataset() == b.id
    assert re.search(r'<option value="count" selected>', html)
    # left to the numbers then, left to them now
    auto = D.ingest(_file(groups=("West",)), "Third")
    html = client.get(f"/data?update={auto.id}").text
    assert not re.search(r'<option value="(count|rate)" selected>', html)


def test_the_replay_picker_and_home_tell_the_files_apart():
    a, b = _two()
    html = client.get("/retro?tab=own").text
    got = re.findall(r'<option value="([^"]+)"[^>]*>(Clinic[^<]*)</option>',
                     html)
    assert dict(got)[b.id].strip() == "Clinic"
    assert "earlier file" in dict(got)[a.id]
    client.get(f"/data?source={a.id}")                  # the earlier, opened
    assert "Clinic (earlier file, " in client.get("/?tab=own").text


def test_the_forecast_settings_follow_the_name(monkeypatch):
    monkeypatch.setattr(DU, "_LAST", {})
    a = D.ingest(_file(groups=("North", "South")), "Clinic", kind="count")
    _older(a)
    DU._LAST[a.id] = {"forecast_date": "2026-11-07", "locations": ["South"],
                      "engine": "analogue", "weeks_to_drop": 1,
                      "replicates": 3, "season_start": "", "flusurv": False,
                      "ms_refused": True}
    _store(_file(LAST + timedelta(weeks=1), n=61), kind="count")
    new = D.list_datasets()[0]
    kept = DU._LAST[new.id]
    assert kept["locations"] == ["South"] and kept["weeks_to_drop"] == 1
    assert kept["forecast_date"] == "2026-12-19" and not kept["ms_refused"]
    # a kind read otherwise starts afresh
    _store(_file(LAST + timedelta(weeks=2), n=62), kind="rate")
    assert D.list_datasets()[0].id not in DU._LAST


def test_an_earlier_file_uploaded_again_says_a_newer_is_stored():
    a, b = _two()
    html = _store(_file(), kind="count")
    assert "already stored as Clinic" in html
    assert "A newer file of that name is stored." in html


def test_deleting_the_newest_says_which_file_follows():
    a, b = _two()
    html = client.get("/data?tab=own").text
    main, fold = html.split('id="ds-earlier"')
    assert 'data-before="1"' in main
    assert 'data-before="1"' not in fold.split("<script>")[0]
    assert re.search(r'data-stored="\d{4}-', fold)


OTHER = "If this is another dataset, store it under another name."


def test_another_dataset_of_the_same_name_is_said_and_takes_no_settings():
    """Two hubs name their target data alike (time-series.csv): the second
    is stored, said to read as another, and opens on its own settings."""
    a = D.ingest(_file(), "time-series", kind="count")
    _older(a)
    DU._LAST[a.id] = {"locations": ["North"], "forecast_date": "x"}
    html = _store(_file(value=lambda i, k: 400 + (i * 3 + k) % 50),
                  name="time-series")
    assert f"Most of the values both files hold differ. {OTHER}" in html
    (b,) = [d for d in D.list_datasets() if d.id != a.id]
    assert b.id not in DU._LAST
    # a revision of the newest weeks is this week's file
    c = D.ingest(_file(edit={("North", LAST): 1, ("South", LAST): 2}),
                 "time-series", kind="count")
    assert DU.what_changed(D.get(a.id), c)[1] == []


def _targets(shift=0, names=("cases", "deaths")) -> bytes:
    head, *rows = _file(LAST + timedelta(weeks=shift),
                        n=60 + shift).decode().split()
    return ("\n".join([f"{head},target"] + [
        f"{r},{t}" for t in names for r in rows]) + "\n").encode()


def test_the_next_file_opens_on_the_target_of_the_one_before():
    a = D.ingest(_targets(), "Clinic", kind="count", target="deaths")
    page = client.get(f"/data?update={a.id}").text
    assert 'name="target_before" value="deaths"' in page

    def check(raw, **data):
        return client.post("/data/datasets/check", files={
            "file": ("clinic.csv", raw)}, data=data).json()
    assert check(_targets(1))["target"] == ""               # asked for
    got = check(_targets(1), target_before="deaths")
    assert got["ok"] and got["target"] == "deaths"
    assert "<option selected>deaths" in got["html"]
    assert check(_targets(1), target_before="deaths",
                 target="cases")["target"] == "cases"
    # a file without it is read as any other
    got = check(_targets(1, ("cases", "beds")), target_before="deaths")
    assert not got["ok"] and 'value="" selected>choose' in got["html"]
    assert check(_file(), target_before="deaths")["ok"]
    # stored without script, and a refusal keeps it
    r = client.post("/data/datasets", data={
        "name": "Clinic", "target_before": "deaths", "next": "data"},
        files={"file": ("clinic.csv", _targets(1))})
    assert r.status_code == 200
    assert {d.meta["target"] for d in D.list_datasets()} == {"deaths"}
    r = client.post("/data/datasets", data={
        "name": "Clinic", "target_before": "deaths", "next": "data"},
        files={"file": ("clinic.csv", _targets(1, ("cases", "beds")))})
    assert r.status_code == 422
    assert 'name="target_before" value="deaths"' in r.text
    # the other target chosen after all: said, though the values are alike
    b = D.ingest(_targets(1), "Clinic", kind="count", target="cases")
    assert DU.what_changed(a, b)[1] == [
        "This file's target is cases; the file before's was deaths. "
        + OTHER]


def test_snapshots_gone_from_the_next_file_are_a_warning():
    head, *rows = _file().decode().split()
    raw = ("\n".join([f"{head},as_of"] + [f"{r},{LAST}" for r in rows])
           + "\n").encode()
    a = D.ingest(raw, "Clinic", kind="count")
    b = D.ingest(_file(LAST + timedelta(weeks=1), n=61), "Clinic",
                 kind="count")
    (w,) = DU.what_changed(a, b)[1]
    assert w.startswith("The file before held snapshots (as_of)")
    assert DU.what_changed(b, a)[1][0].startswith("The file before held 1 ")


def test_a_few_shared_values_say_nothing_of_the_dataset():
    a = D.ingest(_file(n=20), "Clinic", kind="count")
    b = D.ingest(_file(LAST + timedelta(weeks=18), n=20,
                       value=lambda i, k: 900 + i % 7), "Clinic",
                 kind="count")
    said, warn = DU.what_changed(a, b)
    assert "4 earlier values changed" in said
    assert not any(OTHER in w for w in warn)


def test_a_file_whose_record_is_damaged_is_stored_afresh():
    """Its folder shows on no page, so uploading the file again is the way
    back: the same id, whole again."""
    import json
    a = D.ingest(_file(), "Clinic", kind="count")
    p = a.path / "meta.json"
    m = json.loads(p.read_text(encoding="utf-8"))
    del m["has_as_of"]
    for bad in (json.dumps(m), "{"):
        p.write_text(bad, encoding="utf-8")
        assert D.list_datasets() == []
        assert "Stored Clinic" in _store(_file())
        (b,) = D.list_datasets()
        assert b.id == a.id and b.truth()

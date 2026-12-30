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
    assert re.fullmatch(r"Clinic \(earlier file, \d\d-\d\d \d\d:\d\d\)",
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


def test_a_record_with_no_time_is_still_listed():
    import json
    a, b = _two()
    p = a.path / "meta.json"
    m = json.loads(p.read_text(encoding="utf-8"))
    m["created"] = ""
    p.write_text(json.dumps(m), encoding="utf-8")
    assert DU.stored_when(D.get(a.id)) == ""
    assert {r["id"]: r["earlier"] for r in DU.dataset_rows()}[a.id] \
        == "earlier"
    assert client.get("/data?tab=own").status_code == 200

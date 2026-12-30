"""PRODUCTION: is the hub's target file whole? (the Data tab, Update data's
message, the Forecast tab and the start of a run)

`refusal`: why no run may read the file. Four faults, none of which any
archived or shipped file has (111 files, September 2023 to December 2026):
it cannot be read, it repeats a location and week, a date is not a Saturday,
or a value is neither a number nor blank. On 2026-11-04 the hub's live file
repeated 724 rows of 17 locations and lacked 491 others for seven minutes;
in a run on it one model fails at the 17 and the other starts from whichever
row came last.

`lost`: reported values the last archived file before the week held and this
one lacks. No archived file has lost one either, but a hub could mean to
withdraw one, so a real-time run on such a file asks for a confirmation and
records it."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Mapping, NamedTuple, Optional

import pandas as pd

from app.core import ttlcache

COLUMNS = ("date", "location", "value")
#: extra[KEY]: what the forecaster confirmed before the run, and the sha256
#: of the file it was about
KEY = "data_confirmed"
#: what to do about a refused file
ADVICE = "Update data again in a few minutes."


class Frame(NamedTuple):
    """One file as read: why it is refused ("" for a good one), and its
    reported values, {(date, location): value}."""
    refusal: str
    reported: Mapping


def _names() -> dict:
    from flubnf.settings import load_locations
    try:
        t = load_locations()
        return dict(zip(t.location.astype(str).str.zfill(2), t.location_name))
    except Exception:
        return {}


def _listed(codes, names: Mapping, n: int = 3) -> str:
    """'Ohio, Utah, Iowa and 9 more'."""
    got = sorted({names.get(c, c) for c in codes})
    if len(got) <= n:
        return ", ".join(got)
    return f"{', '.join(got[:n])} and {len(got) - n} more"


def _s(n: int) -> str:
    return "" if n == 1 else "s"


def _judge(path: Path) -> Frame:
    from app.core.data import _short_reason
    none: dict = {}
    try:
        t = pd.read_csv(path, dtype=str)
    except OSError:
        raise                    # it may read the next time: read() says so
    except Exception as e:
        return Frame(f"it could not be read ({_short_reason(e)})", none)
    gone = [c for c in COLUMNS if c not in t.columns]
    if gone:
        return Frame(f"it has no {gone[0]} column", none)
    if not len(t):
        return Frame("it has no rows", none)
    loc = t["location"].fillna("").str.strip().str.zfill(2)
    day = t["date"].fillna("").str.strip().str[:10]
    key = pd.DataFrame({"d": day, "l": loc})
    again = key.duplicated()
    if again.any():
        k = int(again.sum())
        return Frame(f"{k:,} row{_s(k)} repeat{'s' if k == 1 else ''} a "
                     f"location and week ({_listed(loc[again], _names())})",
                     none)
    when = pd.to_datetime(day, format="%Y-%m-%d", errors="coerce")
    odd = when.dt.dayofweek != 5
    if odd.any():
        k = int(odd.sum())
        return Frame(f"{k:,} row{_s(k)} {'is' if k == 1 else 'are'} not dated "
                     f"on a Saturday ({day[odd].iloc[0] or 'no date'})", none)
    text = t["value"].fillna("").str.strip()
    num = pd.to_numeric(text, errors="coerce")
    bad = (text != "") & ~num.between(float("-inf"), float("inf"),
                                      inclusive="neither")
    if bad.any():
        k, at, names = int(bad.sum()), bad.idxmax(), _names()
        return Frame(f"{k:,} value{_s(k)} {'is' if k == 1 else 'are'} not "
                     f"a number ({text[at][:20]!r}, "
                     f"{names.get(loc[at], loc[at])}, {day[at]})", none)
    kept = text != ""
    return Frame("", dict(zip(zip(day[kept], loc[kept]), num[kept])))


@ttlcache.ttl_cache(ttl_s=300.0)
def _read(path: str, mtime_ns: int, size: int) -> Frame:
    return _judge(Path(path))


def read(path) -> Frame:
    """The file judged, once while its size and time stand; one that could
    not be opened is tried again each time."""
    try:
        st = Path(path).stat()
        return _read(str(path), st.st_mtime_ns, st.st_size)
    except OSError as e:
        from app.core.data import _short_reason
        return Frame(f"it could not be read ({_short_reason(e)})", {})


def refusal(path) -> str:
    """Why no run may read this file, as the end of "it cannot be used: ";
    "" for a good one."""
    return read(path).refusal


def lost(path, week: str) -> tuple:
    """(how many, a sentence naming where) of the reported values the newest
    whole archived file before `week` held and this one lacks; (0, "") for
    none, for a refused file, and with no earlier file to compare."""
    from app.core import data as D
    now = read(path)
    if now.refusal:
        return 0, ""
    for v in sorted((v for v in D.vintages() if v < str(week)[:10]),
                    reverse=True):
        try:
            was = read(D.vintage_path(v))
        except FileNotFoundError:
            continue
        if not was.refusal:
            break
    else:
        return 0, ""
    gone = was.reported.keys() - now.reported.keys()
    if not gone:
        return 0, ""
    k = len(gone)
    return k, (f"{k:,} value{_s(k)} the hub reported by {v} "
               f"{'is' if k == 1 else 'are'} missing from its newest file "
               f"({_listed({c for _, c in gone}, _names())})")


def changed(path, other) -> int:
    """How many reported values differ between two files: one revised, one
    added, one gone."""
    a, b = read(path).reported, read(other).reported
    return sum(a.get(k) != b.get(k) for k in a.keys() | b.keys())


def mark(sha256: str, about: str) -> str:
    """What the Forecast tab's Run anyway box posts: a digest of the file
    and of what is confirmed (reported.Report.confirms), so a tick never
    stands for another file or another matter."""
    return hashlib.sha256(f"{sha256}|{about}".encode()).hexdigest()[:16]


def confirmed(extra) -> Optional[Mapping]:
    """A run's record of what was confirmed before it ({"week",
    "source_sha256", "words", "mark"}), or None."""
    got = (extra or {}).get(KEY) if isinstance(extra, Mapping) else None
    return got if isinstance(got, Mapping) else None

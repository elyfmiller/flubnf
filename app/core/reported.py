"""PRODUCTION: did every jurisdiction report the newest week, and which
newest weeks need a decision? (the Data tab's FluSight hub card, the Update
data message, the Forecast tab's anchor line and its Data issues box)

Read from the file a real-time run reads for the newest week
(app/core/data.py observed_source: the live target file when it holds that
week). Each location of the hub's locations table (50 states, DC, Puerto
Rico, US) is either reported or one of four gaps:

  no row     the file has no row for it on the newest week
  blank      the row is there, its value is blank
  zero       the value reads 0 (every newest-week 0: of the hub's such
             weeks since 2023 about three quarters stayed 0 once settled
             and none rose above 5, docs/MISSING-DATA.md, so it is a real
             low count, not a non-report; the Groundhog still needs a rule
             for it, app/core/missing.py ZERO_ANCHOR_RULES)
  collapsed  the value is under MS.PARTIAL_SHARE of a prior week of
             MS.PARTIAL_FLOOR or more (a partial report, or a real drop:
             9 of the 17 such weeks in the archive were later revised to
             at least twice the reported value)

A fifth kind is no gap: a week that fell below MS.FELL_SHARE of the one
before without collapsing (Report.fell). It is listed in the Data issues
box, folded and kept unless a choice is made, and leaves the week clean.

The first two make the week incomplete (Report.complete); the other two
are issues the forecaster decides per state on the Forecast tab (the Data
issues box, box_rows below), each preset to a recommendation (recommend:
a few if-then lines on the reported weeks). What a run does with an unreported week is
not restated here: the Groundhog's own walk (app/core/engines/analogue.py
_walk, MAX_ANCHOR_LAG, which the particle filter shares) is run over the
gap locations with the form's own trims and missing-data settings, so the
box says what the run will do. A run that drops its newest weeks is judged
on the newest week it uses.

A file no run may read (app/core/target_file.py) is said as such, and a check
that fails says so (Report.error): neither reads as a clean week, and a run on
a failed check asks for a confirmation first (Report.confirm). (Not listed: with a week dropped, a state that
reported the newest week but not the one before it. Both models forecast it
from the week before that, and the run's page says so.)
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path
from types import SimpleNamespace
from typing import Optional

import pandas as pd

from app.core import missing as MS
from app.core import target_file as TF
from app.core import ttlcache

#: newest weeks kept with each gap (the wording and the recorded choice)
RECENT_WEEKS = 8

REASON_TEXT = {"no row": "not reported", "blank": "blank value",
               "zero": "reads 0", "collapsed": "collapsed"}
#: gaps that leave the week incomplete (a value the models never saw)
UNREPORTED = ("no row", "blank")

#: the Data issues box's facts, from the hub survey (docs/MISSING-DATA.md)
ZERO_FACT = ("Of the hub's newest-week zeros since 2023, about three "
             "quarters stayed 0 once settled and none rose above 5.")
COLLAPSED_FACT = ("9 of the 17 such weeks in the archive were later revised "
                  "to at least twice the reported value.")
#: of newest weeks with 14 days or more of later data, from September 2023
#: to December 2026: 345 of 1,545 against 240 of 2,807; falls over 40%, 202
#: of 536; November and December of the last three seasons, 33 of 54 against
#: 77 of 593 (docs/MISSING-DATA.md)
FELL_FACT = ("Kept as reported unless changed here. In November and December "
             "since 2024, 61% of such weeks (33 of 54) were later revised up "
             "by over a quarter, against 13% of other weeks; over all months, "
             "22% against 9%.")
#: a choice in a few words (the tip, the run page)
CHOICE_WORDS = {"abstain": "no forecast", "level": "level", "extend": "extend",
                "blend": "blend", "set_aside": "both from the week before",
                "omit": "leave out",
                "keep": "keep", "carry": "from the last reported week"}


def _num(v: float) -> str:
    return f"{float(v):,.0f}"


def _md(week: str) -> str:
    """An ISO week as MM-DD (the box's option labels)."""
    return str(week)[5:10] if len(str(week)) >= 10 else str(week)


@dataclass
class Gap:
    """One location whose newest week needs a look."""
    location: str
    reason: str       # "no row" | "blank" | "zero" | "collapsed" | "fell"
    fips: str = ""
    prev: Optional[float] = None   # the reported week before the newest
    #: the newest reported weeks, oldest first, (ISO week, value); for a
    #: zero or collapsed week the newest one IS that week
    reported: list = field(default_factory=list)
    #: "forecast" | "no_groundhog" | "skip" | "unknown" (the walk failed)
    action: str = "skip"
    from_week: str = ""            # the week a run forecasts from
    why: str = ""                  # the engine's own note, when it made one

    @property
    def unreported(self) -> bool:
        return self.reason in UNREPORTED

    @property
    def zeros(self) -> int:
        """The run of trailing zeros (a zero gap), else 0."""
        return MS.zero_run([v for _, v in self.reported])

    @property
    def last_positive(self) -> Optional[tuple]:
        """(ISO week, value) of the newest positive week, or None."""
        for w, v in reversed(self.reported):
            if v > 0:
                return w, v
        return None

    @property
    def share(self) -> float:
        """The newest reported week over the one before it."""
        if len(self.reported) < 2 or not self.prev:
            return 1.0
        return self.reported[-1][1] / self.prev

    @property
    def can_set_aside(self) -> bool:
        """Whether setting the newest weeks aside is offered: 1 or 2
        trailing zeros after a positive week (MS.MAX_CARRY), or a collapsed
        week with a week before it."""
        if self.reason == "zero":
            return 1 <= self.zeros <= MS.MAX_CARRY and self.last_positive is not None
        return (self.reason in ("collapsed", "fell")
                and len(self.reported) >= 2)

    @property
    def aside(self) -> list:
        """The (week, value) rows a set-aside would treat as unreported."""
        if not self.can_set_aside:
            return []
        if self.reason == "zero":
            return list(self.reported[-self.zeros:])
        return list(self.reported[-1:])

    def what(self) -> str:
        """The gap in a few words, by consequence: 'reads 0, recent weeks
        1-4', 'reads 0 after 19, 24, 3', 'reads 0 for 5 weeks (last 2 on
        2026-05-30)', 'reads 8 after 194', 'not reported', 'blank value'."""
        if self.reason == "zero":
            n = self.zeros
            if n >= 2:
                lp = self.last_positive
                if lp is None:                # every kept week reads 0
                    return f"reads 0 for {n} weeks or more"
                return f"reads 0 for {n} weeks (last {_num(lp[1])} on {lp[0]})"
            prior = [v for _, v in self.reported[:-1]][-3:]
            if prior and max(prior) >= MS.ZERO_FLOOR:
                return "reads 0 after " + ", ".join(_num(v) for v in reversed(prior))
            if prior:
                lo, hi = min(prior), max(prior)
                rng = _num(lo) if lo == hi else f"{_num(lo)}-{_num(hi)}"
                return f"reads 0, recent weeks {rng}"
            return "reads 0"
        if self.reason in ("collapsed", "fell"):
            v = self.reported[-1][1] if self.reported else 0.0
            return f"reads {_num(v)} after {_num(self.prev or 0)}"
        return REASON_TEXT[self.reason]

    def flag(self) -> str:
        """The gap in two or three words (the box's row): '0 after 1, 4',
        '0, 0 after 4, 2', '0 for 5 wk', '8 after 194', 'not reported', 'blank
        value'."""
        if self.reason == "zero":
            n = self.zeros
            lp = self.last_positive
            if n >= 3 or lp is None:
                return f"0 for {n} wk"
            prior = [v for _, v in self.reported[:-n]][-(4 - n):]
            after = ", ".join(_num(v) for v in reversed(prior))
            zeros = ", ".join(["0"] * n)
            return f"{zeros} after {after}" if after else zeros
        if self.reason in ("collapsed", "fell"):
            v = self.reported[-1][1] if self.reported else 0.0
            return f"{_num(v)} after {_num(self.prev or 0)}"
        return REASON_TEXT[self.reason]

    def outcome(self) -> str:
        """What a run does, in a few words."""
        if self.action == "forecast":
            return f"forecast from {self.from_week}"
        if self.action == "no_groundhog":
            return "no Groundhog forecast"
        if self.action == "unknown":
            return "what a run does could not be worked out"
        return "skipped"


#: the recommendation rule's thresholds: a collapsed week whose two prior
#: weeks each fell by more than this share is read as a real drop
DROP_SHARE = 0.5


def recommend(g: Gap) -> tuple:
    """The recommended choice for one gap and why, (choice, reason); pure,
    from the gap's reported weeks alone. If-then, in this order:

      zero, 1-2 trailing zeros after a positive week, and the max of the
        3 weeks before them >= MS.ZERO_FLOOR: set_aside (a count that size
        does not fall to 0 in a week; a missed report is likely)
      zero, 1-2 trailing zeros, those weeks all below the floor: level
        (level scored best on such weeks, docs/MISSING-DATA.md)
      zero, 3 or more (or no positive week kept): level (its Poisson floor)
      collapsed, the two weeks before already falling by more than
        DROP_SHARE each: keep (the drop may be real)
      collapsed otherwise: set_aside (a partial report is likely)
      fell: keep, the default (a fall and a partial report look the same
        before the run; the box gives the revision counts instead of a
        recommendation)
      no row or blank: carry (the engines' own walk)
    """
    if g.reason == "zero":
        n = g.zeros
        if not g.can_set_aside:
            return "level", f"0 for {n} weeks; level falls back to a Poisson floor"
        prior = [v for _, v in g.reported[:-n]][-3:]
        if prior and max(prior) >= MS.ZERO_FLOOR:
            return "set_aside", f"{g.flag()} looks like a missed report"
        return "level", "small counts; level scored best on such weeks"
    if g.reason == "collapsed":
        v = [x for _, x in g.reported]
        if (len(v) >= 4 and v[-2] < DROP_SHARE * v[-3]
                and v[-3] < DROP_SHARE * v[-4]):
            return "keep", "falling for 2 weeks; the drop may be real"
        if g.can_set_aside:
            return "set_aside", f"{g.flag()} looks like a partial report"
        return "keep", "no week before it to forecast from"
    if g.reason == "fell":
        return "keep", "the default"
    return "carry", (f"forecast from {g.from_week}" if g.action == "forecast"
                     else g.why or "the engines' own walk")


@dataclass
class Report:
    week: str
    kind: str                      # "live" | "vintage"
    expected: int
    gaps: list = field(default_factory=list)
    #: states whose newest week fell below MS.FELL_SHARE of the one before
    #: without collapsing: no gap, so not in the lines above the box
    fell: list = field(default_factory=list)
    #: why nothing is known of the week's reporting ("" when it was
    #: checked): no run may read the file (`refused`), or the check failed
    error: str = ""
    refused: bool = False
    #: how many values the hub's earlier file held and this one lacks, and a
    #: sentence naming where (target_file.lost); the sentence alone when the
    #: two files could not be compared
    lost: int = 0
    lost_words: str = ""

    @property
    def problem(self) -> str:
        """The sentence shown instead of the counts when the week was not
        checked; "" when it was."""
        if not self.error:
            return ""
        return (f"The hub's target file cannot be used: {self.error}"
                if self.refused else
                f"Could not check which states reported: {self.error}")

    @property
    def confirm(self) -> str:
        """What a real-time run asks the forecaster to confirm first; "" for
        nothing, and for a file no run may read."""
        return "" if self.refused else self.problem or self.lost_words

    @property
    def confirms(self) -> str:
        """What a confirmation stands for (target_file.mark): the values
        gone, by name; for a check or a comparison that failed, that alone,
        since its reason may read differently each time it is tried."""
        if self.refused:
            return ""
        if self.error:
            return "not checked"
        return (self.lost_words if self.lost or not self.lost_words
                else "not compared")

    @property
    def max_lag(self) -> int:
        """Unreported weeks a run still forecasts across (the engines')."""
        from app.core.engines.analogue import MAX_ANCHOR_LAG
        return MAX_ANCHOR_LAG

    @property
    def unreported(self) -> list:
        return [g for g in self.gaps if g.unreported]

    @property
    def zeros(self) -> list:
        return [g for g in self.gaps if g.reason == "zero"]

    @property
    def collapsed(self) -> list:
        return [g for g in self.gaps if g.reason == "collapsed"]

    @property
    def complete(self) -> bool:
        """Every jurisdiction has a row with a value."""
        return not self.unreported and not self.error

    @property
    def clean(self) -> bool:
        """Complete, no newest week reads 0 or collapsed, and no earlier
        value is gone."""
        return not (self.gaps or self.error or self.lost_words)

    def _counts(self) -> list:
        """'2 not reported', '5 read 0', '1 collapsed', as they apply."""
        bits = []
        un = self.unreported
        if un:
            bits.append(f"{len(un)} not reported")
        if self.zeros:
            bits.append(f"{len(self.zeros)} read{'s' if len(self.zeros) == 1 else ''} 0")
        if self.collapsed:
            bits.append(f"{len(self.collapsed)} collapsed")
        if self.lost:
            bits.append(f"{self.lost:,} earlier value"
                        f"{'s' if self.lost != 1 else ''} gone")
        elif self.lost_words:
            bits.append("not compared with the earlier file")
        return bits

    def line(self) -> str:
        """The Data tab's line (and the Update data message's): 'All 53
        locations reported for week W' when clean (the hub's locations, US
        included, so not "jurisdictions": there are 52 of those), else
        short(); the week is on the card above it and the names are in the
        tip (details)."""
        if self.clean:
            return (f"All {self.expected} locations reported for week "
                    f"{self.week}")
        return self.short()

    def short(self) -> str:
        """The Forecast tab's line: 'All 53 reported', 'All 53 reported · 5
        read 0', '51 of 53 reported · 2 not reported · 1 collapsed'; the
        `problem` alone when the week was not checked."""
        if self.error:
            return self.problem
        n = self.expected - len(self.unreported)
        head = (f"All {self.expected} reported" if n == self.expected
                else f"{n} of {self.expected} reported")
        return " · ".join([head] + self._counts())

    def details(self) -> list:
        """Per-location sentences for the tip, one group per (flag,
        recommendation): 'No row: Nebraska, Utah. Forecast from
        2026-09-26.', '0 after 40, 40, 40: Ohio. Recommended: set aside
        (looks like a missed report).'"""
        if self.error:
            return [f"No run can read it. {TF.ADVICE}" if self.refused else
                    "A real-time run asks you to confirm first, and records "
                    "that the check did not run."]
        groups: dict = {}
        for g in self.gaps:
            if g.unreported:
                then = g.outcome()
                then = then[0].upper() + then[1:]
                if g.why:
                    then += f": {g.why}"
            else:
                choice, why = recommend(g)
                flag = g.flag()
                if why.startswith(flag):          # "0 after 40 looks like..."
                    why = why[len(flag):].strip()
                then = f"Recommended: {CHOICE_WORDS[choice]} ({why})"
            groups.setdefault((g.flag(), then), []).append(g.location)
        out = []
        for (what, then), locs in groups.items():
            out.append(f"{what[0].upper() + what[1:]}: {', '.join(locs)}. "
                       f"{then}.")
        if self.lost_words:
            out.append(f"{self.lost_words}. A real-time run asks you to "
                       "confirm first.")
        if self.gaps:
            out.append("Each is chosen per state in Data issues on the "
                       "Forecast tab and recorded with the run.")
        if self.zeros:
            out.append(ZERO_FACT)
        if self.collapsed:
            out.append(COLLAPSED_FACT)
        return out


def _classify(frame: pd.DataFrame, names: dict, week: str,
              weeks_to_drop: int = 0, drop_same_day: bool = False) -> tuple:
    """(gaps, falls) of the newest week, without actions, in the table's
    order. A newest value is compared with the last reported week before
    it, as the engines' own rule compares them (missing.tail_flags), so the
    box lists every state that rule acts on. The run's trims drop a
    state's newest reported weeks first, as the engines drop them: a state
    that reported is judged on the newest week the run uses."""
    wk = pd.Timestamp(week)
    at = frame[frame.date == wk]
    val = dict(zip(at.location, at.value))
    gaps, fell = [], []
    for fips, name in names.items():
        g = frame[(frame.location == fips) & (frame.date <= wk)]
        g = g[g.value.notna()].sort_values("date")
        k = int(weeks_to_drop) + int(bool(drop_same_day) and len(g) > 0
                                     and g.date.iloc[-1] == wk)
        g = g.iloc[:max(0, len(g) - k)].tail(RECENT_WEEKS)
        recent = [(str(d)[:10], float(v)) for d, v in zip(g.date, g.value)]
        if fips not in val:
            gaps.append(Gap(name, "no row", fips, reported=recent))
            continue
        if pd.isna(val[fips]):
            gaps.append(Gap(name, "blank", fips, reported=recent))
            continue
        if not recent:                      # the trims leave it no week
            continue
        new = recent[-1][1]
        p = recent[-2][1] if len(recent) >= 2 else None
        if new <= 0:
            gaps.append(Gap(name, "zero", fips, prev=p, reported=recent))
        elif (p is not None and p >= MS.PARTIAL_FLOOR
              and new < MS.PARTIAL_SHARE * p):
            gaps.append(Gap(name, "collapsed", fips, prev=p, reported=recent))
        elif (p is not None and p >= MS.FELL_FLOOR
              and new < MS.FELL_SHARE * p):
            fell.append(Gap(name, "fell", fips, prev=p, reported=recent))
    return gaps, fell


def _actions(gaps: list, week: str, zero_rule: str, weeks_to_drop: int = 0,
             drop_same_day: bool = False, partial_rule: str = "") -> None:
    """Fill each gap's action from the Groundhog's own walk (the form's
    trims and its two missing-data settings): the walk skips a location
    beyond MAX_ANCHOR_LAG unreported weeks, moves its anchor back
    otherwise, and a 0 anchor gives no Groundhog forecast
    (engines/analogue.py run) unless a zero-anchor rule is chosen for
    it."""
    from app.core.engines import analogue as AE
    knobs = {k: "missing" for k, v in (("data.trailing_zero", zero_rule),
                                       ("data.partial_week", partial_rule))
             if v == "missing"}
    spec = SimpleNamespace(
        engine="analogue", forecast_date=week, weeks_to_drop=weeks_to_drop,
        drop_same_day=drop_same_day, locations=[g.location for g in gaps],
        extra=({"knobs": knobs} if knobs else {}))
    notes: dict = {}
    flags: list = []
    walked = {}
    for loc, anchor, anchor_date, lag, _fc in AE._walk(spec, notes, flags):
        walked[loc] = (anchor, str(pd.Timestamp(anchor_date).date()), lag)
    for g in gaps:
        hit = walked.get(g.location)
        if hit is None:
            g.action = "skip"
            # the engine's note names the week and its age; said plainly
            m = re.search(r"(\d{4}-\d{2}-\d{2}) is (\d+) weeks",
                          str(notes.get(g.location) or ""))
            g.why = (f"its newest reported week, {m.group(1)}, is "
                     f"{m.group(2)} weeks old (more than "
                     f"{AE.MAX_ANCHOR_LAG} unreported)" if m else
                     "no reported week in the data")
            continue
        anchor, adate, lag = hit
        g.from_week = adate
        g.action = "forecast" if anchor > 0 else "no_groundhog"
        if g.action == "no_groundhog" and adate != week:
            g.why = f"its newest reported week, {adate}, reads 0"


class _WalkFailed(Exception):
    """The week was checked, but not what a run does with its gaps
    (`report`, each action "unknown"): raised, so it is not kept."""

    def __init__(self, report: Report):
        super().__init__()
        self.report = report


@ttlcache.ttl_cache(ttl_s=300.0)
def _check_cached(path: str, mtime_ns: int, size: int, kind: str,
                  week: str, loc_path: str, zero_rule: str,
                  weeks_to_drop: int = 0, drop_same_day: bool = False,
                  partial_rule: str = "") -> Report:
    from flubnf.settings import load_locations
    try:
        locs = pd.read_csv(loc_path, dtype=str)
    except Exception:
        locs = load_locations()
    names = dict(zip(locs.location.str.zfill(2), locs.location_name))
    t = pd.read_csv(path, dtype={"location": str})
    t["location"] = t["location"].str.zfill(2)
    t["date"] = pd.to_datetime(t["date"].astype(str).str[:10])
    t["value"] = pd.to_numeric(t["value"], errors="coerce")
    gaps, fell = _classify(t, names, week, weeks_to_drop, drop_same_day)
    for g in fell:                 # its newest week is reported and kept
        g.action, g.from_week = "forecast", g.reported[-1][0]
    rep = Report(week=week, kind=kind, expected=len(names), gaps=gaps,
                 fell=fell)
    if gaps:
        try:
            _actions(gaps, week, zero_rule, weeks_to_drop, drop_same_day,
                     partial_rule)
        except Exception as e:
            from app.core.data import _short_reason
            for g in gaps:
                g.action, g.from_week = "unknown", ""
                g.why = _short_reason(e)
            raise _WalkFailed(rep) from e
    return rep


def check(zero_rule: str = MS.TRAILING_ZERO, week: Optional[str] = None,
          weeks_to_drop: int = 0, drop_same_day: bool = False,
          partial_rule: str = "") -> Optional[Report]:
    """The newest week's report (or `week`'s, from the file a run anchored
    there reads), or None when there is no hub data; a report with an
    `error` when the file is refused or the check fails. `zero_rule` is
    the "Newest weeks reading 0" setting a run would use ("keep", the shipped default, or "missing"), `partial_rule` its
    "Collapsed newest week" setting, `weeks_to_drop` and `drop_same_day`
    its two trims: they move the week a state is forecast from."""
    from app.core import data as D
    kind = ""
    try:
        newest = D.newest_week()
        week = week or newest
        if not week:
            return None
        try:
            path, kind = D.observed_source(
                week, "realtime" if week == newest else "vintage")
        except FileNotFoundError:
            return None
        if not Path(path).is_file():
            return None                  # gone since it was found
        why = TF.refusal(path)
        if why:
            return Report(week, kind, 0, error=why, refused=True)
        from app.core.engines import analogue as AE
        st = Path(path).stat()
        try:
            rep = _check_cached(str(path), st.st_mtime_ns, st.st_size, kind,
                                week, str(AE.LOCATIONS), str(zero_rule or ""),
                                int(weeks_to_drop or 0), bool(drop_same_day),
                                str(partial_rule or ""))
        except _WalkFailed as e:
            rep = e.report
        if week != newest:
            return rep
        try:
            n, words = TF.lost(path, week)
        except Exception as e:           # the counts above stand
            n, words = 0, ("Could not compare the hub's target file with its "
                           f"earlier one: {D._short_reason(e)}")
        return replace(rep, lost=n, lost_words=words) if words else rep
    except Exception as e:
        return Report(week or "", kind, 0, error=D._short_reason(e))


# --- the Forecast tab's Data issues box -----------------------------------------------

#: the box's option labels, by choice, short: what each does for both
#: models is in the legend's "?" (templates/_data_issues.html). {value}
#: and {from} (MM-DD) are filled per state
OPTION_TEXT = {
    "abstain": "No forecast",
    "level": "Level",
    "extend": "Extend {value} from {from}",
    "blend": "Blend",
    "set_aside": "Both from {from}",
    "omit": "Leave out",
    "keep": "Keep {value}",
    "carry": "From {from}",
}
#: the carry label when the walk found no week to forecast from
CARRY_SKIP_TEXT = "Engines' own walk"
#: what a run does with a state the walk found no week for (Gap.outcome)
SKIPPED_TEXT = "skipped"


def choice_text(entry: Mapping) -> str:
    """A recorded per-state choice (missing.choices_of's entry) in the
    box's words, mid-sentence: 'both from 10-10', 'from 10-10' (the week
    it forecasts from, when the record names it), 'skipped' (a carry
    whose record names no week: the walk found none), 'level', 'kept',
    'left out', 'no forecast'; the key itself when unknown. A record from
    before the week was recorded (no from_week key) keeps the general
    words."""
    c = str((entry or {}).get("choice") or "")
    frm = str((entry or {}).get("from_week") or "")
    if c == "set_aside" and frm:
        return f"both from {_md(frm)}"
    if c == "carry" and frm:
        return f"from {_md(frm)}"
    if c == "carry" and "from_week" in (entry or {}):
        return SKIPPED_TEXT
    if c == "keep":
        return "kept"
    if c == "omit":
        return "left out"
    return CHOICE_WORDS.get(c, c)


def reason_text(what: str) -> str:
    """A recorded gap description ('no row', 'reads 0 after 1, 4') as the
    box says it now: an older record's 'no row' reads 'not reported'."""
    return REASON_TEXT["no row"] if what == "no row" else what


#: a state's choices that still apply while a run-wide setting counts its
#: newest week as unreported (covering_rules): both models then forecast
#: from the week before, as "Both from" does, whatever else is chosen
RULE_LEAVES = ("set_aside", "omit")


def covering_rules(g: Gap) -> list:
    """The run-wide settings (missing.KEYS) that, set to "missing", count
    this state's newest week as unreported, as the engines apply them
    (missing.tail_flags); under any of them only RULE_LEAVES apply.

    No settings for a state with no row or a blank value for the newest
    week: a setting may count its newest reported week as unreported too,
    but that only moves the engines' own walk ("From ...", carry) back
    further, so both its choices still apply."""
    if g.unreported:
        return []
    vals = [v for _, v in g.reported]
    return [k for k in MS.KEYS if MS.tail_flags(vals, {k: "missing"})]


def box_flag(g: Gap) -> str:
    """The box row's flag: Gap.flag(), and for an unreported state the
    walk found no week for (its newest reported week too old for both
    models, or none at all), that a run skips it: 'not reported,
    skipped'. Display only; the run records Gap.what()."""
    if g.unreported and g.action == "skip":
        return f"{g.flag()}, {SKIPPED_TEXT}"
    return g.flag()


def box_rows(report: Report) -> list:
    """One row per state for templates/_data_issues.html: {fips, name,
    issue, what, flag, hint, rec, why, reported, default, options: [(value,
    label)], aside: [[week, value]], rules}. `rec` and `why` are the
    recommendation (recommend()); `hint` is `why`; `rules` the run-wide
    settings that cover the state (covering_rules); `steep` marks a fall of
    over 40% (missing.STEEP_SHARE). Choices a state cannot
    take (extend, blend and set aside for 3 or more trailing zeros) are
    left out of its options. `flag` is box_flag's (a skipped state says
    so). The states that only fell (Report.fell) come last, the steepest
    fall first."""
    rows = []
    steepest = sorted(report.fell, key=lambda g: g.share)
    for g in [*report.gaps, *steepest]:
        opts = []
        lp = g.last_positive
        rec, why = recommend(g)
        if g.reason == "zero":
            fill = {"value": _num(lp[1]) if lp else "0",
                    "from": _md(lp[0]) if lp else ""}
            for c in MS.ZERO_CHOICES:
                if c in ("extend", "blend", "set_aside") and not g.can_set_aside:
                    continue
                opts.append((c, OPTION_TEXT[c].format(**fill)))
        elif g.reason in ("collapsed", "fell"):
            before = g.reported[-2] if len(g.reported) >= 2 else ("", 0.0)
            fill = {"value": _num(g.reported[-1][1]) if g.reported else "0",
                    "from": _md(before[0])}
            for c in MS.COLLAPSED_CHOICES:
                if c == "set_aside" and not g.can_set_aside:
                    continue
                opts.append((c, OPTION_TEXT[c].format(**fill)))
        else:
            fill = {"value": "", "from": _md(g.from_week)}
            for c in MS.UNREPORTED_CHOICES:
                text = (OPTION_TEXT[c].format(**fill)
                        if c != "carry" or g.from_week else CARRY_SKIP_TEXT)
                opts.append((c, text))
        rows.append({"fips": g.fips, "name": g.location, "issue": g.reason,
                     "what": g.what(), "flag": box_flag(g), "hint": why,
                     "rec": rec, "why": why,
                     "reported": [[w, v] for w, v in g.reported],
                     "default": MS.DEFAULT_CHOICE.get(g.reason, ""),
                     "options": opts,
                     "aside": [[w, v] for w, v in g.aside],
                     "rules": covering_rules(g),
                     "steep": g.reason == "fell" and g.share < MS.STEEP_SHARE})
    return rows

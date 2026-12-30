"""PRODUCTION: which locations one submission file covers, and why the
others are missing (the Output page and the run page, app/ui/routes).

Everything here is read from what the run already recorded: the file's
own rows, the run's requested locations (its spec) and its ledger
outcome: pf_failures (prepare, fit and collect), pf_anchor_notes and
analogue_anchor_notes (a fit origin or anchor moved back by unreported
newest weeks, an abstention, the Groundhog's "no forecast: newest week
reads 0"), submission_dropped (a location whose rows failed the checks,
app/core/submit.write_submission), submission_partial (a location written
without one of the horizons 0..3, submit.missing_horizons), submission_flat
(one written with one value at every quantile of a horizon,
submit.flat_note), submission_cut (one written without optional rows that
failed a check), data_flags
(newest weeks a missing-data rule or a per-state choice set aside),
left_out (states left out of both files on the Forecast tab, with the
reason), tail_cap (the locations the upper-tail cap marked) and tail_hist
(those the historical ceiling could not act on). Nothing is recomputed.
to_check puts the last two, and the rescale to the newest report, in one
list for a whole run.
"""
from __future__ import annotations

#: the member whose engine notes and failures explain a file
_NOTE_KEY = {"pf": "pf_anchor_notes", "analogue": "analogue_anchor_notes"}


def _pf_failure(outcome: dict, loc: str) -> str:
    """The recorded PF failure of `loc`'s cells ("<tag>" for prepare,
    "<tag>_r<n>" for a fit or collect), "" when none."""
    fails = outcome.get("pf_failures") or {}
    if not isinstance(fails, dict):
        return ""
    tag = loc.replace(" ", "_")
    for k in sorted(fails):
        if k == tag or k.startswith(tag + "_r"):
            v = str(fails[k])
            return v[len("FAIL: "):] if v.startswith("FAIL: ") else v
    return ""


def missing_reason(outcome: dict, member: str, model_id: str,
                   loc: str) -> str:
    """Why `loc` is not in `model_id`'s file, in plain words."""
    dropped = ((outcome.get("submission_dropped") or {}).get(model_id)
               or {})
    if loc in dropped:
        return f"left out of the file, its rows failed a check: {dropped[loc]}"
    # a state left out of both files by choice (the Forecast tab's Data
    # issues box; pipeline records the reason under left_out)
    left = outcome.get("left_out") or {}
    if isinstance(left, dict) and loc in left:
        return str(left[loc])
    note = str(((outcome.get(_NOTE_KEY.get(member, "")) or {})
                .get(loc)) or "")
    if note.startswith(("abstained", "no forecast")):
        return note
    if member == "pf":
        why = _pf_failure(outcome, loc)
        if why:
            if why.startswith("prepare: "):
                return "the fit could not be prepared: " + why[9:]
            return "the fit failed: " + why
    return "no forecast was recorded for it"


def moved_notes(outcome: dict, member: str) -> dict:
    """{location: note} for the locations whose anchor (or fit origin)
    sits on an earlier week: unreported newest weeks, or weeks a
    missing-data rule set aside."""
    out = {}
    for loc, v in sorted(((outcome.get(_NOTE_KEY.get(member, "")) or {})
                          .items())):
        if str(v).startswith("anchored on"):
            out[loc] = str(v)
    flags = (outcome.get("data_flags") or {})
    rows = flags.get(member) if isinstance(flags, dict) else None
    for r in rows or ():
        try:
            loc, week, rule = r["location"], r["week"], r.get("rule", "")
        except (TypeError, KeyError):
            continue
        if str(rule).startswith("zero-anchor"):
            bit = f"newest week {week} reads 0; {rule}"
        elif rule == "left out (Forecast tab)":
            continue                     # not in the file: missing_reason's
        else:
            bit = (f"newest week {week} set aside ({rule})" if rule else
                   f"newest week {week} set aside")
        out[loc] = f"{out[loc]}; {bit}" if loc in out else bit
    return out


#: what the pages say of a location the historical ceiling skipped
NO_CEILING = ("the historical ceiling had no recent level or no history to "
              "read, so it was not applied")


def cap_notes(outcome: dict, member: str) -> dict:
    """{location: note} for the locations the run's upper-tail cap marked
    in `member`'s forecast (tail_cap["by_location"], flubnf.tailcap
    .cap_record), and those the historical ceiling could not act on
    (tail_hist["unapplied"]). {} for a run that recorded neither."""
    from flubnf import tailcap
    out = {}
    cap = outcome.get("tail_cap")
    if isinstance(cap, dict):
        by = (cap.get("by_location") or {}).get(member) or {}
        for loc in sorted(by):
            notes = tailcap.flag_notes(by[loc], str(cap.get("mode") or ""))
            if notes:
                out[loc] = "; ".join(notes.values())
    hist = outcome.get("tail_hist")
    if isinstance(hist, dict):
        for loc in (hist.get("unapplied") or {}).get(member) or ():
            out[loc] = (f"{out[loc]}; {NO_CEILING}" if loc in out
                        else NO_CEILING)
    return out


#: the run page's list, in its order: each kind's heading, what it means for
#: a reader, and the marks of the cap's record (tailcap.FLAGS) that put a
#: location under it. A location is under the first that fits, with
#: everything its record says
CHECKS = (
    ("no_limit", "Limit not applied",
     "A setting that caps the high end found nothing to work from, so the "
     "forecast is as the model gave it.", ("no_level",)),
    ("thin", "Most of the upper range cut",
     "The upper-tail cap left little above the middle of the forecast, so "
     "it may be too sure of itself.", ("thin_upper",)),
    ("over", "Still at or over the cap's limit",
     "The middle of the forecast is so high, or the cap so held back, that "
     "the high end stays over the limit.",
     ("floor_bound", "median_over_limit", "median_not_positive")),
    ("moved", "Rescaled far to meet the newest report",
     "The newest report and the model's own estimate for that week "
     "disagree, and the forecast starts from the report. It may be a "
     "partial one.", ()))


def _k_word(k: float) -> str:
    """An exponent under 1 in a list of them; never "1" or "0", which would
    say the cap did nothing, or left nothing."""
    return ("under 0.001" if k < 0.001 else f"{k:.2g}" if k < 0.1
            else f"{min(k, 0.99):.2f}")


def to_check(outcome: dict, engine: str = "all") -> dict | None:
    """What a run recorded that a reader should look at before sending or
    using its forecasts, over all its locations and the models it was a run
    of (`engine`: a run of one model reads the other for its pages only):

    {"n": locations listed, "warn": whether a limit is behind one of them
     (a far rescale alone is common where counts are small), "groups":
     [{"key", "what", "means", "rows": [(member, location, why)]}] in
     CHECKS' order, without the empty ones, the farthest cut or moved
     first; "pulled": [{"member", "of": locations, "rows":
     [(location, exponent in words)], the smallest exponent first}], every
     location the cap's shrink form narrowed}.

    None for a run with none of these records (no cap and no rescale, or a
    run from before they were kept), which a page must not call clear."""
    from app.core import rescale
    from app.core.knobs import MEMBERS
    from flubnf import tailcap

    def members(d):                 # as the pages order them
        return sorted(d, key=lambda m: (m not in MEMBERS, MEMBERS.index(m)
                                        if m in MEMBERS else 0, m))
    cap, hist = (outcome.get(k) if isinstance(outcome.get(k), dict) else {}
                 for k in ("tail_cap", "tail_hist"))

    def ran(d):
        return {m: x for m, x in d.items() if x and engine in ("all", m)} \
            if isinstance(d, dict) else {}
    by, moved = ran(cap.get("by_location")), ran(rescale.of(outcome))
    unapplied = ran(hist.get("unapplied"))
    if not (by or moved or unapplied):
        return None
    mode = str(cap.get("mode") or "")
    rows: dict = {key: [] for key, *_ in CHECKS}
    skipped = {m: list(locs) for m, locs in unapplied.items()}
    pulled = []
    for m in members(by):
        for loc in sorted(by[m]):
            notes = tailcap.flag_notes(by[m][loc], mode)
            if loc in (skipped.get(m) or ()):
                skipped[m].remove(loc)
                was = notes.get("no_level")
                notes["no_level"] = f"{was}; {NO_CEILING}" if was \
                    else NO_CEILING
            key = next((k for k, *_, marks in CHECKS
                        if any(f in notes for f in marks)), None)
            if key:
                rows[key].append((m, loc, "; ".join(notes.values())))
        ks = sorted((float(r["k"]), loc) for loc, r in by[m].items()
                    if r.get("k") is not None and float(r["k"]) < 1)
        if ks:                      # (never "1", which is no pull at all)
            pulled.append({"member": m, "of": len(by[m]), "rows": [
                (loc, _k_word(k)) for k, loc in ks]})
    for m in members(skipped):
        rows["no_limit"] += [(m, loc, NO_CEILING) for loc in skipped[m]]
    k_of = {(m, loc): float(r.get("k") or 0)
            for m, d in by.items() for loc, r in d.items()}
    rows["thin"].sort(key=lambda r: k_of[r[:2]])
    for m in members(moved):
        rows["moved"] += [(m, loc, rescale.words(e))
                          for loc, e in rescale.outside(moved[m])]
    return {"n": len({loc for rs in rows.values() for _, loc, _ in rs}),
            "warn": any(rs for k, rs in rows.items() if k != "moved"),
            "groups": [{"key": k, "what": what, "means": means,
                        "rows": rows[k]}
                       for k, what, means, _ in CHECKS if rows[k]],
            "pulled": pulled}


def cap_from_left_out(by_location: dict, held: dict, codes: dict) -> tuple:
    """(count, horizons): the locations of the hub's file whose exponent
    (tailcap.cap_record: the shrink form's, one for every horizon) was set
    by a horizon that file leaves out, and which horizons those are.
    `by_location` is one member's record, `held` the submitted record's
    entry for the hub's file (app.core.submitted.held), `codes` maps
    location names to the hub's codes. (0, []) for none."""
    from flubnf.tailcap import TARGET
    sent = (held.get("horizons") or {}).get(TARGET) or {}
    n, which = 0, set()
    for loc, rec in (by_location or {}).items():
        h, hs = rec.get("horizon"), sent.get(str(codes.get(loc, loc)))
        if h is None or not hs or h in hs:
            continue
        n += 1
        which.add(h)
    return n, sorted(which, key=str)


def file_coverage(outcome: dict, member: str, model_id: str,
                  requested: list, present: set,
                  hub_total: int | None = None) -> dict:
    """One file's coverage for a page:

    {"n": requested locations in the file, "of": requested count,
     "missing": [(location, reason)], "moved": [(location, note)] for
     locations in the file, "partial": [(location, reason)] for locations
     in the file without one of the horizons 0..3 (submission_partial),
     "flat": the same for one value at every quantile of a horizon
     (submission_flat), "cut": for optional rows left out of the file
     (submission_cut),
     "cap": [(location, note)] for locations in the file the upper-tail
     cap marked (cap_notes),
     "rescaled": [(location, note)] for those whose draws were moved to the
     newest report by a factor outside rescale.BAND,
     "not_requested": hub locations the run did not ask for (0 when
     unknown)}."""
    requested = [str(x) for x in (requested or [])]
    present = {str(x) for x in (present or ())}
    missing = [(loc, missing_reason(outcome, member, model_id, loc))
               for loc in requested if loc not in present]
    moved = [(loc, why) for loc, why in moved_notes(outcome, member).items()
             if loc in present]

    def noted(key: str) -> list:
        """The file's locations the writer recorded under `key`."""
        got = (outcome.get(key) or {}).get(model_id) or {}
        return [(loc, str(why)) for loc, why in sorted(got.items())
                if loc in present] if isinstance(got, dict) else []
    cap = [(loc, why) for loc, why in cap_notes(outcome, member).items()
           if loc in present]
    from app.core import rescale
    far = [(loc, rescale.words(e)) for loc, e in rescale.outside(
        rescale.of(outcome).get(member) or {}) if loc in present]
    n = sum(1 for loc in requested if loc in present)
    extra = max(0, int(hub_total) - len(requested)) if hub_total else 0
    return {"n": n, "of": len(requested), "missing": missing,
            "moved": moved, "partial": noted("submission_partial"),
            "flat": noted("submission_flat"), "cut": noted("submission_cut"),
            "cap": cap, "rescaled": far,
            "not_requested": extra}

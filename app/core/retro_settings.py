"""A replay's recorded settings: the engine presets, the settings list a
run record prints, the one-click resume form, and the resume rules (which
mismatches refuse to pool completed weeks with new ones). Split out of
app/core/retro.py, which re-exports every name.

Sections: engine presets (ENGINES, ENGINE_LABELS, engine_label, pf_ran) |
the 6-state panel (PANEL6) | output-floor record values (FLOOR_*) | resume
rules (ResumeMismatch family, engine_build_change, location_scope_change,
engine_preset_change, oracle_step_change, donor_change, settings_change) |
the settings list (SCOPE_LABELS, settings_summary, season_knobs) |
resume_form_fields.
"""
from __future__ import annotations

import json

from app.core import missing as MS
from app.core.runs import LOCATION_LIST_LIMIT, locations_phrase

#: "pf": the filter beside the analogue (hours per season); "analogue": the
#: Groundhog alone (minutes, no engine install)
ENGINES = ("pf", "analogue")

#: the presets in plain words, as the form, the flash lines and every Run
#: settings block (console and reports) name them
ENGINE_LABELS = {"pf": "Oracle SIHRS and the Groundhog",
                 "analogue": "Groundhog only"}


def engine_label(engine, member: str = "") -> str:
    """A preset's plain name; an unknown key reads as itself. `member`: what
    the filter's member was in one replay (site_build.PF_LABEL_FILTER for
    one without the Oracle step); the preset's own words without."""
    if member and str(engine) == ENGINES[0]:
        return f"{member} and the Groundhog"
    return ENGINE_LABELS.get(str(engine), str(engine))


def pf_ran(engine) -> bool:
    """False only for the Groundhog-only preset: no particle filter, so no
    particle or replicate count describes the replay. A record without an
    engine predates the preset and ran the filter."""
    return str(engine or "pf") != "analogue"


#: the retro form's "panel6" scope, in the order the form has always posted
#: it. The order is written to the run record and to every week's manifest,
#: and a resumed week whose manifest differs is refitted from scratch, so it
#: is never reordered (the form's option sorts the abbreviations for
#: display only)
PANEL6 = ("Alaska", "New York", "Wyoming", "Pennsylvania", "Vermont",
          "California")


#: settings.output_floor in a season's run record: every week was stored
#: through the output floor (run_week). A season whose record lacks the key
#: was stored unfloored, before replays applied it (2026-09-25).
FLOOR_APPLIED = "applied"
#: ...or a season started unfloored and resumed after the change
FLOOR_FROM_RESUME = ("applied to the weeks stored from a resume on; the "
                     "weeks stored before it are unfloored")
#: what the settings list says for a record without the key
FLOOR_NOT_RECORDED = ("not applied to the stored forecasts (stored before "
                      "replays applied it)")


class ResumeMismatch(ValueError):
    """A resume asked for something other than what the tree was built
    with; completed weeks would be pooled with differently made ones."""


class KnobsMismatch(ResumeMismatch):
    """A resume asked for other model settings than the tree was built with."""


class LocationsMismatch(ResumeMismatch):
    """A resume asked for another location list than the tree was built
    with (a scope change, or the national row switched on or off)."""


class EngineBuildMismatch(ResumeMismatch):
    """A resume on another engine build (commit or local edits) than the
    completed weeks were fitted by."""


class EngineBuildChanged(EngineBuildMismatch):
    """The engine build changed while a season was running (a branch
    switched or a file edited mid-replay): the season stops before the next
    week rather than fit it with another engine."""


def engine_build_change(prior_settings, engine: str = "pf",
                        build: dict | None = None) -> str | None:
    """None when a resume may proceed on this machine's engine build: an
    analogue-only replay (no engine), a record with no build (older
    seasons resume as before), or the same commit and edited state.
    Otherwise the difference in plain words. `build` defaults to this
    machine's (app.core.engine_build)."""
    from app.core import engine_build as _eb
    if not pf_ran(engine):
        return None
    had = (prior_settings or {}).get("engine_build") \
        if isinstance(prior_settings, dict) else None
    if not isinstance(had, dict):
        # a record from before builds were recorded was fitted by the
        # private engine: it resumes as before there, never on the public one
        if prior_settings:
            now = _eb.engine_build() if build is None else build
            if (now or {}).get("engine") == "public":
                return ("were fitted before engine builds were recorded, by "
                        "the private engine; this machine's engine is "
                        f"{_eb.label(now) or 'the public engine'}")
        return None
    return _eb.change(had, _eb.engine_build() if build is None else build)


def location_scope(locations) -> set:
    """A location list as a comparable set, every national spelling one."""
    from app.core.us_national import is_us
    return {"US" if is_us(l) else str(l) for l in (locations or [])}


def _every_state() -> set:
    """What "all" is a replay of: every jurisdiction but the US row."""
    from flubnf.settings import load_locations
    t = load_locations()
    return set(t.location_name[(t.location.str.len() == 2)
                               & (t.abbreviation != "US")])


def location_scope_change(prior_locations, locations) -> str | None:
    """None when a resume over `locations` keeps the recorded list (or none
    was recorded); otherwise the plain-words difference, for the console
    and the CLI alike."""
    had, want = location_scope(prior_locations), location_scope(locations)
    if not had or had == want:
        return None
    if had - want == {"US"} and not want - had:
        return "replayed with US; this run leaves US out"
    if want - had == {"US"} and not had - want:
        return "replayed without US; this run adds it"
    return (f"replayed over {len(had)} location{'' if len(had) == 1 else 's'}"
            f"; this run asks for {len(want)}, a different list")


# What else a resume must not change, each in words that follow "has N
# completed weeks": None when it does not.


def engine_preset_change(prior, engine: str) -> str | None:
    """Whether a resume runs another engine preset than the weeks came from
    (a record without one predates the preset and ran the filter)."""
    had, want = pf_ran((prior or {}).get("engine")), pf_ran(engine)
    if not prior or had == want:
        return None
    was, now = (engine_label(ENGINES[0 if x else 1]) for x in (had, want))
    return (f"from the {was} preset"
            + ("" if had else ", which fits no filter")
            + f"; this run asks for {now}")


#: stored_oracle_step's answer for weeks of both kinds
STEP_MIXED = "mixed"


def stored_oracle_step(root, prior) -> str | None:
    """Which way the Oracle step went in a season's stored weeks, "applied",
    "none" or STEP_MIXED: by each week's oracle.json, else by the run record.
    None when neither says (weeks from before the step)."""
    from app.core.oracle import week_applied
    from app.core.retro_store import season_week_files
    from app.core.runs import oracle_applied
    said = {week_applied(f.parent) for f in season_week_files(root)} - {None}
    if len(said) > 1:
        return STEP_MIXED
    if not said and (prior or {}).get("oracle"):
        said = {oracle_applied(prior["oracle"])}
    return None if not said else "applied" if said.pop() else "none"


def oracle_step_change(stored: str | None, asked: str | None) -> str | None:
    """Whether a resume takes the Oracle step the other way: `stored` from
    stored_oracle_step, `asked` what the run's week_extra declares."""
    if stored == STEP_MIXED:
        return ("of two kinds, some replayed with the Oracle step and some "
                "without it")
    if not stored or not asked or stored == asked:
        return None
    return ("replayed without the Oracle step; this run takes it"
            if stored == "none" else
            "replayed with the Oracle step; this run leaves it out")


def donor_names(name) -> tuple[str, str]:
    """(the donor preset, the preset with its banks' digests) of a recorded
    week_extra name: "aux_preset:flusurv+flusurv@06eff6a7+oracle:none" is
    ("aux_preset:flusurv", "aux_preset:flusurv+flusurv@06eff6a7")."""
    full = str(name or "").split("+oracle:")[0].split("+knobs@")[0]
    return full.split("+")[0], full


def donor_change(prior, name) -> str | None:
    """Whether a resume draws on another donor preset. The same preset on a
    refreshed bank is not a change: the record keeps both names
    (week_extra_history)."""
    had, want = donor_names((prior or {}).get("week_extra"))[0], \
        donor_names(name)[0]
    if not had or had == want:
        return None

    def say(preset):
        kind, _, which = preset.partition(":")
        return (f"donor preset {which}" if kind == "aux_preset" and which
                else "no donor preset" if preset == "bare_analogue"
                else f"the donors of {preset}")
    return f"replayed with {say(had)}; this run asks for {say(want)}"


def command_line_flags(prior, stored: str | None) -> str:
    """The `flubnf retro run` options that finish a replay begun with what
    the console's form does not offer: no Oracle step, another donor preset;
    with them its own locations and each setting it ran at another value
    than today's default. "" when it has neither, or when no option asks for
    it (another caller's donors, a Groundhog-only replay)."""
    import shlex

    from app.core import knobs as K
    from app.core.engines.analogue import AUX_PRESETS, SHIPPED_AUX
    prior = prior or {}
    preset = donor_names(prior.get("week_extra"))[0]
    aux = ("none" if preset == "bare_analogue"
           else preset.partition(":")[2] or None)
    if (stored == STEP_MIXED or not pf_ran(prior.get("engine"))
            or not prior.get("locations")
            or (preset and aux not in (*AUX_PRESETS, "none"))):
        return ""
    out = (["--oracle", "none"] if stored == "none" else []) + (
        ["--aux", aux] if aux not in (None, SHIPPED_AUX) else [])
    if not out:
        return ""
    where = location_scope(prior.get("locations")) - {"US"}
    if where != _every_state():
        # (the command's "all" is a season's own list when it is over all)
        out += ["--locations", ",".join(map(str, prior["locations"]))]

    def text(v):
        return ("1" if v is True else "0" if v is False
                else ",".join(map(str, v)) if isinstance(v, (list, tuple))
                else str(v))
    for k, ran, _now in K.replay_differences(prior, {},
                                             step=stored != "none"):
        out += ["--knob", f"{k.key}={text(ran)}"]
    return " ".join(map(shlex.quote, out))


def settings_change(prior, knobs, engine: str,
                    step: str | None) -> tuple[str, str] | None:
    """Whether a resume runs a model setting at another value than the
    weeks (knobs.replay_differences): ("default", words) naming each default
    that moved since the replay began and that neither side names, else
    ("record", "") when the two records differ, for the caller to print."""
    from app.core import knobs as K
    diffs = K.replay_differences(
        prior, knobs, members=K.BOTH if pf_ran(engine) else K.GH_ONLY,
        step=step != "none")
    if not diffs:
        return None
    named = {*K.legacy_settings_knobs(prior or {}), *(knobs or {})}
    moved = [d for d in diffs if d[0].key not in named]
    if not moved:
        return "record", ""
    return "default", "replayed with " + ", ".join(
        f"{k.label} {K._fmt(had)}, the default then ({K._fmt(now)} now)"
        for k, had, now in moved)


#: labels for the retro form's scopes, when a replay recorded no location list
SCOPE_LABELS = {"panel6": "6-state panel", "all": "all 52 jurisdictions",
                "custom": "custom selection"}


def _build_label(build) -> str:
    """A recorded engine build as the settings list names it; "" when the
    record has none (seasons from before builds were recorded)."""
    from app.core import engine_build as _eb
    return _eb.recorded_label(build)


def season_build_label(meta: dict) -> str:
    """The PyBNF build a replay's filter weeks were fitted with, from its
    run record: the season's recorded build, else the builds its weeks
    recorded (several named when they differ), else "not recorded". Never
    this machine's engine: an archived or imported replay describes the
    build that ran it."""
    m = meta or {}
    lab = _build_label((m.get("settings") or {}).get("engine_build"))
    if lab:
        return lab
    wb = m.get("week_engine_builds")
    labs = []
    if isinstance(wb, dict):
        for b in wb.values():
            x = _build_label(b)
            if x and x not in labs:
                labs.append(x)
    if len(labs) == 1:
        return labs[0]
    if labs:
        return "mixed: " + "; ".join(labs)
    return "not recorded"


def settings_summary(meta: dict, member: str = "") -> list:
    """The settings that produced a replay, as (label, value) pairs, from
    its run record; [] when none were recorded (the sealed runs).
    `member`: what its weeks hold as the filter's member, where that is not
    the preset's (engine_label)."""
    s = (meta or {}).get("settings")
    if not isinstance(s, dict) or not s:
        return []
    locs = [str(l) for l in (s.get("locations") or [])]
    scope = str(s.get("scope") or "")
    where = locations_phrase(locs) if locs else SCOPE_LABELS.get(scope, scope)
    if scope == "custom" and len(locs) > LOCATION_LIST_LIMIT:
        where = f"{SCOPE_LABELS['custom']}, {where}"
    # particles, replicates and shard width describe the filter: a
    # Groundhog-only replay records the form's defaults, but no filter ran,
    # so they are omitted
    pf = pf_ran(s.get("engine"))
    pairs = [("season", str(s.get("season") or (meta or {}).get("season") or "")),
             ("locations", where),
             ("particles", f"{int(s.get('particles') or 0):,}"
              if pf and s.get("particles") else ""),
             ("replicates", str(s.get("replicates") or "") if pf else ""),
             ("shard width", str(s.get("width") or "") if pf else ""),
             ("engine", engine_label(s["engine"], member)
              if s.get("engine") else ""),
             ("PyBNF build", season_build_label(meta) if pf else "")]
    # only a record made through the knob channel says "model settings"
    # (the zero-anchor rule is a data decision, listed on its own line),
    # in words as a forecast run's are, less the particles and replicates
    # listed above, then the settings' digest (the season's "modified
    # settings" badge says no more than that they changed)
    from app.core import knobs as _knobs
    mk = _knobs.model_values(s.get("knobs") or {}) \
        if isinstance(s.get("knobs"), dict) else {}
    if mk:
        try:
            values = _knobs.from_record(mk)
            pairs.append(("model settings", _knobs.words(
                values, skip={"pf.particles", "pf.replicates"} if pf else ())))
            pairs.append(("settings digest", _knobs.digest(values)))
        except Exception:
            pairs.append(("model settings", "modified (unreadable record)"))
    # the Groundhog's zero-anchor rule: recorded with the replay; a season
    # replayed before the rule existed did what abstain does
    za = (s.get("knobs") or {}).get(MS.ZERO_ANCHOR_KEY) \
        if isinstance(s.get("knobs"), dict) else None
    pairs.append(("zero-anchor rule",
                  str(za) if za in MS.ZERO_ANCHOR_RULES else
                  f"{MS.ZERO_ANCHOR_LEGACY} (replayed before the rule existed)"))
    pairs.append(("zero-anchor weeks", MS.replay_zero_anchor_count(
        (meta or {}).get("data_flags"))))
    # whether the stored weeks went through the output floor (absent from
    # the record: stored before replays applied it)
    pairs.append(("output floor", str(s.get("output_floor")
                                      or FLOOR_NOT_RECORDED)))
    # the newest weeks a missing-data rule treated as unreported, counted
    # (the rows stay in the record's data_flags); absent when no rule is on
    pairs.append(("flagged weeks",
                  MS.replay_count((meta or {}).get("data_flags"))))
    return [(k, v) for k, v in pairs if v not in ("", None)]


def filter_note(meta: dict, narrowed: str = "") -> str:
    """How the Liu-West filter's scores beside the member's were made, for
    the season page: where its output floor acts (retro_store.
    filter_quantiles), and, in a replay with spread narrowing, how the two
    compare. `narrowed`: "" for none, "shown" when the filter's figure with
    the same narrowing is on the page, "elsewhere" when only the ratio of
    sums view has it, "part" when some weeks alone were narrowed."""
    from app.core.oracle import FILTER_NAME, MEMBER_NAME
    s = (meta or {}).get("settings")
    floor = s.get("output_floor") if isinstance(s, dict) else None
    said = (f"The {FILTER_NAME} is scored from its stored quantiles, with "
            f"the output floor on them. The {MEMBER_NAME} "
            + ("had the floor on its forecasting sample."
               if floor == FLOOR_APPLIED else
               "was stored without it, in all of the weeks or some."))
    if narrowed == "part":
        said += (f" Some weeks of this replay narrowed the {MEMBER_NAME} and "
                 "not the filter, so the two do not compare like for like.")
    elif narrowed:
        said += (f" This replay narrowed the {MEMBER_NAME}, so compare it "
                 "with the filter's figure \u201cwith the same "
                 "narrowing\u201d"
                 + (", on the ratio of sums view." if narrowed == "elsewhere"
                    else "."))
    return said


def season_knobs(meta: dict) -> dict:
    """The model-knobs record of a replay's run record ({} when shipped or
    from before the registry: an older tree is never marked modified). The
    zero-anchor rule, a data decision, is left out: it never marks a
    season modified (settings_summary lists it)."""
    from app.core import knobs as _knobs
    s = (meta or {}).get("settings")
    k = s.get("knobs") if isinstance(s, dict) else None
    return _knobs.model_values(dict(k)) if isinstance(k, dict) else {}


def resume_form_fields(meta: dict) -> dict | None:
    """The /retro/run form fields that resume a replay with its recorded
    settings (one-click resume). A recorded scope passes through; a bare
    location list resubmits as a custom selection. None when the record
    cannot name a scope (then only the form path is offered)."""
    s = (meta or {}).get("settings")
    if not isinstance(s, dict) or not s:
        return None
    season = str(s.get("season") or (meta or {}).get("season") or "")
    if not season:
        return None
    locs = [str(l) for l in (s.get("locations") or [])]
    scope = str(s.get("scope") or "")
    out = {"season": season, "mode": "resume"}
    # national is posted explicitly from the run's own list, not today's
    # default: a 52-jurisdiction replay must never resume as 53
    from app.core.us_national import is_us as _is_us
    out["national"] = "1" if (any(_is_us(l) for l in locs) if locs
                              else bool(s.get("national"))) else "0"
    if scope in ("panel6", "all"):
        out["locations"] = scope
        out["custom_locations"] = []
    elif locs:
        out["locations"] = "custom"
        out["custom_locations"] = locs
    else:
        return None
    for key in ("particles", "replicates", "width"):
        try:
            v = int(s.get(key) or 0)
        except (TypeError, ValueError):
            v = 0
        if v > 0:
            out[key] = v
    engine = str(s.get("engine") or "")
    if engine:
        out["engine"] = engine
    # the model knobs ride as one JSON field (only when recorded)
    if isinstance(s.get("knobs"), dict) and s["knobs"]:
        out["knobs"] = json.dumps(s["knobs"], sort_keys=True)
    return out

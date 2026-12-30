"""PRODUCTION: run ledger, workroot leasing, seeds and run-display helpers
(server, engines, retro).

Run ledger, workroot leasing, seed derivation, and run display helpers.

The lab's constitutional rules as code (the lab archive's docs/APP_DESIGN.md):

  rule 1  every run gets a fresh, exclusive workroot        -> lease_workroot()
  rule 2  every conf carries an explicit derived seed        -> derive_seed()
  rule 3  per-state numbers ship as >=3 seeded replicates    -> RunSpec.replicates
  ledger  every run reproducible from its row                -> Ledger

None is advisory: the engines refuse to run outside a leased workroot.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import subprocess
import time
import uuid
from dataclasses import dataclass, field, asdict
from functools import lru_cache, wraps
from pathlib import Path
from typing import Optional

#: the console's state folder; FLUBNF_STATE_DIR moves it (the test suite
#: points it at a temp folder, so every process a test starts inherits it)
APP_STATE = Path(os.environ.get("FLUBNF_STATE_DIR")
                 or Path(__file__).resolve().parents[1] / "state")

# Sections, in file order:
#   phrasing and settings rows   fmt_hms, locations_phrase,
#                                starting_settings, spec_settings,
#                                dataset_settings, model_settings_label,
#                                is_modified, is_research, version_pairs,
#                                _named
#   the Results table            MODE_LABELS, _tip, anchor_notes_row,
#                                zero_anchor_row, data_issues_row,
#                                results_html, dataset_results_html,
#                                settings_html
#   run ids, seeds, season       RUN_ID_RE, is_run_id, run_id_time,
#                                run_display, derive_seed,
#                                default_season_start
#   RunSpec                      RunSpec
#   ledger and workroots         _git_sha, same_commit, app_build,
#                                app_build_words, Ledger, run_order,
#                                lease_workroot


# --- phrasing and settings rows ------------------------------------------------

def fmt_hms(seconds) -> str:
    """Wall time as h:mm:ss, the one formatter every surface shares; None,
    NaN or negative -> '--' (never a fake zero)."""
    try:
        s = float(seconds)
    except (TypeError, ValueError):
        return "--"
    if s < 0 or s != s:                     # negative or NaN: no fake zero
        return "--"
    s = int(round(s))
    return f"{s // 3600:d}:{(s % 3600) // 60:02d}:{s % 60:02d}"


#: location lists up to this long are named in full; longer ones are counted
LOCATION_LIST_LIMIT = 8

#: the FluSight jurisdiction count (50 states, DC, Puerto Rico)
ALL_JURISDICTIONS = 52

ENGINE_LABELS = {"all": "both models (Oracle SIHRS and Groundhog)",
                 "pf": "Oracle SIHRS only",
                 "analogue": "Groundhog only",
                 "amcmc": "adaptive MCMC",
                 "retro": "particle filter (retrospective)"}


def _is_national(loc) -> bool:
    """Local alias of us_national.is_us (lazy import breaks a cycle)."""
    from app.core.us_national import is_us
    return is_us(loc)


def locations_phrase(locations) -> str:
    """A run's location scope for a person: the count, plus names when the
    list is short. US national is reported apart from the state count."""
    locs = [str(l) for l in (locations or [])]
    states = [l for l in locs if not _is_national(l)]
    tail = " plus US national" if len(states) != len(locs) else ""
    if not states:
        return ("US national only" if tail else "none")
    if len(states) >= ALL_JURISDICTIONS:
        return f"all {len(states)} jurisdictions{tail}"
    noun = "state" if len(states) == 1 else "states"
    if len(states) <= LOCATION_LIST_LIMIT:
        return f"{len(states)} {noun}{tail}: " + ", ".join(states)
    return f"{len(states)} {noun}{tail}"


def _outcome_dict(outcome) -> dict:
    if isinstance(outcome, str):
        try:
            outcome = json.loads(outcome or "{}")
        except (ValueError, TypeError):
            return {}
    return outcome if isinstance(outcome, dict) else {}


def starting_settings(spec, outcome=None) -> list:
    """spec_settings of a run about to start, in the words its row will
    have: under today's defaults, which the row records as the run opens
    (Ledger.open_run). `spec` is left as it is."""
    import copy
    from app.core.knobs import complete_record
    spec = copy.copy(spec)
    complete_record(spec)
    return spec_settings(spec, outcome)


def spec_settings(spec, outcome=None, run_id: str = "") -> list:
    """The settings that produced a console run, as (label, value) pairs.

    One formatter for the progress card, the run page and the weekly report.
    `spec` may be a RunSpec, the ledger's dict, or its JSON text; an
    unreadable spec yields [] rather than raising. `outcome` (the ledger's
    outcome, dict or JSON), when given, makes the list say what RAN rather
    than what was asked: the data file read, and a PF member that did not
    run (no engine on this machine) is not listed as run. `run_id` dates
    the run for pf_member_name (a run from before the Oracle step).
    """
    d = _spec_dict(spec)
    if not d:
        return []
    extra = d.get("extra") if isinstance(d.get("extra"), dict) else {}
    if extra.get("dataset"):
        return dataset_settings(d)
    engine = str(d.get("engine", "") or "")
    o = _outcome_dict(outcome)
    # the PF member asked for but not run: this machine has no engine
    pf_absent = (engine in ("all", "pf") and bool(o.get("pf_skipped"))
                 and "analogue" not in str(o.get("pf_skipped")))
    engine_label = ENGINE_LABELS.get(engine, engine or "unknown")
    if pf_absent:
        engine_label = (ENGINE_LABELS["analogue"]
                        + " (no PF engine on this machine)")
    # the mechanistic member as it ran (pf_member_name), as the run's
    # results and Storage name it: a run without the Oracle step, or from
    # before it, ran the filter alone, and the engine row is built from
    # that name (HUB_MEMBER_NAMES the other member's)
    from app.core.site_build import PF_LABEL_ORACLE
    ran_as = pf_member_name(o, run_id) if o else PF_LABEL_ORACLE
    pf_pre_step = bool(o) and _before_the_step(o, run_id)
    words = {"all": "both models ({pf} and {analogue})", "pf": "{pf}"}
    if ran_as != PF_LABEL_ORACLE and not pf_absent and engine in words:
        names = {**HUB_MEMBER_NAMES, "pf": ran_as}
        engine_label = words[engine].format(**names)
    pairs = [("forecast date", str(d.get("forecast_date", "") or "unknown")),
             ("locations", locations_phrase(d.get("locations"))),
             ("engine", engine_label)]
    if not (pf_absent or engine == "analogue"):
        pairs += [("replicates", str(d.get("replicates", "") or "")),
                  ("particles", f"{int(d.get('particles') or 0):,}")]
    # season start beside the date: it fixes the first observed week and anchor
    if d.get("season_start"):
        pairs.insert(1, ("season start", str(d["season_start"])))
    # the file the run read (app.core.data.source_record), after the date
    from app.core.data import source_phrase
    src = source_phrase(o.get("data_source"))
    if src:
        pairs.insert(1, ("data", src))
    # what the run was started in spite of, or why its file was not checked
    # (app.core.target_file)
    read = o.get("data_source")
    said = [f"{word}: {read[k]}" for k, word in (
                ("confirmed", "run anyway"), ("unchecked", "not checked"))
            if isinstance(read, dict) and read.get(k)]
    if said:
        pairs.insert(2 if src else 1, ("data check", "; ".join(said)))
    pairs.append(("weeks dropped", str(int(d.get("weeks_to_drop") or 0))))
    # only when the spec records the choice (older rows would be misdescribed)
    if "drop_same_day" in d:
        pairs.append(("same-day week",
                      "treated as unreported"
                      if d.get("drop_same_day") else "kept"))
    if int(extra.get("members") or 2) == 3:
        pairs.append(("research member", "two-strain SIHRS"))
    # older rows carry no aux key and ran the bare analogue, which this then says
    pairs.append(("Groundhog donors", analogue_donors_label(extra)))
    if pf_absent or engine == "analogue":
        pairs.append(("Oracle step", "not run (no PF member ran)"))
    elif o.get("pf_error"):
        # contained: the filter's own step raised, so the step had nothing
        # to work on (pf_error names the step and why)
        pairs.append(("Oracle step", "not run: the filter failed "
                                     f"({o['pf_error']})"))
    elif o.get("oracle") == ORACLE_FAILED:
        # contained: the run went on without the member (oracle_error)
        pairs.append(("Oracle step", "failed "
                                     f"({o.get('oracle_error') or 'no reason recorded'}), "
                                     "so no file under the member's name"))
    elif pf_pre_step:
        # the filter ran and the run recorded no bank: the step did not
        # exist yet (it records one on every run since)
        pairs.append(("Oracle step", "not applied (a run from before the "
                                     "step)"))
    else:
        pairs.append(("Oracle step", oracle_ran(o, run_id, d)
                      if o.get("oracle") not in (None, "", "none")
                      else oracle_label(extra, d)))
    # only a spec with a knobs record: shipped and older rows are unchanged.
    # The changed values in words, then how the files were named (the
    # override's reason and the digest: the run page's own card)
    mk = model_settings_label(d)
    if mk:
        pairs.append(("model settings", mk))
        pairs.append(("files", files_label(d, o)))
    # the per-state data choices and the zero-anchor rule (app/core/missing.py):
    # recorded data decisions, never "modified"; absent on a plain run
    pairs.append(("Data issues", data_issues_label(extra)))
    # the optional hub rows (knobs.OPTIONAL_KEYS): only when one is on
    from app.core import knobs as K
    pairs.append(("optional hub rows", K.optional_label(d)))
    return [(k, v) for k, v in pairs if v not in ("", None)]


def data_issues_label(extra: dict) -> str:
    """The settings value for a run's data decisions: the count against
    the box's recommendations ("5 states, 4 recommended, 1 changed: Utah
    set aside"; the changed states named, or every state on a record from
    before the rule) and the run-wide zero-anchor rule when one was set;
    "" when neither."""
    from app.core import missing as MS
    from app.core import reported as _rep
    bits = []
    states = MS.choices_of(extra)
    for loc in sorted(states):
        st = states[loc] or {}
        if st.get("choice") and not st.get("followed"):
            # the box's words, with the week a set-aside or carry forecasts from
            bits.append(f"{loc} {_rep.choice_text(st)}")
    text = ", ".join(bits)
    counts = MS.followed_line(states)
    if counts:
        text = f"{counts}: {text}" if text else counts
    za = MS.zero_anchor_of(extra)
    if za:
        rule = (f"Groundhog when the newest week reads 0: "
                f"{_rep.CHOICE_WORDS.get(za, za)}"
                + (" for the other states" if bits else ""))
        text = f"{text}; {rule}" if text else rule
    return text


#: the Groundhog wherever it runs on a custom dataset (its export file
#: keeps the model name FluBNF-Groundhog)
GROUNDHOG_OWN_DATA = "Groundhog (own data)"
#: the filter without the Oracle step, by its one name: a FluSight run or
#: replay that did not take the step, and every run on your own data
#: (exported as FluBNF-SIHRS)
SIHRS_FILTER = "SIHRS (Liu-West filter)"
#: a dataset run's members, as its settings name them
DATASET_ENGINE_LABELS = {
    "all": f"{GROUNDHOG_OWN_DATA} and {SIHRS_FILTER}",
    "pf": f"{SIHRS_FILTER} only",
    "analogue": f"{GROUNDHOG_OWN_DATA} only"}


def groups_phrase(locations) -> str:
    """A dataset run's scope: the group count, names when short."""
    locs = [str(l) for l in (locations or [])]
    if not locs:
        return "none"
    noun = "group" if len(locs) == 1 else "groups"
    if len(locs) <= LOCATION_LIST_LIMIT:
        return f"{len(locs)} {noun}: " + ", ".join(locs)
    return f"{len(locs)} {noun}"


def dataset_settings(d: dict) -> list:
    """spec_settings for a run on a custom dataset (extra['dataset']): the
    data source and groups, the members as they ran on it (no Oracle step,
    the Groundhog's donors), and the PF's size only when the PF ran."""
    extra = d.get("extra") if isinstance(d.get("extra"), dict) else {}
    ref = extra.get("dataset") or {}
    engine = str(d.get("engine", "") or "")
    truth = ("final data, not vintage-true"
             if extra.get("dataset_final") else "vintage-true (as_of snapshots)")
    pairs = [("forecast date", str(d.get("forecast_date", "") or "unknown")),
             ("data source", f"{ref.get('name', '?')} (your dataset; {truth})"),
             ("groups", groups_phrase(d.get("locations"))),
             ("models", DATASET_ENGINE_LABELS.get(engine, engine or "unknown"))]
    if engine in ("all", "pf"):
        if d.get("season_start"):
            pairs.append(("season start", str(d["season_start"])))
        pairs += [("replicates", str(d.get("replicates", "") or "")),
                  ("particles", f"{int(d.get('particles') or 0):,}"),
                  ("Oracle step", "off (its donor bank is FluSight-specific)")]
    pairs.append(("weeks dropped", str(int(d.get("weeks_to_drop") or 0))))
    if "drop_same_day" in d:
        pairs.append(("same-day week", "treated as unreported"
                      if d.get("drop_same_day") else "kept"))
    if engine in ("all", "analogue"):
        from app.core.custom_run import analogue_donors
        pairs.append((GROUNDHOG_OWN_DATA, analogue_donors(extra)))
    from app.core.custom_run import KNOB_NOTES
    mk = model_settings_label(d, notes=KNOB_NOTES)
    if mk:
        pairs.append(("model settings", mk))
    pairs.append(("output", "export files under non-hub names; never "
                            "submitted"))
    return [(k, v) for k, v in pairs if v not in ("", None)]


#: the knobs a run's settings list in rows of their own (spec_settings),
#: so its "model settings" row leaves them out
OWN_ROW_KNOBS = frozenset({"pf.particles", "pf.replicates", "run.season_start",
                           "run.weeks_to_drop", "run.drop_same_day"})


def model_settings_label(spec, notes=None) -> str:
    """'' for a shipped (or pre-registry) spec; else the changed values in
    words, e.g. 'Oracle blend weight 0.25 (default 0.5)', less those with
    a settings row of their own (knobs.words). How the files were named is
    files_label; the reason and the digest are the run page's. `notes`:
    what the run's kind says of a knob instead of its default (knobs.words).
    Lazy import: app.core.knobs imports this module."""
    from app.core import knobs as K
    # the optional-output knobs change no model (spec_settings names them)
    rec = K.model_record(spec)
    if not rec:
        return ""
    try:
        return K.words(K.from_record(rec), skip=OWN_ROW_KNOBS, notes=notes,
                       shipped=K.shipped_then(spec)) or "modified"
    except Exception:
        return "modified (unreadable record)"


def files_label(spec, outcome=None) -> str:
    """How a modified run's files were named: 'hub names, by override' or
    'non-hub names (-modified)', with an export's own mark (knobs
    .file_marks); '' for a shipped spec."""
    from app.core import knobs as K
    if not K.modified(spec):
        return ""
    return K.files_named(K.file_marks(spec, outcome), K.override_reason(spec)
                         ).replace("<hub id>", "").replace("<model>", "")


def report_settings(spec, outcome=None) -> list:
    """A run's settings as its weekly report lists them: spec_settings,
    with an override's reason after the "files" row. The report opens
    without the app, so it keeps why the files took the hub names (the
    console's cards keep the reason to the run page)."""
    from app.core import knobs as K
    pairs = spec_settings(spec, outcome)
    why = K.override_reason(spec) if K.modified(spec) else ""
    if not why:
        return pairs
    at = next((i + 1 for i, (k, _) in enumerate(pairs) if k == "files"),
              len(pairs))
    return pairs[:at] + [("override reason", why)] + pairs[at:]


def is_modified(spec) -> bool:
    """A run built with model settings off the shipped ones (a knobs
    record in its spec); never true for an older row."""
    from app.core import knobs as K
    return K.modified(spec)


def is_contained(spec) -> bool:
    """A run whose files are not for the hub: a research run, or a
    modified run whose files carry the non-hub name (an override puts the
    hub names back). Research runs stay off Home, Output, the model pages
    and the forecast archive; a modified run is shown there since
    2026-11-27 (the newest real-time run, whatever its settings), marked
    "modified settings", and Output's report card says "modified · non-hub
    names" for this kind."""
    from app.core import knobs as K
    return is_research(spec) or not K.hub_names(spec)


def oracle_label(extra: dict | None, spec=None) -> str:
    """One phrase for the Oracle step from a spec's extra: the plain filter
    for `oracle = none`; "on" with the weight `spec`'s own settings table
    holds; for a record without one, plain "on" (with its weight when that
    changed) when its knobs record changed an Oracle-step setting, else the
    console default (worded as a default: the bank is known only at run
    time and is named in the OUTCOME)."""
    extra = extra if isinstance(extra, dict) else {}
    if str(extra.get("oracle") or "") == "none":
        return f"none: {SIHRS_FILTER}, a research run"
    if spec is not None:
        from app.core import knobs as K
        w = K.table_of(spec)["values"].get("oracle.w")
        if w is not None:
            return f"on, weight {K._fmt(w)}"
        rec = K.model_record(spec)
        if "oracle.w" in rec:
            # the one value: a record may hold a setting this version lacks
            return f"on, weight {K._fmt(rec['oracle.w'])}"
        if any(k.startswith("oracle.") for k in rec):
            return "on"
    return "on (console default)"


def oracle_ran(outcome: dict, run_id: str = "", spec=None) -> str:
    """The Oracle step a finished run applied, with the weight it used: the
    one its outcome recorded ("oracle_step"); for a run from before that
    record, the one in its oracle.json, else the one its settings named;
    else "on, weight not recorded" (the weight of the day, and its files are
    gone). Never the weight a run started now would use."""
    from app.core.knobs import _fmt, model_record, table_of
    step = outcome.get("oracle_step")
    w = step.get("w") if isinstance(step, dict) else None
    if w is None and is_run_id(run_id):
        w = _recorded_weight(APP_STATE / "workroots" / run_id / "oracle.json")
    if w is None and spec is not None:
        w = model_record(spec).get(
            "oracle.w", table_of(spec)["values"].get("oracle.w"))
    try:
        return f"on, weight {_fmt(float(w))}"
    except (TypeError, ValueError):
        return "on, weight not recorded"


def _recorded_weight(path):
    """The "w" of a run's oracle.json; None when it cannot be read."""
    try:
        return _weight_of(str(path), os.stat(path).st_mtime_ns)
    except (OSError, ValueError, AttributeError):
        return None


@lru_cache(maxsize=256)
def _weight_of(path: str, _stamp: int):
    return json.loads(Path(path).read_text(encoding="utf-8")).get("w")


def analogue_donors_label(extra: dict | None) -> str:
    """One phrase for which donors the analogue engine ran with, from a
    spec's research dictionary: the preset and bank digests that
    _run_extra recorded ('flusurv+flusurv@06eff6a7'), or the bare
    analogue when the spec carries no auxiliary pools."""
    extra = extra if isinstance(extra, dict) else {}
    if extra.get("aux_pools"):
        label = str(extra.get("analogue_aux") or "auxiliary bank (unnamed)")
    else:
        label = "none (bare analogue)"
    return label + local_pools_label(extra)


def local_pools_label(extra: dict | None) -> str:
    """', own-state donors 0.50, size-matched donors' for the shipped form
    (since 2026-10-23; ', own-state donors 0.50' is the form of 2026-10-15
    to 2026-10-23), the research options named, for a run with locally
    weighted Groundhog pools
    (spec.extra['local_pools'], flubnf.analogue.LocalPooling); '' without."""
    from app.core.engines.analogue import effective_local_pools, shipped_forms
    extra = extra if isinstance(extra, dict) else {}
    if extra.get("dataset"):
        return ""
    try:
        cfg = effective_local_pools(extra)
    except ValueError:
        return ", local pools (unreadable)"
    if cfg is None:
        # the pooled form, however it was asked for: the knob at 0, an
        # explicit None, or a record from before 2026-10-15 (no key)
        return ", pooled (no own-state weight)"
    parts = []
    if float(cfg.get("own_share", 0) or 0) > 0:
        parts.append(f"own-state donors {float(cfg['own_share']):.2f}")
    if float(cfg.get("region_share", 0) or 0) > 0:
        parts.append(f"region {float(cfg['region_share']):.2f}")
    if cfg.get("own_site"):
        parts.append("own FluSurv-NET site")
    if cfg.get("anchor_floor"):
        parts.append(f"donor floor {float(cfg['anchor_floor']):g}")
    if not cfg.get("own_share") and cfg.get("anchor_weight"):
        # a weighting without the own share: say the own weight is off
        parts.insert(0, "no own-state weight")
    if cfg.get("anchor_weight") == "kernel" and any(
            f.get("anchor_weight") == "kernel"
            and float(cfg.get("kernel_sd", 1.0)) == f["kernel_sd"]
            and float(cfg.get("ess_floor", 0) or 0) == f["ess_floor"]
            for f in shipped_forms()):
        # a shipped kernel and its guard, named once (since 2026-10-23)
        parts.append("size-matched donors")
    else:
        if cfg.get("anchor_weight"):
            parts.append("donors weighted by " + (
                f"kernel s={float(cfg.get('kernel_sd', 1.0)):g}"
                if cfg["anchor_weight"] == "kernel" else cfg["anchor_weight"]))
        if cfg.get("ess_floor"):
            parts.append(f"effective-donor floor {float(cfg['ess_floor']):g}")
    if cfg.get("stage_sd"):
        parts.append(f"stage-matched donors s={float(cfg['stage_sd']):g}"
                     + (" (below only)" if cfg.get("stage_side") == "below" else ""))
    if cfg.get("trend_sd"):
        parts.append(f"trend-matched donors s={float(cfg['trend_sd']):g}")
    if cfg.get("winsor_q"):
        parts.append(f"ratios winsorised at {float(cfg['winsor_q']):g}")
    if cfg.get("repair_spikes"):
        parts.append("single-week spikes repaired")
    if cfg.get("exclude_weeks"):
        parts.append("weeks removed " + ", ".join(
            f"{a} to {b}" for a, b in cfg["exclude_weeks"]))
    return (", " + ", ".join(parts)) if parts else ", local pools (no weight)"


def is_research(spec) -> bool:
    """True when a run's spec is a research configuration: the two-strain
    member (members == 3 or variant 2strain; it failed its gate) or the
    plain filter. Derived from the ledger spec, so every surface agrees.
    Accepts spec_settings' three shapes; unreadable is not research."""
    extra = _spec_dict(spec).get("extra")
    if not isinstance(extra, dict):
        return False
    # the plain filter: its file is an export, never the date's forecast; a custom
    # dataset: never the date's forecast either
    # the Groundhog's local pooling: a run whose record asks for anything
    # but the shipped configuration (the pooled form included) is research;
    # a record without the key is from before 2026-10-15 and is what it was,
    # and so is one carrying a form that shipped before the current one;
    # a knob off its default is a modified run instead (app/core/knobs.py)
    from app.core.engines.analogue import effective_local_pools, shipped_forms
    if "local_pools" in extra:
        try:
            form = effective_local_pools(
                {k: v for k, v in extra.items() if k != "knobs"})
        except ValueError:
            form = "unreadable"
        # the shipped form, or one that shipped before it (a record of its
        # day), is not research
        if form not in shipped_forms():
            return True
    return (extra.get("members") == 3 or extra.get("variant") == "2strain"
            or str(extra.get("oracle") or "") == "none"
            or bool(extra.get("dataset")))


def badged_research(spec) -> bool:
    """Whether a page badges a run research: a research configuration on
    FluSight's data. A run on your own data is no hub forecast either
    (is_research), but that is what it is for, and its page, group and
    settings already name the dataset."""
    return is_research(spec) and not (
        (_spec_dict(spec).get("extra") or {}).get("dataset"))


def version_pairs(build: str = "", versions: dict | None = None) -> list:
    """The app build and engine versions behind an artifact; omitted when unknown."""
    v = versions or {}
    pairs = []
    if build:
        pairs.append(("app build", app_build_words(build, v.get("app_build"))))
    for key, label in (("pybnf", "pybnf"), ("bngsim", "bngsim"),
                       ("bionetgen", "BioNetGen")):
        if v.get(key):
            pairs.append((label, str(v[key])))
    # the engine checkout's branch and commit (recorded since the build
    # became known to the console; older rows have none)
    from app.core import engine_build as _eb
    lab = _eb.recorded_label(v.get("pybnf_build"))
    if lab:
        pairs.append(("PyBNF build", lab))
    # what else a number here depends on (recorded since late 2026): the
    # packages under the filter, by the lock that pins them or by name, and
    # the console's own
    lock, under, here = (v.get(k) for k in ("engine_lock", "engine_runtime",
                                            "console"))
    if lock:
        pairs.append(("engine lock (sha256)", str(lock)[:12]))
    elif isinstance(under, dict) and under:
        pairs.append(("engine packages", _named(under)))
    if isinstance(here, dict) and here:
        pairs.append(("app runs on", _named(here)))
    return pairs


def _named(versions: dict) -> str:
    """{"python": "3.12.1", "numpy": "2.5.4"} as "Python 3.12.1, numpy
    2.5.4"."""
    return ", ".join(f"{'Python' if k == 'python' else k} {x}"
                     for k, x in versions.items())


# --- the Results table (run.html, runs.html) -----------------------------------

#: what the form's two modes are called on a ledger row
MODE_LABELS = {"realtime": "real-time (newest week)",
               "vintage": "vintage (archived week)"}

#: (label, relWIS key, cells key) per scored model, in table order. Older
#: ledger rows may also carry the retired blend's keys; they are not shown.
_RESULT_ROWS = (("Oracle SIHRS", "pf_relwis", "pf_relwis_cells"),
                ("Groundhog", "analogue_relwis", "analogue_relwis_cells"))


#: the least the rounding alone must move a relWIS to be said: over many
#: large locations it moves the third decimal, for a small one far more
ROUNDING_SHOWS = 0.005


def score_note(o: dict, member: str) -> str:
    """What to say after `member`'s run-time relWIS, the model's own
    forecast's, where the values for its file score otherwise at the three
    decimals shown: "before the upper-tail cap and rounding, 0.912 after";
    without a ceiling or a cap, "before rounding, ..." from ROUNDING_SHOWS
    on. True of a member whose file was withheld too. "" where the two read
    the same. A capped
    run without the second score (from before 2026-12-30, or it failed)
    says what the first is before."""
    from app.core.written import tail_words
    tail = tail_words(o)
    had, now = (o.get(f"{member}_relwis{x}") for x in ("", "_written"))
    if had is None:
        return ""
    if now is None:
        failed = o.get(f"{member}_written_score_error")
        return (f"before {tail}" + (", not scored after" if failed else "")
                if tail else "")
    a, b = f"{float(had):.3f}", f"{float(now):.3f}"
    least = 0.0005 if tail else ROUNDING_SHOWS - 0.0005
    return "" if abs(float(a) - float(b)) < least else (
        f"before {f'{tail} and ' if tail else ''}rounding, {b} after")


#: the relWIS convention, shown in a "?" tip beside the results heading
HUB_RESULTS_NOTE = ("relWIS vs the FluSight baseline, pooled over fitted "
                    "states (US excluded); below 1.000 beats it.")


def _tip(tid: str, label: str, text: str, gloss: str = "") -> str:
    """The "?" explainer markup of templates/_tips.html (tip macro), for
    HTML built here; text is a fixed phrase, escaped anyway. `gloss`, a
    glossary key (app/core/glossary.py), ends it with the link to that
    entry, as the macro's `gloss` does; for the console's pages only."""
    import html as _html
    t = _html.escape(text)
    if gloss:
        from app.core import glossary
        t += (f' <span class="uk-gloss"><a class="uk-term" '
              f'href="{glossary.href(gloss)}">More in the glossary</a></span>')
    return (f'<span class="tip"><button type="button" class="tipbtn" '
            f'aria-label="About {label}" aria-describedby="tip-{tid}">?</button'
            f'><span class="tipbox" role="tooltip" id="tip-{tid}">{t}</span></span>')


#: the run record's per-member anchor notes (engine notes: a location whose
#: anchor or fit origin unreported newest weeks moved back, or that abstained)
ANCHOR_NOTE_KEYS = (("pf", "pf_anchor_notes"),
                    ("analogue", "analogue_anchor_notes"))
#: the members as the hub run page names them
HUB_MEMBER_NAMES = {"pf": "Oracle SIHRS", "analogue": "Groundhog"}


#: when the Oracle step came into the console: the commit that added it
#: and outcome["oracle"] (ba53035e, 2026-09-22 19:53:44 -07:00), in a run
#: id's own form (the machine's local time; the lab's clock is -07:00).
#: A run that started before it ran the filter alone, however it ended
ORACLE_STEP_SINCE = "20260922T195344"


#: a console run's outcome["oracle"] when the Oracle step raised and the run
#: went on without the member (app/ui/pipeline.py): the filter's own sample
#: is kept, nothing ships under the member's name
ORACLE_FAILED = "failed"

#: spec.extra["oracle"] of a run whose form asked for the Oracle step in so
#: many words; a record without the key took the step too (oracle.wanted)
ORACLE_APPLIED = "applied"


def oracle_applied(value) -> bool:
    """Whether a recorded Oracle-step value says the step was applied: a
    run's bank label (outcome and results.json "oracle") or a replay's
    "applied" (its settings). No value, "none" (the plain filter, a
    research run, in any wording that starts so) and ORACLE_FAILED are
    not applied. The one reading of the value for the run pages, the
    season trees and the pipeline."""
    v = str(value or "")
    return bool(v) and v != ORACLE_FAILED and not v.startswith("none")


def pf_member_name(outcome: dict, run_id: str = "") -> str:
    """The mechanistic member's name on one run, from its ledger outcome,
    by the season trees' rule (site_build.PF_LABEL_ORACLE and
    PF_LABEL_FILTER): the member when the run applied the Oracle step (its
    bank label) or asked for it (oracle_wanted, which the pipeline records
    before the fits: a run that ended between them and the step), the
    filter alone when it ran without it (oracle = none, or a run from
    before the step: _before_the_step, which `run_id` dates) or when the
    step failed (ORACLE_FAILED: nothing was written under the member's
    name). Any other
    run (its filter never ran, or it ended in an error after the step came
    in, before recording either) is named for the member it was to run; a
    run on a dataset as the dataset pages name its member
    (custom_run.MEMBER_LABELS). Storage's ledger and the run page name the
    member this one way, in every fact of the run."""
    from app.core.site_build import PF_LABEL_FILTER, PF_LABEL_ORACLE
    o = outcome if isinstance(outcome, dict) else {}
    if o.get("dataset"):
        from app.core.custom_run import MEMBER_LABELS
        return MEMBER_LABELS["pf"]
    ox = str(o.get("oracle") or "")
    if ox:
        return PF_LABEL_ORACLE if oracle_applied(ox) else PF_LABEL_FILTER
    if "oracle_wanted" in o:
        return PF_LABEL_ORACLE if o["oracle_wanted"] else PF_LABEL_FILTER
    return (PF_LABEL_FILTER if _before_the_step(o, run_id)
            else PF_LABEL_ORACLE)


def results_pf_name(results, run_id: str = "") -> str:
    """pf_member_name for a page that holds a run's results.json (or a
    report's bundle, which records "oracle" too) and not its ledger row.
    The file keeps what the run recorded of the step ("oracle": the bank,
    "none", ORACLE_FAILED, or null from before the step) and the models it
    stored, which say whether the filter ran."""
    r = results if isinstance(results, dict) else {}
    o = {k: r[k] for k in ("dataset", "oracle") if r.get(k)}
    ran = (r.get("models") or {}).get("pf")
    if ran:
        o["pf_cells"] = len(ran)
    return pf_member_name(o, run_id)


def _before_the_step(o: dict, run_id: str = "") -> bool:
    """Whether an outcome is a run's from before the Oracle step existed.
    Its filter ran, and it records neither the step's bank (oracle) nor
    what it asked of the step (oracle_wanted), as every run since does.
    A run that started before ORACLE_STEP_SINCE (`run_id`'s start) is
    one, however it ended. After it, or undated, a run that finished is
    one too (a console not yet restarted on the step's build), but one
    that ended in an error is not: it may have stopped between its fits
    and the step, so it keeps the member's name."""
    if o.get("oracle") or "oracle_wanted" in o or not (
            "pf_cells" in o or o.get("pf_relwis") is not None):
        return False
    started = str(run_id or "")[:15]
    if is_run_id(run_id) and started < ORACLE_STEP_SINCE:
        return True
    return not o.get("error")


def anchor_notes_row(o: dict, names: dict, skip=()):
    """The Results table's one row for both members' anchor notes, or None
    when neither recorded any (a shipped run on complete data): a count per
    member in the cell, every location's note in the "?" tip. `skip`: the
    states chosen in Data issues (that row says theirs)."""
    import html as _html
    parts, lines = [], []
    for m, key in ANCHOR_NOTE_KEYS:
        notes = o.get(key)
        if not isinstance(notes, dict) or not notes:
            continue
        # a newest week that reads 0 is not an unreported week: its own row
        # (the zero-anchor row); a set-aside that did not apply is the
        # Data issues row's
        notes = {k: v for k, v in notes.items()
                 if not str(v).startswith(_OWN_ROW_PREFIXES) and k not in skip}
        if not notes:
            continue
        name = names.get(m, m)
        ab = sum(str(v).startswith("abstained") for v in notes.values())
        moved = len(notes) - ab
        bits = []
        if moved:
            bits.append(f"{moved} location{'s' if moved != 1 else ''} "
                        "anchored earlier")
        if ab:
            bits.append(f"{ab} abstained")
        parts.append(f"{name}: {', '.join(bits)}")
        lines += [f"{name}, {loc}: {v}." for loc, v in sorted(notes.items())]
    if not parts:
        return None
    tip = _tip("anchor-notes", "unreported newest weeks",
               "The newest week or two was not reported, so the forecast "
               "starts from the last reported week and every horizon is "
               "still counted from the forecast date. More than two such "
               "weeks and the location abstains. " + " ".join(lines))
    return ("Unreported newest weeks",
            _html.escape("; ".join(parts)) + tip)


#: the engine note of a location with no forecast from its newest week
#: (the Groundhog: a newest count of 0 is a ratio of nothing)
NO_FORECAST = "no forecast"
#: the engine note of a location whose donors were too few to forecast
#: from (app/core/engines/analogue.py): not a newest week reading 0
NO_DONORS = "no forecast: the donors gave no distribution"
#: notes with a Results row of their own (not "Unreported newest weeks")
_OWN_ROW_PREFIXES = (NO_FORECAST, "zero-anchor", "set-aside not applied")


def zero_anchor_row(o: dict, names: dict, skip=()):
    """The Results table's row for the Groundhog's locations whose newest
    week read 0 (engine notes "no forecast ..." = abstained, or
    "zero-anchor <rule>: ..."), or None: a count per rule, each location's
    note in the "?" tip. `skip`: the states chosen in Data issues (that row
    says theirs)."""
    import html as _html
    from app.core import missing as MS
    parts, lines = [], []
    for m, key in ANCHOR_NOTE_KEYS:
        notes = o.get(key)
        if not isinstance(notes, dict):
            continue
        by: dict = {}
        for loc, v in sorted(notes.items()):
            v = str(v)
            if v == NO_DONORS or loc in skip:
                continue                        # no_donors_row's, Data issues'
            if v.startswith(NO_FORECAST):
                by.setdefault("abstain", []).append(loc)
            elif v.startswith(MS.ZERO_ANCHOR_NOTE + " "):
                rule = v[len(MS.ZERO_ANCHOR_NOTE) + 1:].split(":", 1)[0]
                by.setdefault(rule, []).append(loc)
            else:
                continue
            lines.append(f"{names.get(m, m)}, {loc}: {_note_words(v)}.")
        if not by:
            continue
        bits = [f"{len(by[r])} {r}" for r in MS.ZERO_ANCHOR_RULES if r in by]
        bits += [f"{len(v)} {r}" for r, v in sorted(by.items())
                 if r not in MS.ZERO_ANCHOR_RULES]
        parts.append(f"{names.get(m, m)}: {', '.join(bits)}")
    if not parts:
        return None
    tip = _tip("zero-anchor", "locations whose newest week read 0",
               "The Groundhog forecasts a ratio of the newest count, so a "
               "newest week that reads 0 gives it nothing to scale: it "
               "abstains (no forecast, the location is left out of its "
               "file) unless a rule was chosen for the state: "
               "level (the mean of the last 4 weeks), extend (the last "
               "positive week carried forward) or blend (the two averaged). "
               + " ".join(lines))
    return ("Newest week reading 0", _html.escape("; ".join(parts)) + tip)


def _note_words(note: str) -> str:
    """An engine note as the page says it: the rule's word, not its key
    ("zero-anchor level: ..." reads "level: ...")."""
    from app.core import missing as MS
    return note.removeprefix(MS.ZERO_ANCHOR_NOTE + " ")


#: kept for callers that knew the row by its old name
no_forecast_row = zero_anchor_row


def no_donors_row(o: dict, names: dict):
    """The Results table's row for the Groundhog's locations that abstained
    because too few weeks in earlier seasons were like the newest one (the
    engine's NO_DONORS note), or None: a count per member, the locations in
    the "?" tip."""
    import html as _html
    parts, locs = [], []
    for m, key in ANCHOR_NOTE_KEYS:
        notes = o.get(key)
        if not isinstance(notes, dict):
            continue
        few = sorted(loc for loc, v in notes.items() if str(v) == NO_DONORS)
        if few:
            parts.append(f"{names.get(m, m)}: {len(few)} abstain")
            locs += few
    if not parts:
        return None
    tip = _tip("no-donors", "locations with too few donors",
               "The Groundhog forecasts from weeks like the newest one in "
               "earlier seasons; with too few of them (30 by default) it "
               "abstains. " + ", ".join(locs) + ".")
    return ("Too few donors", _html.escape("; ".join(parts)) + tip)


def data_issues_row(o: dict, spec_extra: dict, names: dict):
    """The Results table's one row for the per-state choices a run carried
    (app/core/missing.py): what came of them, "1 set aside, 1 left out, 2
    level, 1 anchored earlier", a set-aside that no longer matched the data
    counted too; every state's issue, choice and engine note in the "?"
    tip. Each count is of states: one state two models anchored earlier
    is "1 anchored earlier". A state a model made no forecast for (the
    engine notes "no forecast: newest week reads 0" and "abstained: ...",
    which carry no data flag) counts as "no forecast", the box's word, so
    "as reported" is said only when no chosen state has a note (the
    donors' abstention excepted: Too few donors says it). The count
    against the recommendations is Run settings' (Data issues). None when
    the run carried none: the Unreported and Newest week reading 0 rows
    then say what the engines did."""
    import html as _html
    from app.core import missing as MS
    from app.core import reported as _rep
    flags = o.get("data_flags") if isinstance(o.get("data_flags"), dict) else {}
    states = MS.choices_of(spec_extra)
    if not states:
        return None
    lines = []
    for loc in sorted(states):
        st = states[loc] or {}
        # the box's words: an older record's "no row" reads "not reported",
        # a set-aside or carry names the week it forecasts from
        what = _rep.reason_text(str(st.get("what") or st.get("issue") or ""))
        lines.append(f"{loc}: {what}; {_rep.choice_text(st)}.")
    # the notes' outcomes as rows choices_line counts beside the flags, once
    # per state and word whichever model wrote them: a zero-anchor rule by
    # its word, no forecast (abstain) by the box's
    noted, not_applied, moved = [], set(), set()
    for m, key in ANCHOR_NOTE_KEYS:
        notes = o.get(key) if isinstance(o.get(key), dict) else {}
        for loc, v in sorted(notes.items()):
            v = str(v)
            if v.startswith(MS.NOT_APPLIED_NOTE):
                not_applied.add(loc)
            elif loc not in states or v == NO_DONORS:
                continue
            elif v.startswith("anchored on"):
                moved.add(loc)
            elif v.startswith((NO_FORECAST, "abstained")):
                noted.append({"location": loc,
                              "rule": f"{MS.ZERO_ANCHOR_NOTE} abstain"})
            elif v.startswith(MS.ZERO_ANCHOR_NOTE + " "):
                rule = v[len(MS.ZERO_ANCHOR_NOTE) + 1:].split(":", 1)[0]
                noted.append({"location": loc,
                              "rule": f"{MS.ZERO_ANCHOR_NOTE} {rule}"})
            lines.append(f"{names.get(m, m)}, {loc}: {_note_words(v)}.")
    chosen = {m: [r for r in rows or () if r.get("location") in states]
              for m, rows in flags.items()}
    text = MS.choices_line({**chosen, "_notes": noted})
    if moved:
        bit = f"{len(moved)} anchored earlier"
        text = f"{text}, {bit}" if text else bit
    if not_applied:
        bit = f"{len(not_applied)} not applied (the data changed)"
        text = f"{text}, {bit}" if text else bit
    text = text or "as reported"
    tip = _tip("data-issues", "the data issues",
               "Each state's choice in Data issues on the Forecast tab, "
               "recorded with the run; it does not mark it modified. "
               + " ".join(dict.fromkeys(lines)))
    return ("Data issues", _html.escape(text) + tip)


def _results_note(d: dict) -> str:
    extra = d.get("extra") if isinstance(d.get("extra"), dict) else {}
    if extra.get("dataset"):
        from app.core.custom_run import BASELINE
        return (f"relWIS vs the {BASELINE}, pooled over the groups (national "
                f"group excluded); below 1.000 beats it.")
    return HUB_RESULTS_NOTE


def _spec_dict(spec) -> dict:
    """spec_settings' three shapes (RunSpec, ledger dict, JSON text) as one
    dict; unreadable or another type is {}."""
    if isinstance(spec, RunSpec):
        return asdict(spec)
    if isinstance(spec, str):
        try:
            d = json.loads(spec or "{}")
        except (ValueError, TypeError):
            return {}
        return d if isinstance(d, dict) else {}
    return spec if isinstance(spec, dict) else {}


def results_tip(spec, outcome=None) -> str:
    """The "?" tip holding the relWIS convention, for a page that heads the
    results table itself (the run page's Results card); '' when `outcome`
    is given and holds no relWIS (nothing scored yet: no convention to
    explain). It ends with the link to relWIS in the glossary: the
    console's pages are its only readers."""
    if outcome is not None and not has_relwis(outcome):
        return ""
    return _tip("res-note", "the results", _results_note(_spec_dict(spec)),
                gloss="relwis")


def has_relwis(outcome) -> bool:
    """Whether a run's outcome (dict or JSON) holds a relWIS the results
    table shows: a hub member's, or a dataset member's custom score."""
    o = _outcome_dict(outcome)
    for _name, key, _cells in _RESULT_ROWS:
        try:
            float(o.get(key))
            return True
        except (TypeError, ValueError):
            pass
    scores = o.get("custom_scores") if isinstance(o.get("custom_scores"), dict) else {}
    return any(isinstance(s, dict) and s.get("relwis") is not None
               for s in scores.values())


# the UI kit's check and warning icons (templates/_tips.html ICONS): the
# SVG draws from its own attributes, so it reads without the kit's sheet
_VERDICT_ICON = {
    True: ("check", "ok", "beats the baseline",
           '<circle cx="8" cy="8" r="6.25"/><path d="m5.1 8.3 2 2 3.8-4.2"/>'),
    False: ("warning", "error", "does not beat the baseline",
            ('<path d="M8 1.9 14.6 13.5H1.4Z"/><path d="M8 6.1v3.4"/>'
             '<circle cx="8" cy="11.5" r=".95" fill="currentColor" stroke="none"/>')),
}


def _verdict(fv: float, cls: str = "fc-verdict") -> str:
    """The relWIS cell's verdict beside its number: the kit's check (below
    1, beats the baseline) or warning icon, named for assistive tech, so
    the color is never the only signal (the "?" beside Results names the
    convention). `cls` is the page's spacing class (Storage passes its
    own)."""
    _name, state, label, paths = _VERDICT_ICON[fv < 1]
    return (f'<svg class="uk-icon {cls} uk-c-{state}" viewBox="0 0 16 16" '
            'width="1em" height="1em" fill="none" stroke="currentColor" '
            'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" '
            f'role="img" aria-label="{label}" focusable="false">{paths}</svg>')


def _pf_fits(o: dict) -> str:
    """The "Oracle SIHRS fits" cell (the mechanistic member's filter fits;
    the pf_* keys keep their names): fits done, failures marked bad."""
    nf = len(o.get("pf_failures") or {})
    fits = f"{int(o['pf_cells'])} fit{'s' if int(o['pf_cells']) != 1 else ''}"
    if nf:
        fits += f', <span class="bad">{nf} failure{"s" if nf != 1 else ""}</span>'
    return fits


def _results_table(body: str, d: dict, heading: bool,
                   scored: bool = True) -> str:
    """The results table; its heading's "?" names the relWIS convention
    only when a relWIS is shown (`scored`)."""
    cap = (f'<caption class="reshead"><strong>Results</strong>'
           f'{results_tip(d) if scored else ""}</caption>' if heading else "")
    return f'<table class="results">{cap}{body}</table>'


def results_html(outcome, spec, heading: bool = True,
                 deleted: bool = False, run_id: str = "") -> str:
    """One run's results as a small table: run type, each member's relWIS
    with its cells, Oracle SIHRS fits and failures, submissions, report. Markup from
    fixed phrases and numbers only; unreadable input yields "". The table
    carries its own "Results" heading with the relWIS convention in a "?"
    tip; heading=False leaves both to the page (results_tip). deleted: Storage
    deleted the run's files, so its files and report read "deleted".
    `run_id` dates the run for pf_member_name."""
    if isinstance(outcome, str):
        try:
            o = json.loads(outcome or "{}")
        except (ValueError, TypeError):
            o = {}
    else:
        o = outcome if isinstance(outcome, dict) else {}
    d = _spec_dict(spec)
    if not o and not d:
        return ""
    extra = d.get("extra") if isinstance(d.get("extra"), dict) else {}
    if extra.get("dataset"):
        return dataset_results_html(o, d, heading)
    mode = str(extra.get("mode") or "realtime")
    rows = [("Run type", MODE_LABELS.get(mode, mode))]
    # the mechanistic member by what this run ran, as Storage names it, in
    # every row of the table
    pf_name = pf_member_name(o, run_id)
    names = {**HUB_MEMBER_NAMES, "pf": pf_name}
    for name, key, cells_key in _RESULT_ROWS:
        if key == "pf_relwis":
            name = pf_name
        v = o.get(key)
        if v is None:
            continue
        try:
            fv = float(v)
        except (TypeError, ValueError):
            continue
        n = o.get(cells_key)
        cov = (f' <span class="hint">({int(n)} cell{"s" if int(n) != 1 else ""})</span>'
               if n else "")
        note = score_note(o, key.partition("_")[0])
        cov += f' <span class="hint">{note}</span>' if note else ""
        rows.append((name, f'<span class="relwis {"ok" if fv < 1 else "bad"}">'
                           f"{fv:.3f}</span>{_verdict(fv)}{cov}"))
    if o.get("scores_none"):
        import html as _html_sc
        rows.append(("Scores", "none: "
                     + _html_sc.escape(str(o["scores_none"]))))
    if "pf_cells" in o:
        rows.append((f"{pf_name} fits", _pf_fits(o)))
    elif o.get("pf_skipped"):
        rows.append((f"{pf_name} fits", "none (analogue-only run)" if "analogue" in str(o["pf_skipped"]) else "none (no engine)"))
    elif o.get("pf_engine_broken"):
        # installed but broken (a different remedy from "no engine"); the
        # message (it carries a path) is the "?" tip's, escaped there
        rows.append((f"{pf_name} fits", '<span class="bad">none (engine install '
                                'incomplete)</span>'
                                + _tip("pf-broken", "the incomplete engine "
                                       "install", str(o["pf_engine_broken"]))))
    if o.get("pf2s_skipped"):
        # a research run's two-strain member, skipped beside pf_skipped's
        # row with its reason (pipeline: the public engine has no
        # two-strain counterpart)
        import html as _html_2s
        rows.append(("Two-strain fits", "none: "
                     + _html_2s.escape(str(o["pf2s_skipped"]))))
    # the states chosen in Data issues: that row says what came of them
    from app.core import missing as _ms
    covered = set(_ms.choices_of(extra))
    arow = anchor_notes_row(o, names, skip=covered)
    if arow:
        rows.append(arow)
    srow = rescale_row(o)
    if srow:
        rows.append(srow)
    crow = cap_row(o, names, str(d.get("engine") or ""))
    if crow:
        rows.append(crow)
    nrow = zero_anchor_row(o, names, skip=covered)
    if nrow:
        rows.append(nrow)
    frow = no_donors_row(o, names)
    if frow:
        rows.append(frow)
    drow = data_issues_row(o, extra, names)
    if drow:
        rows.append(drow)
    from app.core import missing as _missing
    if _missing.rules_of(extra) and "data_flags" in o:
        # only a run with a missing-data rule on
        import html as _html_fl
        rows.append(("Missing-data rules", _html_fl.escape(
            _missing.line(_missing.unreported_flags(o["data_flags"]))
            or "on; no week flagged")))
    if o.get("submission_withheld"):
        rows.append(("Submission", '<span class="bad">withheld</span>'
                     + _tip("sub-withheld", "why the submission was withheld",
                            str(o["submission_withheld"]))))
    if o.get("submission_errors"):
        n = len(o["submission_errors"])
        rows.append(("Submission errors", f'<span class="bad">{n}</span>'
                     + _tip("sub-errors", "the submission errors",
                            "Each refused file and why: Submission files, "
                            "on the run page.")))
    if o.get("submissions"):
        n = len(o["submissions"])
        rows.append(("Submission files", "deleted" if deleted
                     else f"{n} file{'s' if n != 1 else ''}"))
    if o.get("exports"):
        n = len(o["exports"])
        rows.append(("Export files", "deleted" if deleted
                     else f"{n} file{'s' if n != 1 else ''}"))
    if o.get("export_errors"):
        rows.append(("Export errors", f'<span class="bad">'
                     f'{len(o["export_errors"])}</span>'))
    rows.append(("Weekly report", ("deleted" if deleted else "written")
                 if o.get("report") else "none"))
    body = "".join(f"<tr><th scope=\"row\">{k}</th><td>{v}</td></tr>" for k, v in rows)
    return _results_table(body, d, heading, has_relwis(o))


#: what the rescale row's "?" says before the locations it flags
RESCALE_TIP = ("The Liu-West filter's forecasting sample is multiplied, "
               "location by location, by the newest report it fitted over "
               "its own median for that week, so the forecast starts from "
               "the report. A factor under 0.8 or over 1.25 says the two "
               "disagree: the report may be a partial one. This row flags "
               "them and changes no number.")


#: what a results row says of a record it cannot read (damaged by hand)
UNREADABLE = "its record cannot be read"


def _readable(head: str):
    """A results row from a record as the run left it: one damaged by hand
    keeps its row and says so, and the page still opens."""
    def wrap(row):
        @wraps(row)
        def read(*a):
            try:
                return row(*a)
            except (AttributeError, IndexError, KeyError, TypeError,
                    ValueError):
                return (head, UNREADABLE)
        return read
    return wrap


@_readable("Rescaled to the newest report")
def rescale_row(outcome: dict) -> tuple | None:
    """The results row for the rescale to the newest report
    (app/core/rescale.py): how many locations' factors are outside the
    band, the farthest named, each one's report and median in the "?" tip.
    None for a run without the record."""
    import html as _html
    from app.core import rescale
    for by in rescale.of(outcome).values():
        text = rescale.line(by)
        if text:
            says = " ".join(f"{loc}: {rescale.words(e)}."
                            for loc, e in rescale.outside(by))
            return ("Rescaled to the newest report", _html.escape(text)
                    + _tip("rescale", "the rescale to the newest report",
                           f"{RESCALE_TIP} {says}".strip()))
    return None


@_readable("Upper-tail cap")
def cap_row(outcome: dict, names: dict, engine: str) -> tuple | None:
    """The results row for the upper-tail cap: per model that ran, how many
    locations it pulled in and how hard (tailcap.cap_line, from the run's
    record per location); None for a run without that record."""
    import html as _html
    from flubnf.tailcap import cap_line
    cap = outcome.get("tail_cap")
    by = cap.get("by_location") if isinstance(cap, dict) else None
    out = []
    for m, name in names.items():
        line = cap_line((by or {}).get(m), str(cap.get("mode") or "")) \
            if by and engine in ("all", m) else ""
        if line:
            out.append(f"{_html.escape(name)}: {_html.escape(line)}")
    return ("Upper-tail cap", "<br>".join(out)) if out else None


def dataset_results_html(o: dict, d: dict, heading: bool = True) -> str:
    """results_html for a run on a custom dataset: each member's relWIS
    against the in-house persistence baseline (named), the national group
    beside the pooled figure, abstentions and the export files. Fixed
    phrases and numbers only, group names escaped."""
    import html as _html
    from app.core.custom_run import MEMBER_LABELS, earlier_baseline
    extra = d.get("extra") if isinstance(d.get("extra"), dict) else {}
    rows = []
    scores = o.get("custom_scores") or {}
    scored = False
    for m in ("pf", "analogue"):
        sc = scores.get(m)
        if not sc or sc.get("relwis") is None:
            continue
        fv = float(sc["relwis"])
        n = int(sc.get("cells") or 0)
        cell = (f'<span class="relwis {"ok" if fv < 1 else "bad"}">{fv:.3f}'
                f'</span>{_verdict(fv)} <span class="hint">'
                f'({n} cell{"s" if n != 1 else ""})</span>')
        nat = sc.get("national") or {}
        if nat.get("relwis") is not None:
            cell += (f' <span class="hint">· national group '
                     f'{float(nat["relwis"]):.3f}, beside</span>')
        rows.append((MEMBER_LABELS[m], cell))
        scored = True
    was = earlier_baseline(o, d.get("weeks_to_drop")) if scored else ""
    if was:
        rows.append(("Baseline", was[0].upper() + was[1:] + "."))
    if "pf_cells" in o:
        rows.append(("PF fits", _pf_fits(o)))
    elif o.get("pf_skipped"):
        rows.append(("PF fits", "none (" + _html.escape(str(o["pf_skipped"]))
                     + ")"))
    elif o.get("pf_error"):
        # prepare or execute raised (custom_run contained it), so no fit
        # was counted or used: the run page's partial-run detail names the
        # step, reason and groups
        rows.append(("PF fits",
                     '<span class="bad">none: the filter failed</span>'))
    for m, names in sorted((o.get("abstained") or {}).items()):
        rows.append((f"{MEMBER_LABELS.get(m, m)} abstained",
                     _html.escape(", ".join(names[:8]))
                     + (" …" if len(names) > 8 else "")))
    arow = anchor_notes_row(o, MEMBER_LABELS)
    if arow:
        rows.append(arow)
    srow = rescale_row(o)
    if srow:
        rows.append(srow)
    nrow = zero_anchor_row(o, MEMBER_LABELS)
    if nrow:
        rows.append(nrow)
    frow = no_donors_row(o, MEMBER_LABELS)
    if frow:
        rows.append(frow)
    from app.core import missing as _missing
    if _missing.rules_of(extra) and "data_flags" in o:
        # only a run with a missing-data rule on
        rows.append(("Missing-data rules", _html.escape(
            _missing.line(_missing.unreported_flags(o["data_flags"]))
            or "on; no week flagged")))
    ex = o.get("exports") or {}
    rows.append(("Export files", f"{len(ex)} file{'s' if len(ex) != 1 else ''}"
                 if ex else "none"))
    # a group whose own rows failed the file's checks (custom_run
    # .write_export): the file holds the rest
    for m, out in sorted((o.get("export_dropped") or {}).items()):
        rows.append((f"Left out of the {MEMBER_LABELS.get(m, m)} file",
                     _html.escape("; ".join(f"{n} ({why})" for n, why in
                                            sorted(out.items())[:8]))
                     + (f" and {len(out) - 8} more" if len(out) > 8 else "")))
    if o.get("export_errors"):
        rows.append(("Export errors", f'<span class="bad">'
                     f'{len(o["export_errors"])}</span>'))
    body = "".join(f"<tr><th scope=\"row\">{k}</th><td>{v}</td></tr>"
                   for k, v in rows)
    return _results_table(body, d, heading, has_relwis(o))


def settings_html(pairs, title: str = "Run settings",
                  cls: str = "hint runsettings", el_id: str = "") -> str:
    """The one rendering of a settings block (every surface uses it): a
    two-column dl.kv grid inside the runsettings wrapper. Everything is
    escaped (values include user-supplied location names).
    """
    import html as _html
    items = [(k, v) for k, v in (pairs or []) if v not in ("", None)]
    if not items:
        return ""
    body = "".join(f"<dt>{_html.escape(str(k))}</dt>"
                   f"<dd>{_html.escape(str(v))}</dd>" for k, v in items)
    ident = f' id="{_html.escape(el_id)}"' if el_id else ""
    base = _html.escape(cls)
    wrap = f"{base} runsettings" if "runsettings" not in cls else base
    # no title: the card's own heading names the block
    head = f'<strong>{_html.escape(title)}</strong>' if title else ""
    return (f'<div class="{wrap}"{ident}>{head}'
            f'<dl class="kv">{body}</dl></div>')


# --- run ids, seeds, the season start ------------------------------------------

#: a run id as open_run mints it: the local start second, a dash, six hex
RUN_ID_RE = re.compile(r"\d{8}T\d{6}-[0-9a-f]{6}")


def is_run_id(run_id) -> bool:
    """Whether `run_id` has a run id's shape (RUN_ID_RE), so it can name a
    workroot without leaving app/state/workroots."""
    return isinstance(run_id, str) and bool(RUN_ID_RE.fullmatch(run_id))


def run_id_time(run_id: str) -> str:
    """The local time a workroot id carries ('20260821T163029-5dbec2' ->
    '2026-08-21 16:30', minted in open_run); '' when it has none."""
    m = re.match(r"(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})\d{2}", run_id or "")
    if not m:
        return ""
    y, mo, d, h, mi = m.groups()
    return f"{y}-{mo}-{d} {h}:{mi}"


def run_display(run_id: str, spec=None, created_utc=None) -> dict:
    """How one run reads to a person, from its ledger row and id:

      what      'Forecast for <date>' / 'Retrospective fit <date>' /
                'Unrecorded run';
      when      the ledger's created_utc, else the id's timestamp;
      scope     locations_phrase, '' when unrecorded;
      recorded  whether a ledger row stood behind the label.

    Accepts spec_settings' three shapes; never raises (orphaned workroots
    must still render)."""
    if isinstance(spec, RunSpec):
        d = asdict(spec)
    elif isinstance(spec, str):
        try:
            d = json.loads(spec or "")
        except (ValueError, TypeError):
            d = None
    elif isinstance(spec, dict):
        d = spec
    else:
        d = None
    when = ""
    if created_utc:
        try:
            when = time.strftime("%Y-%m-%d %H:%M",
                                 time.localtime(float(created_utc)))
        except (TypeError, ValueError, OSError):
            when = ""
    when = when or run_id_time(run_id)
    if not isinstance(d, dict) or not d:
        return {"what": "Unrecorded run", "when": when, "scope": "",
                "recorded": False}
    kind = ("Retrospective fit" if str(d.get("engine")) == "retro"
            else "Forecast for")
    date = str(d.get("forecast_date") or "").strip()
    # a run on a custom dataset forecasts groups, never states
    extra = d.get("extra") if isinstance(d.get("extra"), dict) else {}
    phrase = groups_phrase if extra.get("dataset") else locations_phrase
    return {"what": f"{kind} {date}" if date else kind.split()[0],
            "when": when,
            "scope": phrase(d.get("locations")),
            "recorded": True}


def derive_seed(location: str, forecast_date: str, replicate: int) -> int:
    """Deterministic per-(location, date, replicate) seed.

    Unseeded draws moved relWIS 0.894 vs 0.946 on the same script; identical
    specs must reproduce bit-for-bit.
    """
    h = hashlib.sha256(f"{location}|{forecast_date}|{replicate}".encode()).digest()
    return int.from_bytes(h[:4], "little") % (2**31 - 1)


def default_season_start(forecast_date: str) -> str:
    """August 1 of the season a forecast date belongs to: the archive's
    season boundary and the basis of every sealed number. Empty in,
    empty out."""
    if not forecast_date:
        return ""
    y, m = int(forecast_date[:4]), int(forecast_date[5:7])
    return f"{y if m >= 8 else y - 1}-08-01"


# --- RunSpec -------------------------------------------------------------------

@dataclass
class RunSpec:
    """Everything that defines one model run. The ledger stores this verbatim."""
    # (einn is retired: it emits no quantiles; see research/2026-08-21-nn-landscape.md)
    engine: str                      # 'pf' | 'analogue' | 'amcmc'
    forecast_date: str               # YYYY-MM-DD, a Saturday
    locations: list = field(default_factory=list)
    season_start: str = ""
    weeks_to_drop: int = 0           # trim newest N weeks before fitting
    weeks_to_nowcast: int = 0        # framework now, method later (no-op nowcaster)
    #: Treat the vintage's same-day week (archived hours into its reporting
    #: window: ~92% complete nationally, ~1% for some states) as unreported;
    #: the engines drop that row per state, labels stay as-of-relative.
    #: DEFAULT OFF: enabling it degraded 2023-24 pooled relWIS 0.813 -> 1.055
    #: (the row carries the turn signal). Recorded per run; a ~1%-reported
    #: anchor gets a loud warning instead.
    drop_same_day: bool = False
    replicates: int = 3
    particles: int = 10_000          # sit-down verdict 2026-08-17
    #: Liu-West kernel scale: 0.15 per the regularizer sweep (the seal ran 0.30
    #: on the sealed fork's raw-space kernel; reproducing it needs 0.30 explicitly)
    jitter: float = 0.15
    extra: dict = field(default_factory=dict)

    def __post_init__(self):
        # a blank season_start derives from the date (Aug-Jul); a typed one
        # is kept verbatim so the ledger records what actually ran
        if not self.season_start and self.forecast_date:
            self.season_start = default_season_start(self.forecast_date)

    def to_json(self) -> str:
        return json.dumps(asdict(self), sort_keys=True)


# --- the ledger and workroot leasing --------------------------------------------

def _git_sha(repo: Path) -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=repo,
                              capture_output=True, text=True, timeout=10
                              ).stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def same_commit(a, b) -> bool:
    """Whether two short commit ids name one commit: git lengthens its
    short ids as a clone grows, so one may be the start of the other. An
    id that is missing or "unknown" says nothing, and counts as the same."""
    a, b = str(a or ""), str(b or "")               # "" starts every id
    return "unknown" in (a, b) or a.startswith(b) or b.startswith(a)


#: the edited files a build record names; it counts them all
EDITS_NAMED = 10


def app_build(running: str = "", repo: Optional[Path] = None) -> dict:
    """The app's build as a run records it when it opens (engine_versions'
    app_build): `running`, the commit this process was started on, "disk",
    the commit now checked out (part of the code is read from there while
    the process runs), "edited", how many tracked files differ from it, and
    "files", the first of them by name. "edited" is None when git could not
    say. The status is read without git's index lock, so it never stands
    in the way of a git command in the clone."""
    repo = Path(repo or Path(__file__).resolve().parents[2])
    disk = _git_sha(repo)
    rec = {"running": str(running or "") or disk, "disk": disk,
           "edited": None}
    try:
        r = subprocess.run(
            ["git", "--no-optional-locks", "status", "--porcelain", "-z",
             "--untracked-files=no"],
            cwd=repo, capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=10)
    except Exception:
        return rec
    if r.returncode == 0:
        files, said = [], iter(r.stdout.split("\0"))
        for entry in said:                      # "XY name", unquoted (-z)
            if entry[3:]:
                files.append(entry[3:])
                if set(entry[:2]) & {"R", "C"}:
                    next(said, None)            # the name it had
        rec["edited"] = len(files)
        if files:
            rec["files"] = files[:EDITS_NAMED]
    return rec


def app_build_words(build: str, rec=None) -> str:
    """The build a run's pages name: the commit its row holds, and what its
    record (app_build) says beside it: local edits, a process started on
    another commit, a commit that moved while the run was going. The commit
    alone for a row without the record."""
    out = str(build)
    if not isinstance(rec, dict):
        return out
    try:
        n = int(rec.get("edited") or 0)
    except (TypeError, ValueError):
        n = 0
    if n:
        files = [str(f) for f in rec.get("files") or []
                 if isinstance(f, str)][:3]
        more = n - len(files)
        named = ", ".join(files) + (f" and {more} more"
                                    if files and more > 0 else "")
        out += (f" with local edits to {named}" if files else
                f" with {n} local edit{'' if n == 1 else 's'}")
    if not same_commit(rec.get("running"), build):
        out += f"; the app was started on {rec['running']}"
    if not same_commit(rec.get("ended"), build):
        out += f"; the code moved to {rec['ended']} while the run was going"
    return out


def _pybnf_sha() -> str:
    """The engine build a ledger row names (pybnf_sha): on the public
    engine, the default, the commit of its installed build (pip's record
    of the wheel, lwf.public_build); on the private engine, the fork
    checkout's git SHA."""
    from flubnf import settings
    if settings.engine_public():
        try:
            from app.core.engines import lwf
            return lwf.public_build().get("commit") or "unknown"
        except Exception:
            return "unknown"
    return _git_sha(settings.PYBNF)


#: a run's close record, beside its results.json: a copy of the run's
#: ledger row (Ledger.row's shape), written whenever the row closes or its
#: outcome changes, and by Clear ledger before it removes the row. Output,
#: the run page and Storage read it once the row is gone (run_row), so a
#: cleared ledger changes neither which file Output shows nor what a run's
#: page says of it (lane 11 F2).
CLOSE_RECORD = "close.json"

_ROW_KEYS = ("run_id", "created_utc", "spec", "status", "outcome",
             "finished_utc", "elapsed_s", "flubnf_sha", "engine_versions")


def write_close_record(row: dict, workroot) -> bool:
    """Write a ledger row (Ledger.row's shape) as the close record of its
    run's workroot, replacing any, whole (a reader sees the old record or
    the new one). Only into the run's own folder, the one named for it;
    False, and nothing written, for a folder that is not there or not the
    run's, or a write that failed. Never raises: a run's close never
    fails for its record."""
    try:
        w = Path(workroot)
        rid = str((row or {}).get("run_id") or "")
        if not rid or w.name != rid or not w.is_absolute() or not w.is_dir():
            return False
        # a name of this writer's own: two writers at once never move each
        # other's half-written file
        import threading
        tmp = w / f"{CLOSE_RECORD}.{os.getpid()}.{threading.get_ident()}.tmp"
        try:
            tmp.write_text(json.dumps({k: row.get(k) for k in _ROW_KEYS}),
                           encoding="utf-8")
            os.replace(tmp, w / CLOSE_RECORD)
        finally:
            tmp.unlink(missing_ok=True)
        return True
    except Exception:
        return False


def read_close_record(workroot) -> Optional[dict]:
    """A workroot's close record as a ledger row (Ledger.row's shape), with
    "from_close_record": True; None when it has none, the record cannot be
    read, or it names another run than the folder's."""
    try:
        w = Path(workroot)
        d = json.loads((w / CLOSE_RECORD).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(d, dict) or str(d.get("run_id") or "") != w.name:
        return None
    return {**{k: d.get(k) for k in _ROW_KEYS}, "from_close_record": True}


def run_row(run_id, ledger=None) -> Optional[dict]:
    """A run's ledger row; once Clear ledger removed it, the close record in
    its workroot (read_close_record); None for neither. `ledger` is an
    open Ledger to read, else the state's."""
    rid = str(run_id or "")
    if not rid:
        return None
    row = (ledger if ledger is not None else Ledger()).row(rid)
    if row is not None or not is_run_id(rid):
        return row
    return read_close_record(APP_STATE / "workroots" / rid)


class Ledger:
    """Append-only sqlite record: spec, seeds, engine versions, git SHAs,
    workroot, outcome. Reproducing any submission = re-executing its row."""

    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path) if path else APP_STATE / "ledger.sqlite"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(self.path)
        self._db.execute("""CREATE TABLE IF NOT EXISTS runs (
            run_id TEXT PRIMARY KEY, created_utc REAL, spec_json TEXT,
            flubnf_sha TEXT, pybnf_sha TEXT, engine_versions TEXT,
            workroot TEXT, status TEXT, outcome_json TEXT)""")
        # wall-time columns, added by migration (old rows report none)
        have = {r[1] for r in self._db.execute("PRAGMA table_info(runs)")}
        for col in ("finished_utc", "elapsed_s"):
            if col not in have:
                # concurrent Ledgers race the migration; duplicate column = applied
                try:
                    self._db.execute(f"ALTER TABLE runs ADD COLUMN {col} REAL")
                except sqlite3.OperationalError as e:
                    if "duplicate column" not in str(e).lower():
                        raise
        self._db.commit()

    #: run ids open_run draws before it gives up: two runs opened in the
    #: same second can draw the same six hex digits, and the second id is
    #: then taken
    RUN_ID_TRIES = 5

    def open_run(self, spec: RunSpec, workroot: Path,
                 engine_versions: dict) -> str:
        """A new run's row, its spec first completed (knobs.complete_record):
        the record holds every setting's value, so what it means does not
        follow a default that moves later."""
        from app.core import knobs as K
        K.complete_record(spec)
        root = Path(__file__).resolve().parents[2]
        for attempt in range(self.RUN_ID_TRIES):
            run_id = (time.strftime("%Y%m%dT%H%M%S") + "-"
                      + uuid.uuid4().hex[:6])
            try:
                # named columns, never positional: the table grows by
                # migration
                self._db.execute(
                    "INSERT INTO runs (run_id, created_utc, spec_json, "
                    "flubnf_sha, pybnf_sha, engine_versions, workroot, "
                    "status, outcome_json) VALUES (?,?,?,?,?,?,?,?,?)",
                    (run_id, time.time(), spec.to_json(), _git_sha(root),
                     _pybnf_sha(), json.dumps(engine_versions),
                     str(workroot), "running", "{}"))
                break
            except sqlite3.IntegrityError:
                # run_id is the table's only key: the id is taken, so draw
                # a fresh suffix (same id format)
                if attempt == self.RUN_ID_TRIES - 1:
                    raise
        self._db.commit()
        return run_id

    def set_workroot(self, run_id: str, workroot: Path) -> None:
        """Replace the open-time placeholder with the leased workroot."""
        self._db.execute("UPDATE runs SET workroot=? WHERE run_id=?",
                         (str(workroot), run_id))
        self._db.commit()

    def note_build(self, run_id: str) -> None:
        """Record on a run's row the commit now checked out when it is not
        the one the run opened on: the code changed under the run
        (app_build's "ended"). Nothing on a row without the record. Never
        raises: a run never fails for its record."""
        try:
            r = self._db.execute("SELECT flubnf_sha, engine_versions FROM runs "
                                 "WHERE run_id=?", (run_id,)).fetchone()
            ev = json.loads(r[1] or "{}")
            rec = ev.get("app_build")
            if not isinstance(rec, dict):
                return
            now = _git_sha(Path(__file__).resolve().parents[2])
            if same_commit(now, rec.get("ended") or r[0]):
                return
            rec["ended"] = now
            self._db.execute("UPDATE runs SET engine_versions=? WHERE run_id=?",
                             (json.dumps(ev), run_id))
            self._db.commit()
        except Exception:
            pass

    def close_run(self, run_id: str, status: str, outcome: dict) -> None:
        """Record the outcome and wall time (elapsed_s derived in SQL from
        the row's own created_utc), and the build when it moved while the
        run was going (note_build)."""
        self.note_build(run_id)
        now = time.time()
        self._db.execute(
            "UPDATE runs SET status=?, outcome_json=?, finished_utc=?, "
            "elapsed_s=MAX(0, ? - created_utc) WHERE run_id=?",
            (status, json.dumps(outcome), now, now, run_id))
        self._db.commit()
        self.keep_record(run_id)

    def update_outcome(self, run_id: str, changes: dict) -> None:
        """Set some keys of a closed run's outcome, the rest kept (the
        archive's answer, recorded after the row closed: the pipeline's
        step 7). One transaction: a reader sees the outcome before or
        after, never half of it. Once Clear ledger removed the row, the
        run's close record takes the change instead."""
        with self._db:
            r = self._db.execute(
                "SELECT outcome_json FROM runs WHERE run_id=?",
                (str(run_id),)).fetchone()
            if r is None:
                self._update_record(run_id, changes)
                return
            try:
                o = json.loads(r[0] or "{}")
            except (ValueError, TypeError):
                o = {}
            o = o if isinstance(o, dict) else {}
            o.update(changes or {})
            self._db.execute("UPDATE runs SET outcome_json=? WHERE run_id=?",
                             (json.dumps(o), str(run_id)))
        self.keep_record(run_id)

    def folder_of(self, run_id) -> Optional[Path]:
        """The run's folder in this ledger's own state (its workroots
        folder, beside ledger.sqlite), never the row's workroot column: a
        row can name 'pending', or a folder of another copy of the state
        (a state copied, moved or restored keeps the paths it was made
        with). None for an id that is not a run id's shape."""
        rid = str(run_id or "")
        if not is_run_id(rid):
            return None
        return Path(self.path).resolve().parent / "workroots" / rid

    def keep_record(self, run_id) -> bool:
        """Copy a run's row as it now stands to the close record in the
        run's folder in this state (folder_of; write_close_record);
        False when there is no such folder or nothing was written."""
        w = self.folder_of(run_id)
        try:
            row = self.row(run_id)
        except sqlite3.Error:
            return False
        return bool(w and row) and write_close_record(row, w)

    def _update_record(self, run_id, changes: dict) -> bool:
        """Set some keys of the outcome a cleared run's close record holds
        (update_outcome once the row is gone); False when it has none."""
        w = self.folder_of(run_id)
        rec = read_close_record(w) if w else None
        if rec is None:
            return False
        try:
            o = json.loads(rec.get("outcome") or "{}")
        except (ValueError, TypeError):
            o = {}
        o = o if isinstance(o, dict) else {}
        o.update(changes or {})
        return write_close_record({**rec, "outcome": json.dumps(o)}, w)

    #: newest first: created_utc (sub-second), then insertion order, so two
    #: runs opened in the same instant still list in the order they opened
    NEWEST_FIRST = "created_utc DESC, rowid DESC"

    #: how a dataset run's spec_json marks it (RunSpec.extra["dataset"])
    DATASET_MARK = '"dataset": {'

    def rows(self, limit: int = 50, hub_only: bool = False) -> list:
        """The newest `limit` rows; hub_only leaves out runs on a custom
        dataset IN the query, so any number of dataset runs cannot push
        the newest hub run out of the window."""
        # sha and engine versions: the run page names what produced the run
        where = ("WHERE instr(COALESCE(spec_json, ''), ?) = 0 "
                 if hub_only else "")
        args = ((self.DATASET_MARK,) if hub_only else ()) + (limit,)
        cur = self._db.execute(
            "SELECT run_id, created_utc, spec_json, status, outcome_json, "
            "finished_utc, elapsed_s, flubnf_sha, engine_versions "
            f"FROM runs {where}ORDER BY {self.NEWEST_FIRST} LIMIT ?", args)
        return [dict(zip(("run_id", "created_utc", "spec", "status", "outcome",
                          "finished_utc", "elapsed_s", "flubnf_sha",
                          "engine_versions"), r))
                for r in cur.fetchall()]

    def rows_mentioning(self, text: str, limit: int = 50) -> list:
        """The newest `limit` rows whose spec contains `text` (a dataset id),
        filtered IN the query, so any number of other runs cannot push them
        out of the window; the caller confirms the exact field."""
        cur = self._db.execute(
            "SELECT run_id, created_utc, spec_json, status, outcome_json, "
            "finished_utc, elapsed_s, flubnf_sha, engine_versions "
            "FROM runs WHERE instr(COALESCE(spec_json, ''), ?) > 0 "
            f"ORDER BY {self.NEWEST_FIRST} LIMIT ?", (str(text), limit))
        return [dict(zip(("run_id", "created_utc", "spec", "status", "outcome",
                          "finished_utc", "elapsed_s", "flubnf_sha",
                          "engine_versions"), r))
                for r in cur.fetchall()]

    def row(self, run_id: str) -> Optional[dict]:
        """One run's row, rows()'s shape, however old; None when unknown."""
        cur = self._db.execute(
            "SELECT run_id, created_utc, spec_json, status, outcome_json, "
            "finished_utc, elapsed_s, flubnf_sha, engine_versions "
            "FROM runs WHERE run_id=?", (str(run_id),))
        r = cur.fetchone()
        return (dict(zip(("run_id", "created_utc", "spec", "status", "outcome",
                          "finished_utc", "elapsed_s", "flubnf_sha",
                          "engine_versions"), r)) if r else None)

    def delete_runs(self, run_ids, keep: bool = True) -> int:
        """Permanently remove the named rows; returns the count. Each row is
        first kept as its run's close record (keep_record; `keep` False
        when the caller kept them itself), so the run's folder still says
        how the run ended. Callers must never pass an active run, and must
        tell the user only the ledger entry goes (the workroot stays until
        the storage panel deletes it)."""
        ids = [str(r) for r in (run_ids or []) if r]
        if not ids:
            return 0
        for rid in ids if keep else ():
            self.keep_record(rid)
        marks = ",".join("?" for _ in ids)
        cur = self._db.execute(
            f"DELETE FROM runs WHERE run_id IN ({marks})", ids)
        self._db.commit()
        return cur.rowcount


def run_order(ledger_path: Path, run_ids) -> dict:
    """run_id -> (created_utc, rowid) from the ledger at `ledger_path`, read
    only: the order runs started in, for ids that share a start second
    (an id carries only the second). An id the ledger no longer holds
    (Clear ledger) takes its close record's start, (created_utc, 0), from
    its folder beside the ledger; ids neither knows are left out."""
    ids = [str(r) for r in (run_ids or []) if r]
    p = Path(ledger_path)
    if not ids:
        return {}
    out = {}
    if p.is_file():
        try:
            con = sqlite3.connect(p.resolve().as_uri() + "?mode=ro",
                                  uri=True)
            try:
                marks = ",".join("?" for _ in ids)
                cur = con.execute(
                    "SELECT run_id, COALESCE(created_utc, 0), rowid FROM "
                    f"runs WHERE run_id IN ({marks})", ids)
                out = {r[0]: (float(r[1]), int(r[2]))
                       for r in cur.fetchall()}
            finally:
                con.close()
        except (sqlite3.Error, OSError, ValueError):
            out = {}
    for rid in ids:
        if rid in out or not is_run_id(rid):
            continue
        rec = read_close_record(p.parent / "workroots" / rid)
        try:
            out[rid] = (float((rec or {})["created_utc"]), 0)
        except (KeyError, TypeError, ValueError):
            pass
    return out


def lease_workroot(run_id: str, base: Optional[Path] = None) -> Path:
    """Fresh, exclusive directory for ONE run. Never reused, never shared.

    mkdir(exist_ok=False): a collision is an ERROR, never a silent overlap.
    """
    root = (base or APP_STATE / "workroots") / run_id
    root.mkdir(parents=True, exist_ok=False)
    return root



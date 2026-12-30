"""REGISTRY: the model knobs, every tunable of the two shipped models, typed,
with its shipped value, bounds, the members it affects and whether the
model card states it.

Each default is READ from the constant the engine uses (never restated),
and app/tests/test_knobs.py holds the defaults, the source labels and the
card phrases in step with the code and model-metadata/*.yml. The console
(/run), the retrospective (/retro/run, `flubnf retro --knob`), a custom
dataset's run and replay (app/ui/datasets_ui.py) and the Model settings
panel go through resolve() and write_extra() below; see
"Stage 2" for the record a modified run carries and what reads it.

Members use the submit.MODEL_ABBR keys: "pf" is the Oracle SIHRS (the
particle filter plus the Oracle step), "analogue" the Groundhog. A knob
whose members do not run under the chosen engine, or an Oracle-step knob
when the step is off, is ignored by parse() and never recorded.

Classes: "run" knobs change how much is computed or which rows are fitted;
"method" knobs change what the model is. Any value that differs from the
shipped one marks a run as modified; LOCKED lists what is not settable.
"optional" knobs (OPTIONAL_KEYS) add rows the hub accepts but never
requires, and leave every required row as it was: they are recorded in
the spec like any knob but do not mark a run modified, so its files keep
the hub names. "decision" knobs (DECISION_KEYS) are data decisions the
model cards document as the forecaster's (the Groundhog's zero-anchor
rule): they have no shipped default, are recorded like any knob, and
never mark a run modified either.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from types import SimpleNamespace
from typing import Any, Callable, Mapping, Optional

from flubnf import analogue as AN
from flubnf import tailcap as TC
from flubnf import oracle as OR
from flubnf import oracle_bank as OB
from flubnf import oracle_mix as MX
from flubnf import sihrs_fit as SF
from flubnf import sihrs_priors as SP
from app.core import floor as FL
from app.core import horizons as HZ
from app.core import missing as MS
from app.core import submit as SB
from app.core.engines import analogue as EA
from app.core.engines import pf as PF
from app.core.runs import ORACLE_APPLIED, RunSpec, default_season_start

# Sections, in file order:
#   constants and Knob   MEMBERS, ENGINE_MEMBERS, KnobError, Knob, PRIOR_DEFAULTS
#   engine validators    _check_prior, _check_initialization, _check_aux,
#                        _check_w_aux, _prior_knob
#   the registry         REGISTRY, BY_KEY, OPTIONAL_KEYS, DECISION_KEYS,
#                        Locked, LOCKED
#   parsing              members_for, applies, _coerce, parse, defaults,
#                        non_default, digest, label
#   reading a spec       _aux_preset_of, _read, effective, describe
#   a run's own record   TABLE_KEY, DEFAULTS_BEFORE_TABLES, settings_table,
#                        complete_record, shipped_then, recorded,
#                        moved_defaults
#   Stage 2 (models)     LATER, NOT_IN_RETRO, LEGACY_FIELDS, resolve,
#                        from_record, write_extra, spec_fields, record_of,
#                        modified, summary, write_record, legacy_settings_knobs
#   Stage 3 (panel)      RETRO_ARG_KEYS, PANEL_GROUPS, _hint, _mark, _held,
#                        _differs, mark_changed, panel, retro_week_extra

MEMBERS = ("pf", "analogue")
PF_ONLY = frozenset({"pf"})
GH_ONLY = frozenset({"analogue"})
BOTH = frozenset(MEMBERS)
#: Console engine -> members that run. The retrospective's "pf" runs both
#: members, so a retro caller passes "all" (or the member set itself).
ENGINE_MEMBERS = {"all": BOTH, "pf": PF_ONLY, "analogue": GH_ONLY}

KINDS = ("int", "float", "bool", "choice", "date", "range")
#: when a setting acts: "step" with the Oracle step on, "plain" after the
#: filter's fits with it off
STAGES = ("fit", "step", "plain", "groundhog", "output")
ORACLE_CARD = "NAU_PyBNF-OracleSIHRS.yml"
GROUNDHOG_CARD = "NAU_PyBNF-GroundHogCGR.yml"
#: The console's fit-start rule (app/ui/routes/forecast.py): before the
#: forecast week and within this many days of it.
SEASON_START_WINDOW_DAYS = 400


class KnobError(ValueError):
    """A refused knob value, key or combination."""


def _shipped_aux_weight() -> float:
    return float(sum(p["weight"] for p in EA.AUX_PRESETS[EA.SHIPPED_AUX]))


def _prior_defaults() -> dict:
    """{name: (lo, hi)} parsed from the filter's own prior block."""
    out = {}
    for line in PF.VARS_1S.splitlines():
        name, lo, hi = line.split("=", 1)[1].split()
        out[name] = (float(lo), float(hi))
    return out


PRIOR_DEFAULTS = _prior_defaults()


@dataclass(frozen=True)
class Knob:
    key: str
    label: str
    affects: frozenset          # subset of MEMBERS
    stage: str                  # one of STAGES
    klass: str                  # run | method | optional
    kind: str                   # one of KINDS
    default: Any                # the source constant's value; a callable of
                                # the forecast date for a date-dependent one
    source: str                 # where the default lives, "module:NAME"
    help: str                   # one line, for a UI tooltip
    lo: Optional[float] = None
    hi: Optional[float] = None
    choices: tuple = ()
    unit: str = ""
    #: (card file, {shipped value: phrase the card prints for it})
    card: Optional[tuple] = None
    #: an engine validator: raises ValueError on a value the engine refuses
    check: Optional[Callable[[Any], None]] = field(default=None, repr=False)
    #: more for the "?" tip than the one-line help holds
    note: str = ""

    @property
    def overridable(self) -> bool:
        """May a modified run still write hub-named files, by override.
        Every unlocked knob may (owner's rule): the override and its typed
        reason are recorded with the run; without one the run exports
        under a non-hub name."""
        return True

    def default_for(self, forecast_date: Optional[str] = None):
        if callable(self.default):
            if not forecast_date:
                raise KnobError(f"{self.key}: the default depends on the "
                                f"forecast date; none was given")
            return self.default(forecast_date)
        return self.default

    def range_text(self) -> str:
        if self.kind == "choice":
            return " | ".join(str(c) for c in self.choices)
        if self.kind == "bool":
            return "on | off"
        if self.kind == "date":
            return f"before the forecast date, within {SEASON_START_WINDOW_DAYS} days"
        if self.kind == "range":
            # the engine's rule (pf.priors_for): bounds from 0 up, the low
            # one above 0 on a log scale
            return ("0 < low < high" if _log_prior(self.key)
                    else "0 \u2264 low < high")
        return f"{_fmt(self.lo)} to {_fmt(self.hi)}"


def _log_prior(key: str) -> bool:
    """Whether a prior-range knob's parameter has a log-uniform prior in
    the filter's own block (PF.VARS_1S)."""
    short = key.removeprefix("pf.prior.")
    return any(l.split("=")[0].strip() == "loguniform_var"
               and l.split("=")[-1].split()[0].split("__")[0] == short
               for l in PF.VARS_1S.splitlines() if "=" in l)


# --- engine validators ---------------------------------------------------------

def _check_prior(name: str):
    def check(v):
        PF.priors_for(SimpleNamespace(extra={"prior_ranges": {name: list(v)}}))
    return check


def _check_initialization(v):
    PF.initialization_for(SimpleNamespace(extra={"initialization": v}))


def _check_aux(v):
    if v != "none":
        EA.aux_preset(v)            # unknown name or a bad bank raises


def _check_w_aux(v):
    MX.resolve_w_aux(True, True, w_aux=v)


# --- the registry ----------------------------------------------------------------

def _prior_knob(name: str) -> Knob:
    short = name.split("__", 1)[0]
    return Knob(
        key=f"pf.prior.{short}", label=f"Prior range for {short}",
        affects=PF_ONLY, stage="fit", klass="method", kind="range",
        default=PRIOR_DEFAULTS[name], source="app.core.engines.pf:VARS_1S",
        help=f"Range of the {short} prior; the distribution type stays as shipped.",
        check=_check_prior(name))


REGISTRY: tuple = (
    # -- Oracle SIHRS: the particle filter (a change refits) --
    Knob("pf.particles", "Particles", PF_ONLY, "fit", "run", "int",
         RunSpec.particles, "app.core.runs:RunSpec.particles",
         "Candidate epidemics per jurisdiction; run time grows linearly.",
         lo=1_000, hi=100_000, unit="particles",
         card=(ORACLE_CARD, {10_000: "10,000 candidate epidemics"})),
    Knob("pf.replicates", "Replicates", PF_ONLY, "fit", "run", "int",
         RunSpec.replicates, "app.core.runs:RunSpec.replicates",
         "Seeded filter runs per jurisdiction, pooled; per-state numbers ship with 3 or more.",
         lo=1, hi=10, unit="runs"),
    Knob("pf.jitter", "Kernel jitter", PF_ONLY, "fit", "method", "float",
         RunSpec.jitter, "app.core.runs:RunSpec.jitter",
         "How far each fitted value is nudged between weeks, so the particles stay varied.",
         lo=0.01, hi=1.0,
         note="The Liu-West kernel scale h; the sealed record ran 0.30."),
    *(_prior_knob(n) for n in PRIOR_DEFAULTS),
    Knob("pf.initialization", "Particle initialization", PF_ONLY, "fit",
         "method", "choice", "rand", "app.core.engines.pf:initialization_for",
         "How the first cloud of particles is drawn from the priors.",
         choices=("rand", "lh"), check=_check_initialization),
    Knob("pf.seed_denominator", "Seed denominator", PF_ONLY, "fit", "method",
         "choice", SP.SEED_DENOMINATOR, "flubnf.sihrs_priors:SEED_DENOMINATOR",
         "Sets the reporting rate and first infections from the admissions to date "
         "or the expected total.",
         choices=SP.SEED_DENOMINATORS,
         note=("The expected season total is the median per-person total of "
               "the finished past seasons, never below the admissions so far; "
               "the early-season form uses it until "
               f"{SP.EARLY_FRACTION:.0%} of it is in, then the admissions to "
               "date.")),
    Knob("pf.attack_rate", "Attack rate", PF_ONLY, "fit", "method", "float",
         SF.ATTACK_RATE_DEFAULT, "flubnf.sihrs_fit:ATTACK_RATE_DEFAULT",
         "The share of people infected in a season, which the seed divides by; "
         "it sets the first infections.",
         lo=SP.ATTACK_RATE_RANGE[0], hi=SP.ATTACK_RATE_RANGE[1]),
    Knob("pf.s0", "Starting susceptible share", PF_ONLY, "fit", "method",
         "float", SF.S0_SHIPPED, "flubnf.sihrs_fit:S0_SHIPPED",
         "The share of people susceptible at the season's start; it sets how "
         "fast transmission falls.",
         lo=SP.S0_RANGE[0], hi=SP.S0_RANGE[1]),
    Knob("pf.narrow", "Filter spread narrowing", PF_ONLY, "plain", "method",
         "float", OR.FILTER_K, "flubnf.oracle:FILTER_K",
         "Exponent on each value's log-distance from the median: 1 is the "
         "filter's own spread, 0.7 narrower.",
         lo=0.1, hi=1.0,
         note=("Only a run without the Oracle step reads it, and no form "
               "offers it: on the stored 2024-25 replay every value below 1 "
               "scored the filter alone worse.")),
    Knob("run.season_start", "Season start", PF_ONLY, "fit", "run", "date",
         default_season_start, "app.core.runs:default_season_start",
         "First week the filter fits; August 1 of the forecast's season.",
         card=(ORACLE_CARD, {"08-01": "season start (August 1)"})),
    Knob("run.weeks_to_drop", "Weeks to drop", BOTH, "fit", "run", "int",
         RunSpec.weeks_to_drop, "app.core.runs:RunSpec.weeks_to_drop",
         "Ignore the newest N reported weeks; both members move their anchor.",
         lo=0, hi=4, unit="weeks"),
    Knob("run.drop_same_day", "Drop the same-day week", BOTH, "fit", "run",
         "bool", RunSpec.drop_same_day, "app.core.runs:RunSpec.drop_same_day",
         "Treat the vintage's partly reported same-day week as unreported."),
    Knob("data.trailing_zero", "Newest weeks reading 0", BOTH, "fit", "run",
         "choice", MS.TRAILING_ZERO, "app.core.missing:TRAILING_ZERO",
         "1 or 2 newest weeks of 0 after a positive week: kept, or counted as unreported.",
         choices=MS.CHOICES),
    Knob("data.partial_week", "Collapsed newest week", BOTH, "fit", "run",
         "choice", MS.PARTIAL_WEEK, "app.core.missing:PARTIAL_WEEK",
         "A newest week under a fifth of a prior week of 20 or more: kept, or counted as unreported.",
         choices=MS.CHOICES),
    # -- Oracle SIHRS: the Oracle step (post-fit) --
    Knob("oracle.w", "Oracle blend weight", PF_ONLY, "step", "method", "float",
         OR.W_PRODUCTION, "flubnf.oracle:W_PRODUCTION",
         "Weight on the filter's own growth; lower leans on the donors. 1 is not the plain filter.",
         lo=0.0, hi=1.0,
         card=(ORACLE_CARD, {0.5: "at weight one half"})),
    Knob("oracle.narrow", "Spread narrowing", PF_ONLY, "step", "method", "float",
         OR.K_PRODUCTION, "flubnf.oracle:K_PRODUCTION",
         "Exponent on each value's log-distance from the median: 1 is the member's own spread, 0.7 narrower.",
         lo=0.1, hi=1.0,
         note=("Research, off at 1: the median stays and a value ten times it "
               "becomes 10^k times it, and a run records k with the "
               "quantiles before narrowing.")),
    Knob("oracle.w_aux", "FluSurv-NET donor share", PF_ONLY, "step", "method",
         "float", MX.W_AUX, "flubnf.oracle_mix:W_AUX",
         "Chance a path draws a FluSurv-NET donor when both streams qualify.",
         lo=0.0, hi=1.0, check=_check_w_aux,
         card=(ORACLE_CARD, {0.5: "with probability one half"})),
    Knob("oracle.submitted_seed", "Submitted donor seed", PF_ONLY, "step",
         "method", "choice", OR.SUBMITTED_SEED, "flubnf.oracle:SUBMITTED_SEED",
         "Which of the five logged donor-draw seeds is submitted.",
         choices=tuple(OR.SEEDS),
         card=(ORACLE_CARD, {OR.SEEDS[0]: "the first is submitted"})),
    # RESEARCH, off at 0: the level screen
    # (docs/team/model-level-screen-2026-12/). Each path's donor is drawn
    # with weight by its share of its own season's total against the
    # state's newest count over its expected season total.
    Knob("oracle.stage_sd", "Stage-matched donor draw", PF_ONLY, "step",
         "method", "float", OR.SHIPPED_STAGE_SD, "flubnf.oracle:SHIPPED_STAGE_SD",
         "Width of the weight on donor paths at a similar share of their "
         "season's total; 0 is off.",
         lo=0.0, hi=5.0),
    Knob("oracle.stage_side", "Stage-matched donors reached", PF_ONLY, "step",
         "method", "choice", AN.SHIPPED_STAGE_SIDE,
         "flubnf.analogue:SHIPPED_STAGE_SIDE",
         "Which donors the stage weight reaches: all (both), or those below "
         "the state's stage (below).",
         choices=AN.STAGE_SIDES),
    Knob("oracle.bandwidth", "Oracle donor window", PF_ONLY, "step", "method",
         "int", AN.DEFAULT_BANDWIDTH, "flubnf.analogue:DEFAULT_BANDWIDTH",
         "Donor weeks within this many epiweeks of the forecast week.",
         lo=0, hi=8, unit="epiweeks",
         card=(ORACLE_CARD, {2: "within two epiweeks of the forecast date"})),
    Knob("oracle.count_floor", "Admissions donor floor", PF_ONLY, "step",
         "method", "float", OB.COUNT_FLOOR, "flubnf.oracle_bank:COUNT_FLOOR",
         "An admissions donor path needs at least this many admissions.",
         lo=0.0, hi=100.0, unit="admissions",
         card=(ORACLE_CARD, {10.0: "at least 10 admissions"})),
    Knob("oracle.min_donor_seasons", "Minimum donor seasons", PF_ONLY, "step",
         "method", "int", OB.MIN_DONOR_SEASONS,
         "flubnf.oracle_bank:MIN_DONOR_SEASONS",
         "The admissions stream qualifies with at least this many seasons.",
         lo=1, hi=10, unit="seasons",
         card=(ORACLE_CARD, {2: "two donor seasons"})),
    Knob("oracle.min_paths", "Minimum donor paths", PF_ONLY, "step", "method",
         "int", AN.MIN_DONORS, "flubnf.analogue:MIN_DONORS",
         "A donor stream qualifies with at least this many paths.",
         lo=1, hi=1_000, unit="paths",
         card=(ORACLE_CARD, {30: "30 paths"})),
    # -- Groundhog (instant) --
    Knob("groundhog.aux", "Auxiliary donor bank", GH_ONLY, "groundhog",
         "method", "choice", EA.SHIPPED_AUX,
         "app.core.engines.analogue:SHIPPED_AUX",
         "Auxiliary donor pool spliced in; none is the bare analogue.",
         choices=(*EA.AUX_PRESETS, "none"), check=_check_aux,
         card=(GROUNDHOG_CARD, {"flusurv": "with FluSurv-NET donors"})),
    Knob("groundhog.aux_weight", "Auxiliary pool weight", GH_ONLY, "groundhog",
         "method", "float", _shipped_aux_weight(),
         "app.core.engines.analogue:AUX_PRESETS[SHIPPED_AUX]",
         "Total weight on the auxiliary pools; independent of the Oracle's share.",
         lo=0.0, hi=1.0,
         card=(GROUNDHOG_CARD, {0.5: "at fixed equal weight"})),
    Knob(MS.ZERO_ANCHOR_KEY, "Newest week reading 0", GH_ONLY, "groundhog",
         "decision", "choice", MS.ZERO_ANCHOR_DEFAULT,
         "app.core.missing:ZERO_ANCHOR_DEFAULT",
         "What the Groundhog forecasts from when a state's newest week reads 0; "
         "no default, you choose.",
         choices=MS.ZERO_ANCHOR_RULES,
         note=("abstain: no forecast. level: the mean of the last 4 weeks. "
               "extend: the last positive week carried over 1 or 2 zeros. "
               "blend: level and extend averaged. A live run asks per state "
               "in the Forecast tab's Data issues box; a replay asks on its "
               "form. Recorded with the run; never marks it modified.")),
    Knob("groundhog.own_share", "Own-state donor weight", GH_ONLY, "groundhog",
         "method", "float", AN.SHIPPED_OWN_SHARE,
         "flubnf.analogue:SHIPPED_OWN_SHARE",
         "Weight share of the jurisdiction's own past weeks in the admissions "
         "pool; 0 drops it.",
         lo=0.0, hi=1.0,
         note=("One half beat the pooled form on three replayed seasons "
               "(0.660 against 0.670); the FluSurv-NET pool stays pooled."),
         card=(GROUNDHOG_CARD, {0.5: "own past weeks carry half"})),
    Knob("groundhog.kernel_sd", "Size-matched donor kernel", GH_ONLY,
         "groundhog", "method", "float", AN.SHIPPED_KERNEL_SD,
         "flubnf.analogue:SHIPPED_KERNEL_SD",
         "Log-count width of the weight on donor weeks sized like the newest; 0 is off.",
         lo=0.0, hi=5.0,
         note=("Width 1 beat the form without it on three replayed seasons "
               "(0.642 against 0.660), and keeps a donor week of one or two "
               "admissions from setting a large state's upper tail."),
         card=(GROUNDHOG_CARD, {1.0: "similar-sized weeks carry the most weight"})),
    # RESEARCH, off at 0: the base screen
    # (docs/team/model-groundhog-base-screen-2026-12/). A state's share of
    # its season reads its expected season total, as the Oracle's seed
    # does; the trend reads counts as reported.
    Knob("groundhog.stage_sd", "Stage-matched donor weight", GH_ONLY,
         "groundhog", "method", "float", AN.SHIPPED_STAGE_SD,
         "flubnf.analogue:SHIPPED_STAGE_SD",
         "Width of the weight on donor weeks at a similar share of their "
         "season's total; 0 is off.",
         lo=0.0, hi=5.0),
    Knob("groundhog.trend_sd", "Trend-matched donor weight", GH_ONLY,
         "groundhog", "method", "float", AN.SHIPPED_TREND_SD,
         "flubnf.analogue:SHIPPED_TREND_SD",
         "Log-growth width of the weight on donor weeks that grew like the "
         "newest three; 0 is off.",
         lo=0.0, hi=1.0),
    Knob("groundhog.stage_side", "Stage-matched donors reached", GH_ONLY,
         "groundhog", "method", "choice", AN.SHIPPED_STAGE_SIDE,
         "flubnf.analogue:SHIPPED_STAGE_SIDE",
         "Which donors the stage weight reaches: all (both), or those below "
         "the state's stage (below).",
         choices=AN.STAGE_SIDES),
    Knob("groundhog.bandwidth", "Groundhog donor window", GH_ONLY, "groundhog",
         "method", "int", AN.DEFAULT_BANDWIDTH,
         "flubnf.analogue:DEFAULT_BANDWIDTH",
         "Donor weeks within this many epiweeks of the forecast week.",
         lo=0, hi=8, unit="epiweeks", note="The sealed record ran 2.",
         card=(GROUNDHOG_CARD, {2: "within two MMWR epiweeks"})),
    Knob("groundhog.min_donors", "Groundhog minimum donors", GH_ONLY,
         "groundhog", "method", "int", AN.MIN_DONORS,
         "flubnf.analogue:MIN_DONORS",
         "Fewer donor ratios than this and the Groundhog abstains.",
         lo=1, hi=1_000, unit="ratios"),
    # -- Output floor (the rate is a console setting; replays use LAM) --
    Knob("output.floor_lam", "Output floor rate", BOTH, "output", "method",
         "float", FL.LAM, "app.core.floor:LAM",
         "Poisson noise floor so no cell is a point mass. Replays use the "
         "default rate.",
         lo=0.0, hi=5.0),
    Knob("output.tail_cap", "Upper-tail cap", BOTH, "output", "method", "float",
         TC.CAP_PRODUCTION, "flubnf.tailcap:CAP_PRODUCTION",
         "The upper tail's limit: this many times the location's recent level; 0 is no cap.",
         lo=0.0, hi=100.0,
         note=("Research, off at 0: Upper-tail level picks the recent level "
               "and Upper-tail form how the upper tail is pulled in to the "
               "limit, never below the median; a shrink run records how many "
               "locations it pulled in and how hard.")),
    Knob("output.tail_mode", "Upper-tail form", BOTH, "output", "method",
         "choice", TC.MODE_PRODUCTION, "flubnf.tailcap:MODE_PRODUCTION",
         "clip: levels above the median clipped at the limit; shrink: the location-wide exponent form.",
         choices=TC.MODES,
         note=("Shrink applies the exponent the worst horizon needs to every "
               "horizon above the median, so the band keeps its fan; either "
               "form acts only when the Upper-tail cap is above 0.")),
    Knob("output.tail_floor", "Smallest shrink exponent", BOTH, "output",
         "method", "float", TC.FLOOR_PRODUCTION,
         "flubnf.tailcap:FLOOR_PRODUCTION",
         "The shrink exponent never goes under this: near 0 the tail closes on the median; 0 is no floor.",
         lo=0.0, hi=1.0,
         note=("With the cap on and its form shrink, a location whose median "
               "is just under the limit keeps some upper range and stays "
               "over the limit, and one whose median is over the limit is "
               "narrowed by this exponent, not left alone.")),
    Knob("output.tail_level", "Upper-tail level", BOTH, "output", "method",
         "choice", TC.LEVEL_PRODUCTION, "flubnf.tailcap:LEVEL_PRODUCTION",
         "The level the cap multiplies: the three-week mean, the last week, or the larger.",
         choices=tuple(TC.LEVEL_CHOICES),
         note=("larger_groundhog gives the Groundhog the larger of the "
               "three-week mean and the last week and the Oracle SIHRS the "
               "mean; any level acts only when the Upper-tail cap is above 0.")),
    Knob("output.tail_hist", "Historical ceiling", BOTH, "output", "method",
         "float", TC.HIST_PRODUCTION, "flubnf.tailcap:HIST_PRODUCTION",
         "Upper quantiles clipped, per horizon, at this quantile of past growth over the recent level; 0 off.",
         lo=0.0, hi=1.0,
         note=("Research, off at 0: the ceiling is this quantile of how far "
               "each horizon grew over the recent level in the same weeks of "
               "earlier seasons (1 is the largest growth seen), applied "
               "before the Upper-tail cap.")),
    # -- Optional hub outputs (extra rows; the required rows are unchanged) --
    Knob("output.horizon_minus1", "Horizon -1 rows", BOTH, "output",
         "optional", "bool", SB.HORIZON_MINUS1, "app.core.submit:HORIZON_MINUS1",
         "Optional; the hub never scores it. Adds the week before the "
         "reference date.",
         note=("The Oracle SIHRS writes its own draws; the Groundhog writes "
               "rows only for a week it did not see (weeks dropped, or the "
               "same-day week treated as unreported), and the files keep the "
               "hub names.")),
    Knob("output.rate_change_pmf", "Rate-change rows", BOTH, "output",
         "optional", "bool", SB.RATE_CHANGE_PMF,
         "app.core.submit:RATE_CHANGE_PMF",
         "Optional; not in the hub's WIS ranking. Adds the five trend "
         "probabilities.",
         note=("The hub's rate-change target for horizons 0 to 3, from each "
               "model's own forecasts, so refused with the Upper-tail cap or "
               "the Historical ceiling; the Groundhog writes none for a state "
               "whose starting week it did not see.")),
)

BY_KEY: dict = {k.key: k for k in REGISTRY}
#: knobs that add optional hub rows and never mark a run modified
OPTIONAL_KEYS = frozenset(k.key for k in REGISTRY if k.klass == "optional")
#: data decisions with no shipped default (the forecaster chooses; the
#: model cards say so); recorded, never marking a run modified, and asked
#: on the forms themselves rather than in the Model settings panel
DECISION_KEYS = frozenset(k.key for k in REGISTRY if k.klass == "decision")


@dataclass(frozen=True)
class Locked:
    key: str
    value: Any
    source: str
    why: str


LOCKED: tuple = (
    Locked("horizons", len(HZ.HORIZONS), "app.core.horizons:HORIZONS",
           "The hub's target: four weekly horizons, 0 to 3."),
    Locked("quantile_levels", len(SB.QUANTILES), "app.core.submit:QUANTILES",
           "The hub's 23 quantile levels and integer rounding."),
    Locked("epiweek_53", 52.5, "flubnf.analogue:calendar_distance",
           "Week 53 sits between 52 and 1 for the calendar match."),
    Locked("season_boundary_month", AN.SEASON_BOUNDARY_MONTH,
           "flubnf.analogue:SEASON_BOUNDARY_MONTH",
           "Seasons start in August; donors come from strictly earlier seasons."),
    Locked("gamma", OB.GAMMA, "flubnf.oracle_bank:GAMMA",
           "The fit's recovery rate must equal the Oracle step's."),
    Locked("oracle.w_secondary", OR.W_SECONDARY, "flubnf.oracle:W_SECONDARY",
           "The registered secondary: logged beside the primary, ships nothing."),
    Locked("oracle.identity_rule", MX.IDENTITY_RULE,
           "flubnf.oracle_mix:IDENTITY_RULE",
           "Which stream serves a week when only one qualifies; pre-registered."),
    Locked("oracle.smoother", OB.SMOOTHER_ID, "flubnf.oracle_bank:SMOOTHER_ID",
           "The donor-path smoother fixed by the pre-registration."),
    Locked("oracle.prereg", OR.PREREG_SHA256[:16], "flubnf.oracle:PREREG_SHA256",
           "The frozen pre-registration; recorded in every week."),
    Locked("donor_exclusions", tuple(sorted(AN.EXCLUDED_DONOR_SEASONS)),
           "flubnf.analogue:EXCLUDED_DONOR_SEASONS",
           "A season leaves the pools only through a registered record."),
    Locked("pf.template", PF.TEMPLATE.name, "app.core.engines.pf:TEMPLATE",
           "The SIHRS compartment model the card describes."),
    Locked("pf.engine_keys", "neg_bin_dynamic, reflect, start -1, Hobs",
           "app.core.engines.pf:prepare",
           "Objective, bounds and start time pinned to the records' "
           "conventions. On the public engine, the default, these are "
           "written to lwf.conf as noise_model neg_bin, lwf_* and "
           "random_seed; a seed repeats a fit exactly only on the same "
           "engine."),
    Locked("pf.starting_values", "DEFAULTS_BLOCK", "app.core.engines.pf:DEFAULTS_BLOCK",
           "Inert under initialization=rand."),
    Locked("pooling", "all jurisdictions, own weeks at half weight, size-matched",
           "app.core.engines.analogue:run",
           "Every jurisdiction's donor cells are in the Groundhog's pool; the "
           "share on its own weeks is groundhog.own_share and the weighting "
           "toward donor weeks of a similar size is groundhog.kernel_sd. "
           "Jurisdictions fit independently."),
)
LOCKED_KEYS = frozenset(l.key for l in LOCKED)


# --- parsing ---------------------------------------------------------------------

_TRUE = {"1", "true", "on", "yes"}
_FALSE = {"0", "false", "off", "no"}
FORM_PREFIX = "knob."


def members_for(engine) -> frozenset:
    """The members an engine runs: a console engine name or a member set."""
    if isinstance(engine, str):
        if engine not in ENGINE_MEMBERS:
            raise KnobError(f"unknown engine {engine!r}; known: "
                            f"{sorted(ENGINE_MEMBERS)}")
        return ENGINE_MEMBERS[engine]
    out = frozenset(engine)
    if not out or not out <= BOTH:
        raise KnobError(f"members must be a non-empty subset of {MEMBERS}")
    return out


def applies(knob: Knob, members: frozenset, oracle_step: bool = True) -> bool:
    if knob.stage == ("plain" if oracle_step else "step"):
        return False
    return bool(knob.affects & members)


def _finite(key: str, x: float) -> float:
    if not math.isfinite(x):
        raise KnobError(f"{key}: {x!r} is not a finite number")
    return x


def _coerce(knob: Knob, raw, forecast_date: Optional[str]):
    key = knob.key
    try:
        if knob.kind == "int":
            if isinstance(raw, bool):
                raise ValueError
            if isinstance(raw, float):
                if not raw.is_integer():
                    raise ValueError
                raw = int(raw)
            v = int(str(raw).strip().replace(",", "").replace("_", ""))
        elif knob.kind == "float":
            if isinstance(raw, bool):
                raise ValueError
            v = _finite(key, float(str(raw).strip()))
        elif knob.kind == "bool":
            if isinstance(raw, bool):
                v = raw
            else:
                s = str(raw).strip().lower()
                if s not in _TRUE | _FALSE:
                    raise ValueError
                v = s in _TRUE
        elif knob.kind == "choice":
            want = type(knob.choices[0])
            v = want(str(raw).strip())
            if v not in knob.choices:
                raise KnobError(f"{key}: {raw!r} is not one of "
                                f"{', '.join(map(str, knob.choices))}")
        elif knob.kind == "date":
            v = date.fromisoformat(str(raw).strip()).isoformat()
        elif knob.kind == "range":
            parts = (str(raw).split(",") if isinstance(raw, str) else list(raw))
            if len(parts) != 2:
                raise ValueError
            v = tuple(_finite(key, float(str(p).strip())) for p in parts)
        else:                                              # pragma: no cover
            raise KnobError(f"{key}: unknown kind {knob.kind!r}")
    except KnobError:
        raise
    except (TypeError, ValueError):
        raise KnobError(f"{key}: {raw!r} is not a valid {knob.kind}") from None

    if knob.kind in ("int", "float"):
        if (knob.lo is not None and v < knob.lo) or (knob.hi is not None and v > knob.hi):
            raise KnobError(f"{key}: {_fmt(v)} is outside {knob.range_text()}")
    if knob.kind == "date":
        if not forecast_date:
            raise KnobError(f"{key}: a forecast date is needed to check it")
        fd = date.fromisoformat(forecast_date)
        ss = date.fromisoformat(v)
        if not (fd - timedelta(days=SEASON_START_WINDOW_DAYS) <= ss < fd):
            raise KnobError(f"{key}: {v} is not before the forecast date "
                            f"{forecast_date} and within "
                            f"{SEASON_START_WINDOW_DAYS} days of it")
    if knob.check is not None:
        try:
            knob.check(v)
        except ValueError as e:
            raise KnobError(f"{key}: {e}") from None
    return v


def _is_blank(raw) -> bool:
    return raw is None or (isinstance(raw, str) and not raw.strip())


def parse(form: Mapping, engine="all", *, forecast_date: Optional[str] = None,
          oracle_step: bool = True) -> dict:
    """Typed values from a form or dict of {key: value}; keys may carry the
    form prefix "knob.". Blank means shipped and is dropped, as is a knob
    that does not apply to `engine` (see members_for), an Oracle-step knob
    when the step is off, or the plain filter's when it is on. Raises KnobError for an unknown or locked
    key, a wrong type, NaN/inf, an out-of-range value or anything the
    engine's own validator refuses."""
    members = members_for(engine)
    out = {}
    for raw_key, raw in form.items():
        key = raw_key[len(FORM_PREFIX):] if raw_key.startswith(FORM_PREFIX) else raw_key
        if key in LOCKED_KEYS:
            why = next(l.why for l in LOCKED if l.key == key)
            raise KnobError(f"{key} is locked: {why}")
        knob = BY_KEY.get(key)
        if knob is None:
            raise KnobError(f"unknown knob {key!r}")
        if _is_blank(raw) or not applies(knob, members, oracle_step):
            continue
        out[key] = _coerce(knob, raw, forecast_date)
    # dependent knob: the auxiliary weight means nothing without a pool
    if out.get("groundhog.aux") == "none":
        out.pop("groundhog.aux_weight", None)
    return out


def defaults(forecast_date: Optional[str] = None) -> dict:
    """{key: shipped value}; a date-dependent knob is left out without a
    date, and so is a decision knob (it has none)."""
    return {k.key: k.default_for(forecast_date) for k in REGISTRY
            if (forecast_date or not callable(k.default))
            and k.key not in DECISION_KEYS}


def non_default(values: Mapping, forecast_date: Optional[str] = None) -> dict:
    """The values that differ from the shipped ones (a date-dependent knob
    is compared against its default for `forecast_date`)."""
    out = {}
    for key, v in values.items():
        knob = BY_KEY.get(key)
        if knob is None:
            raise KnobError(f"unknown knob {key!r}")
        if v != knob.default_for(forecast_date):
            out[key] = v
    return out


def _canonical(values: Mapping) -> str:
    return json.dumps({k: _json_value(v) for k, v in values.items()},
                      sort_keys=True, separators=(",", ":"))


def digest(values: Mapping) -> str:
    """8 hex characters of sha256 over the canonical JSON; pass
    non_default(...) for a run's identity (the shipped set is {})."""
    return hashlib.sha256(_canonical(values).encode()).hexdigest()[:8]


def _fmt(v) -> str:
    if isinstance(v, bool):
        return "on" if v else "off"
    if isinstance(v, int):
        return f"{v:,}"
    if isinstance(v, float):
        return f"{v:g}"
    if isinstance(v, tuple):
        return "[" + ", ".join(_fmt(x) for x in v) + "]"
    return str(v)


def label(values: Mapping) -> str:
    """'default', or 'modified: oracle.w=0.25, pf.particles=2,000 (a1b2c3d4)'
    for a non_default(...) set."""
    if not values:
        return "default"
    body = ", ".join(f"{k}={_fmt(values[k])}" for k in sorted(values))
    return f"modified: {body} ({digest(values)})"


#: a choice knob's values in words, as the panel's options and a run's
#: settings name them (a value not listed reads as it is)
CHOICE_WORDS = {
    "pf.initialization": {"rand": "random draws", "lh": "Latin hypercube"},
    "pf.seed_denominator": {"to_date": "admissions to date",
                            "season_total": "expected season total",
                            "season_total_early": "expected total (early season)"},
    "data.trailing_zero": {"keep": "kept", "missing": "counted as unreported"},
    "data.partial_week": {"keep": "kept", "missing": "counted as unreported"},
    "groundhog.aux": {"flusurv": "FluSurv-NET", "iliplus": "ILI+",
                      "both": "FluSurv-NET and ILI+",
                      "none": "none (bare analogue)"},
}


def choice_word(key: str, v) -> str:
    """A choice knob's value in words (CHOICE_WORDS, else as it is)."""
    return CHOICE_WORDS.get(key, {}).get(str(v), str(v))


def words(values: Mapping, skip=(), notes: Mapping | None = None,
          shipped: Mapping | None = None) -> str:
    """A non_default(...) set in words, for a run's settings: 'Oracle blend
    weight 0.25 (default 0.5), Seed denominator expected total (early
    season)'; a number names its default. Keys in `skip` (those with a
    settings row of their own) are left out; when nothing else is left,
    the changed settings by name ('Particles, Replicates changed'). ''
    for an empty set. `notes` {key: words} replaces a default that is not
    the run's own, or says the run did not use the value. `shipped`: the
    defaults the run was made under (shipped_then), else today's."""
    shown, named = [], []
    for k in REGISTRY:
        if k.key not in values:
            continue
        if k.key in skip:
            named.append(k.label)
            continue
        v = values[k.key]
        if k.key in (notes or {}):
            said = choice_word(k.key, v) if k.kind == "choice" else _fmt(v)
            shown.append(f"{k.label} {said} ({notes[k.key]})")
        elif k.kind == "choice":
            shown.append(f"{k.label} {choice_word(k.key, v)}")
        elif k.kind in ("bool", "date") or callable(k.default):
            shown.append(f"{k.label} {_fmt(v)}")
        else:
            was = (shipped or {}).get(k.key, k.default)
            shown.append(f"{k.label} {_fmt(v)} (default {_fmt(was)})")
    if shown:
        return ", ".join(shown)
    return f"{', '.join(named)} changed" if named else ""


# --- reading a spec ----------------------------------------------------------------

def _get(spec, name, default=None):
    if isinstance(spec, Mapping):
        return spec.get(name, default)
    return getattr(spec, name, default)


def _aux_preset_of(extra: Mapping) -> str:
    pools = extra.get("aux_pools")
    if not pools:
        return "none"
    name = str(extra.get("analogue_aux") or "").split("+", 1)[0]
    if name in EA.AUX_PRESETS:
        return name
    streams = sorted(p.get("stream") for p in pools)
    for preset, cfg in EA.AUX_PRESETS.items():
        if sorted(p["stream"] for p in cfg) == streams:
            return preset
    return "custom"


def _read(knob: Knob, spec, extra: Mapping, default):
    """A spec's value for a knob; `default` where it records none."""
    key = knob.key
    if key == "pf.particles":
        return int(_get(spec, "particles"))
    if key == "pf.replicates":
        return int(_get(spec, "replicates"))
    if key == "pf.jitter":
        return float(_get(spec, "jitter"))
    if key == "run.season_start":
        return (str(_get(spec, "season_start") or "") or default
                or knob.default_for(_get(spec, "forecast_date")))
    if key == "run.weeks_to_drop":
        return int(_get(spec, "weeks_to_drop") or 0)
    if key == "run.drop_same_day":
        return bool(_get(spec, "drop_same_day"))
    if key.startswith("pf.prior."):
        name = f"{key.rsplit('.', 1)[1]}__FREE"
        got = (extra.get("prior_ranges") or {}).get(name)
        return tuple(float(x) for x in got) if got else default
    if key == "pf.initialization":
        return str(extra.get("initialization") or default)
    if key == "pf.seed_denominator":
        return str(extra.get("seed_denominator") or default)
    if key in ("pf.attack_rate", "pf.s0"):
        got = extra.get(key.removeprefix("pf."))
        return default if got is None else float(got)
    if key == "groundhog.aux":
        return _aux_preset_of(extra)
    if key == "groundhog.aux_weight":
        pools = extra.get("aux_pools") or ()
        return float(sum(float(p.get("weight", 0)) for p in pools))
    if key == "groundhog.own_share":
        # what the engine ran: the record's local_pools (absent: the
        # pooled form, 0) with the knob on top
        cfg = EA.effective_local_pools(extra)
        return float((cfg or {}).get("own_share", 0.0))
    if key == "groundhog.kernel_sd":
        # the kernel's width as the engine ran it (no kernel: 0)
        cfg = EA.effective_local_pools(extra) or {}
        return (float(cfg.get("kernel_sd", 1.0))
                if cfg.get("anchor_weight") == "kernel" else 0.0)
    if key in ("groundhog.stage_sd", "groundhog.trend_sd"):
        # as the engine ran it: the pooled form reads neither (0)
        cfg = EA.effective_local_pools(extra) or {}
        return float(cfg.get(key.removeprefix("groundhog."), 0.0))
    if key == "groundhog.stage_side":
        # read only beside a stage weight, and by the name the record gives:
        # the engine's own form leaves out the side that is shipped now
        cfg = EA.effective_local_pools(extra) or {}
        named = ((extra.get("knobs") or {}).get(key)
                 or (extra.get("local_pools") or {}).get("stage_side"))
        return str(named if named and cfg.get("stage_sd") else default)
    # knobs with no engine key yet live in extra["knobs"] (Stage 2)
    return (extra.get("knobs") or {}).get(key, default)


def _applies_to(knob: Knob, spec) -> bool:
    """Whether a run used a knob: its member ran, the Oracle step for one of
    the step's, and donors for their weight."""
    extra = _get(spec, "extra") or {}
    members = ENGINE_MEMBERS.get(str(_get(spec, "engine") or "all"), BOTH)
    step = str(extra.get("oracle") or "") != "none"
    return applies(knob, members, step) and not (
        knob.key == "groundhog.aux_weight" and _aux_preset_of(extra) == "none")


def effective(spec, shipped: Mapping | None = None) -> list:
    """The full knob table of a RunSpec (or its JSON dict): one row per
    knob with key, value, default, modified, applies, klass, affects. A
    value the spec does not record is the default: today's, for a run
    about to start; `shipped` ({key: value}) gives the ones another day's
    run was made under (recorded)."""
    extra = _get(spec, "extra") or {}
    fd = _get(spec, "forecast_date")
    rows = []
    for k in REGISTRY:
        ok = _applies_to(k, spec)
        if shipped is not None and k.key in shipped:
            default = shipped[k.key]
        else:
            default = (k.default_for(fd) if (fd or not callable(k.default))
                       else None)
        value = _read(k, spec, extra, default) if ok else None
        rows.append({"key": k.key, "value": value, "default": default,
                     "modified": ok and value != default, "applies": ok,
                     "klass": k.klass, "affects": sorted(k.affects)})
    return rows


def describe() -> list:
    """JSON-safe registry rows, for `flubnf knobs --json` and the panel."""
    rows = []
    for k in REGISTRY:
        dflt = ("August 1 of the forecast's season" if callable(k.default)
                else list(k.default) if isinstance(k.default, tuple) else k.default)
        rows.append({
            "key": k.key, "label": k.label, "default": dflt,
            "kind": k.kind, "lo": k.lo, "hi": k.hi,
            "choices": list(k.choices), "range": k.range_text(),
            "unit": k.unit, "affects": sorted(k.affects), "stage": k.stage,
            "class": k.klass, "overridable": k.overridable,
            "source": k.source, "help": k.help,
            "card": ({"file": k.card[0],
                      "phrase": k.card[1].get(_card_key(k))} if k.card else None)})
    return rows


def _card_key(knob: Knob):
    """The shipped value as the card binding keys it (a season start by
    its month and day)."""
    if callable(knob.default):
        return knob.default("2000-10-07")[5:]
    return knob.default


# --- Stage 2: knobs reach the models ------------------------------------------------
#
# THE RECORD. A run built through the knob channel with any value off the
# shipped one carries spec.extra["knobs"] = its non-default values (JSON
# form) and, when the operator exported under the hub names anyway,
# spec.extra["knobs_override"] = the typed reason. A spec without the key is
# shipped whatever its legacy fields say: old ledger rows (replicates=1 test
# runs, 20,000-particle research runs, bare-analogue rows) are never
# reclassified. Each value is ALSO written where its engine reads it
# (RunSpec fields, extra["prior_ranges"], extra["initialization"], the
# resolved aux pools); knobs with no engine key are read from the record.

RECORD_KEY = "knobs"
OVERRIDE_KEY = "knobs_override"
#: appended to the hub model id of a modified run's files
MODIFIED_SUFFIX = "-modified"

#: knobs with no engine parameter yet: shown disabled ("coming later") and
#: refused when set off their default; every run uses the shipped value
LATER = frozenset({"oracle.bandwidth", "oracle.count_floor",
                   "oracle.min_donor_seasons", "oracle.min_paths",
                   "groundhog.min_donors"})

#: knobs the retrospective cannot carry: retro.run_week drops no weeks, it
#: stores every week through the output floor at the default rate (the rate
#: knob is the console's), and it writes no submission files (the optional
#: hub rows)
NOT_IN_RETRO = frozenset({"run.weeks_to_drop", "output.floor_lam",
                          "output.tail_cap", "output.tail_mode",
                          "output.tail_floor", "output.tail_level",
                          "output.tail_hist",
                          *OPTIONAL_KEYS})

#: form fields that predate the registry -> the knob they now set
LEGACY_FIELDS = {"particles": "pf.particles", "replicates": "pf.replicates",
                 "season_start": "run.season_start",
                 "weeks_to_drop": "run.weeks_to_drop",
                 "drop_same_day": "run.drop_same_day"}
FIELD_OF = {v: k for k, v in LEGACY_FIELDS.items()}

#: knob -> RunSpec field on a console run
_SPEC_FIELDS = {"pf.particles": "particles", "pf.replicates": "replicates",
                "pf.jitter": "jitter", "run.season_start": "season_start",
                "run.weeks_to_drop": "weeks_to_drop",
                "run.drop_same_day": "drop_same_day"}


def in_scope(key: str, scope: str) -> bool:
    """scope: "forecast" (the console) or "retro"."""
    return not (scope == "retro" and key in NOT_IN_RETRO)


def jsonable(values: Mapping) -> dict:
    """The record form: tuples become lists, keys sorted."""
    return {k: _json_value(v) for k, v in sorted(values.items())}


#: settings that act only beside another one, and that one: while it is at 0 a
#: run neither records them nor reads modified by them (resolve,
#: mark_changed; model_settings.js NEEDS)
NEEDS = {"output.tail_mode": "output.tail_cap",
         "output.tail_floor": "output.tail_cap",
         "output.tail_level": "output.tail_cap",
         "oracle.stage_side": "oracle.stage_sd",
         "groundhog.stage_side": "groundhog.stage_sd"}


def rate_change_conflict(values: Mapping) -> str:
    """Why a run cannot write rate-change rows with these settings, '' when
    it can. The rows are read from each model's own forecast, before the
    historical ceiling and the upper-tail cap move the quantiles, so a file
    would hold two forecasts that disagree."""
    def on(key):
        return bool(values.get(key, BY_KEY[key].default))
    acts = [BY_KEY[k].label for k in ("output.tail_cap", "output.tail_hist")
            if on(k)]
    if not acts or not on("output.rate_change_pmf"):
        return ""
    rows = BY_KEY["output.rate_change_pmf"].label
    return (f"{rows} cannot go with the {' or the '.join(acts)}: the rows "
            f"are read from each model's forecast before its upper tail is "
            f"moved, so the file would disagree with itself. Turn off the "
            f"{rows[0].lower() + rows[1:]}, or the {' and the '.join(acts)}")


def resolve(form: Mapping, engine="all", *, scope: str = "forecast",
            forecast_date: Optional[str] = None, oracle_step: bool = True,
            legacy: Optional[Mapping] = None, two_strain: bool = False,
            check_dates: tuple = ()) -> dict:
    """A run's non-default knob values from the panel's `knob.<key>` fields
    (or a CLI/JSON dict) plus the legacy form fields (`legacy`: {field:
    raw}, LEGACY_FIELDS). One source of truth: a legacy field left at the
    shipped value yields to its knob; two different off-shipped values are
    refused. Also refuses (KnobError) what parse refuses, a coming-later
    knob set off its default, a knob the scope cannot carry, a prior
    knob with the two-strain member (its parameters differ), and
    rate-change rows with the upper-tail cap or the historical ceiling
    (rate_change_conflict). A setting whose other one is at 0 (NEEDS: the
    cap's own, a stage weight's side) is left out: it changes nothing.
    `check_dates`: further dates a date knob must also precede (a
    season's later weeks)."""
    typed = parse(form, engine, forecast_date=forecast_date,
                  oracle_step=oracle_step)
    for field_name, raw in (legacy or {}).items():
        key = LEGACY_FIELDS.get(field_name)
        if key is None:
            raise KnobError(f"unknown legacy field {field_name!r}")
        got = parse({key: raw}, engine, forecast_date=forecast_date,
                    oracle_step=oracle_step)
        if key not in got:
            continue
        v, shipped = got[key], BY_KEY[key].default_for(forecast_date)
        if v == shipped:
            continue                    # the untouched legacy field yields
        if key in typed and typed[key] not in (shipped, v):
            raise KnobError(f"{key}: the form gives two values ({_fmt(v)} "
                            f"and {_fmt(typed[key])}); give one")
        typed[key] = v
    nd = non_default(typed, forecast_date)
    for key, v in nd.items():
        if key in LATER:
            raise KnobError(f"{key} is not wired to its engine yet (coming "
                            f"later); every run uses "
                            f"{_fmt(BY_KEY[key].default)}")
        if not in_scope(key, scope):
            raise KnobError(f"{key} cannot be set for a retrospective")
        if two_strain and key.startswith("pf.prior."):
            raise KnobError(f"{key}: the two-strain research member has "
                            f"other parameters; prior knobs are refused "
                            f"with it")
        if BY_KEY[key].kind == "date":
            for d in check_dates:
                _coerce(BY_KEY[key], v, d)
    why = rate_change_conflict(nd)
    if why:
        raise KnobError(why)
    return {k: v for k, v in nd.items() if k not in NEEDS
            or nd.get(NEEDS[k], BY_KEY[NEEDS[k]].default)}


def from_record(record: Mapping) -> dict:
    """Typed values from a recorded knobs dict (lists back to tuples)."""
    out = {}
    for key, v in (record or {}).items():
        knob = BY_KEY.get(key)
        if knob is None:
            raise KnobError(f"unknown knob {key!r} in the record")
        out[key] = tuple(float(x) for x in v) if knob.kind == "range" else v
    return out


def aux_choice(nd: Mapping, fallback):
    """The Groundhog preset a run asks for: nd's groundhog.aux ("none" ->
    "", the bare analogue), else `fallback` (None = the shipped preset)."""
    if "groundhog.aux" in nd:
        return "" if nd["groundhog.aux"] == "none" else nd["groundhog.aux"]
    return fallback


def write_extra(nd: Mapping, extra: dict, *, retro: bool = False,
                override: str = "") -> dict:
    """Write non-default values where the engines read them, plus the
    record. `extra` must already hold the resolved aux pools (the weight
    knob rescales them). A retrospective has no RunSpec-field channel, so
    its jitter and season start go through extra (retro.run_week reads
    both). An empty nd writes nothing: a shipped spec is unchanged."""
    if not nd:
        return extra
    for key, v in nd.items():
        if key.startswith("pf.prior."):
            name = f"{key.rsplit('.', 1)[1]}__FREE"
            extra.setdefault("prior_ranges", {})[name] = [float(x) for x in v]
        elif key == "pf.initialization":
            extra["initialization"] = v
        elif key == "pf.seed_denominator":
            extra["seed_denominator"] = str(v)
        elif key in ("pf.attack_rate", "pf.s0"):
            extra[key.removeprefix("pf.")] = float(v)
        elif retro and key == "pf.jitter":
            extra["jitter"] = float(v)
        elif retro and key == "run.season_start":
            extra["season_start"] = v
        elif key == "groundhog.aux_weight":
            pools = extra.get("aux_pools") or []
            total = sum(float(p.get("weight", 0)) for p in pools)
            if pools and total > 0:
                extra["aux_pools"] = [
                    {**p, "weight": float(p["weight"]) * float(v) / total}
                    for p in pools]
    extra[RECORD_KEY] = jsonable(nd)
    if override:
        extra[OVERRIDE_KEY] = str(override)
    return extra


def spec_fields(nd: Mapping) -> dict:
    """RunSpec keyword arguments a console run's knobs set."""
    return {_SPEC_FIELDS[k]: v for k, v in nd.items() if k in _SPEC_FIELDS}


def _extra_of(spec) -> Mapping:
    if isinstance(spec, str):
        try:
            spec = json.loads(spec or "{}")
        except (TypeError, ValueError):
            return {}
    extra = _get(spec, "extra") if spec is not None else None
    return extra if isinstance(extra, Mapping) else {}


def record_of(spec) -> dict:
    """The knobs record a spec (RunSpec, dict or JSON) carries; {} for a
    shipped or legacy spec."""
    rec = _extra_of(spec).get(RECORD_KEY)
    return dict(rec) if isinstance(rec, Mapping) else {}


def model_record(spec) -> dict:
    """record_of without the optional-output and decision knobs: what
    changes the models."""
    return {k: v for k, v in record_of(spec).items()
            if k not in OPTIONAL_KEYS and k not in DECISION_KEYS}


def model_values(values: Mapping) -> dict:
    """A knobs dict without its decision knobs: what a "modified" label or
    badge counts (the retrospective's season page, its resume message)."""
    return {k: v for k, v in (values or {}).items() if k not in DECISION_KEYS}


def settings_digest(values: Mapping) -> str:
    """digest() for comparing two replays' recorded knobs: a record from
    before the zero-anchor rule existed replayed as ZERO_ANCHOR_LEGACY, so
    a resume asking for that rule matches it."""
    v = dict(values or {})
    v.setdefault(MS.ZERO_ANCHOR_KEY, MS.ZERO_ANCHOR_LEGACY)
    return digest(jsonable(v))


def modified(spec) -> bool:
    """True only for a spec whose knobs record changes a model (an
    optional-output knob alone adds rows and leaves the model as shipped)."""
    return bool(model_record(spec))


def optional_output(spec, key: str, *, live: bool = False) -> bool:
    """An optional-output knob's value for a run: the recorded one, else
    the default it was made under (shipped_then); for the run being made
    now (`live`), today's."""
    if key not in OPTIONAL_KEYS:
        raise KnobError(f"{key} is not an optional-output knob")
    then = {} if live else shipped_then(spec)
    return bool(record_of(spec).get(key, then.get(key, BY_KEY[key].default)))


def optional_label(spec) -> str:
    """'' when no optional output is on; else their labels, e.g.
    'Horizon -1 rows, Rate-change rows'."""
    return ", ".join(k.label for k in REGISTRY if k.key in OPTIONAL_KEYS
                     and optional_output(spec, k.key))


# --- a run's own record ----------------------------------------------------------

#: spec.extra key: the settings table a run keeps (settings_table), written
#: as the run opens (complete_record). Only the record's readers use it: no
#: engine reads it, and modified(), is_research and the digests, which read
#: RECORD_KEY, ignore it.
TABLE_KEY = "settings_table"
#: a replay's run record: the shipped defaults of the day it began
#: (replay_defaults), which replay_differences reads on a resume
DEFAULTS_KEY = "shipped_defaults"

#: The shipped defaults as they stood on 2026-12-30, the day a run's record
#: began to keep its own table. A record without one was made under these (of
#: the defaults that moved before that day, the spec has always held the value:
#: the jitter, the same-day week, the local pools), so no value here ever
#: changes: when a default moves, its new value goes in the engine's constant,
#: and the local pools it leaves in EARLIER_SHIPPED_LOCAL_POOLS too. A setting
#: that runs without a table were made with is here too (the Oracle's stage
#: weight, the two sides); one made after that day joins at the value that
#: changes nothing, which is what these runs did (the filter's narrowing):
#: without it they would follow its default when that moves. A table without a
#: key is older than the setting and reads it from here too; so a setting a
#: replay's table leaves out (replay_defaults) is brought in before its
#: default moves, not after.
DEFAULTS_BEFORE_TABLES: Mapping = {
    "pf.particles": 10_000,
    "pf.replicates": 3,
    "pf.jitter": 0.15,
    "pf.narrow": 1.0,
    "pf.prior.Reff": (0.6, 2.5),
    "pf.prior.eps1": (0.0, 1.0),
    "pf.prior.phi1": (0.0, 52.0),
    "pf.prior.mult": (0.002, 1.0),
    "pf.prior.r": (0.1, 40.0),
    "pf.initialization": "rand",
    "pf.seed_denominator": "to_date",
    "pf.attack_rate": 0.18,
    "pf.s0": 0.85,
    "run.weeks_to_drop": 0,
    "run.drop_same_day": False,
    "data.trailing_zero": "keep",
    "data.partial_week": "keep",
    "oracle.w": 0.5,
    "oracle.narrow": 1.0,
    "oracle.w_aux": 0.5,
    "oracle.submitted_seed": 2026091801,
    "oracle.bandwidth": 2,
    "oracle.count_floor": 10.0,
    "oracle.min_donor_seasons": 2,
    "oracle.min_paths": 30,
    "oracle.stage_sd": 0.0,
    "oracle.stage_side": "both",
    "groundhog.aux": "flusurv",
    "groundhog.aux_weight": 0.5,
    "groundhog.own_share": 0.5,
    "groundhog.kernel_sd": 1.0,
    "groundhog.stage_sd": 0.0,
    "groundhog.stage_side": "both",
    "groundhog.trend_sd": 0.0,
    "groundhog.bandwidth": 2,
    "groundhog.min_donors": 30,
    "output.floor_lam": 0.35,
    "output.tail_cap": 0.0,
    "output.tail_mode": "clip",
    "output.tail_floor": 0.0,
    "output.tail_level": "mean",
    "output.tail_hist": 0.0,
    "output.horizon_minus1": False,
    "output.rate_change_pmf": False,
}


def settings_table(spec) -> dict:
    """The table a run about to start keeps: {"values": every setting that
    applies to it, at the value it runs at; "defaults": the default of each
    one that is off it}."""
    rows = [r for r in effective(spec)
            if r["applies"] and r["value"] is not None]
    return {"values": jsonable({r["key"]: r["value"] for r in rows}),
            "defaults": jsonable({r["key"]: r["default"] for r in rows
                                  if r["modified"]
                                  and r["default"] is not None})}


def complete_record(spec) -> None:
    """Write into a run's spec, as the run opens (Ledger.open_run), what its
    record would otherwise say only by leaving it out: the value of every
    setting that applies to it (TABLE_KEY). The Oracle step's settings are
    among them exactly when the run asks for the step. `extra` is replaced,
    never edited: the caller may hold the same dictionary."""
    extra = {k: v for k, v in (spec.extra or {}).items() if k != TABLE_KEY}
    spec.extra = extra
    try:
        table = settings_table(spec)
    except (KnobError, TypeError, ValueError):
        return      # settings no engine reads: the run itself says why
    spec.extra = {**extra, TABLE_KEY: table}


def table_of(spec) -> dict:
    """A run's own settings table, typed: {"values", "defaults"}, both {}
    for a record without one."""
    got = _extra_of(spec).get(TABLE_KEY)
    out = {}
    for part in ("values", "defaults"):
        rows = got.get(part) if isinstance(got, Mapping) else None
        out[part] = {
            k: (tuple(v) if isinstance(v, list) else v)
            for k, v in (rows if isinstance(rows, Mapping) else {}).items()}
    return out


def shipped_then(spec) -> dict:
    """{key: the shipped default a run was made under}: its own table's, and
    DEFAULTS_BEFORE_TABLES's for what that lacks or a record without one.
    For a run already made; one about to start reads the code's."""
    table = table_of(spec)
    return {**DEFAULTS_BEFORE_TABLES, **table["values"], **table["defaults"]}


def recorded(spec) -> list:
    """effective() for a run already made: the values it ran at and the
    defaults of its day, whatever the defaults are now."""
    return effective(spec, shipped_then(spec))


def _acts(key: str, ran: Callable[[str], object]) -> bool:
    """Whether a setting did anything in a run: not one that acts beside
    another (NEEDS) where that one ran at 0. `ran`: a key's value there."""
    return key not in NEEDS or bool(ran(NEEDS[key]))


def moved_defaults(spec) -> list:
    """[(label, the default then, the default now)] for the settings a run
    left at a default that has moved since: running its record again would
    take the new one. Not among them: the fields a spec always holds, the
    donor bank (a re-run asks for the row's own), a setting of the local
    pools where the run did not have the shipped one, and one that did
    nothing in the run (_acts)."""
    rec, then, extra = record_of(spec), shipped_then(spec), _extra_of(spec)
    held = {*rec, *_SPEC_FIELDS, "groundhog.aux"}
    if not extra.get("local_pools"):            # the pooled form reads none
        held |= {"groundhog.stage_sd", "groundhog.trend_sd"}

    def value(key):
        return _read(BY_KEY[key], spec, extra,
                     then.get(key, BY_KEY[key].default))
    out = []
    for k in REGISTRY:
        if (k.key in held or then.get(k.key, k.default) == k.default
                or not _applies_to(k, spec)):
            continue
        try:
            if not _acts(k.key, value):
                continue
            ran = value(k.key)
        except (KnobError, TypeError, ValueError):
            continue        # unreadable: the re-run's own comparison says so
        if ran == then[k.key]:
            out.append((k.label, then[k.key], k.default))
    return out


def override_reason(spec) -> str:
    return str(_extra_of(spec).get(OVERRIDE_KEY) or "")


def hub_names(spec) -> bool:
    """Whether a run's files go out under the hub model names: shipped, or
    modified with an override and its reason."""
    return not modified(spec) or bool(override_reason(spec))


def step_values(extra) -> dict:
    """The Oracle-step knob values a spec's extra records (apply_week)."""
    rec = extra.get(RECORD_KEY) if isinstance(extra, Mapping) else None
    return {k: v for k, v in (rec or {}).items()
            if k in BY_KEY and BY_KEY[k].stage == "step"}


def value_of(extra, key: str):
    """A recorded knob value from a spec's extra; None when shipped."""
    rec = extra.get(RECORD_KEY) if isinstance(extra, Mapping) else None
    return (rec or {}).get(key)


def fit_extra(extra: Mapping) -> dict:
    """extra as a retro week's FIT manifest records it: post-fit knobs
    (Oracle step, Groundhog) are left out of the record copy, so a change
    to them alone never invalidates fitted cells; so is a run's settings
    table, which repeats them."""
    out = {k: v for k, v in extra.items() if k != TABLE_KEY}
    rec = out.get(RECORD_KEY)
    if isinstance(rec, Mapping):
        fit = {k: v for k, v in rec.items()
               if k in BY_KEY and BY_KEY[k].stage == "fit"}
        if fit:
            out[RECORD_KEY] = fit
        else:
            out.pop(RECORD_KEY)
    return out


#: extra keys a week's fits never read: the Oracle step's switch and the
#: donors of the model that has no fit
AFTER_FIT_KEYS = ("oracle", "aux_pools", "local_pools", "analogue_aux")


def same_fits(a, b) -> bool:
    """Whether two retro week manifests ask for the same fits: equal but for
    what runs after them, so fits a stopped week holds are kept when only
    that changed (or when an older manifest records it another way)."""
    def fits(m):
        m = dict(m)
        extra = {k: v for k, v in fit_extra(m.pop("extra", None) or {}).items()
                 if k not in AFTER_FIT_KEYS}
        return {**m, **({"extra": extra} if extra else {})}
    return (isinstance(a, Mapping) and isinstance(b, Mapping)
            and fits(a) == fits(b))


def file_marks(spec, outcome=None) -> str:
    """How a modified run's files are named: hub files "<hub id>-modified",
    exports (a run on a user's own data, the filter without the Oracle
    step, every file of an install with no hub names) "<model>_mod". By
    what its `outcome` holds, else by what the run would write now."""
    from app.core import install_ids
    from app.core.submit import MODIFIED_EXPORT
    hub, own = f"<hub id>{MODIFIED_SUFFIX}", f"<model>{MODIFIED_EXPORT}"
    o = outcome if isinstance(outcome, Mapping) else {}
    subs, exports = bool(o.get("submissions")), bool(o.get("exports"))
    if not subs and not exports:
        extra = _extra_of(spec)
        runs = ENGINE_MEMBERS.get(str(_get(spec, "engine") or "all"), BOTH)
        plain = str(extra.get("oracle") or "") == "none" and MEMBERS[0] in runs
        subs = (not extra.get("dataset") and bool(install_ids.read())
                and not (plain and len(runs) == 1))
        exports = plain or not subs
    return (f"{hub}, exports {own}" if subs and exports
            else hub if subs else own)


def files_named(marks: str, override: str = "") -> str:
    """How a modified run's files were named, in words: `marks` as
    file_marks gives them. An override is about hub names, so it says
    nothing of a run's exports."""
    if not override or "hub id" not in marks:
        return f"non-hub names ({marks})"
    exports = marks.partition(", ")[2]
    return "hub names, by override" + (f"; {exports}" if exports else "")


def summary(record: Mapping, override: str = "", spec=None) -> dict:
    """What a modified run's records carry (results.json, knobs.json);
    `spec`: the run's, for its files' names (file_marks)."""
    return {"values": jsonable(record), "digest": digest(record),
            "label": label(from_record(record)),
            "override": ({"reason": override} if override else None),
            "files": files_named(file_marks(spec), override)}


def _json_value(v):
    return list(v) if isinstance(v, tuple) else v


def write_record(path, spec) -> bool:
    """knobs.json for a modified run: values, digest, override, the full
    effective table, and, for a run of the filter, whether it takes the
    Oracle step (`oracle`, a field of its own: the step is no knob, and no
    digest holds it). Nothing for a shipped run (its files are unchanged)."""
    rec = record_of(spec)
    if not rec:
        return False
    import os
    from pathlib import Path
    step = {}
    if "pf" in ENGINE_MEMBERS.get(str(_get(spec, "engine") or "all"), BOTH):
        none = str(_extra_of(spec).get("oracle") or "") == "none"
        step = {"oracle": "none" if none else ORACLE_APPLIED}
    body = {**summary(rec, override_reason(spec), spec), **step,
            "effective": [{**r, "value": _json_value(r["value"]),
                           "default": _json_value(r["default"])}
                          for r in effective(spec)]}
    p = Path(path)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(body, indent=1, sort_keys=True), encoding="utf-8")
    os.replace(tmp, p)
    return True


def read_record(folder) -> dict:
    """The knob values a run folder's knobs.json records, as the run used
    them: every knob of its "effective" table (the value at run time,
    defaults included), overlaid by its "values" (write_record; an
    archived week carries the file with its report). A knob that did not
    exist when the run ran is absent, never filled from today's default.
    {} for a shipped run (no file) and for a file that does not read:
    never raises."""
    from pathlib import Path
    try:
        body = json.loads((Path(folder) / "knobs.json").read_text(
            encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {}
    if not isinstance(body, Mapping):
        return {}
    out = {}
    rows = body.get("effective")
    for r in rows if isinstance(rows, list) else ():
        if isinstance(r, Mapping) and isinstance(r.get("key"), str):
            out[r["key"]] = r.get("value")
    vals = body.get("values")
    if isinstance(vals, Mapping):
        out.update(vals)
    return out


def legacy_settings_knobs(settings: Mapping) -> dict:
    """The non-default knob set a retrospective's run record implies: its
    recorded knobs, or, for a record from before the registry, what its
    particles, replicates and same-day choice state."""
    s = settings if isinstance(settings, Mapping) else {}
    if isinstance(s.get(RECORD_KEY), Mapping):
        return jsonable(s[RECORD_KEY])
    out = {}
    for field_name, key in (("particles", "pf.particles"),
                            ("replicates", "pf.replicates")):
        try:
            v = int(s.get(field_name) or 0)
        except (TypeError, ValueError):
            v = 0
        if v and v != BY_KEY[key].default:
            out[key] = v
    if bool(s.get("drop_same_day")) != BY_KEY["run.drop_same_day"].default:
        out["run.drop_same_day"] = bool(s.get("drop_same_day"))
    return out


def replay_defaults() -> dict:
    """{key: the shipped default} of every knob a replay can carry, for its
    record: with the knobs recorded beside it, what its weeks ran at."""
    return jsonable({k.key: k.default for k in REGISTRY
                     if in_scope(k.key, "retro") and k.default is not None
                     and not callable(k.default)})


def replay_differences(prior: Mapping, knobs: Mapping, *,
                       members: frozenset = BOTH, step: bool = True) -> list:
    """[(knob, the value a replay's weeks ran at, the value `knobs` asks
    for)] where the two differ. Read by value, not by what each record
    names: a default that moved since the replay began (its record keeps the
    defaults of its day) is a difference, and naming the old default is
    not. Knobs that reach none of the replay's `members`, or the Oracle step
    when it is off, are left out unless one side records them; so is the
    donor preset where the record names it (week_extra), which --aux sets
    without a knob: retro_settings.donor_change compares those names; so is
    a setting that did nothing in the replay (_acts)."""
    prior = prior if isinstance(prior, Mapping) else {}
    then = prior.get(DEFAULTS_KEY)
    then = {**DEFAULTS_BEFORE_TABLES,
            **(then if isinstance(then, Mapping) else {})}
    had, want = legacy_settings_knobs(prior), jsonable(knobs)
    named = {"groundhog.aux"} if prior.get("week_extra") else set()

    def now(key):
        default = BY_KEY[key].default
        return (MS.ZERO_ANCHOR_LEGACY if key == MS.ZERO_ANCHOR_KEY
                else None if callable(default) else default)

    def ran(key):
        return _json_value(had.get(key, then.get(key, now(key))))
    out = []
    for k in REGISTRY:
        if k.key in named or not (k.key in had or k.key in want or (
                in_scope(k.key, "retro") and applies(k, members, step))):
            continue
        if not _acts(k.key, ran):
            continue
        a = ran(k.key)
        b = _json_value(want.get(k.key, now(k.key)))
        if a != b:
            out.append((k, a, b))
    return out


def wrap_week_extra(base, name: str, change: Callable[[dict], dict],
                    oracle: str | None = None):
    """A replay's week_extra around another: `change` takes each week's
    dictionary from `base` (None: an empty one) and returns the week's. What
    a season's record reads without a call is declared on it: its name, the
    own-state weighting `base` carries (local_pools), the settings each week
    does (knobs) and which way the Oracle step goes (oracle: "applied",
    "none", or None for a `base` that does not say)."""
    def week_extra(asof, i, vintages):
        return change(dict(base(asof, i, vintages) or {}) if base else {})

    week_extra.__name__ = name
    week_extra.local_pools = getattr(base, "local_pools", None)
    week_extra.knobs = getattr(base, "knobs", None)
    week_extra.oracle = oracle or (getattr(base, "oracle", None) if base
                                   else ORACLE_APPLIED)
    return week_extra


#: knobs a retrospective takes as run_season ARGUMENTS, not week extra
RETRO_ARG_KEYS = frozenset({"pf.particles", "pf.replicates",
                            "run.drop_same_day"})


# --- Stage 3: the Model settings panel (templates/_model_settings.html) --------------

#: (group id, heading, what a change costs) in panel order; the cost is
#: the Methods tab's (its settings table), not the panel's
PANEL_GROUPS = (
    ("data", "Fit window",
     "Which reported weeks the models see. A change refits the Oracle SIHRS."),
    ("fit", "Oracle SIHRS: particle filter",
     "Settings of the fit itself; a change refits every state."),
    ("step", "Oracle SIHRS: Oracle step",
     "Runs after the fit on its samples; a replay reuses its fitted weeks, "
     "a console run fits again."),
    ("groundhog", "Groundhog",
     "The calendar analogue; instant. Its donor settings are independent "
     "of the Oracle step's."),
    ("output", "Output",
     "Applied to the finished forecasts of a console run."),
)
#: the fit group's order: run-class first (what a person changes most)
_FIT_ORDER = ("pf.replicates", "pf.particles", "pf.jitter",
              "pf.initialization", "pf.seed_denominator", "pf.attack_rate",
              "pf.s0", "pf.narrow")


def _group_of(knob: Knob) -> str:
    return ("data" if knob.key.startswith(("run.", "data."))
            else "fit" if knob.stage == "plain" else knob.stage)


def _raw(knob: Knob, v) -> str:
    """A value as the panel's input holds it."""
    if v is None:
        return ""
    if knob.kind == "bool":
        return "1" if v else "0"
    if knob.kind == "range":
        return ", ".join(f"{float(x):g}" for x in v)
    if knob.kind == "float":
        return f"{float(v):g}"
    return str(v)


def _hint(knob: Knob) -> str:
    """The panel's one-line help under a field (shown while the row has
    focus): the help, and a number's range with its unit."""
    if knob.kind in ("int", "float"):
        unit = f" {knob.unit}" if knob.unit else ""
        return f"{knob.help} {knob.range_text()}{unit}."
    return knob.help


def _mark(knob: Knob) -> str:
    """The word a changed row wears beside its label, with the default:
    'changed · default 10,000' (quotes left out: it is a CSS string)."""
    dflt = ("Aug 1" if callable(knob.default)
            else choice_word(knob.key, knob.default) if knob.kind == "choice"
            else _fmt(knob.default))
    return re.sub(r"['\"\\]", "", f"changed · default {dflt}")


#: what a browser's number box holds, and so posts: its text when that is
#: HTML's valid floating-point number, else blank (routes/forecast.py and
#: routes/retro.py read the forms' other number boxes the same way)
_HTML_FLOAT = re.compile(
    r"-?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
#: the start of a text that JavaScript's parseFloat reads as a number
_JS_FLOAT = re.compile(
    r"[+-]?(?:Infinity|(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)")
#: what JavaScript's trim() and parseFloat skip as space. Python's strip()
#: also takes \x1c-\x1f and \x85, and leaves \ufeff
_JS_SPACE = ("\t\n\v\f\r \u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006"
             "\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff")
#: the panel's controls that are no number box (_model_settings.html):
#: selects, the date box and the prior ranges' text box
_NOT_NUMBER_BOX = ("bool", "choice", "date", "range")
#: the donor-weight rows a bare analogue (bank "none") turns off: the page
#: script disables their fields, which then post nothing and count as no
#: change (model_settings.js BARE)
BARE_KEYS = ("groundhog.aux_weight", "groundhog.own_share",
             "groundhog.kernel_sd")


def _js_float(text: str) -> float:
    """JavaScript's parseFloat: the number a text starts with (after its
    leading spaces), NaN when it starts with none."""
    m = _JS_FLOAT.match(text.lstrip(_JS_SPACE))
    return float(m.group(0).replace("Infinity", "inf")) if m else math.nan


def _held(row: Mapping) -> str:
    """What a panel row's control holds as the browser draws it
    (_model_settings.html): a select its value's option, or its first
    option when the value is none of them (on/off is on for "1" alone); a
    number box the value when it is HTML's valid floating-point number,
    else nothing; the date box a valid date, else nothing; a prior
    range's text box the value as it is."""
    kind, val = row["kind"], row["value"]
    if kind == "bool":
        return "1" if val == "1" else "0"
    if kind == "choice":
        offered = [v for v, _ in row["choices"]]
        return val if val in offered else (offered[0] if offered else "")
    if kind == "date":
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", val):
            return ""
        try:
            date.fromisoformat(val)
        except ValueError:
            return ""
        return val
    if kind == "range":
        return val
    return val if _HTML_FLOAT.fullmatch(val) else ""


def _differs(row: Mapping, held: str) -> bool:
    """Whether a control's value is off its default, by the page script's
    rule (model_settings.js isModified): blank is the default; a number box
    compares numbers, so 0.50 is 0.5; a prior range compares its numbers
    one by one, so "0.6,2.5" is "0.6, 2.5" (a part that is no number, or
    another count of parts, is a change); anything else compares text.
    Season start's own default (August 1 of the run's season) never gets
    here: forms._knob_panel leaves that value out (season_auto)."""
    v, d = held.strip(_JS_SPACE), row["default"]
    if not v:
        return False
    if row["kind"] not in _NOT_NUMBER_BOX:
        return _js_float(v) != _js_float(d)
    if row["key"].startswith("pf.prior."):
        a = [_js_float(x) for x in v.split(",")]
        b = [_js_float(x) for x in d.split(",")]
        return len(a) != len(b) or any(x != y for x, y in zip(a, b))
    return v != d


def mark_changed(groups, members=BOTH) -> bool:
    """Mark each row "changed" by the page script's rule (model_settings.js
    update), and say whether any is. A row is changed when its control
    holds a value off its default (_held, _differs), it applies to a member
    the page's model select runs (`members`; the page hides the other
    member's rows), it is no donor weight while the panel's bank holds
    "none" (the page turns those off), and the setting it acts beside
    (NEEDS), where the panel has that, is not at 0. Never a coming-later or
    optional row. Each row also gets "held", what its control holds, trimmed as the
    script trims it. A caller that drops rows (datasets_ui.dataset_panel
    drops the bank) marks again."""
    members = frozenset(members)
    rows = [r for g in groups for r in g["rows"]]
    bank = next((r for r in rows if r["key"] == "groundhog.aux"
                 and not r["later"]), None)
    bare = bank is not None and _held(bank) == "none"
    by = {r["key"]: r for r in rows}

    def idle(key) -> bool:
        need = by.get(NEEDS.get(key))
        return need is not None and not _js_float(
            _held(need).strip(_JS_SPACE) or need["default"]) > 0
    for r in rows:
        held = r["held"] = _held(r).strip(_JS_SPACE)
        r["changed"] = (not (r["later"] or r["optional"])
                        and bool(members & set(r["affects"].split()))
                        and not (bare and r["key"] in BARE_KEYS)
                        and not idle(r["key"])
                        and _differs(r, held))
    return any(r["changed"] for r in rows)


def panel(scope: str, values: Optional[Mapping] = None,
          engine=None, oracle_step: bool = True) -> dict:
    """The Model settings panel, rendered by templates/_model_settings.html.

    `scope` "forecast" or "retro"; `values` {key: raw} the form held (a
    refused submission keeps what was typed); `engine` what the page's
    model select holds when it draws, as members_for reads it (a console
    engine or a member set; the Retrospective's Oracle preset runs both
    members; None: no select, both). `oracle_step`: False for the rows of a
    run without the step, the plain filter's (Methods lists them; no form
    shows them). Knobs with an older field name keep it
    (season_start, weeks_to_drop, drop_same_day, replicates, particles),
    so every earlier poster still works; the rest post as knob.<key>.
    Coming-later knobs are kept out of the template's groups (Methods
    lists them, and LOCKED). A row is "changed" as the page's script
    counts it (mark_changed), so the page as served says what the script
    says before any change; its group opens on it. Each group's "tip"
    says what a change costs (the Methods tab's settings table reads it;
    the panel shows each knob's help as its hint, the rest is on
    Methods)."""
    values = dict(values or {})
    try:
        members = members_for(engine) if engine else BOTH
    except KnobError:                    # no choice the page offers: both
        members = BOTH
    groups = []
    for gid, title, tip in PANEL_GROUPS:
        # decision knobs are asked on the form itself, not in the panel
        ks = [k for k in REGISTRY if _group_of(k) == gid
              and in_scope(k.key, scope) and k.key not in DECISION_KEYS
              and applies(k, BOTH, oracle_step)]
        if gid == "fit":
            rank = {key: i for i, key in enumerate(_FIT_ORDER)}
            ks.sort(key=lambda k: rank.get(k.key, len(rank)))
        rows = []
        for k in ks:
            dflt = "" if callable(k.default) else _raw(k, k.default)
            got = values.get(k.key)
            val = dflt if got is None else str(got)
            later, optional = k.key in LATER, k.key in OPTIONAL_KEYS
            if later:
                val = dflt
            rows.append({
                "key": k.key, "label": k.label, "kind": k.kind,
                "name": FIELD_OF.get(k.key, FORM_PREFIX + k.key),
                "id": "ks-" + k.key.replace(".", "-"),
                "value": val, "default": dflt,
                "placeholder": ("" if callable(k.default)
                                else f"default: {_fmt(k.default)}"),
                "min": k.lo, "max": k.hi,
                "step": "any" if k.kind == "float" else "1",
                "choices": [(str(c), choice_word(k.key, c)
                             + (" (default)" if c == k.default else ""))
                            for c in k.choices],
                "later": later, "optional": optional,
                "affects": " ".join(sorted(k.affects)),
                # of the Oracle step: off with it (Forecast's control)
                "step_only": k.stage == "step",
                "unit": k.unit, "hint": _hint(k), "mark": _mark(k)})
        if rows:
            groups.append({"id": gid, "title": title, "tip": tip,
                           "affects": " ".join(sorted(
                               {m for r in rows for m in r["affects"].split()})),
                           "rows": rows})
    modified = mark_changed(groups, members)
    return {"scope": scope, "groups": groups, "modified": modified,
            "members": tuple(sorted(members)),
            "locked": [{"key": l.key, "value": _fmt(l.value)
                        if not isinstance(l.value, tuple)
                        else ", ".join(map(str, l.value)),
                        "why": l.why} for l in LOCKED],
            "override": scope == "forecast",
            "suffix": MODIFIED_SUFFIX}


def retro_week_extra(base, nd: Mapping):
    """Wrap a retro week_extra callable so each week's extra carries the
    knobs that travel in extra (not RETRO_ARG_KEYS, which are run_season
    arguments), renamed '<base>+knobs@<digest>'; `base` itself when none
    is set, so a shipped replay's recorded name is unchanged."""
    snap = {k: v for k, v in nd.items() if k not in RETRO_ARG_KEYS}
    if not snap:
        return base

    week_extra = wrap_week_extra(
        base, f"{getattr(base, '__name__', 'custom')}"
              f"+knobs@{digest(jsonable(snap))}",
        lambda d: write_extra(snap, d, retro=True))
    week_extra.knobs = jsonable(snap)
    return week_extra

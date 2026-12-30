"""SHIPPED (the Groundhog): the calendar-analogue engine; instant,
pure-python, returns QUANTILES per horizon.

Wraps flubnf.analogue at its DEFAULT_BANDWIDTH and default donor pool, never
restated here, so the engine cannot disagree with the library.

  * bare analogue: `spec.extra` without `aux_pools` (RESEARCH now; the
    member every sealed number was scored with, output unchanged).
  * GROUNDHOG: the shipped auxiliary bank spliced in (SHIPPED_AUX,
    shipped_aux_pools()).

run(spec) never reads SHIPPED_AUX itself: the console and retrospective put
the shipped pools into the spec.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))

from flubnf import analogue as AN                     # noqa: E402
from flubnf.quantiles import FLUSIGHT_QUANTILES as QL # noqa: E402
from app.core.data import (LOCATIONS, spec_locations,  # noqa: E402
                           spec_source, vintage_path)
from app.core import missing as MS                    # noqa: E402


def completeness_args(spec, fips: str, anchor_date, newest_date) -> tuple:
    """(completeness, widen_log_sd) for one state, or (None, None).

    RESEARCH, DORMANT: no shipped configuration sets these keys; both
    pre-registered completeness corrections were killed
    (docs/archive/RELEASE-1.0.md). spec.extra["analogue_completeness"]
    ({fips: c}) and ["analogue_widen_log_sd"] apply ONLY when the anchor is
    the vintage's newest week; older anchors are already near settled.
    """
    extra = getattr(spec, "extra", None) or {}
    # reporting mode "both" (see pf.prepare): the lag-0 factor divides a
    # newest-week anchor; no widening.
    rep = extra.get("reporting") or {}
    if str(rep.get("mode") or "") == "both":
        if anchor_date != newest_date:
            return None, None
        from app.core import completeness as _comp
        fac = _comp.factors_cached(spec.forecast_date, spec.season_start)
        return float(fac["factors"][0]), None
    cmap = extra.get("analogue_completeness") or {}
    c = cmap.get(fips)
    if c is None or anchor_date != newest_date:
        return None, None
    sig = extra.get("analogue_widen_log_sd") or None
    return float(c), (float(sig) if sig else None)


_AUX_BANK_CACHE: dict = {}


def load_aux_bank(path: str) -> dict:
    """Read an auxiliary donor bank: JSON of "location|YYYY-MM-DD" -> value.

    Keys become (location, datetime.date), as donor_ratios reads them; they
    need not match the admissions bank's locations. A relative path resolves
    against the repo root (committed banks go through flubnf.bank.read). A
    missing or empty file raises: an empty pool would silently be the
    single-pool forecast under a spliced label.
    """
    import json
    from datetime import date as _date

    fp = Path(path)
    if not fp.is_absolute():
        fp = REPO / fp
    key = (str(fp), fp.stat().st_mtime_ns if fp.exists() else None)
    hit = _AUX_BANK_CACHE.get(key)
    if hit is not None:
        return hit
    if not fp.exists():
        raise FileNotFoundError(
            f"auxiliary donor bank not found: {fp}. A pool's 'bank' entry in "
            f"spec.extra['aux_pools'] must name a readable JSON file; use "
            f"'committed': True for the banks carried in data/banks/.")
    raw = json.load(open(fp, encoding="utf-8"))
    bank = {}
    for k, v in raw.items():
        loc, _, ds = k.partition("|")
        if not ds:
            raise ValueError(
                f"auxiliary bank key {k!r} is not 'location|YYYY-MM-DD'")
        y, m, d = (int(x) for x in ds.split("-"))
        val = float(v)
        if val > 0:
            bank[(loc, _date(y, m, d))] = val
    if not bank:
        raise ValueError(f"auxiliary donor bank {fp} holds no positive values")
    _AUX_BANK_CACHE[key] = bank
    return bank


#: Auxiliary streams the engine can splice; any other name is refused.
AUX_STREAMS = ("iliplus", "flusurv")

#: Named pool configurations; the name (plus bank digests) is what retro
#: records in run_meta.json. All read the COMMITTED banks (data/banks/, never
#: a live fetch). "flusurv" is the shipped arm (SHIPPED_AUX; selected in prereg
#: ea72d194af8318a5 C1: equal skill, better calibration, less donor-season
#: sensitivity); "iliplus" the arm it replaced; "both" a hedge. The ILI+
#: snapshot is latest-issue, measured equivalent to vintage-true (prereg
#: 08e03ca7e8ffcfce); FluSurv-NET has no revision history.
AUX_PRESETS: dict = {
    "flusurv": ({"stream": "flusurv", "weight": 0.5, "committed": True},),
    "iliplus": ({"stream": "iliplus", "weight": 0.5, "committed": True},),
    "both": ({"stream": "iliplus", "weight": 0.25, "committed": True},
             {"stream": "flusurv", "weight": 0.25, "committed": True}),
}


#: The shipped auxiliary configuration (prereg fd4a6f0e9893df22: relWIS 0.6664
#: vs bare 0.7711 on 15,340 cells). Changing it is the lead's decision: every
#: published Groundhog number names this preset and its bank digests.
SHIPPED_AUX = "flusurv"


def shipped_aux_pools() -> list:
    """`spec.extra["aux_pools"]` for the shipped Groundhog. Raises on a
    missing bank or digest mismatch, before the first fit."""
    return aux_preset(SHIPPED_AUX)(None, 0, None)["aux_pools"]


def shipped_aux_label() -> str:
    """The shipped configuration's recorded name, e.g. 'flusurv+flusurv@06eff6a7'."""
    return aux_preset(SHIPPED_AUX).__name__.split(":", 1)[1]


def bare_analogue(asof=None, i=None, vintages=None) -> dict:
    """`week_extra` for the analogue WITHOUT auxiliary donors (RESEARCH; the
    sealed-record member). Named so run_meta.json says which was run."""
    return {}


bare_analogue.oracle = "applied"        # declared, as aux_preset's below


def aux_preset(name: str):
    """A `week_extra` callable for retro.run_season, by preset name; its
    __name__ is what run_meta.json records. An unknown name raises."""
    if name not in AUX_PRESETS:
        raise ValueError(
            f"unknown auxiliary preset {name!r}; known: "
            f"{sorted(AUX_PRESETS)}")
    pools = [dict(p) for p in AUX_PRESETS[name]]

    # Bank digests go into the NAME (run_meta.json outlives the pruned week
    # manifests) so a run says which donors it used. Resolved here, so a
    # bad bank fails before the first fit.
    from flubnf import bank as _bankmod
    stamp = []
    for pool in pools:
        if pool.get("committed"):
            _b, _m = _bankmod.read(pool["stream"])
            stamp.append(f"{pool['stream']}@{_m['digest'][:8]}")
    tag = ("+" + ",".join(stamp)) if stamp else ""

    def _extra(asof, i, vintages):
        # the Groundhog's shipped form rides with its auxiliary pools, so a
        # replay's record says what ran (an absent key is the pooled form)
        return {"aux_pools": [dict(p) for p in pools],
                "local_pools": shipped_local_pools()}

    _extra.__name__ = f"aux_preset:{name}{tag}"
    _extra.local_pools = shipped_local_pools()     # what it carries, declared
    _extra.oracle = "applied"                      # and asks of the Oracle step
    _extra.__doc__ = f"spec.extra for the {name!r} auxiliary configuration."
    return _extra



def _built_aux_bank(spec, stream: str, build) -> dict:
    """Build an auxiliary bank from its source (RESEARCH; `build` dict keys):

      iliplus   first_season (default "2016-08-01"), vintage (default True =
                as published at the forecast date; False = latest issue),
                regions, locations_csv, cache_dir, nrevss_cache_dir
      flusurv   first_epiweek, locations, cache_dir. No vintage option:
                Delphi keeps no revision history for it.

    Raw responses are cached under app/state.
    """
    if not isinstance(build, dict):
        raise ValueError(
            f"aux pool {stream!r}: 'build' must be a dict, got "
            f"{type(build).__name__}")
    if stream == "iliplus":
        from flubnf import iliplus
        vintage = bool(build.get("vintage", True))
        aux = iliplus.build_bank(
            build.get("first_season", "2016-08-01"),
            str(spec.forecast_date) if vintage else None,
            regions=build.get("regions"),
            locations_csv=build.get("locations_csv"),
            cache_dir=build.get("cache_dir"),
            nrevss_cache_dir=build.get("nrevss_cache_dir"),
        )
    elif stream == "flusurv":
        from flubnf import flusurv
        if "vintage" in build:
            raise ValueError(
                "aux pool 'flusurv': there is no vintage option. Delphi "
                "serves this endpoint with no revision history, so a "
                "vintage-true fetch is not available and asking for one "
                "would be silently ignored.")
        aux = flusurv.build_bank(
            int(build.get("first_epiweek", flusurv.FIRST_EPIWEEK)),
            locations=build.get("locations"),
            cache_dir=build.get("cache_dir"),
        )
    else:                                                # pragma: no cover
        raise ValueError(f"unknown aux stream {stream!r}")
    if not aux:
        raise ValueError(
            f"the {stream!r} bank built for {spec.forecast_date} is empty. A "
            f"spliced run with an empty auxiliary pool would silently be the "
            f"single-pool forecast while still being labelled spliced.")
    return aux


def _one_pool(spec, bank, cfg):
    """One `flubnf.analogue.AuxPool` from one entry of spec.extra['aux_pools'].

    Keys: stream (AUX_STREAMS), weight, and exactly one of committed, bank
    (a prebuilt path) or build (source arguments). Optional: shrink ("auto"
    fits sd(admissions)/sd(stream) on strictly prior shared seasons; a
    number; None = no rescale), exclude_seasons (default: the registry's),
    bandwidth. An unfittable "auto" shrink RAISES rather than silently
    running unscaled.
    """
    if not isinstance(cfg, dict):
        raise ValueError(
            f"each entry of spec.extra['aux_pools'] must be a dict, got "
            f"{type(cfg).__name__}")
    stream = cfg.get("stream")
    if stream not in AUX_STREAMS:
        raise ValueError(
            f"aux pool 'stream' must be one of {AUX_STREAMS}, got "
            f"{stream!r}")
    if "weight" not in cfg:
        raise ValueError(f"aux pool {stream!r} requires a 'weight'")
    # Presence, not truthiness: build={} means "all defaults".
    has_path, has_build = "bank" in cfg, "build" in cfg
    has_committed = "committed" in cfg
    if sum((has_path, has_build, has_committed)) != 1:
        raise ValueError(
            f"aux pool {stream!r} needs exactly one of 'committed' (the "
            f"donor bank carried in this repository), 'bank' (a path to a "
            f"prebuilt one) or 'build' (source arguments); got "
            + (f"{sum((has_path, has_build, has_committed))} of them"
               if (has_path or has_build or has_committed) else "none"))
    if has_committed:
        # The shipped path: versioned with the code (no network needed);
        # bank.read RAISES on a manifest digest mismatch.
        from flubnf import bank as _bankmod
        aux, _man = _bankmod.read(stream)
    else:
        aux = (load_aux_bank(str(cfg["bank"])) if has_path
               else _built_aux_bank(spec, stream, cfg["build"]))
    excl = cfg.get("exclude_seasons")
    excl = (tuple(sorted(AN.EXCLUDED_DONOR_SEASONS)) if excl is None
            else tuple(sorted(int(x) for x in excl)))
    AN.resolve_donor_exclusions(excl)          # loud, before anything is fit
    shrink = cfg.get("shrink", "auto")
    if isinstance(shrink, str):
        if shrink != "auto":
            raise ValueError(
                f"aux pool {stream!r}: 'shrink' must be 'auto', a number or "
                f"None, got {shrink!r}")
        # The shrink belongs to the run's target season, so it uses the
        # untrimmed forecast date (a string on the retro path).
        ts = AN.season_of(pd.Timestamp(spec.forecast_date).date())
        shrink = AN.fit_log_ratio_shrink(bank, aux, ts, exclude_seasons=excl)
        if shrink is None:
            raise ValueError(
                f"aux pool {stream!r}: shrink could not be fitted for target "
                f"season {ts}: no shared prior season with enough ratios. "
                f"Set an explicit 'shrink', or do not splice this season.")
    return AN.AuxPool(
        bank=aux,
        weight=float(cfg["weight"]),
        shrink=(None if shrink is None else float(shrink)),
        exclude_seasons=excl,
        bandwidth=(None if cfg.get("bandwidth") is None
                   else int(cfg["bandwidth"])),
        label=stream,
    )


def splice_args(spec, bank):
    """`flubnf.analogue.DonorSplice` from `spec.extra['aux_pools']` (a list
    of _one_pool configs), or None when the key is absent or False (the bare
    analogue, byte-identical to the historical path). An empty list raises:
    the caller meant to splice.
    """
    extra = getattr(spec, "extra", None) or {}
    cfg = extra.get("aux_pools")
    if cfg is None or cfg is False:
        return None
    if not isinstance(cfg, (list, tuple)):
        raise ValueError(
            f"spec.extra['aux_pools'] must be a list of pool configs, got "
            f"{type(cfg).__name__}")
    if not cfg:
        raise ValueError(
            "spec.extra['aux_pools'] is empty. Remove the key to run the "
            "single-pool analogue; an empty list would label a run spliced "
            "that was not.")
    pools = tuple(_one_pool(spec, bank, c) for c in cfg)
    total = sum(p.weight for p in pools)
    if total > 1.0 + 1e-12:
        raise ValueError(
            f"aux pool weights sum to {total}, leaving the admissions pool a "
            f"negative weight; they must sum to at most 1")
    return AN.DonorSplice(pools=pools)


#: HHS regions by state abbreviation (the Groundhog's "region" for
#: LocalPooling.region_share); PR with region 2, DC with region 3
HHS_REGION = {
    1: ("CT", "ME", "MA", "NH", "RI", "VT"),
    2: ("NJ", "NY", "PR"),
    3: ("DE", "DC", "MD", "PA", "VA", "WV"),
    4: ("AL", "FL", "GA", "KY", "MS", "NC", "SC", "TN"),
    5: ("IL", "IN", "MI", "MN", "OH", "WI"),
    6: ("AR", "LA", "NM", "OK", "TX"),
    7: ("IA", "KS", "MO", "NE"),
    8: ("CO", "MT", "ND", "SD", "UT", "WY"),
    9: ("AZ", "CA", "HI", "NV"),
    10: ("AK", "ID", "OR", "WA"),
}
_ABBR_REGION = {a: r for r, abbrs in HHS_REGION.items() for a in abbrs}

#: FluSurv-NET site codes (data/banks/flusurv.json) that are a state's own;
#: every other state's code is its lowercase abbreviation, present or not
_FLUSURV_SITES = {"NY": ("ny_albany", "ny_rochester")}


#: the shipped Groundhog's local pooling: the jurisdiction's own past weeks
#: at half the admissions-pool weight (prereg c66c50adc20bdf84, since
#: 2026-10-15) and, inside each half, donor weeks weighted by how close their
#: own count is to the jurisdiction's newest (the size-matched kernel with
#: its effective-donor guard, prereg 0815e4709ab06b2f and 28f0f33d6ea7e232,
#: since 2026-10-23)
SHIPPED_LOCAL_POOLS = {"own_share": AN.SHIPPED_OWN_SHARE,
                       "anchor_weight": AN.SHIPPED_ANCHOR_WEIGHT,
                       "kernel_sd": AN.SHIPPED_KERNEL_SD,
                       "ess_floor": AN.SHIPPED_ESS_FLOOR}
#: forms that shipped before the current one, newest first, each with the
#: date it stopped being the default: a record carrying one ran the
#: shipped Groundhog of its day (not research). The pooled form (no
#: local_pools key, before 2026-10-15) is the record's absence of the key.
#: Written out, never the constants above: when one of those moves, the form
#: it leaves goes first here, or the runs that recorded it read as research.
EARLIER_SHIPPED_LOCAL_POOLS = (
    ({"own_share": 0.5}, "2026-10-23"),
)


def shipped_forms() -> list:
    """Every local pooling that shipped, the current one first."""
    return [SHIPPED_LOCAL_POOLS, *(f for f, _until
                                   in EARLIER_SHIPPED_LOCAL_POOLS)]


def shipped_local_pools() -> dict:
    """`spec.extra["local_pools"]` for the shipped Groundhog, the value the
    console's run record and the replay presets carry (as aux_pools is
    carried): the record says what ran, and an absent key is the pooled
    form every record before 2026-10-15 ran."""
    return dict(SHIPPED_LOCAL_POOLS)


def effective_local_pools(extra, *, dataset: bool = False):
    """The local-pool configuration a run uses, as a dict with its zero or
    off entries dropped, or None for the pooled form. `extra['local_pools']`
    says it (None or False: the pooled form; absent: the pooled form too,
    every record before 2026-10-15); the `groundhog.own_share` knob, when
    recorded, sets the own share. `dataset` is accepted for the callers
    that know it and changes nothing: a dataset run carries the key only
    when it asked for the weighting."""
    extra = extra if isinstance(extra, dict) else {}
    cfg = extra.get("local_pools")
    if cfg is None or cfg is False:
        cfg = None
    elif not isinstance(cfg, dict):
        raise ValueError(
            f"spec.extra['local_pools'] must be a dict, got "
            f"{type(cfg).__name__}")
    else:
        unknown = set(cfg) - {"own_share", "region_share", "own_site",
                              "anchor_floor", "anchor_weight", "kernel_sd",
                              "ess_floor", "winsor_q", "repair_spikes",
                              "exclude_weeks", "stage_sd", "trend_sd",
                              "stage_side"}
        if unknown:
            raise ValueError(f"local_pools: unknown keys {sorted(unknown)}")
    knob = (extra.get("knobs") or {}).get("groundhog.own_share")
    if knob is not None:
        cfg = {**(cfg or {}), "own_share": float(knob)}
    ksd = (extra.get("knobs") or {}).get("groundhog.kernel_sd")
    if ksd is not None:
        # the size-matched kernel's width; 0 turns the kernel (and its
        # guard) off, the form before 2026-10-23
        cfg = {k: v for k, v in (cfg or {}).items()
               if k not in ("anchor_weight", "kernel_sd", "ess_floor")}
        if float(ksd) > 0:
            cfg.update({"anchor_weight": "kernel", "kernel_sd": float(ksd),
                        "ess_floor": AN.SHIPPED_ESS_FLOOR})
    # RESEARCH (the base screen): the stage and trend weights' widths, 0 off
    for name in ("stage_sd", "trend_sd"):
        got = (extra.get("knobs") or {}).get(f"groundhog.{name}")
        if got is not None:
            cfg = {**(cfg or {}), name: float(got)}
    # RESEARCH (the level screen): which donors the stage weight reaches
    side = (extra.get("knobs") or {}).get("groundhog.stage_side")
    if side is not None:
        cfg = {**(cfg or {}), "stage_side": str(side)}
    if cfg is None:
        return None
    out = {}
    if float(cfg.get("own_share", 0) or 0) > 0:
        out["own_share"] = float(cfg["own_share"])
    if float(cfg.get("region_share", 0) or 0) > 0:
        out["region_share"] = float(cfg["region_share"])
    if cfg.get("own_site"):
        out["own_site"] = True
    # the admissions pool by donor count (prereg 0815e4709ab06b2f; the
    # kernel and its guard shipped 2026-10-23, the rest research)
    if float(cfg.get("anchor_floor", 0) or 0) > 0:
        out["anchor_floor"] = float(cfg["anchor_floor"])
    aw = str(cfg.get("anchor_weight") or "none")
    if aw not in AN.ANCHOR_WEIGHTS:
        raise ValueError(f"local_pools: anchor_weight must be one of "
                         f"{AN.ANCHOR_WEIGHTS}, got {aw!r}")
    if aw != "none":
        out["anchor_weight"] = aw
        if aw == "kernel":
            # read literally: a width of 0 is refused by LocalPooling, never
            # quietly turned into the default
            out["kernel_sd"] = (float(cfg["kernel_sd"]) if "kernel_sd" in cfg
                                and cfg["kernel_sd"] is not None else 1.0)
        if float(cfg.get("ess_floor", 0) or 0) > 0:
            out["ess_floor"] = float(cfg["ess_floor"])
    # RESEARCH (prereg 28f0f33d6ea7e232): cells that must not define a tail
    if float(cfg.get("winsor_q", 0) or 0) > 0:
        out["winsor_q"] = float(cfg["winsor_q"])
    if cfg.get("repair_spikes"):
        out["repair_spikes"] = True
    if cfg.get("exclude_weeks"):
        out["exclude_weeks"] = [[str(a)[:10], str(b)[:10]]
                                for a, b in cfg["exclude_weeks"]]
    for name in ("stage_sd", "trend_sd"):
        if float(cfg.get(name, 0) or 0) > 0:
            out[name] = float(cfg[name])
    side = str(cfg.get("stage_side") or AN.SHIPPED_STAGE_SIDE)
    if side not in AN.STAGE_SIDES:
        raise ValueError(f"local_pools: stage_side must be one of "
                         f"{AN.STAGE_SIDES}, got {side!r}")
    # kept only where it acts: a stage weight on, and not the shipped side
    if side != AN.SHIPPED_STAGE_SIDE and "stage_sd" in out:
        out["stage_side"] = side
    return out or None                  # nothing weighted: the pooled form


def local_args(spec, *, dataset: bool = False, locations_csv=None):
    """`flubnf.analogue.LocalPooling` for a run (effective_local_pools), or
    None for the pooled form. Keys own_share, region_share (defaults 0) and
    own_site (default False); regions are HHS regions and own sites the
    state's FluSurv-NET codes, both keyed by FIPS like the admissions bank.
    `locations_csv` is the table the run walks (default: the hub's)."""
    extra = getattr(spec, "extra", None) or {}
    cfg = effective_local_pools(extra, dataset=dataset)
    if cfg is None:
        return None
    # keyed by FIPS code, the admissions bank's own location key (_walk
    # builds the bank from the vintage's zero-filled `location` column).
    # Own-state weighting needs only the FIPS codes; the HHS region and the
    # FluSurv-NET site codes need the table's `abbreviation` column, which
    # a reduced table (a test fixture, a dataset) may not carry: such a
    # location simply has no region and no own site
    locs = pd.read_csv(LOCATIONS if locations_csv is None else locations_csv,
                       dtype=str)
    abbrs = (locs.abbreviation if "abbreviation" in locs.columns
             else pd.Series([None] * len(locs), index=locs.index))
    region_of, aux_sites = {}, {}
    for fips, abbr in zip(locs.location.str.zfill(2), abbrs):
        if fips == "US" or abbr == "US":
            continue
        if abbr in _ABBR_REGION:
            region_of[fips] = _ABBR_REGION[abbr]
        aux_sites[fips] = (_FLUSURV_SITES.get(abbr, (abbr.lower(),))
                           if isinstance(abbr, str) and abbr else ())
    return AN.LocalPooling(
        own_share=float(cfg.get("own_share", 0.0)),
        region_share=float(cfg.get("region_share", 0.0)),
        own_site=bool(cfg.get("own_site", False)),
        anchor_floor=float(cfg.get("anchor_floor", 0.0) or 0.0),
        anchor_weight=str(cfg.get("anchor_weight") or "none"),
        kernel_sd=(float(cfg["kernel_sd"]) if "kernel_sd" in cfg
                   and cfg["kernel_sd"] is not None else 1.0),
        ess_floor=float(cfg.get("ess_floor", 0.0) or 0.0),
        winsor_q=float(cfg.get("winsor_q", 0.0) or 0.0),
        repair_spikes=bool(cfg.get("repair_spikes", False)),
        exclude_weeks=tuple(tuple(w) for w in cfg.get("exclude_weeks", ())),
        stage_sd=float(cfg.get("stage_sd", 0.0) or 0.0),
        trend_sd=float(cfg.get("trend_sd", 0.0) or 0.0),
        stage_side=str(cfg.get("stage_side") or AN.SHIPPED_STAGE_SIDE),
        region_of=region_of, aux_sites=aux_sites)


#: research keys that read the hub's own completeness factors: refused on a
#: custom dataset (they describe FluSight's reporting, not the upload's)
HUB_ONLY_KEYS = ("reporting", "analogue_completeness", "analogue_widen_log_sd")


def _source(spec) -> tuple:
    """(truth csv, locations csv, exclude kwargs) for one run: the hub's
    vintage and locations table, or a custom dataset's (extra["dataset"],
    app/core/datasets.py). The hub branch is today's expressions verbatim;
    only a dataset run passes `exclude_seasons` (default (): the flu
    donor-season registry describes the US NHSN calendar, not the upload)."""
    from app.core import datasets as _ds
    ds = _ds.from_spec(spec)
    if ds is None:
        # the dated vintage, or the live target file for a real-time run
        # (app.core.data.observed_source, the one resolver)
        return (spec_source(spec, archive=vintage_path)[0],
                spec_locations(spec, LOCATIONS), {})
    extra = getattr(spec, "extra", None) or {}
    bad = [k for k in HUB_ONLY_KEYS if extra.get(k)]
    if bad:
        raise ValueError(
            f"{', '.join(bad)}: these read FluSight's own completeness "
            f"factors and cannot run on the custom dataset {ds.name!r}")
    MS.refuse_on_dataset(extra, ds.name)
    excl = tuple(sorted(int(x) for x in extra.get("donor_exclusions", ())))
    return (ds.truth_path(spec.forecast_date), ds.locations_csv,
            {"exclude_seasons": excl})


#: the most weeks the anchor may sit before the as-of beyond the requested
#: trims; an older anchor is stale and the location abstains
MAX_ANCHOR_LAG = 2


def _target_of(t, g, locs, fips: str, anchor: float, anchor_date, spec) -> dict:
    """RESEARCH (the base screen): forecast()'s `target` for one location.
    expected_total: the stage rule's expected season total, the median
    per-capita total of the completed past seasons in this vintage
    (flubnf.sihrs_priors.expected_total_per_capita) times the population;
    trend: ln(anchor / the count TREND_WEEKS weeks before it) / TREND_WEEKS.
    Either is None when it cannot be read (no population or completed
    season; no positive count that week)."""
    import math
    from flubnf import sihrs_priors as SP
    out = {"expected_total": None, "trend": None}
    pop = None
    if "population" in locs.columns:
        got = pd.to_numeric(locs.loc[locs.location.str.zfill(2) == fips,
                                     "population"], errors="coerce").dropna()
        if len(got) and float(got.iloc[0]) > 0:
            pop = int(float(got.iloc[0]))
    if pop is not None:
        tt = t[["location", "date", "value"]].copy()
        tt["value"] = pd.to_numeric(tt["value"], errors="coerce")
        pc, _rec = SP.expected_total_per_capita(
            tt, fips, pop, str(spec.season_start)[:10],
            str(spec.forecast_date)[:10])
        if pc is not None and math.isfinite(pc) and pc > 0:
            out["expected_total"] = float(pc) * pop
    back = pd.Timestamp(anchor_date) - pd.Timedelta(days=7 * AN.TREND_WEEKS)
    prev = pd.to_numeric(g.loc[g.date == back, "value"], errors="coerce").dropna()
    if (len(prev) and float(prev.iloc[0]) > 0 and anchor is not None
            and math.isfinite(anchor) and anchor > 0):
        out["trend"] = math.log(float(anchor) / float(prev.iloc[0])) / AN.TREND_WEEKS
    return out


def _walk(spec, notes: dict | None = None, flags: list | None = None,
          tails: dict | None = None):
    """Per location, what the Groundhog forecasts from: yields (loc,
    anchor, anchor_date, lag, forecast), where `lag` is the weeks between
    the anchor and the as-of week and `forecast(h)` is the quantile dict h
    PHYSICAL weeks past the as-of week (the donor ratio spans h + lag weeks
    from the anchor), or None when the donors abstain. One walk for run()
    and nowcast(). `forecast` takes `anchor`, `window_ref` (a date) and
    `lag` as keywords too: the zero-anchor rules (run) forecast from
    another week of the same series.

    `notes`, when given, receives location -> reason for every location
    whose anchor is not the week the trims ask for (a trailing unreported
    week moved it back, or it abstained), or whose set-aside from the
    Forecast tab no longer matched the data. `flags`, when given, receives
    one row per newest week a missing-data rule or a per-state choice
    treated as unreported ({location, week, value, rule}). `tails`, when
    given, receives location -> the newest kept weeks as (ISO date, value)
    pairs, newest last (the zero-anchor rules read them)."""
    v, loc_csv, src_kw = _source(spec)
    t = pd.read_csv(v, dtype={"location": str})
    t["location"] = t["location"].str.zfill(2)
    t["date"] = pd.to_datetime(t["date"])
    t = t[t.date <= pd.Timestamp(spec.forecast_date)]     # vintage honesty
    bank = AN.build_bank(t.itertuples())
    newest = t.date.max()                                  # current report week

    # every cell as written: "NA" is a location's name, not a blank
    locs = pd.read_csv(loc_csv, dtype=str, keep_default_na=False)
    name2fips = dict(zip(locs.location_name, locs.location))

    T = pd.Timestamp(spec.forecast_date)
    # Trims (weeks_to_drop + the optional same-day rule) move the ANCHOR
    # back as they move the PF's fit origin; ratios span h + k weeks so each
    # labelled horizon still lands on as-of + 7h.
    k_user = int(getattr(spec, "weeks_to_drop", 0) or 0)
    drop_same = bool(getattr(spec, "drop_same_day", False))
    # built once per run (independent of location); None = single pool
    splice = splice_args(spec, bank)
    # the Groundhog's own-state weighting, as the run's record asks for it
    # (the console and the presets record the shipped form); None is the
    # pooled form, every record before 2026-10-15
    local = local_args(spec, dataset=bool(src_kw), locations_csv=loc_csv)
    if local is not None and not ({k[0] for k in bank} & set(local.aux_sites)):
        raise ValueError(
            "local_pools: the donor bank's location keys share nothing with "
            "the region map (FIPS codes expected); own-location weights "
            "would silently never apply")
    # the donor-window knob (app/core/knobs.py), passed only when a run
    # records one: the shipped call is unchanged
    bw = ((getattr(spec, "extra", None) or {}).get("knobs") or {}).get(
        "groundhog.bandwidth")
    bw_kw = {} if bw is None else {"bandwidth": int(bw)}
    bw_kw.update(src_kw)                     # empty on the hub path
    # the pooled form's donor ratios, one bank scan per selection for the
    # whole run instead of one per location and horizon (the local form
    # keeps its own on `local`); same forecasts, built and dropped per run.
    # A memo hit is matched on the bank object, not on what it holds, so
    # nothing in a run changes `bank` (or a splice pool's) in place once
    # built (flubnf/analogue._memoised;
    # tests/test_calendar_and_memo_contracts.py)
    memo: dict = {}
    extra = getattr(spec, "extra", None)
    for loc in spec.locations:
        # this location's rules: the run-wide ones, plus its own choice
        # from the Forecast tab (app/core/missing.py rules_for); {} shipped
        rules = MS.rules_for(extra, loc, "analogue")
        fips = name2fips.get(loc)
        if fips is None:
            continue
        g = t[t.location == fips].sort_values("date")
        vals = pd.to_numeric(g.value, errors="coerce").dropna()
        auto = 1 if (drop_same and len(vals)
                     and g.date.loc[vals.index[-1]] == T) else 0
        k = k_user + auto
        if k:
            vals = vals.iloc[:-k] if len(vals) > k else vals.iloc[0:0]
        # optional missing-data rules (app/core/missing.py, off by default)
        # and a state set aside on the Forecast tab: flagged newest weeks
        # leave like weeks_to_drop, horizons as-of-aligned. A set-aside is
        # matched by date and value against the data read; when the data
        # moved since, nothing is trimmed and the note says so
        fl, na = ([], "")
        if rules:
            wk = [str(d)[:10] for d in g.date.loc[vals.index]]
            fl, na = MS.trim_flags(wk, vals.to_numpy(), rules)
        if na and notes is not None:
            notes[loc] = na
        if fl:
            if flags is not None:
                flags.extend({"location": loc, "rule": why,
                              "week": str(g.date.loc[vals.index[i]])[:10],
                              "value": float(vals.iloc[i])} for i, why in fl)
            vals = vals.iloc[:-len(fl)]
            k += len(fl)
        if not len(vals):
            continue                                       # gap: engine skips, report shows it
        if tails is not None:
            keep = vals.iloc[-MS.ZERO_ANCHOR_WEEKS:]
            tails[loc] = [(str(g.date.loc[i])[:10], float(v))
                          for i, v in zip(keep.index, keep)]
        anchor = float(vals.iloc[-1])
        anchor_date = g.date.loc[vals.index[-1]]
        # the ANCHOR's own date drives the donor window and the horizons: a
        # trailing unreported week (NaN, dropped above) moves the anchor
        # back a week the trims did not ask for, and a window taken from
        # T - 7k would then pair it with the wrong week (one week of
        # look-ahead is worth ~0.18 relWIS, flubnf/analogue.py)
        lag = int((T - anchor_date).days // 7)
        if lag > k:
            if lag - k > MAX_ANCHOR_LAG:
                if notes is not None:
                    notes[loc] = (f"abstained: newest reported week "
                                  f"{anchor_date.date()} is {lag} weeks "
                                  f"before the as-of")
                continue
            if notes is not None and not str(notes.get(loc, "")).startswith(
                    MS.NOT_APPLIED_NOTE):
                notes[loc] = (f"anchored on {anchor_date.date()}: "
                              f"{lag - k} newer week(s) unreported")
        window_ref = anchor_date.date()
        c, sig = completeness_args(spec, fips, anchor_date, newest)

        # the bank is keyed by FIPS, so the location is passed as FIPS
        local_kw = {} if local is None else {"local": local, "location": fips}
        if local is not None and (local.stage_sd > 0 or local.trend_sd > 0):
            # RESEARCH (the base screen): what the stage and trend weights
            # read of this location, from the same vintage
            local_kw["target"] = _target_of(t, g, locs, fips, anchor,
                                            anchor_date, spec)

        def forecast(h, anchor=anchor, window_ref=window_ref, lag=lag, c=c,
                     sig=sig, local_kw=local_kw):
            # (a research `target` in local_kw describes the walk's anchor;
            # the stage reads whichever anchor this call passes)
            # default donor pool = the registered exclusions; never restated
            return AN.forecast(anchor, window_ref, h + lag, bank, QL,
                               completeness=c, widen_log_sd=sig,
                               splice=splice, memo=memo, **bw_kw, **local_kw)
        yield loc, anchor, anchor_date, lag, forecast


def _poisson_quantiles(lam: float) -> dict:
    """{level: Poisson(lam) quantile}: the zero-anchor rules' fallback when
    there is no positive count to scale (app/core/floor.py's quantile)."""
    from app.core.floor import _pois_ppf
    return {float(L): float(_pois_ppf(float(L), lam)) for L in QL}


def _zero_anchor_lam(tail: list) -> float:
    """The Poisson rate over the newest weeks: clip(mean, ZERO_ANCHOR_LAM)."""
    lo, hi = MS.ZERO_ANCHOR_LAM
    vals = [v for _, v in tail] or [0.0]
    return float(min(max(sum(vals) / len(vals), lo), hi))


def zero_anchor(rule: str, tail: list, anchor_date, lag: int, forecast):
    """The Groundhog's forecast for a location whose anchor reads 0, under
    one zero-anchor rule (app/core/missing.py ZERO_ANCHOR_RULES): ({hub
    horizon: {level: value}}, note), or ({}, "") when it abstains.

    `tail`: the newest kept weeks as (ISO date, value), newest last, the
    anchor week last; `forecast(h, anchor=, window_ref=, lag=)` is the
    walk's closure for this location.

      level   anchor = the mean of the tail (zeros included) at the anchor
              week's own date; all zero: Poisson(clip(mean, 0.35, 5))
      extend  anchor = the newest positive week at its own date, the ratio
              spanning the zeros too, when 1 or 2 weeks read 0 (MAX_CARRY);
              longer runs: the same Poisson quantiles
      blend   level and extend averaged level by level
    """
    when = pd.Timestamp(anchor_date).date()
    vals = [v for _, v in tail]
    if rule == "abstain" or not vals:
        return {}, ""
    lam = _zero_anchor_lam(tail)
    pois = {str(h - 1): _poisson_quantiles(lam) for h in (1, 2, 3, 4)}

    def _level():
        m = sum(vals) / len(vals)
        if m <= 0:
            return pois, (f"{MS.ZERO_ANCHOR_NOTE} level: newest week {when} "
                          f"reads 0; all {len(vals)} newest weeks read 0, "
                          f"Poisson({lam:g})")
        qs = {}
        for h in (1, 2, 3, 4):
            q = forecast(h, anchor=m, window_ref=when, lag=lag)
            if q:
                qs[str(h - 1)] = {float(L): float(x) for L, x in q.items()}
        return qs, (f"{MS.ZERO_ANCHOR_NOTE} level: newest week {when} reads "
                    f"0; anchor mean {m:.2f} of {tail[0][0]}..{when}")

    def _extend():
        run = MS.zero_run(vals)
        if run > MS.MAX_CARRY or run >= len(vals):
            return pois, (f"{MS.ZERO_ANCHOR_NOTE} extend: newest week {when} "
                          f"reads 0; {run} weeks read 0 (at most "
                          f"{MS.MAX_CARRY} carried), Poisson({lam:g})")
        d, v = tail[-1 - run]
        ref = pd.Timestamp(d).date()
        qs = {}
        for h in (1, 2, 3, 4):
            q = forecast(h, anchor=v, window_ref=ref, lag=lag + run)
            if q:
                qs[str(h - 1)] = {float(L): float(x) for L, x in q.items()}
        return qs, (f"{MS.ZERO_ANCHOR_NOTE} extend: newest week {when} reads "
                    f"0; {v:g} ({d}) carried {run} week"
                    f"{'s' if run != 1 else ''}")

    if rule == "level":
        return _level()
    if rule == "extend":
        return _extend()
    if rule == "blend":
        ql, nl = _level()
        qe, ne = _extend()
        if not ql or not qe:
            qs = ql or qe
        else:
            # the same vincentizing as the FluSurv pool: level by level
            qs = {h: {L: 0.5 * ql[h][L] + 0.5 * qe[h][L] for L in ql[h]}
                  for h in ql if h in qe}
        return qs, (f"{MS.ZERO_ANCHOR_NOTE} blend: newest week {when} reads 0; "
                    f"{nl.split('; ', 1)[-1]}; {ne.split('; ', 1)[-1]}")
    raise ValueError(f"unknown zero-anchor rule {rule!r}; one of "
                     f"{', '.join(MS.ZERO_ANCHOR_RULES)}")


def run(spec, notes: dict | None = None, flags: list | None = None,
        stop=None) -> dict:
    """location -> {horizon(str): {level(float): value}} quantiles; `notes`
    and `flags` as in _walk; `stop`, when given, is called before each
    location and raises to end the run there (a Stop pressed: the caller's
    own exception). A location whose anchor reads 0 follows its
    zero-anchor rule (app/core/missing.py: the state's own choice, else the
    run's knob, else ZERO_ANCHOR_LEGACY = abstain); a rule that forecasts
    is noted ("zero-anchor <rule>: ...") and flagged ({location, week,
    value 0, rule "zero-anchor <rule>"})."""
    out = {}
    tails: dict = {}
    extra = getattr(spec, "extra", None)
    for loc, anchor, _date, _lag, forecast in _walk(spec, notes, flags, tails):
        if stop is not None:
            stop()
        qs = {}
        if anchor > 0:
            for h in (1, 2, 3, 4):     # PHYSICAL weeks ahead, the library's unit
                q = forecast(h)
                if q:
                    # canonical (hub) key: h weeks ahead is hub horizon h-1
                    qs[str(h - 1)] = {float(L): float(x) for L, x in q.items()}
        else:
            rule = (MS.rules_for(extra, loc, "analogue").get(MS.ZERO_ANCHOR_KEY)
                    or MS.ZERO_ANCHOR_LEGACY)
            qs, za_note = zero_anchor(rule, tails.get(loc, []), _date, _lag,
                                      forecast)
            if qs:
                if flags is not None:
                    flags.append({"location": loc,
                                  "week": str(pd.Timestamp(_date).date()),
                                  "value": float(anchor),
                                  "rule": f"{MS.ZERO_ANCHOR_NOTE} {rule}"})
                if notes is not None:
                    prior = str(notes.get(loc) or "")
                    unrep = (f" ({prior.split(': ', 1)[-1]})"
                             if prior.startswith("anchored on") else "")
                    notes[loc] = za_note + unrep
        if qs:
            out[loc] = qs
        elif notes is not None and str(notes.get(loc, "")).startswith(
                "anchored on"):
            # the moved-back anchor gave no forecast (a count of 0 is a
            # ratio of nothing): the location abstained, and says so
            unrep = str(notes[loc]).split(": ", 1)[-1]
            notes[loc] = (f"abstained: newest reported week "
                          f"{pd.Timestamp(_date).date()} reads {anchor:g} "
                          f"({unrep})")
        elif notes is not None and not str(notes.get(loc, "")).startswith(
                MS.NOT_APPLIED_NOTE):
            # no forecast from the newest week itself: a count of 0 is a
            # ratio of nothing (flubnf/analogue.py returns None for an
            # anchor <= 0); recorded so the location's absence is named
            notes[loc] = (f"no forecast: newest week reads {anchor:g}"
                          if not anchor > 0 else
                          "no forecast: the donors gave no distribution")
    return out


def nowcast(spec) -> dict:
    """The as-of week, FluSight horizon -1 (target_end_date = reference
    date - 7), for the optional output knob output.horizon_minus1:
    location -> {"anchor", "anchor_date" (ISO), "k", "q"}.

    `q` is the Groundhog's forecast of the as-of week, {level: value},
    only where its anchor sits k >= 1 weeks before that week
    (weeks_to_drop or the same-day trim), so the week is k weeks ahead
    of what it saw. With k = 0 the as-of week IS the anchor: a donor
    ratio over zero weeks is 1, the Groundhog has no distribution for
    it, and `q` is None (no rows, rather than a point mass at the
    reported count)."""
    out = {}
    for loc, anchor, anchor_date, k, forecast in _walk(spec):
        q = forecast(0) if k else None
        out[loc] = {"anchor": anchor,
                    "anchor_date": str(pd.Timestamp(anchor_date).date()),
                    "k": int(k),
                    "q": ({float(L): float(x) for L, x in q.items()}
                          if q else None)}
    return out

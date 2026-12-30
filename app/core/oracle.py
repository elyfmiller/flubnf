"""PRODUCTION: the Oracle step applied after the filter (retro.run_week,
app/ui/pipeline._run_all).

The Oracle step: the mechanistic member's stored samples, after collect()
and before the storage boundary.

WHERE IT RUNS. Once per week on the filter's collected samples, in the two
places that collect them (retro.run_week for a replay, pipeline._run_all for
a console run), right after pf_engine.collect(). Never inside the engine:
the filter is fitted unchanged and the step reads its output
(pre-registration 10.3 (1)).

WHAT IT DOES. Builds the week's B2 donor bank (admissions half via
flubnf.oracle_bank from the week's own vintage; FluSurv-NET half via
flubnf.oracle_mix from the committed bank by digest, shrink fitted on the
vintage), applies flubnf.oracle.member_for_cell per location (the 52
jurisdictions and, by addendum A3, the US national cell under the RNG key
flubnf.oracle.US_KEY), and
returns the member (stored under `pf`) plus the provenance written to
oracle.json (see the prov dict in apply_week for its fields).

HORIZONS. Canonical "0".."3" are the library's physical weeks 1..4 in
order, so the translation is the order of the four blocks, here and
nowhere else. Hub rows still go through submit.quantile_rows.

THE PLAIN FILTER. A spec with `oracle = "none"` skips the step: the
filter's own samples are stored under `pf`, its file is an export under its
own name (submit.PLAIN_ID), never the member's hub file, the run is a
research run and oracle.json says not applied.

NO SILENT IDENTITY. An unreadable vintage, an unbuildable pool, a missing
or digest-failing FluSurv-NET bank, or an unfittable shrink RAISES: a week
shipped as Oracle SIHRS that was quietly the plain filter is the failure
this exists to prevent. The pool's identity rule (< 2 donor seasons) is
registered behaviour, applied and recorded (active = 0).
"""
from __future__ import annotations

import gzip
import json
import os
import re
import time
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from app.core import horizons as hz
from app.core.data import observed_source, vintage_path
from flubnf import analogue as AN
from flubnf import oracle as OR
from flubnf import oracle_bank as OB
from flubnf import oracle_mix as MX
from flubnf.settings import LOCATIONS

#: the filter's own samples, before the step: kept by a console run
#: (FILTER_RECORD_NAME) and by `oracle backfill`, not by a replay (oracle.json's
#: quantiles.null has them). Never in the quantile sidecar, scored or shown.
FILTER_KEY = "pf_filter"

#: the spec.extra key: "applied" (runs.ORACLE_APPLIED), or "none" for the
#: plain filter (a research run)
OPTION_KEY = "oracle"

PROVENANCE_NAME = "oracle.json"
BANK_DIRNAME = "oracle_bank"
#: a console run keeps the filter's own samples here (a workroot stores no
#: week record); the stored convention, gzipped, like a week's samples
FILTER_RECORD_NAME = "pf_filter.json.gz"

MEMBER_NAME = "Oracle SIHRS"
#: ...and of the forecast it is given, which a run without the step keeps
FILTER_NAME = "Liu-West filter"


def wanted(extra) -> bool:
    """Whether a spec asks for the step: everything but `oracle = "none"`.
    A record without the key took the step, for good: no stored run on
    FluSight's data says otherwise. Another default belongs on the form,
    which writes what it asks for, never here."""
    extra = extra if isinstance(extra, dict) else {}
    return str(extra.get(OPTION_KEY) or "") != "none"


def name_to_fips(locations_csv=None) -> dict:
    """location_name -> two-character FIPS (or 'US'), the hub's map."""
    import csv
    out = {}
    with open(locations_csv or LOCATIONS, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            out[r["location_name"]] = r["location"].zfill(2)
    return out


def weeks_dropped(cells_dir) -> dict:
    """location -> k trimmed weeks, from the cells.json prepare() wrote
    (the per-cell `weeks_dropped`, the same-day trim included; the max over
    a location's replicates); {} when the file is absent."""
    try:
        cells = json.loads(
            (Path(cells_dir) / "cells.json").read_text(encoding="utf-8"))
    except Exception:
        return {}
    out: dict = {}
    for c in cells if isinstance(cells, list) else []:
        loc = c.get("location")
        if loc is None:
            continue
        k = int(c.get("weeks_dropped", 0) or 0)
        out[loc] = max(out.get(loc, 0), k)
    return out


def _utc() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _q(v) -> list | None:
    v = np.asarray(v, float)
    return [float(z) for z in v] if np.isfinite(v).all() else None


def _by_horizon(q4x23) -> dict:
    """(4, 23) -> {"0".."3": [23]} keyed by the hub's horizon, the internal
    week beside each; None where a block has no finite sample."""
    return {h: {"internal_h": hi + 1, "unrounded": _q(q4x23[hi])}
            for hi, h in enumerate(hz.HORIZONS)}


def horizon_table(asof: str) -> dict:
    """The mapping every provenance file carries (A1 (4))."""
    from app.core.submit import hub_reference_date
    import pandas as pd
    ref = hub_reference_date(asof)
    return {"rule": ("the stored blocks '1'..'4' (the library's physical weeks 1..4) are "
                     "FluSight horizons 0..3; the origin block is FluSight horizon -1; "
                     "reference_date = as-of + 7 days (app.core.submit.hub_reference_date); "
                     "target_end_date = reference_date + 7 * horizon"),
            "reference_date": str(ref.date()),
            "table": [{"stored_block": "0", "canonical": hz.ORIGIN, "flusight_horizon": -1,
                       "target_end_date": asof}] +
                     [{"stored_block": str(hi + 1), "canonical": h, "flusight_horizon": hi,
                       "target_end_date": str((ref + pd.Timedelta(weeks=hi)).date())}
                      for hi, h in enumerate(hz.HORIZONS)]}


def _stage_inputs(vb, pool: dict, auxp: dict, aux, pops: dict, T: date,
                  back: int = 0) -> dict:
    """RESEARCH (the level screen, knob oracle.stage_sd): what the
    stage-matched draw reads for one week, from the week's own vintage and
    the FluSurv-NET bank the half was built from. `back`: the weeks between
    T and the newest report a location's fits used, 0 for one fitted to T;
    donor and location are then both read that many weeks earlier, as the
    Groundhog reads both at its anchor (a donor's total stays its W's
    season's, also where the earlier week falls before that August 1).

    adm / aux: each donor path's stage, ln(its count (rate) at W over its
    location-season's total in that bank), NaN where it cannot be read; the
    totals are flubnf.analogue.season_totals over seasons spanning at least
    STAGE_SPAN_WEEKS (admissions) or STAGE_SPAN_WEEKS_AUX (FluSurv-NET)
    weeks, as groundhog.stage_sd reads them. None for a half that is not
    admissible. target: location -> ln(its count at T / the expected season
    total), the total being the stage rule's (flubnf.sihrs_priors.
    expected_total_per_capita on this vintage, season start August 1 of
    T's season) times the population; None where either cannot be read."""
    import math
    import pandas as pd
    from flubnf import sihrs_priors as SP

    back = timedelta(weeks=back)

    def donor_stage(half, bank, span):
        if half is None or half.get("rule") != 1 or not half.get("n"):
            return None
        totals = AN.season_totals(bank, span)
        out = np.full(int(half["n"]), np.nan)
        for i, (loc, wk, s) in enumerate(zip(half["loc"], half["week"], half["season"])):
            v = bank.get((str(loc), date.fromisoformat(str(wk)) - back))
            tot = totals.get((str(loc), int(s)))
            if v is not None and tot and np.isfinite(v) and v > 0:
                out[i] = math.log(float(v) / float(tot))
        return out

    aux_bank = None
    if auxp is not None and auxp.get("rule") == 1 and auxp.get("n"):
        aux_bank = (aux if aux is not None else MX.read_bank())[0]
    truth = pd.DataFrame([(loc, pd.Timestamp(d), v) for (loc, d), v in vb.raw.items()],
                         columns=["location", "date", "value"])
    start = f"{AN.season_of(T)}-08-01"
    target = {}
    for loc in sorted({where for where, _ in vb.raw}):
        y = vb.raw.get((loc, T - back))
        pop = pops.get(loc)
        t = None
        if pop and y is not None and np.isfinite(y) and y > 0:
            pc, _rec = SP.expected_total_per_capita(truth, loc, int(pop), start,
                                                    T.isoformat())
            if pc is not None and math.isfinite(pc) and pc > 0:
                t = math.log(float(y) / (float(pc) * float(pop)))
        target[loc] = t
    return {"adm": donor_stage(pool, vb.count_bank, AN.STAGE_SPAN_WEEKS),
            "aux": (donor_stage(auxp, aux_bank, AN.STAGE_SPAN_WEEKS_AUX)
                    if aux_bank is not None else None),
            "target": target}


def _stage_draw(stage: dict, fips, sd: float, side: str) -> tuple:
    """RESEARCH (the level screen): ({"p_adm": ..., "p_aux": ...} for
    member_for_cell, the record) for one location. Each admissible half is
    weighted exp(-z^2 / 2), z = (donor stage - target stage) / sd (side
    "below": only donors below the target's stage), donors whose stage
    cannot be read dropped when at least MIN_DONORS remain
    (flubnf.analogue.stage_trend_factor, groundhog.stage_sd's rule). When
    the weights' effective count 1 / sum(p^2) (p normalised) is under
    SHIPPED_ESS_FLOOR, that half draws as registered (the record says
    "fallback"), as it does with no target stage or too few readable
    donors: every such half is the shipped draw exactly."""
    from types import SimpleNamespace
    t = stage["target"].get(fips)
    rec = {"t_stage": t, "sd": sd, "side": side}
    kw = {}
    lp = SimpleNamespace(stage_sd=sd, trend_sd=0.0, stage_side=side)
    for half in ("adm", "aux"):
        x = stage[half]
        if x is None or t is None:
            rec[half] = "registered draw" if x is not None else None
            continue
        keep, f = AN.stage_trend_factor(lp, x, np.full(len(x), np.nan), t, None)
        if keep is None:
            rec[half] = "registered draw (fewer than MIN_DONORS readable)"
            continue
        p = np.where(keep, f, 0.0)
        ess = float(p.sum() ** 2 / (p ** 2).sum()) if p.sum() > 0 else 0.0
        fallback = ess < AN.SHIPPED_ESS_FLOOR
        if not fallback:
            kw[f"p_{half}"] = p
        rec[half] = {"n": int(len(x)), "kept": int(keep.sum()),
                     "ess": round(ess, 2), "fallback": bool(fallback)}
    return kw, rec


def apply_week(pf_samples: dict, asof: str, out_dir, *, extra=None,
               weeks_to_drop: int = 0, drop_same_day: bool = False,
               populations: dict | None = None, vintage=None,
               locations_csv=None, w: float = OR.W_PRODUCTION,
               seeds=OR.SEEDS, submitted_seed: int = OR.SUBMITTED_SEED,
               aux=None, shrink: float | None = None,
               source_kind: str | None = None,
               narrow_k: float = OR.K_PRODUCTION) -> tuple:
    """The member for one week. Returns (member, provenance).

    `pf_samples`: collect()'s canonical output, location -> {ORIGIN, "0".."3"}.
    `out_dir` receives oracle.json and oracle_bank/; its cells.json, when
    present, supplies k. `aux` ((bank, manifest)) and `shrink` override the
    committed bank and the fitted shrink (tests and research only).
    `narrow_k` (knob oracle.narrow) scales the submitted seed's samples
    about each horizon's median after the step (flubnf.oracle.narrow); 1
    is the registered member, and the record keeps the unnarrowed
    quantiles beside the narrowed ones when it is not.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    # model knobs (app/core/knobs.py) recorded in the spec: absent on a
    # shipped run, which then takes exactly the calls below as before
    from app.core import knobs as _knobs
    kn = _knobs.step_values(extra)
    if "oracle.w" in kn:
        w = float(kn["oracle.w"])
    if "oracle.submitted_seed" in kn:
        submitted_seed = int(kn["oracle.submitted_seed"])
    if "oracle.narrow" in kn:
        narrow_k = float(kn["oracle.narrow"])
    narrow_k = float(narrow_k)
    if not 0.0 < narrow_k <= 1.0:
        raise ValueError(f"oracle.narrow must lie in (0, 1], got {narrow_k}")
    narrowing = narrow_k != 1.0
    T = date.fromisoformat(asof)
    # the run's own observed file (the pipeline passes it with its kind);
    # called without one (replays, backfill, sandbox), the one resolver in
    # vintage mode: the dated archive only
    if vintage is not None:
        vf = Path(vintage)
        kind = source_kind or "vintage"
    else:
        vf, kind = observed_source(asof, "vintage", archive=vintage_path)
    pops = populations if populations is not None else OB.load_populations(locations_csv or LOCATIONS)
    n2f = name_to_fips(locations_csv)
    built = OB.build_pool(asof, vf, pops, out_dir / BANK_DIRNAME, built_utc=_utc())
    pool, man, vb = built["pool"], built["manifest"], built["vintage"]
    mix = MX.build_week(asof, vb.count_bank, aux=aux, shrink=shrink,
                        out_dir=out_dir / BANK_DIRNAME, built_utc=_utc())
    auxp = mix["pool"]
    adm_ok = pool["rule"] == 1 and pool["n"] > 0
    state = MX.mixture_state(adm_ok, mix["admissible"])
    w_aux = MX.resolve_w_aux(adm_ok, mix["admissible"])
    # the FluSurv-NET share knob, resolved per state like the shipped one
    # (R_EITHER: only the "both" state reads it); passed only when set
    primary_kw = {}
    if "oracle.w_aux" in kn:
        w_aux = MX.resolve_w_aux(adm_ok, mix["admissible"],
                                 w_aux=float(kn["oracle.w_aux"]))
        primary_kw["w_aux"] = w_aux
    bank_label = MX.label(man["digest"], mix["bank_digest"])
    yT = vb.y_T()
    # RESEARCH (the level screen): the stage-matched draw, off unless
    # oracle.stage_sd is set; off, none of it runs or is recorded
    stage_sd = float(kn.get("oracle.stage_sd", OR.SHIPPED_STAGE_SD) or 0.0)
    stage_side = str(kn.get("oracle.stage_side", AN.SHIPPED_STAGE_SIDE))
    if not (np.isfinite(stage_sd) and stage_sd >= 0):
        raise ValueError(f"oracle.stage_sd must be finite and >= 0, got {stage_sd}")
    if stage_side not in AN.STAGE_SIDES:
        raise ValueError(f"oracle.stage_side must be one of {AN.STAGE_SIDES}, "
                         f"got {stage_side!r}")
    k_cells = weeks_dropped(out_dir)
    stages: dict = {}       # k -> its inputs: read at the week a fit ended on
    k_source = ("cells.json (weeks_dropped per cell, the same-day trim included)"
                if k_cells else
                f"the spec (weeks_to_drop = {int(weeks_to_drop or 0)}"
                + ("; drop_same_day is set and the per-location same-day trim is "
                   "not knowable here: read m_0 / y_T" if drop_same_day else "") + ")")

    member: dict = {}
    locs_prov: dict = {}
    q_null: dict = {}
    q_primary: dict = {s: {} for s in seeds}
    q_primary_raw: dict = {s: {} for s in seeds}     # before narrowing
    mean_primary_raw: dict = {}
    q_secondary: dict = {s: {} for s in seeds}
    q_adm: dict = {s: {} for s in seeds}
    mean_primary: dict = {}
    mean_secondary: dict = {}
    mean_adm: dict = {}
    n_active = n_elig = absten = guard = 0
    identity, not_eligible, outside = [], [], []
    for loc, blocks in pf_samples.items():
        fips = n2f.get(loc)
        entry = {"fips": fips}
        origin = blocks.get(hz.ORIGIN, [])
        y = yT.get(fips) if fips else None
        y = float(y) if (y is not None and np.isfinite(y)) else None
        k = k_cells.get(loc, int(weeks_to_drop or 0))
        if fips == "US":
            key = OR.US_KEY                 # the national cell (addendum A3)
        elif fips is None or not fips.isdigit():
            # unknown: outside the registered member, samples untouched
            member[loc] = {h: list(v) for h, v in blocks.items()}
            entry.update({"eligible": None, "active": 0, "k": k, "state": "outside",
                          "reason": "outside the registered member (no integer FIPS key)",
                          "y_T": y})
            outside.append(loc)
            locs_prov[loc] = entry
            continue
        else:
            key = fips
        entry["rng_key"] = key
        xh = [blocks.get(h, []) for h in hz.HORIZONS]      # physical 1..4, in order
        skw = {}
        if stage_sd > 0:
            if k not in stages:
                stages[k] = _stage_inputs(vb, pool, auxp, aux, pops, T, k)
            skw, entry["stage_draw"] = _stage_draw(stages[k], fips, stage_sd, stage_side)
            if k:
                entry["stage_draw"]["weeks_back"] = k
        r = OR.member_for_cell(origin, xh, pool, T, key, w=w, seeds=seeds,
                               submitted_seed=submitted_seed, aux_pool=auxp,
                               **primary_kw, **skw)
        r2 = OR.member_for_cell(origin, xh, pool, T, key, w=OR.W_SECONDARY,
                                seeds=seeds, submitted_seed=submitted_seed, aux_pool=auxp,
                                **skw)
        r0 = OR.member_for_cell(origin, xh, pool, T, key, w=w, seeds=seeds,
                                submitted_seed=submitted_seed,
                                **({"p_adm": skw["p_adm"]} if "p_adm" in skw else {}))
        # the narrowing acts on the submitted samples after the step (the
        # origin block is the data and stays); k = 1 touches nothing
        xs = [np.asarray(r.samples[hi], float) for hi in range(len(hz.HORIZONS))]
        if narrowing:
            xs = [OR.narrow(x, narrow_k) for x in xs]
        member[loc] = {hz.ORIGIN: list(origin),
                       **{h: xs[hi].tolist() for hi, h in enumerate(hz.HORIZONS)}}
        m0 = float(r.m0) if np.isfinite(r.m0) else None
        entry.update({
            "eligible": bool(r.eligible), "active": int(r.active), "k": k,
            "state": (state if r.active else ("not eligible" if not r.eligible else "identity")),
            "w_aux": r.w_aux, "n_flusurv_drawn": int(r.n_aux_drawn),
            "m_0": m0, "y_T": y,
            "m0_over_yT": (m0 / y if (m0 is not None and y and y > 0) else None),
            "m0_equals_yT_1e-9_relative": (bool(abs(m0 - y) <= 1e-9 * max(1.0, abs(y)))
                                           if (m0 is not None and y is not None) else None),
            "m_h": [float(z) if np.isfinite(z) else None for z in r.m],
            "lam_T": (float(r.lam_T) if np.isfinite(r.lam_T) else None),
            "G_T": (float(r.G_T) if np.isfinite(r.G_T) else None),
            "n_samples": r.n_total, "n_finite": r.n_finite,
            "n0_samples": r.n0_total, "n0_finite": r.n0_finite,
            "abstentions": int(r.abstentions), "guard_hits": int(r.guard_hits)})
        if not r.eligible:
            entry["reason"] = "not eligible (m_0, m_1..m_4 or G_T not positive): the identity"
            not_eligible.append(loc)
        elif not r.active:
            entry["reason"] = ("neither half of the donor bank is admissible "
                               f"({pool['rule_text']}; FluSurv-NET {mix['rule']}): the identity")
            identity.append(loc)
        n_elig += int(r.eligible)
        n_active += int(r.active)
        absten += r.abstentions
        guard += r.guard_hits
        q_null[loc] = _by_horizon(r.q_null)
        for s in seeds:
            q_primary[s][loc] = _by_horizon(OR.narrow_quantiles(r.q_seed[s], narrow_k)
                                            if narrowing else r.q_seed[s])
            if narrowing:
                q_primary_raw[s][loc] = _by_horizon(r.q_seed[s])
            q_secondary[s][loc] = _by_horizon(r2.q_seed[s])
            q_adm[s][loc] = _by_horizon(r0.q_seed[s])
        mean_primary[loc] = _by_horizon(OR.narrow_quantiles(r.q_mean(), narrow_k)
                                        if narrowing else r.q_mean())
        if narrowing:
            mean_primary_raw[loc] = _by_horizon(r.q_mean())
        mean_secondary[loc] = _by_horizon(r2.q_mean())
        mean_adm[loc] = _by_horizon(r0.q_mean())
        locs_prov[loc] = entry

    prov = {
        "written_by": "app.core.oracle.apply_week", "utc": _utc(),
        "member": MEMBER_NAME, "applied": True, "reading": "F", "transform": "REPLACE",
        "prereg_sha256": OR.PREREG_SHA256,
        "b2_sha256": OR.B2_SHA256, "addendum_a2_sha256": OR.ADDENDUM_A2_SHA256,
        "addendum_a3_sha256": OR.ADDENDUM_A3_SHA256,
        "asof": asof, "season_index": OR.season_index(T),
        "bank": {"label": bank_label, "stream": MX.STREAM,
                 "admissions": {"label": built["label"], "stream": man["stream"],
                                "digest": man["digest"],
                                "file": str(OB.pool_path(out_dir / BANK_DIRNAME, asof)),
                                "manifest": str(OB.manifest_path(out_dir / BANK_DIRNAME, asof)),
                                "pool_rule": man["pool_rule"], "pool_reason": man["pool_reason"],
                                "admissible": bool(adm_ok),
                                "n_paths": man["cells"], "n_by_season": man["n_by_season"],
                                "counts": man["counts"]},
                 "flusurv": {"label": mix["bank_label"], "stream": MX.AUX_STREAM,
                             "bank_digest": mix["bank_digest"], "pool_digest": mix["digest"],
                             "file": str(MX.pool_path(out_dir / BANK_DIRNAME, asof)),
                             "manifest": str(MX.manifest_path(out_dir / BANK_DIRNAME, asof)),
                             "pool_rule": mix["rule"], "admissible": bool(mix["admissible"]),
                             "n_paths": mix["n_paths"],
                             "n_by_season": {str(k): v for k, v in mix["counts"]["by_season"].items()},
                             "n_aggregate": mix["n_aggregate"], "n_ny_site": mix["n_ny_site"],
                             "counts": {**mix["counts"], "by_season": {
                                 str(k): v for k, v in mix["counts"]["by_season"].items()}},
                             "shrink": mix["shrink"],
                             "shrink_prior_seasons": mix["shrink_prior_seasons"]},
                 "mixture": {"identity_rule": MX.IDENTITY_RULE, "state": state,
                             "w_aux": w_aux,
                             "w_aux_nominal": float(kn.get("oracle.w_aux",
                                                           MX.W_AUX))}},
        "vintage": {"file": str(vf), "kind": kind,
                    "sha256": man["source_sha256"],
                    "newest_row_date": vb.newest_row_date().isoformat()},
        "rule": man["rule"], "rule_flusurv": MX.rule_block(mix["bank_digest"]),
        "w": float(w), "w_secondary": float(OR.W_SECONDARY),
        "narrowing": {"k": float(narrow_k), "applied": bool(narrowing),
                      "source": "flubnf.oracle:K_PRODUCTION",
                      "rule": ("after the step, the submitted seed's samples of each "
                               "horizon scaled about their finite median, x' = m (x / m)^k "
                               "(flubnf.oracle.narrow); the recorded primary quantiles "
                               "likewise, q' = m (q / m)^k; the origin block, the "
                               "secondary and admissions-only members and the null are "
                               "not narrowed; every cell is narrowed, the identity cells "
                               "(not eligible, or no admissible pool, whose submitted "
                               "samples are the filter's own) included, as the screen "
                               "scored the stored record's every cell")},
        "seeds": [int(s) for s in seeds], "submitted_seed": int(submitted_seed),
        "trimmed_weeks": {"source": k_source,
                          "k_by_location": {loc: e["k"] for loc, e in locs_prov.items()},
                          "locations_with_m0_not_equal_yT":
                              [loc for loc, e in locs_prov.items()
                               if e.get("m0_equals_yT_1e-9_relative") is False],
                          "locations_without_vintage_row":
                              [loc for loc, e in locs_prov.items() if e.get("y_T") is None]},
        "cells": {"locations": len(pf_samples), "eligible": n_elig, "active": n_active,
                  "identity_pool": identity, "not_eligible": not_eligible,
                  "outside_member": outside},
        "abstentions": int(absten), "guard_hits": int(guard),
        "locations": locs_prov,
        "quantiles": {"levels": OR.QL, "horizons": horizon_table(asof),
                      "rule": "numpy.quantile (linear) of the finite entries; None where none is finite",
                      "null": q_null,
                      "primary": {"w": float(w), "bank": MX.STREAM, "seed_mean": mean_primary,
                                  "per_seed": {str(s): q_primary[s] for s in seeds}},
                      "secondary": {"w": float(OR.W_SECONDARY), "bank": MX.STREAM,
                                    "seed_mean": mean_secondary,
                                    "per_seed": {str(s): q_secondary[s] for s in seeds},
                                    "note": ("the registered secondary weight on the shipped "
                                             "bank (LB25GH); logged, ships nothing")},
                      "admissions_only": {"w": float(w), "bank": OB.STREAM,
                                          "seed_mean": mean_adm,
                                          "per_seed": {str(s): q_adm[s] for s in seeds},
                                          "note": ("the frozen document's member on the "
                                                   "admissions half alone (LB), logged beside "
                                                   "the primary (addendum A2 (2)); ships nothing")}},
    }
    if narrowing:
        prov["quantiles"]["primary"]["narrowed"] = float(narrow_k)
        prov["quantiles"]["primary"]["unnarrowed"] = {
            "seed_mean": mean_primary_raw,
            "per_seed": {str(s): q_primary_raw[s] for s in seeds},
            "note": "the member before narrowing, for a later screen of k"}
    if kn:
        # a modified step is never mistaken for the registered member
        prov["specification"] = "modified"
        prov["knobs"] = dict(sorted(kn.items()))
    write_provenance(out_dir, prov)
    return member, prov


def write_provenance(out_dir, prov: dict) -> Path:
    """oracle.json beside the week, atomically."""
    fp = Path(out_dir) / PROVENANCE_NAME
    tmp = fp.with_name(fp.name + ".tmp")
    # json.dump's text through the C encoder (json.dumps), written once
    tmp.write_text(json.dumps(prov), encoding="utf-8")
    os.replace(tmp, fp)
    return fp


def narrow_filter(samples: dict, extra) -> tuple:
    """(samples, k): the Liu-West filter's own forecast narrowed by the
    setting pf.narrow, for a run without the Oracle step (which narrows its
    own member, by oracle.narrow). Each forecast horizon is scaled about its
    median, as the step does it; the origin block is the data and stays. At
    1, the default, the samples come back as they are."""
    from app.core import knobs as _knobs
    k = _knobs.value_of(extra, "pf.narrow")
    k = OR.FILTER_K if k is None else float(k)
    if not 0.0 < k <= 1.0:
        raise ValueError(f"pf.narrow must lie in (0, 1], got {k}")
    if k == 1.0:
        return samples, k
    return {loc: {h: (OR.narrow(v, k).tolist() if h in hz.HORIZONS else v)
                  for h, v in by_h.items()}
            for loc, by_h in samples.items()}, k


def write_not_applied(out_dir, asof: str, reason: str,
                      narrow_k: float = OR.FILTER_K) -> Path:
    """The provenance of a week that ran the plain filter (the research
    configuration): the step was not applied, and the file says so.
    "member" names the step's member, which this week does not hold;
    "filed_as" names what it does. `narrow_k`: what narrow_filter used."""
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    return write_provenance(out_dir, {
        "written_by": "app.core.oracle.write_not_applied", "utc": _utc(),
        "member": MEMBER_NAME, "applied": False, "asof": asof, "reason": reason,
        "filed_as": FILTER_NAME,
        "narrowing": {"k": float(narrow_k), "applied": narrow_k != 1.0,
                      "source": "app.core.oracle:narrow_filter"},
        "prereg_sha256": OR.PREREG_SHA256,
        "b2_sha256": OR.B2_SHA256, "addendum_a2_sha256": OR.ADDENDUM_A2_SHA256,
        "addendum_a3_sha256": OR.ADDENDUM_A3_SHA256,
        "stored_pf": "the filter's own samples (the plain filter, a research configuration)"})


def week_applied(out_dir) -> bool | None:
    """Whether a stored week took the step, by its oracle.json; None when it
    has none, or one that does not say. The key is near the head of a file
    of a few MB, so a season is asked without parsing its weeks."""
    try:
        with (Path(out_dir) / PROVENANCE_NAME).open(encoding="utf-8") as f:
            head = f.read(4096)
    except (OSError, ValueError):
        return None
    # the week's own word: nothing nested opened before it
    got = re.match(r'\{[^{}\[\]]*"applied": (true|false)\b', head)
    if got:
        return got[1] == "true"
    said = (read_provenance(out_dir) or {}).get("applied")
    return said if isinstance(said, bool) else None


def read_provenance(out_dir) -> dict | None:
    """oracle.json of a week, or None when absent or unreadable."""
    try:
        return json.loads(
            (Path(out_dir) / PROVENANCE_NAME).read_text(encoding="utf-8"))
    except Exception:
        return None


def write_filter_record(workroot, asof: str, raw: dict) -> Path:
    """A console run's copy of the filter's own samples (stored convention,
    gzipped, under FILTER_KEY). Read by the 2026-27 shadow run, not the console."""
    fp = Path(workroot) / FILTER_RECORD_NAME
    tmp = fp.with_name(fp.name + ".tmp")
    from app.core.retro_store import write_json_text
    with gzip.open(tmp, "wt", encoding="utf-8", compresslevel=6) as fh:
        write_json_text(fh, hz.record_to_stored({"asof": asof, FILTER_KEY: raw}))
    os.replace(tmp, fp)
    return fp

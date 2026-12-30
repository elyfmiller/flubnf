"""SHIPPED: the Oracle SIHRS member, the filter's stored forward samples
with their growth replaced by a blend of the filter's own origin growth and one
calendar-matched donor growth path from past seasons.

THE MEMBER (pre-registration PREREG_oracle_member_FROZEN.md, sha256
PREREG_SHA256 below; sections 4.1, 4.2, 4.3 LB, 10.3, addenda A1 and A3)
--------------------------------------------------------------------
For one cell (location L, as-of Saturday T) the stored particle-filter
samples are x_ih (h = 1..4 PHYSICAL weeks; block "0" the anchored origin).
From the filter's own output alone:

    m_0   = median of the finite entries of block "0"
    m_h   = the 0.5 entry of the finite-only quantile vector of block h
    lam_T = ln(m_1 / m_0)          the filter's own first-week growth
    G_T   = gamma + lam_T           the filter's own G at the origin instant
    o_h   = ln(m_h / m_0)           the filter's own cumulated log path

A cell is eligible when m_0 > 0, m_1..m_4 > 0 and G_T > 0 (S3); a date is
active when the week's pool is admissible (flubnf.oracle_bank). Otherwise
the member is the identity: the filter's samples untouched.

Each sample path i draws one donor d_i = floor(u_i n); its segment levels
are the GEOMETRIC blend in G of the filter's origin G and the donor's
midpoint stamps:

    ln G_k = w ln G_T + (1 - w) ln Ghat_d(W + k - 0.5),   k = 1..4,

w = 0.5 a priori (W_PRODUCTION; 0.25 is the logged secondary). The
closed form of 4.2 under reading F gives the cumulated log median path

    P_h(d) = lam_T - ln phi(lam_T) + sum_{i<h} lam_i(d) + ln phi(lam_h(d)),
    lam_k = G_k - gamma,   phi(x) = (exp(x) - 1) / x,   phi(0) = 1,

and the REPLACE factor F_h(d) = exp(P_h(d) - o_h); samples become
x'_ih = x_ih * F_h(d_i). The filter's own path o_h is divided out at every
weight: the median path that remains is P_h, from the filter's first-week
growth lam_T and the donor's stamps alone, so a turn in the filter's own
median path after week 1 is not kept, and any turn inside the four weeks
comes from the donor's stamps. G_k = G_T for all k (w = 1) gives
P_h = h lam_T and F_h = exp(h lam_T - o_h): the first-week growth held for
four weeks, not the filter's own path. F = 1 there only where the filter's
median path grows at lam_T every week (o_h = h lam_T); F_1 = 1 always. A
drawn path with a non-positive stamp abstains (F = 1, counted: the
filter's own sample). Non-finite samples stay non-finite and are dropped
before every quantile.

DONOR INDEX (S14). One uniform per sample path from default_rng([seed,
season_of(T) - 2023, T.toordinal(), int(FIPS)]), shared by every horizon
and weight. Five SEEDS; the submitted quantiles use the first (C2).

SHIPPED BANK (B2, addendum A2): the flubnf.oracle_mix mixture, admissions
pool plus the FluSurv-NET path pool. With `aux_pool` a SECOND uniform v_i
from the same generator picks the half: v_i < w_aux (0.5 when both are
admissible) draws floor((v_i / w_aux) n_aux), else the admissions donor
floor(u_i n_adm), so w_aux = 0 is the admissions-only member bitwise. One
admissible half: draw from it alone; neither: identity (R_EITHER).

HORIZONS are PHYSICAL weeks 1-4 here; app/core/oracle.py translates. No
vintage, truth file or hub is read here. Every numeric step is the
registered screen's arms.py verbatim, so quantiles match the record bitwise
(tests/test_oracle.py).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import numpy as np

from . import analogue as AN
from . import oracle_bank as OB
from .quantiles import FLUSIGHT_QUANTILES

#: The frozen pre-registration (v2 + addendum A1); the producer refuses to
#: run without it. Written into every week's provenance.
PREREG_SHA256 = "67c9fa49a195908312f34ca783b21d85377759309df14461f86fbfd54d30c56f"

#: Bank change B2 (b2/PREREG_b2_FROZEN.md, 1,008 lines): the mixture donor
#: bank of flubnf.oracle_mix, every blank at its printed recommendation.
B2_SHA256 = "2ce3564622296f490a435b773a3b34d431d889b3e0d4fe4b32ff6aeb8ede9249"
#: Addendum A2 (a separate file so PREREG_SHA256 does not move): ship on
#: the B2 bank (LBGH). All three hashes go into every week's provenance.
ADDENDUM_A2_SHA256 = "85ac546416bbb20ed1b87ce9289f50645ff1e22169b0bed9ae0a054e3e449f27"
#: Addendum A3 (dated 2026-10-01, a separate file too): the member covers
#: the US national cell, exactly as a jurisdiction, with the RNG key US_KEY.
#: All four hashes go into every week's provenance.
ADDENDUM_A3_SHA256 = "8a3552bc28a37565ab85aa36a76fd336ce0f02e69e7bcdb4a7030fe3926b3e7b"
#: the US national cell's key for uniforms and two_uniforms, which take the
#: integer FIPS; no jurisdiction has 0 (addendum A3)
US_KEY = "0"

GAMMA = OB.GAMMA
H4 = 4

#: Fixed a priori: treats both sources alike (the lab never fits blend weights).
W_PRODUCTION = 0.5
#: The registered secondary (A1 (2)): logged beside the primary, ships nothing.
W_SECONDARY = 0.25
#: Post-hoc narrowing of the member's spread: every forecast value's
#: log-distance from its horizon's median scaled by this exponent
#: (narrow). 1.0 is the member's own spread, the registered form; the
#: research knob oracle.narrow sets another and the run records it. The
#: Submission lane's screen on the 44 stored replay weeks (2023-24 to
#: 2025-26, stage rule at w = 0.25; docs/team/submission.md, 2026-10-16):
#: k = 0.7 took pooled relWIS from 0.720 to 0.671 (log 0.736 to 0.727) with
#: 50 / 80 / 95 coverage 0.47 / 0.76 / 0.93 against 0.62 / 0.90 / 0.99,
#: leave-one-season-out picks 0.7, 0.7 and 0.6.
K_PRODUCTION = 1.0
#: The same exponent for the filter's own forecast, in a run without the
#: step (the setting pf.narrow). Its own constant: K_PRODUCTION may move with
#: the card, and must not narrow a run that has no member. A record without
#: the setting means 1.0.
FILTER_K = 1.0
#: RESEARCH, off (0) in the shipped form (the level screen,
#: docs/team/model-level-screen-2026-12): the width of a weight on each
#: donor path's draw probability, by the path's stage (ln of its count, or
#: rate, at W over its location-season's total) against the state's (ln
#: newest count over its expected season total), as
#: groundhog.stage_sd reads both (flubnf.analogue.stage_trend_factor).
#: Off, every draw is the registered floor(u n), bitwise.
SHIPPED_STAGE_SD = 0.0

#: S14 donor-index seeds; the first is submitted (C2). Seed noise sd <= 7e-5.
SEEDS = (2026091801, 2026091802, 2026091803, 2026091804, 2026091805)
SUBMITTED_SEED = SEEDS[0]

#: The 23 FluSight levels, as a list (numpy.quantile takes the list).
QL = [float(q) for q in FLUSIGHT_QUANTILES]


# ---------------------------------------------------------------------------
# the closed form (screen/arms.py, verbatim)
# ---------------------------------------------------------------------------

def lnphi(x):
    x = np.asarray(x, float)
    small = np.abs(x) < 1e-12
    xs = np.where(small, 1.0, x)
    with np.errstate(divide='ignore', invalid='ignore', over='ignore'):
        v = np.log(np.expm1(xs) / xs)
    return np.where(small, 0.0, v)


def closed_form_P(lam0, LAM):
    """lam0 (n,), LAM (n, 4) -> P (n, 4) of 4.2 (reading F when lam0 == lam_T)."""
    n = LAM.shape[0]
    P = np.empty((n, H4))
    base = lam0 - lnphi(lam0)
    cs = np.cumsum(LAM, axis=1)
    for h in range(H4):
        prev = cs[:, h - 1] if h > 0 else 0.0
        P[:, h] = base + prev + lnphi(LAM[:, h])
    return P


def factors(cell: dict, G, lam0=None):
    """G (n, 4) segment levels; lam0 (n,) or None (reading F). Returns
    (F (n, 4), valid (n,)) with F = 1 on invalid rows (abstention)."""
    G = np.atleast_2d(np.asarray(G, float))
    n = G.shape[0]
    valid = np.isfinite(G).all(axis=1) & (G > 0).all(axis=1)
    if lam0 is None:
        lam0 = np.full(n, cell['lam_T'])
    else:
        lam0 = np.asarray(lam0, float)
        valid &= np.isfinite(lam0) & (lam0 + GAMMA > 0)
    LAM = np.where(valid[:, None], G, GAMMA) - GAMMA
    lam0s = np.where(valid, lam0, cell['lam_T'])
    P = closed_form_P(lam0s, LAM)
    F = np.exp(P - cell['o'][None, :])
    F[~valid] = 1.0
    return F, valid


def blend(G_T: float, Gd, w: float):
    """The geometric blend in G: exp(w ln G_T + (1 - w) ln Ghat_d). A
    non-positive stamp gives nan here and an abstention in `factors`; the
    warning numpy would print for it is noise, not information."""
    with np.errstate(invalid='ignore', divide='ignore'):
        return np.exp(w * np.log(G_T) + (1.0 - w) * np.log(Gd))


# ---------------------------------------------------------------------------
# the cell, the draw, the quantiles
# ---------------------------------------------------------------------------

def narrow(x, k: float) -> np.ndarray:
    """The values of one forecast block with their log-distance from the
    block's finite median scaled by k: x' = m (x / m)^k. The median is
    unchanged, a value ten times it becomes 10^k times it, zeros stay zero
    and non-finite entries stay non-finite. k = 1 is the identity and
    returns the input as a float array, bitwise. A block whose median is
    not positive has nothing to scale about and is returned as it is. The
    map is monotone, so numpy's quantiles of the result are the narrowed
    quantiles (narrow_quantiles) to interpolation precision."""
    x = np.asarray(x, dtype=float)
    k = float(k)
    if not k > 0.0:
        raise ValueError(f"narrowing exponent must be positive, got {k}")
    if k == 1.0:
        return x
    finite = np.isfinite(x)
    if not finite.any():
        return x
    m = float(np.median(x[finite]))
    if not m > 0.0:
        return x
    out = x.copy()
    pos = finite & (x > 0.0)
    out[pos] = m * np.power(x[pos] / m, k)
    return out


def narrow_quantiles(q, k: float) -> np.ndarray:
    """narrow for a quantile vector at the 23 levels, or a (4, 23) block
    of them: each row scaled about its own median entry, q' = m (q / m)^k;
    a row whose median is not positive or finite is left as it is."""
    q = np.asarray(q, dtype=float)
    k = float(k)
    if not k > 0.0:
        raise ValueError(f"narrowing exponent must be positive, got {k}")
    if k == 1.0:
        return q
    rows = q.reshape(-1, q.shape[-1])
    mid = QL.index(0.5)
    out = rows.copy()
    for i, row in enumerate(rows):
        m = row[mid]
        if not (np.isfinite(m) and m > 0.0):
            continue
        pos = np.isfinite(row) & (row > 0.0)
        out[i, pos] = m * np.power(row[pos] / m, k)
    return out.reshape(q.shape)


def finite_quantiles(x) -> np.ndarray:
    """numpy.quantile (linear) of the finite values at the 23 levels, the
    rule of app.core.submit.quantile_rows and ensemble.member_quantiles;
    a nan vector when nothing is finite."""
    x = np.asarray(x, float)
    s = x[np.isfinite(x)]
    if not s.size:
        return np.full(len(QL), np.nan)
    return np.quantile(s, QL)


def cell_quantities(x0, xh: list) -> dict:
    """4.1 from one location's stored samples: x0 the origin block, xh the
    four forecast blocks in PHYSICAL order (weeks 1 to 4)."""
    x = [np.asarray(a, float) for a in xh]
    if len(x) != H4:
        raise ValueError(f"a cell needs {H4} forecast blocks, got {len(x)}")
    n_total = [int(len(a)) for a in x]
    n_finite = [int(np.isfinite(a).sum()) for a in x]
    x0 = np.asarray(x0, float)
    n0_total, n0_finite = int(len(x0)), int(np.isfinite(x0).sum())
    m0 = float(np.median(x0[np.isfinite(x0)])) if n0_finite else float('nan')
    q_null = np.array([finite_quantiles(a) for a in x])          # (4, 23)
    m = q_null[:, 11].copy()                                      # the 0.5 level
    eligible = bool(np.isfinite(m0) and m0 > 0 and np.isfinite(m).all() and (m > 0).all())
    lam_T = float(np.log(m[0] / m0)) if eligible else float('nan')
    G_T = GAMMA + lam_T if eligible else float('nan')
    eligible = eligible and G_T > 0
    return {'x': x, 'n_total': n_total, 'n_finite': n_finite,
            'n0_total': n0_total, 'n0_finite': n0_finite,
            'm0': m0, 'm': m, 'q_null': q_null, 'eligible': eligible,
            'lam_T': lam_T, 'G_T': G_T,
            'o': (np.log(m / m0) if eligible else np.full(H4, np.nan))}


def season_index(asof: date) -> int:
    """The season index in the RNG key: 0 / 1 / 2 for 2023-24 / 2024-25 /
    2025-26 (the screen's SC1), extended by the same rule."""
    return AN.season_of(asof) - 2023


def uniforms(seed: int, asof: date, fips: str, n: int) -> np.ndarray:
    """One uniform per stored sample path (S14, the producer's draw)."""
    rng = np.random.default_rng([int(seed), season_index(asof), asof.toordinal(), int(fips)])
    return rng.random(n)


def two_uniforms(seed: int, asof: date, fips: str, n: int) -> tuple:
    """(u, v): u is `uniforms` (the first call on the frozen generator,
    bitwise), v the second call on the same generator, the mixture's coin
    (b2 S-B2-2)."""
    rng = np.random.default_rng([int(seed), season_index(asof), asof.toordinal(), int(fips)])
    return rng.random(n), rng.random(n)


def donor_index(u: np.ndarray, n: int) -> tuple:
    """d_i = floor(u_i n), with min(d_i, n - 1) as a guard; returns
    (d, guard hits)."""
    d = (u * n).astype(int)
    g = int((d >= n).sum())
    if g:
        d = np.minimum(d, n - 1)
    return d, g


def weighted_index(u: np.ndarray, p) -> tuple:
    """RESEARCH (the level screen): the donor each uniform picks when donor
    j has draw probability p_j / sum(p): the first j whose cumulative share
    exceeds u_i. A donor with p_j = 0 is never drawn; a uniform past the
    last cumulative share (rounding) takes the last donor with p_j > 0,
    counted as a guard hit. Equal weights are the registered draw,
    donor_index, bit for bit (the cumulative shares could round
    differently at a bin's edge). Returns (d, guard hits)."""
    p = np.asarray(p, dtype=float)
    if p.ndim != 1 or p.size == 0 or not np.isfinite(p).all() or (p < 0).any() \
            or p.sum() <= 0:
        raise ValueError("draw weights must be finite, >= 0 and not all 0")
    if (p == p[0]).all():
        return donor_index(np.asarray(u, dtype=float), int(p.size))
    cdf = np.cumsum(p) / p.sum()
    d = np.searchsorted(cdf, np.asarray(u, dtype=float), side="right")
    last = int(np.flatnonzero(p > 0)[-1])
    g = int((d > last).sum())
    if g:
        d = np.minimum(d, last)
    return d, g


def _pick(u, n: int, p) -> tuple:
    """floor(u n) (the registered draw) without weights, else
    weighted_index."""
    return donor_index(u, n) if p is None else weighted_index(u, p)


def member_levels(cell: dict, pool: dict, w: float):
    """The LB arm's segment levels for every path of an admissible pool:
    (n, 4), the geometric blend of the cell's G_T and the pool's midpoint
    stamps; None when the pool is not admissible (the identity)."""
    if pool['rule'] != 1 or pool['n'] == 0:
        return None
    return blend(cell['G_T'], pool['G_mid'], w)


def _admissible(pool) -> bool:
    return pool is not None and pool['rule'] == 1 and pool['n'] > 0


def mixture_rows(Fa, va, Fx, vx, u, v, w_aux: float, n_adm: int, n_aux: int,
                 p_adm=None, p_aux=None) -> tuple:
    """The per-sample factor rows of the mixture (b2 S-B2-2, the screen's
    arms_b2.build_date): at 0 < w_aux < 1, v_i < w_aux draws the FluSurv-NET
    path floor((v_i / w_aux) n_aux) and every other sample keeps the
    admissions donor floor(u_i n_adm); at w_aux = 1 the index is
    floor(v_i n_aux); at w_aux = 0 it is floor(u_i n_adm), the
    admissions-only member. The guard min(d, n - 1) counts only the indices
    used. Returns (rows (n, 4), changed (n,) bool, abstentions, guard hits).

    RESEARCH (the level screen): `p_adm` / `p_aux`, when given, are draw
    weights over that half's donors; the same uniform then picks by
    weighted_index in place of floor(u n). The coin v_i < w_aux is
    unchanged. None (the shipped form) is the registered draw, bitwise."""
    n = len(u)
    if w_aux == 0.0:
        d, g = _pick(u, n_adm, p_adm)
        return Fa[d], np.zeros(n, bool), int((~va[d]).sum()), g
    if w_aux == 1.0:
        d, g = _pick(v, n_aux, p_aux)
        return Fx[d], np.ones(n, bool), int((~vx[d]).sum()), g
    if p_adm is not None or p_aux is not None:
        sel = v < w_aux
        ix, gx = _pick(v[sel] / w_aux, n_aux, p_aux)
        ia, ga = _pick(u[~sel], n_adm, p_adm)
        rows = np.empty((n, H4))
        rows[~sel] = Fa[ia]
        rows[sel] = Fx[ix]
        ab = int((~va[ia]).sum() + (~vx[ix]).sum())
        return rows, sel, ab, gx + ga
    sel = v < w_aux
    ix = ((v / w_aux) * n_aux).astype(int)
    ia = (u * n_adm).astype(int)
    g = int((ix[sel] >= n_aux).sum() + (ia[~sel] >= n_adm).sum())
    if g:
        ix = np.minimum(ix, n_aux - 1)
        ia = np.minimum(ia, n_adm - 1)
    rows = np.empty((n, H4))
    rows[~sel] = Fa[ia[~sel]]
    rows[sel] = Fx[ix[sel]]
    ab = int((~va[ia[~sel]]).sum() + (~vx[ix[sel]]).sum())
    return rows, sel, ab, g


@dataclass
class CellMember:
    """The member on one cell: eligibility, activity, the NULL and the
    per-seed quantiles, the submitted seed's transformed samples."""
    eligible: bool
    active: bool
    m0: float
    m: np.ndarray                    # (4,) the filter's medians
    lam_T: float
    G_T: float
    q_null: np.ndarray               # (4, 23)
    q_seed: dict                     # seed -> (4, 23) quantiles
    samples: list                    # the submitted seed's four transformed blocks
    abstentions: int = 0
    guard_hits: int = 0
    n_total: list = field(default_factory=list)
    n_finite: list = field(default_factory=list)
    n0_total: int = 0
    n0_finite: int = 0
    #: the week's FluSurv-NET probability this cell drew with (None: the
    #: identity; 0.0: the admissions half alone)
    w_aux: float | None = None
    #: samples of the submitted seed that drew a FluSurv-NET path
    n_aux_drawn: int = 0

    def q_mean(self) -> np.ndarray:
        return np.mean(np.stack([self.q_seed[s] for s in self.q_seed]), axis=0)


def member_for_cell(x0, xh: list, pool: dict, asof: date, fips: str, *,
                    w: float = W_PRODUCTION, seeds=SEEDS,
                    submitted_seed: int = SUBMITTED_SEED,
                    aux_pool: dict | None = None, w_aux="auto",
                    p_adm=None, p_aux=None) -> CellMember:
    """The member on one cell: `submitted_seed`'s transformed samples and
    every seed's 23 finite-only quantiles.

    `xh` are the four forecast blocks in PHYSICAL order; `pool` the
    admissions half from flubnf.oracle_bank (rule 1 with G_mid (n, 4), or
    rule 0); `fips` the RNG key's two-character FIPS. Without `aux_pool`:
    the admissions-only member (LB). With it (oracle_mix.shrunk_pool): the
    shipped mixture (LBGH); `w_aux` "auto" = oracle_mix.resolve_w_aux, a
    number or None (identity) for research controls.

    Ineligible cell or no admissible half: the identity (NULL quantiles for
    every seed, samples untouched, active False).

    RESEARCH (the level screen): `p_adm` / `p_aux`, one weight per donor of
    that half, draw by weighted_index (mixture_rows); None for a half is its
    registered draw.
    """
    for p, half, name in ((p_adm, pool, "p_adm"), (p_aux, aux_pool, "p_aux")):
        if p is not None and (half is None or len(p) != int(half["n"])):
            raise ValueError(f"{name} needs one weight per donor of its half")
    if aux_pool is None:
        wa = 0.0 if _admissible(pool) else None
    elif isinstance(w_aux, str):
        if w_aux != "auto":
            raise ValueError(f"w_aux must be 'auto', a number or None, got {w_aux!r}")
        from . import oracle_mix as MX
        wa = MX.resolve_w_aux(_admissible(pool), _admissible(aux_pool))
    else:
        wa = None if w_aux is None else float(w_aux)
        if wa is not None and not 0.0 <= wa <= 1.0:
            raise ValueError(f"w_aux must lie in [0, 1], got {wa}")
        if wa is not None and ((wa < 1.0 and not _admissible(pool))
                               or (wa > 0.0 and not _admissible(aux_pool))):
            raise ValueError(f"w_aux {wa} draws from a half that is not admissible")
    c = cell_quantities(x0, xh)
    x = c['x']
    null_q = c['q_null']
    seeds = tuple(int(s) for s in seeds)
    identity = CellMember(
        eligible=c['eligible'], active=False, m0=c['m0'], m=c['m'],
        lam_T=c['lam_T'], G_T=c['G_T'], q_null=null_q,
        q_seed={s: null_q.copy() for s in seeds}, samples=list(x),
        n_total=c['n_total'], n_finite=c['n_finite'],
        n0_total=c['n0_total'], n0_finite=c['n0_finite'], w_aux=None)
    if not c['eligible'] or wa is None:
        return identity
    cell = {'lam_T': c['lam_T'], 'G_T': c['G_T'], 'o': c['o']}
    Fa = va = Fx = vx = None
    if wa < 1.0:
        Fa, va = factors(cell, member_levels(c, pool, w))
        assert np.isfinite(Fa).all() and (Fa > 0).all(), (fips, asof)
    if wa > 0.0:
        Fx, vx = factors(cell, blend(c['G_T'], aux_pool['G_mid'], w))
        assert np.isfinite(Fx).all() and (Fx > 0).all(), (fips, asof)
    n_adm = pool['n'] if Fa is not None else 0
    n_aux = aux_pool['n'] if Fx is not None else 0
    lengths = {len(a) for a in x}
    if len(lengths) != 1:
        raise ValueError(f"{fips} {asof}: the four forecast blocks differ in "
                         f"length ({sorted(lengths)}); a torn record is not transformed")
    n_paths = len(x[0])
    q_seed, samples, absten, guard, n_drawn = {}, None, 0, 0, 0
    for s in seeds:
        if wa == 0.0:
            u, v = uniforms(s, asof, fips, n_paths), None
        else:
            u, v = two_uniforms(s, asof, fips, n_paths)
        rows, changed, ab, g = mixture_rows(
            Fa, va, Fx, vx, u, v, wa, n_adm, n_aux,
            p_adm=p_adm if Fa is not None else None,
            p_aux=p_aux if Fx is not None else None)
        guard += g
        absten += ab
        out = np.empty((H4, len(QL)))
        xs = []
        for hi in range(H4):
            xp = x[hi] * rows[:, hi]
            xs.append(xp)
            out[hi] = finite_quantiles(xp)
        q_seed[s] = out
        if s == submitted_seed:
            samples = xs
            n_drawn = int(changed.sum())
    if samples is None:
        raise ValueError(f"the submitted seed {submitted_seed} is not among the seeds run {seeds}")
    return CellMember(
        eligible=True, active=True, m0=c['m0'], m=c['m'],
        lam_T=c['lam_T'], G_T=c['G_T'], q_null=null_q, q_seed=q_seed,
        samples=samples, abstentions=absten, guard_hits=guard,
        n_total=c['n_total'], n_finite=c['n_finite'],
        n0_total=c['n0_total'], n0_finite=c['n0_finite'],
        w_aux=wa, n_aux_drawn=n_drawn)

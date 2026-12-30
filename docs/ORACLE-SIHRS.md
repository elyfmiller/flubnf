# The Oracle SIHRS

The mechanistic member the console submits as `NAU_PyBNF-OracleSIHRS`
(internal key `pf`, `app/core/submit.MODEL_ABBR`). It is the particle
filter exactly as it runs today, plus ONE post-fit step on the filter's
stored forward samples: each stored sample path has its growth replaced by
the geometric mean, at weight one half, of the filter's own origin growth
and one donor growth path drawn from a calendar-matched bank of past
seasons' admission growth. The step is fully specified by the frozen
pre-registration `PREREG_oracle_member_FROZEN.md` (research tree
`groundhog-beta/oracle_member`, version 2 with addendum A1, sha256
`67c9fa49a195908312f34ca783b21d85377759309df14461f86fbfd54d30c56f`), and
that hash is written into every week's provenance
(`flubnf.oracle.PREREG_SHA256`). Section numbers below are that
document's.

Since 2026-09-23 the member ships on the Groundhog's own donor bank (bank
change B2, section 5b): the admissions pool described in section 1 is one
half of it, unchanged, and a FluSurv-NET half is the other. Sections 1 to
5 describe the admissions half and the machinery both halves share. Since
2026-10-01 the member covers the US national cell too (addendum A3,
section 5c); before that the US row was the filter alone.

Vocabulary of this repository: a MEMBER is one of the two models the
console submits (the Oracle SIHRS and the Groundhog); the ENGINE is the
PyBNF that runs the Liu-West filter: public PyBNF (lanl/PyBNF,
`job_type = lwf`), the default since the switch to the public engine, or
the lab's PyBNF fork (`fit_type = pf`), the fallback (docs/ENGINE.md); the
STORED WEEK is `weeks/<T>/samples.json.gz` under a season root; the
STORAGE BOUNDARY is
`app.core.retro.read_week_samples` / `write_week_samples`, where
`app.core.horizons` translates between the stored keys and the canonical
ones. The step touches none of those conventions.

## 1. What the member is (sections 3, 4.1, 4.2, 4.3 LB, 10.3)

For one cell (location, as-of Saturday T) the filter's stored samples
are x_ih over the sample paths i, h = 1..4 the physical forecast weeks;
block "0" is the anchored origin. From the filter's own output alone:

    m_0   = median of the finite entries of the origin block
    m_h   = the 0.5 entry of the finite-only quantile vector of block h
    lam_T = ln(m_1 / m_0)     the filter's own first-week growth
    G_T   = gamma + lam_T     the filter's G at the origin instant, gamma = 7/3.2
    o_h   = ln(m_h / m_0)     the filter's own cumulated log path

A cell is eligible when m_0 > 0, m_1..m_4 > 0 and G_T > 0; no guard on the
size of lam_T (S3). A date is active when the week's donor pool is
admissible under the identity rule (below). On every cell that is not
active the member is the identity: the filter's samples untouched.

The donor pool (section 3, the FBASE rule of bank change B1) is built
from the week's own hub vintage file by `flubnf.oracle_bank`: for every
(location, week W) of a strictly earlier, non-excluded season within two
epiweeks of T's epiweek (the library's own donor rule,
`flubnf.analogue`), whose eight raw weeks W-1..W+6 are reported and
positive, whose four weeks W-1..W+2 are all at or above 10 admissions
(the window the origin stamp reads), every week of which lies in a
strictly earlier season (the season-crossing rule), with G_inst(W) > 0 and
finite midpoint stamps, the bank holds the origin stamp G_inst(W) and the
four midpoint stamps G_week(W+k), k = 1..4, from the centred three-point
smoother of the log counts. Fewer than two donor seasons or fewer than 30
paths makes the admissions half inadmissible (the 2023-24 targets, which
have one donor season); with the shipped bank the week is the identity
only when the FluSurv-NET half is inadmissible too (section 5b). All rows are pooled across locations, the US row included.

Each stored sample path draws one donor path (one uniform per sample path
from numpy's default_rng on [seed, season index, T's ordinal, FIPS], d_i =
floor(u_i n)) and its four segment levels are the geometric blend

    ln G_k = w ln G_T + (1 - w) ln Ghat_d(W + k - 0.5),   k = 1..4,  w = 0.5.

The closed form of 4.2 under reading F (the filter's own state at T)
gives the cumulated log median path

    P_h(d) = lam_T - ln phi(lam_T) + sum_{i<h} lam_i(d) + ln phi(lam_h(d)),
    lam_k = G_k - gamma,  phi(x) = (exp(x) - 1) / x,

and the REPLACE factor F_h(d) = exp(P_h(d) - o_h) multiplies the stored
sample: x'_ih = x_ih F_h(d_i). The stored spread rides on the new median
path and the donor draw adds the donors' spread of level. The filter's own
median path after the first week is divided out at every weight: the new
path uses only lam_T and the donor's stamps, so a turn inside the four
weeks can come only from the donors. At w = 1 the median path is
m_0 exp(h lam_T), the first-week growth held, not the filter's own path. Five seeds are
run (2026091801 to 2026091805, S14); the submitted quantiles are the first
seed's realisation and the other four are logged for the season-end
reading. The registered secondary weight, w = 0.25 (A1 (2)), is logged
beside the primary every week and ships nothing.

Where the code lives:

| what | where |
|---|---|
| the bank: estimators, the FBASE rule, the collector, the written pool and its manifest and digest | `flubnf/oracle_bank.py` |
| the member: cell quantities, the closed form, the draw, the transform, the quantiles | `flubnf/oracle.py` |
| the step at the storage boundary, the provenance, the plain-filter switch | `app/core/oracle.py` |
| the two call sites, right after `pf_engine.collect()` | `app/core/retro.run_week`, `app/ui/pipeline._run_all` |
| the backfill and the reproduce | `app/core/oracle_backfill.py`, `flubnf oracle backfill`, `flubnf oracle reproduce` |

The step runs on the STORED filter samples after `collect()` and never
inside the engine; `app/core/engines/pf.py` is unchanged by it.

## 2. Horizons (A1 (4))

The library counts physical weeks; the app is canonical above the storage
boundary; the hub's rows carry FluSight horizons. The mapping, which every
week's oracle.json repeats:

| stored block | canonical key (app) | library week | FluSight horizon | target_end_date |
|---|---|---|---|---|
| "0" (the as-of week; m_0 is its median) | ORIGIN | origin | -1 | T (never a hub row) |
| "1" | "0" | 1 | 0 | reference_date |
| "2" | "1" | 2 | 1 | reference_date + 7 |
| "3" | "2" | 3 | 2 | reference_date + 14 |
| "4" | "3" | 4 | 3 | reference_date + 21 |

with reference_date = T + 7 days (`app.core.submit.hub_reference_date`,
the frozen join) and every hub-facing row produced by
`app.core.submit.quantile_rows` on the canonical dict, as before. The
stored convention is untouched: a backfilled root reads back through the
same boundary as every other.

## 3. How a week's provenance reads

Beside every stored week (`weeks/<T>/oracle.json`) and in every console
run's workroot, with the pool under `oracle_bank/` next to it:

    applied            true; "member": "Oracle SIHRS"; "reading": "F"; "transform": "REPLACE"
    prereg_sha256      the frozen document's hash; b2_sha256 and addendum_a2_sha256
                       beside it (section 5b), and addendum_a3_sha256 (section 5c)
    bank.label         "admissions-fbase@<digest8>+flusurv@<digest8>": the admissions
                       pool's content digest and the committed FluSurv-NET bank's, the
                       stamp the Groundhog writes for its own bank ("flusurv@06eff6a7");
                       bank.admissions and bank.flusurv carry each half's pool, digest,
                       counts and rule, bank.mixture the state and w_aux (section 5b);
                       the manifests beside the pool files carry the full digests and
                       the readers verify them
    vintage.sha256     the hub vintage file the pool was built from, and its newest row
    rule               FBASE: count floor 10 on W-1..W+2, path weeks W-1..W+6, bandwidth 2,
                       min donors 30, min donor seasons 2, the registered exclusions, the
                       identity rule, the season-crossing rule, the guards, gamma, the smoother
    w, w_secondary     0.5 and 0.25
    seeds              the five; submitted_seed 2026091801
    trimmed_weeks      k per location (from cells.json when the week has one, else the
                       spec) and where it came from; m_0 and y_T are compared per location
    cells              locations, eligible, active, the identity cells, the ineligible
                       cells, outside_member (a location without a FIPS key; empty on a
                       hub run since addendum A3, which brought the US cell in; a week
                       stored before it lists US here)
    locations.<name>   fips, rng_key (the FIPS, "0" for the US cell), eligible, active,
                       k, m_0, y_T, m_0 / y_T, the medians m_h,
                       lam_T, G_T, sample counts, abstentions, guard hits, a reason
    quantiles          the NULL (the filter's own), the primary per seed and its seed
                       mean, the secondary per seed and its seed mean; keyed by FluSight
                       horizon "0".."3" with the library week beside each; unrounded

A week that ran the plain filter carries `applied: false` and the reason.
The console run's outcome and results.json carry the bank label under
`oracle`; the ledger's settings line reads "Oracle step".

## 3b. A season's Oracle SIHRS: replay it in the console

Nothing is kept for a retrospective to be assembled from: no fits, no
forecasts, no particles. A season's Oracle SIHRS is made by replaying it,
the way a live week is made: the Retrospective tab, a season, the preset
"Oracle SIHRS and the Groundhog", Run (or `flubnf retro <season>`). Each
week (`app.core.retro.run_season` -> `run_week`) the particle filter is
fitted from the season start (August 1) through that as-of week on that
week's vintage, the Oracle step is applied with that week's vintage and
donor pool, the console's output floor after it (`app/core/floor.py`, as
a submission carries it), and the week is stored with oracle.json beside
it (section 3). run_meta.json records `settings.oracle = "applied"` and
`settings.output_floor = "applied"` (a season stored before replays
applied the floor has no such key), and the season is titled the Oracle
SIHRS on the Retrospective index and its season page
(a tree with no oracle.json and no such record, as every sealed record
is, reads "SIHRS (Liu-West filter)"). Scoring, the season player and the
season report read the replayed tree like any other.

## 4. The plain filter: a research run (the Groundhog precedent)

The un-informed filter is reachable the way the bare calendar analogue is
(`--aux none`): as a research arm with its submission withheld, not a
model tile, not a setting that stays set, not on the site.

    flubnf retro 2026-27 --oracle none          a replay storing the plain filter under pf

Such a replay is finished with the same command: a resume that would take
the step for its remaining weeks is refused, and the other way round.

For a console run, clearing **Oracle donor step** under the SIHRS on
Forecast posts the field `oracle=none`. It is one run's choice: the form goes back to on once that
run starts, on the visit after a refusal, and after a restart. A re-run
passes what its ledger row recorded.
Under it the filter's own samples are stored as `pf`, its file is an
export under its own name (`export/FluBNF-SIHRS/`), no Oracle SIHRS file
is written, the run is a research run everywhere the ledger shows it and
it never archives as the date's forecast, and oracle.json says the step
was not applied.

Under the default, a replay's stored week holds the member under `pf`
and the Groundhog under `analogue`, and nothing else: the filter's own
samples are not stored. Its 23 quantiles per location and horizon are in
the week's oracle.json (`quantiles.null`), which is all the paired
comparison and the season-end reading need. A live console run keeps the
filter's samples as `pf_filter.json.gz` in its workroot, the courtesy copy
the 2026-27 shadow run reads; the console's weekly pages do not show it.

**Scored in the Retrospective (from 2026-09-30, Ely's decision).** Since
the Oracle step changes the filter's output, a replay's season page also
scores the Liu-West filter alone, as its own model beside the Oracle SIHRS
and the Groundhog: a tile, a column of the per-state table, a cumulative
line, and a player toggle (on at first; the season's remembered choice
wins). Its quantiles are the week's
`quantiles.null` with the output floor the Groundhog gets
(`app/core/floor.py` `floor_quantiles`), stored in the week's quantile
sidecar as `pf_filter` (`app/core/retro_store.py` `filter_quantiles`), so
no second replay is needed and it scores on exactly the Oracle SIHRS's
cells. The floor therefore acts on the filter's stored quantiles, and on
the member's forecasting sample; the page's "i" says so. In a replay with
spread narrowing (section 6b) the member was narrowed and `quantiles.null`
was not, so the filter's tile also gives its relWIS "with the same
narrowing": the null's quantiles narrowed by the week's `narrowing.k`, then
floored (`narrowed_filter_quantiles`, model `pf_filter_narrowed` in
scores.json). That is the figure to compare with the member's; it shows
only when it covers every cell the filter has. Nothing is written to
oracle.json for it, and no stored score of the filter moves.
A season scored before this is rescored once when its page next
opens. Before addendum A3 it has no US figure: the step left the fitted
US row outside the member, so that row is already the filter alone. Since
A3 (section 5c) `quantiles.null` carries US too, and the filter's US cell
is scored apart from the pooled figures like every US cell; the season
page shows that US figure only for a season whose every week was stored
since A3, and n/a otherwise. Weeks without the step (a replay with
`--oracle none`, a sealed record) have no such member. It is never
submitted and never on the public site; the plain-filter research run
above is unchanged.

## 5. Backfill and reproduce: a verification tool

The two `flubnf oracle` commands are for verification only: they prove
that the app's code reproduces the registered screens from the forecasts
those screens saved, without a refit. They are not how a season is run or
viewed; that is a console replay (section 3b), and a backfilled root is a
research directory the console does not show.

`backfill` computes the member for every stored week of a season root,
from the stored samples and no refit, into a NEW root:

    flubnf oracle backfill 2025-26 --source <season root> --out <new root>

The source's `pf` must be the plain filter: a root with a week that took
the step is refused, `--force` or not. A week's oracle.json says so; for a
week without one, the root's run record does, or a `pf_filter` in its
samples. The destination may not be the source, inside it, inside the
repository's app/state (the sealed and live trees) or a non-empty tree
(unless `--force`). Each week is read through the storage boundary and written
back through it: `pf` the member, `pf_filter` the source's pf verbatim,
`analogue` verbatim, the sidecar, oracle.json (with the source file's
sha256 folded in) and the pool. Keeping `pf_filter` (the default,
`--no-keep-filter` drops it) is the research root's choice; a replay's
stored week does not carry it (section 4). The hub the process reads (FLUBNF_HUB)
supplies the vintages.

`reproduce` scores a backfilled root with the app's own scorer and prints
relWIS beside the screen's tables:

    flubnf oracle reproduce <new root>/2024-25 <new root>/2025-26 \
        --source <grid>/2024-25 --source <grid>/2025-26 \
        --screen <screen>/screen_scores.json

The scorer is `app.core.retro.score_season` (the same cell rule and
baseline construction every console figure uses; since 2026-09-25 that
is FluSight's rule, which also scores a truth of 0 and a median of 0),
pooled through `app.core.us_national.pooled_frame`; the numbers are printed per season
and over the seasons together on the record definition (each member on its
own scored cells) and on the common set (cells where both stored members
scored), each with its cell count. `--source` scores a source root for
the NULL only when every week's sidecar is current, so the source is never
written. FLUBNF_HUB must be the hub whose truth and baseline files the
screen used.

The record, 2026-09-22: the stored grid kernel-regularizer/grid/J15 (the
screen's own surface) backfilled for 2024-25 (27 weeks) and 2025-26 (26
weeks) and scored against the pinned hub copy the screen used. relWIS,
ratio of WIS sums against the FluSight baseline, US excluded; the stored
member is the submitted seed's realisation, so the screen's seed-1 value
is the one to match and its seed mean is beside it. Scored under the cell
rule of that date (truth above 0 and a positive median); `reproduce` now
scores under FluSight's rule, which moves these figures at about the third
decimal, and the table stays as measured:

| scope | cell set | Oracle SIHRS | cells | screen LB seed 1 | screen LB seed mean | plain filter | cells | screen NULL | grid's calendar analogue | cells |
|---|---|---|---|---|---|---|---|---|---|---|
| 2024-25 | common | 0.7192 | 4,859 | 0.7192 | 0.7192 | 0.7944 | 4,859 | 0.7944 | 0.7561 | 4,859 |
| 2024-25 | record definition | 0.7192 | 4,859 | 0.7192 | | 0.7944 | 4,859 | | 0.7560 | 4,922 |
| 2025-26 | common | 0.7740 | 4,420 | 0.7740 | 0.7741 | 0.8426 | 4,420 | 0.8426 | 0.6180 | 4,420 |
| 2025-26 | record definition | 0.7740 | 4,420 | 0.7740 | | 0.8426 | 4,420 | | 0.6180 | 4,475 |
| both (active2) | common | 0.7409 | 9,279 | 0.7409 | 0.7409 | 0.8135 | 9,279 | 0.8135 | 0.7014 | 9,279 |
| both (active2) | record definition | 0.7409 | 9,279 | 0.7409 | | 0.8135 | 9,279 | | 0.7013 | 9,397 |

The last two columns are the grid's own second member, stored under
`analogue` and copied verbatim by the backfill: the bare calendar analogue
WITHOUT the FluSurv-NET donors (the grid ran no auxiliary preset; its
figures are the retired bare analogue's 0.756 and 0.618 on the console's
Methods page), not the Groundhog, whose own record is its separate
replay (the pooled form's 0.653 and 0.651 under the earlier cell rule;
the shipped form's, own-state weighting with size-matched donors, 0.627
and 0.645 under FluSight's cell rule and 0.642 over the three seasons,
in README, Measured record). The filter's
scored cells are a subset of the analogue's, so the record definition
and the common set coincide for the mechanistic member (the screen's
9,279 common cells on active2; its 15,300 native cells include
the 2023-24 identity season, not backfilled here). The Oracle SIHRS
equals the screen's seed-1 value to machine precision on every scope and
the plain filter equals the screen's NULL likewise; the screen's pooled
figures with 2023-24 (LB 0.7610, NULL 0.8188 on 15,300 cells) are the
same numbers with the identity season added. The 2024-25 and 2025-26
seasons are 24 and 22 scored as-of dates; the three dates of each season
without a FluSight-baseline file score no cell, as on the screen.

## 5b. The shipped donor bank (bank change B2, addendum A2)

The lead decided on 2026-09-23 to ship the member on the Groundhog's own
donor bank: `PREREG_oracle_member_ADDENDUM_A2.md` (sha256
`85ac546416bbb20ed1b87ce9289f50645ff1e22169b0bed9ae0a054e3e449f27`,
`flubnf.oracle.ADDENDUM_A2_SHA256`, a separate file so the frozen
document's hash does not move) records it, for the member that
`b2/PREREG_b2_FROZEN.md` specifies (sha256
`2ce3564622296f490a435b773a3b34d431d889b3e0d4fe4b32ff6aeb8ede9249`,
`flubnf.oracle.B2_SHA256`, every blank at its printed recommendation). All
three hashes are written into every week's oracle.json. The member is
called LBGH in the research record; the hub model name does not change.

The bank (`flubnf/oracle_mix.py`, stream `admissions-fbase+flusurv`):

* The ADMISSIONS HALF is the pool of section 1, unchanged: the FBASE rule
  on the week's own hub vintage.
* The FLUSURV-NET HALF is the committed bank the Groundhog splices,
  `data/banks/flusurv.json`, read by `flubnf.bank.read`, which verifies the
  content digest (06eff6a7) and raises on a mismatch. Its donor cells are
  the Groundhog's shared selection, `flubnf.analogue.donor_paths(...,
  length=6, with_keys=True)` over `_donor_cells` (strictly earlier season,
  the registered exclusions, within two epiweeks with week 53 at 52.5, six
  forward cells present by date arithmetic); a path then also needs its
  W-1 cell (the smoother reads it), the season-crossing rule and the
  guards. There is no count floor (a rate per 100k has none); the three
  network aggregates and the two New York sites are donors, as the
  Groundhog treats them. The stamps are the admissions half's smoother
  (`flubnf.oracle_bank.estimate_G`) on the location's weekly rate series,
  at the path table's five decimals. A half is admissible with at least
  30 paths.
* THE SHRINK. The FluSurv-NET growth is scaled by the Groundhog's own
  factor, `flubnf.analogue.fit_log_ratio_shrink` fitted for the target
  season on the week's own admissions vintage (the engine's shrink =
  "auto"), applied as G' = gamma + shrink * (G - gamma). It moves a little
  with the vintage: 0.861 to 0.864 on 2023-24 targets, 0.977 to 0.980 on
  2024-25, 0.974 on 2025-26. A shrink that cannot be fitted raises.
* THE MIXTURE. Identity rule R_EITHER: the week is active when either
  half is admissible; w_aux, the chance a sample path's donor comes from
  the FluSurv-NET half, is 0.5 when both are, 1 when only the FluSurv-NET
  half is, 0 when only the admissions half is. The draw uses a SECOND
  uniform stream on the frozen generator: sample i keeps its admissions
  donor floor(u_i n_adm) unless v_i < w_aux, in which case it draws the
  FluSurv-NET path floor((v_i / w_aux) n_aux). Half of every cell's samples
  therefore carry exactly the admissions-only member's donor, and that
  member is recovered bitwise at w_aux = 0.

On the record's 85 as-of dates both halves are admissible on 52, the
FluSurv-NET half alone on 28 (2023-24 up to the end of March: only one
earlier NHSN season, 2022-23, is admissible there), the admissions half
alone on one (2025-06-14, unscored), and neither on the four April dates
of 2023-24, where the step leaves the filter unchanged. On the two active
seasons the admissions half holds 117 to 748 paths per week and the
FluSurv-NET half 23 to 1,090.

The week's provenance (section 3) records the bank label
`admissions-fbase@<pool digest8>+flusurv@06eff6a7`, both halves' pool
sizes and digests (the FluSurv-NET table is written beside the admissions
one as `oracle_bank/flusurv_paths_<T>.csv` with its manifest), the shrink
and the seasons it was fitted on, the mixture state and w_aux, per
location its state and how many samples drew a FluSurv-NET path, and per
seed the shipped member, the registered w = 0.25 secondary on the same
bank, and the admissions-only member (LB), logged beside them as
addendum A2 (2) asks. The plain filter stays reachable as the research
option `oracle = none`.

Bitwise against the B2 screen (`b2/results/arms_by_date`), run
2026-09-23 on every one of the 85 record dates from the stored grid
samples and the pinned hub vintages: the library's FluSurv-NET pools equal
the screen's written pools by content digest and file bytes, every count
of `calibration_b2.json` and the 85 shrink values exactly; the member per
seed equals the screen's LBGH on 88,400 (seed, location, horizon) blocks
and its LB25GH on 88,400, 0 differing; the admissions-only member equals
the B2 screen's reproduction on 88,400 blocks and the frozen screen's LB
and LB25 on 47,840 blocks each (the 46 dates it stored), 0 differing; the
mixture at w_aux = 0 equals the admissions-only member on 55,120 blocks.
The 1,682 cells that have six forward cells but no W-1 cell (summed over
the 85 dates) are exactly the difference between the shared selection's
six-week paths and the eight-week path; the selection itself agrees with
the screen's own loop on every date. `tests/test_oracle.py` and
`tests/test_oracle_mix.py` keep a subset of dates in the suite;
`FLUBNF_ORACLE_FULL=1` runs all of them.

The numbers, from the B2 screen (`b2/results/screen_b2_scores.json`,
common cells, relWIS against the FluSight baseline as a ratio of WIS sums,
US excluded, seed mean over the five seeds):

| scope | cells | Oracle SIHRS (shipped bank) | admissions-only member | plain filter |
|---|---|---|---|---|
| 2023-24 | 6,021 | 0.7667 | 0.8395 (the identity) | 0.8395 |
| 2024-25 | 4,859 | 0.6975 | 0.7192 | 0.7944 |
| 2025-26 | 4,420 | 0.7813 | 0.7741 | 0.8426 |
| 2024-25 and 2025-26 (active2) | 9,279 | 0.7307 | 0.7409 | 0.8135 |
| three seasons (pooled3) | 15,300 | 0.7380 | 0.7610 | 0.8188 |

The shipped bank against the admissions-only one (claim B2-1, active2):
-0.0103, reading interval
-0.0289 to +0.0084, UNRESOLVED; by
season -0.0217 in 2024-25 and +0.0072 in 2025-26, the advantage
concentrated on five December and January dates (without them the sign
flips). In 2023-24 the member is active for the first time: -0.0728
against the plain filter, UNRESOLVED. Against the shipped Groundhog on the
same cells (0.6524 on active2) the member remains worse, +0.0782 (reported
only). THE CAVEAT that travels with every figure: choosing this bank over
the admissions-only one was the lead's decision (addendum A2) on a screen
that did not resolve it, 0.7307 against 0.7409 with an interval that
includes zero, taken on the pooled and by-season point estimates, the
2023-24 coverage the admissions-only member cannot provide, and the wish
to give the Oracle SIHRS the Groundhog's donor information. The screen is
a frozen-specification replication on seasons the family had been looked
at on; the 2026-27 season is the prospective test, and its shadow run
logs the shipped member first with the admissions-only member, the w =
0.25 secondaries and the calendar placebos beside it.

Reproduced with the app's own scorer, 2026-09-23: the three seasons
backfilled with the shipped bank from the stored grid (`flubnf oracle
backfill <season> --source <grid>/<season> --out <dir>/<season>`, 32, 27
and 26 weeks) and scored against the pinned hub copy the screen used by

    flubnf oracle reproduce <dir>/2023-24 <dir>/2024-25 <dir>/2025-26 \
        --source <grid>/2023-24 --source <grid>/2024-25 --source <grid>/2025-26 \
        --screen <b2>/results/screen_b2_scores.json

(given the B2 screen's file, the reproduce prints its LBGH tables beside
its own). The stored member is the submitted seed's realisation, so the
screen's seed-1 value is the one to match:

| scope | Oracle SIHRS, common | cells | record definition | cells | screen LBGH seed 1 | screen LBGH seed mean | plain filter | cells | grid's calendar analogue, record | cells |
|---|---|---|---|---|---|---|---|---|---|---|
| 2023-24 | 0.7668 | 6,021 | 0.7668 | 6,021 | 0.7668 | 0.7667 | 0.8395 | 6,021 | 1.0449 | 6,063 |
| 2024-25 | 0.6975 | 4,859 | 0.6975 | 4,859 | 0.6975 | 0.6975 | 0.7944 | 4,859 | 0.7560 | 4,922 |
| 2025-26 | 0.7811 | 4,420 | 0.7811 | 4,420 | 0.7811 | 0.7813 | 0.8426 | 4,420 | 0.6180 | 4,475 |
| active2 | 0.7306 | 9,279 | 0.7306 | 9,279 | 0.7306 | 0.7307 | 0.8135 | 9,279 | 0.7013 | 9,397 |
| three seasons | 0.7380 | 15,300 | 0.7380 | 15,300 | 0.7380 | 0.7380 | 0.8188 | 15,300 | 0.7714 | 15,460 |

The Oracle SIHRS equals the screen's seed-1 value to machine precision on
every scope (differences at most 3.3e-16) and the plain filter the
screen's NULL likewise; the seed mean differs by the seed noise (at most
2.2e-4, in 2025-26). The member's scored cells equal the filter's, so its
record definition and the common set coincide (6,021 + 4,859 + 4,420 =
15,300). The last two columns are the grid's own bare calendar analogue,
copied verbatim by the backfill, not the shipped Groundhog.

## 5c. The US national cell (addendum A3)

The lead decided on 2026-10-01 to apply the step to the US national cell
from the first 2026-27 week: `PREREG_oracle_member_ADDENDUM_A3.md` (sha256
`8a3552bc28a37565ab85aa36a76fd336ce0f02e69e7bcdb4a7030fe3926b3e7b`,
`flubnf.oracle.ADDENDUM_A3_SHA256`, a separate file again, so no earlier
hash moves) records it. The hash joins the other three in every week's
oracle.json.

What changed. `apply_week` used to keep every location without an integer
FIPS key outside the member, which in a hub run meant the US row alone:
stored and submitted as the filter made it. Now the US cell goes through
the registered step exactly as a jurisdiction does, same reading, weight,
bank, seeds, identity and eligibility rules, under the RNG key
`flubnf.oracle.US_KEY` = "0" for its two uniform streams (the streams are
keyed by the integer FIPS and no jurisdiction has 0). The provenance
records `rng_key` per location and the US cell's state like any other;
`outside_member` is empty on a hub run. Nothing else moves: the donor pool
already held the US rows of earlier seasons, the states' numbers are
unchanged, and the pooled headline still scores the US cell apart
(`us_national.POOLED_INCLUDES_US`).

Why. The filter alone turns down early in every season because the pinned
initial infected fraction depletes the model's susceptibles; the step is
what corrects that in the states, and the US row had no step. The research
record is `us_national/README.md` in the research tree (sections 1 to 6).
On the US cell, FluSight's cell rule, relWIS as a ratio of WIS sums
against the FluSight baseline, five seeds within 0.001 of each other:

| season | cells | filter alone (shipped before A3) | with the step | 50 / 80 / 95% coverage before | after |
|---|---|---|---|---|---|
| 2023-24 | 120 | 0.724 | 0.656 | 0.48 / 0.87 / 0.97 | 0.75 / 0.94 / 0.99 |
| 2024-25 | 108 | 0.754 | 0.584 | 0.38 / 0.59 / 0.83 | 0.46 / 0.85 / 0.95 |
| 2025-26 | 108 | 0.871 | 0.763 | 0.24 / 0.47 / 0.73 | 0.29 / 0.65 / 0.93 |

As on the states, the gain is in the rise and the decline and the loss is
across the peak turn, and part of the 95% gain is wider upper bands at
h2 and h3. On the 2026-10-03 dry run the US medians move from 2,704 /
2,645 / 2,311 / 1,872 to 2,786 / 3,189 / 3,542 / 3,858 (the file's whole
numbers; `results.json` gives 2,785.7 / 3,189.5 / 3,542.3 / 3,858.1).

Checked on 2026-10-01, the day it was wired: on the dry run's stored filter
samples the new `apply_week` reproduces the shipped provenance of the six
fitted states bit for bit (every quantile block and location entry) and
gives the US cell the research script's numbers exactly; on the three
replayed seasons' stored US samples it equals the research computation on
every week (the fidelity record is in the research tree beside the
addendum).

Stores written before A3 keep their US row as the filter made it and say
so (`cells.outside_member` lists US). The console reads each stored week's
oracle.json (`us_national.us_step_week`; never `addendum_a3_sha256`, which
a week without the step carries too) and words the US row by era: the
step, the Liu-West filter alone, or a season that mixes the two, naming
the weeks of each (`us_national.PF_US_NOTES`). The season player reads
each week's; the weekly report carries no such note (its figures stand
alone, Ely's call of 2026-10-07).

## 6. The engine key

This key is the private engine's alone. On the public engine, the
default, no `pf_sampling_interval` line is written: the console
translates each cell's pf.conf for lanl/PyBNF (`app/core/engines/lwf.py`),
with one data row per week, and that engine needs no such key. On the
private engine, the fallback, `pf_sampling_interval = 1` is written into a
cell's pf.conf only when the installed engine's own source accepts it:
the quoted key must appear in pybnf/parse.py (the grammar that refuses an
unknown key) and in pybnf/config.py (the pf key set), which the upstream
tree a827e2f8 lists and the engine before it does not. Never assumed;
recorded per cell in cells.json. That key is what lets the a827e2f8 tree
fit a one-row .exp, the first fitted week of a season.

Engine line-up for the 2026-27 season. Since the switch to the public
engine, the default is public PyBNF: lanl/PyBNF at the merge commit
8410f794 (`job_type = lwf`), the same Liu-West filter, with bngsim 0.15.1
on Python 3.12, installed by hash from `engine-requirements.txt` in a venv
of its own (docs/ENGINE.md, "The public engine (the default)"). The switch
is Ely's decision of 2026-11-09, made before the planned acceptance run;
the evidence for it is in-house and retrospective (docs/ENGINE.md). Its
pinned build is judged by `lwf.is_pinned`. Before the switch, production
was the fork's `feature/particle-filter` branch at 2fdadee0 (archive
`pybnf-pf-2fdadee0.tar.gz`) on bngsim 0.15.1. It stays installed as the
fallback for two rounds after the switch, still pinned at 2fdadee0
(`engine_build.PRODUCTION_ENGINE_COMMIT`), and runs only on a copy
switched to it (`./setup_engine.sh --private`, or `setup.ps1 -Engine
private`). The rest of this paragraph is about that private engine. It
does not have `pf_sampling_interval`; the console leaves the key out
there. The engine PR (3a39d0d1, into the private upstream's
`feature/bngsim`) was measured on 2026-09-24: byte-identical on the two
reference cells, saved clouds load both ways, and the extra
`pf_sampling_interval = 1` the console writes for it is inert. The four
pf keys it drops (`pf_shrink`, `pf_forecast_jitter`, `pf_binom_neff_cap`,
`pf_mean_scale_column`) are never written by the production conf (only by
research, two-strain and reporting-model runs); the public engine has no
counterpart for them, and refuses a cell that sets one. The lab Mac keeps
2fdadee0 for sealed numbers and research; bngsim 0.16 is not adopted on
either engine until measured against 0.15.1.

## 6b. Spread narrowing: the research knob `oracle.narrow`

The member's bands were the widest in the FluSight field in the
2026-10-17 round (its horizon-3 95% band 25x the median against a field
median of 3.6x), and the cause is the filter's own early-season forecast
cloud under the expected-total seed, which the step multiplies by about
1.5-2x (docs/team/submission.md, 2026-10-16). The knob narrows the member
after the step: the submitted seed's samples of each horizon are scaled
about their finite median, `x' = m (x / m)^k` (`flubnf.oracle.narrow`),
so the median is untouched, a value ten times the median becomes `10^k`
times it, zeros stay zero and the map is monotone; the recorded primary
quantiles follow the same rule (`narrow_quantiles`) and the record keeps
the unnarrowed quantiles beside them (`quantiles.primary.unnarrowed`)
together with `narrowing.k`. The origin block, the logged secondary and
admissions-only members and the null are not narrowed. Every cell is
narrowed, the identity cells included (not eligible, or no admissible
pool: their submitted samples are the filter's own, and the screen below
scored the stored record's every cell, identity ones among them), so on
an identity cell the narrowed primary record differs from the null while
`unnarrowed` still equals it. The recorded quantiles and the quantiles of
the narrowed samples agree to interpolation precision. `K_PRODUCTION =
1.0` is the registered form; a run at another value is a modified run
(the override and its reason, as for every knob) until the default
changes with the card.

Without the step there is no member to narrow, and `oracle.narrow` does
nothing. The filter's own forecast then has its own setting, `pf.narrow`
("Filter spread narrowing", 1 by default): the same rule on each forecast
horizon's samples, before the output floor (`app/core/oracle.py`
`narrow_filter`). `flubnf retro --oracle none --knob pf.narrow=<k>` sets
it; no form shows it, because it can only narrow and the screen below says
the filter's spread is, if anything, too small already. Its default is its
own constant (`flubnf/oracle.py` `FILTER_K`), so `K_PRODUCTION` can change
without narrowing a run that has no member. The week's oracle.json records it (`narrowing`), beside `filed_as`,
the name of the forecast the week does hold. Leave it at 1 unless your own
replay says otherwise: the screen below was made on the member, and the
filter alone goes the other way. On the stored 2024-25 replay (27 weeks,
4,992 cells, US excluded) its relWIS is 0.798 at 1, 0.803 at 0.95, 0.810 at
0.9, 0.819 at 0.85, 0.830 at 0.8 and 0.856 at 0.7. Its 50, 80 and 95%
intervals cover 0.38, 0.66 and 0.85 at 1 and 0.28, 0.50 and 0.70 at 0.7.

The screen that motivates it (the Submission lane, 2026-10-16, on the 44
stored replay weeks of 2023-24 to 2025-26 under the stage rule at w =
0.25, 9,152 cells, the scorer reproducing the record at k = 1): pooled
relWIS 0.720 / 0.736 (natural / log) at k = 1, 0.678 / 0.724 at 0.8,
0.671 / 0.727 at 0.7, 0.675 / 0.737 at 0.6; coverage 50 / 80 / 95 from
0.62 / 0.90 / 0.99 to 0.47 / 0.76 / 0.93 at k = 0.7; every block and
every horizon better on the natural scale at 0.7, the log scale a wash;
leave-one-season-out picks 0.7, 0.7 and 0.6; cluster bootstrap by week
puts the k = 0.7 gain at 0.049 (95% CI 0.025 to 0.079). The structural
fix, the filter's early tail, is engine work and separate.

## 6c. The upper-tail cap: the research knob `output.tail_cap` (both members)

Spencer Fox's red-flag rule for the NAU ensemble (2026-10-21) reads each
forecast's 97.5% quantile at horizon 3 against the jurisdiction's recent
level and flags a value above about 30 times it. On the 2026-10-24 round
both members failed it in a handful of small-count states (the Oracle
SIHRS's filter tail, which the narrowing at 0.7 had not closed there; the
Groundhog's erratic own-state donor histories), while their medians sat
with the other members'. The cap is the output-stage answer, the same
shape as the narrowing: a limit on the hub rows, not a change inside either
member. It is not only a backstop for implausible values: at 10 times the
larger level, the shrink form pulled in all 53 locations of one member in
runs of the 2026-11-28 and 2026-12-19 rounds (a shrink run records how
many).

`output.tail_cap = n` (Model settings, the output group; 0 = no cap, the
registered form `flubnf.tailcap.CAP_PRODUCTION`) clips, in every
(location, horizon) quantile block of both members' files, the levels
above 0.5 at `n` times the recent level (the mean of the last three
reported weeks at the forecast date, `flubnf.tailcap.RECENT_WEEKS`), and
never below the block's own median. The median and every lower quantile
are untouched; clipped levels tie at the limit, so the block stays
monotone; a jurisdiction whose recent level is 0 or unknown is left alone.
`output.tail_mode` chooses the form: `clip` (the registered default,
`flubnf.tailcap.MODE_PRODUCTION`) clips the levels above the median at
the limit, so they tie there; `shrink` (Ely, 2026-10-22) is the
location-wide form: the exponent the worst horizon needs to bring its
97.5% quantile to the limit, k = ln(L/m)/ln(q/m), is applied to every
horizon of that location above the median, q' = m (q/m)^k, so the band
keeps its fan across the weeks and only the worst horizon touches the
limit. On the replays the clip scores a little better over whole seasons
and the shrink better in September-October weeks (the Groundhog's
September-October relWIS 1.02 to 0.91 at 15x, 0.82 at 10x). A run that
writes horizon -1 rows caps them too, so that week can set the exponent.
With `output.tail_cap` at 0 the form, the level and the floor change
nothing: a run does not record them, and they do not name its files
`-modified`.
Once the weeks a run forecast are known, it is scored twice: the forecast
each model made (`pf_relwis`, `analogue_relwis`) and the values for its
file, after the ceiling, the cap and the rounding to whole admissions
(`pf_relwis_written`, `analogue_relwis_written`), whether or not that file
was withheld. Where the two differ at the three decimals shown, the pages
print the second beside the first: "before the upper-tail cap and rounding,
0.912 after". A run with neither a ceiling nor a cap says "before rounding"
only where the rounding moved the figure by 0.005 or more, as it can for a
small location. A figure's color is its own, never the second's.
`output.tail_level` chooses the level the limit multiplies: `mean` (the
registered default, `flubnf.tailcap.LEVEL_PRODUCTION`) the mean of the
last three reported weeks as above; `last` the last reported week;
`larger` the larger of the two, so a jump in the newest week raises the
limit with it (Delaware on 2026-11-07: 48 against a three-week mean of 23,
so 10x is 230 on the mean and 480 on the larger); and `larger_groundhog`,
the per-member form, the larger for the Groundhog and the mean for the
Oracle SIHRS. The Model lane's cap screen (2026-11-11,
`docs/team/model-cap-both-halves-2026-11/`) scored the larger level on the
Groundhog only. Each level is read from the same observed weeks, and a
level of 0 or unknown still means no cap there. Since 2026-12-04 those
are the weeks each member fitted: a week set aside in the Data issues
box, treated as unreported by a missing-data rule, or trimmed by
`weeks_to_drop` is left out of that member's level
(`app/core/fitted.by_member`). In a week with none of these the level
reads the reported weeks as before. The historical ceiling's level (below),
the output floor's rate for a collapsed forecast, and the latest count that
the weekly report's and Home's change categories are measured from read the
same weeks since 2026-12-30, in replays and in runs on your own data as
well, and so do the weekly report's tail figures, its "below the latest
count" flag and the week its median lines start from. `results.json` names
the weeks each member left out (`weeks_left_out`), and has no such key when
there were none. A change measured from an earlier week spans more than one,
so its category uses the hub's cuts for that many weeks (`horizon` 1's for
two; four weeks' for anything longer), and Home, the report's map and the
state's page say over how many weeks it is. The rate-change rows a run can
write (`output.rate_change_pmf`) are the hub's own definition and are
unchanged: always from the as-of week, read from each path's own draw when
the week was left out. One reader still uses the reported weeks: the
pre-submission gate
`scripts/sense_check.py` (the horizon-3 97.5% quantile over the mean of the
last three weeks reported at the file's as-of, failing above 30 times).
For a state with a week left out of the cap's level, the gate can fail.
When the
cap and the gate read the same three weeks, 10 times the larger level is
never above 30 times their mean (the newest week is at most three times
it); a state reading 13, 12, 11, 0, 0 with both zeros set aside now has
its limit at 120 (10 times 12), 32.7 times the gate's level of 3.67.
In both forms the levels the cap moves are rounded back to whole
admissions and the block kept monotone (`flubnf.tailcap.whole_block`), as
`app.core.submit` writes every row, so the limit is met to within half an
admission and the file carries no decimals.
It runs in `app/ui/pipeline` on the rows after the Oracle step, the
narrowing and the output floor, so the run record (`tail_cap`: n, the mode,
the level and each member's level, the weeks, the cells touched per
member, and `level_left_out`, the weeks a member's level left out, only
when there are any)
and the files agree; a run at n > 0
is a modified run (the override and its reason), and the replays do not
apply it (`NOT_IN_RETRO`; it is screened post hoc).

The record also says what the cap did to each location
(`tail_cap["by_location"]`, per member; `flubnf.tailcap.cap_record`): its
level and limit, and under the shrink form the exponent and the horizon
that set it. It is read from the rows the cap is given and changes none.
Five marks say where to look before a file is sent:

- `thin_upper`: a horizon needed an exponent under 0.3
  (`flubnf.tailcap.THIN_K`, a level for looking, not a tested one), so
  most of its range above the median is gone. Under the shrink form every
  horizon takes that exponent. On the 2026-11-07 round Delaware's horizon-3
  median was 225 against a limit of 230, so the exponent was 0.012 at all
  four horizons.
- `floor_bound`: the exponent is the smallest allowed (`output.tail_floor`,
  below), more than a horizon needed, so that horizon stays at or over the
  limit.
- `median_over_limit`: the median is at or over the limit. Without a floor
  the shrink form asks no exponent of that horizon, so its levels stay at or
  over the limit (the exponent falls to 0 as the median nears the limit and
  is 1 past it).
- `median_not_positive`: the median is 0 and the 97.5% level is over the
  limit, which an exponent cannot narrow.
- `no_level`: no recent level, or one of 0, so no limit.

The Output page and the run page list the marked locations of each file,
and the weekly report marks their panels. A location whose level is unknown
is also in `tail_cap["unapplied"]` (for the ceiling below,
`tail_hist["unapplied"]`: one with no level, or with no history at any
horizon), and a run with one is not complete
(`app/core/archive_record.run_complete`). When a hub file is this run's
with horizons left out, and one of those set a location's exponent, the
run page and the report say so: the horizons sent carry its narrowing.

`output.tail_floor = f` (0 = no floor, the registered form
`flubnf.tailcap.FLOOR_PRODUCTION`) is the smallest exponent the shrink form
may use: k = max(f, the worst horizon's). A location whose median is just
under the limit then keeps some of its upper range and stays over the limit,
instead of losing the range at all four horizons. A positive median at or
over the limit counts as needing f, so the exponent no longer jumps from 0
to 1 as the median passes the limit; such a block is narrowed, not clipped.
For that location any f above 0 narrows where 0 leaves it alone, and the
smaller f the more: a small f is not almost off. Where f holds, the limit is
not met, and `scripts/sense_check.py` can find a horizon-3 97.5% quantile
above 30 times the three-week mean that the cap would have kept under it.
The clip form has no exponent and ignores it. On 2026-11-07 a floor of 0.3
would have left Delaware's horizon 3 at 384 for its 97.5% level, against 230
and an uncapped 1,334. In the files of rounds 2026-11-14, 11-21 and 11-28,
the first on the `larger` level, the smallest exponent is 0.466 and no
median is at or over its limit, so a floor of 0.4 or less changes none of
them.

The historical ceiling, `output.tail_hist` (research, 0 = off), is Spencer
Fox's bound read on our data: per horizon, the levels above the median are
clipped at the recent level times a quantile of the growth history has
produced at this calendar position, y[W+h+1] over the recent level at W
across every jurisdiction's weeks within two epiweeks of the forecast date
in strictly earlier seasons with a recent level of at least 10, read from
the run's own truth vintage (`flubnf.tailcap.history_ratios`). The knob is
that quantile: 1 the maximum (only growth history never produced is
removed), 0.975 its 97.5th percentile. It runs before the n-cap, so the two
compose: the ceiling deletes the impossible and the cap or the shrink
shapes the rest. The run record (`tail_hist`: the level, the window, the
floor, the ratios by horizon, the cells touched, and `level_left_out` as in
`tail_cap`) sits beside `tail_cap`. The recent level is that of the weeks
each member fitted, so the two members' ceilings can differ; a level that
ends k weeks before the as-of week meets history's growth over k weeks more,
from that earlier week to the same target (`flubnf.tailcap.ratios_behind`;
the record names those levels in `weeks_behind` and their ratios in
`ratios_behind`). A state whose newest week was never reported ends early in
the same way, with nothing left out.
Screened post hoc on the Oracle's 44 stage-rule weeks (docs/team/
submission.md, 2026-10-25): the maximum alone was the best arm, 0.663
against the clip at 15x's 0.670 with 95% coverage 0.91, and with the
shrink at 15x on top (0.664) it beat the shrink alone (0.674) by 1% and
cleared the 30x gate; the 97.5th percentile was too tight for the Oracle
(coverage 0.86). On the Groundhog's three kernel-form seasons the maximum
alone is within noise of no cap (0.6406 against 0.6423) and the pairing
sits between the clip and the shrink.

The screen (docs/team/submission.md, 2026-10-22; `tools/tail_screen.py`
and `tools/gh_cap_screen.py` in the Submission scratchpad): on the Oracle
member's 44 stored stage-rule weeks at k = 0.7, a cap at 20x took pooled
relWIS 0.671 / 0.727 to 0.669 / 0.726 (natural / log) with 95% coverage
0.93 to 0.92 and the share of horizon-3 cells above 30x from 15% to 0;
15x gave 0.670 / 0.727 and 0.91; leave-one-season-out picked 20x twice
and 15x once; narrowing harder at the far horizons instead cost score and
coverage. On the Groundhog's three retro seasons (own-share form) the cap
was free season-wide (0.660 at none, 20x and 15x) and a gain in the
September-October weeks (1.024 to 0.996 at 15x, 0.963 at 10x, coverage
unchanged). The first live value is 15x (Ely, 2026-10-22), with the gate
`tools/tail_gate.py` run on every file before the submission commit.

## 7. Open items

* Bank change B2 ships on this branch (section 5b): the member's donor
  bank is the Groundhog's, the admissions pool plus FluSurv-NET at weight
  0.5 as a per-sample mixture (`flubnf.oracle_mix`, stream
  "admissions-fbase+flusurv"; the admissions half keeps
  `flubnf.oracle_bank.STREAM`, "admissions-fbase"). Its screen did not
  decide it: the primary claim is UNRESOLVED (the mixture member minus the
  admissions-only member on the 2024-25 and 2025-26 active dates -0.0103,
  95 percent reading interval -0.0289 to +0.0084; 0.7307 against 0.7409),
  and shipping it is the lead's decision of 2026-09-23 (addendum A2). The
  2026-27 shadow run logs the admissions-only member beside the shipped one
  every week and reads the two against each other at season end.
* On the private engine, a one-row .exp (the first fitted week of a
  season) needs the engine key above on the a827e2f8 tree, which refuses
  one row without it. The console writes it wherever the installed
  private engine accepts it. The engine before that tree (2fdadee0) does
  not accept the key and does not need it: it takes a one-week interval
  when the file has one row. The public engine needs no key: the
  console's translation writes one data row per week.

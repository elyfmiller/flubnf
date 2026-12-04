# The Groundhog, round by round (2026-12)

From round 2026-12-12 on, the Groundhog's h2-h3 are decided on each
forecasting day (docs/team/model.md, Decided 2026-12-03). This folder keeps
what each round's Groundhog forecast, the horizons left out included, and
scores it as the truth comes in. Beside it are two research settings from
the base screen (model-groundhog-base-screen-2026-12):

- **G**: the shipped Groundhog with the round's tail cap (10x the larger of
  the last week and the three-week mean, shrink), on all four horizons
  before any row is left out.
- **K05**: the size kernel at sd 0.5 (`groundhog.kernel_sd`).
- **L1**: the stage weight at sd 1 (`groundhog.stage_sd`).

K05 and L1 were never sent and are not candidates: the base screen's rule
kept the shipped Groundhog. They are here to show, on this season's own
weeks, whether weighting the calendar's donor weeks by stage, or by a
closer match on size, would have done better.

## How it runs

`track.ps1` moves this lane's own hub worktree
(`C:\Users\efinn\GitHub\FluSight-forecast-hub-model-track`, sparse:
auxiliary-data, hub-config, target-data, model-output/FluSight-baseline,
FluSight-ensemble and NAU_PyBNF-GroundHogCGR) to cdcepi main, runs
`track.py` at below-normal priority, and copies the record into `data/`.
Logs and the console state stay in
`%USERPROFILE%\flubnf-model-research\groundhog-tracking-2026-12`.

For each round from 2026-11-14 whose data week the hub has:

1. **The forecasts, made once and kept** (`data/rounds/<round>/`). Each arm
   comes from `app.core.groundhog.forecast_week`, as the base screen made
   them, on the round's vintage, then goes through the tail cap as
   app/ui/pipeline.py applies it. The vintage is the hub archive's file.
   When the archive lacks it (this week's, until the archive takes it on
   Wednesday evening; or 2026-11-07, which the archive skipped), it is the
   newest target-data file in the hub's history that ends on that week.
   meta.json names the source, its commit and its sha256; once the archive
   has the week, a later run compares the two.
2. **The identity check** (`data/identity.csv`): the submitted Groundhog
   file, once merged on the hub, against G, every row it holds.
3. **The scores** (`data/cells.csv.gz`, `data/table.md`): every cell whose
   target week the current target data holds, by
   `app.core.groundhog.score_week` (the record's cell rule, against
   FluSight-baseline), for each arm and for FluSight-ensemble.

## Reading the table

relWIS is each source's WIS over FluSight-baseline's on the same cells,
lower is better and 1 is the baseline. Rows compare only the cells all of
G, K05, L1 and FluSight-ensemble have. States and DC are pooled; the US
and Puerto Rico are not, and the US has its own table. "sent" says whether
that horizon was in the submitted file. The newest week of truth is a first
report and usually rises when it is revised, so the newest scores move.

## The identity check

G reproduces every submitted Groundhog file from round 2026-11-14 on, row
for row: 11-14 (4,508 rows), 11-21 (4,692), 11-28 (4,508) and 12-05
(2,070, h0-h1): 0 rows differ. Round 2026-11-07's file differs in 2,024
rows, so tracking starts at 11-14.

## When it runs

Wednesdays at 11:00 and 14:00 Arizona time (18:00 and 21:00 UTC; a run can
start up to about 15 minutes late), as a scheduled task on this PC, after the
hub's target data moves (16:20 to 17:20 UTC this season). Each run that
adds a round or a score is committed with a short entry in model.md.

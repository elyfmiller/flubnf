# The Oracle's stage weight, round by round (2026-12)

The level screen (model-level-screen-2026-12) kept the Oracle as shipped:
its rule's pick, S05, missed test (a) by 0.0004. The Oracle goes into round
2026-12-12 as shipped, and the stage weight is tracked beside it from then
on (docs/team/model.md, Decided 2026-12-05). This folder rebuilds each
round's Oracle from the round's own filter samples, with two research arms
beside it, and scores them as the truth comes in:

- **O**: the shipped Oracle, exactly as the round sent it (its own
  settings, data file and output stage).
- **S05**: the same with the two-sided stage weight at sd 0.5
  (`oracle.stage_sd 0.5`).
- **S1**: the same at sd 1 (`oracle.stage_sd 1`).

S05 and S1 are never sent and are not candidates. They show, on this
season's own weeks, whether the stage weight would have done better. In the
screen, the stage weight's whole gain came in the two weeks around the US
peak. In the weeks before the peak, in states already as far into their
season as states are now, it did worse (README of the level screen, and
the independent review of 2026-12-05).

## What each round needs from the laptop

The rounds run on Ely's laptop. A console run keeps the filter's own
forecasting sample in its run folder (`app/state/workroots/<run id>/`). Copy
that folder, or just these files in their places, into
`%USERPROFILE%\flubnf-model-research\oracle-stage-tracking-2026-12\inbox\<any name>\`
on this PC:

| file | what it is |
|---|---|
| `results.json` | the run's spec and the observed weeks it used |
| `pf_filter.json.gz` | the filter's own forecasting sample, before the Oracle step (about 35 MB) |
| `observed/<file>` | the observed file the run read, pinned for the run |
| `cells.json` | the fit cells (each location's trimmed weeks) |
| `oracle.json` | the Oracle step's record (its donor bank label) |
| `submission/NAU_PyBNF-OracleSIHRS*/<date>-NAU_PyBNF-OracleSIHRS*.csv` | the Oracle file the run wrote |

Earlier rounds of this season can go in the inbox too. Each is rebuilt with
its own settings and checked the same way.

**A round run twice** (from round 2026-12-19: once as shipped and once with
`oracle.stage_sd` set): both folders go in the inbox, under any names. The
run's own knob record says which is which.
- The shipped run is recorded as `data/rounds/<round>/`, as before.
- The stage run is recorded as `data/rounds/<round>-S1/` (sd 1 on both
  sides; `-S05` for 0.5, `-B<sd>` for the side below only). Its O is the
  file it made, checked like any run's (the identity check below). It also
  gets O0, the shipped Oracle rebuilt from the same filter samples. Its S05
  and S1 are two-sided whatever side the run used.
- The pooled scores read one run per round: the shipped run, or, when a
  round has only a stage run, that run with O0 as O. **Runs made with the
  stage weight** at the end of `table.md` compares, by horizon, the stage
  run's file, its O0, and the shipped run's O, on the cells all of them
  have.
- A second folder for the same round and the same setting (the first by
  folder name is kept) is not scored: its own O is rebuilt and checked
  against its own Oracle file, and it goes to `duplicates/<folder>.json`
  (with its file's name and sha256), or to `refused/` when it differs.
- The tracker does not know which file was sent: both runs' files carry
  the same name. The hub's file, once merged, says which.

## How it runs

`track.ps1` moves this lane's hub worktree
(`C:\Users\efinn\GitHub\FluSight-forecast-hub-model-track`, shared with the
Groundhog's tracking) to cdcepi main, runs `track.py` at below-normal
priority, and copies the record into `data/`. The copied run folders, logs
and console state stay in
`%USERPROFILE%\flubnf-model-research\oracle-stage-tracking-2026-12`.

For each run folder in the inbox not yet made:

1. **The arms**: `app.core.oracle.apply_week` on the round's kept samples,
   with the run's spec (O) or the same plus the arm's stage knob, on the
   run's own observed file and cells.json. Then the output floor, the hub
   rows and the run's own output stage (`output.tail_hist`, then
   `output.tail_cap` with its level and mode), as app/ui/pipeline.py applies
   them.
2. **The identity check**: O's rows against the Oracle file the run wrote,
   every row, and O's donor bank label against oracle.json's.
   - A round whose O differs in any row is not kept. Its reason goes to
     `refused/<folder>.json`, and later runs skip the folder until that
     record is deleted.
   - A run with `output.horizon_minus1` or `output.rate_change_pmf` on is
     refused too: those rows are not rebuilt here.
3. **The record** (`data/rounds/<round>/`, or `<round>-S1/` for a stage
   run): `forecasts.csv.gz` (each arm's
   rows before and after the output stage), `draws.json.gz` (the stage
   draw's record per arm and state) and `meta.json` (the files' sha256, the
   run's knobs, the identity check, the fallbacks).

Then **the scores** (`data/cells.csv.gz`, `data/table.md`): every cell
whose target week the current target data holds, by
`app.core.groundhog.score_week` (the record's cell rule, against
FluSight-baseline), for O, S05, S1 and FluSight-ensemble (and O0 for a
stage run); `cells.csv.gz`'s `run` column names the folder a cell came from.

**The knob check** (`knobcheck.py <run folder> <data/rounds/<round>>`, by
hand): on this checkout's code, the run's samples with the knob off must
rebuild the run's own Oracle file row for row. With `oracle.stage_sd` 1 and
0.5 set as the console sets it (`app.core.knobs` parse and write_extra on
the run's own knob record), they must give the tracked S1 and S05 rows
exactly. Run on round 2026-12-12 before the stage weight went to main.

**The shape** (`shape.py <out_root> <round> [<csv>]`, by hand): one round's
medians and 97.5% quantiles at h0-h3 for O, S05, S1 and FluSight-ensemble
(the values after the output stage), and how many of the 52 (states, DC,
Puerto Rico) have medians that rise then fall: inside h0-h3 (the peak at
h1 or h2, above both h0 and h3), and from the last count (the path from
the newest count through h3 peaks at h0, h1 or h2, above both ends).
`data/shape.txt` is its output for every round in;
`data/shape-<round>.csv` has every location's values.

## Reading the table

- relWIS is each source's WIS over FluSight-baseline's on the same cells.
  Lower is better; 1 is the baseline.
- Rows compare only the cells all of O, S05, S1 and FluSight-ensemble have.
- States and DC are pooled. The US and Puerto Rico are not; the US has its
  own table.
- The newest week of truth is a first report and usually rises when it is
  revised, so the newest scores move.

## The test before the first round

A stand-in run folder for the as-of week 2025-12-06 (round 2025-12-13) was
built from the weight screen's kept inputs:
- its filter samples, step arguments and floor weeks;
- the hub archive's vintage;
- the weight screen's stored O quantiles as the Oracle file;
- the cap at 10x the larger level, shrink.

Results:
- O rebuilt that file with 0 of 4,784 rows differing.
- O, S05 and S1 equal the level screen's own arms for that week in every
  row.
- 204 of the 208 scored cells have the level screen's WIS exactly. The
  other 4 differ by the same amount for the arm and the baseline: truth
  revised since the screen's scoring.
- The same folder with one value of the Oracle file changed by 1 was
  refused (1 row differing).

## When it runs

With the Groundhog's tracking, Wednesdays at 11:00 and 14:00 Arizona time
(18:00 and 21:00 UTC; a run can start up to about 15 minutes late), right
after it, as the same scheduled task on this PC. A round copied into the
inbox is rebuilt at the next of those runs. Each run that adds a round, a
refusal or a score is committed with a short entry in model.md.
`track.ps1` can also be run by hand; never at the same time as the
Groundhog's, since both move the same hub worktree.

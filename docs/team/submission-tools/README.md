# Submission lane tools

The scripts the Submission lane uses each week to check NAU_PyBNF's two forecast
files before they go to the FluSight hub, and to score the Model lane's screens
independently. They lived in a session scratchpad until a container reset removed
them (found 2026-12-02); Ely asked for them here on 2026-12-02. Research and
operations files, not runtime: nothing in the console imports them, and no test
reads them. ASCII only. Run every Python script with `python -I`.

## Setup

- Python 3.11 with pandas, numpy and pyarrow (pyarrow for parquet field files).
- A clone of cdcepi/FluSight-forecast-hub (`git clone --filter=blob:none --no-checkout`,
  then a sparse checkout of `/hub-config/`, `/auxiliary-data/locations.csv`,
  `/target-data/target-hospital-admissions.csv`, `/target-data/oracle-output.csv`,
  `model-output/NAU*/`, `model-output/FluSight-baseline/`). Called `<hub>` below.
- A checkout of this repository's `dev` (for `app.core.hubcheck` and
  `scripts/sense_check.py`): `git worktree add --detach <devtree> origin/dev`.

## The weekly round, in order

The round's deadline is in the hub's `hub-config/tasks.json` (`submissions_due`,
relative to the Saturday reference date; `admin.json` says US/Eastern). Read it
every week: the hub moved it twice around Thanksgiving 2026.

1. **The data.** `python -I history.py <hub>/target-data/target-hospital-admissions.csv <last_week> [--thanksgiving]`
   gives how the location moved after the same week of past seasons, with the level.
   `python -I reporting.py <truth_csv> <since> [<json_out>] --states CA,FL,...` gives
   NHSN's share of hospitals reporting (data.cdc.gov mpgq-jmmr), the lowest
   reporters, and last week's growth scaled for the reporting change.
   From 2026-12-09, through the peak weeks: `python -I turnwatch.py backtest <truth_csv>`
   and `python -I turnwatch.py report <new_truth> <last_week_truth> <nhsn_json>
   <last_round_ensemble.csv> <our_oracle.csv> <our_groundhog.csv> [<out.csv>]` (the
   NHSN json is reporting.py's `<json_out>`). Its docstring has the zones and the limits:
   read the early-peak odds as "elevated if the season is 2022-like", call a state past
   its peak only with two falling first-report weeks and steady reporting, and compare
   growth first report to first report (g1ff). Influenza test positivity (from
   2026-12-12): `python -I positivity.py <out_csv>` fetches it from data.cdc.gov and
   WRITES <out_csv> (national and, from commercial laboratories, by state); give it a new
   path, never a copy you want to keep. Then `--positivity <out_csv>` on the report. It is a
   confirmation signal, not a lead: in 2024-25 and 2025-26 the state signal was often
   unreadable (low or suppressed counts), and where it fell two weeks running the first
   fall came 1-2 weeks after the hospital peak in 26 of 43 state-seasons but 3-15 weeks
   before it in 13. It never makes a past-peak call: it adds "(positivity confirms)" to a
   "likely past peak" call and "(positivity agrees)" to a "possibly past" call from two
   falling admission weeks, with reporting held. A fall smaller than twice its sampling
   error is not counted, and holiday weeks (to Jan 17) are marked.
2. **The files.** `python -I round_check.py <devtree> <hub> <truth_csv> <file.csv> ...`
   runs the hub check and its population-share flags, the tail gate (30x the
   three-week mean at h3), Spencer's red flag (30x the last week at h3), flat or
   higher as amended 2026-11-12, last week inside the h0 95% band, records and
   growth. The red flag counts only where the last week is at least 10 (Decided
   2026-10-28). Files with only some horizons, or a different set in each location
   (a per-location horizon plan), are checked on each location's horizons. A
   file outside a folder named for its model fails only `file_location`; check
   staged files, which sit in model-named folders.
3. **The record.** `python -I track_record.py <hub> [--states 15,72,...]`: how often the
   truth fell below each model's median, by state and since four rounds back,
   and the US h0 median over truth by round (revised truth; the newest weeks move).
4. **The field.** `bash field_fetch.sh <hub> <round> <field_dir> [<first_pr>]` collects
   the other teams' files from main and from open pull requests (plain git, no
   GitHub API); re-run it to add late arrivals. `python -I field_compare.py
   <truth_csv> <field_dir> <file.csv> ...` places our medians in it. Early on
   submission day the field is small and leans on whoever came first (on
   2026-12-02 at 19:00 UTC, 10 teams put 23 of the Oracle's states above every team
   at h3; the full field of 70 put none).
   Coverage (from round 2026-12-12; target 85%, Decided 2026-12-09): `python -I
   coverage.py <model_output_dir> <first_round> <this_round> [--staged
   OracleSIHRS=<file> GroundHogCGR=<file>]` gives each model's share of the season's
   state-level targets (h0-h3, states and DC) and what each remaining round must average
   to end at 75% (CDC's evaluation rule) and 85%. The review states both, and how many
   targets the round's leave-outs cost; a forecast that fails plausibility still stays out.
   Spencer's member table: `python -I member_table.py <truth_csv> <field_dir> <oracle.csv>
   <groundhog.csv> [<leaders,...>]` on the STAGED files (each model is a member for the
   other). It reads only member files with our reference date, lists a location
   submitted without h3 as "not compared", and with the leading teams' names shows
   whether an apart location is also apart from the leading teams.
5. **The review.** This lane writes its read first; an independent Fable 5.2
   reviewer gets the files, data and checks but not the read; the two settle one
   joint recommendation; Ely decides each leave-out (Decided, 2026-11-25).
6. **Staging.** `python -I stage.py <in_dir> <out_dir> <round> OracleSIHRS=72,15
   GroundHogCGR=72,15:h=0,1` drops left-out locations (and horizons), keeping every
   other row byte for byte; run `round_check.py` again on the staged files, then
   commit them to the fork as Ely (submission.md has the commit conventions).
   From round 2026-12-19 (Decided 2026-12-16, follow the leading teams), with several
   console runs per model:
   `python -I mix.py <field_dir> <leaders,...> <truth_csv> <out.csv> [--out a,b]
   [--allow a,b] [--margin m] [--members dir --other csv] label=run.csv:phase_check.txt ...`
   picks one run per location (whole locations, rows verbatim; the first run listed is
   the base; its docstring has the reference, eligibility and margin rules). It stops if
   a phase-check file does not belong to its run. Read its first line every time: the
   number of leading teams in (a misspelt name is silently not a leader; parquet files
   are not read). Then `python -I plan_stage.py <field_dir> <leaders,...> <mixed.csv>
   <mix.txt> <model_id> <out_dir> [--out a,b] [--add loc:h,...]` cuts each location's
   horizons where the picked run leaves 1.5x of the reference (from h0 up, no gaps;
   leaders alone at 5 or more in, leaders or field at 3-4, field under 3), prints the
   totals under each reference, and writes the plan csv and the staged file in a
   model-named folder. `--add` takes Ely's hand calls by name (the location goes in
   through horizon h, counted apart from the rule's total and noted in the plan).
7. **The run folder for the Model lane** (from round 2026-12-12; the Model lane's
   request of 2026-12-05 05:15 UTC). Copy the Oracle's console run folder
   (`app/state/workroots/<run id>/` on the laptop), or at least `results.json`,
   `pf_filter.json.gz`, `observed/<file>`, `cells.json`, `oracle.json` and the
   Oracle file under `submission/`, into
   `%USERPROFILE%\flubnf-model-research\oracle-stage-tracking-2026-12\inbox\<any name>\`
   on the PC. The Model lane's stage tracking runs on Wednesdays (18:00 and 21:00
   UTC) and takes any new folder in the inbox, so a round copied after it is
   submitted is taken the next Wednesday;
   docs/team/model-oracle-stage-tracking-2026-12/README.md on dev has the details.

8. **The raised copy** (from round 2027-01-02; rule in
   ../plan-expected-revisions-2026-12/spec.md, section 5). After the submitted
   Oracle is final and before the next data:
   `python raise_file.py <submitted oracle.csv> <hub> <asof> <devtree>
   ../plan-expected-revisions-2026-12/comparison/<round> [--cells cells.json]`
   raises it by the expected revision of the newest week and writes the raised
   file and its record. Never for the hub. Read its two lines: whether the round
   counts, and which states start from an older week (without cells.json, add
   `--start FIPS=weeks` for each state set aside in the run's settings).

## The Model lane's screens

`score_cells.py` (WIS, log WIS, coverage under FluSight's cell rule), `agg.py`
(pooled ratios, the week-cluster bootstrap, leave-one-season-out),
`score_arms.py` (a screen's published quantile table to week sums per arm) and the
frozen rules `rule_weight.py` and `rule_seeding.py`:

    python -I score_arms.py <truth_csv> <baseline_dir> <quantiles.csv.gz> <week_sums.csv> [--max-target YYYY-MM-DD]
    python -I rule_weight.py <week_sums.csv>
    python -I rule_seeding.py <P_week_sums.csv> <S_week_sums.csv>

Truth and baseline come from the hub commit the screen names (`git show
<commit>:target-data/target-hospital-admissions.csv`, and that commit's
`model-output/FluSight-baseline/` files).

## Checks behind these files

| Tool | Checked against | Result |
|---|---|---|
| score_cells.py | flubnf.wis on 3,000 random cells | WIS and log WIS equal (5e-16) |
| score_cells.py | width screen, hub 09c96ec8 | its 17,466 cells in all 84 weeks; baseline totals to stored rounding |
| agg.py | width screen report_C0 | bootstrap interval +0.0023 [-0.0038, +0.0080] reproduced |
| score_arms.py, rule_weight.py | weight screen report.txt (996ac7f3) | every arm and interval to the fourth decimal, both windows |
| score_arms.py, rule_seeding.py | seeding screen report.txt (cbf0b80) | U - L +0.0098 [-0.0072, +0.0285], -0.0015, -0.0012 on 728 cells |
| stage.py | round 2026-12-05's submitted files | both reproduced byte for byte (sha256 f6f5247a..., 71bc6a01...) |
| round_check.py | rounds 2026-11-28 and 2026-12-05 | the lane's recorded figures |
| round_check.py (per-location horizons) | round 2026-12-19 interim plan | hub check GREEN on both staged files |
| mix.py | its 19:35 UTC output of 2026-12-16 | byte for byte after the margin and match-check changes |
| mix.py + plan_stage.py | the independent reviewer's staged files of 2026-12-16 | both byte for byte (sha256 57f99135..., 10d294aa...) |
| plan_stage.py --add | the Oracle plan of 2026-12-16 20:00 UTC with and without 20:3,38:3,54:3 | without: plan and staged file unchanged; with: +3 targets, the added rows verbatim from the picked file; a location in --out, a horizon outside 0-3 or a location the file lacks stops it |
| member_table.py | the reviewer's recomputation on round 2026-12-12's members | same table; date guard skips them for 2026-12-19 |
| history.py, track_record.py, reporting.py, field_compare.py | round 2026-12-05's review | the figures in submission.md of 2026-12-02 |

## Added 2026-12-22

- `gh_run.py`: the Groundhog outside the console, as hub files (its docstring has the environment it needs).
- `stage_round.sh`: pick, stage and check both models from one settings file.
- `refresh_gate.py`: NO CHANGE, GO or HOLD for files staged on a later field.
- `mix.py --bases A,B`: several equal base runs.

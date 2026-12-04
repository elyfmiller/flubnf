# Run log: the Groundhog base screen (2026-12)

Times are UTC. Ely's Windows PC; Python
`C:\Users\efinn\GitHub\flubnf-model\.venv\Scripts\python.exe` with
`PYTHONPATH` set to the code worktree (`flubnf.__file__` checked to resolve
there). Output: `%USERPROFILE%\flubnf-model-research\groundhog-base-screen-2026-12\run`.
The seeding screen's past-season replays ran beside these the whole time,
from the main checkout (held at f9adb199) and the hub clone (09c96ec8);
nothing here touched either.

## Setup, 2026-12-03

- 02:28 Ely confirmed the five choices ("Yes, as proposed").
- Code worktree `flubnf-model-ghbase` (branch gh-base-screen, from
  origin/dev cbf0b806); hub worktrees from this lane's hub clone:
  `FluSight-forecast-hub-model-3a83d410` (R) and
  `FluSight-forecast-hub-model-main` at cdcepi main 9224a267 (N), both
  sparse (auxiliary-data, hub-config, model-output/FluSight-baseline,
  model-output/FluSight-ensemble, target-data).
- Tests: tests/test_analogue_stage_trend.py and the Groundhog, local-pool,
  knob and dataset suites pass.

## Identity check

- 02:43:37-02:45:14 arm G on R (`run_arms.ps1 -Data R -Arms G`, launched
  through Win32_Process Create, launcher pid 214244, python pid 210272),
  code cbf0b806 plus the uncommitted change (the freeze commit's code),
  hub 3a83d410. 29-32 s a season.
- `identity.py`: PASS. relWIS 0.6802, 0.6272, 0.6448 (pooled 0.6423) on
  6,000, 5,564 and 5,552 cells, as the record; 146,740, 141,220 and
  144,164 stored quantiles compared, none differs.
- Scorer dry run in a scratch folder: every arm a copy of G's R output,
  and G's N forecast (2 s). Found one defect, fixed before the freeze:
  `cells.asof` read pandas' DataFrame.asof method, not the column. The dry
  run reproduced the record's ND figures (h2-h3 0.6049, 95% coverage
  0.938) and round 2026-12-05's known G figures (US h3 71,478, 3.98x the
  last count, 1.29x the record).
- The full test suite on the change: its failures were the ones a clean
  cbf0b806 shows in the same environment (FLUBNF_ENGINE named, so the
  no-engine tests fail; the retro-import timing tests differ run to run),
  plus two from the change, both fixed before the freeze: a comment naming
  the Groundhog (the model-name ratchet, 841 lines against 840) and the
  two knobs' Methods-page notes (that page holds exactly 12 one-sentence
  notes). Neither changes a forecast.

## The freeze

- 03:06 PREREG.txt frozen (sha256 9d7a076f...), committed with the code,
  the runner, the launcher, the identity check and the scorer as c0490d24
  and pushed to dev (fast-forward from cbf0b806).
- The pre-commit G output moved to `run\identity-precommit\R\G`.
- 03:07:10-03:08:37 G on R again from c0490d24 (launcher pid 189016,
  python 210780, dirty False): 25-30 s a season. `identity.py`: PASS
  again, every figure and quantile as above.

## The arms

- 03:08:50 R: K05, K2, O1, B4, A25 one after another (launcher pid 190696).
- 03:08:52 R: L05, L1, T10, T20 (launcher pid 214272).
- 03:08:53 N: all ten arms, hub 9224a267 (launcher pid 205780).
- Every run exited 0, code c0490d24 (dirty False), as each log's start line
  and each meta.json say:
  - N: 03:08:54-03:09:26, one to four seconds an arm.
  - R: K05 03:08:51-03:10:23, K2 to 03:11:52, O1 to 03:13:17, B4 to
    03:14:52, A25 to 03:16:19; L05 03:08:53-03:10:35, L1 to 03:12:16, T10
    to 03:13:59, T20 to 03:15:41. 24 to 39 s a season; the stage and trend
    arms 3 to 9 s slower than G.
  - B4 scored 150 more cells in 2023-24 (6,150). G gives no h2-h3 for the
    states at as-of 2024-04-20 (h3) and 2024-04-27 (h2, h3). FluSurv-NET's
    seasons end in April, so within 2 epiweeks of late April none of its
    donor weeks has a count 3 or 4 weeks later (0 donors at 2024-04-27;
    166 to 342 within 4), and the spliced forecast abstains. Differences
    from G are on the cells both scored.

## Scores and records

- 03:16:34 `score.py` (FLUBNF_HUB = hub 3a83d410 for truth; N's records
  from hub 9224a267's 11-28 vintage): report.txt and scores.json. The rule
  picks L1 on all three seasons; the composite (O1, L1, T20 by fold) fails
  (a), (b) and (c). G stays.
- `pack.py`: data/quantiles-R.csv.gz (444,268 rows, 23.6 MB, nine
  significant digits; exact it was 40.5 MB), quantiles-N.csv.gz (4,876
  rows), cells-R.csv.gz (174,643 rows, exact), meta.json (40 runs); each
  read back and compared with the run folder. scores.json copied beside
  them.

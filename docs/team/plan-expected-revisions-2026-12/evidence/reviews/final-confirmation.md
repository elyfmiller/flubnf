# Confirmation review (F3), 2026-12-28

Read only what changed, in docs/team/plan-expected-revisions-2026-12/ and submission-tools/raise_file.py.
No fit, no suite, no git command. Outputs: F3/plain, F3/cells, F3/wed, F3/cells.json.

## Confirmed
- All 13 earlier points are taken in. No must-fix remains.
- Spec section 3: season-high rows 0.903 / 0.891 / 0.935 / 0.898 / 1.025 and 0.976 / 0.980 / 0.987 / 0.958 / 0.986
  on 432 and 2,016 scores equal my recomputation under section 5's definition (F2/recheck.py). Groundhog: both
  sets right (0.997, 1.041, 1.122, 1.160 from D/arms.txt). Hub row: 11 of 115 = 6 + 1 + 4, as F2/refresh.py.
- Spec section 2 now carries the knobs.json exception. The evidence folders the spec cites exist.
- raise_file.py from its final place: plain run byte-identical to my F2 run and to comparison/2026-12-26-practice
  (same sha256); Wednesday hub (archive ends one week early) gives the same file, refresh "not checked"; with my
  cells.json Illinois takes 1.02352 (1 week back) and Utah 1.0 (5 back), all values checked; a changed newest week
  exits with its sentence. The record now holds refresh, start_from, each state's starts_weeks_back, the cap's n,
  mode and level, counting_states and round_counts, besides factors, pairs, releases and both sha256.
- Plan: "Choose first", Task 1 step 5, Task 2's fixture (45 locations) and words, Task 5's hub-names refusal and
  the schedule agree with each other and with the spec.

## Should fix (exact words)
1. Spec section 5, "A week in which no copy can be made ... the record says why." The script writes no record
   when it stops (F3/ref is empty), so there is nothing to say why.
   Either add to raise_file.py before each `sys.exit`: write `<name>-raised.json` with `{"asof", "no_copy": reason}`;
   or change the spec to: "... does not count and is not a skip; the reason the script prints is kept in that
   week's notes."
   Also widen the bracket to: "(too few release pairs, a changed newest week, or no Oracle file submitted)".
2. Spec section 5, first bullet. The 12-26 file was put together from more than one run, so "the submitted run's
   cells.json" may not be one file. Add: "If the file holds rows from more than one run, each state's start is
   taken from the run its rows came from, given with --start; the record lists them."
3. Plan Task 4, second row: "so that a missing location stops the run before the fits". Every location with a
   cell gets a factor, and a location whose prepare failed has no cell and no draws today without stopping the
   run. Change to: "so that the factors are known before the fits; a location with draws and no factor stops the
   run".

## Optional
- Section 5, the score: add "a cell with no value in the target file is left out" and "the flat raise is the
  submitted values times 1.10, then the same cap".
- Section 5, restart: say "the Oracle's settings, the cap included".
- Task 1 step 5 makes a third copy of estimator.py (app/tests/data). Add "byte-identical to the one in docs/team".

## Verdict
No must-fix. Three small wording points stand (1 to 3); with them, section 5 can be computed exactly as written.

# Final review: spec.md, plan.md and raise_file.py (Expected revisions, forecast raised)

2026-12-28. Reviewer did not write them. Code read: devtree, main 05c239a. No fit and no test suite was run.
My own code and outputs are in this folder: recheck.py (evidence, from D/bt_* quantiles, the 12-23 truth file and
A/estimator.py), check_raise.py, refresh.py, raised*/ (outputs of raise_file.py), hubwed/ and hubref/ (test hubs).
Slip to report: I ran `git status --short` once in devtree. It printed nothing and changed no file, but it can
refresh the index's stat cache. No other git command was run there.

## What holds

**Evidence (spec section 3), recomputed with my own code from the stored quantiles.** 2,448 cells, 27 weeks
(11, 11, 5), 24 states. Every ratio in the big table reproduces to three places, all five columns and all nine rows:
raised 0.969 / 0.959 / 0.978 / 1.023 / 0.939 / 1.073 / 0.886 / 0.903 / 0.976; refit 0.971 / 0.962 / 0.978 / 1.038 /
0.933 / 1.104 / 0.860 / 0.892 / 0.980; half, flat 10% and chance likewise. Cell by cell my WIS equals D/scale.pkl
exactly (largest difference 0.0). Brackets from 10,000 resamples of whole weeks: raised [0.94, 1.01], refit
[0.94, 1.01], half [0.96, 1.01], flat 10% [0.92, 0.99], chance [0.97, 1.01]; refit over raised 1.002 [0.99, 1.02].
Also right: flat 20% 0.935 overall and 1.164 this season; median 0.72 of the settled count (0.718); coverage 0.89
to 0.91 (0.890 to 0.908); a week's ratio spreads by about 12% (sd 0.126); 4 of 27 weeks had 10 or more states with
an old high (2025-02-22, 2026-01-24, 01-31, 02-07), 3 in a row; three-week and four-week factors agree within 1%
(largest 0.99%); 2025-11-29 is off under the specified rule; the first reading was 0.970, 0.962, 0.973, 1.038
(D/score_full.txt). The accuracy table equals A/findings.md.

**Fixed in advance against found afterwards.** D/prereg.md fixed the full-strength refit and its reading before
any score; it passes on both readings (0.970 and 0.971 overall; past seasons 0.962 and 0.973 or 0.978). The spec
says plainly that the raised forecast, the flat raise and the season-high rows came after the scores. That is
honest. Half strength was added before any score was read and the chance run after the full score; the spec does
not claim otherwise.

**Votes (delphi r1 to r3).** Each row of section 4 checked against the fifteen answer files: Oracle only 5 of 5
(r1 Q1); refuse 5 of 5 (r1 Q6); console first 5 of 5 (r1 Q7); cards hidden 4 of 5 (r1 Q8, panelist 4 wanted them
fixed); full strength, four weeks, not submitted, merge after Monday, each 5 of 5 (r2 Q2, Q3, Q4, Q6); the
finished forecast 5 of 5 and the flat raise for the Model lane 5 of 5 (r3 A, C). All right.

**Plan against the code.**
- `is_research` (runs.py:435) does what the plan relies on. A research run is skipped by Home, the model pages and
  the Forecast tab's own chart (shared.py:516), Output's file list and date cards (routes/output.py:677, 781, 1429,
  1451), the public site (site_build.py:515) and the archive (pipeline.py:1126). The submission files are still
  written: pipeline.py:988-1030 does not read the flag. Nothing else is switched off; the run page moves under
  Storage (routes/forecast.py:790) and wears a "research" badge.
- The raise, placed after the Oracle step and before the floor (pipeline.py:779 to 788), reaches every later use
  of the draws: floor 789, quantile rows 940, ceiling 961 and cap 982 (limits from reported `obs`), scoring 1038,
  the weekly report 1075, results.json 1114. The kept filter record (775) and oracle.json hold the unraised draws.
- `weeks_dropped` in cells.json is the full distance from the as-of week to the week the fit starts from: weeks
  to drop, the same-day week, set-aside weeks and unreported newest weeks together (`k_total = lag`, pf.py:1190;
  written at 1392). So `state_factors` picks the right factor for every case in Review Focus 3.
- Names and places right: `horizons.ORIGIN = "origin"`, `HORIZONS = ("0".."3")`; knobs.py:398, 696, 889;
  runs.py:108, 435; `_hub` at test_data_source.py:46 and the stand-in run at 142-173; `test_which_run_shows.py`,
  `test_optional_outputs.py`, `test_oracle_step.py` exist. Help is 92 characters; the note is one sentence of 33
  words. No new text holds a counted model name; the ratchet is still 89 files and 840 lines. Hub commit 6757d7b6
  exists. The first review's three must-fix points are met or no longer apply.

**raise_file.py.** Ran as asked: factor 1.1098, 51 locations (the submitted file leaves out 25 and 41), 4 states
with an old high (02, 10, 15, 72), capped again 0. All 4,531 values equal floor(value x 1.10984 + 0.5); keys and
row order unchanged; quantiles stay ordered; both sha256 in the record are right; factors equal estimator.py's.
Cap settings in the script (10, shrink, larger) are the round's (deep/corr/.../last_form.json). Wednesday case,
tested with the 12-19 archive copy removed (hubwed/): same factors and a byte-identical file, so it will work when
the live file ends 12-26 and the archive ends 12-19. A changed newest week (hubref/) and a wrong as-of both stop
with a clear sentence. `--start 17=1` gives 1.02352; `--start 6=5` gives 1.0.

## Findings

### 1. The rule in section 5 cannot be computed exactly as written in four cases (must fix, before it is called fixed)

The rule is dated and "fixed", so gaps cannot be closed later without the count starting again.
- **A week the script refuses.** raise_file.py exits when the hub changed the newest week ("no raised file this
  week"), and so does the estimator with fewer than 3 pairs. The rule says "No round with 10 or more such states
  may be skipped". These collide. Evidence: hubref/ run, exit 1; refresh.py finds 11 of 115 data weeks where a
  later hub commit changed the newest week's total.
  Fix, one sentence: "A round for which no raised copy can be made by the rule does not count and is not a skip;
  the record says why."
- **The score is not defined.** "Score once" names no formula, no truth file and no pooling. Fix: "WIS as the hub
  computes it from the 23 quantiles, on the hub's target file of the scoring day; cells are the counting states of
  each round at horizons 0 to 3 that are in both files; a ratio is the sum over cells of raised over the sum of
  submitted."
- **Which states can count.** "10 or more such states" does not say whether a state left out of the submitted file
  counts (the script counts only locations in the file), nor that DC and Puerto Rico count (the script counts
  them; one of the four on 12-19 is 72). Say both.
- **The week a state starts from is typed by hand** (`--start FIPS=weeks`), though the rule says the same steps
  and "never by hand". A forgotten set-aside or an unreported newest week gives that state the wrong factor with
  no warning. Fix: the script reads `weeks_dropped` from the submitted run's cells.json when given (`--cells`),
  and without it sets the start itself for a state with no number in the as-of week and prints the list.

### 2. Building the app setting now delivers nothing the rule allows this season; say so and offer the smaller choice (should fix)

By section 5 the setting is not used this season. Its one possible use (states with an old high, late March at
the earliest) is something the setting as planned cannot produce: it raises every state, and its run is research,
so Output never lists its files. The weekly comparison is done by raise_file.py alone. The panel's option (c),
script only, was passed over because the lead asked for a switch (r3_p5.md). That is a fair reason, but the lead
should be told the trade in one line and choose: (i) Tasks 1 and 2 plus the script now, the setting (Tasks 3 to 5)
only if the rule passes, built then for "such states only"; or (ii) the plan as written. Either way add to
"Later": "raising only the states the rule names, and letting such a run's file reach Output".

### 3. Two copies of the estimator will drift (should fix)

raise_file.py imports `estimator.py`; the app will hold the same code in `revisions.py`. The rule restarts when
"the factor's rule" changes, and nothing ties the two files together. Fix: one test in Task 1 that
`revisions.link_factors` equals `estimator.link_factors` on the synthetic releases, or have the script import
`app.core.revisions` once it is merged (the script already takes a repo checkout).

### 4. The record of the weekly copy lacks three things the rule needs (should fix)

Evidence: keys of orc_1226-raised.json: asof, method, links, factors, pairs, releases, cap, capped_again, states,
oracle_sha256, raised_sha256.
- No "refresh" field. On Wednesday the archive has no copy of the as-of week, so the check is not made, and the
  record should say "not checked" as the app's record will.
- The cap's form and level ("shrink", "larger") are fixed in the code and not recorded; only `cap` is. A change
  of the round's cap setting would pass unseen. Record both, or take them as arguments.
- No count of counting states and no yes or no for "10 or more", which is the rule's gate.

### 5. "About 1 week in 7" and "part of the revision is already in it" misdescribe what the hub does (should fix)

Evidence, refresh.py over all 143 hub commits of the live file: in 11 of 115 data weeks (about 1 in 10) a later
commit changed the newest week's total. Six of the 11 were repairs within the same day of a file that was short
of states (2026-01-31: 11 states first, 52 half an hour later; 2026-03-28: 29; 2026-10-31: 40). One was the Ohio
error fixed the next day (2024-11-16, total down 28%). Only four look like later revisions (0.999 to 1.009, and
0.972 once). So the usual case is an incomplete first file, not a refreshed one.
Fix: reword the risk row and Review Focus 2 with these counts, and change the refusal's words from "so part of
the revision is already in it" to "so this file is not the first report". The check itself is right to keep.

### 6. The season-high rows and the "10 or more" bar rest on 24 states; the live rule runs on 52 (should fix)

Evidence: recheck.py. The four qualifying back-test weeks had 10, 22, 21 and 20 of 24 states; 2025-01-25 had 9.
Ten of 52 is a much lower bar than ten of 24. The spec gives the count without "of the 24 tested". Add those
words in section 3 and in the rule's first bullet, and note that under the rule as written (four raised weeks,
latest week if tied) the rows are 432 cells and 0.891 / 0.903, against 444 cells and 0.892 / 0.903 in the table
(D/scale.py used three weeks and the earliest week if tied). The difference is nothing; the definition should
match.

### 7. The Groundhog paragraph quotes the kinder of two sets of refits (should fix)

Evidence: the spec gives 0.978, 1.000, 1.041 and 1.117 (A/rep.txt, stage 0.5 and trend 0, A's own weeks). The
refits made beside the Oracle's, same 24 states and 27 weeks (D/arms.txt), gave 0.997, 1.041 and 1.122, 1.026
overall, and 1.160 at or after the peak. The conclusion is the same and stronger. Give both, or D's.

### 8. The evidence folders the spec points to are in no task (should fix)

The spec cites `evidence/oracle-refits/prereg.md` and `evidence/panel/`; raise_file.py looks for
`docs/team/plan-expected-revisions-2026-12/estimator.py`. No task copies prereg.md, the scoring scripts, the panel
files, estimator.py, the spec or the plan anywhere. Add one step to Task 6 (or to the weekly comparison, since the
script is needed on Wednesday, before any task): what goes where, on which branch.

### 9. Test fixtures named in Tasks 2 and 4 are too small for the estimator (should fix)

Evidence: `_hub` and `_rows` (test_data_source.py:36-58) write two states and the US with counts near 100. A pair
counts only with 40 locations and 500 admissions, so on that hub every run is refused. "Extended to ten vintages"
is not enough. Say: 45 locations, ten vintages, counts above 500 in total; and the same for the stand-in run's
hub in Task 4, or `run_on` ends at the refusal.

### 10. A raised run can still write hub-named files (should fix)

Evidence: the name depends only on the override reason (knobs.py:1092); `is_research` hides the run from Output
but the files sit in its `submission/` folder under the hub's model name. The spec says nothing raised is
submitted until the rule passes. Fix: add to Task 5's refusals "the hub-names box with a reason", one line and one
test. Lift it when the rule passes.

### 11. Spec section 2 still says off changes no byte (should fix)

The plan states the one exception (knobs.json of an already modified run gains a row, value off). The spec's
"no new file, key or changed byte" is then untrue for the round's own runs. Copy the exception into the spec.

### 12. A backdated run records "same" for a check it cannot make (optional)

`for_run` takes the run's own file as the as-of release. On a backdated run that file is the archive copy, so
the refresh check compares it with itself. Record "not checked" when the two paths are the same file.

### 13. Small points (optional)

- Task 4 works out `state_factors` after the fits. A location missing from cells.json would then end the run
  after the long step. Work it out right after `prepare` writes cells.json.
- The settings row puts "US 11.0%" (four-week product) beside "gains of the last four weeks 8.4%, 9.5%, 7.0%,
  8.5%" (one-week gains of four releases). Say "one week on" for the second.
- `is_research`'s own comment says a setting off its default is "a modified run instead" (runs.py:446-447).
  Update it and `is_contained`'s docstring in Task 3.
- oracle.json keeps the Oracle step's unraised quantiles. Say so in the "expected_revision" record so nobody
  compares the two and thinks one is wrong.
- The schedule's "if Ely wants the switch on main before Wednesday" line goes against a 5 of 5 vote. Keep it as
  Ely's choice, but say the panel advised against.

## Is the conclusion fair to the lead?

Yes. Not submitting on 01-02 follows from the numbers: this season the raise scored worse (1.023, refit 1.038),
it loses 7 to 10% from one week before a state's peak to two after, the US may be at a peak now, and the average
gain (3%) is about the size of chance (1%) against a weekly spread of 12%. A flat 10% raise with no knowledge of
revisions did better, which the spec says openly and hands to the Model lane; that, the Oracle running at 0.72 of
the settled count, is the larger thing for the lead to hear. Merging after 01-04 costs nothing, since the weekly
copy needs no app change. The one place where the lead gets less than asked is worded plainly in the spec: the
forecast is raised, the data are not corrected. Simpler and safer still: finding 2.

## Verdict

One thing stands in the way: the rule in section 5 must say what happens in a week when no raised copy can be made, how the score is computed, which locations count, and stop relying on hand-typed start weeks (finding 1); everything else checks out and the should-fix points can be taken in the normal build.

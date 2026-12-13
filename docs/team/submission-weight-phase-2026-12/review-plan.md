# Plan review: submission-weight-phase-2026-12/PREREG.txt (no scores read)

Scripts: review/work/{vintages,frcheck,peaks}.py (structure only).

1. FIX (leakage). The plan never says that the test row's stage excludes the test season. turnwatch.report() calls feats(g,i,SEASONS,stats,loc) (line 213). Copying it puts the test season's own settled total in the median. Require feats with others = SEASONS minus s. Also note that leave-one-season-out training uses later seasons.

2. FIX (vintage definition). Several same-day first commits are broken:
   - fba316a3b (2024-11-27 17:01Z, before 1c8e1141e at 17:09Z) labels every row US, so it has 0 states.
   - 2026-02-04 has 11/52 states and 1,232 duplicate rows.
   - 2026-03-04 has 50 states, 2026-04-01 has 29 and 2026-04-08 has 46.

   Define the vintage per location, ordered by UTC commit time, and skip files with duplicate keys. Also, the replay's own vintage (archive or shipped) differs from FR(T) in 4 of 84 weeks: 2023-10-07 (6 states), 2024-03-30 (16), 2024-04-27 (10) and 2024-11-16 (28). Say which vintage feeds g1 and stage.

3. FIX (two_down is not the live rule). Live g1prev = prev_old/prev2_old, both from last week's vintage (lines 219-225), so T-2 enters at its second report. Revisions run up, so the plan's FR(T-1)/FR(T-2) is stricter. Use the live definition. 2025-01-18 had no release, which makes live g1ff NaN at T=2025-01-25. Say how it is handled.

4. FIX (the deviation is overstated and incomplete). The revision reading (g1 x vintage(T)[T-1]/FR(T-1)) can be computed from the same vintages. Only the reporting reading is missing (the local NHSN json covers 2026-11-07..12-05). R1 also drops the live ~bad_rep condition (line 266) without saying so. Say which one Ely ships: R1 or the live past_call.

5. FIX (pass item 5 is vacuous). Composite less live = sum over fired cells of (wis_c - wis_live), divided by base_wis summed over all cells. That has the same sign as item 1's point, so item 1 implies item 5. Replace it, for example with the screen's (b): log no more than 0.010 worse on fired cells. There is no log criterion now.

6. FIX (easy spring weeks dominate; the window is unstated). From settled peaks and the cells' asof:
   - PAST is 2,733 of 4,368 state-weeks (63%).
   - LATE in March-May is 1,627.
   - 988 Apr-May state-weeks lie outside the table's Oct-Mar training rows.

   Spring falls are nearly always past the peak, so item 4 and P4 are near automatic; Ely uses the rule from 12-26. Apply items 1, 3 and 4 to fired cells with T in December to February. Report recall at k 0..-3 too: on settled counts, two_down fires only from k -2, so the just-past weeks are largely unreachable.

7. NOTE (inference).
   - 40 cells is 10 state-weeks. JUST-PAST has 196-208 state-weeks per season, so item 2 binds in all three seasons. Stricter than the screen's 2 of 3; fine.
   - Report fired weeks per season (few weeks narrow the bootstrap).
   - The R2 fallback is a second try; label an R2-only pass weaker.

8. NOTE (known before writing, not declared). submission.md (12-05, 01:58 and 02:02 UTC) already read these cells by US-peak phase:
   - Decline: w 0.25 0.596 against w 0.5 k 0.8 0.641.
   - After the peak: the filter alone 0.697 against 0.570.
   - The turn-triggered heavier-weight blend was worse in every season.

   The turnwatch docstring gives 1/201 two-week falls before a peak, and its 0.85 cut was chosen on these seasons. Add a "what is known" section. Also correct the background: +0.12 is w 0.75 at k 1. The primary w0.75-k0.7 is 0.8197 against 0.6745, with cov95 0.803 against 0.890 (report.txt, window B). That bears on item 3.

9. OK (feasibility).
   - 21 arms x 17,466 cells, with 30/27/27 asof weeks.
   - All 84 T have a first-report commit 4-5 days after T, with FR(T), FR(T-1) and FR(T-2) for all 52 states.
   - fips match the truth file's locations.
   - The peaks in truth_1205 equal those in the scoring truth (hub 09c96ec8) in 156/156 state-seasons, none before the first asof.

10. NOTE (Ely's use).
   - The arms lack S1. If S1 ships on 12-19, a pass needs S1 arms or a prospective check.
   - Say that round 12-12's Hawaii w 0.75 rows are outside this test.
   - Add prospective scoring and a stop rule for w 0.75 states.

## Re-review (plan 6d656f6, prep_vintages.py, run.py; run.py not run)

Extra check: review/work/relcheck.py (structure only).

1. OK (fixes 1, 2, 3, 5, 7, 9).
   - run.py:50-51 trains past_rows(t, exclude=s) without s.
   - Line 67 normalises stage over SEASONS minus s.
   - prep skips 6 commits with duplicate keys, fba316a3b among them.
   - relcheck: all 4,368 state-weeks have a release ending at T; the only missing T-1 is 2025-01-18 (52).
   - Lines 63-66 are report()'s g1ff/g1prev (219-225); line 145 is the log item.
   - Partial 698a43ffe serves 51 locations for 2026-02-28 (earlier check: values equal its fix).

2. OK (fix 6). The pass now sits in Dec-Feb, where PAST is 1,012 of 1,924 state-weeks (53%), against 63% overall. Precision is no longer near automatic. Recall is reported.

3. OK (readings). p_rev uses g1 x new[T-1]/old[T-1], like live g1r. That equals new[T]/old[T-1] = g1ff, live too. So the revision reading is the table read at g1ff. That is not a bug.

4. FIX (bootstrap seed). One rng (line 80) serves about 70 bootstrap calls, so the pass interval depends on how many draws the earlier tables used. score.py reseeds in every boot(). Move default_rng(SEED) inside diff().

5. FIX (shipped arm vs tested arm). The primary is now w0.75-k1. Round 12-12's 0.75 file was k 0.7, and IF IT PASSES says only "w 0.75 rows". Require narrowing 1.0 in the shipped run, or the pass is about another arm. In window B, w0.75-k0.7's cov95 is 0.803 against 0.899 at k 1.

6. NOTE (use window). The pass covers T in December-February, but the use has no end. Say that use stops after February's rounds, or that March onward needs its own evidence.

7. NOTE (stop rule). Name the measure (natural relWIS difference on the scored cells). Also say whether "four rounds" means cells scored so far or all horizons in.

8. NOTE (no frozen check). run.py lacks score.py's frozen(). The sha256 file matches today's PREREG (4dd16f60...). Add the check so a later edit stops the run.

9. NOTE (code checked, no bug found).
   - The pivot of the 6 arms is asserted at 17,466 rows with no NaN wis.
   - The base join is on season, asof, fips and horizon.
   - fips is "01".."72" as str, both sides.
   - Release keys are Timestamps (us against ns), and relcheck finds all 4,368.
   - k = days // 7 and TW.zone match turnwatch.
   - The decision window is months 12, 1 and 2, as the plan says.
   - Pass items 1-5 (lines 144-145) match the plan; item 2 counts cells >= 40.
   - Precision and recall are on Dec-Feb state-weeks.
   - winB is unused.

10. NOTE (feats None). 98 state-weeks have a zero at T-1 or T-2: Oct-Nov 76, Dec 10, Apr-May 12. They cannot fire, and live behaves the same.

11. NOTE (live min). Live table_past takes min with skipna, so a missing reading drops out. run.py needs both readings. They differ only without an old release, where two_down is already False.

## Final check (PREREG working copy against 6d656f6; run.py; not run)

1. OK (item 4). The only rng is in diff() (run.py:89), which calls default_rng(SEED) on every call, as score.py does.
2. OK (item 5). "IF IT PASSES" now requires weight 0.75 AND narrowing 1.0. It says round 12-12's k 0.7 file is not this arm.
3. OK (note 6). Use ends with February's rounds, and March onward needs its own evidence.
4. OK (note 7). The stop rule is named: the natural relWIS difference over baseline WIS, on every cell with a first-report truth, checked from the fourth round that used it.
5. OK (note 8). Lines 7-11 read the PREREG path from argv[6] and assert its sha256 against the .sha256 file. Under -I asserts still run. The file parses.
6. OK (note 11). The plan states that both readings are needed.
7. NOTE (freeze). The hash file is stale: PREREG.txt is now 0a856d4e..., the file holds 4dd16f60.... run.py will stop until you regenerate it, which is correct. Commit the frozen PREREG, its hash and run.py together before running.

No FIX items remain.

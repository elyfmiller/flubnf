# Results check: filter weight after the peak (commit 946a77f)

Own code in review2/ (a_phase, b_rule, c_check, d_extra, e_boot .py); no turnwatch import, no run.py reuse.

0. OK (inputs).
   - cells.csv.gz has the same sha256 as main 05c239a's file.
   - PREREG.txt matches its frozen hash. Since freeze commit fb47f3a, run.py changed in one report line only (g.asof to g["asof"]).
   - 17,466 cells, 21 arms each; base_wis identical across arms.
   - score.py names arms f"w{w:g}-k{k:g}", and arms.py sets oracle.w=w, oracle.narrow=k. So w0.75-k1 is weight 0.75 at narrowing 1.0, and w0.25-k0.7 is live.

1. OK (peaks, section A).
   - Peaks are my own season maximum on truth_1205. There are no ties, and k agrees in all 4,368 state-weeks.
   - All section A points reproduce to 4 decimals. All weeks: RUNUP +0.0673, PAST +0.1150, JUST-PAST +0.1185, LATE +0.1098. Dec-Feb: +0.0939, +0.1535, +0.1324, +0.2481. The other columns and lines also match.
   - My bootstrap (other seeds): JUST-PAST [+0.058, +0.181..0.188]; report [+0.0586, +0.1839].

2. OK (rule).
   - Releases rebuilt from the hub git (134 commits, 6 skipped for duplicate keys). All 5,933 state releases equal releases.csv.gz (the other 114 are US).
   - two_down agrees in 4,368/4,368 state-weeks.
   - I rebuilt the analogue table myself (leave-test-season-out, Oct-Mar, MINN 15). p_raw agrees everywhere. p_rev differs in 3 state-weeks: g1ff sits exactly on a bin edge (float rounding). None of the 3 has two_down, so R1 agrees everywhere.
   - Dec-Feb R1 as reported: 416 state-weeks, 1,664 cells, precision 0.957, recall 0.370, +0.1840, log +0.4719, cov95 0.871 against 0.902, by season +0.2009/+0.0701/+0.2859. My intervals: [+0.091, +0.285] and [+0.097, +0.290].
   - R2 also matches (436 state-weeks, 0.940, +0.1852).

3. NOTE (verdicts).
   - Pass items follow from the numbers, so FAIL is correct:
     - Item 1: upper end +0.278 > 0.
     - Item 2: all three seasons have >=40 cells, each above 0.
     - Item 3: 0.871 < 0.882.
     - Item 4 holds (0.957).
     - Item 5: log +0.472 > 0.010.
   - report.txt never scores P1-P5; add them. My readings:
     - P1 holds (+0.115).
     - P2 fails on all weeks: JUST-PAST +0.119 is larger than LATE +0.110. It holds in Dec-Feb (+0.132 against +0.248).
     - P3 holds on the point (+0.067; Dec-Feb +0.094). The interval's lower end, +0.016, is below 0.05.
     - P4 and P5 hold.

4. OK (nothing found that flips it; exploratory).
   - All 16 arms with w > 0.25 are worse than live in JUST-PAST Dec-Feb (+0.045 to +0.257) and on R1-fired cells (+0.04 to +0.40).
   - The candidate wins 24 of 149 JUST-PAST state-seasons and 18 of 138 fired ones.
   - Without the 5 worst fired state-seasons (all 2025-26), it is still +0.148.
   - Worse at every horizon (+0.13 to +0.20); weakest season 2024-25, +0.07.
   - Nearest zero is k -1 in Dec-Feb: +0.010 [-0.017, +0.050]. R1 fires there in only 15 state-weeks.
   - Fired weeks are few (11/7/8), but the interval is well above 0.

5. FIX (one phrase in the commit summary).
   - Correct:
     - +0.12 [+0.06, +0.18] (all weeks) and +0.13 (Dec-Feb) are JUST-PAST.
     - 0.957 is R1's precision.
     - +0.18 [+0.09, +0.28] is the fired-cell difference.
     - Items 1, 2, 3 and 5 fail.
     - w1 (k1, k0.7) and w0.5-k0.8 are worse.
   - "Worse in every phase ... in all three seasons" overreaches:
     - In WLATE 2025-26 the candidate is better (-0.016; Dec-Feb -0.012).
     - Pooled WLATE's interval includes 0 (+0.017 [-0.006, +0.050]).
     - The report's by-season line covers only RUNUP, JUST-PAST and LATE, which are all positive.
   - Suggested: "worse in every phase pooled (WLATE within noise); after the peak and in run-up, in all three seasons."

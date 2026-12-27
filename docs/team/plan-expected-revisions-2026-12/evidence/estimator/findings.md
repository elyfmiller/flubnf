# A. The estimator: which correction to build (2026-12-27)
Rule and candidates fixed in prereg.md before any forecast was scored here (diagnostic X added after the first four). Code lines are main 05c239a.

## 1. Decisions
1. **Build P1**: one factor per week for the newest four weeks, the same in every location and the US, from the median of the last four week-to-week national gains. Reference: estimator.py.
2. **Do not feed it to the Groundhog.** No candidate passed the pre-registered rule there. Half strength (H) missed by 0.0006 on one clause (1.0506 against 1.05); full strength failed two clauses clearly.
   Even a perfect correction, the settled values known in advance, made this season's Groundhog worse (1.036; US 1.156). Its limit is the model, not the estimator.
3. Whether the **Oracle** should use it is decided by the Oracle's real refits (another agent), not here. If those favour half strength, use factor ** 0.5; nothing else changes.
4. No per-state part, no turn rule, no holiday rule. Off early in a season until three release pairs exist.
5. The correction does not repair a broken state report (IL 638 becomes 708; deep/A expects about 1,200). That stays the forecaster's decision per state.

## 2. Accuracy (lag 0 against truth_1223; S/N = sum of absolute error over sum of truth, locations with 20+)
| season | as-of weeks, n | none | P1 | P2 (completeness.py) | H half | W | T | S per state | US abs log: none, P1 |
|---|---|---|---|---|---|---|---|---|---|
| 2023-24 | 32, 1215 | .052 | .051 | .052 | .052 | .052 | .051 | .052 | .032, .029 |
| 2024-25 | 33, 1183 | .119 | .084 | .091 | .096 | .096 | .084 | .083 | .119, .052 |
| 2025-26 | 37, 1136 | .114 | .083 | .085 | .087 | .088 | .083 | .076 | .122, .051 |
| 2026-27 to 11-21 | 9, 350 | .091 | .066 | .068 | .070 | .071 | .068 | .061 | .090, .042 |
- Where the correction was on, P1 brought the US nearer the settled value in 30 of 30, 31 of 32 and 6 of 6 weeks (2024-25, 2025-26, 2026-27), and 59 to 72% of states nearer, 26 to 38% further.
- It still leaves the US about 4% low on average (gains after lag 4, and restatements months later). States: median corrected/truth .98, 1.01, .99.
- Lag 1: P1 .061 to .054, .038 to .035, .033 to .030. Lags 2-3: tiny gains in the two past seasons, tiny losses this season (.0189 to .0191, .0094 to .0097). By mean abs log error, lag 1 in states is
  a little worse in 2025-26 and this season (.047 to .048, .030 to .035).
- Under 20 admissions: almost no effect (mean error 5.39 to 5.24, 2.51 to 2.44, 2.18 to 2.04 admissions; n 533, 788, 118); rounding leaves most counts unchanged.
- S lowers the state error by a further 2%, 9% and 7%; the rule asked for 5% in every season.
- P2 lags behind: it waits four weeks and pools the whole season, and the median state gains less than the total (it gives 1.067 on 12-19, P1 1.110).
- Window: 3, 4, 6 or 8 pairs, mean or median: .083-.095, .083-.084, .065-.066 by season. Insensitive. A constant 1.10 does as well (.081, .082, .066), but only in hindsight.
- 2023-24 (before mandatory reporting, release files to 2024-04): gains were about zero; P1 gave 1.000 to 1.015 on its own. No special case is needed.

## 3. Groundhog refits (states, WIS / uncorrected; gh_season.py)
As-of weeks: 11 in 2024-25, 13 in 2025-26 (Dec-Feb), 11 this season (09-26 to 12-05, the first three with the correction off). Targets of 12-19 left out: first report only. Below 1 is better.
| stage 0.5, trend 0 | P1 | P2 | H | W | T | S | X = truth known |
|---|---|---|---|---|---|---|---|
| 2024-25 | .978 [.958,1.011] | .986 | .988 | .988 | .978 | .973 | .930 |
| 2025-26 | 1.000 [.965,1.065] | .995 | .997 | 1.003 | 1.000 | .998 | .958 |
| two past seasons | .986 [.967,1.014] | .989 | .991 | .993 | .985 | .982 | .940 |
| 2026-27 | **1.041 [1.021,1.065]** | 1.020 | 1.018 | 1.017 | 1.040 | 1.043 | 1.036 |
| past, at or after the state's peak | **1.117** | 1.062 | 1.051 | 1.052 | 1.114 | 1.111 | 1.089 |
| past, before it | .949 | .969 | .974 | .977 | .949 | .946 | .898 |
| US: 24-25, 25-26, 26-27 | .97, 1.01, 1.11 | .98, 1.00, 1.06 | .98, 1.00, 1.05 | .98, 1.00, 1.05 | .97, 1.01, 1.11 | .97, 1.01, 1.11 | .95, 1.00, 1.16 |
Shipped settings (0 / 0), P1: .999, 1.053, 1.090; H: .997, 1.022, 1.040; X: .942, 1.012, 1.056.
- P1 by horizon h0-h3, stage 0.5: 2024-25 .93 .97 .99 1.00; 2025-26 .97 1.00 1.01 1.02; 2026-27 1.05 1.04 1.04 1.04.
- P1 by weeks to the state's own peak (past seasons, 6-11 weeks per bin): -2 1.15, -1 1.17, 0 1.14, +1 .90, +2 .93, +3 .95, +4 .96. The scaled Oracle forecasts showed the same sign from +1 on and at 0 and -1.
- This season worse in 8 of 8 as-of weeks with the correction on (1.01 to 1.20; 12-05, before the US dip of 12-12, 1.20). Past seasons: better in 14 weeks, worse in 10.
- Why: the corrected level is nearer the truth in every phase (state error at the peak .112 to .075, one week after .113 to .072), but the Groundhog multiplies it by past growth and already forecast too high at the turn. The low
  reports were hiding that. Log WIS shows no harm (P1 .967, .989, .998), so the loss sits in large counts.
- T, the turn rule, changed almost nothing (1.114 at or after the peak): the loss comes from the higher level, not from a fall turned into a rise.
- Peak distance is known only afterwards. Split by what is visible on the day (vis.py, exploratory), no cut separated good from bad weeks in all three seasons.

## 4. Rule as applied
a (accuracy): all but N pass. b (past <= 1.00, no season above 1.03): P2, H, W pass; P1, T, S fail on this season. c (at or after the peak <= 1.05): all fail; H 1.0506, W 1.0522, P2 1.0623. So only N passes for the Groundhog;
by the rule's fallback the switch gets P1 and does not feed the Groundhog. "Seen before": the accuracy of a flat factor on these seasons was known; no season is untouched.

## 5. Specification
**Inputs.** The as-of release: the file the run already resolved (the live file on a Wednesday; app/core/data.py:291 spec_source). Earlier releases: data.vintages() / vintage_path (data.py:62, :113), dates before the as-of only. Never the
live file of a later week. A replay uses the same code with the archive copy, so nothing later leaks in.
**Links.** For lag j = 0,1,2,3 (weeks before the newest week of a release): a pair is two releases T and T+7 days, both present, T+7 <= as-of, T >= as-of - 8 weeks. For week w = T - 7j take the locations (US left out) with a number in both; the pair counts
if there are 40 or more and their older sum is 500 or more. ratio = sum in T+7 / sum in T. f_j = median of the newest 4 such ratios (even count: mean of the middle two). Fewer than 3 at any lag: the whole correction is off and the run says so.
**Factors.** F_k = f_k x ... x f_3, then limited to [1.00, 1.25]. Week as-of - 7k gets F_k, k = 0..3. Older weeks unchanged.
**Values.** corrected = floor(value x F_k + 0.5). The US row: same rule on the reported US row, not the sum of states (they differ by up to 4 here). weekly_rate x corrected/value (value 0: unchanged); no model reads it (only
app/core/datasets/store.py:276 writes that column). Blank stays blank, no row stays no row, 0 stays 0. Column order and all other rows byte for byte.
**Set-aside weeks stay as reported.** The set-aside is matched by exact value (app/core/missing.py:236), so a corrected value would silently cancel it ("now reads"). Pass these weeks in `keep`. The collapsed test (missing.py:50, :209, under 0.2 of the week
before) and the Data issues box must read the reported file; on the corrected one the threshold moves by F_0/F_1 (8%).
**Where.** app/ui/pipeline.py:677 copies the file for the run and :679 pins it for both models. One pin cannot serve both here: the Oracle's fit (engines/pf.py:999) would read the corrected copy and the Groundhog (engines/analogue.py:524) the reported one.
The Oracle step gets the same path (pipeline.py:766), but its donor paths come only from earlier seasons (flubnf/oracle_bank.py:477, :560), so the pool does not change; read in the code, not run.
**Record.** switch on or off, links, factors, pair dates and ratios, both files' sha256, and the words "estimated, not reported" wherever a corrected count shows. Scores and charts keep reported data.

| constant | value | why |
|---|---|---|
| weeks changed | 4 | the lag 3 link is already 1.003; later gains are not predictable |
| pairs | 4 | results equal for 3 to 8; follows this season within a month |
| minimum pairs | 3 | a median of 2 is a mean: Ohio alone moved three 2024-11 ratios to .80-.88 |
| window | 8 weeks | bridges missing archive weeks (11-07 is not in the hub archive), never reaches last season |
| locations, total | 40, 500 | a partial release (11 states in the first copy of 2026-01-31) cannot set a factor |
| lower limit | 1.00 | purpose is to raise; it bound once since 2024-11 (as-of 2024-11-30, Ohio 629 restated to 40; raw product .76) |
| upper limit | 1.25 | never reached (range 1.040 to 1.143 since 2024-12); a guard against a bad file |

**Edge cases.**
- Early season: off for the first three as-of weeks after a gap (2024-11-09 to 11-23, 2025-11-08 to 11-22, 2026-09-26 to 10-10). Do not borrow last season's factor: it would have helped in two Novembers and hurt in one.
- Holidays: no rule. US truth over corrected in 7 holiday weeks: mean log .047, sd .067; 69 others .043, sd .045. Same average, wider. The worst miss was 2024-12-21 (needed 1.29, had 1.06).
- Collapsed or low report: same factor, nothing more. Newest week under half the week before (n 174 since 2024-11): settled at over 1.5 times the report in 37%, so list those states in the run's message; do not guess.
  IL (638 after 864), MA (160 after 295), OR (132 after 179) are above 0.2 and the box will not flag them.
- Zeros: 81 newest-week zeros since 2024-11; 66 still 0 a week later, none above 3. Leave them.
- Revised down: 3.5% of state-weeks, 1.8% by more than 5% (Ohio 629 to 40). Not predictable; the median absorbs them.
- Archive a week behind on the day: the next older pair is used; still 3 or more.

## 6. Worked example, as-of 2026-12-19 (python estimator.py <archive folder> 2026-12-19)
| lag, week | 12-12>12-19 | 12-05>12-12 | 11-28>12-05 | 11-21>11-28 | link | factor | US | CA | IL | WY |
|---|---|---|---|---|---|---|---|---|---|---|
| 0, 12-19 | 1.0841 | 1.0946 | 1.0702 | 1.0846 | 1.08434 | 1.10984 | 22,112 -> 24,541 | 2,658 -> 2,950 | 638 -> 708 | 24 -> 27 |
| 1, 12-12 | 1.0082 | 1.0142 | 1.0212 | 1.0101 | 1.01217 | 1.02352 | 21,386 -> 21,889 | 2,062 -> 2,111 | 864 -> 884 | 10 -> 10 |
| 2, 12-05 | 1.0015 | 1.0134 | 1.0088 | 1.0076 | 1.00818 | 1.01121 | 23,909 -> 24,177 | 2,298 -> 2,324 | 997 -> 1,008 | 38 -> 38 |
| 3, 11-28 | 1.0022 | 1.0038 | 1.0142 | 1.0003 | 1.00301 | 1.00301 | 19,519 -> 19,578 | 2,030 -> 2,036 | 566 -> 568 | 24 -> 24 |
For the coming round (data week 12-26) three of the four lag-0 pairs are known, so that link will lie between 1.077 and 1.089 whatever Wednesday's file says, and the factor near 1.10 to 1.12.

## 7. Limits
- 24 past as-of weeks in two seasons plus 8 this season with the correction on. Every interval for a past season includes 1.
- This season's truth is itself unfinished for the last weeks. Cutting targets at 11-28 gives the same 1.041.
- The archive copy can be later than Wednesday's first file (2024-11-16: 3,997 first, 2,886 archived), so replays of those weeks are slightly kind to every arm.
- Not tested: the Oracle; feeding only some states; any widening.
## 8. Files
prereg.md, estimator.py (deliverable), cand.py (candidates), build.py (releases), acc.py acc2.py grid.py hol.py turnstate.py edge.py (accuracy), mkhubs.py gh_season.py score.py rep.py vis.py (refits), rep.txt (full tables), factors_history.csv.
gh_season.py reproduces gh_run.py exactly on 2026-12-12 (4,876 rows, 0 differences); estimator.py equals candidate P1 on all 116 releases.
Corrected hub copies were deleted to save space; mkhubs.py rebuilds them in seconds.

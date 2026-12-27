# Pre-registration, estimator (written 2026-12-27 before any forecast was scored here)
Seen before writing: the brief; deep/A/findings.md (flat factor and state-history accuracy; forecasts SHIFTED by a flat factor in 2024-26 and this season; one
Groundhog rerun this season on its own state-level correction, which came out worse); deep/corr (scaling by phase); and one table of US and median-state ratios by lag.
So 2024-26 and this season are not untouched data for the flat factor's accuracy. No Groundhog refit on data corrected by any candidate below has been scored here.

## Data
Release T = the file whose newest week is T (hub archive, else shipped snapshot, else this season's pack, else git history). Everything for as-of T uses releases dated <= T.
Truth = truth_1223.csv. This season targets of 12-19 (first report only) are left out of the primary score; shown separately.

## Candidates. Corrected weeks: lags 0,1,2,3 of the as-of. Corrected = floor(value x F_k + 0.5), 0 stays 0, US row gets the same rule.
Common: a link f_j (lag j to j+1, j = 0..3) comes from pairs of consecutive releases (T, T+7) with T+7 <= as-of and T >= as-of - 8 weeks, the newest 4 such pairs,
at least 3 or the correction is off (all F = 1). F_k = product of f_j, j = k..3. Each F_k is clipped to [1.00, 1.25].
- N: none.
- P1: f_j = median over the 4 pairs of (sum over locations of the week at lag j+1) / (same locations' sum at lag j), locations in both releases, US left out.
- P2: app/core/completeness.factors as written (median over location-weeks, lags 0-2, maturity 4 weeks, 30 pairs, value 20+), corrected = value / c.
- H: F = sqrt(F of P1).
- S: P1, and at lag 0 also x exp(s_l), s_l = sum(d)/(n+5) over the location's own last up to 8 release pairs in the window of 10 weeks with 20+ at first report,
  d = log(own lag-1/lag-0 ratio) - log(national ratio of that pair), d clipped to +-0.5. n+5 is the shrinkage an intraclass correlation of about 0.17 implies (deep/A, partly the same data). US = P1.
- W (added; argued beforehand): f_j = median over location-weeks of the 4 pairs, 20+ at lag j, weighted by the count. It minimises the summed absolute count error, which is what WIS sums, and one
  broken state (Illinois on 12-12: 392 of 1,659) cannot move it as it moves a national sum.
- T (added; argued beforehand): P1, except where the newest week was reported below the week before: then corrected_0 = max(value_0, min(value_0 x F_0, corrected_1)). A reported fall may become a plateau, never a rise.
  Reason: scaled forecasts were hurt at and just after a state's peak, and the flip from fall to rise is the mechanism by which a refit would project more growth.

## Measures
1. Accuracy at lags 0-3 against truth: summed absolute error / summed truth (20+ locations; small ones apart), mean abs log error (20+), US abs log error; by season. Bias: median and total corrected / truth.
2. Groundhog refits, states only, WIS ratio of sums to N; by season, horizon, phase = weeks from the as-of week to the state's own peak week (truth, season maximum); US apart. As-of weeks: Dec 1 to Feb 28 in 2024-25 and 2025-26, all of 2026-27.
   Settings: stage 0.5 / trend 0 (as submitted) and 0 / 0 (shipped). Intervals: bootstrap over as-of weeks within season, 2,000 draws.

## Choice rule (fixed now)
A candidate PASSES if all hold:
 a. lag-0 summed absolute error (20+) below N in each of 2024-25, 2025-26, 2026-27, and lag-0 US mean abs log error below N in each;
 b. Groundhog stage 0.5: WIS ratio pooled over the two past seasons <= 1.00, and no season (this one included) above 1.03;
 c. Groundhog stage 0.5: ratio over cells whose state is at or past its peak at the as-of week (phase <= 0), pooled over the two past seasons, <= 1.05.
Among those that pass take the simplest; order of simplicity N < P1 < P2 < H < W < T < S. A later one replaces an earlier only if BOTH: pooled WIS ratio lower by 0.01 or more AND not worse in
any season, and lag-0 error (20+) not higher in any season by more than 0.002.
If only N passes: say so, name the most accurate simple estimator for the switch (rule a alone, same order; replaced only if lag-0 error is lower by 5% or more in every season), and recommend that the switch not feed the Groundhog.
The Oracle's refits (another agent) can overrule b and c for the Oracle only; a does not change.
The constants (4 pairs, 3 minimum, 8 weeks, clip 1.25, n+5) are set here from reasoning and deep/A, and are checked by a small grid on ACCURACY only, reported, not used to retune.

## Addendum, 2026-12-27, after N, P1, P2 and H were scored (W, T, S still running)
X (diagnostic, never a candidate): lags 0-3 replaced by the truth itself, i.e. a perfect correction known in advance. It shows how much of the refit result is the estimator and how much is the Groundhog.

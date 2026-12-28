# Expected revisions: raising the Oracle's forecast by what recent weeks gained after their first report

Specification, 2026-12-28. The build steps are in [plan.md](plan.md); reference code is `estimator.py` beside this file. Code lines are `main` 05c239a (`dev` 3656ee7 runs the same code).

## 1. The problem

Hospital counts are first reported low. This season the newest week gained 8% within a week and about 11% within four, and forecasts are scored on the revised counts. The Oracle's forecast starts from the first report, so it starts low.

FluBNF already holds an earlier attempt (`app/core/completeness.py`, the `reporting` research key). It cannot do this job: the default engine refuses it, and `_pool` in `app/core/engines/pf.py` scales the draws back to the reported count.

## 2. What the switch does

- A model setting, **Expected revisions**, off by default. Choices: "not used" and "added to the Oracle's forecast". It acts on the Oracle only.
- On: the run works out how much the newest week usually gains later, from recent hub releases, and multiplies the Oracle's finished draws by it. Every state takes the same percentage; a state whose forecast starts from an older week takes that week's smaller percentage.
- **It corrects the forecast, not the data.** No data file is changed or copied. Section 4 says why.
- The step comes after the Oracle step and before the output floor and the caps. Floor, caps, charts' observed line, scores, the Groundhog and the run's data record keep the reported counts.
- A run with it on counts as a research run. FluBNF already keeps those off Home, the Output tab, the public site and the archive.
- Off is exactly today's program: no changed byte in any output. The one exception is `knobs.json`, which lists every setting of a run that already has modified ones, and so gains one row.
- If the percentage cannot be worked out, the run is refused with the reason. It never falls back silently.

### The estimator (national-links/1)

1. A pair is two hub releases one week apart, both dated on or before the as-of week, the older at most 8 weeks before it.
2. For each age j = 0 to 3 weeks, take the week that was j weeks old in the older release. Over locations present in both (US left out), ratio = later total / earlier total. A pair counts with 40 or more locations and 500 or more admissions.
3. link(j) = the median of the newest 4 ratios. Fewer than 3 at any age: refuse.
4. factor(k) = link(k) x ... x link(3), limited to 1.00 to 1.25. A forecast that starts k weeks before the as-of week takes factor(k); beyond 3 weeks, 1.

As-of 2026-12-19: factors 1.10984, 1.02352, 1.01121, 1.00301. The US count of 22,112 is estimated at 24,541.

### What it does not do

- It does not repair a broken state report. Illinois 638 becomes 708, while its earlier pattern suggests about 1,200. Leaving a state out stays the forecaster's decision.
- It does not widen the forecast for its own error (26 to 38% of states move away from the settled count).
- It does not change the forecast's shape: a reported fall is not turned into a rise.
- It does not decide whether a peak has passed.

## 3. Evidence

### Is the estimate nearer the settled count? Yes.

Newest week, states with 20 or more admissions, summed error over summed truth:

| season | weeks, state-weeks | as reported | estimated |
|---|---|---|---|
| 2023-24 | 32, 1,215 | 5.2% | 5.1% |
| 2024-25 | 33, 1,183 | 11.9% | 8.4% |
| 2025-26 | 37, 1,136 | 11.4% | 8.3% |
| 2026-27 to 11-21 | 9, 350 | 9.1% | 6.6% |

### Does the Oracle forecast better? A little on average; worse near a peak.

Settings of the 12-26 round (seeding by season total, weight 0.25, narrowing 0.7, stage draw 0.5), 24 states, 2,500 particles, one replicate, 11 weeks in each past season and 5 this season. WIS over the run on reported counts; below 1 is better. "Refit" is the Oracle run again on corrected data. "Chance" is reported data with another random stream.

| | forecast raised (the switch) | refit on corrected data | refit, half strength | flat 10% raise | chance |
|---|---|---|---|---|---|
| all | 0.969 [0.94, 1.01] | 0.971 [0.94, 1.01] | 0.982 [0.96, 1.01] | 0.952 [0.92, 0.99] | 0.990 [0.97, 1.01] |
| 2024-25 | 0.959 | 0.962 | 0.979 | 0.936 | 0.979 |
| 2025-26 | 0.978 | 0.978 | 0.985 | 0.969 | 1.009 |
| 2026-27 | 1.023 | 1.038 | 1.005 | 1.037 | 0.985 |
| state's peak 2 or more weeks ahead | 0.939 | 0.933 | 0.958 | 0.915 | 0.978 |
| 1 week before the peak to 2 after | 1.073 | 1.104 | 1.065 | 1.064 | 1.018 |
| 3 or more weeks after | 0.886 | 0.860 | 0.924 | 0.887 | 1.009 |
| state's season high 3+ weeks old on the day | 0.903 | 0.891 | 0.935 | 0.898 | 1.025 |
| season high newer | 0.976 | 0.980 | 0.987 | 0.958 | 0.986 |

Peak rows: past seasons only. Season-high rows: the definition of section 5 (432 and 2,016 scores). Brackets: 95% range from resampling whole weeks.

What was fixed before scoring (`evidence/oracle-refits/prereg.md`): the refit at full strength, and its reading: useful if the overall ratio is under 0.98 with both past seasons under 1.00. It passed. The raised forecast, the flat raise and the season-high rows were looked at after the scores were seen, so they are leads, not proof.

- **Raising the forecast does what refitting does.** Refit over raised: 1.002 [0.99, 1.02]. `_pool` already sets every fit's level to the newest count, so correcting that count mostly multiplies the forecast.
- **The gain is small and only just larger than chance.** Chance alone moves the overall score by 1% and a single season by up to 2%.
- **It hurts near a peak,** and a peak is known only afterwards. Growth in the newest week did not separate good weeks from bad ones. The age of a state's season high did, but only 4 of the 27 weeks had 10 or more such states among the 24 tested (10, 22, 21, 20), 3 of them in a row.
- **The gain is not proof that knowing the revisions helps.** A flat 10% raise scored better. The Oracle runs low at these settings (median 0.72 of the settled count), and any raise offsets that. A flat 20% raise was best overall (0.935) and much worse this season (1.164), so it is no safe fix.

### The files submitted this season (added 2026-12-28, after the rule was fixed)

Raising the eleven Oracle files as submitted (rounds 2026-10-10 to 2026-12-19, states, targets to 12-12) would have scored 1.080 of what they scored, and worse in all 8 rounds where the factor was on. Each state's settled count, known in advance, would have given 1.028: 0.927 at horizon 0, 1.061 and 1.063 at horizons 2 and 3. Late reports are not what costs the Oracle this season; the width of its ranges at horizons 2 and 3 is (`evidence/submitted-rounds/`).

### The Groundhog: not raised

Refitted on corrected data it got worse. Two sets of refits: 0.978, 1.000 and 1.041 by season with 1.117 at or after a state's peak (its own weeks, all states), and 0.997, 1.041 and 1.122 with 1.160 (the same weeks and states as the Oracle above). Even the settled counts, known in advance, made this season worse (1.036).

### Limits

- Two past seasons and part of this one. No season is untouched: the size of the revisions was known when the rule was chosen.
- 24 states, not the US row, and a quarter of the submitted particles. The replays cannot set the 10x tail cap.
- The refits raised three weeks, the estimator uses four; the factors agree within 1% in every week. On 2025-11-29 the estimator is off for too few pairs, so that week is scored as unraised. Before that change the refit read 0.970, 0.962, 0.973 and 1.038.
- This season's settled counts are not final.
- Raised and refitted forecasts could part with a different factor for each state, a factor far above the 1.14 seen so far, or a higher filter weight. Repeat the comparison before any of these.

## 4. Decisions

Five independent reviewers answered three rounds of questions alone, each round with the earlier answers and new results in hand (`evidence/panel/`).

| Question | Decision | Votes |
|---|---|---|
| Which model | the Oracle only | 5 of 5 |
| Where it is applied | the finished forecast, not the data. This replaced the first design (a second, corrected data file), which scored the same and needed guards all through the data path | 5 of 5 |
| Strength | full. Half cannot be told from chance and is not an estimate of anything | 5 of 5 |
| Weeks behind the factor | four | 5 of 5 |
| When it cannot be computed | refuse the run | 5 of 5 |
| First version | console runs; no trend cards for the Oracle, no rate-change rows, never remembered | 5 of 5 (cards 4 of 5) |
| Round 2027-01-02 | not submitted; a raised copy is kept beside the submitted file | 5 of 5 |
| Merge | after Monday 2027-01-04, not on the eve of Wednesday's run | 5 of 5 |
| The flat raise | a matter for the Model lane: the Oracle's level | 5 of 5 |

## 5. Rule for use, fixed 2026-12-28

1. **Round 2027-01-02: not submitted,** whatever Wednesday's data show.
2. **General use: not this season.** A week's score moves by about 12% either way for an average gain near 3%, so this season cannot prove it.
3. **One exception that can be earned:** states whose season high is old. The panel agreed the rule in round 3; its definitions below were completed after the final review and before any round it covers.

**The raised copy.** From round 2027-01-02 on, `raise_file.py` makes a raised copy of the submitted Oracle each week (raise, then cap), stored with both sha256 before the next data.

- Each state takes the factor of the week its forecast starts from. The start comes from the submitted run's `cells.json`. Without that file, a state with no number in the as-of week starts from its last reported week, and a state set aside on the Forecast tab is taken from the run's settings; the record lists both. If the file holds rows from more than one run, each state's start is taken from the run its rows came from, given with `--start`; the record lists them.
- A week in which no copy can be made by the rule (too few release pairs, a changed newest week, or no Oracle file submitted) does not count and is not a skip; the record says why.

**Which states count.** A location in the submitted file, the District of Columbia and Puerto Rico included, the US never, whose highest estimated count since October 1 (the latest week if tied) is 3 or more weeks before the newest week. The script picks them from that week's file, never by hand. A round counts when it has 10 or more such states, and no such round may be skipped. (The bar of 10 was seen on 24 states; 10 of 52 is easier to reach.)

**The score.** After 6 rounds that count, once, when every target week of all four horizons is at least 3 weeks old (about 2027-03-20 at the earliest). WIS from the 23 quantiles (the mean of twice the pinball loss), on the hub's target file of the scoring day, over the counting states of each round at horizons 0 to 3 that are in both files; a cell with no value in the target file is left out. A ratio is the sum of the raised copy's WIS over the sum of the submitted file's. The flat raise, the submitted values times 1.10 and then the same cap, is reported beside it.

**Pass:** the ratio is 0.95 or less over the 6 rounds together and below 1.00 in at least 5 of them. Then the raised forecast may be submitted for such states only, if Ely agrees and once the model card says that the forecast may be raised.

**Restart and fail.** A change in the Oracle's settings, the cap included, or in the factor's rule starts the count again. A fail ends it for the season.

## 6. Risks

| risk | what the plan does |
|---|---|
| The newest week is not the first report. A later hub commit changed its total in 11 of 115 data weeks: 6 same-day repairs of a file short of states, 1 state error, 4 that look like later revisions | refused when the archive's copy of the as-of week has another total. With no archive copy it cannot be seen, and the record says "not checked" |
| The revision is counted twice, because the round's settings were chosen on low reports | the back-test uses those settings; none is re-tuned with the switch on |
| Ranges may be too narrow | the raise widens them in proportion; 95% coverage was 0.89 before and 0.91 after |
| Increases that are not there: a raised forecast against a reported baseline | no trend cards and no rate-change rows for the Oracle on such a run |
| A test run replaces the week's run on Home or the site | it counts as a research run |
| The setting stays on unseen | it is never remembered |
| It is read as corrected data | every label says that the forecast is raised, and by an estimate |

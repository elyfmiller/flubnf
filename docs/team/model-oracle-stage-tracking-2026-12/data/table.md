# The Oracle's stage weight, round by round

Truth: hub 79f19142, target data to 2026-12-05 (the newest week is a first report and usually rises when it is revised). relWIS is against FluSight-baseline, on the cells all of O, S05, S1 and FluSight-ensemble have; states and DC pooled. O is the shipped Oracle (no stage weight) from the round's run; S05 and S1 are rebuilt from the same filter samples. A round run twice, as shipped and with the stage weight, is pooled from the shipped run; a round run only with the stage weight, from that run, with O rebuilt from its samples (O0). A folder named <round>-S1 is a run made with oracle.stage_sd 1 on both sides.

## Each round's forecast, on its own data

| round | arm | US h3 median | x the last count | states' median h3 x |
|---|---|---|---|---|
| 2026-11-14 | O | 27,233 | 2.90x | 2.86x |
| 2026-11-14 | S05 | 19,832 | 2.11x | 2.41x |
| 2026-11-14 | S1 | 22,443 | 2.39x | 2.71x |
| 2026-11-21 | O | 35,415 | 3.08x | 2.67x |
| 2026-11-21 | S05 | 21,988 | 1.91x | 2.22x |
| 2026-11-21 | S1 | 27,183 | 2.36x | 2.43x |
| 2026-11-28 | O | 34,136 | 2.50x | 2.80x |
| 2026-11-28 | S05 | 20,606 | 1.51x | 1.92x |
| 2026-11-28 | S1 | 25,048 | 1.83x | 2.17x |
| 2026-12-12 | O | 47,267 | 2.18x | 2.15x |
| 2026-12-12 | S05 | 22,107 | 1.02x | 1.05x |
| 2026-12-12 | S1 | 29,616 | 1.37x | 1.38x |

## O against the round's own Oracle file

| round | rows | rows differing | horizons in the file | stage fallbacks | a stage run's file against its own rebuilt arm |
|---|---|---|---|---|---|
| 2026-11-14 | 4,876 | 0 | 0 1 2 3 | S05 0, S1 0 |  |
| 2026-11-21 | 4,876 | 0 | 0 1 2 3 | S05 0, S1 0 |  |
| 2026-11-28 | 4,876 | 0 | 0 1 2 3 | S05 0, S1 0 |  |
| 2026-12-12 | 4,876 | 0 | 0 1 2 3 | S05 0, S1 0 |  |

## Scores so far

| round | horizon | target week | cells | O | S05 | S1 | ensemble |
|---|---|---|---|---|---|---|---|
| 2026-11-14 | 0 | 2026-11-14 | 51 | 0.713 | 0.754 | 0.735 | 0.549 |
| 2026-11-14 | 1 | 2026-11-21 | 51 | 0.552 | 0.565 | 0.555 | 0.427 |
| 2026-11-14 | 2 | 2026-11-28 | 51 | 0.540 | 0.494 | 0.499 | 0.400 |
| 2026-11-14 | 3 | 2026-12-05 | 51 | 0.724 | 0.529 | 0.561 | 0.423 |
| 2026-11-21 | 0 | 2026-11-21 | 51 | 0.577 | 0.582 | 0.580 | 0.527 |
| 2026-11-21 | 1 | 2026-11-28 | 51 | 0.528 | 0.492 | 0.495 | 0.503 |
| 2026-11-21 | 2 | 2026-12-05 | 51 | 0.688 | 0.512 | 0.542 | 0.502 |
| 2026-11-28 | 0 | 2026-11-28 | 51 | 0.512 | 0.554 | 0.532 | 0.475 |
| 2026-11-28 | 1 | 2026-12-05 | 51 | 0.503 | 0.492 | 0.481 | 0.464 |
| pooled | h2-h3 | | 153 | 0.658 | 0.513 | 0.536 | 0.442 |
| pooled | all | | 459 | 0.599 | 0.531 | 0.537 | 0.464 |

## The US

| round | horizon | truth | O WIS | S05 WIS | S1 WIS | ensemble WIS |
|---|---|---|---|---|---|---|
| 2026-11-14 | 0 | 12,371 | 624 | 674 | 663 | 496 |
| 2026-11-14 | 1 | 15,138 | 1,218 | 1,302 | 1,285 | 843 |
| 2026-11-14 | 2 | 19,216 | 2,303 | 2,264 | 2,300 | 1,368 |
| 2026-11-14 | 3 | 21,665 | 4,554 | 3,210 | 3,624 | 1,852 |
| 2026-11-21 | 0 | 15,138 | 734 | 817 | 782 | 625 |
| 2026-11-21 | 1 | 19,216 | 1,487 | 1,631 | 1,530 | 1,358 |
| 2026-11-21 | 2 | 21,665 | 3,411 | 2,457 | 2,703 | 1,742 |
| 2026-11-28 | 0 | 19,216 | 1,797 | 2,122 | 1,982 | 1,234 |
| 2026-11-28 | 1 | 21,665 | 1,524 | 2,055 | 1,794 | 1,451 |

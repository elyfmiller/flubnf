# Run log: the level screen

All times UTC. Ely's Windows PC, beside the seeding replays (launcher
20464, untouched). Code in the worktree `flubnf-model-ghbase`; the main
checkout stays at f9adb199 under the seeding replays.

## Before the freeze (2026-12-05)

- About 02:45-03:00: the knobs, their tests, the screen's scripts.
- The pilot: the Oracle arms for one week (2024-25, as-of 2024-12-07),
  on the pre-review code, in
  `%USERPROFILE%\flubnf-model-research\level-screen-2026-12\pilot`. O
  equalled the stored member and the weight screen's quantiles. No truth
  read.
- The scorer's dry runs, in a scratch folder, on stand-ins (PREREG.txt,
  THE CODE): every Oracle arm a copy of O, then the weight screen's
  published arms under the new arms' names. The base screen's L05 and L1
  runs stood in for LB05 and LB1. No new arm's forecast was scored.
- The independent review. No result-changing bug; the fixes are listed
  in PREREG.txt, REVIEW.
- The pilot week rebuilt on the reviewed code, in a scratch folder: O
  identical, 6 fallbacks drawn as registered, no stage arm equal to O,
  44 s.
- 03:21: PREREG.txt frozen, sha256 92012cfb...24b1. Commit 16c7fcaf,
  pushed to dev.

## The runs

Folder: `%USERPROFILE%\flubnf-model-research\level-screen-2026-12\run`,
new. Five launchers, started through Win32_Process Create at 03:22,
each `run.ps1` at below-normal priority, code 16c7fcaf, tree clean:

| launcher | step |
|---|---|
| 492 | Oracle arms, 2023-24 |
| 16960 | Oracle arms, 2024-25 |
| 3020 | Oracle arms, 2025-26 |
| 1228 | Groundhog R: G, L05, L1, LB05, LB1 |
| 5144 | Groundhog N: G, L05, L1, LB05, LB1 |

- N: all five arms done 03:22:12-03:22:42, 2-3 s each.
- The Oracle's first week (2023-10-07): O identical to the stored member
  and the weight screen, no fallback, no stage arm equal to O, 43 s.
- R: G 03:22:12-03:23:40, L05 to 03:25:22, L1 to 03:26:32, LB05 to
  03:28:19, LB1 to 03:30:12.
- The Oracle: 2023-24 ended 03:42:05, 2024-25 03:45:50, 2025-26
  03:46:22. All 84 weeks passed both identity checks. Every launcher
  exited 0.

## The identity check and the scores

- 03:46: the first identity step refused to start. run.ps1's clean-tree
  check counted this file, then an untracked draft. The draft was moved
  out of the tree; nothing else changed.
- The identity check (identity.py, through run.ps1): PASS, 20 rows.
  - All 12 pairs of G, L05 and L1 equal the base screen's runs quantile
    for quantile: 149,615, 143,980 and 147,016 a season, and 4,876 on N.
  - LB05 and LB1 carry their knobs and the one-sided weight in the
    recorded form, and differ from L05 and L1 everywhere they were run.
- The scores (score.py, through run.ps1): provenance 16c7fcaf, identity
  passed, every arm on its comparator's cells. The report is
  [report.txt](report.txt).
- The draft moved back; README.md, the report, pack.py and data/
  written after the scores.

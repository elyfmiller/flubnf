# Run log: the Oracle seeding screen

Model lane, Ely's Windows PC. Times UTC.

## Before the freeze (2026-11-29)

- **The knobs.** pf.attack_rate and pf.s0, in dev ec67615f, defaults
  unchanged; the prepare golden's existing cases stayed byte-identical.
- **19:21:47 to 19:31:32: the identity check** (`check.py`). 2023-10-07,
  all 52 locations, was replayed on ec67615f at the defaults. It equals the
  weight screen's stored member exactly (max difference 0, knob digest
  ae147837). No truth was read.
- **19:33, the freeze.** `PREREG.txt` was frozen (sha256 50613192...fe9e81)
  and made read-only. Commit 14da8f22 (19:33:20) holds it.

## The replays (2026-11-29 to 12-01)

`replay.ps1`, one detached launcher, the steps in the pre-registration's
order: S:L, S:U, P:U, then the range ends. Every step logged repository
14da8f22 (app and flubnf clean), the public engine and its hub's head.
No step paused.

- **S:L, 19:33:40 to 21:07:13**, hub worktree 59380307: 8 weeks, exit 0.
- **S:U, 21:07:13 to 22:40:43**, the same: 8 weeks, exit 0.
- **P:U, 22:40:43 to 2026-12-01 02:08:10**, hub clone 09c96ec8: exit 0.
  - 2023-24: 30 weeks, to 11-30 07:33:23.
  - 2024-25: 27 weeks, to 16:53:05.
  - 2025-26: 27 weeks, to 12-01 02:08:10.
  - Error log: 81 lines, all reporting-gap notices (Massachusetts,
    Minnesota and West Virginia: NaN weeks dropped), three in each of
    2024-25's weeks, as in the weight screen's replays.
- **From 02:08:10: S:A10**, the first range end. The other range ends
  follow it.

On P, the arm L is the weight screen's replays, after the identity check.

## The scores (2026-12-01)

- **This season's truth.** cdcepi main was fetched into the hub clone (its
  checkout stays at 09c96ec8): fc6286fe, 2026-11-30 19:50:37. Its
  target-data file is git blob 12f7b1f9..., the same blob as at 59380307,
  and the screen's worktree's file hashes to it. So S was scored with the
  worktree as the hub, which stays at 59380307 for the S range ends still
  running.
- **A change to `score.py` before any score.** `build` now leaves out a
  season whose replay is still running (its launch record has no
  `end_utc`). Without it, S:A10's first finished weeks would have entered
  this reading. L and U are unaffected.
- **02:10:54 to 02:20:58: P**, `score.py build` then `score`, hub 09c96ec8.
  It built 168 arm-weeks (L and U, 84 each) and scored 17,466 state cells
  per arm against the settled truth (last week 2026-09-26) and the
  FluSight-baseline.
- **02:12:05 to 02:13:19: S**, the same with the worktree as the hub. It
  built 16 arm-weeks and scored 728 state cells per arm. The truth's last
  week is 11-21, so cells count to target week 11-07.
- **02:21:14: `pack.py`'s first run** stopped on an import, before
  writing anything. `score.py` imports the weight screen's `score.py`
  under the name `score`, so `pack.py`'s own `import score` came back
  half-built. `pack.py` now loads this folder's `score.py` under its own
  name.
- **02:21:34 to 02:21:40: `pack.py`** wrote `data/`; every file read back
  identical, and P's L equals the weight screen's w0.25-k0.7 on all
  401,856 quantile rows.
- **02:21:49 to 02:21:51: `score.py report`.** The output is
  [report.txt](report.txt) (its first, empty line dropped).
- **02:22:28 to 02:22:35: `pack.py` again**, with the check of L's cells
  added: its 17,466 cells equal the weight screen's w0.25-k0.7 cells in
  every score column. `data/` was written again from the same run files.

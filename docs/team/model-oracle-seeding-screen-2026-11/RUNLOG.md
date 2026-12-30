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

## The range ends on S (2026-12-01)

- **S:A10, 02:08:10 to 03:44:56; S:A26, to 05:19:58; S:S70, to 06:53:55;
  S:S95, to 08:26:33.** Hub worktree 59380307, 8 weeks each, all exit 0,
  error logs empty. S:A10 logged repository 14da8f22; the other three
  logged f9adb199, which adds only this folder's notes to it (app and
  flubnf clean in both).
- **21:48: S scored again** (`score.py build`, then `score`, with the
  worktree as the hub). Its target-data file was still git blob
  12f7b1f9..., so the truth is the reading's (last week 11-21), and cells
  count to target week 11-07: 728 state cells for each of the six arms.

## The range ends on P (2026-12-01 to 12-08)

The launcher went on from S:S95 to P:A10, P:A26, P:S70 and P:S95, on the
hub clone at 09c96ec8. The PC stopped it twice, and each time it was
started again where it stopped. It paused five times while Ely used the
PC.

| when (UTC) | what |
|---|---|
| 12-01 08:26:33 | P:A10 starts |
| 12-02 01:11:02 to 04:44:54 | paused for Ely's use of the PC: the PAUSE file in A10's 2024-25 folder, 23 of 27 weeks done; held from 01:12:53 |
| 12-02 about 04:56:30 | the launcher stopped (its last heartbeat). It had been started from a desktop app, which updated and restarted then; the launcher was in that app's process tree and logged no exit line |
| 12-03 02:09:50 | started again, detached (Win32_Process Create), so that no app's restart can end it: P:A10 on 2024-25 and 2025-26 only (`--seasons`), then P:A26, P:S70 and P:S95. 2024-25 went on from its 23 finished weeks, with the same knob digest (98cde03c) and settings |
| 12-03 13:40:34 | P:A10 exit 0; P:A26 starts |
| 12-04 02:36:30 to 05:46:28 | paused for Ely: A26's 2024-25, 11 of 27 weeks done; held from 02:37:39 |
| 12-04 10:17:35 | a Windows Update restart (KB5127694, KB5121794) stopped the PC. A26's 2024-25 had 22 of 27 weeks done; the last heartbeat was 10:17:10 |
| 12-04 15:08:01 | started again the same way: P:A26 on 2024-25 and 2025-26, then P:S70 and P:S95. 2024-25 went on from its 22 finished weeks |
| 12-05 02:41:39 | P:A26 exit 0; P:S70 starts |
| 12-05 19:07:20 to 22:50:52 | paused for Ely: S70's 2024-25, 21 of 27 weeks done; held from 19:09:40 |
| 12-06 06:19:54 to 06:23:39 | paused for Ely: S70's 2025-26, 15 of 27 weeks done; held from 06:20:24 |
| 12-06 11:22:11 | P:S70 exit 0; P:S95 starts |
| 12-06 20:22:40 to 12-07 04:56:50 | paused for Ely: S95's 2023-24, 29 of 30 weeks done; held from 20:25:16 |
| 12-08 00:56:21 | P:S95 exit 0; the launcher ends |

- Every step logged repository f9adb199 (app and flubnf clean), the public
  engine and hub 09c96ec8. Each arm has the 84 weeks: 30, 27 and 27.
- The error logs hold only the reporting-gap notices (Massachusetts,
  Minnesota and West Virginia), three in each of 2024-25's weeks, as in
  P:U's.
- Each relaunch rewrote the `start_utc` in the launch record of the season
  it went on with: A10's 2024-25 (it was 2026-12-01T17:25:47Z) and A26's
  2024-25 (2026-12-03T23:09:27Z, the end of A26's 2023-24).
- **Why a pause or a stop changes no number.** A week that goes on keeps
  its finished fits. Each fit's seed comes from its location, its week and
  its replicate (`derive_seed` in app/core/engines/pf.py), so a fit run
  again draws the same numbers. A pause stops between fits.
- **The pre-registration's pause in each round's window was not used.**
  The rounds ran on Ely's laptop, so the replays went on through those
  windows.

## The range ends' scores (2026-12-08)

All with the code of f9adb199 (app and flubnf clean). `pack.py` and the
report ran from this lane's second checkout, where this folder was the
same as at f9adb199, so `data/` was written there.

- **00:58:00 to 01:11:06: P, `score.py build`**, hub clone 09c96ec8: 336
  arm-weeks, the four range ends' 84 each.
- **01:11:06 to 01:11:58: P, `score.py score`**: 17,466 state cells for
  each of the six arms, against the settled truth (last week 2026-09-26).
- S was not scored again: its cells of 12-01 21:48 already hold all six
  arms, with the reading's truth.
- L's and U's cells, on P and on S, equal those of the first records
  (cbf0b806) row for row.
- **01:12:25 to 01:12:31: `pack.py`** wrote `data/` with all six arms.
  Every file read back identical. P's L still equals the weight screen's
  w0.25-k0.7 on all 401,856 quantile rows and in every score column of its
  17,466 cells. L's and U's quantile columns equal those of the first
  records.
- **01:12:47 to 01:12:49: `score.py report`.** The output is
  [report.txt](report.txt) (its first, empty line dropped). Its U lines
  and the rule are those of 12-01.

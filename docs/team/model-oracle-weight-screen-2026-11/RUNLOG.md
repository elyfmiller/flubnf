# Run log: the Oracle weight screen

Model lane, Ely's Windows PC. Times UTC.

## Before the freeze (2026-11-27)

- **The scripts.** `replay.py`, `replay.ps1`, `arms.py` and `score.py`
  were written first.
- **The pilot.** One week (2024-12-07, Arizona and Ohio) was replayed. Its
  live arm rebuilt the stored member exactly (`arms.py check`, max
  difference 0). No truth was read.
- **17:52:58, the replays start** (`replay.ps1`). The run's settings:
  - code: repository eab21ba9, hub 09c96ec8;
  - engine: public, lanl/PyBNF 8410f794 from the locked wheel, bngsim
    0.15.1;
  - fitting: 52 locations, replicates 3, particles 10,000;
  - knobs: oracle.w 0.25, oracle.narrow 0.7, pf.seed_denominator
    season_total_early;
  - below-normal priority.

  From eab21ba9 to 73365300, only files under `docs/` changed.
- **17:58, the freeze.** `PREREG.txt` was frozen (sha256 0626c2ba...279a)
  and made read-only. Commit 73365300 (17:58:24) holds it, and it was
  pushed to `dev` at once. The committed blob hashes the same.

## The replays (2026-11-28 and 11-29)

- **2026-11-28 00:00:00 to 08:31:59: first pause**, to free the PC's CPU.
  - How: a file named `PAUSE` went in the running season's root (2023-24).
    `app/core/retro.py` then drains the runners between fits and holds
    them, with run_meta status "paused".
  - Resuming: removing the file restarts the fits not yet done; finished
    fits are kept.
  - Effect: each fit has its own model, configuration and seed, so a pause
    changes the wall clock and no number.
- **18:54 to 19:00: check of 2023-24.** All 30 stored weeks ran through
  `arms.py check`: every week identical (max difference 0).
- **19:00:56 to 21:07:05: first arm build.** `prebuild.py` ran for 2023-24
  and 2024-25. It is `score.py build`'s loop body for the weeks already
  stored, with each week checked first. It built 54 weeks, every one
  identical.
- **From 21:07: a pass every 20 minutes.** While the replays ran,
  `prebuild.py` ran over 2024-25 and 2025-26 for the weeks stored since the
  last pass (logs `prebuild-pass1` to `14` and `prebuild-r2-pass1` to `13`).
  Every week was checked identical before its arms were built.
  - The wrapper's stop: the loop's wrapper stopped after pass 14 (2026-11-29
    02:20). It misread a one-line output as a failure. The pass itself had
    exited 0 with nothing to build. The wrapper was fixed and restarted at
    07:39.
- **2026-11-29 01:40:09 to 07:39:08: second pause**, the same way
  (`PAUSE` in 2025-26).
- **12:13:11, the replays end** with exit 0.
  - Weeks: 30, 27 and 27, run_meta status "done".
  - Engine: every week's build is the same (public 8410f794, dirty false).
  - Error log: 81 lines, all reporting-gap notices (Massachusetts,
    Minnesota and West Virginia: NaN weeks dropped), three in each of
    2024-25's 27 weeks.
  - The arm loop was stopped while idle, before its last pass.

## The scores (2026-11-29)

- **12:13:55 to 12:26:58: `score.py build`.** `arms.check` ran first on all
  84 weeks: 84 identical, max difference 0. It then built the one week
  without an arm file (2025-26, 2026-05-16). `build` skips existing files,
  so the 83 that `prebuild.py` made were kept. The arms ran on code
  73365300.
- **12:27:09 to 12:29:53: `score.py score`.** 17,466 state cells per arm
  over 84 weeks, scored against the settled truth and the FluSight-baseline
  of hub 09c96ec8.
- **12:29:59 to 12:30:05: `score.py report`.** The output is
  [report.txt](report.txt).
- **12:30:58 to 12:31:08: `pack.py`** wrote `data/`; the quantiles read
  back identical.
  - The first run: it stopped on reading back its temporary file. pandas
    took the `.tmp` name as uncompressed. The read-back now names gzip.
    Nothing had been kept.

## Copies

`prebuild.py` and `run.ps1` ran from a scratch folder that named this
folder and the repository by absolute path. The copies here find both from
where they sit; nothing else differs. The 20-minute loop that called them
is not kept.

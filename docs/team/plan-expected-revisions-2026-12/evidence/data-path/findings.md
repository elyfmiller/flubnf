# B. The data path: where a revision correction enters, and proof that nothing reads the wrong series
2026-12-27. Lines are main 05c239a ($S/devtree) unless marked (prototype). Prototype: B/tree, diff in B/prototype.diff (about 340 lines, app/ only).
The estimator inside it is a stand-in (pooled in-season median by lag). It says nothing about which factors to use or whether correcting scores better.

## 1. Decisions
1. **The run writes its own corrected copy and only the models read it** (design i), with one addition: a guard in the one door the engines use, `data.spec_source`.
   A run that asks for the correction gets its corrected copy or an error, never reported counts. A run that does not ask can never meet the corrected copy.
2. **The copy travels on the run's own spec object, not in the global pin** (`_PINNED`, data.py:280). The Forecast and Data tabs call the Groundhog's walk while a run is on
   (reported.py:355) and would hit a global pin: shown below.
3. **People keep seeing reported counts; model quantities use corrected ones.** `results.json "observed"` stays reported. New key `"corrected"` holds only the changed cells.
4. **Trend categories must use the corrected baseline.** The hub scores the change on one settled series, both ends (its get_target_data_hubverse.R, calc_oracle_output_rate_change, read today).
5. **Asked for and cannot be made: refuse.** No fallback to reported counts.
6. **Do not reuse completeness.py's functions or the "reporting" key**; keep them as the record of a closed study. Three defects in section 6.
7. One switch for both models. To correct one model only, make two runs (Oracle SIHRS only with it on, Groundhog only with it off): the form already does this and no code can mix the two.

**Finding that changes how the old evidence reads:** in today's code the research key cannot raise the Oracle's level. pf.py:2470-2490 rescales every cell's draws so the median at the fit
origin equals `last_observed`, and under "reporting" that is still the reported count (pf.py:1439; only the seed is re-derived, 1226-1232, plus the likelihood column in the lik and both forms).
Checked: filter level 1012 or 1078 with last_observed 1012 gives the same h0 median, 1062. So the 2026-09-07 rejection (RELEASE-1.0.md:574-590) tested the seed and the shape, not a raised level, for the
Oracle; its "both" form did raise the Groundhog's anchor, and the Groundhog got worse. (I read today's code, not the code of that day.)

## 2. Every reader of observed admissions
C = must read corrected, R = must read reported, - = does not matter.

### Live run (app/ui/pipeline.py `_run_all`)
| Reader | Where | Needs | Why, and what changes |
|---|---|---|---|
| Resolve, hash, pin | pipeline.py:669-679 | R | The record must name the hub's bytes. Call becomes `spec_source(spec, reported=True)` |
| Filter fit: rows, rhomult, i0, season stage | pf.py:999 -> 1091 (resolve_state, sihrs_fit.py:170), _repin 1190-1204 | C | Via spec_source, no edit |
| Filter level | pf.py:1439 last_observed -> _pool 2470 | C | Follows from the row above |
| natg truth, anchor_asof | pf.py:1091-1108, 1241 | - | Research; refuse the combination |
| Oracle step: donor bank, y_T, stage target | pipeline.py:766 -> oracle.py:273, 289, 140-190 | C | Pass the corrected path. Donors are past seasons only: pool digest and shrink identical on and off |
| Oracle narrowing, mixture | oracle.py (after the draw) | - | Reads samples only |
| Groundhog: anchor, size kernel, stage, trend | analogue.py:524 -> _walk 575-705; _target_of 542 | C | Via spec_source. Trend needs older weeks corrected too: an anchor-only factor misses it (section 7) |
| Groundhog donors (own past weeks, pool) | analogue.py:599 | - | Seasons before the target only |
| FluSurv-NET bank | flubnf/bank.py (committed) | - | Not NHSN |
| Set-aside match and run-wide rules | analogue.py:659, pf.py:1134, missing.py:192, 236 | R | They read whatever the engine reads. Solved in the copy (section 4) |
| nowcast (horizon -1) | analogue.py:863 | C | Via spec_source |
| `obs` | pipeline.py:690-712 | both | Split: `obs` reported (charts, results.json 1108), `obs_model` corrected |
| Output floor rate | pipeline.py:791, 834 | C | Acts only when all draws are 0 |
| Tail cap level | pipeline.py:975 | C | n times the level the model started from |
| Historical ceiling | pipeline.py:956-959 | C level; ratios - | Ratios use earlier seasons only (tailcap.py:241) |
| Rate-change rows | pipeline.py:539, 934; optional_outputs.py | **C** | Decision 4 |
| Report cards: "latest" and probabilities | pipeline.py:186, 204, 232, 338-351 | text R, probabilities **C** | `_last_obs` serves both today: split it |
| Report fans, grid, last season | pipeline.py:334, 387; report_grid.py:205 | R | Add the estimate as an open marker, labelled; the fan joins to it |
| Reporting gaps in the report | pipeline.py:268 | R | Same either way (a blank stays blank) |
| Settled overlay | pipeline.py:305 | R | Newest vintage |
| US national | the file's US row, fitted as a location; us_national.py reads samples only | C | US = reported US + the states' changes, so the file stays coherent |
| Submission writer, hub check | submit.py:233, hubcheck.py:197, 718 | - | Read rows, tasks.json, population; no admissions |
| Scoring, hub baseline | scoring.py:76, flubnf/baseline.py:45, experiments.py:910 | R | Settled truth. Never a corrected file |
| Home map and cards | home.py:96-118 (110), 188 | probabilities C, text R | Uses results "observed"[-1]; read "corrected" for the baseline |
| Public site | site_build.py:718 (fans), 578 + 469 (cards) | same | Same split |
| Forecast and model charts | forecast.py:374, models.py:267 (run_obs_json) | R | Plus the estimate marker |
| Run label, "data" row | run_label.py:166, runs.py:155 | R | Unchanged, plus one new row |

### Replay (app/core/retro.py `run_week`)
| Reader | Where | Needs | Note |
|---|---|---|---|
| Filter, Groundhog, floor | via spec_source (pf.py:999, analogue.py:524, retro.py:775) | C | No edit to the engines |
| **Oracle step** | retro.py:886 -> oracle.py:270 `observed_source(...)` | C | **Trap:** resolves the file itself, with no spec. Must be passed `vintage=`. Without it, m_0 differs from y_T in every location |
| **_floor_recent** | retro.py:768-780 | C | **Trap:** `except Exception: return {}` would swallow a refusal |
| **Week folder** | retro.py:628 rmtree | - | **Trap:** a copy written into the week's folder first is deleted. Keep it in `<season>/corrected/<asof>/` |
| Map cards, filter weeks | retro_prep.py:119-128 | C | Baseline is the origin draws: already corrected |
| Map cards, Groundhog-only weeks | retro_prep.py:181-190 | C | Reads the vintage; needs the corrected newest count |
| Player "seen" | playback.py:518, 611; player.js:1022 | R | Fans anchor on its last point: add the estimate, reword "what the models saw" |
| Oracle backfill | oracle_backfill.py:100 | C | Passes neither spec nor extra. Refuse a season whose settings carry the switch |

### Around a run
| Reader | Where | Needs |
|---|---|---|
| Data issues box, its walk, its sha256 | reported.py:408, 355; forecast.py:399, 428 | R |
| Data tab, form series, /api/series, week checks | routes/data.py:32-55, 520; forecast.py:243, 1044, 1445 | R |
| Sandbox "from shipped" | sandbox.py:618 | R (say so; it is not the run's cell) |
| Custom datasets | custom_run.py:306, custom_retro.py | refuse the switch: these branches never call spec_source, so the guard would NOT catch it. Hide it (datasets_ui.py:836) and refuse it (1126, 1645, pf.py:1011, analogue.py:531) |
| Cloud lane scripts | docs/team/submission-tools/gh_run.py (cap level from the hub file), round_check.py, scripts/sense_check.py | R; gh_run.py needs the switch if used for a corrected file |

### Caches
| Cache | Key | Safe? |
|---|---|---|
| Vintage frames, Data tab | path only, 300 s (data.py routes:32) | Yes, if a corrected copy never reuses a path: name `corrected_<asof>.csv`, one folder per run |
| Data issues report | path, mtime, size, rule (reported.py:377) | Only with decision 2: its value comes through spec_source, not the key |
| completeness lru_cache | date only, for the process's life (completeness.py:58, 112) | **No**: stale after Update data. Another reason not to reuse |
| Replay fit manifest | prep.json (retro.py:534, 830) | Add `corrected_sha256`: a stopped week made from another copy is rebuilt |
| Season tree | settings.knobs, KnobsMismatch (retro.py:1051) | Yes: on and off cannot mix in one season |
| Playback, stats, map cards, scores, truth | sample, score and truth mtimes | Yes, given the row above |
| Groundhog memo, Oracle bank files | per run, per week folder | Yes |

## 3. Designs compared
| | (i) corrected copy, on the spec | (ii) inside each engine ("reporting") | (iii) inside observed_source |
|---|---|---|---|
| Places to change for the models | 3 calls: console, replay, `vintage=` to the Oracle step | seed, likelihood, last_observed, anchor, trend, stage target, y_T, floor, cap, categories: 10 | 1, but it also feeds the Data issues box, its sha256 and the run route, which need reported |
| Public engine | yes: it sees ordinary rows | no for the likelihood form (lwf.py:424, 611) | yes |
| Off is unchanged | yes, shown | yes | yes, but every display caller is at risk when on |
| Replay | same function, as-of vintages | same | needs a folder and a record a resolver does not have |
| Record | a file anyone can diff, with its sha256 in oracle.json for free | factors only | hidden in a getter |
| Fails safe | yes: the guard | no: a missed place silently reads reported | no |
**Recommended: (i) with the guard.** (iii)'s one good idea, a single door, is kept as the guard.

## 4. Interface
New module `app/core/revision.py` (no engine imports):
```
KEY = "data.revision_correction"; CHOICES = ("off", "on"); METHOD = "<name>/<version>"
class CorrectionError(data.CorrectionRefused)      # RuntimeError, never OSError: callers read OSError as "no such week"
wanted(extra) -> bool
releases(asof, season_start) -> list[Release]      # dated strictly before asof; bytes hashed and parsed from ONE read; no cache
estimate(asof, reported, rels) -> dict             # pure: factors, pairs, notes. The algorithm lanes own this body
corrected_cells(asof, reported, est, keep, names, rules) -> dict   # pure: {(week, fips): count}
rewrite(raw_bytes, cells) -> bytes                 # only changed lines re-emitted
prepare(spec, reported_path, kind, out_dir) -> dict  # writes corrected_<asof>.csv + correction.json, attaches the copy, returns the record
preview(asof, mode, extra) -> dict                 # prepare without writing: the form's line and the refusal before a run is claimed
summary(rec) -> dict                               # for the ledger
```
`app/core/data.py`: `use_corrected(spec, path, kind)` (a plain attribute, not a dataclass field: never in the ledger, lost and so refused on a copied spec) and
`spec_source(spec, asof=None, *, archive=None, reported=False)` with the guard. `oracle.apply_week` also raises when `extra` asks and no `vintage=` came.

Called: console, right after pin_source (pipeline.py:679), into `<workroot>/observed/`. Replay, in run_week before `_prepare_week` (retro.py:855), into `<season>/corrected/<asof>/`.

Rules of the copy, whatever the estimator:
- A reported 0 or a blank is never changed, so zero-anchor choices and gaps read the same. No count is lowered. Whole counts, rounded half up.
- Lag is counted from the as-of week, not from the newest kept row, so weeks_to_drop and the same-day rule need nothing: they trim rows, the others keep their own factor.
- **A set-aside week is copied unchanged.** The engines match it by value (missing.py:236). Corrected blindly, Illinois 638 reads 680, the note says "set-aside not applied" and the model runs on the
  week the forecaster removed. Copied unchanged, the week before becomes the anchor with its own factor.
- "Left out" changes nothing (the location is not run; it still counts in US).
- With "collapsed newest week" or "newest weeks reading 0" on, a location whose corrected series would answer the rule differently keeps its reported counts (31 after 160 is flagged, 33 after 161 is not).
  Apply this only when that rule is on; the prototype always does.

Switch: one entry in knobs.REGISTRY (stage "fit", class "method", affects both, default "off"). That alone gives the form row, `/run`, re-run, the replay form, `flubnf retro --knob`, the fit manifest and the
season guard. Consequence: a corrected run is "modified", so its files carry `-modified` unless the override and a typed reason are given (knobs.py:1092). That is the right default. The model cards
(model-metadata/*.yml) do not mention a correction: **Ely decides** whether they must before a corrected file is submitted.

Record: `observed/correction.json` = method and version, parameters, factors, pairs and notes by lag, reported file (kind, path, sha256), every release (date, path, sha256), corrected sha256, each changed cell
(week, location, reported, corrected), locations left as reported, protected cells. Ledger outcome "correction" = the summary with reported, releases and corrected digests. `data_source` is untouched. One settings row,
for example "newest weeks: estimated, x1.07 / x1.00 (11 earlier releases)". Add correction.json to the archive's copy list (pipeline.py:1284), reclaim's WEEK_KEEP and the replay bundle (replay_bundle.py:128).

Reproduction: same reported bytes, releases, choices and method give the same corrected bytes. A re-run recomputes and compares corrected_sha256; if it differs, the page says which input moved.

Update data during a run: the reported copy is pinned as today, releases are read once in the first second, nothing reads the archive again.

### Failure
| Case | What happens | Words |
|---|---|---|
| No reported file, unreadable release, a copy whose newest row is not its date, a file not ending at the as-of | Refused at the click by preview(); if it arises in the run, it ends "error" before any fit, no files | "Not run: the newest weeks cannot be corrected: <reason>. Set Correct the newest weeks to off to run on the reported counts." |
| Too few pairs at lag 0, live | Refused, same words with the count. A switch that would do nothing must say so | "... 0 pairs, 100 needed" |
| Too few pairs, replay | Runs as reported, the note recorded; the season page counts such weeks | "left as reported" |
| Two-strain, members = 3, "reporting", analogue_completeness, anchor_asof, carried state, dataset | Refused before the engine is claimed | names the key |
| An earlier week missing from the archive | Runs, names it | "11-07 missing" |

## 5. Leakage
- Only releases dated strictly before the as-of are opened; the as-of's own file is the run's reported copy. The Wednesday 21:30 copy is therefore never needed at 17:15. The live run at 17:15, the live run after 21:30 and a later
  replay of that week give the same corrected file (56be2c17...).
- Canary: every later file and the live file multiplied by 10, five as-of weeks over three seasons and this one: corrected bytes identical.
- A date is not proof of when a copy was made. All 102 archive files end at their own date, but of the 100 I could compare with the hub's commit history, 4 differ from the first release in their last four weeks
  (2023-10-07 9 cells, 2024-03-30 27, 2024-04-27 17, 2024-11-16 41; about half of the first, second and fourth equal the next release). Replays already read these files.
- Shipped snapshots (data/vintages): all 8 were committed the Wednesday after their date.
- **The hub archive skips 2026-11-07.** Factors barely move without it (12-19 lag 0: 1.065 with 323 pairs, 1.067 with 367). Ship it as a ninth snapshot (hub commit 77d50c49, 2026-11-12); this also adds a replay week.
- For the algorithm lanes: asof_values.csv.gz is not the first release for 2026-03-28 (81 cells) and 2026-10-31 (19 cells); releases.csv.gz is.

## 6. completeness.py and "reporting"
Leave both, unchanged and unused; add one line to the docstring pointing at revision.py. Refuse them together with the switch. Reasons:
1. `factors` loads the as-of from the archive (completeness.py:83): on Wednesday 17:15 it raises FileNotFoundError. Shown.
2. Process-long caches keyed on the date alone (58, 112).
3. The Oracle's level cannot move (section 1), and the likelihood form is refused on the default engine.
Worth copying: pooling over jurisdictions, in-season only, a maturity gap, the MIN_VALUE filter.

## 7. What I ran
Real: resolver, prepare, _pool, Oracle step, Groundhog, floor, files, report, on the real hub files. Faked: BNG2.pl and the fits (draws whose median sits 7% off the count they were given). **No real filter fit was run.**
- **Off = main.** Full console run, 53 locations x 2 replicates, main against the prototype: 440 files each, 438 identical, the other two differ in run time only; the recorded spec is identical and so is the outcome
  (but for the report's byte count, which holds the run time). Stored replay week identical.
  One unavoidable difference: a run already modified by another setting gets one more row in knobs.json's table, as with any new setting.
- **On, every file open logged.** Filter (53 reads), Oracle bank and Groundhog opened only the corrected copy; `obs` the pinned reported copy; scoring the live file; the report's history the archive. Nothing else opened either.
- On: 78 lines of 13,516 differ, all in 12-12 and 12-19. US 22,112 -> 23,554, the states' sum. last_observed equals the corrected count in all 106 cells. No location with m_0 off y_T. Donor pool digest unchanged.
  h0 medians on over off: 1.065 (Oracle, 53 locations, with fake fits), 1.063 (Groundhog).
- Replay week: same picture; with `vintage=` left out all 3 locations showed m_0 off y_T, and now it raises. Resume: same releases, no refit; three mature releases removed, refit.
- Global pin against spec attribute: the Forecast tab's walk read 1,078 with the global pin, 1,012 with the attribute.
- Anchor-only factor (design ii) against the copy, Groundhog with stage 0.5 and trend 0.1, US h1: 18,866 against 19,354; reported 17,711.
- Trend baseline, 52 states, one week ahead: mean probability of an increase 0.67 against the reported count, 0.55 against the corrected; the likeliest category changes in 12 states (fake fits; direction is general).
- Refusals: a mislabelled archive file and an October week with 0 pairs both ended "error" with no submission. weeks_to_drop = 1, a backdated run, rate-change rows and the cap all ran.
- All 105 replay weeks of 2023-24 to 2026-27: none refused; 30 left as reported at lag 0 (9, 7, 8, 6 by season) with the stand-in's 100-pair minimum. 2023-24 factor 1.00 all season.
- Existing tests: the 95 test files that touch runs, replays, settings or the Oracle step: 1,852 pass, 8 skipped, 1 fails as it must (test_knobs.py:86 lists every setting; add the new one). The rest of the
  suite was not run.
- Cost: about 1 second per week.

Slip: one `git status` in my copy refreshed the stat cache of $S/devtree's index (its .git file points there). No content changed; devtree is clean. I removed the link.

## 8. Work list
| File | Change |
|---|---|
| app/core/revision.py | new, about 250 lines |
| app/core/data.py | use_corrected, CorrectionRefused, the guard |
| app/ui/pipeline.py | prepare after the pin; obs / obs_model; `vintage=` twice; report baseline; results "corrected"; archive list |
| app/core/retro.py | prepare, manifest digest, `vintage=`, _floor_recent lets the refusal through |
| app/core/oracle.py, oracle_backfill.py | guard; refusal |
| app/core/knobs.py, missing.py, datasets_ui.py | the entry; hidden and refused on datasets |
| home.py, site_build.py, retro_prep.py, playback.py + player.js, report_v2.py, forecast.html, model.html | baseline from "corrected"; the estimate marker |
| routes/forecast.py, runs.py | preview refusal; settings row |
Tests to require: off-unchanged (golden files), the open log as a test, canary, set-aside, zero and blank, rule boundary, 17:15 hub, mislabelled copy, copied spec refused, apply_week without a file refused, resume,
walk during a corrected run, dataset refusal, members = 3 refused before the fits, run -> re-run same digest.

**For 2027-01-02:** the model path (first six rows, without the display rows) is what a run needs. If the display work is not ready, leave rate-change rows off and hide the trend cards on a corrected run rather than show
probabilities against the wrong baseline. Not done here: the display rows, preview(), dataset refusal, a real fit on a corrected copy (do that first, on the Mac or the Windows PC).

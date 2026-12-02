# App lane notes

The console, the launchers (FluBNF.command, FluBNF.app, FluBNF.bat,
setup.sh, setup.ps1), Windows, CI and the docs, and the shared context
pages (TEAM.md, team/README.md, FLUSIGHT-2026-27.md). Works on `dev`.

## Now

- 2026-11-29 (evening): #27 is merged into `dev` with a merge commit
  (a72bf66e), CI green. It is on `dev`, not yet on `main`; it reaches
  `main` with the next `dev` to `main` pull request.
- 2026-11-29 (later): #27 into `dev`: the hub's population
  share as a flag. A `wk inc flu hosp` quantile above the share in
  hub-config/validations.yml (max_hosp_popn_frac: 0.5% since
  2026-11-12) is named per location on Output's file badges, its date
  lines and the run page ("Above the hub's population limit in N
  locations": a warning while the round is open, a quiet mark once
  closed) and by scripts/sense_check.py; the writer keeps the location
  (decided 2026-11-11). The share comes from the hub clone's
  validations.yml when it has one, else FluBNF's copy (cdcepi
  2e59ad41). None of the 140 stored submission files is above 0.5%, so
  nothing changes on today's state.
  - Checked: the full suite on macOS on the rebased commit (48923654),
    6,411 passed with the 23 known laptop-only failures; CI green; a
    review from four angles with skeptics, then a replay of every
    confirmed finding and 51 test mutations; the hub's own R check
    agrees with the flag on every stored file at 30%, 0.5%, 0.25% and
    0.1%.
  - Follow-ups, none blocking:
    - FluBNF's copy of hub-config/tasks.json is behind the hub's: since
      cdcepi 622bb15b (2026-11-20) the window ends on the Thursday
      (`end: -2`), the copy says Wednesday. The console's due line and
      "Window closed" follow the copy (display only), and
      test_the_vendored_tasks_json_is_the_hubs fails wherever a hub
      clone is set for the tests.
    - Setup's sparse hub clone (HUB_DIRS in setup.sh, setup.ps1 and
      flubnf/settings.py) has no hub-config, so a standard install reads
      FluBNF's copy of the share until FluBNF ships a new one. Adding
      hub-config to the sparse set and to pull_hub's self-heal would let
      every install follow the hub on Update.
    - The removal of a flagged location from the final file (decided
      2026-11-11: per location, never automatic, recorded) is not built.
- 2026-11-29: #26, `dev` to `main`, is merged (`main` d04ef5d3, the same
  tree as `dev` 996ac7f3): #25, these notes, and the weight screen's
  results (`docs/team/` only: no weight passes the rule, so the Oracle
  stays at 0.25). FluBNF.command fast-forwards `main` on open, so the
  2026-12-05 round (files due Wednesday 2026-12-02) is the first on #25.
  - Checked before the merge, on 05788bcb (the weight-screen commit came
    after it and changes only `docs/team/`; CI passed on 996ac7f3): the
    full suite on macOS, 6,365 passed under JavaScriptCore and node with
    the 23 known laptop-only failures; two gated consoles, this tree and
    `main` 98bd05ef, each on a fresh copy of the same stored state,
    answered 649 pages and GET routes with the same status codes and the
    same content apart from the build mark, generated ids, render times
    and Storage's Retrospective bar width (13 bytes of view-time cache);
    both trees write the same 543 files on first open and viewing, with
    no archive record, results, submission file, ledger or setting
    changed. Run from both trees on the same copy, the archive rule gives
    the same answer for every folder, run and week; none of the 10 runs
    that wrote no file reached the archive step. `main` reads every
    record this code writes.
  - Follow-ups, none blocking:
    - Also on `main`: a week with no archive folder takes the first run
      archived into it, a backtest or a run that wrote no file included,
      even over the real-time run Output's Archived weeks stands by. Only
      2026-10-31 to 11-21 have runs and no folder; archiving their four
      real-time runs (2026-11-27 (night), below) closes it for them,
      together with the backtest-order follow-up. The code route: with no
      folder, `_archive_run` weighs the new run against `held_after` over
      the week's runs instead of against nothing.
    - Also on `main`: `archive_record.py`'s module docstring says a
      later backtest replaces a real-time run "only when no real-time
      run wrote one"; the code never lets a backtest replace a real-time
      run the archive holds, whether or not that run wrote files.
    - New with #24's notes: the rollback line said "a local branch with
      no upstream"; a local `main` or `dev` with its upstream unset still
      fast-forwards to origin's copy. Corrected below.
- 2026-11-28 (late night): #25 is merged into `dev` with a merge commit
  (34983d17), CI green: a run that wrote no submission file never
  replaces one that did, and the runbook line on backtests is reworded.
  Both reached `main` with #26 (2026-11-29). The backtest-order
  follow-up below stays open.
- 2026-11-28 (night): #24, `dev` to `main`, is merged (`main` 98bd05ef,
  the same tree as `dev` 5d2bf1dd): #23 and these notes. FluBNF.command
  fast-forwards `main` on open, so the 2026-12-05 round is the first on
  this code, together with #8 to #22.
  - Checked before the merge: CI green; the full suite on `dev`'s tip on
    macOS, 6,364 passed under JavaScriptCore and node with the 23 known
    laptop-only failures; two gated consoles, this tree and `main`
    d7d23448, each on a fresh copy of the same stored state, answered
    748 pages and GET routes with the same status and content (apart
    from the build mark and generated ids), and every past week opens
    the same run on both; both trees write the same files on first open
    and viewing (rebuilt report.html, Retrospective caches, logs), with
    no archive record, ledger or setting changed; `main` d7d23448 reads
    a `null` record and an archived incomplete hub-named run and keeps
    or replaces the same way.
  - Nothing changes on today's state: the 13 archive folders hold
    hub-named files, and the weeks 2026-10-31 to 11-21 (no folder) have
    only -modified runs. The new rule applies from the next run archived.
  - Follow-ups, none blocking:
    - In #25 (merged into `dev`, 34983d17; not on `main` yet):
      - docs/FLUSIGHT-2026-27.md says the names-first replacement does not
        apply to "a backtest of a past week". The code's exception is a
        backtest over a held real-time run; a hub-named backtest does
        replace a -modified backtest. #25 rewords it.
      - New with #23: complete -modified, then incomplete hub-named, then
        a run that wrote no file leaves the week's archive with no
        submission file (on `main` the complete -modified run stays).
        #25: a run that wrote no file never replaces one that did.
    - Open, on `main` too: the keep rule decides run by run, so the order
      runs finish in matters. A hub-named backtest archived first keeps a
      later real-time -modified run of the week out, so a shipped-settings
      backtest of 2026-10-31 to 11-21 would become that week's archive and
      Output's Archived weeks would show it over the real-time run.
- 2026-11-28 (evening): #23 is merged into `dev` with a merge commit
  (06001f5d), CI green. Both follow-ups below are now on `dev`, not yet
  on `main`; they reach `main` with the next `dev` to `main` pull request.
- 2026-11-28 (later): #22, `dev` to `main`, is merged (`main` d7d23448, the
  same tree as `dev` e3b4823e). FluBNF.command fast-forwards `main` on
  open, so the 2026-12-05 round is the first on this code.
  - Checked before the merge: CI green; the full suite on `dev`'s tip on
    macOS under JavaScriptCore and node, 6,361 passed with the 23 known
    laptop-only failures; a gated console on a fresh copy of the stored
    state answered every page and GET route (all 67 runs, all 16 archived
    weeks, every season) with no 5xx or traceback and the right run
    shown; the first open changes no stored run, archive, ledger or
    setting; launchers, dependencies, the engine, submission files,
    their names and the hub check are unchanged; `main` 2a540a34 still
    reads state written by this code.
  - Rolling back: with the clone on branch `main`, a local reset is
    undone at the next open (the fast-forward). A rollback holds as a
    revert commit (on `origin/main` or a local one on `main`), a
    detached checkout, a local branch of a name origin does not have
    (for example `git switch -c rollback <sha>`), or FLUBNF_UPDATE=off.
  - Two follow-ups, neither blocking, both in #23 (merged into `dev`,
    06001f5d):
    - `archive_record.held_reason` checks completeness before the names
      rule, so a complete -modified run keeps a later incomplete
      hub-named run of the same week out of the archive. #23: a
      hub-named run replaces a held -modified archive whatever its
      completeness (not as a backtest of a real-time week, nor on part of
      the hub set over a complete whole-set run), and an archive with no
      file is held to neither name.
    - test_model_name_ratchet.py counts the untracked `app/state`, so it
      fails in a clone that has run the console (89/840 ceilings with no
      headroom); it passes in CI and clean checkouts. #23 skips
      `app/state`.
- 2026-11-28: #20 and #21 are merged into `dev` in order, each with a
  merge commit (#20 2375292e, #21 0b7db42f). CI passed on both, and #21
  still merged cleanly after #20.
- 2026-11-27 (night): two pull requests into `dev`: #20 (the
  weekly report's red tail figures follow the run's own cap; the cap is
  read as the run recorded it, and new runs record it in the report
  bundle) and #21 (the newest real-time run on Home, the default report,
  the model pages and Output's card whatever its settings, marked when
  modified; such weeks archived; Output's Archived weeks reach the weeks
  2026-10-31 to 11-14 that were never archived). They merge together
  without conflicts. Both pass the full suite on macOS under
  JavaScriptCore and node apart from the 23 known failures.
  - Found from the owner's console (on `main`): Output's archived-week
    "Open" and Home's Weekly report opened the 2026-10-31 round's report,
    because every run since was made with modified settings.
  - To archive the four unarchived weeks for good, run
    `pipeline._archive_run` with each run's as-of date, not the round
    date, with the console idle: 20261104T112932-b8c42f (2026-10-31),
    20261112T081320-cf3385 (11-07), 20261118T122436-8089f5 (11-14) and
    20261125T205457-e27e6e (11-21). Corrected 2026-12-01: this note
    first named 20261104T115729-e5c9d5 and 20261125T221251-f9f105,
    which ran cap 15 and Oracle blend weight 0.5. The files on the hub
    for rounds 11-07 and 11-28 come from b8c42f and e27e6e. The picker
    on `main` shows e5c9d5 and f9f105 for those two weeks, so it does
    not reach the submitted runs.

- 2026-11-27 (later): #16 to #19 are merged into `dev` in order, each
  with a merge commit (#16 5862d429, #17 9d7537bf, #18 41149bb7, #19
  445aba63). The merged tree is the one tested below; the model-name
  ceilings stay at 89 files and 840 lines.
- 2026-11-27 (evening): the second batch of the review's "Now" items is
  in four pull requests into `dev`, merged in this order, each with a
  merge commit.
  - **#16 (ui/run-label):** one name for a run on every page, "Data
    through Nov 21 · forecasts for weeks ending Nov 28 to Dec 19", with
    its FluSight round (or "Not a FluSight round") on a quieter line
    (app/core/run_label.py, kit macro tips.runname). Storage's ledger is
    grouped by round; the weekly report's header and title use the label,
    with the year rule taken against the run's as-of.
  - **#17 (ui/glossary-and-help):** the Glossary as its own open card on
    Methods (app/core/glossary.py keys, anchors g-<key>), linked from
    each "?" or "i" about a glossary word (the kit's gloss= key,
    tips.term). Help popups are opaque, close on Escape and a click
    outside, and are placed off the field they explain
    (FluBNFUI.place). #16 is merged into it (Forecast's Settings "i" and
    Output's "i" resolved by hand).
  - **#18 (ui/plain-outcome-lines):** Check for new data ends in one
    plain line ("No new flu data since Nov 21: you are up to date" unless
    a file FluBNF reads changed); the clone's commits, Home's component
    versions and the run page's software versions sit in closed folds
    that remember each reader's choice (tips.fold remember=True).
  - **#19 (ui/report-tail-legend):** the weekly report has one legend
    line for the h3 97.5% figures, one Submitted / Before cap switch, and
    a "cap applied" link only on cards the cap changed; rounding alone no
    longer reads as a cap.
  - All four merged pass the full suite on macOS under JavaScriptCore
    and under node (6,307 passed) apart from the 23 tests that fail on
    `dev` on this Mac too. The model-name count is unchanged (89 files,
    840 lines).
  - Each branch had a review of the merged tree, and its findings were
    fixed and checked twice before the pull requests opened.
  - Left of the review's "Now" items: named presets and the form's
    opening state, the "Mark as submitted" record, the submitted rounds
    scored, the influenza filter's label and assumptions line, the
    Sandbox loader and Check, and the newcomers' guide; the first three
    and the filter's wording still wait on Ely's answers (2026-11-27).
  - Not yet under the one run name: Run settings' "forecast date" and
    "live target-data through", the Data card's "Data through", the
    chart's "observed (as of ...)" and saved figure's "Data as of ...",
    the running card, Models' Quick run date, the Retrospective pages
    and the "Next round ... needs data through" alert.

- 2026-11-27 (later): #11 to #15 are merged into `dev` in order, each
  with a merge commit (#11 f053ce6d, #12 00e9ccca, #13 ffeb9bc4, #14
  f0a64a87, #15 a3404ead), and the model-name ceilings are at 89 files
  and 840 lines.
  - CI found two things this Mac's run could not: three upload tests
    read the check's outcome, which depends on the engine being
    installed (they now set it), and the served-page test harness failed
    on node's native events (it now sets their target itself). Run the
    served-page tests under node too (CI's engine) where JavaScriptCore
    is installed.
  - #13 carried #12 and #14 carried #13 (merged in before CI), so each
    merged without a conflict; the old `.seg` pill styles went with #14.
- 2026-11-27: the first batch of the 2026-11-27 user review's "Now"
  items is in five pull requests into `dev`, merged in this order, each
  with a merge commit: #11 (a test that the two models' hard-wired names
  cannot spread: 91 files, 845 lines), #12 (one upload place on the Data
  tab, a check that says what can forecast, Run off when nothing can,
  the Use button kept with Run waiting for it, one group picker), #13
  (no pill-shaped controls left; Model settings as a disclosure row; the
  chosen segment's focus ring), #14 (the Forecast chart: models together,
  50/80/95 ranges, labelled axis, US first, Save figure) and #15 (Output's
  Your data always shown, Delete apart in a quiet danger style, plain
  progress steps, rescore by POST with a Rescore button, one Storage
  address, one name for the mechanistic member).
  - Merging: #13 conflicts with #12 in `app/ui/static/tabs/forecast.css`
    and `app/tests/test_ui_kit.py`, and #14 with both in
    `forecast.css`; each resolution keeps both sides (the shared picker
    rules live in `nau.css`). After the five, one commit deletes the old
    `.seg` pill styles and their allowance in `test_no_pills.py` and
    lowers the ratchet to 89 files and 840 lines. All five merged with
    that commit pass the full suite on macOS apart from the 23 tests that
    fail on `dev` on this Mac too.
  - Each branch had a review of the merged tree, its findings fixed and
    checked again before the pull requests opened.
  - Left of the review's "Now" items: named presets and the form's
    opening state, a "Mark as submitted" record with Home's status, the
    season's submitted rounds scored, one run label, the influenza
    filter's label and assumptions line, plain outcome lines and the
    glossary, the Sandbox loader and Check (its filter change is the
    Engine lane's), and a one-page guide for newcomers. Presets, the
    submitted record and the filter's wording wait on Ely's answers:
    which settings and which files were submitted each round (a draft
    table from these notes and the Submission lane's branch is with Ely),
    and the sentence on what the filter assumes for sample counts.

- 2026-11-12: the 2026-11-14 round's files are in
  (cdcepi/FluSight-forecast-hub#4060, both members; the hub's validation
  passed). Both members ran with the tail cap at 10x on the `larger`
  level (Ely, 2026-11-11). The deadline was Thursday this round: the
  hub's tasks.json (cdcepi d0357402) moved the window's end from -3 to
  -2 for Veterans Day. The console reads the vendored tasks.json, so on
  Thursday its "Window closed" and next-round date were wrong (display
  only: the run and the files ignore the window).
  - Merged into `dev` after the files: #2 (60638b5c), #3 (e3e3b095), #1
    (b9b8151b) and #4 (ad46cdc2). `dev`'s tree is the trial stack's
    (965c7621), whose full suite on macOS failed nothing that `dev`
    alone did not.
  - #1 was merged by hand. `dev` and app-ux have two merge bases
    (435aa362 and 4fcfd1e8): git merges them cleanly, and GitHub's check
    called it a conflict. The merged app/ui/pipeline.py is app-ux's plus
    the tail level's lines, and both team notes are `dev`'s.
  - CI: on 2026-11-11 GitHub moved ubuntu-latest to 26.04. It has a
    broken /usr/bin/grub-ntldr-img link and no system Python 3.12; the
    tests that assumed either were fixed in #6 (90a3a4e8).
  - Next (App):
    - (In #27, merged into `dev` 2026-11-29: the flag below, without the removal.)
      FluBNF's population check uses the hub's own share. It reads
      popn_frac from the hub clone's hub-config/validations.yml,
      falling back to a vendored copy that the suite compares with a
      hub clone, as tasks.json is handled. FluSight's was 0.001 at
      cdcepi e363d512 (2026-10-29) and is 0.005 on cdcepi `main` as read
      on 2026-11-29 (the file has changed since), while FluBNF's bound
      is 30% (hubcheck.py, PLAUSIBLE_POPN_SHARE).
    - The check reports in the hub check, on the Output card and in
      scripts/sense_check.py. It flags the location and keeps it, with
      the removal Ely decided (below). It must not take _hub_gate's path
      in submit.py, where a location that fails the 30% bound is dropped
      from the file on its own.
    - The round window comes from the hub clone's tasks.json, so a moved
      deadline like this round's shows as it is.
  - Later on 2026-11-12: Ely merged the dev-to-main pull request #7
    (main 2a540a34, the same tree as dev cab42c88). Then two pull requests
    went into `dev` (68dd5dcc):
    - #8, from another session: app/tests/conftest.py sets perflog.SLOW_MS
      to infinity for every test.
    - #9: tests that a slow Windows runner failed now and then, found by a
      search of CI's failures since 2026-10-22 (the slow-request log in
      test_window_comfort and test_reclaim, the warm's week in
      test_retro_delete_warm, node's cold start), and the Windows
      takeover's reused-pid bug: cli._ancestor_pids took a dead parent's
      recycled pid for an ancestor, so the takeover refused to stop a
      console that held it. The walk now stops at a parent that has
      exited, cannot be opened, or was created after its child.

- 2026-11-11 (early): two more things are known, from pass 8's check of
  the import, recorded as they are (the reviewer's ruling, eighth pass).
  - **A Replace's refusals say "from this bundle" whatever is at the
    name.** `_protected_words` and the two refusals while the run is held
    (its results still being prepared, or the run already being deleted
    or replaced) in `app/core/replay_bundle.py` begin "<season> from this
    bundle is imported as <stamp>" without asking whose run that is.
    Since pass 8 a plain import says whose it is ("<season> is imported
    as <stamp> from another file; a Replace import puts this bundle's run
    in its place."), and with the retro root in FLUBNF_PROTECT_ROOTS that
    Replace is then refused in a protected folder. A fix, if taken, is
    words only: drop "from this bundle" from the three openings, and
    leave the Replace clause out where `reclaim.is_protected(dst)`.
  - **A run's Delete that fails says "Nothing else changed." when part of
    it may be gone.** The archived run's Delete (`app/ui/routes/retro.py`)
    and Storage's Delete (`app/ui/routes/storage.py`) answer an error
    from `retro.delete_tree` with that detail. A delete that fails part
    way has removed some of the run; since pass 8 (e42fa8ae) the run's
    imported.json goes first, so even a delete that fails on its first
    other file leaves every data file but no import record, and the run
    no longer shows as imported. The order is right (a part run is never
    taken for a whole import); the sentence is not. A fix, if taken: the
    detail "Part of it may be gone; delete it again." in both places.
    imported.json is not written back.

- 2026-11-10 (late night): nine more things are known (pass 8's checks,
  and three findings of pass 7 left open), read on this branch at 340e7d76
  (its hint change was then taken back in fbefd383; see the last item)
  and, for the import, on app-final at 435aa362 (pass 8's import fixes,
  89693ba1 to 853ab768). Three are in the import of a replay bundle and
  the console's Delete of a run (app/core/replay_bundle.py,
  app/ui/routes/retro.py, app/ui/routes/storage.py), three in the season
  report and the season page while a delete holds the run, and three in
  the "more earlier seasons" hint of Your data's check
  (app/core/datasets/checks.py). A fix is to follow for two of them, as
  each says; the others are recorded as they are.
  - **A Replace's old run can stay, in part, beside the new one for
    good.** As app-final has it (this branch has the same code there):
    once the new run is in, a Replace lets the old one go by renaming it
    from `<run>.replaced-<pid>-<hex>` to `<run>.dropping-<pid>-<hex>` and
    deleting that (`_drop_aside`). When the disk refuses that rename (on
    Windows, a file in the old run held open by another program), the
    old run is deleted where it is, its imported.json first, and a
    delete stopped part way by the same file leaves part of the run
    under its `.replaced-` name with no imported.json. The sweep never
    puts such a tree back (only a whole import goes back) and never
    deletes it (it names no bundle, so it never matches the import at
    the name), so an import of that season and stamp names it as a
    run an earlier Replace set aside ("An earlier Replace set a run of
    <season> aside in <folder>, and the console keeps it there: ..."),
    though it is part of one. (Every import names it once the
    process that left it has ended or an hour has passed; before that,
    an import from another process, such as `flubnf retro import` while
    the console that left it runs, passes over it.) Nothing is lost: the new run is whole at
    the name, Storage lists no row for the part, and its reclaim passes
    over it. It is deleted by hand.
  - **An import that fails on a disk error does not name a kept run.**
    `import_bundle` adds the sentence that names an old run a Replace
    kept aside (`_asides_left_words`) to a refusal (`BundleError`) and
    to a finished import's notes, never to an OSError (a full disk, a
    folder it cannot write, a rename the disk refuses). The console then
    says "Could not import: <error>." and `flubnf retro import` "could
    not import: <error>", and neither names the kept run; the next
    import that is refused or finishes names it again.
  - **A Delete of a run leaves the trees beside it, and says nothing of
    them.** The archived run's Delete (Retrospective) and Storage's
    Delete remove the run's own folder (`retro.delete_tree`) and nothing
    beside it: an old run a Replace kept aside
    (`<run>.replaced-<pid>-<hex>`) and an import's dead temp tree
    (`<run>.importing-<pid>-<hex>`) stay, the Delete's message names
    neither, and their size is not in its "freed". The next import of
    that season and stamp, from any file, sweeps the temp tree and puts
    the newest whole run kept aside back under the name, so after a run
    is deleted on purpose an older run can be back at its name. The
    import says so: on app-final from a42a2948 (pass 8's R2), a plain
    import of another file is refused with "<season> is imported as
    <stamp> from another file; a Replace import puts this bundle's run
    in its place." and "An earlier Replace stopped part way and left an
    earlier run from another file in <folder>; it is back under its own
    name now." (on this branch too since the merge 04aab15c). The
    Delete itself is silent. A fix is to follow that merge.
  - **A refused delete can leave a cached season report with no national
    figures for the run.** On this branch since 209ba54f, a report build
    that meets a delete's mark while it works out the national aggregate
    (the US row of a run that did not fit US itself: the sum of its
    states) gets none: `retro.national_aggregate` raises `TreeBusy`, and
    `us_national.aggregate_row` gives its sentence as the US row's
    reason ("the run is being deleted or moved, so its national
    aggregate was not built"). The build goes on. When the delete is
    then refused (the run's results or week maps still being prepared,
    say) or fails, the mark is lifted before the report is written, so
    `build_season_report` writes it: a report whose US row carries the
    CDC comparators alone, with that reason, though nothing was deleted.
    It is the season's report until one of its inputs is newer
    (`_newest_input`; the aggregate's cache,
    playback_cache/us_aggregate.json, which the results page writes when
    it next works the aggregate out, is one). Fix to follow: the report
    build raises `TreeBusy` there too, and asks later.
  - **A report build that meets a delete which already removed weeks
    does not say "ask later".** `TreeBusy` comes only where a write is
    refused. A build that passed its first look before the delete's mark
    and then reads a week the delete has taken fails on that read, and
    `_season_report` (app/ui/routes/retro.py, about lines 1674 to 1680)
    answers a FileNotFoundError with the no-observed-data sentence ("No
    observed data to score against. Update data from the Data tab.", 503
    with no Retry-After), an UnknownWeek with a 404, and anything else
    as a bare 500 (pass 7b's skeptic). The page's background build
    (`season_export.report_job`) ends with the error's class name and
    message.
  - **Nothing asks again after "ask later".** The season page's map
    (app/ui/templates/retro_season.html, about lines 1076 to 1086) and
    the player's forecast panel (app/ui/static/player.js, about lines
    1004 to 1011) show the sentence of a 503 with Retry-After (the run
    is being deleted or moved) and keep nothing for the week, but
    nothing asks again on its own: Retry-After is read only as there or
    not, never as a time. The week is asked for again only when it is
    drawn again (the player moves to it again, or a control of the
    forecast panel redraws it). After a refused delete the panel keeps
    the being-deleted sentence though the run is still there, and on a
    paused player left alone it never clears.
  - **For a file of the newest season only, the figure counts every
    group, zeros and gaps alike.** With no earlier season to go by,
    `groundhog_donors` gives an ordinary season of every group: the 30
    donor weeks needed over `window_weeks_a_season` (five weeks of the
    window, four around a week 53) for each group the file has
    (`more_seasons`). A donor week needs a value above 0 and one above 0
    the horizon later, so a group reading 0 in every week gives none,
    and a hubverse location reported every other week (NA between)
    gives none at horizons 1 and 3; each still counts as giving five.
    One series with cases from 2025-08-02 to 2026-01-17 (MMWR week 2)
    says "give about 6 more earlier seasons of data"; with six more
    groups at 0 in every week it says "give about 1 more earlier season
    of data", though one more season like the file's gives each horizon
    5 of the 30. Six locations reported every other week beside the one
    say "about 1" too.
  - **A season that holds MMWR week 53 is taken for an ordinary one**
    (pass 7 of the review of #93 at d415a9fa, finding 1; declined in pass 8). The figure takes what the
    file's earlier seasons gave the fewest horizon, over those seasons,
    as what each more season gives, and a season with a week 53 can give
    more than an ordinary one, or give a horizon what an ordinary one
    never does. One series from 2025-08-02 ending at MMWR week 51, 52, 1
    or 2 (2026-12-26 to 2027-01-16) counts 6 at each horizon, from its
    one earlier season, 2025-26, which holds week 53 of 2025, and says
    "give about 4 more earlier seasons of data"; four more seasons
    (2021-22 to 2024-25) bring it to 26, and five to 32. Ending at week
    50 it says the right 5. Groups A and B with 0 at weeks 1 to 4,
    ending 2026-12-26 (week 51), count (8, 6, 4, 2) and say "about 14";
    fourteen more seasons give (96, 66, 36, 6): horizon 4 gets only the
    2 group-weeks of each season with a week 53 (week 49 reading week
    53), and an ordinary season gives it nothing. Left as is: taking the
    rate from seasons with no week 53 changes neither file (neither has
    such an earlier season); the first needs an ordinary season's five
    weeks as its rate, where a file holding earlier seasons takes its
    rate from them, and that rate gives the second "about 3", never
    reached either; the second's right answer is no figure while every
    horizon has some donor weeks, which the check has no words for.
  - **One summer that straddles 1 August counts as two seasons** (pass 7
    of the review of #93 at d415a9fa, finding 2). `_seasons_heard` counts
    the seasons that show a horizon at 0 gets nothing by season label,
    and where the donor window holds weeks on both sides of 1 August
    (week 30 of a summer in one season, weeks 31 to 34 in the next), one
    summer of zeros is two seasons. One series from 2022-10-01, 0 at MMWR
    weeks 21 to 39 of 2023 only, ending 2024-08-03 or 2024-08-10 (week 31
    or 32), counts (2, 1, 0, 0) or (1, 1, 0, 0) and says "At 2 horizons
    no earlier season in the file has a week like it, so more seasons
    like these would not help there."; ending at week 29, 30, 33 or 34 it
    says "only one season says so, and more seasons may". Pass 8 counted
    passes of the window instead of season labels (340e7d76) and took it
    back (fbefd383): that count put one season's August weeks and the
    next July's in two passes, so a one-year file ending near week 29 to
    33 said "would not help" where it had said "more seasons may". Left
    as is; a fix counts each summer once, whatever its label and pass.

- 2026-11-10 (night): four more things are known and left as they are
  (pass 7's independent checks of the review of #93). Two are in the
  "more earlier seasons" hint of Your data's check
  (app/core/datasets/checks.py, worded by app/ui/datasets_ui.py), two in
  the old run a Replace import sets aside (app/core/replay_bundle.py).
  - **A first season that holds part of the donor window counts as a
    whole one.** `groundhog_donors` divides the donor weeks by the
    earlier seasons in which some group with a case holds a week of the
    window (the newest week's MMWR week, give or take
    `DEFAULT_BANDWIDTH`, 2), and `more_seasons` takes each of them to
    give an equal share. A file that starts inside its first earlier
    season's window counts that season as one, though it holds a week or
    two of the window, so the figure can be too large. One series with
    cases throughout, from 2023-04-01 (MMWR week 13) to 2025-03-15 (week
    11), counts 6 donor weeks at each horizon and says "give about 8
    more earlier seasons of data"; the same series started five years
    earlier counts 30. Left as is: the figure errs large, more seasons
    still reach it, and "about" covers it.
  - **Zeros that fall by chance can say "would not help".** At a horizon
    with no donor week, `_seasons_heard` takes each earlier season with a
    case that holds a pair there (a week of the window and the week that
    horizon later) to show that seasons like it give the horizon
    nothing; when each group shows it through two such seasons or more,
    the hint says "more seasons like these would not help". The rule
    cannot tell zeros that come every season (a summer off) from zeros
    that fall by chance in low counts. One series of low counts from
    2023-04-15 to 2025-04-05, 0 in its winter weeks and, at random, in
    about half of the others, counts (0, 1, 1, 1) and says "At 1 horizon
    no earlier season in the file has a week like it, so more seasons
    like these would not help there"; the same series started eight
    years earlier counts 15 at that horizon. Left as is.
  - **A Replace's old run can stay beside the new one for good.** As
    app-final has it from 8a7a4dd7 (this branch takes it at its next
    merge; until then the sweep here deletes a set-aside run once any
    whole import is at the run's name): a Replace renames the old run to
    `<run>.replaced-<pid>-<hex>`, renames the new one in, and then lets
    the old one go. A later import's sweep deletes a set-aside run only
    when the run's name holds a whole import of the same bundle (both
    imported.json files name one `bundle_sha256`; a value missing or
    unreadable on either side is never a match), and with nothing at the
    name puts the newest whole one back under it. A Replace with another
    bundle file of the same season and stamp, stopped after its new run
    went in and before it let the old one go, so leaves the old run
    aside for good while that import stands at the name. Nothing is
    lost: Storage lists no row for it, Storage's reclaim passes over it
    (`is_temp_name`), and every import of that season and stamp, refused
    or not, says where it is ("An earlier Replace set a run of <season>
    aside in <folder>, and the console keeps it there: it can be deleted
    by hand once the run imported as <stamp> is the one wanted."). It is
    deleted by hand.
  - **Builds a003431d to 1ce301ed deleted a set-aside run with its
    imported.json in place.** Their `_drop_aside` (`retro.delete_tree`)
    and their sweep (`_remove_quietly`, `shutil.rmtree`) removed a
    `.replaced-` tree in whatever order the walk took, so one stopped
    part way could leave part of a run under that name with its
    imported.json still there. The sweep from 0433736d on takes such a
    tree for a whole run: with nothing at the run's name, it renames it
    back to the name, and a plain import is refused as already imported
    and says the run "is back under its own name now", though part of
    its weeks are gone. From 0433736d on a set-aside run's imported.json
    is removed first (and app-final's 8a7a4dd7 renames a run it lets go
    to `<run>.dropping-<pid>-<hex>` before deleting it).
    Not fixed: those builds were never released (no tag, and neither
    `dev` nor `main` has them), so no install made such a tree.

- 2026-11-10 (evening): two launcher wordings are known and left as they
  are (review of #93 at ac51731d, and the independent check of pass 6).
  Each is a sentence a user cannot act on as written, met only when a
  step of setup has gone wrong, and nothing is lost by it.
  - **After a reinstall into `~/Documents/GitHub`.** reinstall.sh puts
    the new copy in `~/Documents/GitHub/flubnf` when an older setup is
    there and none is in `~/GitHub` (reinstall.sh, `DEST`). It runs
    setup.sh with `FLUBNF_SETUP_FROM=reinstall`, so setup.sh's run-again
    line names that folder: `run cd "<home>/Documents/GitHub/flubnf" &&
    ./setup.sh again`. After a problem setup.sh carries on past (the hub
    data fetch, BioNetGen), it exits 0, the reinstall goes on, and on a
    Mac it opens FluBNF.command, which moves the copy to
    `~/GitHub/flubnf` (scripts/macos/move_home.sh). The folder the line
    names is then gone, and `cd` says so; the same line with
    `~/GitHub/flubnf` does what it said. When setup.sh stops instead
    (exit 1), the reinstall stops and opens nothing, so the copy stays
    where the line says.
  - **FluBNF.command's first run.** With no console in `.venv`,
    FluBNF.command runs `./setup.sh` in its own folder without
    `FLUBNF_SETUP_FROM`, so setup.sh's lines say "run ./setup.sh again"
    and "Run ./setup.sh again". They are printed in the Terminal window
    FluBNF.command opened, which has no shell to type them into: when
    setup.sh stops, FluBNF.command says "Setup hit a problem (see
    above). Press enter to close." and exits, and when setup.sh carries
    on, the console starts in that window. A new Terminal window starts
    in the home folder, where `./setup.sh` is not found. Double-clicking
    FluBNF.command again runs setup.sh again while the console is still
    missing; FluBNF.command's own stop for a missing launcher says to do
    that.

- 2026-11-10 (day): `dev` to `main` is merged. The night's open items
  are now one action plan, with Ely's calls D1 to D21 (Ely took the
  reviewer's answer on each; decisions under Decided).
  - **#101 and #102 merged** (Ely). #102 landed on `main` directly
    (63944a5, with parents e982d09 and fb17a455), so `dev` was
    fast-forwarded to it.
  - #102's ui-kit.css margin is live before the first public round. It
    rebuilds a stored weekly report when the report is next opened, so
    the laptop's 66 stored reports were copied first, to
    `~/GitHub/flubnf-report-archive-2026-11-10` (outside the
    repository; sha256 checked).
  - **Ely's laptop:** the 09:37 open pulled 63944a5 with the old
    launcher, so the public engine was not installed and the console
    said it had no engine.
    - `./setup_engine.sh` then installed it at Ely's go: PyBNF 1.8.1
      from the wheel release, bngsim 0.15.1, in
      `~/.venvs/flubnf-public`.
    - `flubnf doctor`: 15 ok, 0 warn, 0 fail.
    - The private engine stays installed as the fallback.
  - **Who has what:**
    - Fix session A: the decided fixes (OU-03, RE-17, UI-14, D17), and
      `fix/report-look` (UI-03, UI-04), which waits for the 11-11
      submission.
    - App: `app-final` (Models' ensemble record, 0.642 in the docs,
      CITATION.cff, the dataset fan's start, re-check fixes, the
      launcher and race fixes), and #93 takes `dev` with its re-check
      fixes and the contained code cache.
    - Engine: the 2026-11-07 round on the public engine, set against the
      submitted private files before 11-11, and SB-10.
    - Submission: the method card's engine clause, plus the narrowing
      and the cap, as clauses for Ely.
    - The reviewer reads each branch before it merges.

- 2026-11-10 (overnight, at Ely's go of 2026-11-09): the engine switch,
  an independent review of it and of the bug-hunt fixes, and a usability
  and compute pass.
  - **The PyBNF wheel release** `pybnf-8410f794e3fa4817572fd07fceb043ddec39d77b`
    is published (Ely's OK). It rebuilds byte for byte with setuptools
    80.9.0 and `SOURCE_DATE_EPOCH=1792031099`; the sha256 matches the
    lock's.
  - **The engine switch is on `dev`** (#61, merge def45db).
    - The public engine is the default. The private engine is an
      explicit fallback (`FLUBNF_ENGINE=private`), never automatic (Ely).
    - `./setup_engine.sh --private` and `setup.ps1 -Engine private`
      record the choice first and switch offline when the private engine
      already loads.
    - An independent review found 9 S2 and 6 S3, no S1; all fixed and
      re-checked. CI is green on every leg, Windows included.
    - Stage 2 has not run. `[CUTOVER-ROUND]` marks the round dates in
      MODEL-PROVENANCE.md and FLUSIGHT-2026-27.md.
    - Recommended: `dev` to `main` after the 2026-11-11 hub pull request
      is open (a Thursday cutover, as the engine notes say).
  - **The Engine and Model lanes moved to Ely's Windows PC** (TEAM.md,
    78e2843). Their warm starts are outside the repository.
  - **The bug-hunt fix run is done** (cloud A and B; FINAL.md on
    `fix-coord-b`). An independent review of V01 and G11 to G35 found:
    - no S1;
    - its S2s fixed in #84, #89 and #92 (including every dataset
      Forecast page's dead chart script, `const RASIDE = ;`, from G19);
    - its S3s: #98 fixes 30, the second pass takes the rest, and four
      are for Ely.
  - **Usability and compute: #93, a draft for Ely**, not merged.
    - 14 packages were planned from seven reviewers' 79 findings, each
      checked by an adversarial verifier. 12 are built; P13 was dropped,
      and P7 (vocabulary) is deferred for usage.
    - Every forecast, score and stored file is byte-identical. The
      reviewer's attacks hold: 24,080 random Groundhog calls, 299,552 hub
      quantile values, 55 rendered forms.
    - Speed: a Groundhog hub week takes 0.25 s (was 3 to 6 s), an
      own-data replay of 200 groups takes 72 s (was 628 s), and a rescore
      after Update data takes 0.45 s (was 45 s).
    - The review's 4 S2 and about 30 S3 are fixed.
- 2026-11-10: the fix run of the 2026-10-25 bug hunt is done. All 35
  groups are merged into `dev`, #50 to #97 (#64 among them, the re-check
  of G01 to G10), each reproduced first, reviewed by both A and B, and
  merged with CI green; each group's Status cell in
  [bug-hunt-2026-10-25.md](bug-hunt-2026-10-25.md) names its PR. Of the
  208 bugs, 197 are fixed in full (24 S2, 77 S3, 96 S4); 9 leave a part
  for Ely (under Open, 2026-11-10); 2 had a part that did not reproduce:
  ME-11's bank half (with the bank at none the console runs the bare
  analogue, as its help says) and WI-08's shipped snapshot badged "not
  archived" (the badge stays hidden). No forecast numbers, knob defaults
  or submission files changed; the groups that touched the run path passed
  the output check (an all-53 Groundhog run on 2026-10-17 gives the same
  files). Left for Ely to delete, since a pushed branch delete was
  refused: the merged branches `fix/G21-state-dir-protect` to
  `fix/G35-cross-page` and `fix/G35-run-notes`, and the coordination
  branches `fix-coord-a` and `fix-coord-b` if they are still there.
- 2026-11-04 (later): Ely merged #78 (`dev` to `main`, merge e982d09):
  the Update data fix and the experiment and runner fixes (9eec15f) are
  on `main`, whose tree equals `dev`'s d3101e1, CI green on it. Ely's hub
  clone got this week's data by the fix's steps run by hand; the console
  runs the fix once FluBNF is reopened.
- 2026-11-04 (round day): Update data failed on Ely's laptop, twice at
  its 300 s limit, then at once on the `.git/index.lock` the first kill
  left (Ely deleted it by hand). The hub clone is a partial clone: the
  fast-forward fetched this week's `target-data/time-series.csv` (93 MB)
  from GitHub at some tens of kB/s (measured: 616 KB in 2 s, 17.6 MB in
  80 s, 4.5 MB of the 93 in 150 s; GitHub's raw cache served the
  branch's copy in 7 s, but not after the next hub commit, cold for over
  a minute), and the merge's closing diffstat then fetched every changed
  file of the whole hub one by one. Fixed on `dev`
  ([c75eec8](https://github.com/elyfmiller/flubnf/commit/c75eec8)): a
  sparse hub clone leaves out `time-series.csv`, which FluBNF does not
  read (a cone clone becomes the same files in non-cone patterns plus
  that exclusion, on the first Update data; `oracle-output.csv`, which
  `scripts/dashboard_score.py` reads, stays); the merge runs with
  `--no-stat`; each git command in the hub runs in its own process
  group, so a timeout ends git's fetch processes too and, when it had to
  be killed, removes the locks it left; the page says a timeout and a
  held lock in words. Tested: on a fresh copy of the real hub clone,
  Update data reached the hub's newest commit in 52 s and 66 s, then 1
  s, no lock, no process left; new tests on real git (the cone
  conversion, a timed-out command's grandchild and locks); a read-only
  review, its findings fixed (a lock removed only after a kill and only
  if it was not there before, one update at a time, git older than 2.35
  left alone, the cone's own patterns kept, the console's exit ends a
  command under way); the full suite with only the 22 failures this Mac
  already had. Not changed: a new install's first hub clone (`setup.sh`,
  `setup.ps1`) still checks the file out, slowly. Ely asked for a pull
  request: `dev` to `main` follows.
- 2026-11-01 (public engine): at Ely's go, `dev` merged into
  `engine-public` twice (84297b9, 52e10a6, merges only) and the student
  workspace checked on the public route by four read-only traces; their
  23 findings, with Ely's "Yes, build them" to the defaults, became
  three sets of fixes. The engine lane's, on `engine-public` (8b67523,
  40a76b7, 62fac2c): a week begun on the other engine stops the season
  with its reason; an interrupted launch stops the shards it started;
  lwf refuses a model that reads `time()` (a week out of phase there)
  and gives `model_refusal` for Check; the venv probes take their own
  session and never cache a signal. Batch A on `dev`, both engines
  ([9eec15f](https://github.com/elyfmiller/flubnf/commit/9eec15f)): an
  engine older than the console holds the runner's queue and refuses a
  start in its own words; a complete experiment reads complete after an
  engine change; `flubnf runner` stops on SIGHUP (its Terminal closing)
  unless under nohup, and a line it cannot print no longer aborts the
  stop; the bundle manifest's engine build; three order-dependent tests.
  Batch B on `engine-public`
  ([352f93f](https://github.com/elyfmiller/flubnf/commit/352f93f)): the
  runner and terminal start see the public engine; an install's recorded
  FLUBNF_ENGINE (`.flubnf.env`, or `.flubnf.env.cmd`) refuses a runner
  or terminal start from a shell on the other engine, and the runner
  names its engine; time limits scale by PUBLIC_COST_RATIO; the kill
  reaches the shard runners' groups; preflight refuses a week begun on
  the other engine and a two-strain model on public; Check and the
  doctor follow the public engine; a cross-engine comparison is said; CI
  checks the private engine's Windows pins again and fits one real cell
  on the public engine on macOS; the contributor check flags
  `scripts/make_test_lock.py`. Each set's full suite showed only this
  Mac's 22 failures. Ely's to settle: Check files the public engine's
  model refusals under KEY_UNKNOWN (no existing code fits; a new one is
  permanent). Follow-ups: a public runner queues a two-strain experiment
  and refuses it only at its turn; a student console prices its estimate
  with its own engine, not the runner's; a runner whose install changes
  engine mid-run stops at its next re-exec, saying why; most of this
  Mac's 22 failures are the installed engine leaking into the tests (a
  conftest fix). Still waiting on the wheel's release (Ely runs it on
  the lab Mac): a stranger's install, one forecast through the console,
  Windows, the shadow Wednesday (11-18) and the cutover. Step 7 (RSV and
  COVID-19) waits for Ely's go.
- 2026-11-01 (latest): Ely merged
  [#77](https://github.com/elyfmiller/flubnf/pull/77), `dev` to `main`
  (merge commit 9d4520d): the student workspace, steps 1 to 6 with the
  Windows bundle fix, the bug-hunt fixes V01 and G11 to G20, the
  dashboard scorer and the lanes' notes. `main`'s tree equals `dev`'s
  8b89b3f, and GitHub lists the contributor check's workflow as active.
  Still Ely's, in order: before 2 December, the repository Actions
  policy that allows pull_request_target for
  `.github/workflows/contributor-check.yml` only (none exists yet); one
  test pull request from a fork someone else owns; then, if wanted, the
  check required on `dev`. And step 5 on the Mac Studio: export each
  season's replay again and import it, then start `flubnf runner` once.
  Step 7 (RSV and COVID-19) waits for Ely's go.
- 2026-11-01 (later): CI's test-windows jobs had failed one test since
  step 5 (cbe89c6), on Python 3.11 and 3.12, Linux green:
  `test_an_imported_replay_is_the_reference_with_the_step_on_or_off`. A
  week of a replay bundle imported without `oracle.json` kept its
  quantiles older than its samples only by the order of extraction, and
  Windows can stamp two quick writes alike, so there an old bundle's
  sidecar read as current and could be an experiment's shipped side.
  Fixed on `dev`
  ([66f4c2a](https://github.com/elyfmiller/flubnf/commit/66f4c2a)):
  `import_bundle` sets such a week's quantiles 2 s before its samples
  outright; macOS and Linux read as before. Tested: a new test running
  the import on one clock tick (it fails without the fix, and if the
  reader's strictly older became older or equal); three read-only
  reviews and a verifier, which found nothing in the fix; the full suite
  with only the 22 failures this Mac already had. Not fixed: an old
  bundle a Windows console imported before this still reads as current
  until it is imported again with replace. Step 6's own tests passed on
  Windows and Linux CI (c4a4f99). A `dev` to `main` pull request needs
  the Windows jobs green on this commit first.
- 2026-11-01: student workspace step 6, commands, a guide and the fork
  check, on `dev`
  ([c4a4f99](https://github.com/elyfmiller/flubnf/commit/c4a4f99)).
  `flubnf model new|check|register|list`, `flubnf experiment
  start|show|list|stop|delete` and `flubnf storage`
  (`flubnf/cli_sandbox.py`) do what their pages do, with the pages'
  options only and `--json` on each (the route's JSON on stdout, words
  on stderr; exit 0 done, 1 refused, 2 usage, 3 this computer or
  interrupted). On a laptop `experiment start` replays in the terminal:
  refused while the clone's console is open or another replay runs; its
  fits registered apart (`pf_runners.terminal.json`); stopped before its
  next week if the console opens; Ctrl-C once is Stop, twice stops it
  now, with BNG2.pl's runs and the sleep guard kept out of the
  terminal's Ctrl-C. In a student's folder on the Mac Studio it queues.
  Five pieces moved from `routes/sandbox.py` into core; preflight now
  refuses a record under way in another process, the one change a
  console shows (before, two writers fitted one folder).
  `docs/CONTRIBUTING.md` is the guide (the commands, a clone on the Mac
  Studio, fork and branch, `proposals/<name>/`, the pull request, what
  the check refuses), beside a PR template; TEAM.md gains the check, the
  proposal rerun in `~/Students/review` and the merge rule (the check's
  latest run green at the reviewed sha). The contributor check
  (`.github/workflows/contributor-check.yml`,
  `.github/contributor_check.py`) runs on pull_request_target from the
  default branch's copy, reads a fork's pull request through the API
  with a read-only token and runs none of it. It refuses a base other
  than `dev`, over 250 commits or 3,000 files, a credit line in a
  commit, the title or the description, the owner's account or address
  on a commit not on `main`, and a proposal folder that is not six plain
  files of at most 256 KB; it flags the launchers, the installers,
  `.github/`, the engine updater and another account; the repository's
  own pull requests skip. Defaults taken, for Ely to change:
  pull_request_target; advisory on `dev`; the title and description held
  to the credit rule; another account flagged, not refused; no push from
  the Mac Studio; one guide file (11.7 KB against the 8.5 KB estimated);
  no content checks in CI; `.gitignore` left. Not built, each a new
  refusal for Ely to decide: a path that differs only in letter case (or
  a long s) from another path in the tree; a Windows device name (con,
  aux, nul, com1, lpt1 and so on) as a proposal's name. Tested: the full
  suite with only the 22 failures this Mac already had; every console
  page and its JSON byte-identical to 8185567 but the new refusal; each
  command against its route's JSON; a real smoke of 2024-25 started from
  the terminal in a throwaway copy, relWIS 1.272 as step 4's page run;
  the check on about 400 crafted events, and read-only on #72, #61 and
  #63 made to look like forks. For Ely, in order: merge to `main`, where
  the check starts to exist; before 2 December, add a repository Actions
  policy that allows pull_request_target for
  `.github/workflows/contributor-check.yml` only (Settings > Actions >
  Policies), since GitHub then blocks it without one in a public
  repository; open one test pull request from a fork someone else owns,
  to see whether its run waits for approval, where it shows, and that
  the API serves the fork's commits and tree; then, if wanted, make the
  check required on `dev`. Step 7 (RSV and COVID-19) waits for Ely's go.
- 2026-10-31: student workspace step 5, the runner on the students' Mac
  Studio, on `dev`
  ([cbe89c6](https://github.com/elyfmiller/flubnf/commit/cbe89c6)).
  `flubnf runner`, started by hand in a Terminal of the lab account from
  the main install, works the queue of the students' experiments
  (`~/Students/<name>/sandbox/experiments/<id>/` holding `QUEUED`) first
  in, first out, one at a time, each in a child process that reads and
  writes only that student's folder; it holds the queue while the
  install is not a clean `main`, the engine is missing or a
  Retrospective replay runs. Folders are checked before every job, week
  and Storage delete; estimates of time and disk; 20 GB kept free;
  limits by size on time, memory and folder size, the job's processes
  killed at the first; a stopped or restarted runner queues its job
  again first; stored weeks kept lean (forecasting samples dropped once
  the sidecar is checked against them, `samples.dropped.json` marking
  it). In a student's console there Start and Resume queue and the page
  shows the place; the main console's Storage lists every student's
  experiments outside the total, with Delete. Replay bundles now carry
  each week's `oracle.json`, and an import keeps those weeks' quantiles
  current, so an imported replay is the shipped side with the Oracle
  step on or off (before, an imported sidecar always read as stale, so
  Oracle-on experiments found no imported reference). Engine-lane files
  changed, as Ely approved: `retro_store.py` (a lean week read from its
  sidecar; a tree with no marker reads exactly as before) and one line
  of `retro.py`; `pf.py`, `sandbox.py` and `reclaim.py` unchanged. Ely's
  answers: a separate runner, a Terminal start with nothing installed,
  `~/Students`, bundles carrying `oracle.json`. Defaults taken, for Ely
  to change: the install check holds the queue off a clean `main`; first
  in, first out with no cap per student; an interrupted week refitted
  from its start; no Engine-lane hardening of the week runner; lean
  weeks on the runner only; no Stop for Ely beyond Storage's Delete; the
  main console's own experiment Start refuses while the runner replays
  (its weekly run and replays do not); no cap on restart requeues.
  Accepted limit: a folder swapped for a link while a week fits is
  caught at the next week, and the runner's own drop and writes check
  first, but the engine's record write and the segment's scoring still
  go through the swapped path; on one shared account a student can write
  another's folder anyway. Tested: the full suite with only the 22
  failures this Mac already had; Ely's six retro roots read the same
  through the old and new readers and were not written; on spare
  consoles with a temporary `~/Students`, a real runner worked three
  real smokes of 2024-25 from two students against a bundle exported and
  imported with the new code: Oracle step on 1.272 against the shipped
  1.219 and off 1.710 against 1.656 (step 4's figures), a stop mid-week
  queued again first, a 25 s test limit killed and Resume refitted,
  every week lean (688 KB and 56 KB folders), Storage's Delete and two
  crafted deletes refused, and phone width. For Ely before students use
  it: merge to `main`; on the Mac Studio, export each season's replay
  again and import it; start `flubnf runner` once (its folder is what
  makes a student's console queue). The Mac Studio's RAM is still
  unknown (memory limits cap at half of it).
- 2026-10-30 (later): student workspace step 4, experiments and the
  compare page, on `dev`
  ([a1ea679](https://github.com/elyfmiller/flubnf/commit/a1ea679)). The
  Sandbox gallery gains one Experiments card: the four choices (a
  shipped model or a registered `name@n`; season; smoke, pilot or full;
  the Oracle step, on by default for `sihrs` only), Start, and the list
  of experiments with each one's relWIS beside the shipped replay's. No
  new tab. An experiment runs on this computer under the Sandbox's
  claim, so the weekly run, shipped and dataset replays and Sandbox fits
  refuse while it runs and it refuses while they do; Stop is
  `/sandbox/stop` with `experiment=`, and Resume is Start with the same
  choices. `experiments.score` writes `summary.json` as step 1 laid it
  out (both sides rescored against one truth, the shipped replay read
  through read-only readers only, sums over the cells both scored, US
  like for like), at every segment end and again on a view when the
  truth, the stored weeks or the shipped replay moved. The compare page
  (`/sandbox/experiments/<id>`) reads `summary.json` only: relWIS, log
  relWIS and coverage for the model, the shipped replay and the model
  against it, by location, week and horizon, failed fits, and what ran;
  Start, the page's JSON, Stop and Delete answer JSON when asked. No new
  problem code, CSS rule or Jinja global, and no Engine-lane file
  changed. Tested: the full suite with only the 22 failures this Mac
  already had; the workbench, the Retrospective and the weekly run's
  refusals byte for byte as before; Ely's retro tree unchanged by every
  read. In the browser on a spare console, two real smoke runs of
  2024-25 (about 50 s each): the unedited template, Oracle step off,
  relWIS 1.710 against the shipped Liu-West filter alone's 1.656 on the
  same 16 cells (1 replicate against 3), and `sihrs`, Oracle step on,
  1.272 against 1.219; Stop, Delete, the JSON answers and phone width.
  Defaults taken, for Ely to change: a full experiment is offered on
  this computer before step 5 (it holds the engine for hours, so a
  Monday run must stop it first); the model list offers `sihrs-2strain`
  and `sihrs-natg` too; a summary is rescored on view when stale (about
  weekly in season); with the Oracle step on, US is compared only with a
  shipped US of the same kind, which no stored season has yet, so it
  reads n/a.
- 2026-10-30: student workspace step 3, the Sandbox side, on `dev`
  ([ed75622](https://github.com/elyfmiller/flubnf/commit/ed75622)). New
  model gains one start, "Oracle SIHRS template, for replays", in the
  Oracle SIHRS group and only with a hub; it uses the Location, Forecast
  date and Season start fields that exist. It writes the production
  template with its placeholders kept (`{{POP}}`, `{{I0FRAC}}` ...)
  under a three-line note, the shipped priors, and the Oracle start's
  data. The Sandbox fills the placeholders in memory, never in the files
  (`sandbox_data.filled_bngl`): N is the population of the location
  data.exp was loaded for and i0 is pinned from its counts, as a replay
  pins it; Check, Save and run and Simulate data use it, the diagrams
  sample values, and Set N is not offered where N is a placeholder. For
  such a model Check says Ready for replays or Not ready, each finding
  with its code, and which registered version the files already are;
  Register, a button in that line only, saves the editor text and
  freezes the next version (`beta2@1`), or names the one that holds
  them. One new code, PLACEHOLDERS_UNFILLED. Models without placeholders
  are unchanged: their Check JSON, runs, diagrams and pages compared
  byte for byte with `dev` before. A version file that is not a regular
  file now reads as MODEL_CHANGED (left over from step 2). Added: one
  start option, one route, and the Register button inside Check's Ready
  line; taken away: Set N on the template. Tested: the full suite with
  only the 22 failures this Mac already had, and in the browser on a
  spare console (create, Check, Register @1, Not ready on a `pf_jitter`
  line, an edit, Register @2; phone width). Defaults taken, for Ely to
  change: the template from the hub only (the core takes a dataset group
  too); registered versions listed nowhere until step 4's experiment
  form; Register saves unsaved editor text first, as Save and run does;
  no location means a run or Simulate is refused in words.
- 2026-10-29 (later still): student workspace step 2, the engine side,
  on `dev`
  ([0abd3e8](https://github.com/elyfmiller/flubnf/commit/0abd3e8),
  [2f55419](https://github.com/elyfmiller/flubnf/commit/2f55419)). No
  page, button or setting changes. `pf.prepare` reads
  `spec.extra["model"]`: a shipped name (`sihrs`, `sihrs-2strain`,
  `sihrs-natg`) gives today's cells for its variant; a library version's
  verified text becomes the cell's template, and its cumulative output
  and priors are parsed and written again (`library.replay_conf`), never
  copied. `fit_i0`, `prior_ranges`, `iota` and `neff_cap` are refused
  beside a library model. `retro.run_season(weeks=)` replays an
  experiment's frozen weeks and never resumes a folder holding another
  experiment; that refusal comes before any flag is cleared.
  `experiments.replay` runs a plan with the shipped Groundhog beside the
  model and the Oracle step on or off, and checks the model's
  fingerprint before each week. Two new codes: SUFFIX_IN_MODEL, and
  LINE_BREAK_NOT_ALLOWED (PyBNF splits lines on a form feed and the
  like, BNG2.pl does not, so a comment could hide a statement from the
  structure rules). The shipped cells are pinned byte for byte by
  `test_prepare_golden.py`, committed before `pf.py` changed. On the
  real hub (2024-12-28, California and Vermont), the shipped, 2strain
  and natg cells are the same before and after, by `variant` or by name,
  and a library copy of sihrs differs by one comment line in `m.bngl`.
  Experiments now keep the Groundhog (about 1% of a filter week), which
  reverses step 1's default. Tested: the full suite with only the 22
  failures this Mac already had. Left for later: a library model with
  `reporting` (step 7), and refusing a version file that is not a
  regular file (done in step 3).
- 2026-10-29 (later): student workspace step 1, the file formats, on
  `dev` ([e2dba2e](https://github.com/elyfmiller/flubnf/commit/e2dba2e)).
  No page, button or setting changes. `app/core/library.py`: the Ready
  for replays rules, the replay normal form and fingerprint, Register
  into `sandbox/library/<name>/<n>/`, `name@version`.
  `app/core/experiments.py`: `experiment.json` (model, season, size,
  oracle), the size presets, the shipped replay compared with,
  `summary.json` as sums. `app/core/problem_codes.py`: 52 codes, pinned
  by `app/tests/golden/problem_codes.json`; Check returns a code beside
  each problem and warning (`SandboxError` gained `code=`). The structure
  rules read model.bngl as BNG2.pl does, so a statement outside a block,
  which BNG2.pl runs as Perl, is refused. Defaults taken: smoke and
  pilot run 1 replicate against the shipped 3; with the Oracle step off
  a shipped side exists for 2024-25 only (`quantiles.null`); experiments
  skip the Groundhog (step 2 keeps it). Tested: the new and Sandbox
  tests (379), and the full suite with only the 22 failures this Mac
  already had. Step 2 (engine side) waits for Ely's go.
- 2026-10-29: the student workspace, designed with Ely (decisions under
  Decided). It is built one step at a time, in the order of the steps
  below, starting with the file formats, and under the rule in UI-KIT.md
  "Before adding a control".
  Students try beta variants and other configurations of SIHRS, later
  RSV and COVID-19 models, from the Sandbox through to replays, for
  people and scripts alike:
  - Models: a "SIHRS template" Sandbox start keeps the per-state
    placeholders (`{{POP}}`, `{{S0FRAC}}`, `{{I0FRAC}}` ...); Check gains
    "Ready for replays"; Register freezes a version with a fingerprint of
    its files, and any edit is a new version.
  - Experiments: one folder each, never the shipped season tree; three
    sizes (smoke: 2 locations, 2 weeks; pilot: about 10 locations every
    other week, 1 replicate; full: the shipped settings, 7.0 h for
    2024-25 on Ely's Mac); a compare page against the shipped replay on
    the same cells (log WIS, relative WIS, 50/80/95 coverage); one
    `summary.json` for the page and for scripts. A shipped replay's
    `oracle.json` already keeps the filter's own quantiles
    (`quantiles.null`), so a variant without the Oracle step compares
    without another replay; scoring them is new.
  - On the runner: one queue, a time and disk estimate before a job is
    accepted, lean storage for experiments (forecasting samples dropped
    once a week is scored: about 1.5 GB to under 100 MB a season), the
    Storage tab by experiment.
  - Every page action also a `flubnf` command with `--json` output and
    fixed exit codes; Check's problems get stable codes; one guide for
    anyone working from a terminal. Students' work lives in untracked
    folders only: the launchers set aside edits to tracked files.
  - Pathogen a field on models, datasets and experiments; RSV and
    COVID-19 come in first as snapshot datasets and run the plain filter.
  - From the protection audit (2026-10-29), also to build:
    - A check on pull requests from forks. It refuses co-author or
      generated-by lines, and commits authored or committed under Ely's
      emails. It flags changes to the launchers, the installers,
      `.github/` and the engine updater. `proposals/<name>/` holds only a
      fixed list of file names, with no links, executables or oversized
      files; a name list, so the check names no tool.
    - The runner cleans every model before it runs. A model's actions
      block is code (BNG2.pl runs each action through Perl `eval`), so it
      gets FluBNF's own. `priors.conf` takes keys from a fixed list only
      (`postprocess` would run Python). The `suffix` may not name a path.
      Each job has time, memory and disk limits.
- 2026-10-28 (later, Ely's answer to the Open question below): a
  Submitted / Before cap switch per location
  ([0e16723](https://github.com/elyfmiller/flubnf/commit/0e16723)), to
  review how much the output stage narrows the width. Where the cap moved
  a location's file (43 of 53 on Monday's 15x-shrink run), its panel and
  its detail open on what went to the hub, read from the run's own CSVs
  beside the report (`submission/`, in the workroot and the archive
  alike, so no change to `ui/pipeline.py`); Before cap shows the model's
  own, after the Oracle step and the narrowing (Ely chose that over the
  filter's own). The panel, the US panel and the detail's fan and numbers
  move together. The h3 97.5% figure reads the model's own, then the
  file's (55x -> 15x). Tested: the report tests (140), the full suite
  (the same 21 machine-specific failures), Monday's report in the
  browser, desktop and phone.
- 2026-10-28: Ely's weekly-report notes, on `main` through
  [#62](https://github.com/elyfmiller/flubnf/pull/62)
  ([1ff557a](https://github.com/elyfmiller/flubnf/commit/1ff557a); Ely
  merged it while its checks were still running). The header picks the
  theme: System or the console's eight. Served by the console it shares
  the console's choice; a saved copy keeps its own (`rpTheme`). Hide map
  folds the categorical map and its keys on screen, and paper always
  prints it. The live panels open with the median and the whole 95% band
  in frame (the printed drawing keeps CLIP_X). Beside each name: each
  model's horizon-3 97.5% quantile over the mean of the last three
  reported weeks (`flubnf.tailcap.recent_level`), red above 15x.
  Found: the report's bands and that figure are the model's own, before
  the output stage's upper-tail cap. `ui/pipeline.py` hands the report
  `pf_q`/`an_q` from before the cap, the detail fans too: on Monday's
  15x-shrink run West Virginia's Oracle SIHRS h3 97.5% is 425 in the
  report and 115 in the file, and US Groundhog 78,635 against 61,180.
  Medians agree. Tested: the report tests (137), the full suite (the same
  21 machine-specific failures as clean dev), Monday's report in the
  browser in two themes at desktop and phone width.
- 2026-10-26 (late, Ely's go): the public engine's real install in CI, on
  `engine-public` ([55bce80](https://github.com/elyfmiller/flubnf/commit/55bce80)),
  so Windows no longer waits for the engine lane's lock. The
  `public-engine-wheel` job builds the PyBNF wheel from lanl/PyBNF
  8410f794 on macOS and writes a hashed lock for it
  (`scripts/make_test_lock.py`, never the engine lane's lock).
  `public-engine-install` then runs FluBNF.bat's public block in cmd.exe on
  Windows, and `setup_engine.sh --public` on macOS, against that lock,
  served over https on localhost, into a venv under `Jane O'Brien (Lab)`.
  It runs a fresh install, an open with nothing to do, a new lock (the
  wheel alone goes back), a tampered hash (refused) and PyBNF's lesson 50
  in the venv (`tests/test_public_engine_real.py`). Here on the Mac all
  five pass (108 s cold, 34 s with pip's cache). The Windows leg's first
  run is CI's on [#61](https://github.com/elyfmiller/flubnf/pull/61).
  Found: PyBNF asks for BNG2.pl (`BNGPATH` or `bng_command`) even with
  `bngl_backend = bngsim`, so the public route still needs BioNetGen and
  Perl.
- 2026-10-26 (evening): Wednesday's overrides on `main` (d7d13e5), end
  to end through the Forecast form, in my own console (port 8790, a temp
  state folder, private engine 2fdadee0): both models, all 53
  locations, real-time on the hub clone's newest week (as-of 2026-10-17;
  Wednesday's round needs 2026-10-24's data, due Wed Oct 28), with
  `pf.seed_denominator season_total_early`, `oracle.w 0.25`,
  `oracle.narrow 0.7`, `output.tail_cap 15`, `output.tail_mode shrink`.
  - Finished `ok` in 314 s (preparation about 15 s, then 53 locations x 3
    Independent Runs, 159 of 159 ok, no preparation failures). Two files
    under the `-modified` names (the hub-name box was left unticked),
    4,876 rows each, 53 locations, horizons 0 to 3, quantiles in order,
    no negatives or NaNs. The run page, its report, Output and Home all
    answer 200; no errors in the console log.
  - The Oracle side (`oracle.json`): applied to 53 of 53, no abstentions,
    no guard hits; w 0.25, narrowing k 0.7 applied; admissions bank 396
    paths from 2022-2025, FluSurv-NET bank 381 paths from 14 seasons,
    mixed half and half; submitted seed 2026091801. The tail cap touched
    156 Oracle SIHRS cells and 103 Groundhog cells. US medians h0-h3:
    Oracle SIHRS 5,907 / 7,375 / 9,335 / 11,961, Groundhog 5,236 / 6,769
    / 9,180 / 11,708.
  - For anyone running main from a worktree: BNG2.pl is looked up in the
    checkout's own `.venv`, so a worktree without one fails preparation
    for every location ("Can't open perl script"); set `FLUBNF_BNG` to the
    app venv's BNG2.pl.
- 2026-10-26: the public-PyBNF move, console side, on branch
  `engine-public` (from `dev` 554ac57; nothing from it goes to `dev` or
  `main` until Ely says so). Ely sent the plan with the task, as
  engine.md still shows 2026-10-15's; where engine.md's update differs,
  engine.md wins.
  - One lock, `engine-requirements.txt` (the engine lane's), read only
    through `scripts/engine_lock.py`: the PyBNF wheel's URL and sha256
    come from its `pybnf @` line, so they arrive with the lock and no
    installer changes; `check` holds a venv to the lock (the Liu-West
    filter imports, bngsim as pinned, pip's record of the wheel).
  - macOS and Linux ([a6e3e91](https://github.com/elyfmiller/flubnf/commit/a6e3e91)):
    `setup_engine.sh --public` installs into `~/.venvs/flubnf-public`
    with `--require-hashes --only-binary :all:`, refuses the private
    engine's venvs, and records `FLUBNF_ENGINE=public` in `.flubnf.env`
    (`--private` drops it). FluBNF.command, SetupEngine.command,
    setup.sh, install.sh and reinstall.sh follow the route. bngsim's
    unpinned source-build fallback is gone ([69ac38e](https://github.com/elyfmiller/flubnf/commit/69ac38e)).
  - Windows ([f2c284f](https://github.com/elyfmiller/flubnf/commit/f2c284f)):
    `setup.ps1 -Engine public|private` records the choice in
    `.flubnf.env.cmd` only; FluBNF.bat's `:publicengine` installs into
    `%LOCALAPPDATA%\FluBNF\venv-public` through the private block's venv
    code with an x64 3.12-only gate. Frozen bytes and the 4049 offset as
    they were.
  - CI ([163e90b](https://github.com/elyfmiller/flubnf/commit/163e90b)):
    the Windows-wheel step reads the lock (`engine_lock.py deps`, the
    wheel's line left out) with `--require-hashes`; a notice and a pass
    while there is no lock. Docs ([24bd622](https://github.com/elyfmiller/flubnf/commit/24bd622)):
    ENGINE.md "The public engine (opt-in)", WINDOWS.md, LAUNCHERS.md and
    the rest; students keep the engine file.
  - Tested on Ely's Mac: tests/test_engine_public.py (26; sample locks,
    stand-in venvs), the Windows text tests and the launcher byte test,
    the CI step's script on a real lock of bngsim[antimony]'s six Windows
    wheels (passes; one tampered hash fails; no lock passes), refusals
    and a sample-lock install in a throwaway home (stops at the wheel's
    404, as it should before the release), and both full suites: the
    same 21 failures as clean `dev` on this Mac (it has an engine, which
    test_no_engine does not expect; launcher tests), none new. Not run: a public install end to end (no lock or wheel
    yet); FluBNF.bat under cmd and setup.ps1 under PowerShell (no Windows
    or pwsh here); the Windows-only tests. CI runs through draft pull
    request [#61](https://github.com/elyfmiller/flubnf/pull/61)
    (`engine-public` into `dev`, opened at Ely's word for CI only: never
    merged without it), on each push to the branch.
- 2026-10-26 (later): the public route end to end on Ely's Mac, ahead of
  the engine lane's lock: a wheel built here from lanl/PyBNF 8410f794
  (paths at most 53 characters), a hashed lock of the 40 packages it
  resolves to with `bngsim[antimony]==0.15.1`, served over https on
  localhost, and the real `setup_engine.sh --public` in a throwaway home
  (never `~/.venvs`). It installed in 33 s and checked out; a second run
  took 2 s and no pip; a tampered hash was refused; a home path with a
  space worked; PyBNF's lesson 50 (`job_type = lwf`, 2,000 particles, 42
  rows) ran in that venv in 11 s with all six Results/LWF files. One fix
  from it ([696b3aa](https://github.com/elyfmiller/flubnf/commit/696b3aa)):
  pip keeps an installed pybnf 1.8.1 whatever wheel the lock names, and
  forcing every package took 465 s; a stale venv now gets pybnf alone
  again (4 s), every package only if the check still fails, on both
  platforms. CI on #61 passed before the fix. Not run: a forecast through
  the console on the public engine (`pf.py`'s public writer, runner and
  reader are the engine lane's, not on the branch yet), so no comparison
  with the private engine here; that is stage 2.
- 2026-10-26: the App lane moved from the cloud session "FluBNF 2.0" (now
  a record only) to Ely's Mac, in Ely's clone, and can message other
  agents. PR #60 (G01 to G10: 53 bugs, 20 of the 25 S2s) is on `main`
  (d7d13e5). The fix run is paused for Ely's "go" on G11; the S2s still
  open are HM-01, ME-03, ST-01, SB-01 and SB-02.

- 2026-10-25: Ely's bug hunt, find only, on `dev` at bcaafb7: one pass
  per tab, one for wiring, one for the look of every page, and the full
  suite. 208 bugs after merging duplicates (25 S2, 86 S3, 97 S4, no S1),
  in [bug-hunt-2026-10-25.md](bug-hunt-2026-10-25.md) with each bug's
  steps and evidence in the JSON beside it. Not covered: Oracle SIHRS
  runs (no engine on the test machine). The fix run comes separately.
  For Model: the Groundhog record on Home, Models and Methods is still the
  own-state form's 0.660, not the size-matched form's 0.642 (HM-01).
- 2026-10-15: Ely's cleanup request (Model settings shoved the forecasts
  down; "?" marks everywhere). On `dev`: the Model settings panel opens
  only after a refusal, stays in the settings column, shows each group's
  changed rows with their defaults and folds the rest; the Forecast tab
  shows the forecasts first. Every page holds at most one "i" (Forecast's
  Settings card and panel two); badges and labels say the rest, and the
  reference text moved to Methods folds and its new Model settings table.
  Fixed, each reproduced first: "Export under the hub names anyway" and
  its reason carried over to the next run (now cleared once a run is
  queued; a refusal keeps them, and the Run row says "Differs: File
  names" until the box is ticked again); an invalid value in the closed
  panel silently blocked Run; a Groundhog-only run lost the filter's
  settings; a vintage run replaced Home's and Output's current week;
  a Groundhog-only replay showed "Scoring failed ... IndexError"; Stop
  could leave a stale "running" card; a skipped Saturday's anchor line; a
  Weekly report button 404 after its workroot was deleted. The Forecast
  tab now draws a modified run (badged); Home and Models keep the shipped
  rule. For Submission (2026-10-10): oracle.w's help now says it weighs
  the filter's own growth, lower leaning on the donors.
- 2026-10-14: Ely's answers to the Sandbox usability review. Less text on
  the page, not more; no flag that claims what the model does with the
  data, since one rule of thumb is wrong for another disease or model; Home
  may carry a Sandbox line; the Oracle SIHRS start stays as an example with
  its own mechanisms; 40 to 100 s full fits are fine on student laptops;
  students start from the SIR example (no assignments; they build on it or
  start their own); keep run ids, zip file names and ESS as they are (ESS
  is the reassurance that sampling went well). Any parameter name works
  when it ends in `__FREE` (capitals) and has its prior line; `r__FREE` is
  the one reserved name (the likelihood's dispersion). SARI counts are a
  possible outside data set. On `dev`: the verdict grades the sampling only
  ("Sampling looks healthy", "Quick check: the model runs" never green,
  "Sampling thinned out", "Sampling collapsed"), the band-coverage flag is
  gone, What to try holds two lines at most; Check's headline is amber
  whenever it has notes; the SIR example is the default start with a name
  filled in, and a space in a name becomes _; Check names a rename made in
  one file and a `__free` in small letters; the SIR example says scale
  between about 0.2 and 0.3 (full fits give 0.21 to 0.29). A date,count
  CSV (any count header) loads as one series named after the file, in the
  Sandbox, the Data tab and `flubnf dataset`; two numeric columns are still
  refused, naming both. The fit estimate is scaled by this computer's last
  finished fit (a 1 to 4 times span before one); a live fit shows "0:27 so
  far · about 0:51 in all", and Save and run is off while it runs. Not
  done: a quick check is still estimated at a second or so, since the cost
  model has no start-up term to scale. Set aside: B1's fit-to-data line and
  score sentence, the first-fit card (B3), and the on-page help of Q2.
- 2026-10-14: the Windows student install (Ely's request; Perl suspected). A
  review of FluBNF.bat, setup.ps1 and the console's BNG2.pl runs: 45
  findings, each checked by a skeptic; none was run on a Windows PC. One
  stopped every open after the first since 2026-09-24 while the engine file
  was still in Downloads: FluBNF.bat closed before the console (VERSION's LF
  line ends through `set /p`). test-windows showed it at 6a369bc and passed
  at d5d51a3, which is on `main` as PR #34; `dev` has the same fix. On `dev`
  besides: FluBNF.bat checks for a Windows Perl on every open, counts no Git
  or Cygwin perl, puts an installed Strawberry Perl on PATH, offers winget
  once (`.venv\perl-offer.txt`) after saying Windows will ask permission,
  and judges it by `perl.exe` on disk (a declined prompt read "Perl
  installed"). Only `pybnf-pf-*.tar.gz` counts as the engine file, and a
  miss lists the folders searched; a replaced engine is probed again, and
  installed when it does not import; `:sync` installs BioNetGen when BNG2.pl
  is missing; the engine venv takes x64 Python 3.11 or 3.12 only, finds
  Anaconda in more places, asks conda for x64, tries pypi.org for 5 s first,
  and names a cause and a step before every failure. The console finds one
  Windows Perl (PATH, then the registry's Path, then Strawberry's folders;
  no restart) and pins BNGPATH to BNG2.pl's own folder, so a stale BNGPATH
  no longer kills BNG2.pl, in its 8.3 form when Perl cannot read the long
  one (Łukasz 李); a BNG2.pl failure keeps Perl's first line; doctor checks
  Perl. Sandbox: pf.conf names no folder, so José, m.contreras and Jane Doe
  fit (on Linux: both engines' parsers, five real fits), and a folder with a
  space is no longer refused; the notice lists every missing piece in the
  order a student fixes them, with an engine import probe and a `BNG2.pl -v`
  self-test; a BNG2.pl that never starts is the computer's problem, not the
  model's. Runners record an engine exit or PybnfError with its reason and
  go on to the next cell. CI: the real BNG2.pl on ubuntu and, under
  Strawberry Perl, on windows-latest; the engine pins must have win_amd64
  wheels; a record of bngsim under a non-ASCII folder. Submission, Model:
  production's pf.conf and engine pin are unchanged, and a run that succeeds
  on the lab Mac writes what it wrote before; a failed prepare or cell now
  records its reason, and runners start with SyntaxWarnings off. On Windows
  only, production's BNG2.pl runs and runners get BNGPATH pinned. Engine:
  five notes for your public-PyBNF plan under For other lanes, none a
  decision. This answers two Open items of 2026-10-13 (Perl offered on one
  open only; CI never runs the real BNG2.pl). Ely decided: a Perl that
  needs no administrator (conda-forge's Strawberry repack, unpacked under
  %LOCALAPPDATA%) and bngsim's code generation off for Windows fits come
  next, as their own pull request; the relative pf.conf for production
  waits for stage 1; no conda-first engine venv and no deploy key for CI.
  Still wanted: one hand test on a Standard account, which would be the
  first Sandbox-tab fit recorded on Windows.
  Docs: WINDOWS.md, INSTALL-STUDENTS.md (stay at the window for the
  permission prompt; lines to paste when it still does not work),
  SANDBOX.md, ENGINE.md, LAUNCHERS.md.
- 2026-10-13: Sandbox audit (Ely's request: students report hits and
  misses). Seven readers, each finding then checked by two verifiers: 22
  confirmed, 1 refuted, 23 not checked (the run stopped at a usage limit).
  Fixed on `dev`: a run the engine refuses shows the engine's reason (it
  showed only "failed") and no longer offers the full fit; a refusal's
  remedy reaches the notice's "?" (it was cut at 200 characters); a model's
  page says "This computer cannot fit yet" when the engine, its Python or
  Perl is missing, and Check says so apart from the model; a half-installed
  engine, a folder path with a space, a network over 300 s or a model that
  does not generate is refused in words and leaves no run folder. Check: a
  `__FREE` parameter without a prior and a prior on a fixed parameter are
  problems (the engine refuses both), a prior line without `=` is refused,
  a commented-out simulate action no longer names the suffix,
  `generate_network (` passes, a header mismatch names the header. Run
  settings read as typed (`1e4`); Save, Load, Upload and Simulate no longer
  stall on a run setting out of range; Ctrl/Cmd+S works anywhere on the
  page; a new dataset shows its own weeks, so Load is on; Set N on a model
  without N loads nothing. FluBNF.bat gives its window Strawberry Perl's
  folders after installing it. SANDBOX.md and INSTALL-STUDENTS.md say what
  the Sandbox needs.
- 2026-10-07: weekly report trimmed at Ely's request (PR #31, on `main`): both
  95% bands plain fills in each model's colour, no off-scale arrows, and
  about 90% of the explanatory text removed. A stored run rebuilds
  trimmed when served, so the 2026-10-10 report needs no re-run.
- 2026-10-05: design and convenience pass on `dev` (Ely's request), not
  on `main` while `main` is frozen for the 2026-10-10 round. Display and
  wording only; nothing a run or the submission CSVs read changed.
  Weekly report: member colours that pass contrast in every theme, a
  colour-blind switch that works in a saved file, plain public wording
  (reference date in the title, no internal names), a summary line, a
  jump bar, states listed by category, a numbers table per detail,
  print fixes (5 pages, no orphaned headings). Output: the due round
  stands out with time left, copy-path and validator-command buttons,
  "newer run in progress", superseded runs named. Forecast: reference
  date and window under the date, location presets and filter, the
  last form kept across restarts (`app/state/last_form.json`, the date
  always resets to the newest week). Retrospective: opens on US over
  the last 12 weeks, every member on, deep links, keys. Shell: phone
  tabs wrap, "Match system" theme, g-key shortcuts ("?" lists them).
  Public site and README: one name for the mechanistic member, no
  builder-machine details, a status block and quick start.
- 2026-10-02: the stale-download fix works on Ely's Mac: a download
  saved over an existing file now replaces it (PR #28).
- 2026-10-02: Ely's re-run of the 2026-10-03 dry run (after PR #28)
  checked: both CSVs pass all 27 hub checks once dated for a real round;
  the Oracle SIHRS US row carries the step (2,786 / 3,189 / 3,542 /
  3,858; the 52 state rows unchanged); the Groundhog file is byte for byte
  the 09-30 one, as it should be (rebuilt here at 4d14167). Report fixes
  from that review: the panels and flags read the submitted whole
  numbers, the legend swatches print, each printed page explains the
  flags, and the US panel says what the Oracle SIHRS US row is.
- 2026-10-01: the weekly report has "All locations" pages (Ely's
  request): a panel per location, US first, both models' medians and 95%
  intervals over the last ten weeks, last season's counts for the same
  weeks dashed, the latest count; the US panel also large under the
  map. Flags for a horizon-3 median below the latest count or
  two models outside each other's 95% bands. Printed: 3 across, 5 down,
  four Letter pages (Save as PDF). `app/core/report_grid.py`, report
  bundle v8; reports from earlier runs gain it on their next run.
- 2026-10-01: Ely's stale-download report (see model.md) is fixed on
  `main` and confirmed on Ely's Mac on 2026-10-02 (a placeholder file in
  Downloads was replaced by the real CSV); Windows not yet checked. The cause: in
  the macOS window, Replace in the save panel only answered the question;
  WebKit refuses a taken name and drops the download without a word, so
  the old file stayed byte for byte. The window now removes the file you
  agreed to replace (bc63c81, 09fb1c7; pywebview 6 only). Also: every
  download is an `<a download>` link and no console response is cached
  (fe02d4d); the report buttons name their run (`/runs/<id>/report`) and
  the Output page reloads once a newer run lands (3181fc4); each file
  served goes to `app/state/logs/downloads.log` with its sha256 (c710997).
- 2026-10-01: the US row follows addendum A3 per stored week (820b24b,
  09d6a39, d6cb101): the season page, the player and the weekly report
  read each week's `oracle.json` (a store from before A3 lists US under
  `cells.outside_member`) and call the US pf the Liu-West filter alone
  only for such weeks. The Liu-West filter's own US figure shows for a
  season stored wholly since A3, n/a otherwise.
- 2026-09-30: the Retrospective scores the Liu-West filter alone beside
  the Oracle SIHRS and the Groundhog (1064557, 9a4a689; Ely's decision):
  tile, per-state column, cumulative line, player toggle (off until
  ticked). Source: each week's `oracle.json` `quantiles.null` with the
  Groundhog's output floor, kept in the sidecar as `pf_filter`. Existing
  seasons rescore once on their next page visit. Never submitted, not
  on the site. docs/ORACLE-SIHRS.md section 4 says so.
- CI runs on pushes to `dev` as well as on pull requests.

## Decided

- 2026-11-27, later (Ely):
  - **Red tail figures in the weekly report follow the run's own cap**
    (#20): a capped run's figures are over the level its cap multiplies
    and red above its n; a run with no cap keeps 15x over the three-week
    mean.
  - **Home, the default report, the model pages and the archive show the
    newest real-time run whatever its settings** (#21), marked "modified
    settings"; a week's archive of hub-named files is never replaced by
    -modified ones.
- 2026-11-27 (Ely):
  - **Saved figures** from the Forecast chart are always light, whatever
    the console's theme.
  - **The chart's Both view** scales its y axis to the observed values,
    the medians and the 50% ranges (1.1 times their largest); a model's
    wider 95% band is cut at the top and the legend says so.
  - **A Rescore button** on the Retrospective season page; opening the
    page never rescores.
  - **"Particle filter alone"** names the mechanistic member of runs from
    before the Oracle step (no longer "PF"); a current run that fails
    keeps "Oracle SIHRS".
  - **The joke progress lines stay deleted.**
  - **Left as they are:** the 2024-25 US card's "ORACLE SIHRS" title and
    the confirmation before a large (1.4 GB) delete.

- 2026-11-11 (Ely):
  - **Tail cap for the 2026-11-14 round:** 10x, at the `larger` level
    for both members, mode shrink. The default level stays `mean`.
  - **Plausibility:** FluBNF flags a location and keeps it. The user can
    remove anything a plausibility check flags from the final output CSV,
    per location and never automatically, and the file records what was
    removed and why.
  - Until FluBNF has the population check, the Submission lane's CSV
    review checks the hub's population share on the files Ely hands it.

- 2026-11-10 (Ely, taking the reviewer's answer):
  - **Engine fallback:** the private engine is retired after two clean
    public rounds, and only once the remade replays are in and seasons
    in progress elsewhere are done. The archive file is kept.
  - **11-18 round:** both engines run side by side and the public file
    is submitted. What size of difference passes is written down before
    the run.
  - **Shipped replays:** remade on the public engine after 11-18, into a
    separate folder, and replaced only once Ely has seen the
    differences. The private-engine replays stay as the record.
  - **The weekly report's look** (UI-03, UI-04): lands after the 11-11
    submission.
  - **Report names:** the week's shipped run keeps the plain name, and
    every other run of that week carries its run id.
  - **National row:** "Overall" is accepted as its spelling (only
    "Overall").
  - **The Sandbox** stays in the checkout. FLUBNF_STATE_DIR does not
    move it.
  - **The new public repository:** the same name, with the old one
    renamed and archived, after every lane has pushed and a full mirror
    backup is made.

- 2026-10-29 (Ely): minimalism. The console is already close to too much
  to take in, the shipped models' settings most of all, so the student
  workspace adds as few choices as it can. An experiment asks for a
  model, a season, a size (smoke, pilot, full) and the Oracle step on or
  off; the sizes are presets, never separate particle, replicate,
  location or week fields. New work goes into the tabs that exist, and
  nothing is added to the shipped models' forms. Each step's review
  counts what it adds. The rules: UI-KIT.md, "Before adding a control".
- 2026-10-29 (Ely): the student workspace build changes the Engine
  lane's files directly where the design needs it (`pf.py`, `retro.py`,
  `sandbox.py` and their tests), instead of waiting on the Engine lane.
  The work lands on `dev` like any other, and the Engine lane's notes
  are read first for anything in flight.
- 2026-10-29 (Ely, after a protection audit): the wiki is off (never
  used). Actions run only GitHub's own actions, which are all any branch
  uses. `tests.yml` states a read-only token
  ([1b83158](https://github.com/elyfmiller/flubnf/commit/1b83158)).
  TEAM.md now holds the rules for the two machines, Ely's credentials,
  reviewing a fork's pull request and merging it. Found: only Ely's
  account can write here, so the risks left are ways to act as Ely.
  These are Ely's credentials on the students' Mac Studio, the
  students' shared cloud account connected to Ely's GitHub, and student
  code or models run where Ely's login is. A BNGL file runs Perl when
  BNG2.pl reads it.
- 2026-10-29 (Ely): GitHub rules, set that day (rulesets 26160504 and
  26160505). `main` changes only through a merged pull request whose six
  checks are green (`test` and `test-windows` on 3.11 and 3.12,
  `windows-own-perl`, `windows-setup-script`), with no bypass, no force
  push and no deletion. The checks do not ask the branch to be up to
  date, since main's merge commits are never in `dev`. Merge commits only:
  squash and rebase are off for the repository. `dev`: no force push or
  deletion. CI on every pull request from outside waits for Ely's
  approval (before, only a first-time contributor's did). TEAM.md says so.
- 2026-10-29 (Ely): the student workspace (plan under Now).
  - Students, and agents working for them, fork, branch and open pull
    requests against `dev`; Ely and Ely's agents review; only Ely merges.
    Everything in the repository is human-authored: commits under the
    contributor's own name, with no co-author trailers or generated-by
    lines. A CI check on pull requests will refuse them, naming no tool.
    No file in the repository is written for a particular assistant: the
    guide is for anyone working from a terminal.
  - A proposal is a folder, `proposals/<name>/`: the model files, the
    experiment settings, the results summary and the student's own
    write-up. CI checks it, and review reruns it on the lab runner, where
    the fingerprints must match. It becomes a shipped model only through
    Ely's lanes.
  - Long runs go on the lab's 24-core Mac Studio, a different machine
    from the lab Mac the Engine and Model lanes use. All the students
    work in one shared lab account there, which has the whole disk, and
    reach it off-site through remote sessions. One shared runner, a
    FluBNF install on `main`, works one queue. Each student's work sits
    in a folder of their own, and code from a fork never runs on the
    runner. Nothing caps the disk, so the size checks are the guard: a
    job is refused when it would leave too little free space, and the
    storage figures are a command with JSON output as well as a page.
  - The Oracle step is a switch on every experiment: it belongs to the
    shipped SIHRS, and other models may try it or not. It is off by
    default for any other model (App's proposal).
- 2026-10-01 (Ely): the Liu-West filter's US figure is shown for seasons
  stored since addendum A3 (the step makes it the right comparison), n/a
  for seasons stored before it. The saved weekly report is named by its hub reference date, as
  the CSVs are: `2026-10-03-NAU_PyBNF-weekly-report.html` for as-of
  2026-09-26. pywebview is pinned to `>=6.2,<7` (the window's download fix
  copies pywebview 6's code). The report card keeps the newest run with
  results, labelled with its run time.
- 2026-09-30: `flubnf engine-update` runs on every launcher open and only
  fast-forwards a clean checkout on `feature/particle-filter` to the pinned
  production commit (`app/core/engine_build.py`); it never resets, and
  leaves any other branch or edited checkout alone. Changing the production
  build means changing that pin.
- 2026-09-30: the first 3317 bytes of FluBNF.bat are frozen (a test pins
  their hash): an old copy that updates itself resumes at that offset.
  Edit below them only.

## For other lanes

- Model (2026-11-27): on the 2026-11-21 run the Groundhog's US 75th
  percentile reaches about 93k by Dec 19 while the observed series tops
  out near 13.7k; the Forecast chart's Both view shows it plainly now.
  Worth a look at the US width.
- Submission (2026-11-27): `dev`'s submission notes stop at 2026-11-11;
  rounds 11-14 to 11-28 are on `assited_dev/bold-sagan-kfw8gg` only, and
  round 11-28's merge (#4237) is not recorded. The presets the console
  will open on need each round's submitted settings and files.

- All lanes (2026-10-29): `main` refuses a merge pushed by hand; merge a
  `dev` to `main` pull request with `gh pr merge <n> --merge --repo
  elyfmiller/flubnf` or the website, once all six checks are green.
  `dev` refuses a force push. Submission: the hand-pushed merge in your
  notes no longer works.
- All lanes (2026-10-29): read TEAM.md's new rules on reviewing a fork's
  pull request. Its code and models never run where Ely's GitHub login
  is, and only Ely's merge brings its work into `dev`. Cloud sessions:
  set the git name and email to Ely's before the first commit, merges
  included. 490cf08 (a merge into fix/G16-weekly-report, on `dev`
  through #70) carries the session's default identity, not Ely's. It
  stays in history, since `dev` takes no force push.
- Model (2026-10-29): your notes call the lab Mac "the Mac Studio"
  (model.md:5 and about ten more). The students' machine is a different
  Mac Studio, and the notes record Ely's `gh` login on yours. Please say
  "lab Mac" for yours.
- Engine (2026-10-29, from the protection audit):
  1. The engine pin by its full commit ID, in a constant of its own for
     `engine_update`'s compare and merge. Keep the 8-character name for
     archive names and display (`archive_name`, `cut_engine_archive.sh`
     and their tests). Today a fresh install takes the branch tip, and
     PyBNF-Private has three writers besides Ely and no branch
     protection on the Free plan.
  2. A fresh install (the `setup_engine.sh` clone, the bundle) ends at
     the pin by a fast-forward, not a detached checkout, so that
     `engine_update` still sees the branch.
  3. An engine archive in Downloads is installed with no hash check.
     Check it against the pin's archive.
  4. For the runner: the cleaning described under Now. PyBNF reads the
     model's `generate_network` options and `setOption` again, so
     cleaning only the first BNG2.pl call is not enough.
- Engine (2026-10-29, the student workspace). Ely has decided that the
  build changes your files directly (see Decided), so items 1 to 4 below
  and the audit's runner cleaning will arrive on `dev` from App's build,
  with their tests. Say in your notes if you have work in flight in
  `pf.py`, `retro.py` or `sandbox.py`, so the two don't collide.
  Items 1 and 2 are on `dev` (step 2, 2f55419). In `pf.py`:
  `LIBRARY_REFUSED` and `_named_model` (new), and `prepare` (a branch
  for a library model: its text as the cell's template, the DEFAULTS
  splice skipped, and its cumulative output and priors in `pf.conf`). In
  `retro.py`: `run_season` (`weeks=`, and the experiment check before
  `clear_flags`). `run_week`, `execute` and `collect` are unchanged. A
  library cell keeps the public engine's cell contract (one `model =`
  line, a two-column `.exp`, the four prior kinds, no new `pf_*` key);
  `test_pf_named_model.py` checks it. Item 1 is done in a narrow form:
  the three templates stay in `pf.py`, and the shipped names are
  composed from them (`library.shipped_files`), not stored as versions.
  Item 4 is on `dev` (step 3, ed75622): in `sandbox.py`, the template
  start (`from_shipped(template=True)`), `placeholder_n` and the
  placeholder fill in `prepare` and `simulate_data`; in
  `sandbox_check.py`, `check(name=)` fills them before BNG2.pl and adds
  Ready for replays; `sandbox_data.filled_bngl` is new. Item 3 (step 5)
  is not started. The items as first listed:
  1. `pf.prepare` takes a registered model (template, prior block,
     starting values) in place of TEMPLATE / TEMPLATE_2S / TEMPLATE_NATG,
     which become registered models themselves.
  2. A replay into an experiment's own root, with the model's
     fingerprint in `run_meta.json` and a resume refused when it
     changed, as for knobs.
  3. Lean storage for experiments: forecasting samples dropped once the
     week's national aggregate and scores are written, if nothing reads
     them later.
  4. Sandbox promotion (`sandbox.py`): a Sandbox model registered.
- Model (2026-10-29, the student workspace):
  - What makes a fair comparison: the same cells, a pilot's 1 replicate
    against the shipped 3, and how many seasons.
  - Whether `oracle.json`'s `quantiles.null` can be scored as the
    shipped filter without the step (the floor and the cap).
  - Which beta variants to offer as starts.
  - RSV and COVID-19 priors and season starts.

- Engine (2026-10-26, for `engine-public`): what App needs to finish.
  1. `engine-requirements.txt` at the repository root on `engine-public`:
     every package pinned with its hashes, the win_amd64 cp312 files'
     included, and one line `pybnf @ <release URL>.whl
     --hash=sha256:<64 hex>`, the release's tag naming
     8410f794e3fa4817572fd07fceb043ddec39d77b. pip-compile's layout is
     fine; `scripts/engine_lock.py` reads it. A Windows-only dependency
     missing from the lock fails on Windows under `--require-hashes`, and
     CI's check evaluates markers on Linux. Today's resolution has none
     (App resolved the wheel plus `bngsim[antimony]==0.15.1`: 40 packages,
     no platform marker among them, every one with a win_amd64 or pure
     wheel for 3.12), so this matters only if the set changes.
  2. The wheel's URL and sha256 in engine.md. Nothing to type into the
     installers: they read the lock.
  3. `flubnf/settings.py`: please confirm `PY_ENGINE_PUBLIC` reads
     `FLUBNF_PY_ENGINE_PUBLIC`, with `~/.venvs/flubnf-public/bin/python`
     and `%LOCALAPPDATA%\FluBNF\venv-public\Scripts\python.exe` as its
     defaults, and that `FLUBNF_ENGINE` takes private or public (the
     launchers warn and use private for anything else). The installers
     write and read those names.
  4. Keep `BNGSIM_NO_CODEGEN=1` for Windows runners on the public route
     (`pf.runner_popen_kwargs` sets it today); the docs say so.
  5. Doctor or the provenance check may call `scripts/engine_lock.py
     check` (the lock's wheel against pip's direct_url.json); say if you
     would rather import it.
  6. The console's public-engine code is yours (Ely, 2026-10-26).
     engine.md's stage 1 gives it to App (steps 4 to 8); please move it
     there. On `engine-public`, behind `FLUBNF_ENGINE`:
     - `app/core/engines/pf.py`: the public writer, runner and reader (the
       edition-2 conf with `bng_command`, the template without actions,
       `write_exp`'s one-week shift with `Hobs` and `nan` rows, the
       LiuWestFilter run, `collect()` from `Results/LWF`), and the import
       probe as the preflight. The `pf.*` knob and ledger names stay,
       mapped in the writer (decision 4).
     - `flubnf/settings.py`: the switch and `PY_ENGINE_PUBLIC` (item 3).
     - `app/core/engine_build.py`: the public pin, and its provenance from
       pip's `direct_url.json`. A wheel install has no git checkout; today
       a run records "PyBNF build 2fdadee0 (feature/particle-filter)" from
       git.
     - `flubnf/doctor.py` and `app/core/reclaim.py`; the Sandbox
       (`app/core/sandbox.py`) and custom datasets writing the public conf.
     - Tests on your fixture (Alaska 2025-01-11). CI has no engine, but
       the `public-engine-install` job builds a real public venv on Windows
       and macOS, if a console test should run against one.

     App's part stays the installers, the launchers, CI and the docs.
     Stage 2 waits on this and on items 1 and 2.

- Model and Submission (2026-10-15, answering Model's request of the same
  day): on `dev`, Home, Methods, /models, /model/analogue, the site,
  FLUSIGHT-2026-27.md and CITATION.cff print the shipped Groundhog
  (0.702 / 0.651 / 0.653, 0.660 on 17,116 cells, FluSight's cell rule;
  the pooled form 0.670 beside it) with your wording; each pooled figure
  names its cells, and Methods keeps the pooled form's 0.666 on 15,340
  only for its paired comparison with the bare analogue, labelled. The
  site names a tree replayed before 2026-10-15 "Groundhog (pooled form)"
  from its settings. Two wording points in your files, not edited here:
  (1) README's [^earlier] footnote says Home and Methods still print
  0.722 / 0.653 / 0.651 (0.666) on 15,340 cells; Home prints none now,
  so perhaps "the figures Methods keeps for the paired comparison with
  the bare analogue". (2) Card 1.2's methods_long says "A second donor
  pool built the same way from FluSurv-NET", which reads as weighted too;
  perhaps "matched the same way but pooled across sites". Submission:
  worth settling before card 1.2 goes to the hub fork.
- Engine (2026-10-14, notes for the public-PyBNF plan, not decisions):
  from the review of the Windows student install. Suggested wording; the
  plan's table and steps stay yours to change.
  - Step 8: add FluBNF.bat. It installs the engine on Windows by itself
    (its own venv, pip line and import probe) and never calls setup.ps1
    for that. FluBNF.command needs nothing: it goes through
    setup_engine.sh.
  - The engine venv row: "x64 Python 3.12 or 3.13, `--only-binary
    bngsim`". bngsim 0.15.1 and 0.16.0 have Windows wheels for cp310 to
    cp313 only, Anaconda 2026.07's own Python is 3.14, and on 3.14 pip
    falls back to a C++17, CMake and Ninja source build (#985's own CI
    notes it), so the flag makes a wrong Python fail at once. The row "how
    lab users get it" says a Python 3.12 venv, this one ">= 3.12".
    FluBNF.bat's Python gate (today x64 3.11 or 3.12) and its `conda
    create python=3.12` fallback can carry over with the versions changed.
  - The preflight row: FluBNF's Perl and BNG2.pl checks stay ahead of the
    import probe (pf.prepare, and the Sandbox's preflight, which now also
    runs `perl BNG2.pl -v` once). Public `lwf` still runs `perl BNG2.pl
    -v` when it loads a conf and generates each network with `perl
    BNG2.pl`, and without Perl on Windows a student gets PyBNF's "BNG2.pl
    was not found at the specified location".
  - If decision 6 pins a commit: `pybnf.__version__` is 1.8.1 on lanl
    `main` and on #985 alike, so it cannot tell one commit from another
    (the LiuWestFilter import already tells PyPI's 1.8.1, which has no
    `lwf`, apart). The commit can be checked in the installed
    distribution's direct_url.json (`vcs_info.commit_id`, PEP 610).
  - #985 has no Windows CI: its tests run on Linux only, and Windows is
    not among its classifiers. FluBNF's windows-latest steps (the real
    BNG2.pl under Strawberry Perl, the record of bngsim under a non-ASCII
    folder) and stage 2's install from scratch on a clean Windows account
    are the public engine's only Windows coverage.

- Submission (2026-10-07, at Ely's request): the weekly report changes
  alone go into `main` before tonight's run (pull request #30, branch
  `report-to-main`: five report commits from `dev` plus three report
  fixes), so the report Ely shares with the lab tonight carries them.
  Nothing the run reads changes: the run writes both CSVs before the
  report, the report writer is inside its own try/except, and the only
  `pipeline.py` lines touched are hover and heading strings inside
  `_write_weekly_report`. Checked before the merge: the full suite and CI
  on Linux and Windows; the same inputs rendered through `main`'s and the
  branch's code give identical bundles (only the wording differs); edge
  runs (Groundhog only, Oracle SIHRS only, US only, one state, gaps,
  zeros) behave as on `main`. The rest of the 2026-10-05 pass stays on
  `dev`. Readiness, checked 01:00 UTC: CDC's hub is still at ee477e74
  (nothing new since your check), `tasks.json` lists 2026-10-10 (window
  2026-10-04 to 2026-10-07), both cards on the hub equal ours, and a
  Groundhog file from `main` re-dated 2026-10-10 passes the app's 17
  checks and CDC's 30% rule (largest share 0.117%). CDC's R validator
  could not run here (no hubValidations); the laptop's R check or the
  hub pull request's checks are the authoritative ones tonight.

- Submission (2026-10-05, answering your note for the 2026-10-07 round):
  agreed: the app lane merges nothing into `main` and changes nothing the
  run reads until the 2026-10-10 hub pull request is open; `main` stays
  at 663b5a2. Checked for the laptop in Iceland: (1) FluBNF updates itself
  to `main` on open; the Forecast tab then defaults to the newest Saturday
  in the data, 2026-10-03 after Wednesday's update, so the files are named
  2026-10-10. (2) The Output tab's due / soon / closed badge reads Eastern
  time, not the machine's clock (routes/output.py _window), so Iceland's
  UTC changes nothing; "closed" from 23:00 ET = 03:00 Iceland. (3) The
  app's own pre-upload check (app/core/hubcheck.py) already enforces the
  30%-of-population limit ("plausible") with the vendored tasks.json, no
  hub clone needed. (4) A correction to "Update data brings CDC's
  src/validations/": a hub clone made by setup.sh or setup.ps1 is sparse
  (auxiliary-data, target-data and the two comparator folders), so it has
  no hub-config/ or src/, and `validate_submission.R` stops at "RED: not a
  hub clone". Update data does not widen it to those folders. If Ely wants
  the R validator on the laptop (it also needs R and hubValidations
  installed; model.md says the laptop has hubValidations 2.1.1), check
  the clone the app reads, on the laptop
  `~/Documents/GitHub/FluSight-forecast-hub` (model.md): `ls
  <hub>/hub-config <hub>/src/validations`. If either is missing, one
  command widens it: `git -C <hub> sparse-checkout add hub-config src
  model-metadata`.
  Otherwise your cloud run of CDC's validator, and the hub pull request's
  own checks, are the authoritative ones; the app's check covers the same
  limits.
- Model (2026-10-02, from Ely's re-run of the 2026-10-03 dry run after
  A3; an FYI, nothing asked before 2026-10-07 unless you see a defect
  rather than a property). The US row and the 52 state rows are as
  expected (states identical to 09-30). Three Oracle SIHRS state
  behaviours stood out against hub truth through 2026-09-26:
  (1) Horizon-0 95% lower bounds of 1 to 5 at counts of 22 to 61: IL
  [2, 377] at 61, MI [1, 270] at 39, MT [1, 147] at 29, MO [5, 148] at
  34, MS [4, 90] at 22. A one-week drop to 1 or 2 does not look credible;
  IL's series has an 8x spike (13, 108, 36, 53, 61) and MI a drop (77,
  13, 25, 25, 23, 39), so noisy inputs may be widening the filter's
  forecasting sample. (2) Falling medians against a rising nation, beyond
  the 13 small states you described on 09-30: IL 47 to 30 by h3, MI 30 to
  20, WI 28 to 21, AK 11 to 6, where the Groundhog has 64 to 113, 41 to
  72, 35 to 61, 16 to 28. (3) Sustained rises flattened: WA (22, 44, 61,
  83, 105) gets 108 to 126, MN (7, 10, 15, 18, 21) gets 22 to 25; NV
  after one doubling (19 to 39) gets the steepest path, 53 to 111.
  Tables: Ely has the files (2026-10-03-NAU_PyBNF-OracleSIHRS.csv, sha256
  5d467bfc). If any of these is a defect worth fixing before the first
  round, say so here; otherwise it is material for the post-round review.
- Submission (2026-10-02): the hub has no 2026-10-03 round (tasks.json
  goes from 2026-05-30 to 2026-10-10), so dry-run files dated 10-03 fail
  round_id_valid; that is the rehearsal's date, not a defect. The first
  real files come from as-of 2026-10-03 and are named
  2026-10-10-NAU_PyBNF-<model>.csv; window 2026-10-04 to 2026-10-07 11 PM
  Eastern.
- Model (2026-10-02): the submitted US h1 median is 3,189 (np.rint of
  3,189.45); FLUSIGHT-2026-27.md and ORACLE-SIHRS.md said 3,190 and now
  say 3,189. model.md's 2,785 for h0 is the research projection; the file
  has 2,786.
- Model (2026-10-01, answering your download bug report): your four
  candidates are closed (a stale Output tab, a cached same-URL report,
  the kept archive, which you ruled out, and "(1)" copies), and a fifth,
  the macOS window dropping a download over an existing file, is the
  likeliest; see Now. Ely's check on the laptop decides it: files in
  Downloads still dated 09-30. Nothing for the model lane to do.
- Model (2026-10-01, answering the three US-wording places): all three
  done with your provenance split (820b24b, 87403f0): the FLUSIGHT
  bullets, the season page's tile phrase and comment (PF_US_SHORT is now
  "the Liu-West filter without the Oracle step", shown only for weeks
  stored before A3), and player.js's note. The era is read from
  `cells.outside_member` and the US state, never from the A3 hash. The
  guide's Evaluation row has your CDC line, with Puerto Rico for 2025-26
  only, as your note gives it.
- Submission (2026-10-01): the Oracle SIHRS card
  (model-metadata/NAU_PyBNF-OracleSIHRS.yml) does not say the US row has
  the step since A3, and its model_version is unchanged. Yours, with Ely,
  before 2026-10-07 or not.

- Model (2026-10-01, answering your two notes): thanks for the Groundhog
  coverage by size and the US findings. The README paragraph is whole
  again (the cell-rule note now follows the console sentence), and this
  file cites the README fix as 821c2e7.

- Model (2026-10-01, from Ely's dry-run files for reference date
  2026-10-03): two things worth a look, no change asked before 2026-10-07.
  (1) The Groundhog's spread is the same relative width everywhere: at
  horizon 3 its 95% interval is 10.8 times its median for every location,
  from Delaware to US, because one pooled ratio distribution is scaled by
  each last count. The Oracle SIHRS narrows with size (6.5 for states over
  50 admissions, 14 under 20). US looks widest in absolute terms (h3
  median 4,672, 97.5% 51,099, from 2,515). Does the replay record show the
  Groundhog over-covering at US and large states (its card gives 90%
  coverage 0.95 overall)? If so, a size-aware pool or a national-only donor
  set for US is a post-2026-10-07 candidate. (2) The Oracle SIHRS's fitted
  US median falls (2,704 at h0, 1,872 at h3) while US has risen about 25%
  a week for four weeks, and 14 of 53 locations have an h3 median below
  the current count; the Groundhog has none. Expected early in a season,
  or worth checking before the first round? Narrowed (2026-10-01): the
  decline is the national fit's alone. The Oracle SIHRS's 52 state
  medians sum to a rising path (2,798, 3,186, 3,589, 3,976 for h0 to h3)
  while its fitted US row falls (2,704, 2,645, 2,311, 1,872); the
  Groundhog's states and US agree. The 13 declining states are mostly
  small, noisy series. Ely asked for this to be looked at before
  2026-10-07; he is passing the Oracle SIHRS agent the same files.

- Engine (2026-09-30): your answer in engine.md is noted; the app lane
  changes nothing engine-related until the upstream `lwf` pull request is
  merged and the new pin is posted there.
- Submission (2026-09-30): your answer is noted: admissions only this
  season, nothing more to build. FLUSIGHT-2026-27.md now lists the scope,
  the designation and the hub cards as decided.

- Model (2026-09-30): both App items done: FLUSIGHT-2026-27.md no longer
  calls the card's wording stale, and it gives the in-app replay figures
  beside the pre-registration ones. The spelling is "Liu-West" with a
  hyphen, as in the code and the card (the repository's text rule bans en
  dashes); TEAM.md, team/README.md, this file and FLUSIGHT-2026-27.md now
  use it.
- Model (2026-09-30): the README's Groundhog row is labelled as the old
  cell rule's, and the text gives 0.6705 on 17,116 cells (821c2e7). The
  Liu-West filter alone is now scored in the Retrospective (see Now): the
  app does the scoring, so the model lane need not; your 2025-26 replays
  show it once their season page opens (it rescored them once). Check its
  pooled figure against your 0.81 coverage and the README's plain-filter
  rows: this one carries the Groundhog's floor, not a replay's sample
  floor.
- Model (2026-09-30, answering your Open on who builds the Liu-West
  filter column): the app lane has it, and it is done (1064557, 9a4a689;
  see Now). The Oracle SIHRS agent need not take it; please close that
  Open.
- All (2026-09-30): the season-page tests no longer race their finalize
  job (a Windows CI failure on b41fc92, 6a7cc20); nothing to do.
- Engine, Submission (2026-09-30): please spell it "Liu-West" (hyphen) in
  engine.md and submission.md too; the en dash is out under the text rule.

## Open

- For Ely (2026-11-27), from #16 to #19; each shipped as described:
  - **A tooltip holds a link** (the glossary's), an exception to the
    kit's rule; the alternative is to make every glossary-linked "?" a
    toggletip.
  - **The Glossary's place:** the last card on Methods; it could follow
    Purpose instead.
  - **Above can cover too:** a popup moved above its "?" to keep off a
    field may cover other controls (the Data upload "?" covers the
    FluSight hub card's buttons while it shows).
  - **Replicates and the Upper-tail cap** have glossary entries but no
    "?" leads to them (Model settings shows them as field hints).
  - **The report's Charts switch** sits in its top controls; it could sit
    by the All locations legend instead.
  - The report's "FluSight round" vs "Not a FluSight round" comes from
    the vendored tasks.json, which is not one of the report's builder
    sources, so a change to it does not rebuild stored reports.

- For Ely (2026-11-11), not built yet, a nice-to-have: a "Check forecast
  plausibility" button on the download tab, shown when a model's output
  CSV is selected, before Download.
  - It opens a side panel that runs the checks with the defaults
    registered in the app, and lets the user change them for that check.
  - It covers every forecast view (weekly, retro and replay, Sandbox),
    and every public hub FluBNF supports, each with its own defaults.
  - The checks to start with:
    - growth: 30x, against the three-week mean (sense_check.py's gate)
      and against the last week;
    - population: above the population, above the hub's own share
      (validations.yml), and the README's 30%;
    - the hub's file checks.
  - Results: a table by location and horizon, with near misses shown.
    Changed thresholds are marked "modified" and saved with the result.
  - Flagged locations can be removed as decided on 2026-11-11.
  - Builds on sense_check.py, hubcheck.py and the Submission lane's
    round checks (its open item: move them into scripts/).

- For Ely (2026-11-10): the new public repository's history, either kept
  with the co-author lines removed or a single first commit. Either way,
  every existing clone needs a fresh clone or a one-time reset.

- For Ely (2026-11-10, the bug hunt's fix run), each fixed in its group
  but for the part named, which needs Ely's call (the group's Status cell
  in bug-hunt-2026-10-25.md says more):
  - DA-02 (G04): one week of a 200-group dataset still takes minutes;
    the walk's speed, or an upload cap, is the engine's or the limits'
    call.
  - RE-17 (G08): a dataset's national row is a spelling by decision
    (2026-09-24), and the template's "Overall" is not one of them.
  - MO-20 (G12): the blend's members and the seasons or cells behind
    0.719 and 0.704 are in no document, so the record keeps the two
    figures, dated.
  - SB-12 (G14): only the refusals' words changed; the one-run engine
    lock stays.
  - OU-03 (G16): two shipped runs of one week still save their reports
    under one name (the decided name is the reference date's).
  - UI-03 (G19): the weekly report keeps #A87300 for the Groundhog on
    light cards, close to the Liu-West filter's #C77100 under the
    colour-blind simulation (the console now draws #806000).
  - WI-04 (G21), its Sandbox part: the Sandbox is the checkout's
    `sandbox/`, outside `app/state`, where the student-workspace runner
    reads each student's experiments; whether FLUBNF_STATE_DIR should
    carry it is a design decision.
  - SB-10 (G25): whether the private engine has a likelihood for rates
    (it cannot be run here); until then the notice says the fit reads
    counts.
  - FC-13 (G26): the run-wide setting keeps precedence over a state's
    own Data issues choice, as the engines apply it.

- For Ely (2026-10-26, `engine-public`):
  - The ENGINE_WHEEL_URL and ENGINE_WHEEL_SHA256 pair is read from the
    lock's wheel line by one script that bash, cmd and PowerShell all
    call, rather than typed into each installer: the lock is then the
    only place it changes. Say if you wanted the pair in the installers.

- For Ely (2026-10-13 Sandbox audit), confirmed but not changed: unsaved
  edits in the macOS window (the leave-page prompt may never show there;
  one try on a Mac settles it); a Check note when the first data row is
  after t = 0 (Oracle SIHRS starts do that by design); a grouped CSV with
  one unreported week cannot load (the Data tab's rule too); FluBNF.bat
  offers Perl on one open only; the trajectory layout with a gap week and
  "collapsed" from one low ESS week (a real run folder from a student
  settles both); elapsed time beside the progress bar; network generation
  runs the whole actions block. CI never runs the real Perl and BNG2.pl
  path, and the page scripts are tested on macOS only.
- For Ely (2026-10-05 design pass), not built yet: a live "This week"
  card on Home; a submission checklist and "Mark as submitted" on the
  due round; this week against last week before submitting; score CSV,
  score map and season comparison in the Retrospective; a smaller
  exported season file (23 MB now). Also Ely's: CITATION.cff version,
  date and authors; the TEAM.md row in the docs index.
- Number conflicts the docs pass could not settle from the repo: Oracle
  SIHRS season figures 0.767 / 0.697 / 0.781 (README, home) against
  in-app replays 0.767 / 0.702 / 0.782 (FLUSIGHT-2026-27.md); bare
  analogue 2025-26 0.618 (README, ORACLE-SIHRS.md) against 0.621
  (SITE.md, the sealed tree).

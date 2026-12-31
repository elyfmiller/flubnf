# The public site

STATUS, read this first: the site generator ships and the loop below is the
designed publishing path, but nothing in this document is live yet. `site/`
and `.github/workflows/pages.yml` are deliberately gitignored until the lab
decides to publish (see the `.gitignore` entry "stay local until the lab
publishes"); git tracks zero files under `site/`, the only tracked
workflow is `tests.yml`, and `git add site/` is silently ignored. Everything
below that speaks of committing, pushing, or deploying describes what the
path WOULD do once those ignore rules are lifted.

The site at `site/` is generated from the lab's own state by
`flubnf site build`. It is not written by hand and it is not built in CI.

## Why it would be committed

Everything the page shows comes from `app/state/` and the FluSight hub
clone, both of which are gitignored and far too large to track. CI has none
of that data and never will. So the generated page, once publishing is
enabled, would BE the published evidence: built on the machine that holds
the retrospectives, reviewed as a diff, committed, and pushed. GitHub
Actions would only take what was reviewed and put it online.

That has one consequence worth remembering: **a push that changes only
source code would not change the site.** Rebuilding and committing `site/`
is what would move the published page.

## The loop

1. **Run a retrospective.** Retrospective tab in the console, or
   `flubnf retro <season>`. Weeks land under `app/state/retro/<season>/`.
   The build discovers seasons by looking for stored weeks, so a new season
   needs no code change. When both `app/state/retro/` and
   `app/state/retro_seal/` hold the same season, the more complete one wins
   and your own run breaks the tie.

2. **Build.**

   ```
   .venv/bin/flubnf site build
   ```

   Takes about twenty seconds against the three sealed seasons, most of
   it scoring. It prints what it wrote, the outlook week it chose, each
   model's pooled relWIS with its seasons, how many of the mechanistic
   model's seasons were compared with the figures the console publishes, and
   whether they match.

   Useful flags:

   - `--check`, exit non-zero if any computed score disagrees with the
     console. Worth using before you commit.
   - `--run <run id>`, show this run on the home map. Without it the map is
     the newest week any run on FluSight's data was made for, a research
     run's too, and what it shows is what was sent for that week: the hub's
     own copies of the files, as
     Update data last read them. A file can be put together from several
     runs or leave locations and weeks out, and the map, its counts and the
     fan then hold what the file holds. Each forecast is compared with the
     newest count its own run was made on; where no stored run wrote it, the
     count is that of the run that wrote the most of the files, the newest
     of several. The page names the run that wrote the files, or says from
     how many they were put together.

     While the hub holds no file of yours for that week, nothing says which
     run was sent, so the build stops until Update data has read one or
     `--run` names the run. A run named so is shown from the files it wrote,
     whole, and the page says "the file this run wrote; not yet matched to a
     hub file". A run that was made to try something and never sent counts
     here until it is deleted on Storage. Once the hub holds the week's
     files, only a run that wrote
     every one of them can be named, so an older week whose files were put
     together from several runs cannot be shown. A file sent again after
     Update data last read the hub stops the build too, until it has.

     The build also stops when no run of that week covers the country, or
     while its only run is still going or has failed (name another run, or
     delete that one on Storage): it never falls back to an older week. A
     research run or a run on your own data cannot be named, and `--run`
     does not go with `--season` or `--asof`. The run, whether it was named,
     whether the files are the hub's (`sent`) and the runs that wrote them
     (`written_by`) are in the payload (`outlook.source`).
   - `--season` / `--asof`, pin the home outlook to a specific stored week
     instead of the newest forecast. The default is deliberately *not*
     photogenic: in July the newest week is a quiet summer map, and picking
     a January peak because it looks better is cherry-picking. The override
     exists so that choice, when you make it, is recorded in the payload as
     `outlook.source.pinned` (`--run` is recorded there too).
   - `--out`, write somewhere other than `site/`.

3. **Review.** Open `site/index.html`, which works from disk with no server
   needed, and read the diff of `site/site.json`. The payload is
   pretty-printed with sorted keys precisely so this diff is readable: it
   shows which numbers moved. `site/index.html` changes with it; the large
   diff there is the same payload embedded so the page works offline.

4. **Commit and push (not yet possible; see STATUS above).** Once the
   ignore rules are lifted: `site/plotly.min.js` would only change when the
   library is upgraded, and pushing `main` with anything under `site/`
   changed would trigger the `pages` workflow, which re-checks that the
   payload beside the page matches the payload inside it, refuses to
   publish if any consistency check failed, and deploys. Today, `site/` is
   gitignored, so this step ends at the review: the built page stays local.

Lab members do not push; the site would change only when you push.

## What the build reads

| On the page | Read from |
| --- | --- |
| Outlook map, per-model cards | your files on the hub for the newest week a real-time run covering ≥40 jurisdictions was made for (read from the hub clone's git, no network), or the files of the run `--run` names; with no run made at all, the newest stored retrospective week |
| Forecast fans | the same files, or the same week's playback payload |
| Observations before the forecast date | the run's `results.json`, or the vintage archived on the forecast date |
| Settled overlays | the hub's target file, for the target weeks that have landed |
| Season table, per-member scores | every stored week of every discovered season, rescored here |
| Published relWIS, for the drift alarm; FluSight placements when the table carries them (it does not, as of 2026-08-24) | the `<table class="perf">` in `app/ui/templates/home.html` |
| Methods prose and diagrams | `app/ui/templates/methods.html`, rendered through the console's own Jinja environment |
| Model source | `flubnf/templates/SIHRS_pop_min.bngl` |
| Bibliography | the DOIs in `flubnf/sihrs_priors.py` |

Three of those deserve a note.

**Each pooled figure is one model's, over the seasons it was scored in.**
The Groundhog may have three seasons and the mechanistic model one, so each
has a row of its own at the foot of the season table, naming its seasons,
with the ensemble scored on the same cells beside it. The home page's record
names them too. Where the ensemble's files leave out some of a row's cells,
its score is not printed. A row prints the weeks scored of the weeks in the
season, or just the weeks scored where the replay ends before its season. A
replay that is not finished, or lacks weeks of its season, is marked "replay
not complete" and is in no pooled figure. Nor is a replay that ends before
its season does (the season is still under way, or was when the replay was
made): its row names its last week, "2026-27, to 2026-12-19". A week that
cannot be read stops the build. A replayed week with no FluSight baseline,
or whose target weeks are not in yet, has no score, and its season still
counts.

**The scores are each model's own.** The build does not read a stored
`scores.json` at all. A `scores.json` records nothing about how it was
scored, and `discover_seasons` accepts any season root under `app/state`,
including research runs. Every season is instead rescored
from each week's playback payload, the stored members as stored, through
the validated baseline construction and the cell rule FluSight scores by
(`app.core.scoring.cell_scored`: settled truth, 0 included; a forecast
with finite quantiles, a median of 0 included; a baseline cell).
`app/tests/test_site_build.py` pins the seal's member figures (the
mechanistic member, the filter alone on the seal, 1.023 /
0.636 / 0.825, analogue 1.045 / 0.756 / 0.621) when the seal is the tree on
the machine; those were measured under the earlier rule (truth and median
above 0) and need re-measuring on a machine that holds the seal. A tree
replayed by the bare analogue prints that member's figure under the
Groundhog's name; publish from a Groundhog replay
(Retrospective tab, "Groundhog only", or `flubnf retro`), whose record
names the donor bank. The mechanistic column is named for what the trees
store (`site_build.pf_label`): "Oracle SIHRS" only when every published
season carries the member (its run record says the Oracle step was applied,
or its weeks carry `oracle.json`), otherwise "SIHRS (Liu-West filter)"
with a note that those replays predate the step. Every sealed record
predates it, so a site built from them prints that name,
and the live fan is named the same way from the run's recorded step. The
Groundhog column is named for the form its trees replayed
(`site_build.gh_label`, from each run record's `groundhog_local_pools`):
"Groundhog" only when every published season ran the shipped form,
own-state weighting with size-matched donors (since 2026-10-23).
Otherwise it is "Groundhog (pooled form)" when every season ran the pooled
form, "Groundhog (own-state form)" when every season ran the own-state
form of 2026-10-15 to 2026-10-23, or "Groundhog (mixed forms)" when the
seasons differ, with a note under the season table.

**Placements are not published.** Ranking against the whole FluSight field
means scoring every submitting team on identical cells, around 1.6 GB of hub
CSVs across three seasons, and a field definition (which hub-run models count
as competitors) that is a lab decision, not a formula. The standings the site
used to carry were withdrawn on 2026-08-24 because the scorer that produced
them does not survive and the entries for this project were not computed on
one convention; see `docs/archive/RELEASE-1.0.md`. Until they are measured again the
performance card carries no field column, and a season with no standing
renders as "not yet scored against the field" rather than with an invented
rank.

**Observations are vintage-true; only the overlay is hindsight.** A
replayed week's playback payload carries settled truth, because the
console's replay viewer exists to show what happened. The site's observed
line and the map's "current" anchor instead come from the vintage archived
on the forecast date, because they describe what the forecast saw. This is
not pedantry: NHSN revises the freshest week upward by a median 4-5%, and
when the vintage rule was applied here it moved one state across a category
cutpoint. Settled values appear on the page as the settled overlay, which
is where hindsight belongs.

## The drift alarm

The console states its performance in prose on several pages. The site
computes it. After every build the payload carries a `consistency` block
comparing the two, season by season, and the page prints the result. If
they ever disagree, the build says so, `--check` fails, the workflow
refuses to deploy, and the page shows the computed figure with a warning.
A season with no published figure, or part of a season, is compared with
nothing: the build and the page name it, and `--check` does not fail on it.
Nothing silently reshapes itself: a mismatch means either the console's
text or the retrospective on disk has moved, and a human decides which.

## Adding to the page

`app/core/site_build.py` decides what is true; `app/core/site_page.py`
decides how it looks and holds all the markup, CSS and behaviour. Numbers
that change every rebuild belong in the payload; static content belongs in
the page. Anything the state cannot fund must be omitted with a stated
reason, never an empty cell, a dash, or a number the build invented.

## Enabling Pages the first time

This is part of the publishing decision described in STATUS above, not a
step anyone should take casually: it requires first un-ignoring `site/` and
`.github/workflows/pages.yml` in `.gitignore` and committing both. Then, in
the repository settings, under Pages, set the source to **GitHub Actions**,
and the `pages` workflow would do the rest.

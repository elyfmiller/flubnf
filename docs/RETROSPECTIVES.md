# Retrospectives: archived runs, export and import

A retrospective replays a past season week by week on the data each
Saturday had (Retrospective tab, or `flubnf retro <season>`), then scores
every week against settled truth. Each season's replay lives under
`app/state/retro/<season>/`: `run_meta.json` (the run record), `scores.json`,
`weeks/<as-of>/quantiles.json` and `samples.json` per completed week, a
`playback_cache/` for the player and, once downloaded, the season report
HTML. The cache and the report are rebuilt on demand.

The season report (Download report on the season page) is that page as one
self-contained file: the season scores, the season player (forecast detail
open first, the categorical map a click away, and a state clicked on the map
opens its forecast detail), the live scores, the cumulative chart and the
per-state table, with every stored week embedded. It sizes to the window as
the page does, prints in the light theme, and names the PyBNF build recorded
with the season (not the exporting machine's engine).

## Archived runs

Starting a fresh replay over a season with results offers to archive the
current tree: it is moved aside to `<season>__archived_<UTC stamp>/`, a
frozen sibling. Archived runs are listed under their season on the
Retrospective tab and on the Storage tab, open as
`/retro/<season>?archive=<stamp>` with the player and the report, and are
deleted from either tab. They are never resumed. Their forecasts stay as
they were; their scores follow the newest truth data on this computer.

A sealed record (a season's validated replay, in `app/state/retro_seal/` or
`app/state/retro_reseal/`, on the computers that hold one) is the season's
page only until a replay run here has completed a week. From then on the
page, its card and its settings are that replay's, and the sealed record
opens at `/retro/<season>?archive=sealed`, linked from the page. Neither its
forecasts nor its scores change.

## What a resume keeps

A season's weeks are scored as one, so they come from one configuration.
A resume is refused, with both sides named and nothing written, when it
would run the remaining weeks with:

- another engine preset (the Groundhog alone, or the filter too);
- the Oracle step the other way: each stored week's `oracle.json` says
  whether it took the step, and the season's run record answers for a week
  without one. A season whose stored weeks disagree is never added to;
- another donor preset (`--aux`), or another form of the Groundhog. A
  season replayed before 2026-10-15 holds the pooled form, and no resume
  runs it today;
- another value of a model setting. The season's run record keeps the
  shipped defaults of the day it began, so a default that has moved since is
  a difference too, and asking for the old value by name resumes the season;
- another list of locations.

The Retrospective tab asks the same before it offers a Resume: a season it
would refuse says why instead, on its card, on its page and in the prompt
Run opens.

Archive or discard the season to replay it another way. The Retrospective
tab does not offer a replay without the Oracle step: a season begun so from
the command line is finished there, with the command the refusal gives. On a
season begun over
every jurisdiction, `flubnf retro <season>` replays the season's own list,
its US row included or not; `--national` adds the US row to a new one.

A donor bank refreshed since the season began is not a refusal. The record
names each bank, an earlier one with the newest week stored by then
(`settings.week_extra` and `settings.week_extra_history`). A week stopped part way keeps its finished
fits unless a setting of the fit itself changed.

## Resuming across engines

A season resumes only on the engine and the build its weeks were fitted
by. Since the switch to the public engine, a season begun on the private
engine is refused on the public one, and the other way round: resuming
would pool fits from two engines in one season, or in one week. The
refusal names the engine the season began on and the step that switches
back. For a season begun on the private engine, that is
`./setup_engine.sh --private` in the FluBNF folder, or, on Windows,
`powershell -NoProfile -ExecutionPolicy Bypass -File setup.ps1 -Engine
private` in the FluBNF folder (in Command Prompt or PowerShell), then open
FluBNF.bat again.

For each such season, choose one:

- finish it on the engine it began on: switch, finish the season, then
  switch back (`./setup_engine.sh --public`, or `setup.ps1 -Engine public`);
- or archive or discard it, and replay it on this engine.

Nothing chooses for you. A season recorded before builds were recorded
resumes as before. Viewing, exporting and importing a replay need no
engine.

## Export and import of a replay

A replayed season can be viewed on another machine: the season page's
**Export replay** button (live and archived runs alike) writes one zip
bundle, `<season>-FluBNF-replay-<stamp>.flubnf-replay.zip`, under
`app/state/exports/` and downloads it. The bundle holds `manifest.json`
plus the run record, `scores.json` and every completed week's quantiles
and samples; the playback cache and the report stay behind, since the
importing machine rebuilds them. Each week's `oracle.json` travels too
(the Oracle step's record, with the Liu-West filter's own quantiles), and
that week's quantiles stay current on import, so an imported replay can
be the shipped side of a Sandbox experiment with the Oracle step on or
off; a bundle exported before it did imports as before.
The manifest records the season, the export stamp, the weeks, when and
from which machine it was exported, the FluBNF build, and a sha256 and
size per file. A 26-week season of all 52 jurisdictions is about 10 MB.

**Import a replay** on the Retrospective tab (its own card under
Settings) takes the file, or its path when it is already on this
machine. The import lands as an archived entry of its season,
`<season>__archived_<export stamp>/`, with an `imported.json` marker, and is
labelled "imported from <host> on <date>" wherever archived runs are listed.
It never touches the live season tree, so a replay running here is
unaffected. Importing the same export twice is refused unless replaced.
Every member is checked against the manifest as it is extracted; a damaged
or altered bundle, a path outside it, a foreign format or an oversized
member is refused with one sentence and nothing lands.

The importing machine needs the hub clone for the player's truth and
baseline. The scores it came with stay as they are when the hub's truth
moves here; the season page's banner says whose scores it shows. Rescore on
that page works them out again with this computer's truth, and the season
page does so by itself only when this app's scoring rule is newer than the
bundle's, or when the bundle's scores are missing, empty or unreadable.
Either way the scores it came with are kept beside the new ones, in
`scores.exported.json`, and `imported.json` records the day
(`scored_here_utc`). A run archived on this computer still follows its
truth, as the live season does.

From the command line:

    flubnf retro export 2025-26 [--archive <stamp>] [--out DIR]
    flubnf retro import <FILE>.flubnf-replay.zip [--replace]

`flubnf retro <season>` still starts a replay; `export` and `import` are
its subcommands (`--root` points either at another retro root).
Keep a retro root on one machine: two computers that share one over a
network can see a partial import.

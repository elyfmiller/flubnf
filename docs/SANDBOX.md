# The Sandbox: a model of your own, fitted

The Sandbox tab fits a model you write with the same Liu-West filter the
console forecasts with, in its own folder (`sandbox/`, never under version
control). Nothing in it reaches the runs ledger, the retrospectives or a
submission. This page takes a new student from nothing to a fitted model
of their own; the page itself carries the short version under **How the
Sandbox works**.

The Sandbox stays in the checkout's `sandbox/` folder: FLUBNF_STATE_DIR,
which moves the console's state folder, does not move it.

**What it needs.** A fit uses the particle filter engine, so the engine
must be installed (the first open of FluBNF installs it, and says "public
engine ready"), and
Perl must be on the computer, for BioNetGen's BNG2.pl: macOS and Linux
have it. On Windows it must be a Windows Perl (the perl in Git's Unix
tools does not count), and FluBNF.bat installs its own when there is
none, with no administrator; a Perl installed while the console is open
is used by the next fit, with no restart. When something is missing, the model's page
says **This computer cannot fit yet** above the editor: the notice names
the first thing to fix (the engine, then its Python, then Perl, then
BNG2.pl), and its "?" says what to do and lists anything else missing. Without the engine you can still write, Check and simulate
a model. Without Perl, Check still reads the three files, but cannot
build the network or set the model's counts beside the data, and
Simulate data cannot run.

## 1. Start from something that fits

New model, Start from:

| Start | What it is | Use it when |
|---|---|---|
| SEIHR template | SEIR plus hospital admissions; every pathogen and population value marked `# EDIT` | a new respiratory pathogen (COVID-19, RSV, ...) |
| SIR example, SEIR example | the smallest epidemics, counted as reported cases | learning the file format |
| SIHRS compartment example | the production influenza model for one synthetic state, with seasonal forcing | seasonal influenza |
| Kinetics example | A to B, not an epidemic | any count that is the increment of something |
| Blank skeleton | one conversion, three fitted values | writing from scratch |
| Oracle SIHRS filter | the production model, priors and data for one jurisdiction and week | comparing with production (the hub location start needs the hub: Update data on the Data tab first) |
| Oracle SIHRS template, for replays | the production model and priors with the per-state values kept as placeholders (`{{POP}}`, `{{I0FRAC}}`, ...), and one hub location's data as of a week | a variant of the production model to register and replay |

Every example's `data.exp` was simulated from the model itself at the
values written in its `model.bngl`, with negative-binomial noise, and its
first comment says which values a fit should find. Run one unchanged
first: the fit should find those values.

## 2. The three files

**model.bngl** is the model in BNGL. Time is in weeks and every rate is
per week (a period of d days is the rate 7/d).

- A parameter whose name ends in `__FREE` is **fitted**. The filter draws
  it from its line in `priors.conf`; the value written in `model.bngl` is
  used only by Check and Simulate data. Every other parameter is fixed.
  The name before `__FREE` is yours (`beta__FREE`, `Rzero__FREE`); the
  suffix is in capitals, and a new or renamed one needs its own line in
  `priors.conf` (Check names a missing one). `r__FREE` is the one reserved
  name: the dispersion of the counts, which every model fits.
- The observed count must be the weekly **increment** of an accumulator:
  a species no rule consumes, added to by a rule such as
  `I() -> I() + Hadm()  rho*gamma` (it counts each admission without
  moving anyone). A function scales it to what is reported,
  `Hobs() = mult__FREE*H_Cum`. A reporting scale never enters a rule.
- The model starts one week before the data row numbered 0, and the seed
  species are the population then. Number the first row of data.exp 0, so
  the seeds are the population one week before it; a first row at t = 9
  means the model runs ten weeks before the first count. N and the
  starting infected set the size of the first weeks' counts. This holds on
  both engines. BNGL's own clock, `time()`, does not: the public engine
  starts it at 0 where the private one starts it at -1, so a model that
  calls `time()` runs on the private engine only, and Check warns of it on
  the public engine. A model that needs a clock keeps it in a counter
  species, as the SIHRS example does (`counter() 0`, `0 -> counter() 1`,
  `Molecules t counter()`): it starts with the run on both engines.
- The simulate action must name a suffix (`suffix=>"seir"`); the engine
  matches the data file by it.

**data.exp** is a header line starting with `#` (such as
`# time H_weekly`, one name per column), then one row per week: the time
in weeks and the count for the week ending then. A missing week is a gap in the
time column, never a renumbered row.

**priors.conf** has one line per fitted parameter,
`uniform_var = name low high`: `uniform_var = Reff__FREE 0.8 3.0` draws
evenly between the numbers, `loguniform_var = mult__FREE 0.2 5.0` evenly
on a log scale (for a value that could be 0.2 or 5). A `pf_` line sets an
engine key: `pf_cumulative_observable = Hobs` names the output whose
weekly increment is the count. Keep each range to values you
find plausible: particles drawn where the data rule them out are wasted.

## 3. Check, then run

**Check** reads the editor text without fitting. Problems are what would
stop a run (a `__FREE` parameter without a prior line counts, as does a
prior line without `=`); "Worth a look" lists what may run but not as
meant, and with no problems it is the headline, never under a green
one. When this computer cannot fit yet, Check says so on its own line,
apart from the model; so does a BNG2.pl that stops before it reads the
model, which no edit of the model fixes. It also
runs the model once at its written values and sets its weekly counts
beside the data: if the two differ tenfold, N, the starting state or the
reporting scale is off, and the fit will start far from the data. No
problems means the model can run, not that it fits.

A model that keeps placeholders (the Oracle SIHRS template's `{{POP}}`,
`{{I0FRAC}}`, ...) is filled for the Sandbox, never in its files. Check,
Save and run and Simulate data use the population of the location
data.exp was last loaded for and the starting infected fraction pinned
from its counts, as a replay does for each location and week; the
diagrams use sample values. Load a location first. Set N is not offered.
Check then says whether it is **Ready for replays**, each finding with
its code, and offers **Register**: it saves the editor text and freezes
model.bngl and priors.conf as the next version of the name (`beta2@1`);
identical files name the version that holds them, and any edit, a
comment too, is a new one. A new version opens the Sandbox page at its
Experiments card, the new version picked.

**Save and run** fits the saved files. The full fit (10,000 particles,
the production setting) gives the estimates, in seconds to minutes; with
a quick check (200 particles) the ranges are rough: it shows that the
model runs. **Jitter** is how far each fitted value is nudged between
weeks (the Liu-West kernel scale), so the particles stay varied: 0.15 in
production, 0.2 to 0.3 for a fit that collapses. The same **Seed** and
files repeat a fit exactly on the same engine (the two engines draw their
random numbers differently); another seed shows how much it varies by
chance. A run that cannot start says **Not started** and why,
with what to do in its "?"; a run the engine refuses shows as failed,
with the engine's reason under Results.

The clock beside Particles says how long the fit should take. Until a
fit has finished on this computer it gives a span (about 0:40 to 2:00);
after that, one time scaled by how long this computer's last fit took.
While a fit runs, Results counts its time against that estimate, Save
and run reads **Fitting** with the same count and stays off until the
fit ends, and Stop is always safe.

## 4. Read the result

The first line of Results, right under its heading, grades the
sampling: whether the particles stayed varied (its one-line reason
under it gives the lowest effective sample size, ESS: how many particles
carry the weight; What to try sits in a fold below it). It
says nothing about how well the model follows the data, which is yours
to judge from the plot.

- **Sampling looks healthy**: the particles stayed varied at every week.
- **Quick check: the model runs**: a run under 10,000 particles that
  sampled well; the ranges are rough, and the full fit, one click away,
  gives the estimates.
- **Sampling thinned out**: they thinned out at some week; ranges may be
  too narrow.
- **Sampling collapsed**: nearly every particle became a copy of one or
  a few parameter sets, so the table shows one value where a range
  should be (5%, median and 95% equal). Run the full fit; if it
  collapsed at the first data row, Check the scale; raise Jitter to 0.2
  or 0.3; narrow a prior much wider than plausible.

The table gives each fitted value's median and 5 to 95% range. Engine
messages keep the engine's own words.

## 5. Your own data

In the data.exp tab, **Load data** fills it from the FluSight hub (one
jurisdiction, settled or as a past date saw it; Update data on the Data
tab brings the hub first), from a stored dataset, or from a CSV you
upload (`date,target_group,value[,population]`). A CSV of a date and one
count column (`week_ending,cases`, any name for the count) needs no group
column: it loads as one series named after the file. Then set
N and the starting state to match the population and the first weeks.

**Simulate data from the model** replaces data.exp with counts drawn from
the model at its written values over the same weeks. Fitting those first
tests a new model and its priors on values you know, before real data.

## 6. Compare, keep, share

Edit and run again, or Duplicate the model under Manage to keep both
versions. Every run keeps its own copy of the three files. **Compare
with** draws another run's band dashed over this one, sets the parameter
tables side by side, and lists every change between the two. **Download
run** is a zip of the inputs, the engine's outputs and `summary.csv` (the
weekly quantiles); **Download model** zips the three files to share.

## 7. Experiments

An experiment replays one model over one season of the FluSight hub at
a preset size, and compares it with the shipped replay of that season on
the cells both scored. The **Experiments** card on the Sandbox page
holds its four choices:

| Choice | What it is |
|---|---|
| Model | a shipped model, each saying what it is (`sihrs · the Oracle SIHRS, as shipped`, `sihrs-2strain · influenza A and B (research)`, `sihrs-natg · with a national-growth factor (research)`), or a version you registered (`beta2@1`); a version whose files changed since Register is listed and cannot be picked. `sihrs-2strain` runs on the private engine only: on the public engine it is listed as `private engine only` and cannot be picked, unless an experiment of it is already complete (Start then opens its page) |
| Season | the seasons here, newest first, each saying whether a shipped replay of it is here to compare with: `shipped replay here` (every size, with the Oracle step on or off), `part of a shipped replay here` (only some of them), or `nothing to compare with`. Picked first: the newest season whose own replay here is the shipped one (an archived replay does not count), else the newest |
| Size | smoke: 2 locations, 2 weeks; pilot: 10 locations, every other week; full: every location and week, as shipped. Each says about how long it takes for the picked season (`about 14 to 56 min`), from the engine's cost model, as the Forecast and Retrospective forms say it; `here` when it rests on this computer's earlier replays, and in a student's folder on the runner computer, `on the runner` |
| Oracle step | on for `sihrs`, off (the Liu-West filter alone) for any other model, unless you change it |

The four choices name the experiment and its folder,
`sandbox/experiments/<name>[-v<n>]_<season>_<size>[_oracle]/`
(`beta2-v1_2024-25_pilot`). **Start** takes the engine: while an
experiment replays, the weekly forecast, a Retrospective replay, a
dataset replay and a Sandbox fit are each refused until it ends (stop it
first), and an experiment is refused while any of them runs. A start that cannot go ahead says **Not started** and why,
each finding with its code (`MACHINE` when this computer is busy or has
no particle-filter engine). Without the engine, the Sandbox page says so
at the top before you start, and Start is off, except for an
experiment that is already complete: Start then opens its page.

**Stop**, on the experiment's page, finishes the fits in flight; the
weeks finished are kept. **Resume** is Start with the same four choices:
the same folder, the stored weeks skipped, the failed ones tried again.
It runs only on the engine and the build the experiment began on;
otherwise it is refused, and the reason names the switch back. A complete
experiment fits nothing more. **Delete** removes its folder;
the registered model stays in the library.

The page, `/sandbox/experiments/<id>`, shows the weeks stored while it
replays, the week under way and about how long is left. When the replay
stops or ends, `summary.json` is scored, off the engine: both sides
against one truth and one FluSight baseline, as sums over the
cells both scored (never ratios). The scores give relWIS, log relWIS and
the 50, 80 and 95% coverage of this model and of the shipped replay (the
Oracle SIHRS with the step on, the Liu-West filter alone with it off),
and this model's summed WIS over the shipped replay's. With the step off,
the filter comes from a shipped replay that ran without the Oracle step
when there is one holding as many of the weeks, else from the quantiles
stored by a replay that ran with it; "What ran" says which. To make one, give
it an archived run's folder, so the season's own replay stays where it is:
`flubnf retro 2024-25 --oracle none --national --root
app/state/retro/2024-25__archived_20261230T000000Z` (US included, as the
shipped replays have it; the stamp is yours to choose). A summary keeps the
replay it was first compared with: to compare with a newer one, delete the
experiment and start it again. The output floor is not the same when the
filter comes from a replay with the step, nor in a replay stored before
2026-09-25, and the page then says that small counts are not compared like
for like. When the two ran
on different engines the page says so, "Compared across engines". The
shipped replays were made on the private engine, so an experiment on the
public engine carries that note until they are remade on it. US stays apart
from the pooled figures and is compared only when both US forecasts are
of the same kind. Folds give the figures by location, by week and by
horizon, the fits that had no forecast, and what ran. A page view scores
again when the truth moved, weeks were stored, or the shipped replay
compared with moved.

For scripts: each action here is a `flubnf model` or `flubnf experiment`
command with `--json` ([CONTRIBUTING.md](CONTRIBUTING.md), section 2),
and its route answers the same JSON with `Accept: application/json`.
The start takes the four fields and no other: a field the page lacks is
refused (`FIELD_UNKNOWN`).

### On the students' Mac Studio

Each student's clone sits at `~/Students/<name>` there, and its
`sandbox/` folder is that student's. In that console **Start** and
**Resume** queue the experiment instead of running it: the same four
choices, and a notice saying **Queued**, its place in line, about how
long it runs (a first estimate until an experiment of that size has
finished on that computer), the disk it needs and keeps, and the shipped
replay it will be compared with. Nothing runs in the student's console.

**The runner.** `flubnf runner`, which Ely starts from the main install
in a Terminal of the lab account, works the queue with the engine that
install records (the public engine, the default, when it records none),
and refuses to start from a Terminal whose `FLUBNF_ENGINE` names the
other engine; closing that Terminal stops it as Ctrl-C does, and started
under `nohup` it keeps going. Its
first start makes `~/Students/.runner`, the folder that tells the
students' consoles to queue (until then a student's Start runs on that
computer as it would anywhere), so Ely starts it once before the
students use their clones. It works the queue first in, first out, one
experiment at a time, each in a fresh process that reads and writes only
that student's folder. It holds the queue, and says why, while its
install is not a clean `main`, the particle-filter engine is missing or
out of date, or a Retrospective replay runs on that computer (a Sandbox
fit does not hold it). The runner starts itself again after each update
of the install, between jobs. When the update changes the engine the
install runs, it stops there instead and says why, so jobs begun on the
other engine are not refused one by one; started again by hand, it goes
on with the new engine. Every job runs on the engine the runner started
with, which the runner hands to it: switching the install to the other
engine while the runner runs changes no job's engine until the runner
starts again. It checks the folder before every week, so a
link, a pipe or an unexpected file stops the job with its reason. A week
interrupted by a stop or a limit is fitted again from its start. The
runner alone scores the summary there, against the shipped replays of
its own install: Ely exports each season's replay again (a bundle now
carries each week's `oracle.json`) and imports it on the Mac Studio, so
that experiments there have their reference with the Oracle step on or
off.

**Lean weeks.** Once a week is stored and its quantiles are checked to
equal what its forecasting samples give, the samples are dropped; a
failed week is removed whole. A full experiment keeps about 75 MB rather
than about 1.6 GB, and its page reads as before.

**The floor and the limits.** FluBNF keeps 20 GB free on that disk: an
experiment that would leave less is not queued, waits when it is next,
and is stopped if the disk falls below it while it runs. Each size has a
limit on time, memory and folder size. On the public engine, the
default: smoke 72 minutes, 4 GB and 512 MB; pilot 4.8 hours, 16 GB and
1 GB; full 38.4 hours, 32 GB and 10 GB. On the private engine, the
fallback, the times are 30 minutes, 2 hours and 16 hours: the public
engine's are 2.4 times as long, as its estimates are. The memory is at
most half the computer's. At a limit the runner stops
the experiment, keeps its finished weeks and says why on its page;
Resume queues it again.

**Where the queue shows.** The experiment's row shows its state (`queued ·
2nd in line`, `queued · runner not running`, or `refused by the runner`).
Its page marks the title only for `queued · runner not running`: a place
in line is said by the card and a refusal by the alert. While it waits
the page's card reads **Queued** with
one line (`Queued · 2nd in line · starts in about 1:05:00 · runs about
10:32 · needs about 173.8 MB of disk`) and **Stop**, which takes it out
of the queue. A student sees only their own experiments. On that
computer's main console, Storage lists every student's experiments by
folder, outside the total; Delete removes one, and takes a queued one
out of the queue. That console's own experiment Start waits while the
runner replays.

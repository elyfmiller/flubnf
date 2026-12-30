# UI kit: explaining the console without paragraphs

A page of the console should read as headings, labels, values and controls, with a mark only where something needs the reader's eye: a warning, a failure, work under way. Everything else is said in quiet words. The explanations still matter, so they move into the interface: a "?" beside the thing it explains, a status in a word, a unit beside a number, an empty state with one action. This page is the kit that does it, the rules for choosing a component, and the conventions for a tab's own styles.

The kit is three files, shared by every tab:

| File | Holds |
|---|---|
| `app/ui/templates/_tips.html` | the Jinja macros: `{% import "_tips.html" as tips %}` |
| `app/ui/static/ui-kit.css` | their styles, linked by `base.html` right after `nau.css`; every class starts `uk-` |
| `app/ui/static/tips.js` | tooltip and toggletip behavior, and `window.FluBNFUI` for page scripts |

A tab uses the kit as it is and never restyles a `uk-` class. A component a tab needs and the kit lacks starts as a class with the tab's prefix in the tab's own stylesheet, and is proposed for the kit from there.

## Deciding what to do with a sentence

Every loose explanatory sentence (a `p.hint` under a heading, a `.sub` line, a sentence in a table cell, a paragraph above a form, a legend written out in words) gets one decision:

| Decision | When | With |
|---|---|---|
| **MOVE** | the text explains something the reader may want to know | a "?" beside the thing: `tips.tip`, `tips.label`, `tips.heading`; a `tips.toggletip` when it holds links, a list or several lines |
| **REPLACE** | a UI element can say it without prose | `tips.badge` for a status (a mark where it asks something of the reader, quiet words where it does not: "Before adding a mark"), `tips.stat` for a number and its unit, `tips.legend` for colors, `tips.empty` for "nothing here yet", `tips.reason_button` for "why is this off", `tips.stepper` for a sequence, `tips.meta` for a line of facts, a placeholder or a unit affix for a field |
| **KEEP** | the user must act on it now: an error, a warning, a blocking problem, a due date | `tips.alert`, one short line, the details in its tip |
| **DELETE** | it repeats what the page already shows, in a sentence or in a mark | nothing |

The target is at most one short visible line of prose per card, and usually none.

When text moves, every fact, number and rule in it moves word for word: a tip can hold rich text (a call block), so nothing the text said is lost. Ids, names, `data-*` hooks, form field names and anything a script or a test reads stay as they are. The tests read the templates as text: search `app/tests` and `tests` for a sentence before changing it, and change a test only where it pins wording you deliberately changed.

## Before adding a control

Ely, 2026-10-29: the console is already close to too much to take in,
and the shipped models' settings most of all. A tool that can change
everything is hard to steer, so every new choice has to earn its place.

- **Presets, not settings.** Offer a few named choices that set many
  values together, such as an experiment's size (smoke, pilot, full),
  rather than a field for each value.
- **Existing places first.** New work goes into the tabs that exist, as
  one button where one will do. A new tab needs Ely's yes.
- **Nothing added to the shipped models' forms.** A change may hide or
  remove a setting there, with Ely's yes, but never adds one.
- **Defaults carry the rest.** A file format has as few required fields
  as it can, and leaves a value out when it is the default.
- **The commands mirror the pages.** A `flubnf` command takes no setting
  that its page lacks (output formats such as `--json` aside).
- **Count what a change adds.** Every change lists the controls, fields,
  tabs and options it adds, with the reason for each, and looks for one
  to take away.

## Before adding a mark

A mark is a badge, a tag or a name chip. A page with a mark on every
line has none that stands out, so a mark has to earn its place as a
control does. Ask these of each one, in this order:

- **Never repeat the neighbor.** If the heading, alert, progress bar,
  value, option or sentence right beside it already says the same thing,
  leave the mark out: "running" beside a card headed "Running", the same
  mark on every row under a heading that carries it. The reader must
  lose no fact, and a mark that is the only text naming a state stays.
- **A normal state is said quietly.** A state that asks nothing of the
  reader (ok, done, a count, a kind) is `ok`, `info` or `neutral`: the
  word alone, muted. A warning that asks nothing where it stands
  ("modified settings" in a list that only catalogues runs) is passed as
  `neutral`, with the same words.
- **A date is a fact, not a mark.** A deadline, a closing date or a count
  goes in the line of words about its subject ("FluSight round 2026-12-26
  · closed Wed 2026-12-23"), once on the page.
- **One mark per fact.** A real warning, a failure or work under way
  (`warn`, `error`, `pending`) is the one thing to notice on its heading,
  row or line, and it is said once, where the reader acts on it. A status
  slot that a page script updates keeps its element and its id in every
  state.

A mark is set in the line like text, with no outline, fill or pill:
only something that can be pressed has an outline.

## Components

Each macro whose explainer can be rich text (links, bold, line breaks) takes it as a call block, as `tip` always has:

```jinja
{% call tips.badge("warn", "incomplete", id=id) %}The run that wrote this file
did not finish complete: it did not finish ok, or it dropped a location from
this file or recorded an error for it.{% endcall %}
```

A plain string argument is escaped; markup built in the template (`{% set t %}...{% endset %}`) or passed from Python as `Markup` is not. Ids belong to the caller and must be unique on the page: a tip's box is `tip-<id>`, a toggletip's panel `tt-<id>`.

### Tip: `tips.tip(id, label, text="", gloss="")`

The "?" button beside a setting, a heading or a value. The tooltip shows on hover, on keyboard focus and on click or tap; Escape and a click outside it hide it, whichever of the three showed it, and it stays hidden until the pointer or focus comes back. The button is named "About <label>" and described by the tooltip, so a screen reader reads the explanation on focus. Use it for a sentence or two of plain explanation. A tooltip holds no controls, so an explanation with links is a toggletip; its one exception is the glossary link below.

The box is the card's own surface with a border and a shadow, opaque in every theme, in high contrast and under forced colors, with no fade. `FluBNFUI.place` sets it under its button, or above when the space under it would cover a form control (the field a label's "?" explains, a drop zone) and above fits, always inside the window.

`gloss` is the key of a Methods Glossary entry (`id="g-<key>"` on the Glossary card; `app/core/glossary.py` KEYS, which refuses an unknown key) when the explainer's subject is that word. The explainer then ends with "More in the glossary", a link to the entry, on a line of its own; Tab moves from the "?" into it while the tip shows, and a pointer crosses to it over a bridge that keeps the box shown. Every macro below that draws a "?" or an "i" takes `gloss` too. The link is the console's alone: the weekly report renders the kit without the `glossary_href` global and gets none, and the season page passes no key when exported, so a saved copy holds no link it cannot follow.

```jinja
{{ tips.tip("archive", "the archive", "Each dot is one week's snapshot as the runs fit it.", gloss="vintage") }}
```

### Glossary links: `tips.term(key, text)` and `tips.gloss_end(gloss, cls="")`

`term` is one glossary word inside a rich explainer, linked to its entry: a toggletip that defines several words links each where it defines it, instead of one "More in the glossary" line. Outside the console (no `glossary_href`) it is the word alone. `gloss_end` is the "More in the glossary" line the macros' `gloss` key adds; a template calls it only for an explainer it builds itself.

```jinja
<span class="uk-tt-line"><b>{{ tips.term("reference-date", "Reference date") }}:</b> the anchor week plus 7 days.</span>
```

### Field hint: `tips.label(text, id, tiptext, for_="", gloss="")`

A form label with its "?" on the same line. A hint under a field (`<p class="hint">` after an input) becomes the label's tip. Short format hints that help while typing ("YYYY-MM-DD", "model name") belong in the field's `placeholder`; a unit belongs beside the field:

```jinja
{{ tips.label("Shard width", "rt-width", "Parallel runners; the default suits this machine.", for_="rt-width-in") }}
<span class="uk-affix"><input type="number" id="rt-width-in" name="width"><span>runners</span></span>
```

### Heading: `tips.heading(text, id="", tiptext="", level=2, after="", aside="", cls="", rich=False, tip_label="", gloss="")`

A section title with its explainer beside it. It replaces the subtext line under a card's `h2`. The "?" sits after the heading element, not inside it, so the heading's accessible name is the title alone. `after` is markup after the tip (a badge, a count); `aside` is markup pushed to the right edge (an action). `rich=True` makes the explainer a toggletip. The heading gets `id="h-<id>"`. At `level=3` it is a sub-heading inside a card, drawn at one size on every tab; a tab's `cls` sets its spacing only.

```jinja
{{ tips.heading("Runs", "sb-runs", after=tips.badge("neutral", runs | length ~ " runs")) }}
```

Inside a `<summary>` (whose content may not hold a `<div>`), keep the plain `<h2>` and put `tips.tip` after it.

### Toggletip: `tips.toggletip(id, label, text="", title="", gloss="")`

An "i" button that opens a panel on click (Enter or Space from the keyboard) and keeps it open: for explanations too long or too rich for a tooltip, with links, lists or several lines. The button carries `aria-expanded` and `aria-controls`; the panel is ordinary content (never `role="tooltip"`), so Tab moves from the button into its links. Escape, a click outside or focus leaving it closes it, and Escape returns focus to the button; an Escape that closes a panel or hides a tip goes no further, so the menu around it stays open until a second Escape. The panel is placed as a tooltip is (`FluBNFUI.place`); one taller than the window scrolls inside itself, kept in view. Without script the panel shows, in the flow under its button (so a card never clips it), while focus is inside the toggletip. Put one line per `<span class="uk-tt-line">`; a list needs the toggletip outside any `<p>` (a `<ul>` closes an open `<p>`).

```jinja
{% call tips.toggletip("out-files", "these files", title="Submission files") %}
 <span class="uk-tt-line">Each model's file is named &lt;reference date&gt;-&lt;team&gt;-&lt;model&gt;.csv.</span>
 <span class="uk-tt-line">Rules: <a href="/methods#policies">Methods</a>.</span>
{% endcall %}
```

### Badge: `tips.badge(state, text, tiptext="", id="", icon_name="", gloss="")`

A status, set in the line like text with no outline, fill or pill. `state` is `ok`, `warn`, `error`, `info`, `neutral` or `pending`. A state that asks something of the reader (`warn`, `error`) or is under way (`pending`) is its icon and its word in the state's color, never color alone: each has its own icon shape (triangle, octagon, clock), so the three differ in the color-vision mode and in grayscale too. A state that asks nothing (`ok`, `info`, `neutral`) is the word alone, muted, with no icon: a confirmation, a count, a kind. The markup is the same for every state (the icon is in it and `ui-kit.css` hides it for the quiet three), so a script can turn one state into another; `icon_name` picks another icon for a state that shows one. With a tip, the "?" follows the badge, the two held together in one `uk-badge-pair` so a wrapping line never leaves the "?" on its own. Two marks side by side stand apart as the facts of a row do. A badge inside a link has its word underlined, since no outline says it can be pressed. A badge brings no ground of its own: on a filled surface (an alert, a tooltip, the chosen side of a switch) it takes that surface's text color, and a new filled surface that holds one states the same beside its own rule. It replaces status sentences ("the hub clone is up to date") and `.pill` spans that carry a state. A page script updates one in place with `FluBNFUI.setBadge(el, state, text)`.

```jinja
{{ tips.badge("neutral", runs | length ~ " runs") }}
{{ tips.badge("warn", "modified settings", id="rs-knobs") }}
```

### Alert: `tips.alert(kind, text, title="", tiptext="", id="", action="", live=none, hidden=False, tip_label="", cls="", gloss="")`

A line the user must act on now: a failure, a blocking problem, a deadline. `kind` is `error`, `warn`, `info` or `ok`. One short line; the explanation goes in its tip; an `action` (a link or a button, as markup) sits at the right. An error is announced as an alert, the other kinds politely (`role="status"`); `live=""` silences a line that is present from the first paint and is not news. It replaces multi-sentence `.banner` paragraphs and `p.warn` lines. `base.html` shows the update notice and the server's notices (the flash) this way. `hidden=True` renders it hidden for a page script to show (`el.hidden = false`); the kit keeps `[hidden]` hidden. The "?" is named from the title (or the line) in lower case; `tip_label` names it where that would read wrong (a long warning). `cls="uk-alert--two-line"` keeps the icon by the title when a second line follows it (a muted reason under the title). The flash takes its kind from the server (`shared._flash(msg, kind, detail="")`): a refusal warns, a failure is an error, a completed action is ok. Its line is one short sentence with the essential fact first ("Not deleted: a run is using this dataset."); the reason's fine print or the next step goes in `detail`, shown as its tip.

```jinja
{% call tips.alert("warn", "Quit the app fully and reopen.", title="Update pulled.", id="restart") %}
This window still runs build {{ running_sha() }}.{% endcall %}
```

### Empty state: `tips.empty(title, icon_name="folder", action="", tiptext="", id="", compact=False, hidden=False)`

What a card shows before it has content: an icon, one short title, and at most one action that fills it. It replaces "Nothing here yet. Run a forecast first." paragraphs. `compact=True` is a single line for a list inside a card ("No workroots on disk"). `hidden=True` renders it hidden, as for an alert.

```jinja
{{ tips.empty("No forecasts yet", "clock", action='<a class="btn gold" href="/forecast">Run a forecast</a>' | safe) }}
```

### Stats: `tips.stats(cls="", label="")` and `tips.stat(label, value, unit="", tiptext="", id="", state="", after="", tip_label="", gloss="", anchor="")`

Labelled values. A sentence that strings facts together ("212 vintages, newest week 2026-09-20, 1,234 rows") becomes one stat per fact, each with its label, its unit and, where needed, its tip. `stats` is the definition list and takes the stats in a call block. `cls` picks the layout: tiles that wrap (default), `uk-stats--kv` (labels left, values right, one row per fact) or `uk-stats--row` (one compact line). `state` colors the value (`ok`, `warn`, `error`); say the state in a word too, with a badge in `after`. A value that is itself a badge reads as a value: in the ink when its state is quiet, behind its icon in the state's color when it is not. `id` lands on the value, for a script that updates it; `anchor` lands on the label, for a link to scroll to (the Methods Glossary's entries, `g-<key>`: a `uk-stats--kv` row draws no box of its own). The "?" is named from the label in lower case; `tip_label` names it where that would read wrong ("relWIS").

```jinja
{% call tips.stats("uk-stats--kv") %}
 {{ tips.stat("Data through", live_week, after=tips.badge("neutral", "not archived")) }}
 {{ tips.stat("Vintages", n_vintages, "weeks", "Each archived week's snapshot.", id="dt-nv") }}
{% endcall %}
```

### Reason button: `tips.reason_button(text, id, reason, off=True, cls="", type="", name="", value="", data={}, attrs="", label="")`

A control that is off for a reason. The button is disabled and described by a "?" that states why, instead of a sentence beside it; the "?" takes focus where the disabled button cannot. Hovering the disabled button shows the reason too, and a click or tap on it leaves the reason up. `off=False` renders it enabled with the "?" hidden, for a script that switches it: `FluBNFUI.setReason(button, reason)` disables it with that reason, `FluBNFUI.setReason(button, null)` enables it. `data` becomes `data-*` attributes (`{"guard": "console-run"}`); `attrs` is raw markup for anything else.

```jinja
{{ tips.reason_button("Apply the Oracle step", "sb-oracle-why", oracle_gate.reason,
                      off=not oracle_gate.ok, cls="gold") }}
```

### Stepper: `tips.stepper(steps, current=0, label="Steps", id="steps", vertical=False)`

The steps of a flow as numbered marks joined by a line. `steps` is a list of dicts: `label`, and optionally `href`, `tip`, `tip_label` (names the "?" where the label alone would repeat a nav link's name: "the Data step"), `meta` (a short visible caption, used sparingly) and `state` (`done`, `current`, `todo`, `error`). Without a `state`, steps follow `current` (1-based: earlier steps done, that one current); `current=0` is a plain numbered guide. Each state is spoken as well as drawn, and the current step carries `aria-current="step"`. A horizontal stepper stacks itself when its container is under 40rem, rather than wrap a step onto a row of its own; a label and its "?" never part. `vertical=True` always stacks.

```jinja
{{ tips.stepper([{"label": "Data", "href": "/data", "tip": "confirm the feed is current"},
                 {"label": "Forecast", "href": "/forecast", "tip": "pick a date, run the models"},
                 {"label": "Output", "href": "/output", "tip": "submission files and the report"}],
                vertical=True, label="Start here", id="hm-start") }}
```

### Progress: `tips.progress(label, value=none, max=100, text="", id="progress")`

A labelled bar with a readout ("3 of 10 weeks") in place of a sentence about progress. `value=none` is work without an honest denominator: the bar slides (and holds still under reduced motion).

```jinja
{{ tips.progress("Replay", s.done, s.total, s.done ~ " of " ~ s.total ~ " weeks", id="rt-prog-" ~ s.name) }}
```

### Legend: `tips.legend(items, label="Legend", id="")`

Chart legend chips, a swatch and a word each, instead of a sentence that names colors ("the dotted ink line is what was later reported"). Items are `(color, text)`, `(color, text, shape)` or dicts `{color, text, shape, tip}`. `color` is a token (`var(--gold)`) or a palette value the server passes; `shape` is `box` (default), `line`, `dash`, `dotted`, `point`, `ring` or `band`, so a line style can be named without color.

```jinja
{{ tips.legend([("var(--gold)", "Oracle SIHRS", "line"), ("var(--official)", "FluSight ensemble", "dash"),
                {"color": "var(--ink)", "text": "reported later", "shape": "dotted",
                 "tip": "What was later reported, from the newest archived data."}], id="fc-lg") }}
```

### Fold: `tips.fold(summary, id="", open=False, after="", cls="", remember=False)`

Progressive disclosure for detail the reader asks for: a closed fold whose summary says what is inside ("3 missing locations", "Hub clone details") and a list in the body (a call block). `after` is markup in the summary (a badge). It replaces lists printed under a row, and paragraphs of caveats that a tip would make too long.

A page states its outcome in plain words on the line above a fold, and puts the operator detail behind it (commits and origin, engine builds, shard widths, runners, host names, process ids, workroots). Anything that changes what a reader concludes stays outside the fold, or on the fold's own line as a badge in `after`.

`open=True` is the page asking for the fold open (something inside needs a look). `remember=True`, with an `id`, keeps each reader's own choice in their browser: `tips.js` stores `fold:<id>` in localStorage when the reader opens or closes it, and opens it again on the next visit; a fold the page asks open stays open. A link to something inside a closed fold opens it, on load and on a hash change, without counting as the reader's choice. Storage that is off or throws leaves the fold as the page drew it, and without script it is a plain `<details>`.

```jinja
{% call tips.fold(c.missing | length ~ " missing", id="cov-" ~ loop.index) %}
<ul>{% for loc, why in c.missing %}<li><b>{{ loc }}</b>: {{ why }}</li>{% endfor %}</ul>
{% endcall %}
{{ tips.alert("ok", "No new flu data since Nov 21: you are up to date", id="hub-outcome-line", live="") }}
{% call tips.fold("Hub clone details", id="hub-clone-fold", remember=True) %}...{% endcall %}
```

### Meta row: `tips.meta(items, label="")`

A row of facts, each an icon and a value, instead of a "run 2026-09-20 · on dataset X · 5.4 MB" sentence. Items are `(icon, text)`, `(icon, text, label)`, `(icon, text, label, said)` or plain text; `label` is spoken before the text where the icon alone names the fact, and a true `said` keeps the fact from screen readers (`aria-hidden`) where the row already says it to them, as a Storage workroot row's link carries the run's start.

```jinja
{{ tips.meta([("calendar", w.when, "Run"), ("folder", w.size_h, "Size"), ("clock", r.elapsed_s | hms, "Wall time")]) }}
```

### Tag: `tips.tag(text, cls="")`

A kind or a unit in a word ("Mechanistic", "relWIS", "population"): plain muted text with no outline and no icon, because it states no status. A status is a badge; a count beside a heading is a neutral badge ("3 entries"), which reads the same.

```jinja
{{ tips.heading("Export files", "run-ds-exports", after=tips.tag("hubverse CSV, not submitted")) }}
```

### Name chip: `tips.namechip(text, id, tiptext="", tip_label="", gloss="")`

The short name of the formula or figure beside it: an equation's caption, as plain muted words with no outline (the macro keeps the name "chip"). Put the formula and its chip in a `<p class="uk-figline">`, a centered line under a figure (it also centers a badge about the figure, such as the caption badge that carries a figure's illustrative values). The equation's note sits in plain sight on the line under it, a `<p class="eqnote md-eqnote">`, not behind a "?" (`diagrams.html`'s `_eq`). A chip with no `tiptext` has no "?"; give it one only for a reading that has no line of its own.

```jinja
<p class="uk-figline"><span class="math">...</span>
 {{ tips.namechip("Seasonal forcing", "dg-eq-forcing") }}</p>
<p class="eqnote md-eqnote">The curve the filter bends each week.</p>
```

### Run name: `tips.runname(n, href="", when=True, round=True, id="", cls="")`

The one way a page names a run: the data it read and the weeks it forecasts ("Data through Nov 21 · forecasts for weeks ending Nov 28 to Dec 19"), from `shared._run_name` (`app/core/run_label.py`), never a bare forecast or reference date. A run whose forecasts use no week as new as the data's newest (weeks dropped, or set aside everywhere) says both: "Data through Nov 14 (file through Nov 21)". With `href` the words link to the run. Under them, on a quieter line, a FluSight hub run's round ("FluSight round 2026-11-28") and the run's start ("run 11-25 22:12:51"), so runs of one week read apart; a link also carries the start in hidden words (`uk-sr`), so the links of one week's runs have names of their own when read out or listed, and the start seen under it is kept from screen readers (`aria-hidden`), so it is read once: `when=False` drops the start where only one run can be meant, `when="hidden"` gives the link the start in hidden words alone where the row shows it in a line of its own (a Storage workroot row's meta line), and a list that groups runs by round says the round once in the group's heading (`<p class="uk-run-sub">`) and passes `round=False`. A run on your own data never has a round. File names keep the reference date.

```jinja
{{ tips.runname(r.name, href="/runs/" ~ r.run_id) }}
```

### Segmented switch: `<div class="uk-seg" role="group" aria-label="...">`

One choice among a few, joined in one outline: the chart's view, the map's model, a horizon. The children are buttons whose `aria-pressed` says which is on (a script flips it), or links with the current choice a `<span aria-current="true">`, or, where the switch shows one of several panels and its arrow keys move among them (the Sandbox's diagram views), tabs in a `role="tablist"` whose `aria-selected` says which shows; the choice is filled as a primary button is. Keyboard focus is a ring inside the segment (the switch clips anything outside it): gold, and on the chosen segment its own text color, since the fill is that gold; every ring holds 3:1 on its segment in every theme and mode. A choice that cannot be made here is `disabled`, drawn muted, with `aria-describedby` naming the line that says why. It has no macro because its buttons are the page's own (ids, handlers); the kit only draws them.

A choice is never drawn as a rounded pill: a switch is this one, a choice that leads elsewhere is a plain link, an on/off is a checkbox, a pick among many is a select, and a fold's toggle is the fold's own row (chevron and words, with a quiet count beside them). `app/tests/test_no_pills.py` renders the pages and fails on any button, link or fold summary drawn with the pill radius.

```jinja
<div class="uk-seg" role="group" aria-label="Chart view">
 <button type="button" id="vb-mode-raw" aria-pressed="true">full series</button>
 <button type="button" id="vb-mode-season" aria-pressed="false">season over season</button>
</div>
```

### Delete: `<button class="quiet danger">`

A control that removes something for good, in a row or a heading: the danger tier's quiet form, its word and outline in `--bad` on no fill (`nau.css`). It stands apart from the row's links ("Results", "Open"), never beside one in the same style, and it opens the shared confirmation (`window.FluBNFConfirm`), whose own button is the filled `danger`. Disabled, it is drawn as any disabled control.

### Icons: `tips.icon(name, label="", cls="")` and `tips.icon_tip(id, label, name, text="", state="", gloss="")`

Inline SVG icons in the text's color, 1em square: `info`, `warning`, `error`, `check`, `clock`, `download`, `upload`, `folder`, `external`, `lock`, `calendar`, `refresh`, `dot`, `close`. An icon is decorative (`aria-hidden`) unless given a `label`, which makes it an image with that name. Its drawing attributes are on the SVG itself, so it renders without `ui-kit.css` too. `icon_tip` is a tip whose button is an icon instead of "?": a warning mark whose tooltip names what to check, a lock whose tooltip says why something is protected; `state` colors it (`ok`, `warn`, `error`, `info`, `muted`). For an icon beside text, `<span class="uk-c-warn">` (or `-ok`, `-error`, `-info`, `-muted`) colors it with the state token.

```jinja
<a class="btn" href="{{ url }}" download>{{ tips.icon("download") }} Download</a>
{{ tips.icon_tip("st-protected", "protected trees", "lock", "The sealed record and the hub clone cannot be deleted here.", state="muted") }}
```

## Page scripts: `window.FluBNFUI`

`tips.js` is loaded deferred at the end of every page, so call these from event handlers or after `DOMContentLoaded`, not while the page parses:

| Call | Does |
|---|---|
| `FluBNFUI.icon(name, label)` | an icon's markup (string) |
| `FluBNFUI.badge(state, text)` | a badge's markup (string); the text is escaped |
| `FluBNFUI.setBadge(el, state, text)` | turns an existing badge into another state and word |
| `FluBNFUI.setReason(button, reason)` | disables a reason button with that reason, or enables it (`null`) |
| `FluBNFUI.tip(id, label, text)` | a tip's markup (`tips.tip`); the text is escaped |
| `FluBNFUI.alert(kind, text, title, tip, live)` | an alert's markup (`tips.alert`); `tip` is `[id, text]` for its "?"; `live` the role (by kind when left out, `''` for none inside a live region) |
| `FluBNFUI.progress(label, value, max, text, id)` | a progress bar's markup (`tips.progress`); `value` null slides |
| `FluBNFUI.setProgress(el, value, max, text)` | moves an existing bar: a number fills it, `null` slides it, `undefined` leaves the fill; `text` is the readout |
| `FluBNFUI.esc(text)` | HTML-escapes a string |
| `FluBNFUI.place(button, popup)` | places a popup by its button, as tips and toggletips are: under it, or above when under it would cover a form control; returns `'below'` or `'above'` |

A script that fills a box with kit components builds them with these, never by copying the markup, so a change to a component reaches every page.

Static scripts stay ES5 (no arrow functions, `let`, `const` or template strings).

## Tab stylesheets

Each tab's own rules live in `app/ui/static/tabs/<tab>.css` (`home`, `data`, `forecast`, `output`, `retro`, `storage`, `models`, `methods`, `sandbox`). A page loads its tab's sheet from its `{% block head %}`, so it follows `nau.css` and `ui-kit.css`:

```jinja
{% block head %}<link rel="stylesheet" href="/static/tabs/data.css">{% endblock %}
```

A partial that renders on another tab's page (the upload box is on Data, Forecast and Retrospective) links its owner's sheet itself; a `<link>` in the body is valid and the browser loads the file once. So every rule in a tab sheet is scoped by the tab's class prefix (`hm-`, `dt-`, `fc-`, `out-`, `rt-`, `st-`, `md-`, `mt-`, `sb-`) and never styles a bare element or a kit class. A sheet a tab does not need is deleted. `nau.css` keeps the tokens, the themes and the shared layout; a tab edits it only to delete rules that only it used. A tab's own count or kind that is not a control (Forecast's locations count, a changed setting's words, the ledger's count and facts) takes the look of a quiet mark: plain words with no outline, fill or pill, in the ink where they sit beside a muted label (a changed setting's words).

Colors come only from the `nau.css` tokens (`var(--ink)`, `var(--ok)`, a `color-mix()` of two tokens; the table of tokens is under "Display settings" in [app/ui/README.md](../app/ui/README.md)), never a literal, so a rule works in every theme, in high contrast and in the color-vision mode; `app/tests/test_ui_kit.py` holds the tab sheets and the kit to that. Sizes are in `rem`, `em` and the type tokens (`--fs-label`, `--fs-hint`), so they follow the text size, which runs from 80% to 160% of the root.

## Accessibility contract

- Every tip, toggletip and reason is reachable by keyboard and named for a screen reader; Escape and a click outside close what is open. A popup is opaque in every theme and mode, and covers no form control when it has room not to.
- Status is never color alone: a mark that wears a state's color (a warning, a failure, work under way) is an icon shape and a word in that color, a quiet word uses no state color, a stepper speaks each step's state, a legend names each swatch.
- A mark has no outline: a badge, a tag and a name chip are words set in the line, and a status that is a link is underlined. Among words in a line, only what can be pressed has an outline (a button, a switch, a "?" or an "i"). A key is not a mark and keeps its box: `code`, `kbd`, a model's parameter symbols ("Fitted per state"), a tile.
- Hit targets: the "?" and "i" buttons are drawn at 1.1rem, and their clickable ring reaches 24px at the standard text size.
- Measured in `app/tests/test_ui_kit.py` in every theme, with and without high contrast and the color-vision mode: a mark's word (each state color and the muted color) on the card and on the page ground, the text a mark takes on a filled surface, an alert's text on its tint, and the current step's number hold 4.5:1; an alert's icon holds 3:1.

## Where the kit does not reach

- The weekly report (`app/core/report_v2.py`) is a standalone file that carries the kit inside it: `app/core/html_page.py` inlines nau.css's tip rules and `ui-kit.css` (`kit_css`), `tips.js` (`kit_js`), the DM Sans faces and the theme marks, and renders the `_tips.html` macros from Python (`kit_macros`). A change to any of those files makes stored reports stale, so they are rebuilt from their inputs bundle when next served.
- The season report is the season page itself (`retro_season.html` and `base.html` rendered with `export`, `app/ui/season_export.py`): every stylesheet and script the page loads, the kit included, is written into the file by `inline_static`, with fonts and marks as data URIs. Kit markup there works as on the page. The public site is a standalone page that loads neither `ui-kit.css` nor `tips.js`, so markup `app/core/runs.py`'s settings renderer writes must read without the kit. A quiet badge's icon is hidden by `ui-kit.css`, not left out of the markup, so a page without the sheet would draw it: Methods prints a status as plain "(text)" there (its `status` macro), and `app/core/site_page.py` draws a tag as muted text.
- The public site renders `methods.html`'s content block through the console's Jinja env with only `diagrams.html` imported (`app/core/site_build.py` `harvest_methods`), and reads the first `class="perf"` table of `home.html` (`harvest_placement`). Import `_tips.html` inside Methods' content block, keep that table's markup, and run `app/tests/test_site_build.py` after changing either page.

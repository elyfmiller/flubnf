/* FluBNF shared season player core (flubnf-player-v1)

   One player, two hosts: the console's season page loads it with a script
   tag (network-backed payloads); app/core/report_season.py inlines it
   verbatim into the standalone season report (embedded-JSON payloads).

   Host contract, FluBNFPlayer.init(cfg):
     weeks         required: ordered list of ISO asof dates
     getPayload    required: function(week) -> Promise of payload or null
     mode          "live" or "static" (informational)
     catalog       optional {models, officials, locations}: build the
                   controls immediately from this union; omitted, they
                   build lazily from the first payload that arrives
     us            optional {provenance, label, short_label, note,
                   fitted, fallback, fallback_note} from app/core/us_national;
                   provenance is fitted | aggregated (sum of states) |
                   officials_only. Omitted: officials only (never guessed)
     seasonOfficials optional list of officials that submitted in some week;
                   separates "no submission" from "pending". Omitted: falls
                   back to catalog.officials, then accumulates from payloads
     seasonLocations optional list of every location some week forecasts
                   (app/core/playback.season_locations): the location list
                   whichever week the page opens on, joined with
                   catalog.locations and the first payload's; every later
                   payload adds any it holds that the list lacks
     palette       optional function() -> theme colors, re-read per redraw
     payloadError  optional function(week) -> message for a failed week
     notes         optional {week: caption}: shown after the week label
                   (a data provenance line, or the placeholder for a week
                   with no published data, whose payload is null)
     noDataNote    optional: the caption that marks a week with no
                   published data (no FluSight round). Such a week has no
                   payload of its own; the player shows the settled truth
                   from the nearest stored week, no forecast, "no FluSight
                   round" in the This week cells, and the Season so far
                   figures carried over (noDataPayload)
     isCached      optional function(week) -> true when getPayload(week)
                   resolves without a wait (drives the loading hints)
     detailVisible optional function() -> false while the host shows some
                   other view (the console's outlook map); stats still
                   update on every seek either way
     onSeek        optional function(week, idx): host hook on every seek
     preload       optional function(week): host hook for the next week
     plotHeight    optional plot height in px, or a function returning
                   it (re-read per draw and on resize; default 400)
     scaleNote     optional: false leaves the scale switch's one-line
                   hint out (the console says it in its "?" tip); the
                   standalone report keeps it
     verdictIcons  optional: true follows each relWIS figure with the UI
                   kit's check or warning icon, named (the console, where
                   every other relWIS carries one); the standalone report
                   keeps the color and the cell's title
     ids           optional DOM id overrides, see DEFAULT_IDS
     initialLoc    optional location to open the forecast detail on (a
                   deep link); default US
     store         optional {get(key), set(key, value)}: the host's
                   per-season memory (guarded localStorage). The player
                   keeps the model checkboxes ('models'), the location
                   ('loc') and the time window ('window') in it
     onLoc         optional function(loc): the location changed
     onView        optional function(view): a key asked for a view, 'map'
                   or 'fc' (M and F); the host switches its views

   Keys (not while a field has focus): left and right arrows step a
   week, Home and End jump to the first and last, Space or K plays and
   pauses (Space not while a button has focus), [ and ] step the
   location, L locks the axes, M and F ask the host for a view.

   The stats table (renderStats) shows, per enabled model, "This week" and
   "Season so far": relWIS on the natural or log scale (the scale switch,
   persisted) and 50/80/95% interval coverage; the player writes its head,
   body, switch and coverage legend, so both hosts show the same table.

   Safari-safe: no lookbehind regexes, nothing asynchronous at top level.
   The payload variable is ALWAYS `pl` (a contract test checks the fields
   read against the playback API). */
(function(root){
'use strict';

var MARKER = 'FluBNF shared season player core (flubnf-player-v1)';

// the two CDC comparators always get toggles, even before any submission
var OFFICIALS = ['FluSight-baseline', 'FluSight-ensemble'];

// ------------------------------------------------------ US national

// THE three provenance states of the US national series. The host resolves
// which applies (app/core/us_national) and passes cfg.us; these labels are
// the fallback and claim the LEAST (officials only). Fitted and
// sum-of-states are different outputs, so every US label names which.
var US_PROVENANCE = {FITTED: 'fitted', AGGREGATED: 'aggregated',
                     OFFICIALS: 'officials_only'};
var US_LABELS = /*US_LABELS_JSON*/{
  "fitted": "US national (fitted)",
  "aggregated": "US national (sum of states)",
  "officials_only": "US (official models only)"
}/*END_US_LABELS_JSON*/;

// anything unrecognised, absent or malformed reads as officials only
function usProvenance(us){
  var p = us && us.provenance;
  return (p === US_PROVENANCE.FITTED || p === US_PROVENANCE.AGGREGATED)
    ? p : US_PROVENANCE.OFFICIALS;
}

// the host's resolved label when sent, else the provenance literal
function usLabel(us){
  if(us && us.label) return String(us.label);
  return US_LABELS[usProvenance(us)];
}

// mirrors app/core/us_national.is_us
function isUS(loc){
  var s = String(loc == null ? '' : loc).replace(/^\s+|\s+$/g, '')
            .toUpperCase();
  return s === 'US' || s === 'US (NATIONAL)' || s === 'UNITED STATES'
      || s === 'USA';
}

// title/legend/filename text: the US row by its provenance label
function locLabel(loc, us){
  return isUS(loc) ? usLabel(us) : String(loc);
}

// a FITTED US forecast under pf carries the Oracle step since addendum A3;
// a week stored before it kept US outside the member, so its US pf is the
// Liu-West filter alone. The week's payload says which (pl.us_step, from
// its oracle.json: playback.build_week) and only a 'filter' week gets the
// note, the host's cfg.us.pf_note_filter (sent only when fitted). A week
// that does not say, or a payload from before us_step, falls back on the
// season's note (cfg.us.pf_note), none when every week had the step. It
// applies only where the season stores the Oracle SIHRS (cfg.us.pf_oracle:
// a tree without the step already names pf for the filter). US_PF_LABEL,
// pf's legend entry
// in such a week, is us_national.PF_US_SHORT without its article (a test
// holds them equal).
var US_PF_LABEL = 'Liu-West filter without the Oracle step';
function usPfNote(us, pl){
  if(!(us && us.pf_note && us.pf_oracle)) return '';
  // null: an imported replay bundle carries no oracle.json
  if(pl && pl.us_step)
    return pl.us_step === 'filter'
      ? String(us.pf_note_filter || us.pf_note) : '';
  return us.pf_step === 'stepped' ? '' : String(us.pf_note);
}

// one location's entry in a payload map; the national row matches any US
// spelling, not just 'US'
function pickLoc(map, loc){
  if(!map) return null;
  if(map[loc] !== undefined) return map[loc];
  if(!isUS(loc)) return null;
  var ks = Object.keys(map);
  for(var i = 0; i < ks.length; i++)
    if(isUS(ks[i])) return map[ks[i]];
  return null;
}

// THE one model-name map for every surface. Python parses the marked JSON
// (app/core/report_season.py model_names), so keep it pure JSON between the
// markers. "analogue" is the Groundhog; "ensemble" is retired (stored runs
// before 2026-09-22). Hub model_ids are built in app/core/submit.py.
var MODEL_NAMES = /*MODEL_NAMES_JSON*/{
  "ensemble": "FluBNF Ensemble (retired)",
  "pf": "Oracle SIHRS",
  "pf_filter": "SIHRS (Liu-West filter)",
  "analogue": "Groundhog",
  "pf2s": "Two-strain SIHRS",
  "FluSight-ensemble": "FluSight ensemble (official)",
  "FluSight-baseline": "FluSight baseline (official)"
}/*END_MODEL_NAMES_JSON*/;

// THE one member-color map (same marked-JSON contract; Python's
// model_colors parses it), so a member wears one color everywhere. Every
// pair that can share a chart is 60+ apart under Vienot deuteranopia and
// protanopia, and pf/pf2s hold 3:1 on all eight theme grounds (audited in
// test_a11y_modes.py), so the CV-safe mode deliberately does
// NOT swap these member colors. Keep it pure JSON between the markers.
var MODEL_COLORS = /*MODEL_COLORS_JSON*/{
  "ensemble": "#34C0F0",
  "pf": "#1979FF",
  "pf_filter": "#C77100",
  "analogue": "#FFC72C",
  "pf2s": "#A66395"
}/*END_MODEL_COLORS_JSON*/;

// THE season-line palette's RED-GREEN-SAFE set (marked JSON, parsed by
// report_v2.season_colors). nau.css --season-1..6 is the normal-vision
// default; data-vision="cvd" remaps it onto --season-cvd-1..6, which equal
// this list. Charts resolve the tokens per draw and fall back here (the
// fixed-dark report). Every adjacent pair, and index 0 against both --gold
// variants, is 60+ apart under Vienot deuteranopia/protanopia and in normal
// vision; seasons color newest-first so the pair beside the gold newest
// line is the audited one. Any change here or in the nau.css tokens must
// re-clear app/tests/test_season_palette.py. Keep it pure JSON between the
// markers.
var SEASON_COLORS = /*SEASON_COLORS_JSON*/[
  "#A87300", "#3375FB", "#C9568C", "#0087AF", "#B96D36", "#8568E3"
]/*END_SEASON_COLORS_JSON*/;

// --season-N token where the page has the console stylesheet, else the
// SEASON_COLORS literal; i counts newest-first from 0 and cycles
function seasonColor(i){
  var n = SEASON_COLORS.length, k = ((i % n) + n) % n;
  try{
    var v = getComputedStyle(document.documentElement)
      .getPropertyValue('--season-' + (k + 1)).trim();
    if(v) return v;
  }catch(e){}
  return SEASON_COLORS[k];
}

// an official model absent for the WHOLE season gets a disabled toggle
// carrying this note instead of silently drawing nothing
var UNAVAIL_NOTE = ' (fetch via Update data on the Data tab)';

// an official that submitted somewhere in the season but not this week
// (outside the competition window) keeps a live toggle with this note
var WEEK_NOTE = ' (no official submission this week)';

// scale and legend are optional hosts for the stats table's scale switch
// and its coverage legend (the player fills both)
var DEFAULT_IDS = {prev: 'pb-prev', play: 'pb-play', next: 'pb-next',
  speed: 'pb-speed', scrub: 'pb-scrub', week: 'pb-week', loc: 'fd-loc',
  lock: 'fd-lock', models: 'fd-models', plot: 'fd-plot', msg: 'fd-msg',
  stats: 'pb-stats', status: 'pb-status', offhint: 'pb-offhint',
  scale: 'pb-scale', legend: 'pb-legend', window: 'fd-window'};

// the report's fixed dark kit (the console passes its CSS variables).
// `card` is the explicit chart background so a saved PNG has an opaque ground.
var DEFAULT_PALETTE = {ink: '#E9EAF4', mut: '#9AA1C4', line: '#262A45',
  card: '#151729',
  models: MODEL_COLORS,
  flusightEnsemble: '#C7CCDD'};

// showTips off: Plotly's legend hint sat over nearby controls (charts.js
// carries the same shared config)
var PCONF = {responsive: true, displaylogo: false, scrollZoom: true,
             doubleClick: 'reset', showTips: false};

// PCONF plus save-PNG options: 2x scale, filename naming location and week
function frameConf(loc, week){
  var c = {}, k;
  for(k in PCONF) c[k] = PCONF[k];
  // the modebar shows on hover only, and not at all on a phone-width
  // window, where a tap left it over the plot's title
  c.displayModeBar = narrowWindow() ? false : 'hover';
  c.toImageButtonOptions = {format: 'png', scale: 2,
    filename: ('flubnf_' + loc + '_' + week).replace(/[^\w-]+/g, '_')};
  return c;
}

// ---------------------------------------------------------- pure helpers

// a phone-width window (40rem at the standard text size)
function narrowWindow(){
  try{ return window.innerWidth < 640; }catch(e){ return false; }
}

// the forecast detail's time windows: the whole season, or the last
// RECENT_WEEKS weeks up to the shown week (the default)
var WINDOWS = ['recent', 'season'];
var RECENT_WEEKS = 12;

// the x range of the recent window at week w: RECENT_WEEKS weeks back,
// and the four horizons (plus a few days) ahead
function recentRange(w){
  return [addDays(w, -7 * RECENT_WEEKS), addDays(w, 7 * 4 + 3)];
}

// the x range of the season window when the frame sets none (no truth
// and no fan to autoscale on): the axis lock's range for a location with
// truth. It starts at the payload's first truth date for any location
// (each series starts at the season's start; US always rides along), or
// at the first as-of with none, and ends at the recent window's edge
// after the last as-of
function seasonRange(weeks, truth){
  var x0 = weeks[0];
  Object.keys(truth || {}).forEach(function(k){
    var t = truth[k];
    if(t && t.length && t[0][0] < x0) x0 = t[0][0];
  });
  return [x0, recentRange(weeks[weeks.length - 1])[1]];
}

// the y range that holds every point of the traces inside [x0, x1]:
// [0, 1.12 x their largest value], or null with nothing inside
function yRangeIn(traces, x0, x1){
  var mx = 0, any = false;
  (traces || []).forEach(function(t){
    var xs = t.x || [], ys = t.y || [];
    for(var i = 0; i < xs.length; i++){
      var y = ys[i];
      if(xs[i] >= x0 && xs[i] <= x1 && typeof y === 'number' && isFinite(y)){
        any = true;
        if(y > mx) mx = y;
      }
    }
  });
  return any ? [0, 1.12 * (mx || 1)] : null;
}

// the fan's horizons: the payload's canonical keys (app.core.horizons
// HORIZONS, playback.build_week), horizon h's week ending as-of + 7(h+1)
var FAN_HORIZONS = /*FAN_HORIZONS_JSON*/["0", "1", "2", "3"]/*END_FAN_HORIZONS_JSON*/;

// a fan's horizons at as-of w, sorted, and the date each is drawn at:
// {hs: [...], xs: [...]}; keys outside FAN_HORIZONS are left out
function fanDates(byH, w){
  var hs = Object.keys(byH || {})
    .filter(function(h){ return FAN_HORIZONS.indexOf(h) >= 0; }).sort();
  return {hs: hs, xs: hs.map(function(h){ return addDays(w, 7 * (+h + 1)); })};
}

// the location list below the US entry, from any number of lists (a
// missing one is empty): every name once, no US spelling (US leads on its
// own), sorted as playback.py sorts a payload's locations
function locationList(){
  var out = [];
  for(var i = 0; i < arguments.length; i++)
    (arguments[i] || []).forEach(function(l){
      if(!isUS(l) && out.indexOf(l) < 0) out.push(l);
    });
  return out.sort();
}

// the next location in a list, cycling: step +1 or -1
function stepLoc(list, cur, step){
  if(!list.length) return cur;
  var i = list.indexOf(cur);
  if(i < 0) return list[0];
  return list[(i + step + list.length) % list.length];
}

// root font size in px, so plotly text (px only) tracks the text-size slider
function rootFont(){
  try{
    return parseFloat(
      getComputedStyle(document.documentElement).fontSize) || 16;
  }catch(e){ return 16; }
}

function rgba(c, a){
  if(c && c[0] === '#' && c.length === 7){
    var n = parseInt(c.slice(1), 16);
    return 'rgba(' + ((n >> 16) & 255) + ',' + ((n >> 8) & 255) + ','
      + (n & 255) + ',' + a + ')';
  }
  return c;
}

function addDays(iso, n){
  var d = new Date(iso + 'T00:00:00Z');
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

function dashOf(m){
  return m === 'FluSight-baseline' ? 'dot'
       : m === 'FluSight-ensemble' ? 'dash' : 'solid';
}

function nameOf(m){
  return MODEL_NAMES[m] || m;
}

// a user-set range from a plotly relayout event, in either shape plotly
// emits: 'xaxis.range[0]'/'[1]' pairs, or 'xaxis.range'
function relayoutRange(ev, axis){
  var a = ev[axis + '.range[0]'], b = ev[axis + '.range[1]'];
  if(a !== undefined && b !== undefined) return [a, b];
  var r = ev[axis + '.range'];
  if(r && r.length === 2) return [r[0], r[1]];
  return null;
}

// fold one relayout event into the stored user view {x, y}: zoom/pan sets
// it, an autorange reset clears it, anything else leaves it
function viewStateUpdate(cur, ev){
  cur = cur || {x: null, y: null};
  if(!ev) return cur;
  if(ev['xaxis.autorange'] || ev['yaxis.autorange'])
    return {x: null, y: null};
  var x = relayoutRange(ev, 'xaxis'), y = relayoutRange(ev, 'yaxis');
  if(!x && !y) return cur;
  return {x: x || cur.x, y: y || cur.y};
}

// an official is available only when this week's official dict carries it
function officialAvailability(pl, officials){
  var off = (pl && pl.official) || {}, out = {};
  officials.forEach(function(m){ out[m] = !!off[m]; });
  return out;
}

// two-tier availability verdict for one official model's toggle:
//   present this week            -> enabled, no note
//   absent this week, but the model submitted somewhere in the season
//                                -> enabled, transient no-submission note
//   absent across the whole season
//                                -> disabled, the Update-data fix note
// the toggle's checked state is never touched in any tier
function availabilityTier(weekHas, seasonHas){
  if(weekHas) return {disabled: false, note: ''};
  if(seasonHas) return {disabled: false, note: WEEK_NOTE};
  return {disabled: true, note: UNAVAIL_NOTE};
}

// one WEEK cell of the stats table: a real score wins; a season-cataloged
// official that filed nothing this week reads "no submission"; anything
// else (including a week whose payload never arrived) reads "pending"
function weekCellState(v, isOfficial, weekKnown, weekHas, seasonHas){
  if(typeof v === 'number' && isFinite(v)) return 'score';
  if(isOfficial && weekKnown && !weekHas && seasonHas) return 'nosub';
  return 'pending';
}

function isNum(v){ return typeof v === 'number' && isFinite(v); }

// the placeholder payload for a week with no published data, built from
// the nearest stored week's payload `src`: its settled truth and locations
// (the truth series spans the season, so the now marker lands on `week`),
// no models or officials (nothing was forecast), and the stats with the
// week figures cleared and the season figures carried over (a week
// without a round changes no cumulative score). Same shape as the API's
// (THE STATS CONTRACT), so every reader works unchanged.
function noDataPayload(src, week){
  if(!src) return null;
  var stats = {}, st = src.stats || {};
  Object.keys(st).forEach(function(m){
    var e = st[m] || {};
    stats[m] = {week_rel: null, cum_rel: e.cum_rel,
                week_log_rel: null, cum_log_rel: e.cum_log_rel,
                week_cov: null, cum_cov: e.cum_cov,
                week_n: 0, cum_n: e.cum_n};
  });
  return {asof: week, locations: src.locations || [], truth: src.truth || {},
          seen: {}, models: {}, official: {}, stats: stats};
}

// ------------------------------------------------ stats table: the figures

// the relWIS scale the stats table shows, natural by default; the switch
// persists per browser (localStorage guarded: file: and private windows)
var SCALES = ['natural', 'log'];
var SCALE_KEY = 'flubnf-relwis-scale';
function readScale(){
  try{
    return localStorage.getItem(SCALE_KEY) === 'log' ? 'log' : 'natural';
  }catch(e){ return 'natural'; }
}
function saveScale(s){
  try{ localStorage.setItem(SCALE_KEY, s); }catch(e){}
}

// the central intervals whose coverage the table shows, as stats keys
var COV_BANDS = ['50', '80', '95'];
// THE coverage reading (report_season.cov_state is the same rule): within
// covTol(level) points of the interval's level reads ok, further under is
// too narrow, further over too wide. Judged on the whole percentage
// printed, so a cell never wears a color its own number contradicts.
var COV_TOL = 5;

// the ok band at an interval's level: COV_TOL points, or half the room
// above the level when that is less (2.5 at 95%), so a 95% interval that
// never misses reads too wide (report_season.cov_tolerance)
function covTol(nominal){
  return Math.min(COV_TOL, (100 - nominal) / 2);
}

// a coverage fraction as a whole percentage, or null
function covPct(v){
  return isNum(v) ? Math.round(100 * v) : null;
}

// 'ok' | 'low' (too narrow) | 'wide' (too wide) | '' (no figure)
function covState(v, nominal){
  var p = covPct(v);
  if(p === null) return '';
  var tol = covTol(nominal);
  if(p < nominal - tol) return 'low';
  if(p > nominal + tol) return 'wide';
  return 'ok';
}

// one model's figures for the two table groups, read through the stats
// contract's own keys (app/core/playback.py THE STATS CONTRACT): `rel`
// decides whether the period has a score at all, `shown` is the relWIS on
// the chosen scale (null when the scores predate the log scale)
function statView(st, scale){
  var log = scale === 'log';
  if(!st) st = {};
  return {
    week: {rel: st.week_rel, shown: log ? st.week_log_rel : st.week_rel,
           cov: st.week_cov || null, n: st.week_n},
    cum: {rel: st.cum_rel, shown: log ? st.cum_log_rel : st.cum_rel,
          cov: st.cum_cov || null, n: st.cum_n}};
}

// the table's two-row head: the model column, then "This week" and
// "Season so far", each over relWIS (on the chosen scale) and coverage.
// Stacked (a card too narrow for the two side by side, e.g. a phone): one
// row, the model column over the four figures; statsBody then gives each
// period its own heading row, "This week" above "Season so far"
var PERIOD_LABELS = {week: 'This week', cum: 'Season so far'};
function statsHead(scale, stacked){
  var rel = scale === 'log' ? 'log relWIS' : 'relWIS';
  var sub = '<th class="num g1" scope="col">' + rel + '</th>'
    + COV_BANDS.map(function(b){
        return '<th class="num" scope="col" title="share of scored cells '
          + 'inside the central ' + b + '% interval">' + b + '%</th>';
      }).join('');
  if(stacked)
    return '<tr><th scope="col" class="mname">Model</th>' + sub + '</tr>';
  return '<tr><th rowspan="2" scope="col" class="mname">Model</th>'
    + '<th colspan="4" scope="colgroup" class="grp g1">'
    + PERIOD_LABELS.week + '</th>'
    + '<th colspan="4" scope="colgroup" class="grp g1">'
    + PERIOD_LABELS.cum + '</th></tr><tr>' + sub + sub + '</tr>';
}

// the table's columns in each layout: the model, then 4 per period shown
function statsCols(stacked){
  return stacked ? 5 : 9;
}

// the table body from one entry per enabled model ({name: its name cell,
// week and cum: periodCells, debug: text or ''}). Wide: a row per model.
// Stacked: a heading row per period, then a row per model under it; a
// model's debug line follows its season row
function statsBody(rows, stacked){
  var n = statsCols(stacked);
  var dbg = function(r){
    return r.debug
      ? '<tr><td colspan="' + n + '" class="hint" '
        + 'style="font-size:.78rem;white-space:normal">'
        + String(r.debug).replace(/</g, '&lt;') + '</td></tr>'
      : '';
  };
  if(!rows.length)
    return '<tr><td colspan="' + n + '" class="hint">no models enabled'
      + '</td></tr>';
  if(!stacked)
    return rows.map(function(r){
      return '<tr>' + r.name + r.week + r.cum + '</tr>' + dbg(r);
    }).join('');
  return ['week', 'cum'].map(function(p){
    return '<tr><th colspan="' + n + '" scope="colgroup" class="grp">'
      + PERIOD_LABELS[p] + '</th></tr>'
      + rows.map(function(r){
          return '<tr>' + r.name + r[p] + '</tr>' + (p === 'cum' ? dbg(r) : '');
        }).join('');
  }).join('');
}

// "4,812 scored cells", for a figure's tooltip
function cellsNote(n){
  if(!isNum(n)) return '';
  return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ',')
    + ' scored cell' + (n === 1 ? '' : 's');
}

// one period's four cells: relWIS on the chosen scale, then 50/80/95%
// coverage. `state` is the period's reading (weekCellState); without a
// score the period is ONE cell across its group, "pending", "no
// submission" or "no FluSight round" (a no-data week), and a missing
// figure reads "n/a"
var NO_ROUND_CELL = 'no FluSight round';
// the host's cfg.verdictIcons (createPlayer sets it): the kit's check and
// warning icons (templates/_tips.html ICONS), drawn by their attributes
var VERDICT_ICONS = false;
function verdictIcon(v){
  if(!VERDICT_ICONS) return '';
  var ok = v < 1;
  return '<svg class="uk-icon rt-verdict uk-c-' + (ok ? 'ok' : 'error')
    + '" viewBox="0 0 16 16" width="1em" height="1em" fill="none"'
    + ' stroke="currentColor" stroke-width="1.5" stroke-linecap="round"'
    + ' stroke-linejoin="round" role="img" aria-label="'
    + (ok ? 'beats the baseline' : 'does not beat the baseline')
    + '" focusable="false">'
    + (ok ? '<circle cx="8" cy="8" r="6.25"/><path d="m5.1 8.3 2 2 3.8-4.2"/>'
       : '<path d="M8 1.9 14.6 13.5H1.4Z"/><path d="M8 6.1v3.4"/>'
         + '<circle cx="8" cy="11.5" r=".95" fill="currentColor" stroke="none"/>')
    + '</svg>';
}
function periodCells(p, state, scale){
  if(state !== 'score')
    return '<td colspan="4" class="num hint gap g1">'
      + (state === 'nosub' ? 'no submission'
         : state === 'noround' ? NO_ROUND_CELL : 'pending') + '</td>';
  var cells = cellsNote(p.n);
  var what = scale === 'log' ? 'log-scale relWIS' : 'relWIS';
  var rel = isNum(p.shown)
    ? '<td class="num g1 ' + (p.shown < 1 ? 'ok' : 'bad') + '" title="'
      + what + (cells ? ' over ' + cells : '') + '">'
      + p.shown.toFixed(3) + verdictIcon(p.shown) + '</td>'
    : '<td class="num hint g1" title="' + what + ' is not available for '
      + 'these scores">n/a</td>';
  return rel + COV_BANDS.map(function(b){
    var v = p.cov ? p.cov[b] : null, pc = covPct(v);
    if(pc === null)
      return '<td class="num hint" title="coverage is not available for '
        + 'these scores">n/a</td>';
    return '<td class="num cov-' + covState(v, +b) + '" title="' + pc
      + '% of ' + (cells || 'the scored cells') + ' inside the central '
      + b + '% interval">' + pc + '%</td>';
  }).join('');
}

// the legend line under the table: what each coverage color means
// (report_season.COV_LEGEND, the same line under the verdict tiles)
function covLegend(){
  return 'Coverage color: <span class="cov-ok">within ' + COV_TOL
    + ' points of nominal (' + covTol(95) + ' at 95%)</span> · '
    + '<span class="cov-low">further under (too narrow)</span> · '
    + '<span class="cov-wide">further over (too wide)</span>.';
}

// the scale switch: a label, the kit's segmented switch (two
// aria-pressed buttons), the one-line hint; `note` false leaves the hint
// out (a host that says it in a tip)
function scaleSwitch(scale, note){
  return '<span class="hint" id="pb-scale-l">relWIS scale</span>'
    + '<span class="uk-seg" role="group" aria-labelledby="pb-scale-l">'
    + SCALES.map(function(s){
        var on = s === scale;
        return '<button type="button" data-scale="' + s + '"'
          + ' aria-pressed="' + on + '">' + s + '</button>';
      }).join('')
    + '</span>' + (note === false ? '' : '<span class="hint">The CDC FluSight dashboard reports '
    + 'both.</span>');
}

// models offered, in display order: the ones that ship, and the Liu-West
// filter alone (pf_filter, the Oracle SIHRS before its step; on at first,
// as the controls' dflt sets it). A stored season's retired blend is never
// offered
// (report_v2.RETIRED_MODELS is the same set)
var RETIRED_MODELS = ['ensemble'];
function offeredModels(have){
  return ['pf', 'pf_filter', 'analogue', 'pf2s'].filter(function(m){
    return have[m] && RETIRED_MODELS.indexOf(m) < 0;
  });
}

// caption when a frame draws no fan: `available` models cover the location
// this week, `enabled` of them are toggled on. For US the reason depends on
// provenance (officials are the only source when nothing was fitted).
function noForecastNote(loc, available, enabled, us){
  if(available > 0 && enabled > 0) return '';
  if(available > 0) return 'no models enabled';
  if(isUS(loc)){
    var p = usProvenance(us);
    if(p === US_PROVENANCE.FITTED)
      return 'no US national forecast stored for this week';
    if(p === US_PROVENANCE.AGGREGATED)
      return 'no US fan: the sum-of-states aggregate is a season score, '
        + 'not a weekly forecast (choose a state)';
    return 'no official US submission this week; our forecasts are per '
      + 'state (choose a state)';
  }
  return 'no forecast for ' + loc + ' this week';
}

// ---------------------------------------------------------------- player

function createPlayer(cfg){
  var weeks = cfg.weeks || [];
  VERDICT_ICONS = !!cfg.verdictIcons;
  var ids = {}, k;
  for(k in DEFAULT_IDS) ids[k] = DEFAULT_IDS[k];
  if(cfg.ids) for(k in cfg.ids) ids[k] = cfg.ids[k];
  var el = {};
  for(k in ids) el[k] = document.getElementById(ids[k]);

  var pal = function(){
    return cfg.palette ? cfg.palette() : DEFAULT_PALETTE;
  };
  var detailVisible = cfg.detailVisible || function(){ return true; };
  var isCached = cfg.isCached || function(){ return true; };
  // the host's per-season memory; every read and write guarded
  var store = cfg.store || null;
  function recall(k){
    try{ return store ? store.get(k) : null; }catch(e){ return null; }
  }
  function remember(k, v){
    try{ if(store) store.set(k, v); }catch(e){}
  }
  var win0 = recall('window');

  var P = {idx: (el.scrub && +el.scrub.value) || 0, playing: false,
           timer: null, loc: null, built: false, on: {}, pl: null,
           user: {x: null, y: null}, bound: false, applying: false,
           suppress: false, scale: readScale(),
           win: WINDOWS.indexOf(win0) >= 0 ? win0 : 'recent', locs: []};
  var ALLM = [], OFFS = OFFICIALS.slice();

  // season-level official availability: seeded from the host, then grown
  // by every payload seen
  var seasonOffs = {};
  ((cfg.seasonOfficials || (cfg.catalog && cfg.catalog.officials)) || [])
    .forEach(function(m){ seasonOffs[m] = 1; });

  function colorOf(m){
    var p = pal();
    if(m === 'FluSight-ensemble') return p.flusightEnsemble;
    return (p.models || {})[m] || p.mut;
  }

  function noteOf(w){
    return (cfg.notes && cfg.notes[w]) ? String(cfg.notes[w]) : '';
  }
  // a week with no published data (the host's caption marks it)
  function isNoData(w){
    return !!cfg.noDataNote && noteOf(w) === String(cfg.noDataNote);
  }
  // the week's payload, or for a no-data week the placeholder built from
  // the nearest stored week before it (after it at the season's start).
  // A placeholder is kept only once built: a stored week that gave none
  // (an answer to ask later, while the run is being deleted or moved)
  // leaves nothing kept, and the next request asks again (the season
  // page's getPayload keeps a failure that is final: no fetch for that)
  var NDP = {};
  function payloadFor(w){
    if(!isNoData(w)) return cfg.getPayload(w);
    if(NDP[w]) return NDP[w];
    var i = weeks.indexOf(w), j, src = null;
    for(j = i - 1; j >= 0 && src === null; j--)
      if(!isNoData(weeks[j])) src = weeks[j];
    for(j = i + 1; j < weeks.length && src === null; j++)
      if(!isNoData(weeks[j])) src = weeks[j];
    if(src === null) return Promise.resolve(null);
    var p = NDP[w] = cfg.getPayload(src).then(function(pl){
      // the controls come from the stored week: the placeholder forecasts
      // nothing, and a visit that opens on it would offer no member
      if(pl) buildControls(pl);
      else if(NDP[w] === p) delete NDP[w];      // none: asked again later
      return noDataPayload(pl, w);
    });
    return p;
  }
  function plotHeight(){
    var h = typeof cfg.plotHeight === 'function' ? cfg.plotHeight()
                                                  : cfg.plotHeight;
    return h || 400;
  }
  function failMsg(w, dflt){
    var m = cfg.payloadError ? cfg.payloadError(w) : null;
    // a week the host annotated (no data published) has no payload by
    // design: its note is the message, not a failure
    return m || noteOf(w) || dflt;
  }

  // ---- controls: built once, from cfg.catalog (the static host passes
  // the union across every embedded week) or from the first payload ----
  function buildControls(pl){
    if(P.built) return;
    var cat = cfg.catalog || null;
    if(!cat && !pl) return;
    P.built = true;
    var offs = {};
    OFFICIALS.forEach(function(m){ offs[m] = 1; });
    ((cat && cat.officials) || []).forEach(function(m){ offs[m] = 1; });
    if(pl) Object.keys(pl.official || {}).forEach(function(m){
      offs[m] = 1;
    });
    OFFS = Object.keys(offs).sort();
    var have = {};
    ((cat && cat.models) || (pl ? Object.keys(pl.models || {}) : []))
      .forEach(function(m){ have[m] = 1; });
    // the models that ship, never the retired blend (offeredModels)
    var ours = offeredModels(have);
    ALLM = ours.concat(OFFS);
    // on at first: every member and the official ensemble; the baseline
    // (relWIS 1 by definition) is a tick away. The season's remembered
    // choice wins
    var dflt = {ensemble: true, pf: true, pf_filter: true, analogue: true,
                'FluSight-ensemble': true};
    var saved = recall('models') || {};
    ALLM.forEach(function(m){
      if(!(m in P.on))
        P.on[m] = (typeof saved[m] === 'boolean') ? saved[m] : !!dflt[m];
    });
    el.models.innerHTML = ALLM.map(function(m){
      return '<label class="ck"><input type="checkbox" data-m="' + m + '"'
        + (P.on[m] ? ' checked' : '') + '> <span class="sw" '
        + 'style="background:' + colorOf(m) + '"></span>' + nameOf(m)
        + '<span class="hint" data-avail="' + m + '"></span></label>';
    }).join('');
    el.models.querySelectorAll('input').forEach(function(c){
      c.addEventListener('change', function(){
        P.on[c.dataset.m] = c.checked;
        remember('models', P.on);
        if(detailVisible()) drawFC(); else renderStats(P.pl);
      });
    });
    // the season's locations, not only this week's: a week forecasts
    // fewer than the season holds
    var locs = locationList(cfg.seasonLocations, cat && cat.locations,
                            pl && pl.locations);
    paintLocs(locs);
    // a deep link's location, else the season's remembered one, else US
    var want = [cfg.initialLoc, recall('loc')];
    P.loc = null;
    for(var i = 0; i < want.length && !P.loc; i++){
      var l = want[i];
      if(l && isUS(l)) P.loc = 'US';
      else if(l && locs.indexOf(l) >= 0) P.loc = l;
    }
    P.loc = P.loc || 'US';
    el.loc.value = P.loc;
    el.loc.addEventListener('change', function(){ setLoc(el.loc.value); });
  }

  // the select's options: the US entry leads and names its provenance;
  // every US spelling folds into it (never two US rows)
  function paintLocs(locs){
    el.loc.innerHTML =
      '<option value="US">' + usLabel(cfg.us) + '</option>'
      + locs.map(function(l){ return '<option>' + l + '</option>'; })
        .join('');
    P.locs = ['US'].concat(locs);
  }
  // a payload holding a location the list lacks (a week the season's list
  // could not read, or a host that passes none) adds it; the choice stands
  function addLocs(pl){
    if(!P.built || !pl) return;
    var locs = locationList(P.locs, pl.locations);
    if(locs.length + 1 === P.locs.length) return;
    paintLocs(locs);
    el.loc.value = P.loc || 'US';
  }

  // the forecast detail's location: the select, the memory, the host
  function setLoc(loc){
    if(isUS(loc)) loc = 'US';
    if(P.built && P.locs.indexOf(loc) < 0) return;
    P.loc = loc;
    if(el.loc && el.loc.value !== loc) el.loc.value = loc;
    P.user = {x: null, y: null};   // a new location voids the hand zoom
    remember('loc', loc);
    if(cfg.onLoc) cfg.onLoc(loc);
    if(detailVisible()) drawFC();
  }

  // the time window switch (the kit's uk-seg): Last 12 weeks or Season
  function paintWindow(){
    if(!el.window) return;
    el.window.querySelectorAll('button[data-win]').forEach(function(b){
      b.setAttribute('aria-pressed', String(b.dataset.win === P.win));
    });
  }
  function setWindow(w){
    if(WINDOWS.indexOf(w) < 0 || w === P.win) return;
    P.win = w;
    P.user = {x: null, y: null};
    remember('window', w);
    paintWindow();
    if(detailVisible()) drawFC();
  }
  if(el.window){
    el.window.addEventListener('click', function(e){
      var b = e.target.closest ? e.target.closest('button[data-win]') : null;
      if(b) setWindow(b.dataset.win);
    });
    paintWindow();
  }

  // ---- per-model availability, refreshed on every payload (tiers: see
  // availabilityTier); the checked state is never touched ----
  function updateAvailability(pl){
    if(!pl) return;
    Object.keys(pl.official || {}).forEach(function(m){
      seasonOffs[m] = 1;
    });
    if(!P.built) return;
    var av = officialAvailability(pl, OFFS);
    OFFS.forEach(function(m){
      var box = el.models.querySelector('input[data-m="' + m + '"]');
      var note = el.models.querySelector('[data-avail="' + m + '"]');
      if(!box) return;
      var tier = availabilityTier(av[m], !!seasonOffs[m]);
      box.disabled = tier.disabled;
      if(note) note.textContent = tier.note;
    });
  }

  // ---- the stats table's head, scale switch and legend: written once,
  // the head again whenever the scale changes ----
  function paintStatsFrame(){
    var th = el.stats.querySelector('thead');
    if(!th){
      th = document.createElement('thead');
      el.stats.insertBefore(th, el.stats.firstChild);
    }
    th.innerHTML = statsHead(P.scale, el.stats.classList.contains('stacked'));
    if(el.scale){
      el.scale.innerHTML = scaleSwitch(P.scale, cfg.scaleNote);
      el.scale.querySelectorAll('button[data-scale]').forEach(function(b){
        b.addEventListener('click', function(){
          if(P.scale === b.dataset.scale) return;
          P.scale = b.dataset.scale;
          saveScale(P.scale);
          paintStatsFrame();
          if(P.pl) renderStats(P.pl);   // else the next payload paints it
        });
      });
    }
    if(el.legend) el.legend.innerHTML = covLegend();
  }

  // ---- the table itself from the last rendered entries: the wide layout
  // unless its card cannot show it whole (a phone), then stacked. Drawn
  // wide, measured against its scroll box, redrawn stacked when it
  // overflows; a hidden box (width 0) keeps the wide layout ----
  function drawStatsTable(){
    var th = el.stats.querySelector('thead');
    var tb = el.stats.querySelector('tbody');
    var box = el.stats.parentNode;
    var rows = P.statRows || [];
    var draw = function(stacked){
      el.stats.classList.toggle('stacked', stacked);
      if(th) th.innerHTML = statsHead(P.scale, stacked);
      tb.innerHTML = statsBody(rows, stacked);
    };
    draw(false);
    if(box && box.clientWidth && box.scrollWidth > box.clientWidth + 1)
      draw(true);
  }
  // a resize can cross the fit either way; a viewport-sized plot follows
  var statsResize = null;
  window.addEventListener('resize', function(){
    clearTimeout(statsResize);
    statsResize = setTimeout(function(){
      if(P.statRows) drawStatsTable();
      if(typeof cfg.plotHeight === 'function' && detailVisible()
         && el.plot && el.plot.data) drawFC();
    }, 150);
  });

  // ---- live stats table: per enabled model, relWIS and coverage for this
  // week and for the season so far ----
  function renderStats(pl){
    P.pl = pl || null;
    if(pl) buildControls(pl);
    addLocs(pl);
    updateAvailability(pl);
    // only the week group distinguishes the blanks; the season group keeps
    // its running figures through gap weeks. A missing score reads
    // "pending", never NaN.
    var av = pl ? officialAvailability(pl, OFFS) : null;
    var nodata = isNoData(weeks[P.idx]);
    var rows = [];
    ALLM.forEach(function(m){
      if(!P.on[m]) return;
      var st = pl && pl.stats ? pl.stats[m] : null;
      var sv = statView(st, P.scale);
      // a stored week with no FluSight round to score against (the
      // payload's no_round) reads as a no-data week does
      var wk = (nodata || (pl && pl.no_round)) ? 'noround'
        : weekCellState(sv.week.rel, OFFS.indexOf(m) >= 0, !!av,
                        !!(av && av[m]), !!seasonOffs[m]);
      var cum = isNum(sv.cum.rel) ? 'score' : 'pending';
      rows.push({
        name: '<td class="mname"><span class="sw" style="background:'
          + colorOf(m) + '"></span>' + nameOf(m) + '</td>',
        week: periodCells(sv.week, wk, P.scale),
        cum: periodCells(sv.cum, cum, P.scale),
        debug: (st && st.debug) ? st.debug : ''});
    });
    P.statRows = rows;
    drawStatsTable();
    el.status.textContent =
      pl ? (nodata ? noteOf(weeks[P.idx]) : '')
         : failMsg(weeks[P.idx], 'stats unavailable for this week');
    // the panel-wide Update-data hint only for a season with NO official
    // submissions at all (gap weeks have per-toggle notes)
    if(el.offhint)
      el.offhint.hidden = !pl || Object.keys(pl.official || {}).length > 0
        || Object.keys(seasonOffs).length > 0;
  }

  // ---- forecast fan for one model: median plus 50% and 90% bands;
  // `label` names the legend entry (default: the model's name) ----
  function fan(m, byH, w, ax, ay, label){
    var fd = fanDates(byH, w), hs = fd.hs, xs = fd.xs;
    if(!hs.length) return [];
    var lv = function(h, t){
      var q = byH[h] || {}, qk;
      for(qk in q){ if(Math.abs(parseFloat(qk) - t) < 1e-9) return q[qk]; }
      return null;
    };
    var seq = function(t){ return hs.map(function(h){ return lv(h, t); }); };
    var med = seq(.5), lo5 = seq(.05), hi95 = seq(.95),
        lo25 = seq(.25), hi75 = seq(.75);
    var anchored = ax != null;
    var X = anchored ? [ax].concat(xs) : xs;
    var pad = function(a){ return anchored ? [ay].concat(a) : a; };
    var col = colorOf(m), out = [];
    var band = function(hi, lo, a){
      if(!hi.some(function(v){ return v != null; })
         || !lo.some(function(v){ return v != null; })) return;
      out.push({x: X, y: pad(hi), mode: 'lines', line: {width: 0},
        showlegend: false, hoverinfo: 'skip', legendgroup: m});
      out.push({x: X, y: pad(lo), mode: 'lines', line: {width: 0},
        fill: 'tonexty', fillcolor: rgba(col, a),
        showlegend: false, hoverinfo: 'skip', legendgroup: m});
    };
    // ours: full bands; the official ensemble: a very faint band; the
    // official baseline: a bare dotted median, no band at all
    var official = OFFS.indexOf(m) >= 0;
    if(m !== 'FluSight-baseline'){
      band(hi95, lo5, official ? .05 : .10);
      band(hi75, lo25, official ? .08 : .18);
    }
    out.push({x: X, y: pad(med), mode: 'lines+markers',
      name: label || nameOf(m),
      line: {color: col, width: 2.2, dash: dashOf(m)}, marker: {size: 5},
      legendgroup: m});
    return out;
  }

  // ---- axis lock: fixed ranges per location so playback never jumps.
  // x: first truth date to the recent window's edge at the last asof
  // (recentRange: asof + 31, so horizon 3's week, asof + 28, is inside);
  // y: [0, 1.15 x truth peak].
  // Computed once per location ----
  var AXR = {loc: null, x: null, y: null};
  function lockRanges(pl, loc){
    if(AXR.loc === loc && AXR.x) return AXR;
    var truth = (pl.truth || {})[loc] || [];
    AXR.loc = loc; AXR.x = null; AXR.y = null;
    if(truth.length){
      var mx = 0;
      truth.forEach(function(r){ if(r[1] > mx) mx = r[1]; });
      AXR.x = [truth[0][0], recentRange(weeks[weeks.length - 1])[1]];
      AXR.y = [0, 1.15 * (mx || 1)];
    }
    return AXR;
  }

  // ---- user view state: a hand zoom/pan overrides the lock (or auto)
  // ranges on every frame until a double click, a location change, or the
  // Lock axes toggle clears it ----
  function bindPlot(){
    if(P.bound || !el.plot.on) return;
    P.bound = true;
    el.plot.on('plotly_relayout', function(ev){
      if(P.applying || P.suppress) return;
      P.user = viewStateUpdate(P.user, ev);
    });
    el.plot.on('plotly_doubleclick', function(){
      // plotly's reset would restore the stored user view; drop it and
      // redraw so the lock (or auto) ranges reassert
      P.suppress = true;
      P.user = {x: null, y: null};
      setTimeout(function(){ P.suppress = false; drawFC(); }, 0);
    });
  }

  // ---- forecast detail: settled truth, a now marker, fans per model ----
  var fcSeq = 0;
  function drawFC(){
    var tok = ++fcSeq, w = weeks[P.idx], nodata = isNoData(w);
    if(!isCached(w)) el.msg.textContent = 'loading ' + w + '…';
    payloadFor(w).then(function(pl){
      if(tok !== fcSeq) return;
      renderStats(pl);
      if(!pl){
        if(el.plot.data) Plotly.purge(el.plot);
        el.msg.textContent =
          failMsg(w, 'forecast data unavailable for ' + w);
        return;
      }
      var loc = P.loc || 'US';
      var truth = pickLoc(pl.truth || {}, loc) || [];
      var pastX = [], pastY = [], futX = [], futY = [];
      truth.forEach(function(r){
        if(r[0] <= w){ pastX.push(r[0]); pastY.push(r[1]); }
        if(r[0] >= w){ futX.push(r[0]); futY.push(r[1]); }
      });
      // what the models saw: the week's own vintage (later revised into
      // the settled truth); the fans anchor on its last point
      var seen = pickLoc(pl.seen || {}, loc) || [];
      var seenX = [], seenY = [];
      seen.forEach(function(r){ if(r[0] <= w){ seenX.push(r[0]); seenY.push(r[1]); } });
      var ax = seenX.length ? seenX[seenX.length - 1]
             : (pastX.length ? pastX[pastX.length - 1] : null);
      var ay = seenY.length ? seenY[seenY.length - 1]
             : (pastY.length ? pastY[pastY.length - 1] : null);
      var traces = [], avail = 0, drawn = 0;
      // a fitted US pf fan stored before addendum A3 is the Liu-West filter
      // alone: in such a week its legend entry says so
      var pfNote = isUS(loc) ? usPfNote(cfg.us, pl) : '', pfDrawn = false;
      ALLM.forEach(function(m){
        var src = OFFS.indexOf(m) >= 0 ? (pl.official || {})[m]
                                       : (pl.models || {})[m];
        var byH = src ? pickLoc(src, loc) : null;
        if(!byH) return;
        avail++;
        if(!P.on[m]) return;
        drawn++;
        var lab = (m === 'pf' && pfNote) ? US_PF_LABEL : '';
        if(lab) pfDrawn = true;
        fan(m, byH, w, ax, ay, lab).forEach(function(t){ traces.push(t); });
      });
      // an empty frame says WHY instead of standing as bare axes; a drawn
      // US pf fan carries the note on what it is
      el.msg.textContent = nodata ? noteOf(w)
        : (noForecastNote(loc, avail, drawn, cfg.us)
           || (pfDrawn ? pfNote : ''));
      // truth drawn last (on top); the tail beyond now stays visible. With
      // the vintage present it is the solid line and the settled series
      // runs lighter behind it, so a revision shows as the gap between
      var p = pal();
      if(seenX.length){
        traces.push({x: pastX, y: pastY, mode: 'lines',
          name: 'truth (settled)', opacity: .45,
          line: {color: p.ink, width: 1.3}});
        traces.push({x: seenX, y: seenY, mode: 'lines',
          name: 'reported as of ' + w, line: {color: p.ink, width: 2}});
      } else if(pastX.length) traces.push({x: pastX, y: pastY, mode: 'lines',
        name: 'truth (settled)', line: {color: p.ink, width: 2}});
      if(futX.length) traces.push({x: futX, y: futY, mode: 'lines',
        name: 'truth beyond now', opacity: .65,
        line: {color: p.ink, width: 1.3, dash: 'dot'}});
      // the season window: locked ranges, else autoscale (an empty frame
      // shows the season). The recent window: the last 12 weeks up to w
      // and the horizons ahead, the y range fitted to what falls inside
      // it (the lock is the season window's). A stored user view beats
      // them all. The title names US provenance on the figure itself.
      var title = locLabel(loc, cfg.us);
      var lock = (P.win === 'season' && el.lock && el.lock.checked)
        ? lockRanges(pl, loc) : null;
      // automargin: tick labels size the margins (nothing clips at A+).
      // The x axis is dated whatever the frame holds: Plotly types an axis
      // from its traces, and an empty frame would get a linear -1..6 axis
      // that cannot place a date range or the now line
      var xa = {type: 'date', gridcolor: p.line, automargin: true};
      var ya = {gridcolor: p.line, rangemode: 'tozero', automargin: true};
      if(P.win === 'recent'){
        var rr = recentRange(w), ry = yRangeIn(traces, rr[0], rr[1]);
        xa.range = rr; xa.autorange = false;
        if(ry){ ya.range = ry; ya.autorange = false; }
      }
      if(lock && lock.x){ xa.range = lock.x.slice(); xa.autorange = false; }
      if(lock && lock.y){ ya.range = lock.y.slice(); ya.autorange = false; }
      if(P.user.x){ xa.range = P.user.x.slice(); xa.autorange = false; }
      if(P.user.y){ ya.range = P.user.y.slice(); ya.autorange = false; }
      // an empty frame in the season window with no lock range has
      // nothing to autoscale on (a dated axis would fall to the year
      // 2000): it shows the season, as the lock would
      if(!traces.length && !xa.range){
        xa.range = seasonRange(weeks, pl.truth); xa.autorange = false;
      }
      var fs = rootFont();
      var surf = p.card || '#151729';
      // text in root-proportional px (ticks/legend .85, title .95, now
      // marker .82); the top band scales so title and now label never
      // collide at A+
      // a no-data week titles itself with its note under the date
      var L = {title: {text: title + (nodata
                 ? ' · ' + w + '<br>' + noteOf(w)
                 : ' · forecasts as of ' + w),
                       font: {size: Math.round(fs * .95)}},
        height: plotHeight(),
        margin: {l: 8, r: 8, t: Math.round(fs * (nodata ? 4.6 : 2.4)), b: 8},
        paper_bgcolor: surf, plot_bgcolor: surf,
        font: {color: p.ink, family: '"DM Sans",system-ui,sans-serif',
               size: Math.round(fs * .85)},
        // legend under the plot (a right-hand one ate a third of the width)
        legend: {orientation: 'h', x: 0, xanchor: 'left',
                 y: -0.22, yanchor: 'top'},
        xaxis: xa,
        yaxis: ya,
        shapes: [{type: 'line', x0: w, x1: w, yref: 'paper', y0: 0, y1: 1,
                  line: {color: p.mut, width: 1.2, dash: 'dot'}}],
        annotations: [{x: w, yref: 'paper', y: 1, yanchor: 'bottom',
                  showarrow: false, text: 'now',
                  font: {size: Math.round(fs * .82), color: p.mut}}]};
      P.applying = true;
      var done = function(){ P.applying = false; bindPlot(); };
      // the saved PNG's filename carries the same (provenance) label
      // FluCharts (charts.js, loaded beside this file and inlined with it
      // in the season report): Saturday week ticks, refit after zoom/pan
      var PL = (typeof FluCharts !== 'undefined') ? FluCharts : Plotly;
      var pr = PL.react(el.plot, traces, L, frameConf(title, w));
      if(pr && pr.then) pr.then(done, done); else done();
    });
  }

  // ---- the player: prev / play-pause / next, speed, scrubber, arrows ----
  function labelWeek(){
    var note = noteOf(weeks[P.idx]);
    el.week.textContent = weeks[P.idx] + ' · week ' + (P.idx + 1)
      + ' of ' + weeks.length + (note ? ' · ' + note : '');
  }
  function seek(i, fromScrub){
    P.idx = Math.max(0, Math.min(weeks.length - 1, i));
    if(!fromScrub) el.scrub.value = P.idx;
    labelWeek();
    var w = weeks[P.idx];
    if(!isCached(w)) el.status.textContent = 'loading ' + w + '…';
    if(cfg.onSeek) cfg.onSeek(w, P.idx);
    if(detailVisible()){
      drawFC();
    } else {
      payloadFor(w).then(function(pl){
        if(weeks[P.idx] === w) renderStats(pl);
      });
    }
    if(P.idx + 1 < weeks.length){    // preload: stepping stays smooth
      var nw = weeks[P.idx + 1];
      cfg.getPayload(nw);
      if(cfg.preload) cfg.preload(nw);
    }
  }
  // the accessible name tracks the state (WCAG 4.1.2)
  function labelPlay(on){
    el.play.setAttribute('aria-label', on ? 'Pause' : 'Play');
  }
  function setPlay(on){
    P.playing = on;
    el.play.textContent = on ? '❚❚ Pause' : '▶ Play';
    labelPlay(on);
    clearInterval(P.timer);
    if(on) P.timer = setInterval(function(){
      if(P.idx >= weeks.length - 1){ setPlay(false); return; }
      seek(P.idx + 1);
    }, +el.speed.value);
  }
  el.prev.onclick = function(){ seek(P.idx - 1); };
  el.next.onclick = function(){ seek(P.idx + 1); };
  el.play.onclick = function(){ togglePlay(); };
  el.speed.onchange = function(){ if(P.playing) setPlay(true); };
  // scrub draws coalesce to one per animation frame (a fast drag otherwise
  // queues seconds of Plotly.react); other seeks stay immediate
  var wantIdx = null, rafP = false;
  el.scrub.addEventListener('input', function(){
    wantIdx = +el.scrub.value;
    if(rafP) return;
    rafP = true;
    requestAnimationFrame(function(){
      rafP = false;
      seek(wantIdx, true);
    });
  });
  // axis lock defaults ON and persists (localStorage guarded: file: and
  // private windows); toggling it clears the stored user view
  if(el.lock){
    try{ el.lock.checked = localStorage.getItem('flubnf-axis-lock') !== '0'; }
    catch(e){}
    el.lock.addEventListener('change', lockChanged);
  }
  function togglePlay(){
    if(!P.playing && P.idx >= weeks.length - 1) seek(0);  // replay from top
    setPlay(!P.playing);
  }
  function lockChanged(){
    try{
      localStorage.setItem('flubnf-axis-lock', el.lock.checked ? '1' : '0');
    }catch(e){}
    P.user = {x: null, y: null};
    if(detailVisible()) drawFC();
  }
  function toggleLock(){
    if(!el.lock) return;
    el.lock.checked = !el.lock.checked;
    lockChanged();
  }
  // the player's keys (listed in the host's Season player "?")
  addEventListener('keydown', function(e){
    if(e.altKey || e.ctrlKey || e.metaKey || e.defaultPrevented) return;
    var tg = e.target || {}, t = tg.tagName;
    if(t === 'INPUT' || t === 'SELECT' || t === 'TEXTAREA'
       || tg.isContentEditable) return;
    // a key inside an open dialog or toggletip belongs to it
    if(tg.closest && tg.closest('.modal-back,[role="dialog"]')) return;
    var k = e.key, done = true;
    if(k === 'ArrowLeft') seek(P.idx - 1);
    else if(k === 'ArrowRight') seek(P.idx + 1);
    else if(k === 'Home') seek(0);
    else if(k === 'End') seek(weeks.length - 1);
    // Space presses a focused button; K plays from anywhere
    else if(k === ' ' || k === 'Spacebar'){
      if(t === 'BUTTON' || t === 'A' || t === 'SUMMARY') return;
      togglePlay();
    }
    else if(k === 'k' || k === 'K') togglePlay();
    else if(k === '[' || k === ']'){
      if(!P.built) return;
      setLoc(stepLoc(P.locs, P.loc || 'US', k === ']' ? 1 : -1));
    }
    else if(k === 'l' || k === 'L') toggleLock();
    else if((k === 'm' || k === 'M') && cfg.onView) cfg.onView('map');
    else if((k === 'f' || k === 'F') && cfg.onView) cfg.onView('fc');
    else done = false;
    if(done) e.preventDefault();
  });
  addEventListener('themechange', function(){
    renderStats(P.pl);
    if(detailVisible()) drawFC();
  });
  // fired by the console's text-size slider (never in the static report)
  addEventListener('fontsizechange', function(){
    if(detailVisible()) drawFC();
  });

  labelPlay(false);      // the initial, paused state names itself correctly
  paintStatsFrame();     // the table head and its switch before any payload

  // the static host passes the catalog; the live host builds on first payload
  if(cfg.catalog) buildControls(null);

  return {
    seek: seek,
    idx: function(){ return P.idx; },
    week: function(){ return weeks[P.idx]; },
    drawFC: drawFC,
    renderStats: renderStats,
    setPlay: setPlay,
    togglePlay: togglePlay,
    setLoc: setLoc,
    loc: function(){ return P.loc || cfg.initialLoc || 'US'; },
    viewState: function(){ return {x: P.user.x, y: P.user.y}; }
  };
}

var FluBNFPlayer = {
  MARKER: MARKER,
  init: createPlayer,
  MODEL_NAMES: MODEL_NAMES,
  MODEL_COLORS: MODEL_COLORS,
  SEASON_COLORS: SEASON_COLORS,
  seasonColor: seasonColor,
  _internals: {
    OFFICIALS: OFFICIALS,
    MODEL_NAMES: MODEL_NAMES,
    UNAVAIL_NOTE: UNAVAIL_NOTE,
    WEEK_NOTE: WEEK_NOTE,
    availabilityTier: availabilityTier,
    weekCellState: weekCellState,
    COV_BANDS: COV_BANDS,
    COV_TOL: COV_TOL,
    covPct: covPct,
    covState: covState,
    statView: statView,
    statsHead: statsHead,
    statsCols: statsCols,
    statsBody: statsBody,
    covTol: covTol,
    periodCells: periodCells,
    NO_ROUND_CELL: NO_ROUND_CELL,
    noDataPayload: noDataPayload,
    covLegend: covLegend,
    scaleSwitch: scaleSwitch,
    SCALES: SCALES,
    US_PF_LABEL: US_PF_LABEL,
    usPfNote: usPfNote,
    noForecastNote: noForecastNote,
    offeredModels: offeredModels,
    locationList: locationList,
    RETIRED_MODELS: RETIRED_MODELS,
    US_LABELS: US_LABELS,
    US_PROVENANCE: US_PROVENANCE,
    usProvenance: usProvenance,
    usLabel: usLabel,
    isUS: isUS,
    locLabel: locLabel,
    pickLoc: pickLoc,
    rgba: rgba,
    addDays: addDays,
    FAN_HORIZONS: FAN_HORIZONS,
    fanDates: fanDates,
    dashOf: dashOf,
    nameOf: nameOf,
    relayoutRange: relayoutRange,
    viewStateUpdate: viewStateUpdate,
    officialAvailability: officialAvailability,
    WINDOWS: WINDOWS,
    RECENT_WEEKS: RECENT_WEEKS,
    recentRange: recentRange,
    seasonRange: seasonRange,
    yRangeIn: yRangeIn,
    stepLoc: stepLoc
  }
};
root.FluBNFPlayer = FluBNFPlayer;
if(typeof module !== 'undefined' && module.exports)
  module.exports = FluBNFPlayer;
})(typeof window !== 'undefined' ? window
   : typeof globalThis !== 'undefined' ? globalThis : this);

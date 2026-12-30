/* The Forecast form's two read-only lines (templates/forecast.html),
   redone in the browser on every change to the form, without a request.

   The Run row's time line (runWords; hub form only): the models the form
   runs, how many locations and how long, from the engine's cost model
   (static/estimate.js, FluBNFEstimate, reading the form's data-est-*
   attributes): fits = locations x Independent Runs at the week the date
   anchors on, at this computer's width, shown as the span (1 to 4 times
   the model; this computer's recorded pace at both ends, then "here").
   The Groundhog alone, or Both without the engine, says the line's
   data-gh words. routes/forecast.run_words is the same rule for the page
   as first shown (app/tests/test_forecast_runrow.py holds the two equal).

   A dataset's donor line (donorText; dataset form only): the Groundhog's
   donor weeks at the anchor week (the page's #fc-donor-data, counted at
   the shipped donor window: datasets_ui.donor_weeks), said while the
   Groundhog runs, the week has fewer than it needs, and the donor window
   and Weeks to drop are at their defaults (either moves what it finds).
   With several groups a week counts once in each, so the line says
   group-weeks (the page's unit, datasets_ui.donor_unit). It informs
   only.

   A dataset's Run (runWhy; dataset form only): off, with the reason under
   it, when no model the form runs can forecast the anchor week: the
   donor model alone (chosen, or the only one the dataset can run) with
   fewer donor weeks than it needs at every horizon (the page's "best",
   datasets_ui.donor_best), at the default donor window and Weeks to drop.
   Anything else leaves Run on; the run itself says what it skipped.
   Also off while the Dataset picker above the form names another dataset
   than the one the form holds, until Use opens it (stale).

   ES5 (docs/UI-KIT.md); reads the form, posts nothing. */
(function (root) {
  "use strict";

  // a field as the line reads it: digits are their number, anything else
  // (blank included) is dflt (routes/forecast._whole_field)
  function whole(v, dflt) {
    var t = String(v === null || v === undefined ? "" : v)
      .replace(/^\s+|\s+$/g, "");
    return /^[0-9]+$/.test(t) ? parseInt(t, 10) : dflt;
  }

  // whether o (what readRun returns) names the models its engine runs:
  // o.models, the server's words for each choice (routes/forecast
  // RUN_MODELS, in the line's data-models)
  function named(o) {
    return !!(o && o.models && o.models.hasOwnProperty(o.engine));
  }

  // the line for one state of the form (o: what readRun returns; E:
  // FluBNFEstimate); "" for nothing to say (routes/forecast.run_words)
  function runWords(E, o) {
    if (!named(o) || !(o.locations > 0))
      return "";
    var ready = o.pf === "ready";
    if (o.engine === "pf" && !ready) return "";
    if (o.engine === "all" && !ready && o.pf !== "absent") return "";
    var where = o.locations + (o.locations === 1 ? " location" : " locations");
    if (!pfRuns(o))
      return o.gh ? "Groundhog, " + where + ": " + o.gh : "";
    var sp = runSpan(E, o);
    if (!sp) return "";
    var w = E.human(sp[0], sp[1]);
    if (!w) return "";
    return o.models[o.engine] + ", " + where + ": " + w + (o.ratio ? " here" : "");
  }

  // whether a run of o (what readRun returns) runs the particle filter:
  // its engine includes it and the engine is ready
  function pfRuns(o) {
    return o.engine !== "analogue" && o.pf === "ready";
  }

  // the span runWords words for a run with the particle filter, [low,
  // high] seconds; null for any other (no particle filter, no engine, a
  // figure the form cannot give)
  function runSpan(E, o) {
    if (!named(o) || !(o.locations > 0) ||
        !pfRuns(o))
      return null;
    if (!E || !o.p || o.replicates === null || o.particles === null)
      return null;
    var n = E.nObsFor(o.anchor, o.seasonStart);
    if (n === null) return null;
    return E.span(E.seconds([n], o.locations * o.replicates, o.particles,
                            null, o.p), o.ratio, o.p.first);
  }

  // the warning under the time line when a run started now may end after
  // its round's FluSight window closes: sp the run's span (runSpan),
  // closes the close as ISO UTC and closesEt in Eastern words (the round
  // row's week_info, kept on the line as data-closes), now the clock in
  // ms. "" while the span's high end is before the close, after the
  // window has closed (the round row says so), or with nothing to go on
  function lateText(sp, closes, closesEt, now) {
    if (!sp || !closes || !isFinite(now)) return "";
    var t = Date.parse(closes);
    if (!isFinite(t) || t <= now || now + sp[1] * 1000 <= t) return "";
    return "This run may end after the FluSight window closes (" +
      (closesEt || closes) + ").";
  }

  // the Run row's digest line: the form's settings digest (what a Run of
  // it records) beside the newest archived round's run's (ref, named by
  // refName: "round 2026-11-28's run e27e6e"); "" without a digest
  function digestText(dg, ref, refName) {
    if (!dg) return "";
    var mine = "Settings digest " + dg;
    if (!ref) return mine;
    return dg === ref ? mine + ", the same as " + refName
                      : mine + "; " + refName + " had " + ref;
  }

  // what a number box holds, and so posts: its text when that is a valid
  // floating-point number (HTML), else blank. A browser's box never holds
  // "x" or "1,000"; it does hold "1e4", "2.5" and "-3"
  var HTML_FLOAT = /^-?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?$/;
  function boxValue(f) {
    var t = String(f.value === null || f.value === undefined ? "" : f.value);
    var number =
      String(f.getAttribute("type") || "").toLowerCase() === "number";
    return number && !HTML_FLOAT.test(t) ? "" : t;
  }

  // Python's str.strip() (what str.isspace() calls space), and int()'s
  // own spaces (the same but U+001C to U+001F)
  var PY_STRIP = new RegExp(
    "^[\\t\\n\\x0b-\\r\\x1c-\\x1f \\x85\\xa0\\u1680\\u2000-\\u200a\\u2028" +
    "\\u2029\\u202f\\u205f\\u3000]+|[\\t\\n\\x0b-\\r\\x1c-\\x1f \\x85\\xa0" +
    "\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000]+$", "g");
  var PY_INT_SPACE = "[\\t\\n\\x0b-\\r \\x85\\xa0\\u1680\\u2000-\\u200a" +
                     "\\u2028\\u2029\\u202f\\u205f\\u3000]";
  var PY_INT = new RegExp("^" + PY_INT_SPACE + "*([+-]?)([0-9]+)" +
                          PY_INT_SPACE + "*$");
  // the most digits Python's int() reads from text
  // (sys.int_info.default_max_str_digits)
  var PY_INT_DIGITS = 4300;

  // a model setting's whole number (Particles, Independent Runs) as the
  // server's check reads what the box posts (app/core/knobs.py _coerce,
  // as retro_progress.js knobWhole): blank is the field's data-default;
  // else stripped, commas and underscores dropped, then Python's int(),
  // within the field's min and max. null for what the check refuses
  // ("1e4", "2.5", "0"), so the line gives no figure for a run that will
  // not start (review of #93, re-check at 099907c, finding 3)
  function knobWhole(f) {
    var t = boxValue(f).replace(PY_STRIP, "");
    if (t === "") return whole(f.getAttribute("data-default"), null);
    var m = PY_INT.exec(t.replace(/[,_]/g, ""));
    if (!m || m[2].length > PY_INT_DIGITS) return null;
    var v = parseInt(m[1] + m[2], 10);
    var lo = parseFloat(f.getAttribute("min")),
        hi = parseFloat(f.getAttribute("max"));
    if (!isFinite(v) || (isFinite(lo) && v < lo) || (isFinite(hi) && v > hi))
      return null;
    return v;
  }

  // a model setting's field (data-knob) as knobWhole reads it; null when
  // the form has no such field
  function knob(form, key) {
    var el = form.querySelector('[data-knob="' + key + '"]');
    return el ? knobWhole(el) : null;
  }

  // the form as runWords reads it: the model, the locations ("all" is the
  // line's data-all; else the ticked states and US), Independent Runs,
  // particles, the anchor week (paint() keeps it on the date field),
  // Season start, and the line's data-ratio, data-pf and data-gh
  function readRun(form, line) {
    var E = root.FluBNFEstimate;
    if (!form || !line) return null;
    var p = E ? E.params(form) : null;
    var model = form.querySelector("#model-pick");
    var all = form.querySelector("#ck-all"), us = form.querySelector("#ck-us");
    var n = 0;
    if (all && all.checked) n = whole(line.getAttribute("data-all"), 0);
    else {
      n = form.querySelectorAll("input.ck-one:checked").length;
      if (us && us.checked) n += 1;
    }
    var date = form.querySelector("input[name=forecast_date]");
    var season = form.querySelector('[data-knob="run.season_start"]');
    var ratio = parseFloat(line.getAttribute("data-ratio"));
    // the names, by the Oracle step: off, the filter runs by its own
    var models = null, st = form.querySelector('[name="oracle"]');
    var names = st && st.value === "none" ? "data-models-off" : "data-models";
    try { models = JSON.parse(line.getAttribute(names) || "null"); }
    catch (e) { models = null; }
    return {p: p, engine: model ? model.value : "", locations: n,
            replicates: knob(form, "pf.replicates"),
            particles: knob(form, "pf.particles"),
            anchor: date ? (date.getAttribute("data-anchor") || "") : "",
            seasonStart: season ? season.value : "",
            ratio: ratio > 0 ? ratio : null,
            models: models, pf: line.getAttribute("data-pf") || "",
            gh: line.getAttribute("data-gh") || ""};
  }

  // the donor line for one state of the form (o: what readDonor returns);
  // "" for nothing to say. o.unit: "group-weeks" with several groups,
  // else weeks
  function donorText(o) {
    if (!o || !o.groundhog || !o.windowDefault || !o.dropDefault) return "";
    if (typeof o.count !== "number" || !(o.need > 0) || o.count >= o.need)
      return "";
    return "The Groundhog has too little history for this week (" +
      o.count + " of " + o.need + " donor " +
      (o.unit === "group-weeks" ? "group-weeks" : "weeks") + ").";
  }

  // why Run is off (o: what readDonor returns), or "" when something can
  // run: the donor model alone, short at every horizon of the anchor week
  function runWhy(o) {
    if (!o || !o.groundhogOnly || !o.windowDefault || !o.dropDefault)
      return "";
    if (typeof o.best !== "number" || !(o.need > 0) || o.best >= o.need)
      return "";
    // the notes above say why each model cannot (the donor line, the
    // filter's lock); this line says what is left to choose, if anything
    return "Run is off: no model can forecast this week." +
      (o.pfOk ? " Choose a model with the filter." : "");
  }

  // a model setting at its default: blank, or the same number
  function atDefault(form, key) {
    var el = form.querySelector('[data-knob="' + key + '"]');
    if (!el || el.disabled) return true;
    var v = String(el.value || "").replace(/^\s+|\s+$/g, "");
    return v === "" || parseFloat(v) === parseFloat(el.getAttribute("data-default"));
  }

  // the form as donorText reads it: the anchor week's count and the
  // unit from the page's counts, whether the Groundhog runs, and whether
  // the donor window and Weeks to drop are at their defaults
  function readDonor(form, counts) {
    if (!form || !counts || !counts.weeks) return null;
    var date = form.querySelector("input[name=forecast_date]");
    var a = date ? (date.getAttribute("data-anchor") || "") : "";
    var model = form.querySelector("#model-pick");
    var c = a && counts.weeks.hasOwnProperty(a) ? counts.weeks[a] : null;
    var best = counts.best || {};
    var b = a && best.hasOwnProperty(a) ? best[a] : null;
    var gh = !!model && model.value !== "pf";
    return {count: typeof c === "number" ? c : null, need: counts.need,
            best: typeof b === "number" ? b : null,
            pfOk: counts.pf_ok !== false,
            unit: counts.unit === "group-weeks" ? "group-weeks" : "weeks",
            groundhog: gh,
            // the donor model without the filter: chosen alone, or Both on
            // a dataset the filter cannot fit
            groundhogOnly: gh && (model.value !== "all" ||
                                  counts.pf_ok === false),
            windowDefault: atDefault(form, "groundhog.bandwidth"),
            dropDefault: atDefault(form, "run.weeks_to_drop")};
  }

  // keep both lines current: on every change or input in the form, a
  // preset or a mode button (they set values by script), the Model
  // settings panel's reset (ms-reset) and date follow (ms-refilter), the
  // page shown again from the history, and once the deferred scripts have
  // run (the panel fills Season start). Each waits a tick, so the page's
  // own handlers (the anchor, Season start) go first.
  function bind(doc) {
    var form = doc.getElementById("fcform");
    if (!form) return null;
    var line = doc.getElementById("fc-est");
    var late = doc.getElementById("fc-late");
    var dgLine = doc.getElementById("fc-digest");
    var alert = doc.getElementById("fc-ds-donors");
    var run = doc.getElementById("fc-run"), why = doc.getElementById("fc-runwhy");
    // the Dataset picker (outside the form) and the dataset the form holds
    var src = doc.getElementById("fc-source");
    var held = form.querySelector('input[name="dataset"]');
    function stale() {
      if (!src || !held || src.value === held.value) return "";
      var o = src.options[src.selectedIndex];
      return "Run is off: press Use to open " + (o ? o.text : "that dataset") +
        " first.";
    }
    var counts = null, data = doc.getElementById("fc-donor-data");
    if (data) {
      try { counts = JSON.parse(data.textContent || "null"); }
      catch (e) { counts = null; }
    }
    function sync() {
      if (line) {
        var rr = readRun(form, line);
        var w = runWords(root.FluBNFEstimate, rr);
        var t = line.querySelector(".uk-meta li > span:last-child");
        if (t) t.textContent = w;
        line.hidden = !w;
        if (late) {
          var lt = w ? lateText(runSpan(root.FluBNFEstimate, rr),
                                line.getAttribute("data-closes"),
                                line.getAttribute("data-closes-et"),
                                Date.now()) : "";
          // written only when it changes: the alert is a live region
          var ls = late.querySelector(".uk-alert-text");
          if (ls && lt && ls.textContent !== lt) ls.textContent = lt;
          late.hidden = !lt;
        }
      }
      var o = counts ? readDonor(form, counts) : null;
      if (alert) {
        var d = donorText(o);
        var s = alert.querySelector(".uk-alert-text");
        if (s && d) s.textContent = d;
        alert.hidden = !d;
      }
      if (run && why) {
        var r = stale() || runWhy(o);
        run.disabled = !!r;
        why.textContent = r;
      }
    }
    // the digest line: the form as Run would post it, read by the
    // server's own rules (POST /api/forecast/settings-digest, read-only);
    // only the answer for the form as it stands paints (an edit drops
    // every answer still on its way, soon), and a failed read hides the
    // line
    var dgSeq = 0, dgTimer = null;
    function digest() {
      if (!dgLine || !root.fetch || !root.FormData) return;
      var seq = ++dgSeq, body;
      try {
        body = new root.FormData(form);
        if (root.URLSearchParams) body = new root.URLSearchParams(body);
      } catch (e) {
        dgLine.hidden = true;
        return;
      }
      root.fetch("/api/forecast/settings-digest",
                 {method: "POST", body: body, credentials: "same-origin"})
        .then(function (r) { return r.json(); })
        .then(function (d) {
          if (seq !== dgSeq) return;
          var s = digestText(d && d.digest, dgLine.getAttribute("data-ref"),
                             dgLine.getAttribute("data-ref-name"));
          var e = dgLine.querySelector(".uk-meta li > span:last-child");
          if (e) e.textContent = s;
          dgLine.hidden = !s;
        })
        .catch(function () { if (seq === dgSeq) dgLine.hidden = true; });
    }
    if (!line && !alert && !why && !dgLine) return null;
    var timer = null;
    // both timers cleared before either is set: a cleared id never
    // reaches the other's new one. An edit (soon) also drops every digest
    // answer still on its way; the page's own events (again: the panel's
    // script done, the page shown, the round known) change no field and
    // only ask again, so the answer to the load's read still paints
    function soon(edit) {
      clearTimeout(timer);
      clearTimeout(dgTimer);
      timer = setTimeout(sync, 0);
      if (dgLine) {
        if (edit !== false) ++dgSeq;
        dgTimer = setTimeout(digest, 250);
      }
    }
    function again() { soon(false); }
    ["change", "input", "click", "fc-form-change", "ms-reset"]
      .forEach(function (ev) { form.addEventListener(ev, soon); });
    form.addEventListener("fc-round", again);
    // the late warning follows the clock on a page left open
    if (late && typeof setInterval === "function")
      setInterval(function () { sync(); }, 60000);
    if (src) src.addEventListener("change", soon);
    Array.prototype.forEach.call(form.querySelectorAll("details[data-scope]"),
      function (d) { d.addEventListener("ms-refilter", soon); });
    // deferred, this runs before DOMContentLoaded and the panel's script
    if (doc.readyState !== "complete")
      doc.addEventListener("DOMContentLoaded", again);
    if (root.addEventListener) root.addEventListener("pageshow", again);
    sync();
    digest();
    return {sync: sync};
  }

  var FluBNFForecastForm = {runWords: runWords, readRun: readRun,
                            runSpan: runSpan, lateText: lateText,
                            digestText: digestText,
                            donorText: donorText, readDonor: readDonor,
                            runWhy: runWhy,
                            whole: whole, bind: bind};
  root.FluBNFForecastForm = FluBNFForecastForm;
  if (typeof module !== "undefined" && module.exports)
    module.exports = FluBNFForecastForm;
  if (typeof document !== "undefined" && document.getElementById) {
    if (document.readyState === "loading")
      document.addEventListener("DOMContentLoaded",
                                function () { bind(document); });
    else bind(document);
  }
})(typeof window !== "undefined" ? window
   : typeof globalThis !== "undefined" ? globalThis : this);

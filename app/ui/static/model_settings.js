/* The Model settings panel (templates/_model_settings.html): the live
   count of changed settings in its summary ("3 changed"; with the
   override, how a modified run's files will be named; nothing while every
   setting is at its default), each group's "N changed", the rows
   that do not apply to the chosen engine hidden (the server ignores them
   too, and never records them; their fields are still posted, so the form
   keeps them for the next run, but never checked), the Groundhog's donor
   weights off while no auxiliary bank is chosen, "Reset to defaults",
   the override's reason shown and required when its box is ticked, and a
   value the browser refuses shown even inside a closed fold. The server
   is the authority; this only keeps the page honest while the form is
   filled in.

   Every panel on the page is its own (the Retrospective tab holds the
   FluSight replay's and the own-data replay's); a panel's parts are found
   inside it, never by a page-wide id. data-engine names the model select
   a panel follows (default: #model-pick or #retro-engine in its form);
   data-kind (set by the page) hides the rows marked data-only for another
   kind of data, and a group whose rows are all hidden hides too. The
   panel opens or closes as the user left it this session (sessionStorage,
   per page and panel); a run forgets it, so the page after a run shows
   the panel closed unless the server refused its settings. Opened near
   the window's foot (by a click, or by a refusal), the page brings it
   into view. Loading the script twice sets nothing up twice. */
(function () {
  function init(box) {
    if (box.dataset.msReady) return;
    box.dataset.msReady = '1';
    var form = box.closest('form');
    // the summary's count of changed settings (quiet words)
    var total = box.querySelector('summary > .fc-ms-state');
    // and under it, the changed settings with their values
    var list = box.querySelector('summary > .fc-ms-list');
    var ovr = box.querySelector('.ms-override');
    var tick = box.querySelector('input[name=submit_modified]');
    var reason = box.querySelector('input[name=modified_reason]');
    var why = box.querySelector('.ms-why');
    var reset = box.querySelector('.ms-head > button');
    var inputs = Array.prototype.slice.call(box.querySelectorAll('[data-knob]'));

    // August 1 of the forecast date's season (RunSpec's rule); the
    // retrospective's season start is August 1 of the season name
    function seasonDefault() {
      var d = form && form.querySelector('input[name=forecast_date]');
      var s = form && form.querySelector('select[name=season]');
      // the week the run anchors on (the Forecast page sets data-anchor),
      // not the typed day: a September day anchors on July's data
      var day = d ? (d.dataset.anchor || d.value || '') : '';
      var m = day.match(/^(\d{4})-(\d{2})/);
      if (m) return ((+m[2] >= 8) ? +m[1] : +m[1] - 1) + '-08-01';
      m = s ? (s.value || '').match(/^(\d{4})-/) : null;
      return m ? m[1] + '-08-01' : '';
    }
    // Season start shows its default (a blank date field reads as today in
    // some browsers); it follows the date until someone types their own.
    // `picked`: a season was picked (the Retrospective form). An August 1
    // in the box then goes with it, whichever season's: it is the default,
    // or no date the season takes, and a page come back to holds the
    // filled value without its mark (data-auto)
    function syncSeason(picked) {
      inputs.forEach(function (el) {
        if (el.dataset.knob !== 'run.season_start') return;
        var d = seasonDefault();
        if (el.value === '' || el.value === el.dataset.auto
            || (picked && /-08-01$/.test(el.value))) {
          el.value = d;
          el.dataset.auto = d;
        }
      });
    }
    function nums(v) {
      return String(v).split(',').map(function (x) { return parseFloat(x); });
    }
    // the server draws the panel by this same rule (app/core/knobs.py
    // mark_changed, _held, _differs), so the page as served says what this
    // says before any change: change one, change the other
    function isModified(el) {
      if (el.disabled) return false;
      if (el.dataset.optional) return false;           // adds hub rows only
      if (idle(el.dataset.knob)) return false;
      var v = String(el.value || '').trim(), d = el.dataset.default || '';
      if (el.dataset.knob === 'run.season_start') return v !== '' && v !== seasonDefault();
      if (v === '') return false;                      // blank means the default
      if (el.type === 'number') return parseFloat(v) !== parseFloat(d);
      if (el.dataset.knob.indexOf('pf.prior.') === 0) {
        var a = nums(v), b = nums(d);
        return a.length !== b.length || a.some(function (x, i) { return x !== b[i]; });
      }
      return v !== d;
    }
    // settings that act only beside another one change nothing while that
    // one is at 0, so the run does not record them (knobs.NEEDS)
    var NEEDS = {
      'output.tail_mode': 'output.tail_cap',
      'output.tail_floor': 'output.tail_cap',
      'output.tail_level': 'output.tail_cap',
      'oracle.stage_side': 'oracle.stage_sd',
      'groundhog.stage_side': 'groundhog.stage_sd'
    };
    function idle(key) {
      var need = NEEDS[key] && box.querySelector('[data-knob="' + NEEDS[key] + '"]');
      return !!need && !(parseFloat(String(need.value || '').trim()
                                    || need.dataset.default) > 0);
    }
    // no auxiliary donor bank is the bare, pooled analogue: the pool
    // weight, the own-state weight and the size-matched kernel do not apply
    // to it, so their rows are off (a disabled field posts nothing, the run
    // is that form, and the Run row's comparison skips them)
    var BARE = ['groundhog.aux_weight', 'groundhog.own_share', 'groundhog.kernel_sd'];
    var aux = box.querySelector('[data-knob="groundhog.aux"]');
    function bare() {
      var off = !!aux && aux.value === 'none';
      inputs.forEach(function (el) {
        if (BARE.indexOf(el.dataset.knob) >= 0) el.disabled = off;
      });
    }
    function engineSelect() {
      if (box.dataset.engine) return document.getElementById(box.dataset.engine);
      return form && (form.querySelector('#model-pick') || form.querySelector('#retro-engine'));
    }
    function members() {
      var e = engineSelect();
      var v = e ? e.value : 'all';
      if (v === 'analogue') return ['analogue'];
      if (v === 'pf' && e.id === 'model-pick') return ['pf'];
      return ['pf', 'analogue'];                     // the retro "pf" runs both
    }
    function applies(node, ms) {
      return (node.dataset.affects || '').split(' ').some(function (m) {
        return ms.indexOf(m) >= 0;
      });
    }
    // a hidden row's field is still posted (the next run's form keeps its
    // value) but never checked: its limits wait in data-ms-min, -max and
    // -step while the row is hidden, so a value out of range there never
    // blocks Run models unseen
    var LIMITS = {min: 'msMin', max: 'msMax', step: 'msStep'};
    function setLimits(row, on) {
      row.querySelectorAll('[data-knob]').forEach(function (el) {
        Object.keys(LIMITS).forEach(function (a) {
          var kept = LIMITS[a];
          if (!on && !(kept in el.dataset) && el.hasAttribute(a)) {
            el.dataset[kept] = el.getAttribute(a);
            if (a === 'step') el.setAttribute('step', 'any');
            else el.removeAttribute(a);
          } else if (on && kept in el.dataset) {
            el.setAttribute(a, el.dataset[kept]);
            delete el.dataset[kept];
          }
        });
      });
    }
    // the Oracle step's own settings go with it: off (the form's control),
    // the run takes and records none of them (knobs.applies)
    function stepOff() {
      var s = form && form.querySelector('select[name="oracle"]');
      return !!s && s.value === 'none';
    }
    function filter() {
      var ms = members(), kind = box.dataset.kind || '', off = stepOff();
      box.querySelectorAll('.ms-row').forEach(function (n) {
        n.hidden = !applies(n, ms) || (off && !!n.dataset.step)
          || !!(kind && n.dataset.only && n.dataset.only !== kind);
        setLimits(n, !n.hidden);
      });
      box.querySelectorAll('.ms-group').forEach(function (g) {
        var rows = Array.prototype.slice.call(g.querySelectorAll('.ms-row'));
        g.hidden = !applies(g, ms)
          || (rows.length > 0 && rows.every(function (n) { return n.hidden; }));
      });
      // a group's "N more" fold hides with its last applying row
      box.querySelectorAll('.ms-more').forEach(function (f) {
        var rows = Array.prototype.slice.call(f.querySelectorAll('.ms-row'));
        f.hidden = rows.length > 0 && rows.every(function (n) { return n.hidden; });
      });
    }
    function update() {
      // each field off its default is marked on its row (ms-changed)
      inputs.forEach(function (el) {
        var row = el.closest('.ms-row');
        if (row) row.classList.toggle('ms-changed', isModified(el));
      });
      var changed = inputs.filter(function (el) {
        return !el.closest('[hidden]') && isModified(el);
      }), n = changed.length, any = n > 0;
      // with the override, the summary says how the files will be named
      // (the box starts unticked each run)
      var word = !any ? '' : n + ' changed' + (!tick ? ''
        : ' · ' + (tick.checked ? 'hub names' : 'non-hub names'));
      if (total && total.textContent !== word) total.textContent = word;
      // each as its row shows it: its label, then its value (a choice by
      // its words), as the page first drew them (_model_settings.html)
      var items = changed.map(function (el) {
        var l = el.id && box.querySelector('label[for="' + el.id + '"]');
        var v = String(el.value || '').trim();
        if (el.tagName === 'SELECT') {
          var o = el.options[el.selectedIndex];
          if (o) v = o.text.replace(/ \(default\)$/, '').trim();
        }
        return (l ? l.textContent.trim() : el.dataset.knob) + ' ' + v;
      }).join(' \u00b7 ');
      if (list && list.textContent !== items) list.textContent = items;
      // each group's summary counts its changed rows
      box.querySelectorAll('.ms-group').forEach(function (g) {
        var n = g.querySelectorAll('.ms-row.ms-changed:not([hidden])').length;
        var c = g.querySelector('.ms-n');
        if (c) { c.hidden = !n; c.textContent = n + ' changed'; }
      });
      if (ovr) ovr.hidden = !any;
      if (why) why.hidden = !(tick && tick.checked);
      if (reason) reason.required = !!(any && tick && tick.checked);
    }
    if (reset) reset.addEventListener('click', function () {
      // the bank first: its default turns the donor weights back on
      if (aux) { aux.value = aux.dataset.default || ''; bare(); }
      inputs.forEach(function (el) {
        if (!el.disabled) el.value = el.dataset.default || '';
      });
      syncSeason();
      if (tick) tick.checked = false;
      if (reason) reason.value = '';
      update();
      // a refusal of the values just reset says nothing about these
      var said = box.querySelector('.fc-ms-refused');
      if (said) said.hidden = true;
      // values set by script fire no change: tell what follows them (the
      // Forecast tab's Data issues box)
      box.dispatchEvent(new CustomEvent('ms-reset', {bubbles: true}));
    });
    // open or closed as the user left it this session; the server opens
    // it only on the page after a refusal over its settings
    // (data-refused), which a close stored earlier never undoes. A click
    // on the summary is the user's choice, never a page render
    var memo = 'ms-open:' + location.pathname + ':' + (box.id || '');
    try {
      var left = sessionStorage.getItem(memo);
      if (left === '1') box.open = true;
      else if (left === '0' && !box.hasAttribute('data-refused')) box.open = false;
    } catch (e) {}
    var sum = box.querySelector('summary');
    // opened with its summary near the window's foot, where the Run row
    // is then held (forecast.css), the panel would open out of sight: the
    // page brings the summary to the top
    var runrow = form && form.querySelector('.fc-runrow');
    function reveal(smooth) {
      if (!sum || !box.open) return;
      var foot = innerHeight - (runrow ? runrow.getBoundingClientRect().height : 0);
      if (sum.getBoundingClientRect().bottom + 96 <= foot) return;
      var calm = window.matchMedia
        && matchMedia('(prefers-reduced-motion: reduce)').matches;
      sum.scrollIntoView({block: 'start',
                          behavior: smooth && !calm ? 'smooth' : 'auto'});
    }
    if (sum) sum.addEventListener('click', function () {
      setTimeout(function () {
        try { sessionStorage.setItem(memo, box.open ? '1' : '0'); } catch (e) {}
        // after base.html's click guard, which holds the scroll for two
        // frames after any click
        requestAnimationFrame(function () {
          requestAnimationFrame(function () { reveal(true); });
        });
      }, 0);
    });
    // the page after a refusal: the open panel and its message in view
    if (box.hasAttribute('data-refused')) {
      if (document.readyState === 'complete') reveal(false);
      else addEventListener('load', function () { reveal(false); });
    }
    if (form) {
      // a run forgets the choice: the page after it (and its automatic
      // reload when the run ends) shows the panel as the server renders it
      form.addEventListener('submit', function () {
        try { sessionStorage.removeItem(memo); } catch (e) {}
      });
      // a value the browser refuses inside a closed fold (the panel, a
      // group, its "N more"): open each and show the browser's message
      // there (a field in a closed fold shows none, so Run models seemed
      // to do nothing)
      var reporting = false;
      var shutAround = function (el) {
        var out = [], d = el.parentElement.closest('details');
        while (d && box.contains(d)) {
          if (!d.open) out.push(d);
          d = d.parentElement && d.parentElement.closest('details');
        }
        return out;
      };
      form.addEventListener('invalid', function (e) {
        var el = e.target;
        if (!box.contains(el)) return;
        var shut = shutAround(el);
        if (!shut.length && !reporting) return;
        e.preventDefault();
        if (reporting) return;
        reporting = true;
        shut.forEach(function (d) { d.open = true; });
        setTimeout(function () {
          reporting = false;
          try { el.reportValidity(); } catch (x) {}
        }, 0);
      }, true);
    }
    if (aux) aux.addEventListener('change', bare);
    box.addEventListener('input', update);
    box.addEventListener('change', update);
    if (form) form.addEventListener('change', function (e) {
      var t = e.target;
      if (t && (t === engineSelect() || t.id === 'model-pick' || t.id === 'retro-engine'
                || t.name === 'oracle'
                || t.name === 'forecast_date' || t.name === 'season'
                || t.name === 'dataset')) {
        syncSeason(t.name === 'season'); filter(); update();
      }
    });
    // the page says the kind of data changed (the own-data replay's
    // dataset select): refilter without waiting for a form change
    box.addEventListener('ms-refilter', function () { syncSeason(); filter(); update(); });
    // Back puts the fields' values back after this ran, with no event
    if (typeof addEventListener === 'function')
      addEventListener('pageshow', function () { bare(); filter(); update(); });
    bare(); syncSeason(); filter(); update();
  }
  document.querySelectorAll('details[data-scope]').forEach(init);
})();

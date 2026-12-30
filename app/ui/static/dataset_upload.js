/* The upload box (templates/_dataset_upload.html), wherever it is placed:
   two drop zones in one form. The first takes one weekly CSV (posted as
   "file"); the second several dated snapshot files, chosen, dropped, or a
   folder (chosen by its folder link, or dropped), posted as "snapshots",
   each under its folder path so the name can be the folder's; a folder
   gives its CSV, TSV and TXT files. Several files or a folder dropped on
   the first zone go to the second (the status line says so), and files
   chosen in one zone clear the other. Whatever was chosen is checked at
   once (POST /data/datasets/check, nothing stored) and the result box
   shows every problem, a column mapping, or a preview; changing the
   kind, the target, the locations file or a column checks again. The
   name follows the file's name (with the chosen target of a file that
   holds several) until
   typed; the kind shows what the values say until picked by hand (and
   is posted as "from the values", kind_auto=1, until then), back to
   "from the values" when a re-check finds they say nothing, and new
   files forget a kind picked for the last ones. A column or target
   select inside the result keeps the focus across its re-check: the
   result stays up (dimmed) and the same select is focused in the new
   one. A short status line (role=status) says what the check found; the
   result itself is not a live region, so it is not read out each time.
   While a check runs the result box holds the UI kit's sliding bar,
   labelled with what is checked; a check that fails, or a folder with
   no tables, is a kit alert line (static/ui-kit.css).
   "Try the template" (under the first zone, shown where a fetched file
   can be held by the input) puts the template CSV there as if chosen.
   The preview's buttons submit the form itself (POST /data/datasets),
   which stores the files and opens them where they are needed. A closed
   <details> around the box opens when a file is dragged over it. Files
   dropped elsewhere on the page are ignored instead of replacing the
   page. */
(function () {
  'use strict';

  var TABLES = /\.(csv|tsv|txt)$/i;
  var NO_TABLES = 'That folder holds no CSV, TSV or TXT files.';

  function esc(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;')
      .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  // the UI kit's progress bar and alert (templates/_tips.html), built by
  // window.FluBNFUI (static/tips.js): the result box is filled by script.
  // Without the kit's script, the words alone
  function busyBar(text) {
    var ui = window.FluBNFUI;
    return ui && ui.progress ? ui.progress(text) : esc(text);
  }

  function alertLine(text) {
    var ui = window.FluBNFUI;
    return ui && ui.alert ? ui.alert('error', text, '', null, '') : esc(text);
  }

  function hasFiles(e) {
    var t = e.dataTransfer && e.dataTransfer.types;
    return !!t && Array.prototype.indexOf.call(t, 'Files') >= 0;
  }

  function list(fs) {
    return fs ? Array.prototype.slice.call(fs) : [];
  }

  // a file's name with its folder, when it came from one
  function pathOf(f) {
    return f.flubnfPath || f.webkitRelativePath || f.name;
  }

  function tables(fs) {
    return fs.filter(function (f) { return TABLES.test(f.name); });
  }

  // a file built in the page can be put in a file input: fetch, and the
  // File and DataTransfer constructors (Safari before 14.1 lacks the
  // last), checked by building one
  function canHold() {
    try {
      if (typeof fetch !== 'function') return false;
      var dt = new DataTransfer();
      dt.items.add(new File(['x'], 'x.csv', {type: 'text/csv'}));
      return dt.files.length === 1;
    } catch (err) {
      return false;
    }
  }

  // a dropped folder's files (walked to any depth), or null when nothing
  // dropped is a folder; entries must be taken while the drop event runs
  function folderFiles(dt) {
    var items = dt && dt.items, entries = [], i, en;
    if (!items || !items.length) return null;
    for (i = 0; i < items.length; i++) {
      en = items[i].webkitGetAsEntry ? items[i].webkitGetAsEntry() : null;
      if (en) entries.push(en);
    }
    if (!entries.some(function (x) { return x.isDirectory; })) return null;
    function walk(en) {
      if (en.isFile) {
        return new Promise(function (res) {
          en.file(function (f) {
            f.flubnfPath = en.fullPath.replace(/^\//, '');
            res([f]);
          }, function () { res([]); });
        });
      }
      if (!en.isDirectory) return Promise.resolve([]);
      var reader = en.createReader(), all = [];
      return new Promise(function (res) {
        (function more() {
          reader.readEntries(function (batch) {
            if (batch.length) { all.push.apply(all, batch); more(); return; }
            Promise.all(all.map(walk)).then(function (xs) {
              res([].concat.apply([], xs));
            });
          }, function () { res([]); });
        })();
      });
    }
    return Promise.all(entries.map(walk)).then(function (xs) {
      return tables([].concat.apply([], xs)).sort(function (a, b) {
        return pathOf(a) < pathOf(b) ? -1 : pathOf(a) > pathOf(b) ? 1 : 0;
      });
    });
  }

  function init(form) {
    // the two zones: 'one' (one CSV) and 'snap' (snapshot files)
    var boxes = {
      one: {input: form.querySelector('[data-one]'),
            zone: form.querySelector('[data-drop="one"]')},
      snap: {input: form.querySelector('[data-snap]'),
             zone: form.querySelector('[data-drop="snap"]')}
    };
    var folder = form.querySelector('[data-folder]');
    var name = form.querySelector('[data-name]');
    var kind = form.querySelector('[data-kind]');
    var auto = form.querySelector('[data-kind-auto]');
    var loc = form.querySelector('[data-loc]');   // the locations file
    var out = form.querySelector('[data-result]');
    var status = form.querySelector('[data-dsup-status]');
    var go = form.querySelector('.dsup-go button');
    var fold = form.closest('details');
    var which = 'one';           // the zone whose files are checked
    var dropped = null;          // files its input could not take
    var autoName = '';           // the name last filled in from a file name
    var kindChosen = false;      // the kind was picked by hand (this file)
    var lead = '';               // said before the next check's status
    var seq = 0;
    if (!boxes.one.input || !boxes.one.zone || !boxes.snap.input
        || !boxes.snap.zone || !out || form.dataset.dsupReady) return;
    form.dataset.dsupReady = '1';
    form.classList.add('js');
    if (go) go.disabled = true;  // the preview's buttons submit instead
    ['one', 'snap'].forEach(function (k) {
      boxes[k].shown = boxes[k].zone.querySelector('[data-file]');
    });

    function current() {
      if (dropped && dropped.length) return dropped;
      return list(boxes[which].input.files);
    }

    function stem(n) {
      return n.replace(/^.*[\\/]/, '').replace(/\.[^.]*$/, '').slice(0, 80);
    }

    // what a zone says was chosen: a file's name, or how many
    function said(fs) {
      if (fs.length === 1) return fs[0].name;
      var p = pathOf(fs[0]), dir = p.indexOf('/') > 0 ? p.split('/')[0] : '';
      return fs.length + ' files' + (dir ? ' from ' + dir : '');
    }

    function say(text) {
      if (status) status.textContent = text;
    }

    // the other zone forgets what it held
    function clear(k) {
      var b = boxes[k];
      try { b.input.value = ''; } catch (err) { /* older engines */ }
      if (b.shown) b.shown.textContent = '';
      b.zone.classList.remove('picked');
    }

    function picked(k, fs, note) {
      if (!fs || !fs.length) return;
      which = k;
      lead = note ? note + ' ' : '';
      clear(k === 'one' ? 'snap' : 'one');
      form.classList.add('has-file');
      boxes[k].zone.classList.add('picked');
      if (boxes[k].shown) boxes[k].shown.textContent = said(fs);
      if (name && (!name.value || name.value === autoName)) {
        // snapshots: the check answers with the folder's name
        autoName = k === 'one' ? stem(fs[0].name) : '';
        name.value = autoName;
      }
      if (kind) {                // new files: their own values decide
        kindChosen = false;
        kind.value = '';
        if (auto) auto.value = '';
      }
      out.innerHTML = '';        // new files: forget the old target/columns
      check();
    }

    // put files in zone k's input when it can hold them (a native submit
    // then posts them), else keep them for the submit below
    function hold(k, fs) {
      var input = boxes[k].input;
      dropped = null;
      try {
        if (typeof DataTransfer !== 'undefined') {
          var dt = new DataTransfer();
          fs.forEach(function (f) { dt.items.add(f); });
          input.files = dt.files;
        } else {
          input.files = fs;
        }
      } catch (err) { /* older engines */ }
      if (!input.files || input.files.length !== fs.length) dropped = fs;
    }

    // the control inside the result that had the focus, found again in
    // the new result by its id; else its first select or action button
    function refocus(id) {
      var el = id ? document.getElementById(id) : null;
      if (!el || !out.contains(el)) {
        el = out.querySelector('select, .dsup-actions button');
      }
      if (!el) {
        out.setAttribute('tabindex', '-1');
        el = out;
      }
      el.focus();
    }

    // the form's fields with the chosen files: one CSV as "file",
    // snapshots as "snapshots", each under its folder path
    function body(fs) {
      var fd = new FormData(form);
      fd.delete('file');
      fd.delete('snapshots');
      if (which === 'one') {
        fd.set('file', fs[0], fs[0].name);
      } else {
        fs.forEach(function (f) { fd.append('snapshots', f, pathOf(f)); });
      }
      return fd;
    }

    function check() {
      var fs = current();
      if (!fs.length) return;
      var fd = body(fs);
      fd.delete('next');
      var my = ++seq;
      var act = document.activeElement;
      var keep = act && act !== out && out.contains(act) ? act.id : null;
      var what = said(fs);
      form.setAttribute('aria-busy', 'true');
      say(lead + 'Checking ' + what + '…');
      if (keep === null) {
        out.innerHTML = busyBar('Checking ' + what);
      }
      fetch('/data/datasets/check?where=' + encodeURIComponent(
        form.dataset.where || 'data') + (form.dataset.then ?
        '&then=' + encodeURIComponent(form.dataset.then) : ''),
        {method: 'POST', body: fd,
        headers: {'Accept': 'application/json'}})
        .then(function (r) { return r.json(); })
        .then(function (j) {
          if (my !== seq) return;          // a newer check superseded this
          out.innerHTML = j.html || '';
          if (keep !== null) refocus(keep);
          if (name && j.name && (!name.value || name.value === autoName)) {
            autoName = j.name;     // the file's name, with its target
            name.value = autoName;
          }
          if (kind && !kindChosen) {   // what these values say, or nothing
            kind.value = j.inferred_kind || '';
            if (auto) auto.value = j.inferred_kind ? '1' : '';
          }
          say(lead + (j.status || ''));
          lead = '';
        })
        .catch(function () {
          if (my !== seq) return;
          var msg = 'The files could not be checked; choose them again.';
          if (fs.length === 1) {
            msg = 'The file could not be checked; choose it again.';
          }
          out.innerHTML = alertLine(msg);
          if (keep !== null) refocus(null);
          say(msg);
        })
        .then(function () {
          if (my === seq) form.removeAttribute('aria-busy');
        });
    }

    function none() {
      say(NO_TABLES);
      out.innerHTML = alertLine(NO_TABLES);
    }

    // snapshot files, from anywhere: held by the snapshot zone and checked
    function snapshots(fs, moved) {
      fs = tables(fs);
      if (!fs.length) { none(); return; }
      hold('snap', fs);
      picked('snap', fs, moved ? fs.length + ' files: checked together as '
        + 'snapshots, in the snapshot box.' : '');
    }

    boxes.one.input.addEventListener('change', function () {
      dropped = null;
      picked('one', list(boxes.one.input.files));
    });
    boxes.snap.input.addEventListener('change', function () {
      dropped = null;
      picked('snap', list(boxes.snap.input.files));
    });
    // "Try the template": the template CSV fetched and held by the first
    // zone's input as if chosen (a native submit then posts it), then
    // checked; shown only where a fetched file can be held so (else the
    // Template CSV link is the way). type=button: it never submits
    var tryBtn = form.querySelector('[data-try-template]');
    if (tryBtn && canHold()) {
      tryBtn.hidden = false;
      tryBtn.addEventListener('click', function () {
        var src = tryBtn.getAttribute('data-src') || '';
        tryBtn.disabled = true;
        fetch(src).then(function (r) {
          if (!r.ok) throw new Error('HTTP ' + r.status);
          return r.blob();
        }).then(function (b) {
          var f = new File([b], src.replace(/^.*\//, ''), {type: 'text/csv'});
          hold('one', [f]);
          picked('one', [f]);
        }).catch(function () {
          var msg = 'The template could not be read; use the Template CSV '
            + 'link instead.';
          out.innerHTML = alertLine(msg);
          say(msg);
        }).then(function () { tryBtn.disabled = false; });
      });
    }
    if (folder) folder.addEventListener('change', function () {
      var fs = list(folder.files);
      folder.value = '';
      snapshots(fs, false);
    });
    if (kind) kind.addEventListener('change', function () {
      kindChosen = true;
      if (auto) auto.value = '';
      check();
    });
    if (loc) loc.addEventListener('change', check);
    if (name) name.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') { e.preventDefault(); check(); }
    });
    out.addEventListener('change', function (e) {
      if (e.target && e.target.hasAttribute('data-recheck')) check();
    });

    // drag and drop: each zone, and a closed fold around the box (which
    // opens; files dropped on it go where their count says)
    function dropOn(k, e) {
      if (!hasFiles(e)) return;
      e.preventDefault();
      e.stopPropagation();
      leave();
      var walked = folderFiles(e.dataTransfer);
      if (walked) {                  // a folder (or several): its tables
        say('Reading the folder…');
        walked.then(function (fs) {
          if (!fs.length) { none(); return; }
          snapshots(fs, k === 'one');
        });
        return;
      }
      var fs = list(e.dataTransfer.files);
      if (!fs.length) return;
      if (k === 'snap' || fs.length > 1) {
        snapshots(fs, k !== 'snap');
        return;
      }
      hold('one', fs);
      picked('one', fs);
    }
    function leave() {
      boxes.one.zone.classList.remove('over');
      boxes.snap.zone.classList.remove('over');
    }
    ['one', 'snap'].forEach(function (k) {
      var zone = boxes[k].zone;
      function over(e) {
        if (!hasFiles(e)) return;
        e.preventDefault();
        e.stopPropagation();
        leave();
        zone.classList.add('over');
      }
      zone.addEventListener('dragenter', over);
      zone.addEventListener('dragover', over);
      zone.addEventListener('dragleave', leave);
      zone.addEventListener('drop', function (e) { dropOn(k, e); });
    });
    if (fold) {
      var foldOver = function (e) {
        if (!hasFiles(e)) return;
        e.preventDefault();
        if (!fold.open) fold.open = true;
      };
      fold.addEventListener('dragenter', foldOver);
      fold.addEventListener('dragover', foldOver);
      fold.addEventListener('dragleave', leave);
      fold.addEventListener('drop', function (e) { dropOn('one', e); });
    }

    // files an input could not hold are posted by hand
    form.addEventListener('submit', function (e) {
      if (!dropped || !dropped.length) return;
      e.preventDefault();
      var fd = body(dropped);
      var sub = e.submitter;
      if (sub && sub.name) fd.set(sub.name, sub.value);
      fetch(form.action, {method: 'POST', body: fd})
        .then(function (r) {
          if (r.redirected) { location.href = r.url; return null; }
          return r.text();
        })
        .then(function (html) {
          if (html === null) return;
          document.open(); document.write(html); document.close();
        });
    });
  }

  // a file dropped outside a zone must not replace the console
  if (!window.__dsupGuard) {
    window.__dsupGuard = true;
    window.addEventListener('dragover', function (e) {
      if (hasFiles(e)) e.preventDefault();
    });
    window.addEventListener('drop', function (e) {
      if (hasFiles(e)) e.preventDefault();
    });
  }

  function start() {
    document.querySelectorAll('form[data-dsup]').forEach(init);
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start);
  } else {
    start();
  }
})();

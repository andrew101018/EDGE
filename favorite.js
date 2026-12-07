/* Edge Football - favorite team (item 23).
   The choice lives only on the visitor's device (localStorage), no account and no tracking.
   The favorite team's matches and news float to the top of the home and matches lists. */
(function () {
  var FAV_KEY = 'edgeFavTeam';

  function getFav() {
    try { return localStorage.getItem(FAV_KEY) || ''; } catch (e) { return ''; }
  }
  function setFav(v) {
    try {
      if (v) localStorage.setItem(FAV_KEY, v); else localStorage.removeItem(FAV_KEY);
    } catch (e) {}
  }

  /* Every spelling of the favorite we can name: the value itself, its Arabic label,
     and the map's other names for it. Cards render the Arabic label, so the label is
     what floating actually has to match. */
  function favAliases(name) {
    var out = [name];
    function push(v) { if (v && out.indexOf(v) === -1) out.push(v); }
    try {
      if (typeof AR2EN === 'object' && AR2EN[name]) push(AR2EN[name]);
      if (typeof arClub === 'function') push(arClub(name));
      if (typeof e2aMap === 'function') push(e2aMap()[(name || '').toLowerCase()]);
    } catch (e) {}
    return out;
  }

  /* One option per club, labelled in Arabic and sorted in Arabic order. The shared
     club map folds "Ajax" / "Ajax Amsterdam", "AFC Bournemouth" / "Bournemouth" and the
     rest onto one label, so the picker stops listing the same club twice and stops
     showing Latin names on an Arabic page. The option's value stays the name the data
     uses, so floating the favourite still finds its cards. */
  function collectTeams() {
    var byLabel = new Map();
    function add(n) {
      n = (n || '').trim();
      if (!n) return;
      var label = n;
      try { if (typeof arClub === 'function') label = arClub(n); } catch (e) {}
      if (!byLabel.has(label)) byLabel.set(label, n);
    }
    var tables = (typeof DATA === 'object' && DATA && DATA.tables) || {};
    Object.keys(tables).forEach(function (lg) {
      (tables[lg] || []).forEach(function (r) { if (r) add(r.team || r.name); });
    });
    (typeof MATCHES !== 'undefined' ? MATCHES : []).forEach(function (g) {
      (g.items || []).forEach(function (m) { [m.home, m.away].forEach(add); });
    });
    return Array.from(byLabel.entries())
      .map(function (e) { return { value: e[1], label: e[0] }; })
      .sort(function (a, b) { return a.label.localeCompare(b.label, 'ar'); });
  }

  function floatFirst(container, selector) {
    var fav = getFav();
    if (!fav || !container) return 0;
    var aliases = favAliases(fav);
    var byParent = new Map();
    Array.prototype.forEach.call(container.querySelectorAll(selector), function (el) {
      var t = el.textContent || '';
      var hit = aliases.some(function (a) { return a && t.indexOf(a) !== -1; });
      if (hit) {
        var p = el.parentElement;
        if (!byParent.has(p)) byParent.set(p, []);
        byParent.get(p).push(el);
      }
    });
    var n = 0;
    byParent.forEach(function (els, p) {
      var set = new Set(els);
      var ref = null;
      for (var c = p.firstElementChild; c; c = c.nextElementSibling) {
        if (!set.has(c) && !c.classList.contains('live-title')) { ref = c; break; }
      }
      els.forEach(function (el) { p.insertBefore(el, ref); n++; });
    });
    return n;
  }

  function ensurePicker() {
    var sec = document.getElementById('sec-home');
    if (!sec) return;
    var bar = document.getElementById('favBar');
    if (bar) {
      var sel0 = document.getElementById('favSelect');
      if (sel0 && sel0.options.length <= 1 && collectTeams().length) fillOptions(sel0);
      return;
    }
    bar = document.createElement('div');
    bar.id = 'favBar';
    bar.style.cssText = 'display:flex;align-items:center;gap:12px;background:#1b1e24;border:1px solid #ff8a1f;border-radius:12px;padding:10px 14px;margin:0 0 12px;font-size:.9em;';
    var label = document.createElement('span');
    label.style.cssText = 'color:#ff8a1f;font-weight:bold;white-space:nowrap;';
    label.textContent = '⭐ فريقك المفضل';
    var sel = document.createElement('select');
    sel.id = 'favSelect';
    sel.setAttribute('aria-label', 'اختار فريقك المفضل');
    sel.style.cssText = 'flex:1;min-width:0;background:#0b0d10;color:#f4f1ea;border:1px solid #3a3f48;border-radius:8px;padding:9px 16px 9px 30px;font-family:inherit;font-size:15px;font-weight:600;text-align:right;direction:rtl;';
    fillOptions(sel);
    sel.addEventListener('change', function () {
      setFav(sel.value);
      sel.style.color = sel.value ? '#f4f1ea' : '#a8a29a';
      /* Re-render the natural order first, then float the new favorite - so clearing
         or switching teams never leaves a stale floated order behind. */
      try { if (typeof window.renderHomeMatches === 'function') window.renderHomeMatches(); } catch (e) {}
      try { if (typeof window.renderMatches === 'function') window.renderMatches(); } catch (e) {}
      try {
        if (typeof window.renderEditorialNews === 'function' && typeof DATA === 'object' && DATA) {
          window.renderEditorialNews((DATA.news || []).slice(0, 4));
        }
      } catch (e) {}
      /* the wrapped renders above already call applyFav(); call it once more as a safety net */
      applyFav();
      if (typeof edgeToast === 'function') {
        var picked = sel.value ? (sel.options[sel.selectedIndex] || {}).text || sel.value : '';
        edgeToast(picked ? ('تمام! ' + picked + ' فريقك ⭐') : 'اتشال الفريق المفضل');
      }
    });
    bar.appendChild(label);
    bar.appendChild(sel);
    sec.insertBefore(bar, sec.firstElementChild);
    /* site/club-ar.json lands after the first paint; refill so the labels are Arabic */
    [600, 1500, 3500].forEach(function (d) { setTimeout(function () { fillOptions(sel); }, d); });
  }

  function fillOptions(sel) {
    var cur = getFav();
    sel.innerHTML = '<option value="" style="color:#a8a29a">اختار فريقك...</option>';
    collectTeams().forEach(function (t) {
      var o = document.createElement('option');
      o.value = t.value;
      o.textContent = t.label;
      sel.appendChild(o);
    });
    sel.value = cur;
    sel.style.color = cur ? '#f4f1ea' : '#a8a29a';
  }

  function applyFav() {
    ensurePicker();
    floatFirst(document.getElementById('homeMatches'), '.edge-mcard');
    floatFirst(document.getElementById('matchesContainer'), '.live-card');
    floatFirst(document.getElementById('newsContainer'), '.news-card');
  }

  /* Re-apply after every render of the three lists, however it was triggered. */
  ['renderHomeMatches', 'renderMatches', 'renderEditorialNews'].forEach(function (fn) {
    if (typeof window[fn] === 'function') {
      var orig = window[fn];
      window[fn] = function () {
        var r = orig.apply(this, arguments);
        applyFav();
        return r;
      };
    }
  });

  /* site/club-ar.json arrives after the first paint. app-matches.js announces it;
     until then the labels are the ones built into the page, so refill on the event
     instead of guessing at a delay. */
  window.addEventListener('clubmapready', function () {
    var sel = document.getElementById('favSelect');
    if (sel) fillOptions(sel);
  });

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () { setTimeout(applyFav, 800); });
  } else {
    setTimeout(applyFav, 800);
  }
})();

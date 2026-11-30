/* EDGE home: "today's matches" strip.
   Shows Premier League fixtures/scores from the live-branch pl-tsdb.json (TheSportsDB free API, NOT live: refreshed every few minutes by a scheduled job, can lag)
   and only FINAL results from site/data.json. Unconfirmed old fixtures from the frozen Nov 26 snapshot are not shown as today's. */
(function () {
  var PL = null, LIVE = null, LG = null, LG_URL = 'https://raw.githubusercontent.com/andrew101018/EDGE/live-leagues/leagues-tsdb.json', LG_NAMES = { laliga: '🇪🇸 الدوري الإسباني', seriea: '🇮🇹 الدوري الإيطالي', bundesliga: '🇩🇪 الدوري الألماني', ligue1: '🇫🇷 الدوري الفرنسي', ucl: '🏆 دوري أبطال أوروبا', egypt: '🇪🇬 الدوري المصري' }, LIVE_URL = 'https://raw.githubusercontent.com/andrew101018/EDGE/live/pl-tsdb.json';
  function stale0() { var D = cur(); return !D || !D.generated_at || (Date.now() - new Date(D.generated_at).getTime()) > 2400000; }
  function cur() { if (LIVE && LIVE.matches && (!PL || new Date(LIVE.generated_at) >= new Date(PL.generated_at))) return LIVE; return PL; }
  var cairo = new Intl.DateTimeFormat('en-CA', { timeZone: 'Africa/Cairo', year: 'numeric', month: '2-digit', day: '2-digit' });
  var fT = new Intl.DateTimeFormat('ar-EG', { timeZone: 'Africa/Cairo', hour: 'numeric', minute: '2-digit', hour12: true });
  var fS = new Intl.DateTimeFormat('ar-EG', { timeZone: 'Africa/Cairo', day: 'numeric', month: 'long', hour: 'numeric', minute: '2-digit', hour12: true });
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function sc(v) { return '<bdi dir="ltr" style="float:left;font-weight:800;">' + v + '</bdi>'; }
  function card(league, home, away, center, hs, as) {
    return '<div class="edge-mcard" onclick="goMulti([\'matches\',\'tv\'], null)"><div class="edge-mleague">' + esc(league) + '</div>' +
      '<div class="edge-mrow">' + esc(home) + (hs != null ? sc(hs) : '') + '</div>' +
      '<div class="edge-mrow">' + esc(away) + (as != null ? sc(as) : '') + '</div>' + center + '</div>';
  }
  function render() {
    var el = document.getElementById('homeMatches');
    if (!el || typeof edgeCairoDay !== 'function') return;
    var wanted = edgeCairoDay(edgeHomeDay), out = [];
    var D = cur();
    ((D && D.matches) || []).forEach(function (m) {
      var t = new Date(m.kickoff);
      if (cairo.format(t) !== wanted) return;
      var center;
      var liveNow = !!m.live && m.hs != null;
      if (liveNow) center = '<div class="edge-mstatus" style="color:#f87171;font-weight:800">' + (stale0() ? '🟠 جارية (آخر نتيجة مسجلة)' : '⚽ جارية (النتيجة ممكن تتأخر)') + '</div>';
      else if (m.finished && m.hs != null) center = '<div class="edge-mstatus">انتهت</div>';
      else if (t.getTime() <= Date.now()) center = '<div class="edge-mscore edge-pre">' + esc(fT.format(t)) + '</div><div class="edge-mstatus">بدأت أو خلصت، النتيجة لسه متحدثتش</div>';
      else center = '<div class="edge-mscore edge-pre">' + esc(fT.format(t)) + '</div>';
      out.push(card('🏴 الدوري الإنجليزي', m.home, m.away, center, (m.finished || liveNow) ? m.hs : null, (m.finished || liveNow) ? m.as : null));
    });
    var lgOk = !!(LG && LG.leagues);
    if (lgOk) LG.leagues.forEach(function (L) {
      (L.matches || []).forEach(function (m) {
        var t = new Date(m.kickoff); if (cairo.format(t) !== wanted) return;
        var center, liveNow = !!m.live && m.hs != null;
        if (liveNow) center = '<div class="edge-mstatus" style="color:#f87171;font-weight:800">⚽ جارية (النتيجة ممكن تتأخر)</div>';
        else if (m.finished && m.hs != null) center = '<div class="edge-mstatus">انتهت</div>';
        else if (t.getTime() <= Date.now()) center = '<div class="edge-mscore edge-pre">' + esc(fT.format(t)) + '</div><div class="edge-mstatus">بدأت أو خلصت، النتيجة لسه متحدثتش</div>';
        else center = '<div class="edge-mscore edge-pre">' + esc(fT.format(t)) + '</div>';
        out.push(card(LG_NAMES[L.key] || L.key, m.home, m.away, center, (m.finished || liveNow) ? m.hs : null, (m.finished || liveNow) ? m.as : null));
      });
    });
    var other = 0;
    if (typeof MATCHES !== 'undefined') MATCHES.forEach(function (g) {
      if (/الإنجليزي/.test(g.league || '')) return;
      (g.items || []).forEach(function (m) {
        var t = Date.parse(m.date || ''); if (isNaN(t) || cairo.format(new Date(t)) !== wanted) return; if (lgOk && t >= Date.parse(LG.window_start)) return;
        if (m.detail === 'FT' && m.hs != null && m.as != null) {
          out.push(card(g.league, m.home, m.away, '<div class="edge-mstatus">نتيجة نهائية ' + esc(m.dateAr || '') + '</div>', m.hs, m.as)); other++;
        }
      });
    });
    var note = '<div class="edge-mstatus" style="padding:8px 6px;color:#a8a29a;text-align:center;white-space:normal;width:auto">' +
      (D ? ('مواعيد ونتائج الدوري الإنجليزي من TheSportsDB. آخر تحديث: ' + esc(fS.format(new Date(D.generated_at))) + ' (بتوقيت القاهرة). ' + (stale0() ? 'ملحوظة: التحديث واقف دلوقتي، فالنتيجة المعروضة ممكن تكون اتغيرت. ' : 'مش لحظية: بتتحدث كل شوية وممكن تتأخر عن الماتش بدقايق أو أكتر. ') + '') : '') +
      (lgOk ? 'باقي الدوريات (إسبانيا وإيطاليا وألمانيا وفرنسا وأبطال أوروبا ومصر) من TheSportsDB، آخر تحديث: ' + esc(fS.format(new Date(LG.generated_at))) + '. ' + ((Date.now() - new Date(LG.generated_at).getTime()) > 43200000 ? 'التحديث واقف دلوقتي، فالنتايج ممكن تكون اتغيرت.' : 'بتتحدث كام مرة في اليوم بس (مش لحظي) والنتيجة ممكن تتأخر.') : 'باقي الدوريات: بيانات المباريات متوقفة من ٢٦ نوفمبر، فمش بنعرض مواعيد غير مؤكدة.') + '</div>';
    var nb = document.getElementById('plhomenote');
    if (!nb) { nb = document.createElement('div'); nb.id = 'plhomenote'; el.parentNode.insertBefore(nb, el.nextSibling); }
    nb.innerHTML = note;
    if (!out.length) { el.innerHTML = '<div class="card">مفيش مباريات مؤكدة في اليوم ده في الدوري الإنجليزي.</div>'; return; }
    el.innerHTML = out.join('');
  }

  /* Honest status lines: the old "last check Nov 26 / matches update late" text describes the frozen ESPN/Kooora snapshot,
     not the Premier League feed. Replace it with the real state of each. */
  function hhmm(d) { try { return fS.format(new Date(d)); } catch (e) { return ''; } }
  function fixStatus() {
    var D = cur(); if (!D || !D.generated_at) return;
    var age = Date.now() - new Date(D.generated_at).getTime();
    var fresh = age < 40 * 60 * 1000;
    var pl = '🏴 الدوري الإنجليزي: ' + (fresh ? 'بيتحدث كل شوية (مش لحظي) · ' : 'التحديث واقف، آخر تحديث ') + esc(hhmm(D.generated_at));
    var other = (LG && LG.generated_at) ? (('باقي الدوريات: ' + ((Date.now() - new Date(LG.generated_at).getTime()) > 43200000 ? 'التحديث واقف، آخر تحديث ' : 'بتتحدث كام مرة في اليوم (مش لحظي) · ')) + esc(hhmm(LG.generated_at))) : 'باقي الدوريات: بياناتها متوقفة من ٢٦ نوفمبر';
    var u = document.querySelector('.edge-hm-update');
    var line = 'المواعيد بتوقيت القاهرة · ' + pl + ' · ' + other;
    if (u && (u.dataset.plsrc !== line || u.innerHTML !== u.dataset.plout)) { u.dataset.plsrc = line; u.innerHTML = line; u.dataset.plout = u.innerHTML; }
    var lu = document.getElementById('lastUpdate');
    if (lu) {
      var news = (lu.innerHTML.match(/آخر تحديث الأخبار:[^<]*(<bdi>[^<]*<\/bdi>)?/) || [''])[0]; if (news && news.indexOf('بعد التأكد') < 0) news += ' (الأخبار بتتضاف بعد التأكد من المصدر)';
      var html = (news ? news + '<br>' : '') + pl + '<br>' + other;
      if (lu.dataset.plsrc !== html || lu.innerHTML !== lu.dataset.plout) { lu.dataset.plsrc = html; lu.innerHTML = html; lu.dataset.plout = lu.innerHTML; }
    }
  }
  var watched = false;
  function watch() {
    if (watched) return; watched = true;
    var lu = document.getElementById('lastUpdate');
    if (lu) new MutationObserver(function () { if (lu.dataset.plout && lu.innerHTML !== lu.dataset.plout) fixStatus(); }).observe(lu, { childList: true, characterData: true, subtree: true });
    var u = document.querySelector('.edge-hm-update');
    if (u) new MutationObserver(function () { if (u.dataset.plout && u.innerHTML !== u.dataset.plout) fixStatus(); }).observe(u, { childList: true, characterData: true, subtree: true });
  }
  function latest() {
    var el = document.getElementById('homeMatches'); if (!el) return;
    var all = [], D = cur();
    ((D && D.matches) || []).forEach(function (m) { if (m.finished && m.hs != null) all.push({ l: '🏴 الدوري الإنجليزي', m: m }); });
    ((LG && LG.leagues) || []).forEach(function (L) { (L.matches || []).forEach(function (m) { if (m.finished && m.hs != null) all.push({ l: LG_NAMES[L.key] || L.key, m: m }); }); });
    all.sort(function (a, b) { return a.m.kickoff < b.m.kickoff ? 1 : -1; });
    all = all.slice(0, 8);
    var box = document.getElementById('edgeLatest');
    if (!box) { box = document.createElement('div'); box.id = 'edgeLatest'; var n = document.getElementById('plhomenote'); (n || el).parentNode.insertBefore(box, n ? n.nextSibling : el.nextSibling); }
    if (!all.length) { box.innerHTML = ''; return; }
    box.innerHTML = '<div class="card" style="padding:12px 14px"><h3 style="margin:0 0 8px;font-size:1em">📋 آخر النتائج المسجلة</h3>' +
      all.map(function (x) { return '<div style="display:flex;justify-content:space-between;gap:8px;padding:5px 0;border-top:1px solid #2b2f36;font-size:.88em"><span>' + esc(x.m.home) + ' <bdi dir="ltr" style="font-weight:800">' + x.m.hs + ' - ' + x.m.as + '</bdi> ' + esc(x.m.away) + '</span><span style="color:#a8a29a;white-space:nowrap">' + esc(x.l) + '</span></div>'; }).join('') +
      '<div style="color:#a8a29a;font-size:.78em;margin-top:6px">من TheSportsDB. مش لحظية، والتحديث بيتأخر أحياناً.</div></div>';
  }
  var render1 = render; render = function () { render1(); latest(); };
  var render0 = render; render = function () { render0(); fixStatus(); watch(); };
  window.renderHomeMatches = render; renderHomeMatches = render;
  function pollLive() { if (document.visibilityState === 'hidden') return; fetch(LIVE_URL + '?t=' + Math.floor(Date.now() / 60000)).then(function (r) { return r.ok ? r.json() : null; }).then(function (d) { if (d && d.matches) { LIVE = d; render(); } }).catch(function () {}); }
  function pollLg() { if (document.visibilityState === 'hidden') return; fetch(LG_URL + '?t=' + Math.floor(Date.now() / 600000)).then(function (r) { return r.ok ? r.json() : null; }).then(function (d) { if (d && d.leagues) { LG = d; render(); } }).catch(function () {}); }
  setInterval(pollLive, 60000); pollLive(); setInterval(pollLg, 600000); pollLg();
    render();
})();

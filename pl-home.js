/* EDGE home: "today's matches" strip.
   Shows Premier League fixtures/scores from pl-fixtures.json (official public FPL API, live-ish: refreshed about every minute when a match is on, can lag)
   and only FINAL results from site/data.json. Unconfirmed old fixtures from the frozen Nov 26 snapshot are not shown as today's. */
(function () {
  var PL = null, LIVE = null, LIVE_URL = 'https://raw.githubusercontent.com/andrew101018/EDGE/live/pl-live.json';
  function stale0() { var D = cur(); return !D || !D.generated_at || (Date.now() - new Date(D.generated_at).getTime()) > 180000; }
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
      if (liveNow) center = '<div class="edge-mstatus" style="color:#f87171;font-weight:800">' + (stale0() ? '🟠 جارية (آخر نتيجة مسجلة)' : '🔴 جارية الآن') + '</div>';
      else if (m.finished && m.hs != null) center = '<div class="edge-mstatus">انتهت</div>';
      else if (t.getTime() <= Date.now()) center = '<div class="edge-mscore edge-pre">' + esc(fT.format(t)) + '</div><div class="edge-mstatus">بدأت أو خلصت، النتيجة بتتحدث كل كام ساعة</div>';
      else center = '<div class="edge-mscore edge-pre">' + esc(fT.format(t)) + '</div>';
      out.push(card('🏴 الدوري الإنجليزي', m.home, m.away, center, (m.finished || liveNow) ? m.hs : null, (m.finished || liveNow) ? m.as : null));
    });
    var other = 0;
    if (typeof MATCHES !== 'undefined') MATCHES.forEach(function (g) {
      if (/الإنجليزي/.test(g.league || '')) return;
      (g.items || []).forEach(function (m) {
        var t = Date.parse(m.date || ''); if (isNaN(t) || cairo.format(new Date(t)) !== wanted) return;
        if (m.detail === 'FT' && m.hs != null && m.as != null) {
          out.push(card(g.league, m.home, m.away, '<div class="edge-mstatus">نتيجة نهائية ' + esc(m.dateAr || '') + '</div>', m.hs, m.as)); other++;
        }
      });
    });
    var note = '<div class="edge-mstatus" style="padding:8px 6px;color:#94a3b8;text-align:center;white-space:normal;width:auto">' +
      (D ? ('مواعيد ونتائج الدوري الإنجليزي من الموقع الرسمي لفانتازي الدوري الإنجليزي. آخر تحديث: ' + esc(fS.format(new Date(D.generated_at))) + ' (بتوقيت القاهرة). ' + (stale0() ? 'ملحوظة: التحديث التلقائي واقف دلوقتي، فالنتيجة المعروضة ممكن تكون اتغيرت. التحديث مش مضمون لحظيًا. ' : 'النتيجة بتتحدث تلقائيًا كل نص دقيقة والصفحة مفتوحة، وممكن تتأخر دقيقة أو اتنين عن الماتش الفعلي. ') + '') : '') +
      'باقي الدوريات: بيانات المباريات متوقفة من ٢٦ نوفمبر، فمش بنعرض مواعيد غير مؤكدة.</div>';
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
    var fresh = age < 3 * 60 * 1000;
    var pl = '🏴 الدوري الإنجليزي: ' + (fresh ? 'بيتحدث تلقائيًا · ' : 'التحديث التلقائي واقف، آخر تحديث ') + esc(hhmm(D.generated_at));
    var other = 'باقي الدوريات: بياناتها متوقفة من ٢٦ نوفمبر';
    var u = document.querySelector('.edge-hm-update');
    var line = 'المواعيد بتوقيت القاهرة · ' + pl + ' · ' + other;
    if (u && (u.dataset.plsrc !== line || u.innerHTML !== u.dataset.plout)) { u.dataset.plsrc = line; u.innerHTML = line; u.dataset.plout = u.innerHTML; }
    var lu = document.getElementById('lastUpdate');
    if (lu) {
      var news = (lu.innerHTML.match(/آخر تحديث الأخبار:[^<]*(<bdi>[^<]*<\/bdi>)?/) || [''])[0];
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
  var render0 = render; render = function () { render0(); fixStatus(); watch(); };
  window.renderHomeMatches = render; renderHomeMatches = render;
  function pollLive() { if (document.visibilityState === 'hidden') return; fetch(LIVE_URL + '?t=' + Math.floor(Date.now() / 30000)).then(function (r) { return r.ok ? r.json() : null; }).then(function (d) { if (d && d.matches) { LIVE = d; render(); } }).catch(function () {}); }
  setInterval(pollLive, 30000); pollLive();
  fetch('pl-fixtures.json?t=' + Math.floor(Date.now() / 600000)).then(function (r) { return r.json(); }).then(function (d) { PL = d; render(); }).catch(function () { render(); });
  render();
})();

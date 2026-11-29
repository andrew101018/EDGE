/* EDGE home: "today's matches" strip.
   Shows Premier League fixtures/scores from pl-fixtures.json (official public FPL API, refreshed every few hours, NOT live)
   and only FINAL results from site/data.json. Unconfirmed old fixtures from the frozen Nov 26 snapshot are not shown as today's. */
(function () {
  var PL = null;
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
    ((PL && PL.matches) || []).forEach(function (m) {
      var t = new Date(m.kickoff);
      if (cairo.format(t) !== wanted) return;
      var center;
      if (m.finished && m.hs != null) center = '<div class="edge-mstatus">انتهت</div>';
      else if (t.getTime() <= Date.now()) center = '<div class="edge-mscore edge-pre">' + esc(fT.format(t)) + '</div><div class="edge-mstatus">بدأت أو خلصت، النتيجة بتتحدث كل كام ساعة</div>';
      else center = '<div class="edge-mscore edge-pre">' + esc(fT.format(t)) + '</div>';
      out.push(card('🏴 الدوري الإنجليزي', m.home, m.away, center, m.finished ? m.hs : null, m.finished ? m.as : null));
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
    var note = '<div class="edge-mstatus" style="grid-column:1/-1;padding:8px 6px;color:#94a3b8;text-align:center">' +
      (PL ? 'مواعيد ونتائج الدوري الإنجليزي من الموقع الرسمي لفانتازي الدوري الإنجليزي، بتتحدث كل كام ساعة (مش مباشر). ' : '') +
      'باقي الدوريات: بيانات المباريات متوقفة من ٢٦ نوفمبر، فمش بنعرض مواعيد غير مؤكدة.</div>';
    if (!out.length) { el.innerHTML = '<div class="card">مفيش مباريات مؤكدة في اليوم ده في الدوري الإنجليزي.</div>' + note; return; }
    el.innerHTML = out.join('') + note;
  }
  window.renderHomeMatches = render; renderHomeMatches = render;
  fetch('pl-fixtures.json?t=' + Math.floor(Date.now() / 600000)).then(function (r) { return r.json(); }).then(function (d) { PL = d; render(); }).catch(function () { render(); });
  render();
})();

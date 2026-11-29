/* EDGE round page: Premier League fixtures and final scores from pl-fixtures.json
   (official public FPL API, refreshed every few hours, NOT live). */
(function () {
  var round = document.getElementById('round');
  if (!round) return;
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  var box = document.createElement('div');
  box.id = 'plround';
  round.parentNode.insertBefore(box, round);
  var ok = false;
  function dropStalePL() {
    if (!ok) return;
    [].forEach.call(round.querySelectorAll('.league-block'), function (b) {
      var n = b.querySelector('.league-name');
      if (n && /الإنجليزي/.test(n.textContent)) b.remove();
    });
  }
  new MutationObserver(dropStalePL).observe(round, { childList: true });
  var BASE = null, LIVE = null, LIVE_URL = 'https://raw.githubusercontent.com/andrew101018/EDGE/live/pl-live.json';
  function stale0() { var D = pick(); return !D || !D.generated_at || (Date.now() - new Date(D.generated_at).getTime()) > 180000; }
  function pick() { if (LIVE && LIVE.matches && (!BASE || new Date(LIVE.generated_at) >= new Date(BASE.generated_at))) return LIVE; return BASE; }
  function show() {
      var d = pick(); if (!d) return;
      var ms = d.matches || [];
      if (!ms.length) return;
      var fmtD = new Intl.DateTimeFormat('ar-EG', { timeZone: 'Africa/Cairo', weekday: 'long', day: 'numeric', month: 'long' });
      var fmtT = new Intl.DateTimeFormat('ar-EG', { timeZone: 'Africa/Cairo', hour: 'numeric', minute: '2-digit', hour12: true });
      var day = '';
      var rows = ms.map(function (m) {
        var t = new Date(m.kickoff);
        var dl = fmtD.format(t), head = '';
        if (dl !== day) { day = dl; head = '<div class="mstatus" style="padding:8px 12px;background:#16213a;color:#fbbf24">' + esc(dl) + '</div>'; }
        var hs = '', as = '', center;
        var liveNow = !!m.live && m.hs != null;
        if (liveNow || (m.finished && m.hs != null)) {
          hs = '<b class="g' + (m.hs > m.as ? ' win' : '') + '">' + m.hs + '</b>';
          as = '<b class="g' + (m.as > m.hs ? ' win' : '') + '">' + m.as + '</b>';
          center = liveNow ? '<div class="mstatus" style="color:#f87171;font-weight:800">' + (stale0() ? '🟠 جارية (آخر نتيجة مسجلة)' : '🔴 جارية الآن') + '</div>' : '<div class="mstatus">انتهت</div>';
        } else if (t.getTime() <= Date.now()) {
          center = '<div class="mtime">' + esc(fmtT.format(t)) + '</div><div class="mstatus">بدأت، بنستنى تحديث النتيجة</div>';
        } else {
          center = '<div class="mtime">' + esc(fmtT.format(t)) + '</div>';
        }
        return head + '<div class="mrow"><div class="team home"><span>' + esc(m.home) + '</span>' + hs + '</div><div class="center">' + center +
          '</div><div class="team away"><span>' + esc(m.away) + '</span>' + as + '</div></div>';
      }).join('');
      var gen = new Date(d.generated_at);
      box.innerHTML = '<div class="league-block"><div class="league-name">🏆 الدوري الإنجليزي (مواعيد الجولة)</div>' + rows +
        '<div class="mstatus" style="padding:10px 12px;border-top:1px solid #273449">المصدر: الموقع الرسمي لفانتازي الدوري الإنجليزي. ' + (stale0() ? 'ملحوظة: التحديث التلقائي واقف دلوقتي، فالنتيجة المعروضة ممكن تكون اتغيرت. التحديث مش مضمون لحظيًا. ' : 'النتيجة بتتحدث تلقائيًا كل نص دقيقة والصفحة مفتوحة، وممكن تتأخر دقيقة أو اتنين عن الماتش الفعلي. ') + 'آخر تحديث: ' +
        esc(fmtD.format(gen) + ' ' + fmtT.format(gen)) + ' (بتوقيت القاهرة)</div></div>';
      ok = true;
      dropStalePL();
  }
  fetch('pl-fixtures.json?t=' + Math.floor(Date.now() / 600000)).then(function (r) { return r.json(); }).then(function (d) { BASE = d; show(); }).catch(function () {});
  function pollLive() { if (document.visibilityState === 'hidden') return; fetch(LIVE_URL + '?t=' + Math.floor(Date.now() / 30000)).then(function (r) { return r.ok ? r.json() : null; }).then(function (d) { if (d && d.matches) { LIVE = d; show(); } }).catch(function () {}); }
  setInterval(pollLive, 30000); pollLive();
})();

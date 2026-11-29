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
  fetch('pl-fixtures.json?t=' + Math.floor(Date.now() / 600000))
    .then(function (r) { return r.json(); })
    .then(function (d) {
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
        if (m.finished && m.hs != null) {
          hs = '<b class="g' + (m.hs > m.as ? ' win' : '') + '">' + m.hs + '</b>';
          as = '<b class="g' + (m.as > m.hs ? ' win' : '') + '">' + m.as + '</b>';
          center = '<div class="mstatus">انتهت</div>';
        } else if (t.getTime() <= Date.now()) {
          center = '<div class="mtime">' + esc(fmtT.format(t)) + '</div><div class="mstatus">بدأت أو خلصت، النتيجة بتتحدث كل كام ساعة</div>';
        } else {
          center = '<div class="mtime">' + esc(fmtT.format(t)) + '</div>';
        }
        return head + '<div class="mrow"><div class="team home"><span>' + esc(m.home) + '</span>' + hs + '</div><div class="center">' + center +
          '</div><div class="team away"><span>' + esc(m.away) + '</span>' + as + '</div></div>';
      }).join('');
      var gen = new Date(d.generated_at);
      box.innerHTML = '<div class="league-block"><div class="league-name">🏆 الدوري الإنجليزي (مواعيد الجولة)</div>' + rows +
        '<div class="mstatus" style="padding:10px 12px;border-top:1px solid #273449">المصدر: الموقع الرسمي لفانتازي الدوري الإنجليزي. بيتحدّث كل كام ساعة، مش مباشر. آخر تحديث: ' +
        esc(fmtD.format(gen) + ' ' + fmtT.format(gen)) + ' (بتوقيت القاهرة)</div></div>';
      ok = true;
      dropStalePL();
    })
    .catch(function () {});
})();

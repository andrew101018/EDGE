/* EDGE round page: Premier League fixtures and final scores from the live-branch pl-tsdb.json
   (TheSportsDB free API, refreshed every few minutes, NOT live). */
(function () {
  var round = document.getElementById('round');
  if (!round) return;
  /* الاسم العربي للفريق من خريطة الأندية اللي بتتحمّل مع الصفحة (club-names.js).
     لو النادي مش في الخريطة بيرجع الاسم زي ما هو. */
  function arName(n) { return (typeof window.arClub === 'function') ? window.arClub(n) : n; }
  /* أول رسم بيستنى الخريطة الأوسع تجهز، عشان الصفحة ما ترسمش الاسم اللاتيني وتبدله بعد لحظة. */
  function waitNames(fn) {
    if (window.__cnReady || !window.clubNamesReady) { fn(); return; }
    window.clubNamesReady.then(function () { window.__cnReady = 1; fn(); });
  }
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
  /* A match cannot be in play for longer than this: 90 minutes plus 15 at half time plus
     stoppage, and even extra time with penalties fits inside 160 minutes. Past it the source
     has lost the result, not the match. */
  var OVERDUE = 160 * 60 * 1000;
  var BASE = null, LIVE = null, LIVE_URL = 'https://raw.githubusercontent.com/andrew101018/EDGE/live/pl-tsdb.json';
  function stale0() { var D = pick(); return !D || !D.generated_at || (Date.now() - new Date(D.generated_at).getTime()) > 2400000; }
  function pick() { if (LIVE && LIVE.matches && (!BASE || new Date(LIVE.generated_at) >= new Date(BASE.generated_at))) return LIVE; return BASE; }
  function show() {
      if (!window.__cnReady && window.clubNamesReady) { waitNames(show); return; }
      var d = pick(); if (!d) return;
      var ms = d.matches || [];
      if (!ms.length) return;
      var fmtD = new Intl.DateTimeFormat('ar-EG', { timeZone: 'Africa/Cairo', weekday: 'long', day: 'numeric', month: 'long' });
      var fmtT = new Intl.DateTimeFormat('ar-EG', { timeZone: 'Africa/Cairo', hour: 'numeric', minute: '2-digit', hour12: true });
      var day = '';
      var rows = ms.map(function (m) {
        var t = new Date(m.kickoff);
        var dl = fmtD.format(t), head = '';
        if (dl !== day) { day = dl; head = '<div class="mstatus" style="padding:8px 12px;background:#111317;color:#ff8a1f">' + esc(dl) + '</div>'; }
        var hs = '', as = '', center;
        var liveNow = !!m.live && m.hs != null && (Date.now() - t.getTime()) < OVERDUE;
        if (liveNow || (m.finished && m.hs != null)) {
          hs = '<b class="g' + (m.hs > m.as ? ' win' : '') + '">' + m.hs + '</b>';
          as = '<b class="g' + (m.as > m.hs ? ' win' : '') + '">' + m.as + '</b>';
          center = liveNow ? '<div class="mstatus" style="color:#f87171;font-weight:800">' + (stale0() ? '🟠 جارية (آخر نتيجة مسجلة)' : '⚽ جارية (النتيجة ممكن تتأخر)') + '</div>' : '<div class="mstatus">انتهت</div>';
        } else if (m.live && (Date.now() - t.getTime()) >= OVERDUE) {
          center = '<div class="mtime">' + esc(fmtT.format(t)) + '</div><div class="mstatus">بانتظار النتيجة من المصدر</div>';
        } else if (t.getTime() <= Date.now()) {
          center = '<div class="mtime">' + esc(fmtT.format(t)) + '</div><div class="mstatus">بدأت، بنستنى تحديث النتيجة</div>';
        } else {
          center = '<div class="mtime"><bdi dir="ltr">' + esc(fmtT.format(t)) + '</bdi></div>';
        }
        return head + '<div class="mrow"><div class="team home"><span>' + esc(arName(m.home)) + '</span>' + hs + '</div><div class="center">' + center +
          '</div><div class="team away"><span>' + esc(arName(m.away)) + '</span>' + as + '</div></div>';
      }).join('');
      var gen = new Date(d.generated_at);
      box.innerHTML = '<div class="league-block"><div class="league-name">🏆 الدوري الإنجليزي (مواعيد الجولة)</div>' + rows +
        '<div class="mstatus" style="padding:10px 12px;border-top:1px solid #273449">المصدر: <bdi>TheSportsDB</bdi>. ' + (stale0() ? 'ملحوظة: التحديث واقف دلوقتي، فالنتيجة المعروضة ممكن تكون اتغيرت. ' : 'مش لحظية: بتتحدث كل شوية وممكن تتأخر عن الماتش بدقايق أو أكتر. ') + 'آخر تحديث: ' +
        esc(fmtD.format(gen) + ' ' + fmtT.format(gen)) + ' (بتوقيت القاهرة)</div></div>';
      ok = true;
      dropStalePL();
  }
    function pollLive() { if (document.visibilityState === 'hidden') return; fetch(LIVE_URL + '?t=' + Math.floor(Date.now() / 60000)).then(function (r) { return r.ok ? r.json() : null; }).then(function (d) { if (d && d.matches) { LIVE = d; show(); } }).catch(function () {}); }
  setInterval(pollLive, 60000); pollLive();

  /* Other leagues (La Liga, Serie A, Bundesliga, Ligue 1, Champions League, Egyptian league) from live-leagues/leagues-tsdb.json.
     Replaces the frozen Nov 26 snapshot blocks of the same leagues. Not live: refreshed a few times a day. */
  var LGU = 'https://raw.githubusercontent.com/andrew101018/EDGE/live-leagues/leagues-tsdb.json';
  /* No flag emoji here: on systems without flag glyphs a flag falls back to its two-letter code, and a heading
     that reads "الدوري الهولندي NL" looks like a leaked data key. The trophy for the Champions League renders
     everywhere, so it stays. */
  var LGN = { laliga: 'الدوري الإسباني', seriea: 'الدوري الإيطالي', bundesliga: 'الدوري الألماني', ligue1: 'الدوري الفرنسي', ucl: '🏆 دوري أبطال أوروبا', egypt: 'الدوري المصري',
              eredivisie: 'الدوري الهولندي', superlig: 'الدوري التركي', mls: 'الدوري الأمريكي', ligamx: 'الدوري المكسيكي' };
  /* Every league the live feed now supplies. The four on the second line were added when they got Arabic
     names: without them the frozen snapshot block stayed and the league appeared twice. */
  var LGRE = /الإسباني|الإيطالي|الألماني|الفرنسي|أبطال|المصري|الهولندي|التركي|الأمريكي|المكسيكي/;
  var lbox = document.createElement('div'); lbox.id = 'lground'; box.parentNode.insertBefore(lbox, box.nextSibling);
  var LGD = null;
  function cd(d) { return new Intl.DateTimeFormat('en-CA', { timeZone: 'Africa/Cairo', year: 'numeric', month: '2-digit', day: '2-digit' }).format(d); }
  function dropOldLeagues() {
    if (!LGD) return;
    [].forEach.call(round.querySelectorAll('.league-block'), function (b) {
      var n = b.querySelector('.league-name'); if (n && LGRE.test(n.textContent) && !/الإنجليزي/.test(n.textContent)) b.remove();
    });
  }
  new MutationObserver(dropOldLeagues).observe(round, { childList: true });
  function showLg() {
      if (!window.__cnReady && window.clubNamesReady) { waitNames(showLg); return; }
    if (!LGD || !LGD.leagues) return;
    var now = Date.now(), a = cd(new Date(now - 2 * 86400000)), z = cd(new Date(now + 5 * 86400000));
    var fmtD = new Intl.DateTimeFormat('ar-EG', { timeZone: 'Africa/Cairo', weekday: 'long', day: 'numeric', month: 'long' });
    var fmtT = new Intl.DateTimeFormat('ar-EG', { timeZone: 'Africa/Cairo', hour: 'numeric', minute: '2-digit', hour12: true });
    // A leagues feed publishes when it has something to say, so age alone is not staleness. What
    // matters is whether today's fixtures are in it: if they are, it is fresh; if its window ends
    // before today it cannot cover today; if no league fixture is today there is nothing to warn
    // about. A badge that appears every quiet day is one readers learn to ignore.
    var todayC = cd(new Date(now)), maxDay = '', hasToday = false;
    LGD.leagues.forEach(function (L) { (L.matches || []).forEach(function (m) {
      var c = cd(new Date(m.kickoff)); if (c === todayC) hasToday = true; if (c > maxDay) maxDay = c;
    }); });
    var old = !hasToday && !!maxDay && maxDay < todayC;
    var html = LGD.leagues.map(function (L) {
      var ms = (L.matches || []).filter(function (m) { var c = cd(new Date(m.kickoff)); return c >= a && c <= z; });
      if (!ms.length) return '';
      var day = '';
      var rows = ms.map(function (m) {
        var t = new Date(m.kickoff), dl = fmtD.format(t), head = '';
        if (dl !== day) { day = dl; head = '<div class="mstatus" style="padding:8px 12px;background:#111317;color:#ff8a1f">' + esc(dl) + '</div>'; }
        var hs = '', as = '', center;
        var liveNow = !!m.live && m.hs != null && (Date.now() - t.getTime()) < OVERDUE;
        if (liveNow || (m.finished && m.hs != null)) {
          hs = '<b class="g' + (m.hs > m.as ? ' win' : '') + '">' + m.hs + '</b>'; as = '<b class="g' + (m.as > m.hs ? ' win' : '') + '">' + m.as + '</b>';
          center = liveNow ? '<div class="mstatus" style="color:#f87171;font-weight:800">⚽ جارية (النتيجة ممكن تتأخر)</div>' : '<div class="mstatus">انتهت</div>';
        } else if (m.live && (now - t.getTime()) >= OVERDUE) center = '<div class="mtime">' + esc(fmtT.format(t)) + '</div><div class="mstatus">بانتظار النتيجة من المصدر</div>';
        else if (t.getTime() <= now) center = '<div class="mtime">' + esc(fmtT.format(t)) + '</div><div class="mstatus">بدأت أو خلصت، النتيجة لسه متحدثتش</div>';
        else center = '<div class="mtime"><bdi dir="ltr">' + esc(fmtT.format(t)) + '</bdi></div>';
        return head + '<div class="mrow"><div class="team home"><span>' + esc(arName(m.home)) + '</span>' + hs + '</div><div class="center">' + center + '</div><div class="team away"><span>' + esc(arName(m.away)) + '</span>' + as + '</div></div>';
      }).join('');
      return '<div class="league-block"><div class="league-name">' + esc(LGN[L.key] || L.key) + '</div>' + rows + '</div>';
    }).join('');
    var g = new Date(LGD.generated_at);
    lbox.innerHTML = html + '<div class="mstatus" style="padding:10px 12px;text-align:center;color:#a8a29a">باقي الدوريات من <bdi>TheSportsDB</bdi>. ' + (old ? 'التحديث واقف دلوقتي، فالنتايج ممكن تكون اتغيرت. ' : 'بتتحدث أثناء الماتشات كل شوية، والنتيجة ممكن تتأخر عن الماتش بدقايق أو أكتر. ') + 'آخر تحديث: ' + esc(fmtD.format(g) + ' ' + fmtT.format(g)) + ' (بتوقيت القاهرة)</div>';
    dropOldLeagues();
  }
  function pollLg() { if (document.visibilityState === 'hidden') return; fetch(LGU + '?t=' + Math.floor(Date.now() / 600000)).then(function (r) { return r.ok ? r.json() : null; }).then(function (d) { if (d && d.leagues) { LGD = d; showLg(); } }).catch(function () {}); }
  setInterval(pollLg, 600000); pollLg();
})();

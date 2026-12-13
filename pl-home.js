/* EDGE home: "today's matches" strip.
   Shows Premier League fixtures/scores from the live-branch pl-tsdb.json (TheSportsDB free API, NOT live: refreshed every few minutes by a scheduled job, can lag),
   the other leagues from live-leagues/leagues-tsdb.json, and only FINAL results from site/data.json.
   Unconfirmed old fixtures from the frozen Nov 26 snapshot are not shown as today's. */
(function () {
  var PL = null, LIVE = null, LG = null,
    LG_URL = 'https://raw.githubusercontent.com/andrew101018/EDGE/live-leagues/leagues-tsdb.json',
    LG_NAMES = { laliga: 'الدوري الإسباني', seriea: 'الدوري الإيطالي', bundesliga: 'الدوري الألماني', ligue1: 'الدوري الفرنسي', ucl: '🏆 دوري أبطال أوروبا', egypt: 'الدوري المصري', eredivisie: 'الدوري الهولندي', superlig: 'الدوري التركي', mls: 'الدوري الأمريكي', ligamx: 'الدوري المكسيكي' },
    LIVE_URL = 'https://raw.githubusercontent.com/andrew101018/EDGE/live/pl-tsdb.json',
    /* A match cannot be in play for longer than this: 90 minutes plus 15 at half time plus stoppage,
       and even extra time with penalties fits inside 160 minutes. Past it the source has lost the
       result, not the match, and the card must stop calling it live. */
    OVERDUE = 160 * 60 * 1000,
    PL_NAME = 'الدوري الإنجليزي';
  /* The oldest of the per-league update times: the file timestamp moves whenever any one league is
     rewritten, so it cannot stand in for all of them. */
  function lgOldest() {
    var t = 0;
    ((LG && LG.leagues) || []).forEach(function (L) {
      var u = L.updated_at || (LG && LG.generated_at);
      var v = u ? new Date(u).getTime() : 0;
      if (v && (!t || v < t)) t = v;
    });
    if (t) return t;
    return (LG && LG.generated_at) ? new Date(LG.generated_at).getTime() : Date.now();
  }
  /* The news fragment used to be read back out of lu.innerHTML and re-injected, so every render
     added another layer of &amp;amp; until the strip filled with escaped markup. Read the visible text
     instead, cut it at the next field, and refuse anything that still looks like markup. */
  function newsLine(lu) {
    var t = (lu.textContent || '').replace(/\u00a0/g, ' ');
    var i = t.indexOf('آخر تحديث الأخبار:');
    if (i < 0) return '';
    var rest = t.slice(i);
    var cut = rest.search(/\s·\s|الدوري الإنجليزي|باقي الدوريات|مش لحظي|المواعيد بتوقيت/);
    if (cut > 0) rest = rest.slice(0, cut);
    rest = rest.replace(/\s+/g, ' ').trim();
    if (rest.length > 120 || /&[a-z]+;|</.test(rest)) return '';
    return rest;
  }
  function stale0() { var D = cur(); return !D || !D.generated_at || (Date.now() - new Date(D.generated_at).getTime()) > 2400000; }
  /* The note under the list describes the day, not a live badge: the feed refreshes
     a few times a day, so it only calls the update stopped after half a day. */
  function veryStale() { var D = cur(); return !D || !D.generated_at || (Date.now() - new Date(D.generated_at).getTime()) > 43200000; }
  function cur() { if (LIVE && LIVE.matches && (!PL || new Date(LIVE.generated_at) >= new Date(PL.generated_at))) return LIVE; return PL; }
  var cairo = new Intl.DateTimeFormat('en-CA', { timeZone: 'Africa/Cairo', year: 'numeric', month: '2-digit', day: '2-digit' });
  var fT = new Intl.DateTimeFormat('ar-EG', { timeZone: 'Africa/Cairo', hour: 'numeric', minute: '2-digit', hour12: true });
  var fS = new Intl.DateTimeFormat('ar-EG', { timeZone: 'Africa/Cairo', day: 'numeric', month: 'long', hour: 'numeric', minute: '2-digit', hour12: true });
  var fD = new Intl.DateTimeFormat('ar-EG', { timeZone: 'Africa/Cairo', weekday: 'long', day: 'numeric', month: 'long' });
  var fDS = new Intl.DateTimeFormat('ar-EG', { timeZone: 'Africa/Cairo', day: 'numeric', month: 'short' });
  function arC(n) { return (typeof window.arClub === 'function') ? window.arClub(n) : n; }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function sc(v) { return '<bdi class="edge-msc" dir="ltr">' + v + '</bdi>'; }
  function dayKey(d) { return cairo.format(new Date(d)); }
  function byTime(a, b) { return a.t - b.t; }

  /* Every match the page knows about, as one flat list. No day filter here. */
  function collectAll() {
    var out = [], D = cur();
    function add(league, m) {
      var t = new Date(m.kickoff);
      if (isNaN(t.getTime())) return;
      var liveNow = !!m.live && m.hs != null && (Date.now() - t.getTime()) < OVERDUE, has = (m.finished || liveNow) && m.hs != null, center;
      if (liveNow) center = '<div class="edge-mstatus edge-live">' + (stale0() ? '🟠 جارية (آخر نتيجة مسجلة)' : '⚽ جارية (النتيجة ممكن تتأخر)') + '</div>';
      else if (m.finished && m.hs != null) center = '<div class="edge-mstatus">انتهت</div>';
      else if (m.live && (Date.now() - t.getTime()) >= OVERDUE) center = '<div class="edge-mscore edge-pre">' + esc(fT.format(t)) + '</div><div class="edge-mstatus">بانتظار النتيجة من المصدر</div>';
      else if (t.getTime() <= Date.now()) center = '<div class="edge-mscore edge-pre">' + esc(fT.format(t)) + '</div><div class="edge-mstatus">بدأت أو خلصت، النتيجة لسه متحدثتش</div>';
      else center = '<div class="edge-mscore edge-pre">' + esc(fT.format(t)) + '</div>';
      out.push({ league: league, m: m, t: t, center: center, live: liveNow, hs: has ? m.hs : null, as: has ? m.as : null });
    }
    ((D && D.matches) || []).forEach(function (m) { add(PL_NAME, m); });
    if (LG && LG.leagues) LG.leagues.forEach(function (L) {
      (L.matches || []).forEach(function (m) { add(LG_NAMES[L.key] || L.key, m); });
    });
    if (typeof MATCHES !== 'undefined') MATCHES.forEach(function (g) {
      if (/الإنجليزي/.test(g.league || '')) return;
      (g.items || []).forEach(function (m) {
        var t = Date.parse(m.date || '');
        if (isNaN(t) || (LG && LG.leagues && t >= Date.parse(LG.window_start))) return;
        if (m.detail === 'FT' && m.hs != null && m.as != null) {
          add(g.league, { kickoff: new Date(t).toISOString(), home: m.home, away: m.away, finished: true, hs: m.hs, as: m.as, dateAr: m.dateAr });
        }
      });
    });
    return out;
  }
  function inDay(all, day) { return all.filter(function (x) { return dayKey(x.t) === day; }).sort(byTime); }

  function card(o) {
    var m = o.m, key = m.kickoff + '|' + m.home + '|' + m.away, score = o.hs != null ? (o.hs + '-' + o.as) : '';
    var label = 'مباراة ' + arC(m.home) + ' ضد ' + arC(m.away) + (o.hs != null ? '، النتيجة ' + o.hs + ' مقابل ' + o.as : '');
    return '<div class="edge-mcard' + (o.live ? ' edge-live' : '') + '" role="button" tabindex="0" aria-label="' + esc(label) + '"' +
      ' data-key="' + esc(key) + '" data-score="' + score + '"' +
      ' onclick="goMulti([\'matches\',\'tv\'], null)"' +
      ' onkeydown="if(event.key===\'Enter\'||event.key===\' \'){event.preventDefault();goMulti([\'matches\',\'tv\'],null);}">' +
      '<div class="edge-mleague">' + esc(o.league) + '</div>' +
      '<div class="edge-mrow"><span class="edge-mt">' + esc(arC(m.home)) + '</span>' + (o.hs != null ? sc(o.hs) : '') + '</div>' +
      '<div class="edge-mrow"><span class="edge-mt">' + esc(arC(m.away)) + '</span>' + (o.as != null ? sc(o.as) : '') + '</div>' + o.center + '</div>';
  }

  /* A score that changed since the last paint gets one amber flash, so a returning visitor sees what moved. */
  var lastScore = {};
  function flashChanges(el) {
    var seen = {};
    [].forEach.call(el.querySelectorAll('.edge-mcard[data-key]'), function (c) {
      var k = c.getAttribute('data-key'), v = c.getAttribute('data-score');
      if (k in lastScore && v && lastScore[k] && lastScore[k] !== v) {
        c.classList.add('edge-flash');
        setTimeout(function () { c.classList.remove('edge-flash'); }, 1900);
      }
      seen[k] = v;
    });
    lastScore = seen;
  }
  function dayNote(text) {
    var el = document.getElementById('homeMatches');
    var n = document.getElementById('edgeDayNote');
    if (!text) { if (n) n.innerHTML = ''; return; }
    if (!n) { n = document.createElement('div'); n.id = 'edgeDayNote'; n.className = 'edge-mday-note'; el.parentNode.insertBefore(n, el); }
    n.innerHTML = esc(text);
  }

  function render() {
    var el = document.getElementById('homeMatches');
    if (!el || typeof edgeCairoDay !== 'function') return;
    var wanted = edgeCairoDay(edgeHomeDay);
    var all = collectAll(), items = inDay(all, wanted), note = '';
    if (!items.length && all.length) {
      var later = all.filter(function (x) { return dayKey(x.t) > wanted; }).sort(byTime);
      var earlier = all.filter(function (x) { return dayKey(x.t) < wanted; }).sort(function (a, b) { return b.t - a.t; });
      var pick = later[0] || earlier[0];
      items = inDay(all, dayKey(pick.t));
      note = 'مفيش مباريات في اليوم ده · أقرب مباريات: ' + fD.format(pick.t) + (later[0] ? '' : ' (آخر يوم فيه مباريات)');
    }
    dayNote(note);
    var D = cur();
    var lgOk = !!(LG && LG.leagues);
    var nb = document.getElementById('plhomenote');
    if (!nb) { nb = document.createElement('div'); nb.id = 'plhomenote'; el.parentNode.insertBefore(nb, el.nextSibling); }
    nb.innerHTML = '<div class="edge-mstatus" style="padding:8px 6px;color:#a8a29a;text-align:center;white-space:normal;width:auto">' +
      (D ? ('مواعيد ونتائج الدوري الإنجليزي من TheSportsDB. آخر تحديث: ' + esc(fS.format(new Date(D.generated_at))) + ' (بتوقيت القاهرة). ' + (veryStale() ? 'ملحوظة: التحديث واقف من فترة طويلة، فالنتيجة المعروضة ممكن تكون اتغيرت. ' : 'مش لحظية: الصفحة بتتحدّث كل دقيقة تقريباً، لكن النتيجة نفسها بتيجي من المصدر وممكن تتأخر عن الماتش بدقايق أو أكتر. ')) : '') +
      (lgOk ? 'باقي الدوريات (إسبانيا وإيطاليا وألمانيا وفرنسا وأبطال أوروبا ومصر) من TheSportsDB، أقدم تحديث فيهم: ' + esc(fS.format(new Date(lgOldest()))) + '. ' + ((Date.now() - lgOldest()) > 43200000 ? 'التحديث واقف دلوقتي، فالنتايج ممكن تكون اتغيرت.' : 'بتتحدث كام مرة في اليوم بس (مش لحظي) والنتيجة ممكن تتأخر.') : 'باقي الدوريات: مش متاحة دلوقتي، فمش بنعرض مواعيد غير مؤكدة.') + '</div>' +
      '<div style="text-align:center;margin:10px 0 2px"><a href="./table.html" style="color:#f59e0b;font-size:.9rem;text-decoration:none">جدول الترتيب: الإنجليزي والإيطالي ←</a></div>';
    if (!items.length) { el.innerHTML = '<div class="card">مفيش مباريات مؤكدة في اليوم ده في الدوري الإنجليزي.</div>'; return; }
    el.innerHTML = items.map(card).join('');
    flashChanges(el);
  }

  /* Honest status lines: the old "last check Nov 26 / matches update late" text describes the frozen ESPN/Kooora snapshot,
     not the Premier League feed. Replace it with the real state of each. */
  function hhmm(d) { try { return fS.format(new Date(d)); } catch (e) { return ''; } }
  function fixStatus() {
    var D = cur(); if (!D || !D.generated_at) return;
    var age = Date.now() - new Date(D.generated_at).getTime();
    /* The feed refreshes a few times a day, so 40 minutes of quiet is normal, not a
       stoppage. Say "stopped" only when it really has been half a day. */
    var fresh = age < 3 * 60 * 60 * 1000;
    var stale = age >= 12 * 60 * 60 * 1000;
    var small = window.innerWidth <= 640;
    var lgOld = !!(LG && LG.leagues) && (Date.now() - lgOldest()) > 43200000;
    /* Phones get the same facts on fewer lines: every timestamp stays, the "not live" warning stays. */
    var pl = small
      ? 'إنجلترا ' + esc(hhmm(D.generated_at)) + (stale ? ' (التحديث واقف)' : '')
      : 'الدوري الإنجليزي: ' + (stale ? 'التحديث واقف، آخر تحديث ' : (fresh ? 'بيتحدث كل دقيقة تقريباً · ' : 'آخر تحديث ')) + esc(hhmm(D.generated_at));
    var other = (LG && LG.leagues)
      ? (small ? 'باقي الدوريات ' + esc(hhmm(new Date(lgOldest()).toISOString())) + (lgOld ? ' (التحديث واقف)' : '')
               : ('باقي الدوريات: ' + (lgOld ? 'التحديث واقف، آخر تحديث ' : 'بتتحدث كام مرة في اليوم (مش لحظي) · ') + esc(hhmm(new Date(lgOldest()).toISOString()))))
      : 'باقي الدوريات: مش متاحة دلوقتي';
    var u = document.querySelector('.edge-hm-update');
    var line = small ? ('آخر تحديث · ' + pl + ' · ' + other + ' — مش لحظي') : ('المواعيد بتوقيت القاهرة · ' + pl + ' · ' + other);
    if (u && (u.dataset.plsrc !== line || u.innerHTML !== u.dataset.plout)) { u.dataset.plsrc = line; u.innerHTML = line; u.dataset.plout = u.innerHTML; }
    var lu = document.getElementById('lastUpdate');
    if (lu) {
      var news = newsLine(lu); if (news && news.indexOf('بعد التأكد') < 0) news += ' (الأخبار بتتضاف بعد التأكد من المصدر)';
      var html = small
        ? ((news ? news + ' · ' : '') + pl + ' · ' + other + '<br>مش لحظي: النتايج بتتحدث كل شوية وممكن تتأخر.')
        : ((news ? news + '<br>' : '') + pl + '<br>' + other);
      /* The page ships the stamp already written for each width, so write into the
         variant that is on screen instead of replacing the whole element. */
      var host = lu.querySelector(small ? '.lu-n' : '.lu-w');
      if (host) {
        if (host.dataset.plsrc !== html || host.innerHTML !== host.dataset.plout) { host.dataset.plsrc = html; host.innerHTML = html; host.dataset.plout = host.innerHTML; }
        lu.dataset.plsrc = html; lu.dataset.plout = lu.innerHTML;
      } else if (lu.dataset.plsrc !== html || lu.innerHTML !== lu.dataset.plout) { lu.dataset.plsrc = html; lu.innerHTML = html; lu.dataset.plout = lu.innerHTML; }
      /* A page left open across the old bug keeps a pile of escaped markup; once the clean html is
         written, drop any host still carrying it. */
      var hosts = lu.querySelectorAll('.lu-n, .lu-w');
      for (var hi = 0; hi < hosts.length; hi++) {
        if ((hosts[hi].textContent || '').length > 400) hosts[hi].textContent = small ? (pl + ' · ' + other) : (pl + ' · ' + other);
      }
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
    ((D && D.matches) || []).forEach(function (m) { if (m.finished && m.hs != null) all.push({ l: PL_NAME, m: m }); });
    ((LG && LG.leagues) || []).forEach(function (L) { (L.matches || []).forEach(function (m) { if (m.finished && m.hs != null) all.push({ l: LG_NAMES[L.key] || L.key, m: m }); }); });
    all.sort(function (a, b) { return a.m.kickoff < b.m.kickoff ? 1 : -1; });
    all = all.slice(0, 8);
    var box = document.getElementById('edgeLatest');
    if (!box) { box = document.createElement('div'); box.id = 'edgeLatest'; var n = document.getElementById('plhomenote'); (n || el).parentNode.insertBefore(box, n ? n.nextSibling : el.nextSibling); }
    if (!all.length) { box.innerHTML = ''; return; }
    box.innerHTML = '<div class="card" style="padding:12px 14px"><h3 style="margin:0 0 8px;font-size:1em">📋 آخر النتائج المسجلة</h3>' +
      all.map(function (x) {
        var d = new Date(x.m.kickoff), ds = isNaN(d.getTime()) ? '' : fDS.format(d);
        return '<div class="edge-mlrow"><span>' + esc(arC(x.m.home)) + ' <bdi dir="ltr" style="font-weight:800">' + x.m.hs + ' - ' + x.m.as + '</bdi> ' + esc(arC(x.m.away)) + '</span>' +
          '<span style="color:#a8a29a;white-space:nowrap">' + (ds ? '\u00a0\u2022 ' + esc(ds) + ' \u2022 ' : '') + esc(x.l) + '</span></div>';
      }).join('') +
      '<div style="color:#a8a29a;font-size:.78em;margin-top:6px">من TheSportsDB. مش لحظية، والتحديث بيتأخر أحياناً.</div></div>';
  }
  var render1 = render; render = function () { render1(); latest(); };
  var render0 = render; render = function () { render0(); fixStatus(); watch(); };
  window.renderHomeMatches = render; renderHomeMatches = render;
  function pollLive() { if (document.visibilityState === 'hidden') return; fetch(LIVE_URL + '?t=' + Math.floor(Date.now() / 60000)).then(function (r) { return r.ok ? r.json() : null; }).then(function (d) { if (d && d.matches) { LIVE = d; render(); } }).catch(function () {}); }
  function pollLg() { if (document.visibilityState === 'hidden') return; fetch(LG_URL + '?t=' + Math.floor(Date.now() / 60000)).then(function (r) { return r.ok ? r.json() : null; }).then(function (d) { if (d && d.leagues) { LG = d; render(); } }).catch(function () {}); }
  /* First paint uses the snapshot the build wrote into the page, so the strip has its
     final height before the network answers. The polls replace it when they land. */
  (function () {
    var el = document.getElementById('homeSnap');
    if (!el) return;
    try {
      var s = JSON.parse(el.textContent || '{}');
      if (s.pl && s.pl.matches) PL = s.pl;
      if (s.lg && s.lg.leagues) LG = s.lg;
    } catch (e) {}
  })();
  setInterval(pollLive, 60000); pollLive();
  /* The other leagues used to refresh every ten minutes. While one of their matches is in play the
     Serie A chain republishes every couple of minutes, so poll every minute then and keep the slow
     cadence when nothing is on. */
  function lgLive() { return !!(LG && LG.leagues && LG.leagues.some(function (L) { return (L.matches || []).some(function (m) { return !!m.live; }); })); }
  function lgTick() { pollLg(); setTimeout(lgTick, lgLive() ? 60000 : 600000); }
  lgTick();
    render();
})();

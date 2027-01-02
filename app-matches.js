/* Edge Football - split of app.js (item 10), part: app-matches.js.
   Classic script, load order: app-core.js -> app-matches.js -> app-sections.js -> app-extras.js.
   No logic changes vs app.js; keep app.js in repo as fallback. */
/* ===== ⭐ مباراة القمة بعدّاد تنازلي ===== */
let _featTarget = null;
let _featTimer = null;

function countdownInner(target) {
  const diff = target - Date.now();
  if (diff <= 0) return '⏳ في انتظار تحديث المصدر'; // لا نستنتج البدء من الساعة - المصدر وحده يؤكد الحالة
  const d = Math.floor(diff / 86400000);
  const h = Math.floor((diff % 86400000) / 3600000);
  const mn = Math.floor((diff % 3600000) / 60000);
  const s = Math.floor((diff % 60000) / 1000);
  const pad = function (n) { return String(n).padStart(2, '0'); };
  const parts = [];
  if (d > 0) parts.push('<b>' + d + '</b> يوم');
  parts.push('<b>' + pad(h) + '</b> ساعة');
  parts.push('<b>' + pad(mn) + '</b> دقيقة');
  parts.push('<b>' + pad(s) + '</b> ثانية');
  return parts.join('<span class="feat-sep">:</span>');
}

/* حالة المباراة مشتقة من التفاصيل/الوقت عندما لا يخزنها العدّاء */
function fmtCairoTime(m) {
  const t = Date.parse(m.date || '');
  if (Number.isNaN(t)) return m.time || '';
  return new Intl.DateTimeFormat('ar-EG', { timeZone: 'Africa/Cairo', hour: 'numeric', minute: '2-digit' }).format(new Date(t));
}

function matchState(m) {
  if (m.state) return m.state;                 // حالة مؤكدة من ESPN عبر التحديث المباشر
  if (m.detail === 'FT') return 'post';        // انتهاء موثق من العدّاء
  return 'pre';                                // مجدولة/غير مؤكدة — لا نفترض البدء أو الانتهاء
}
/* نتيجة ماتش كان مباشر وانقطع تحديث مصدره: تُعرض كآخر نتيجة معروفة بتوقيت آخر فحص، مش كلحظة حالية */
function lastKnownCheck(m) {
  const mp = (typeof DATA !== 'undefined' && DATA.matches_checked_by_source) || {};
  return mp[m.slug] || (typeof DATA !== 'undefined' && (DATA.matches_checked_at || DATA.matches_updated_at)) || '';
}

/* «مباشر» is a claim about now. When the summary the page is reading has stopped
   moving, the honest label is the time of the last update, not a live badge: a page
   that says مباشر over quarter-hour-old numbers is telling the visitor something the
   data does not support. 20 minutes is main's line (28 Dec). */
function _matchDataAgeMs() {
  const d = (typeof DATA !== 'undefined' && DATA) || {};
  const s = d.matches_checked_iso || d.matches_updated_iso || d.matches_checked_at || d.matches_updated_at || '';
  if (!s) return Infinity;
  if (/T/.test(s)) { const t = Date.parse(s); return Number.isNaN(t) ? Infinity : Date.now() - t; }
  const m = String(s).match(/^(\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2}) (AM|PM)$/);
  if (!m) return Infinity;
  const hh = (+m[4]) % 12 + (m[6] === 'PM' ? 12 : 0);
  return Date.now() - Date.UTC(+m[1], +m[2] - 1, +m[3], hh - 2, +m[5]);
}
function _matchDataStamp() {
  const d = (typeof DATA !== 'undefined' && DATA) || {};
  const s = d.matches_checked_iso || d.matches_updated_iso || '';
  if (s) {
    const t = Date.parse(s);
    if (!Number.isNaN(t)) return new Intl.DateTimeFormat('ar-EG', { timeZone: 'Africa/Cairo', hour: 'numeric', minute: '2-digit', hour12: true }).format(new Date(t));
  }
  const raw = d.matches_checked_at || d.matches_updated_at || '';
  const m = String(raw).match(/^(\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2}) (AM|PM)$/);
  if (m) {
    const hh = (+m[4]) % 12 + (m[6] === 'PM' ? 12 : 0);
    const t = Date.UTC(+m[1], +m[2] - 1, +m[3], hh - 2, +m[5]);
    return new Intl.DateTimeFormat('ar-EG', { timeZone: 'Africa/Cairo', hour: 'numeric', minute: '2-digit', hour12: true }).format(new Date(t));
  }
  return raw;
}

function statusNote(m) {
  if (m.state === 'in') {
    if (_matchDataAgeMs() > 20 * 60 * 1000) return 'آخر تحديث ' + _matchDataStamp();
    /* A league match is over about two hours after kick-off. If the source still calls
       it live long after that, it has not told us the result, and «مباشر» would be our
       guess rather than its answer. */
    const k = Date.parse(m.date || '');
    if (!Number.isNaN(k) && Date.now() - k > 150 * 60 * 1000) return 'في انتظار النتيجة النهائية';
    return 'مباشر';
  }
  if (m.detail === 'FT' || m.state === 'post') return 'انتهت';
  const t = Date.parse(m.date || '');
  if (!Number.isNaN(t) && t <= Date.now()) return '⏳ في انتظار تحديث المصدر'; // عدّى موعد البداية والمصدر لسه مجدولة - لا نعرف: تأجيل/إلغاء/انتهاء محتمل
  return 'مجدولة';
}

function needsLivePoll(m) {
  if (m._stale) return true;
  if (m.detail === 'FT' || m.state === 'post') return false; // مباراة بدا وقتها ولم تُحسم: تُستعلم مباشرة حتى لو الخلاصة تقول pre
  const t = Date.parse(m.date || '');
  if (Number.isNaN(t)) return false;
  const now = Date.now();
  return t <= now && now - t <= 36 * 3600 * 1000; // نافذة استعلام فقط، وليست حالة عرض
}

function renderFeaturedMatch() {
  const el = document.getElementById('featuredMatch');
  if (!el) return;
  const all = [];
  MATCHES.forEach(g => (g.items || []).forEach(m => all.push(Object.assign({}, m, { league: g.league, big: g.big }))));
  const live = all.filter(m => m.state === 'in');
  const upcoming = all.filter(m => { const t = Date.parse(m.date || ''); return !Number.isNaN(t) && t > Date.now(); });
  let m = null, mode = null;
  if (live.length) {
    m = (live.filter(x => x.big)[0] || live[0]);
    mode = 'live';
  } else {
    const bigs = upcoming.filter(x => x.big);
    const pool = bigs.length ? bigs : upcoming;
    if (pool.length) {
      pool.sort((a, b) => String(a.date || '9999').localeCompare(String(b.date || '9999')));
      m = pool[0];
      mode = 'pre';
    }
  }
  if (!m) { el.innerHTML = ''; _featTarget = null; return; }
  const tag = m.eid + '|' + m.slug + '|' + m.home + ' × ' + m.away;
  if (mode === 'live') {
    _featTarget = null;
    el.innerHTML = `<div class="feat-card" data-match="${tag}">
      <div class="feat-league">🔴 ${m.league}</div>
      <div class="feat-teams">
        <div class="feat-team">${teamLogo(m.homeLogo)}<span>${arClub(m.home)}</span><bdi dir="ltr" style="display:block;font-size:1.7em;font-weight:800;line-height:1.15;">${m.hs}</bdi></div>
        <div class="feat-score"><small style="font-size:1em;">${m.detail}</small></div>
        <div class="feat-team">${teamLogo(m.awayLogo)}<span>${arClub(m.away)}</span><bdi dir="ltr" style="display:block;font-size:1.7em;font-weight:800;line-height:1.15;">${m.as}</bdi></div>
      </div>
      <div class="feat-cta">🔴 مباشر الآن — اضغط لمتابعة المباراة</div>
    </div>`;
  } else {
    const target = m.date ? new Date(m.date) : null;
    const valid = target && !isNaN(target.getTime());
    _featTarget = valid ? target : null;
    el.innerHTML = `<div class="feat-card" data-match="${tag}">
      <div class="feat-league">⭐ ${m.league}</div>
      <div class="feat-teams">
        <div class="feat-team">${teamLogo(m.homeLogo)}<span>${arClub(m.home)}</span></div>
        <div class="feat-vs">VS</div>
        <div class="feat-team">${teamLogo(m.awayLogo)}<span>${arClub(m.away)}</span></div>
      </div>
      <div class="feat-cd">${valid ? countdownInner(target) : '🕐 ' + m.time}</div>
      <div class="feat-cta">اضغط لمتابعة المباراة</div>
    </div>`;
    if (valid && !_featTimer) {
      _featTimer = setInterval(function () {
        try {
          const cdEl = document.querySelector('#featuredMatch .feat-cd');
          if (cdEl && _featTarget) {
            cdEl.innerHTML = countdownInner(_featTarget);
            if (_featTarget - Date.now() <= 0) renderFeaturedMatch();
            refreshLiveScores();
          }
        } catch (e) {}
      }, 1000);
    }
  }
}


/* ===== الرئيسية: شريط المباريات (تصور المرحلة الأولى) — بيانات ESPN الحقيقية فقط ===== */
var edgeHomeDay = 0;
function edgeMatchDay(d) {
  edgeHomeDay = d;
  document.querySelectorAll('#homeMatchTabs .edge-mtab').forEach(b => b.classList.toggle('active', Number(b.dataset.day) === d));
  renderHomeMatches();
}
function edgeCairoDay(offset) {
  const fmt = new Intl.DateTimeFormat('en-CA', { timeZone: 'Africa/Cairo', year: 'numeric', month: '2-digit', day: '2-digit' });
  return fmt.format(new Date(Date.now() + offset * 86400000));
}
function renderHomeMatches() {
  const el = document.getElementById('homeMatches');
  if (!el) return;
  const all = [];
  MATCHES.forEach(g => (g.items || []).forEach(m => all.push(Object.assign({}, m, { league: g.league }))));
  if (!all.length) { el.innerHTML = '<div class="card">لا توجد مباريات مسجلة حاليًا</div>'; return; }
  const wanted = edgeCairoDay(edgeHomeDay);
  const inDay = m => { const t = Date.parse(m.date || ''); if (Number.isNaN(t)) return false;
    return new Intl.DateTimeFormat('en-CA', { timeZone: 'Africa/Cairo', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date(t)) === wanted; };
  const dayAll = all.filter(inDay);
  if (!dayAll.length) { el.innerHTML = '<div class="card">لا توجد مباريات مسجلة في هذا اليوم</div>'; return; }
  const now = Date.now();
  const ts = m => { const t = Date.parse(m.date || ''); return Number.isNaN(t) ? 0 : t; };
  const live = dayAll.filter(m => matchState(m) === 'in');
  const upcoming = dayAll.filter(m => matchState(m) === 'pre').sort((a, b) => ts(a) - ts(b));
  const finished = dayAll.filter(m => matchState(m) === 'post').sort((a, b) => ts(b) - ts(a));
  const ordered = live.concat(upcoming, finished).slice(0, 40);
  /* الدوري المصري الأول على الواجهة: لو فيه ماتشات مصرية في اليوم المعروض بتتقدم، ولو مفيش
     بيظهر كارت بالجولة الجاية وتاريخها. الواجهة دي بيفتحها الجمهور المصري عشان دوريه، ومش
     منطقي يلاقي وراه نتيجة أوروبية. */
  const isEgy = m => m.slug === 'egy.1';
  const egyToday = ordered.filter(isEgy);
  const othersToday = ordered.filter(m => !isEgy(m));
  let nextEgy = null;
  if (!egyToday.length) {
    const later = all.filter(m => isEgy(m) && Date.parse(m.date || '') > Date.now())
      .sort((a, b) => Date.parse(a.date) - Date.parse(b.date));
    nextEgy = later[0] || null;
  }
  const egyCard = nextEgy ? `<div class="edge-mcard" onclick="goMulti(['matches','tv'], null)">
      <div class="edge-mleague">🇪🇬 الدوري المصري — الجولة الجاية</div>
      <div class="edge-mrow">${teamLogo(nextEgy.homeLogo)} <span class="edge-mt">${arClub(nextEgy.home)}</span></div>
      <div class="edge-mrow">${teamLogo(nextEgy.awayLogo)} <span class="edge-mt">${arClub(nextEgy.away)}</span></div>
      <div class="edge-mscore edge-pre">${fmtCairoTime(nextEgy)}</div>
      <div class="edge-mstatus">${scheduledWhen(nextEgy) || (nextEgy.dateAr || '')}</div>
    </div>` : '';
  const strip = (egyToday.length ? egyToday.concat(othersToday) : ordered);
  el.innerHTML = egyCard + strip.map(m => {
    let center, homeRow, awayRow;
    const sc = v => `<bdi class="edge-msc" dir="ltr">${v}</bdi>`;
    const hasScore = m.hs != null && m.as != null && m.hs !== '' && m.as !== '';
    if (matchState(m) === 'in') {
      homeRow = `<div class="edge-mrow edge-live">${teamLogo(m.homeLogo)} <span class="edge-mt">${arClub(m.home)}</span>${hasScore ? sc(m.hs) : ''}</div>`;
      awayRow = `<div class="edge-mrow edge-live">${teamLogo(m.awayLogo)} <span class="edge-mt">${arClub(m.away)}</span>${hasScore ? sc(m.as) : ''}</div>`;
      center = `<div class="edge-mstatus">🔴 مباشر ${m.detail || ''}</div>`;
    } else if (m.detail === 'FT' && m.hs != null) {
      homeRow = `<div class="edge-mrow">${teamLogo(m.homeLogo)} <span class="edge-mt">${arClub(m.home)}</span>${hasScore ? sc(m.hs) : ''}</div>`;
      awayRow = `<div class="edge-mrow">${teamLogo(m.awayLogo)} <span class="edge-mt">${arClub(m.away)}</span>${hasScore ? sc(m.as) : ''}</div>`;
      center = `<div class="edge-mstatus">انتهت ${m.dateAr || ''}</div>`;
    } else if (m._stale && m.hs != null && m.as != null) {
      const ck = lastKnownCheck(m);
      homeRow = `<div class="edge-mrow" style="color:#a8a29a;">${teamLogo(m.homeLogo)} <span class="edge-mt">${arClub(m.home)}</span>${sc(m.hs)}</div>`;
      awayRow = `<div class="edge-mrow" style="color:#a8a29a;">${teamLogo(m.awayLogo)} <span class="edge-mt">${arClub(m.away)}</span>${sc(m.as)}</div>`;
      center = `<div class="edge-mstatus">⏳ في انتظار تحديث المصدر · آخر نتيجة معروفة${ck ? ' حتى ' + fmtStamp(ck) : ''}</div>`;
    } else {
      const tstr = fmtCairoTime(m);
      const note = statusNote(m);
      homeRow = `<div class="edge-mrow">${teamLogo(m.homeLogo)} <span class="edge-mt">${arClub(m.home)}</span></div>`;
      awayRow = `<div class="edge-mrow">${teamLogo(m.awayLogo)} <span class="edge-mt">${arClub(m.away)}</span></div>`;
      center = `<div class="edge-mscore edge-pre">${tstr}</div><div class="edge-mstatus">${note}${m.dateAr ? ' — ' + m.dateAr : ''}</div>`;
    }
    return `<div class="edge-mcard" onclick="goMulti(['matches','tv'], null)">
      <div class="edge-mleague">${m.league}</div>
      ${homeRow}
      ${awayRow}
      ${center}
    </div>`;
  }).join('');
}

/* ===== النتايج اللايف — التحديث المباشر من ESPN متوقف مؤقتًا =====
   2026-11-26: paused. Disney/ESPN terms (https://disneytermsofuse.com/english/ clause x) prohibit
   automated extraction; no endpoint-specific permission found. Last verified snapshot stays with
   honest stamps. Set to false to resume only with a permitted route. */
const ESPN_LIVE_PAUSED = true;
function refreshLiveScores() {
  if (ESPN_LIVE_PAUSED) return; // التحديث المباشر متوقف مؤقتًا - شروط استخدام المصدر
  const _rlNow = Date.now();
  if (_rlNow - (window._liveFetchAt || 0) < 45000) return; // ٤٥ ثانية على الأقل بين طلبات المصدر - نداءات مؤقت العد التنازلي كل ثانية تبقى بلا تكلفة شبكة
  const liveSlugs = {};
  MATCHES.forEach(g => (g.items || []).forEach(m => {
    if (m.state === 'in' || needsLivePoll(m)) {
      let q = '';
      const t1 = Date.parse(m.date || '');
      if ((m._stale || (!Number.isNaN(t1) && Date.now() - t1 > 3 * 3600 * 1000)) && !Number.isNaN(t1)) q = '?dates=' + new Date(t1).toISOString().slice(0, 10).replace(/-/g, '');
      liveSlugs[m.slug + '|' + q] = 1;
    }
  }));
  const slugs = Object.keys(liveSlugs);
  if (!slugs.length) return;
  window._liveFetchAt = _rlNow;
  Promise.all(slugs.map(key =>
    fetch('https://site.api.espn.com/apis/site/v2/sports/soccer/' + key.split('|')[0] + '/scoreboard' + (key.split('|')[1] || ''))
      .then(r => r.ok ? r.json() : null)
      .catch(() => null)
  )).then(results => {
    let changed = false;
    results.forEach(data => {
      if (!data || !data.events) return;
      data.events.forEach(ev => {
        try {
          const comp = ev.competitions[0];
          const comps = comp.competitors || [];
          const home = comps.find(c => c.homeAway === 'home');
          const away = comps.find(c => c.homeAway === 'away');
          const st = comp.status && comp.status.type ? comp.status.type.state : null;
          const detail = comp.status && comp.status.type ? comp.status.type.shortDetail : '';
          MATCHES.forEach(g => (g.items || []).forEach(m => {
            if (String(m.eid) === String(ev.id)) {
              if (home && away) {
                if (m.hs !== home.score || m.as !== away.score) changed = true;
                m.hs = home.score;
                m.as = away.score;
              }
              if (detail && m.detail !== detail) { m.detail = detail; changed = true; }
              if (st && m.state !== st) { m.state = st; changed = true; }
              if (st) { m._stale = false; m._liveAt = Date.now(); }
            }
          }));
        } catch (e) {}
      });
    });
    if (changed) {
      window._liveOverlayAt = Date.now();
      renderMatches();
      renderFeaturedMatch();
      if (typeof renderHomeMatches === 'function') renderHomeMatches();
      if (typeof renderFreshness === 'function') renderFreshness();
    }
  }).catch(() => {});
}
const DAYS_AR = {"Saturday": "السبت", "Sunday": "الأحد", "Monday": "الاثنين", "Tuesday": "الثلاثاء", "Wednesday": "الأربعاء", "Thursday": "الخميس", "Friday": "الجمعة"};

function matchDateBadge(m) {
  const now = new Date();
  let dayLabel = "";
  if (m.date) {
    const md = new Date(m.date);
    const diff = Math.floor((md.setHours(0,0,0,0) - new Date().setHours(0,0,0,0)) / 86400000);
    if (diff === 0) dayLabel = "النهاردة";
    else if (diff === 1) dayLabel = "بكرة";
    else if (diff === -1) dayLabel = "امبارح";
    else dayLabel = (DAYS_AR[m.day] || "") + " " + (m.dateAr || "");
  }
  return dayLabel ? `<div class="m-day">${dayLabel}</div>` : '';
}

/* تاريخ المباراة بكلام واضح، لكل ماتش مجدول: النهاردة أو بكرة، وإلا اسم اليوم والتاريخ.
   البطولة الواحدة بقت بتعرض الجولة الجاية كلها مهما بعدت، فماتش بعد تلات أسابيع لازم يبان
   بتاريخه ومش ممكن يتقري كإنه قريب. */
function scheduledWhen(m) {
  const t = Date.parse(m.date || '');
  const dateAr = m.dateAr || '';
  if (Number.isNaN(t)) return dateAr;
  const d = new Date(t);
  const today = new Date();
  const a = new Date(d.getFullYear(), d.getMonth(), d.getDate());
  const b = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  const diff = Math.round((a - b) / 86400000);
  if (diff === 0) return 'النهاردة ' + dateAr;
  if (diff === 1) return 'بكرة ' + dateAr;
  const dayName = /[\u0600-\u06FF]/.test(String(m.day || '')) ? m.day : (DAYS_AR[m.day] || '');
  return ((dayName ? dayName + ' ' : '') + dateAr).trim();
}

function matchRow(m) {
  const timeStr = fmtCairoTime(m);
  const staleKnown = m._stale && m.hs != null && m.as != null;
  const scored = (m.detail === 'FT' && m.hs != null) || staleKnown;
  const scStyle = scored && staleKnown ? ' style="font-weight:800;color:#a8a29a;"' : ' style="font-weight:800;"';
  const hSc = scored ? `<bdi dir="ltr"${scStyle}>${m.hs}</bdi>` : '';
  const aSc = scored ? `<bdi dir="ltr"${scStyle}>${m.as}</bdi>` : '';
  const center = (m.detail === 'FT' && m.hs != null)
    ? `<span class="live-score" style="font-size:.8em;color:#a8a29a;">FT</span>`
    : (staleKnown
      ? `<span class="live-score" style="font-size:.8em;color:#a8a29a;">⏳</span>`
      : `<span class="live-score" style="color:#a8a29a;font-size:1.05em;">${timeStr}</span>`);
  const ck = staleKnown ? lastKnownCheck(m) : '';
  const meta = staleKnown ? `⏳ في انتظار تحديث المصدر · آخر نتيجة معروفة${ck ? ' حتى ' + fmtStamp(ck) : ''}` : `${statusNote(m)}${matchState(m) === 'pre' ? (scheduledWhen(m) ? ' — ' + scheduledWhen(m) : '') : (m.dateAr ? ' — ' + m.dateAr : '')}`;
  const shareTxt = (m.detail === 'FT' && m.hs != null) ? `النتيجة: ${arClub(m.home)} ${m.hs} - ${m.as} ${arClub(m.away)}` : `${arClub(m.home)} × ${arClub(m.away)} — ${statusNote(m)}`;
  return `<div class="live-card"><div class="live-teams"><span class="team-link" data-team="${m.slug}|${m.homeId}|${m.home}">${teamLogo(m.homeLogo)} ${arClub(m.home)} ${hSc}</span>${center}<span class="team-link" data-team="${m.slug}|${m.awayId}|${m.away}">${aSc} ${arClub(m.away)} ${teamLogo(m.awayLogo)}</span></div><div class="live-meta">${meta} ${edgeShareBtn(shareTxt, shareTxt, 'https://andrew101018.github.io/EDGE/')}</div></div>`;
}


/* ===== الفيد الحيّ من برانش live =====
   main is rewritten by the match chain every ninety seconds, and every one of those commits cancels
   the Pages build that publishes this page - so the page's own copy can be hours old while the feeds
   are seconds old. The feeds are read straight from the live branches instead, with a cache-buster.
   When that read fails the page keeps its bundled copy and says so: a page with old numbers and a
   warning is better than a page with no numbers, but it must never pass old numbers off as live. */
var LIVE_FEEDS = {
  pl: 'https://raw.githubusercontent.com/andrew101018/EDGE/live/pl-tsdb.json',
  lg: 'https://raw.githubusercontent.com/andrew101018/EDGE/live-leagues/leagues-tsdb.json'
};
var LIVE_LEAGUES = {
  pl: ['الدوري الإنجليزي', 'eng.1'], laliga: ['الدوري الإسباني', 'esp.1'],
  bundesliga: ['الدوري الألماني', 'ger.1'], ligue1: ['الدوري الفرنسي', 'fra.1'],
  seriea: ['الدوري الإيطالي', 'ita.1'], ucl: ['دوري أبطال أوروبا', 'ucl'],
  egypt: ['الدوري المصري', 'egy.1'], eredivisie: ['الدوري الهولندي', 'ned.1'],
  superlig: ['الدوري التركي', 'tur.1'], mls: ['الدوري الأمريكي', 'usa.1'],
  ligamx: ['الدوري المكسيكي', 'mex.1']
};

function liveItem(m) {
  return {
    home: m.home, away: m.away, hs: m.hs, as: m.as, date: m.kickoff,
    state: m.live ? 'in' : (m.finished ? 'post' : 'pre'),
    detail: m.finished ? 'FT' : (m.live ? 'مباشر' : '')
  };
}

async function fetchLiveFeeds() {
  const bust = '?t=' + Date.now();
  const one = async function (url) {
    const r = await fetch(url + bust, { cache: 'no-store' });
    if (!r.ok) throw new Error('feed ' + r.status);
    return r.json();
  };
  const both = await Promise.all([one(LIVE_FEEDS.pl), one(LIVE_FEEDS.lg)]);
  const pl = both[0], lg = both[1];
  const blocks = [];
  if (pl && pl.matches && pl.matches.length) {
    const n = LIVE_LEAGUES.pl;
    blocks.push({ league: n[0], slug: n[1], big: true, items: pl.matches.map(liveItem) });
  }
  ((lg && lg.leagues) || []).forEach(function (L) {
    if (!L.matches || !L.matches.length) return;
    const n = LIVE_LEAGUES[L.key] || [L.key, L.key];
    blocks.push({ league: n[0], slug: n[1], big: true, items: L.matches.map(liveItem) });
  });
  if (!blocks.length) throw new Error('feeds carried no fixtures');
  return {
    blocks: blocks,
    stamps: {
      pl: (pl && pl.generated_at) || '',
      lg: (lg && lg.generated_at) || ''
    }
  };
}

/* its own element: the note under the strip is rewritten by other code, and a line that says the
   numbers are live has to be a line nothing else owns */
function liveNote(text) {
  let n = document.getElementById('liveFeedNote');
  if (!n) {
    n = document.createElement('div');
    n.id = 'liveFeedNote';
    n.style.cssText = 'font-size:.78em;color:#ffb454;margin:4px 2px 2px;text-align:right;';
    const host = document.getElementById('homeMatches');
    if (!host || !host.parentNode) return;
    host.parentNode.insertBefore(n, host.nextSibling);
  }
  n.textContent = text;
}

/* Every number on the page has to be the oldest thing it depends on, never the newest thing we would
   like to show. Two feeds age at different speeds, so one "live" line with one clock is a claim the
   data cannot support: each feed gets its own time when they differ, and a feed more than five minutes
   old is named as stale instead of being folded into the fresher number. */
var LIVE_STALE_MINUTES = 5;

function liveAgo(stamp) {
  const t = Date.parse(stamp || '');
  if (Number.isNaN(t)) return null;
  return Math.floor((Date.now() - t) / 60000);
}

function liveLine(stamps) {
  const pl = stamps && stamps.pl, lg = stamps && stamps.lg;
  const fmt = s => (s || '').replace('T', ' ').replace(/\.\d+/, '').replace('Z', ' UTC');
  const plAge = liveAgo(pl), lgAge = liveAgo(lg);
  const stale = a => a !== null && a > LIVE_STALE_MINUTES;
  if (pl && lg && stale(plAge) && stale(lgAge)) {
    return '⚠️ الفيدين مش محدّثين — الدوري الإنجليزي ' + fmt(pl) + '، وباقي الدوريات ' + fmt(lg);
  }
  if (pl && stale(plAge)) {
    return '🟢 مباشر — باقي الدوريات آخر قراءة ' + fmt(lg) + ' · الدوري الإنجليزي آخر تحديث ' + fmt(pl);
  }
  if (lg && stale(lgAge)) {
    return '🟢 مباشر — الدوري الإنجليزي آخر قراءة ' + fmt(pl) + ' · باقي الدوريات آخر تحديث ' + fmt(lg);
  }
  const newest = [pl, lg].filter(Boolean).sort().pop() || '';
  return newest ? '🟢 مباشر من الفيد — آخر قراءة ' + fmt(newest) : '🟢 مباشر من الفيد';
}

async function loadLiveFeeds() {
  try {
    const live = await fetchLiveFeeds();
    MATCHES = live.blocks;
    if (typeof DATA === 'object' && DATA) DATA.matches = live.blocks;
    renderMatches();
    if (typeof renderHomeMatches === 'function') renderHomeMatches();
    if (typeof renderFeaturedMatch === 'function') renderFeaturedMatch();
    liveNote(liveLine(live.stamps));
    /* the freshest stamp the strip is reading right now, for the one warning line beside it: the
       warning has to measure the same source the strip does, or the page contradicts itself */
    window._liveFeedStamp = [live.stamps.pl, live.stamps.lg].filter(Boolean).sort().pop() || '';
    if (typeof renderFreshness === 'function') renderFreshness();
  } catch (e) {
    liveNote('⚠️ مش لحظي — دي آخر نسخة محفوظة على الصفحة، والفيد مش مقروء دلوقتي');
    if (window.console) console.warn('live feeds unreadable:', e && e.message);
  }
}

/* after the bundled copy has painted: the page is never empty while the read is in flight */
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', function () { setTimeout(loadLiveFeeds, 0); });
} else {
  setTimeout(loadLiveFeeds, 0);
}

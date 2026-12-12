/* EDGE: anonymous visit counter (GoatCounter). No cookies, no personal data, no cross-site tracking. */
(function () {
  if (window.__edgeStats) return; window.__edgeStats = 1;
  // Count the page path only: query strings (e.g. ?v=2) must not split one page into many.
  window.goatcounter = window.goatcounter || {};
  window.goatcounter.path = function (p) { return String(p || location.pathname).replace(/[?#].*$/, ''); };
  var s = document.createElement('script');
  s.async = true; s.src = 'https://gc.zgo.at/count.js';
  s.setAttribute('data-goatcounter', 'https://edgefootball.goatcounter.com/count');
  document.head.appendChild(s);
  // Use fixed event labels only. Never pass order copy, destination URLs, product options or identifiers.
  if (/^\/EDGE\/store(?:\/|$)/.test(location.pathname)) {
    document.addEventListener('click', function (e) {
      if (e.defaultPrevented || !e.target || !e.target.closest) return;
      var a = e.target.closest('a');
      if (!a) return;
      var eventName;
      if (a.matches('a.offer-cta[href$="#bundles"]')) {
        eventName = 'edge_store_offer_open';
      } else if (a.classList.contains('ob-tg')) {
        var bundle = a.closest('.bo');
        if (bundle && !bundle.dataset.msg) return;
        eventName = bundle ? 'edge_store_bundle_telegram_click' : 'edge_store_product_telegram_click';
      } else if (a.origin === 'https://t.me' && a.pathname.toLowerCase() === '/andygamall') {
        eventName = 'edge_store_general_telegram_click';
      }
      if (eventName && typeof window.goatcounter.count === 'function') {
        window.goatcounter.count({event: true, path: eventName, title: eventName});
      }
    });
  }
  function line() {
    if (document.getElementById('edge-privacy')) return;
    var p = document.createElement('p');
    p.id = 'edge-privacy';
    p.style.cssText = 'text-align:center;font:12px/1.6 system-ui,sans-serif;color:#8a94a8;margin:18px 12px 80px;direction:rtl';
    p.innerHTML = 'الموقع بيعدّ الزيارات بشكل مجهول: من غير كوكيز ولا بيانات شخصية. <a href="https://andrew101018.github.io/EDGE/about.html#privacy" style="color:#ff8a1f">التفاصيل</a>';
    document.body.appendChild(p);
  }
  if (document.body) line(); else document.addEventListener('DOMContentLoaded', line);
})();

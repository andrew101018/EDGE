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

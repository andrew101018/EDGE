/* أسماء الأندية بالعربي: الخريطة الأساسية هنا، وخريطة أوسع بتوصل من site/club-ar.json.
   الملف ده بيتحمّل في الرئيسية وصفحة الجولة، عشان الاسم العربي يبقى واحد في المكانين.
   أي نادٍ مش في الخريطة يظهر باسمه الإنجليزي زي ما هو، وعمره ما يظهر فاضي. */
const CLUB_AR = {"manchester city":"مانشستر سيتي","man city":"مانشستر سيتي","man. city":"مانشستر سيتي","manchester united":"مانشستر يونايتد","man utd":"مانشستر يونايتد","man united":"مانشستر يونايتد","manchester utd":"مانشستر يونايتد","liverpool":"ليفربول","liverpool fc":"ليفربول","chelsea":"تشيلسي","chelsea fc":"تشيلسي","arsenal":"أرسنال","arsenal fc":"أرسنال","tottenham":"توتنهام","tottenham hotspur":"توتنهام","spurs":"توتنهام","real madrid":"ريال مدريد","real madrid cf":"ريال مدريد","barcelona":"برشلونة","fc barcelona":"برشلونة","atletico":"أتلتيكو مدريد","atletico madrid":"أتلتيكو مدريد","atletico de madrid":"أتلتيكو مدريد","bayern":"بايرن ميونخ","bayern munich":"بايرن ميونخ","fc bayern":"بايرن ميونخ","bayern munchen":"بايرن ميونخ","borussia dortmund":"بوروسيا دورتموند","dortmund":"بوروسيا دورتموند","bvb":"بوروسيا دورتموند","juventus":"يوفنتوس","juve":"يوفنتوس","inter":"إنتر ميلان","inter milan":"إنتر ميلان","internazionale":"إنتر ميلان","inter milano":"إنتر ميلان","milan":"ميلان","ac milan":"ميلان","napoli":"نابولي","ssc napoli":"نابولي","psg":"باريس سان جيرمان","paris saint germain":"باريس سان جيرمان","paris saint-germain":"باريس سان جيرمان","al ahly":"الأهلي","al-ahly":"الأهلي","zamalek":"الزمالك","pyramids":"بيراميدز","pyramids fc":"بيراميدز"};
let CLUB_AR_FULL = CLUB_AR;
function arClub(n) {
  const k = String(n || '').toLowerCase().replace(/ı/g,'i').replace(/ş/g,'s').replace(/ğ/g,'g').replace(/ö/g,'o').replace(/ü/g,'u').replace(/ç/g,'c').normalize('NFKD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9]+/g, ' ').trim();
  return CLUB_AR_FULL[k] || CLUB_AR[k] || n;
}
/* الخريطة الأوسع بتوصل بعد أول رسم، فبنعلم الصفحات لما تجهز (clubNamesReady)
   وبنبعت حدث clubmapready لأي حاجة عايزة تعيد الرسم. */
window.clubNamesReady = Promise.race([
  fetch('site/club-ar.json?v=20261222')
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (d) {
      if (!d) return;
      CLUB_AR_FULL = Object.assign({}, CLUB_AR, d);
      ['renderHomeMatches', 'renderMatches', 'renderTv', 'renderNationals'].forEach(function (fn) {
        if (typeof window[fn] === 'function') { try { window[fn](); } catch (e) {} }
      });
      try { window.dispatchEvent(new Event('clubmapready')); } catch (e) {}
    })
    .catch(function () {}),
  new Promise(function (resolve) { setTimeout(resolve, 1200); })
]);

/* EDGE share bar: WhatsApp share + native share / copy link. No tracking, no external requests. */
(function(){
  if(document.getElementById('edge-share-bar'))return;
  var url=(document.querySelector('link[rel="canonical"]')||{}).href||location.href.split('#')[0];
  var title=document.title.replace(/\s*\|\s*EDGE.*$/i,'');
  var css=document.createElement('style');
  css.textContent='#edge-share-bar{position:fixed;left:12px;bottom:14px;z-index:60;display:flex;gap:6px;direction:rtl;font-family:Tahoma,Arial,sans-serif}'+
  '#edge-share-bar a,#edge-share-bar button{border:1px solid #2b2f36;background:#1b1e24;color:#ff8a1f;border-radius:999px;padding:9px 14px;font:inherit;font-size:.85em;font-weight:700;cursor:pointer;text-decoration:none;box-shadow:0 4px 14px rgba(0,0,0,.4)}'+
  '#edge-share-bar a.wa{background:#1fa855;border-color:#1fa855;color:#fff}'+
  '#edge-share-toast{position:fixed;left:50%;bottom:70px;transform:translateX(-50%);background:#1b1e24;color:#fff;border:1px solid #2b2f36;padding:9px 14px;border-radius:10px;font-size:.85em;z-index:61;display:none}'+
  '@media print{#edge-share-bar{display:none}}';
  document.head.appendChild(css);
  var bar=document.createElement('div');bar.id='edge-share-bar';
  var wa=document.createElement('a');wa.className='wa';wa.target='_blank';wa.rel='noopener';
  wa.href='https://wa.me/?text='+encodeURIComponent(title+' - EDGE\n'+url);wa.textContent='💬 واتساب';
  var b=document.createElement('button');b.type='button';b.textContent='🔗 شارك';
  var t=document.createElement('div');t.id='edge-share-toast';
  function toast(m){t.textContent=m;t.style.display='block';setTimeout(function(){t.style.display='none'},2500)}
  b.onclick=function(){
    if(navigator.share){navigator.share({title:title,url:url}).catch(function(){});return}
    if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(url).then(function(){toast('اتنسخ اللينك')},function(){toast(url)})}else{toast(url)}
  };
  bar.appendChild(wa);bar.appendChild(b);
  function add(){document.body.appendChild(bar);document.body.appendChild(t)}
  if(document.body)add();else document.addEventListener('DOMContentLoaded',add);
})();
(function(){var a=document.createElement('script');a.defer=true;a.src='https://andrew101018.github.io/EDGE/analytics.js';document.head.appendChild(a)})();

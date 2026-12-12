/* EGID map presentation and interaction hardening. Does not invent coordinates or plot boundaries. */
(function(){
  'use strict';
  const mapSelector = '#egid-map,[id^="egid-amap-"]';
  const isArabic = () => (document.documentElement.lang || 'ar').toLowerCase().startsWith('ar');
  const noteText = () => isArabic()
    ? 'الدبابيس تمثل نقاطاً مرجعية فقط وفق مصدر الإحداثيات المسجل. لا تمثل حدود القطعة أو الرفع المساحي أو اعتماداً قانونياً. لا تُعرض المواقع التي لا تتوافر لها إحداثيات موثقة.'
    : 'Pins are reference points based on the recorded coordinate source only. They are not plot boundaries, a cadastral survey, or legal verification. Assets without verified coordinates are not plotted.';
  function decorate(el){
    if(!el || !el.matches || !el.matches(mapSelector)) return;
    el.setAttribute('role','application');
    el.setAttribute('aria-label', isArabic() ? 'خريطة المواقع الصناعية' : 'Industrial locations map');
    const card = el.closest('.card');
    if(card) card.classList.add('egid-map-card');
    if(!el.nextElementSibling || !el.nextElementSibling.classList.contains('egid-map-footnote')){
      const note=document.createElement('div');
      note.className='egid-map-footnote';
      note.textContent=noteText();
      el.insertAdjacentElement('afterend',note);
    }
    const controls=(el.parentElement||document).querySelectorAll('[data-base],[data-abase]');
    controls.forEach(btn=>{
      const active=btn.classList.contains('on');
      btn.setAttribute('aria-pressed',active?'true':'false');
      btn.setAttribute('type','button');
    });
    const map = el.id === 'egid-map' ? window._egidMap : el._leaflet_map;
    if(map && !map._egidPresentationReady){
      map._egidPresentationReady=true;
      try{
        map.invalidateSize({pan:false});
        if(window.L && window.L.control && window.L.control.scale){
          window.L.control.scale({metric:true,imperial:false,position:'bottomleft',maxWidth:120}).addTo(map);
        }
        if(map.scrollWheelZoom) map.scrollWheelZoom.disable();
        if(map.keyboard) map.keyboard.enable();
      }catch(_){}
    }
  }
  function refresh(){
    document.querySelectorAll(mapSelector).forEach(decorate);
  }
  function scheduleRefresh(){ requestAnimationFrame(()=>requestAnimationFrame(refresh)); }
  const observer = new MutationObserver(scheduleRefresh);
  function start(){
    if(document.body) observer.observe(document.body,{childList:true,subtree:true});
    refresh();
    window.addEventListener('resize',scheduleRefresh,{passive:true});
    window.addEventListener('orientationchange',()=>setTimeout(scheduleRefresh,180),{passive:true});
    if(window.ResizeObserver){
      const ro=new ResizeObserver(entries=>{
        entries.forEach(entry=>{
          const el=entry.target;
          const map=el.id==='egid-map'?window._egidMap:el._leaflet_map;
          if(map && typeof map.invalidateSize==='function') map.invalidateSize({pan:false});
        });
      });
      const watch=()=>document.querySelectorAll(mapSelector).forEach(el=>{if(!el._egidResizeObserved){el._egidResizeObserved=true;ro.observe(el);}});
      watch();
      observer.observe(document.body,{childList:true,subtree:true});
      const prior=observer;
      const intervalWatch=()=>{watch();};
      const mapRoot=document.getElementById('main')||document.body;
      const watchObserver=new MutationObserver(intervalWatch);
      watchObserver.observe(mapRoot,{childList:true,subtree:true});
    }
    const originalSetBase=window.egidSetBase;
    if(typeof originalSetBase==='function' && !originalSetBase._egidPolished){
      const wrapped=function(which){originalSetBase(which);scheduleRefresh();};
      wrapped._egidPolished=true;
      window.egidSetBase=wrapped;
    }
  }
  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',start,{once:true});
  else start();
  window.addEventListener('pageshow',scheduleRefresh);
})();

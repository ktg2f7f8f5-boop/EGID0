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


/* Live Frappe asset markers: only the server's published/verified projection is mapped. */
(function(){
  'use strict';
  const originalInit = window.egidInitMap;
  /* Do not expose static or owner-submitted sample coordinates in the public preview. */
  window.EGID_GEO = {};
  const mapUnavailable = function(message){
    const el = document.getElementById('egid-map');
    if (window._egidMap) { window._egidMap.remove(); window._egidMap = null; }
    if (el) el.innerHTML = '<div style="padding:24px;text-align:center;color:var(--sec);line-height:1.8">' + message + '</div>';
  };
  if (typeof originalInit !== 'function' || originalInit._egidLiveWrapped) return;
  const loadLiveAssets = function(){
    if (!window.EGID_API_BASE || !window.EGIDFrappeClient || !window.L || !window._egidMap) return;
    let client;
    try { client = window.EGIDFrappeClient.create({ basePath: window.EGID_API_BASE }); }
    catch (_) { return; }
    Promise.resolve(client.listPublishedAssets({ page_length: 50 })).then(function(result){
      const map = window._egidMap;
      if (!map || !window.L) return;
      if (window._egidLiveAssetLayer) map.removeLayer(window._egidLiveAssetLayer);
      const layer = window.L.layerGroup();
      const bounds = [];
      (result && result.items || []).forEach(function(asset){
        const lat = Number(asset.latitude), lng = Number(asset.longitude);
        if (!Number.isFinite(lat) || !Number.isFinite(lng) || lat < -90 || lat > 90 || lng < -180 || lng > 180) return;
        const marker = window.L.marker([lat,lng]);
        const popup = document.createElement('div');
        const heading = document.createElement('strong');
        heading.textContent = asset.asset_title || asset.name || 'EGID asset';
        popup.appendChild(heading);
        const details = document.createElement('div');
        details.textContent = [asset.city,asset.industrial_zone,asset.asset_type].filter(Boolean).join(' · ');
        popup.appendChild(details);
        const state = document.createElement('small');
        state.textContent = (document.documentElement.lang || 'ar').toLowerCase().startsWith('ar')
          ? 'موقع معتمد من مراجعة EGID' : 'EGID-reviewed coordinates';
        popup.appendChild(state);
        marker.bindPopup(popup);
        marker.addTo(layer);
        bounds.push([lat,lng]);
      });
      layer.addTo(map);
      window._egidLiveAssetLayer = layer;
      if (bounds.length) {
        map.fitBounds(bounds,{padding:[28,28],maxZoom:15});
        map.invalidateSize({pan:false});
      } else {
        mapUnavailable((document.documentElement.lang || 'ar').toLowerCase().startsWith('ar')
          ? 'لا توجد مواقع منشورة بإحداثيات معتمدة حتى الآن.'
          : 'No published assets with verified coordinates are available yet.');
      }
    }).catch(function(error){
      mapUnavailable((document.documentElement.lang || 'ar').toLowerCase().startsWith('ar')
        ? 'تعذر تحميل بيانات المواقع المعتمدة من خادم EGID.'
        : 'Could not load verified locations from the EGID server.');
      window.dispatchEvent(new CustomEvent('egid:map-data-unavailable',{detail:{message:error && error.message || 'Unavailable'}}));
    });
  };
  const wrapped = function(){
    if (!window.EGID_API_BASE || !window.EGIDFrappeClient) {
      mapUnavailable((document.documentElement.lang || 'ar').toLowerCase().startsWith('ar')
        ? 'معاينة الخرائط غير متصلة بقاعدة Frappe. ستظهر المواقع بعد ربط الخادم واعتماد الإحداثيات.'
        : 'The map preview is not connected to Frappe. Locations will appear after the server is connected and coordinates are reviewed.');
      return;
    }
    if (window.L) {
      originalInit();
      loadLiveAssets();
    } else if (typeof window.egidLoadLeaflet === 'function') {
      window.egidLoadLeaflet(function(error){
        if (error || !window.L) { originalInit(); return; }
        originalInit();
        loadLiveAssets();
      });
    } else {
      originalInit();
    }
  };
  wrapped._egidLiveWrapped = true;
  window.egidInitMap = wrapped;
})();

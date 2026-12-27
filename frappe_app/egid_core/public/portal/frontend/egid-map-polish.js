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

  function isArabic(){
    return (document.documentElement.lang || 'ar').toLowerCase().startsWith('ar');
  }
  function setMapStatus(message, unavailable){
    const el = document.getElementById('egid-map');
    if(!el) return;
    let status = el.parentElement && el.parentElement.querySelector('.egid-map-status[data-map-status="main"]');
    if(!status){
      status = document.createElement('div');
      status.className = 'egid-map-status';
      status.dataset.mapStatus = 'main';
      const footnote = el.nextElementSibling && el.nextElementSibling.classList.contains('egid-map-footnote')
        ? el.nextElementSibling : el;
      footnote.insertAdjacentElement('afterend', status);
    }
    status.textContent = message;
    status.setAttribute('role', unavailable ? 'status' : 'note');
    if(unavailable){
      el.classList.add('egid-map-library-unavailable');
      el.setAttribute('data-map-fallback', isArabic()
        ? 'تعذر تحميل مكتبة الخريطة. تحقق من الاتصال ثم أعد فتح الصفحة.'
        : 'Map library could not load. Check the connection and reopen this page.');
    } else {
      el.classList.remove('egid-map-library-unavailable');
      el.removeAttribute('data-map-fallback');
    }
  }

  const loadLiveAssets = function(){
    if (!window.EGID_API_BASE || !window.EGIDFrappeClient || !window.L || !window._egidMap) return;
    let client;
    try { client = window.EGIDFrappeClient.create({ basePath: window.EGID_API_BASE }); }
    catch (_) {
      setMapStatus(isArabic()
        ? 'تعذر تهيئة اتصال الخادم؛ الخريطة الأساسية ما زالت متاحة.'
        : 'The server client could not be initialized; the base map remains available.', false);
      return;
    }
    Promise.resolve(client.listPublishedAssets({ page_length: 50 })).then(function(result){
      const map = window._egidMap;
      if (!map || !window.L) return;
      if (window._egidLiveAssetLayer) map.removeLayer(window._egidLiveAssetLayer);
      const layer = window.L.layerGroup();
      const bounds = [];
      (result && result.items || []).forEach(function(asset){
        const lat = Number(asset.latitude), lng = Number(asset.longitude);
        const hasPin = Number.isFinite(lat) && Number.isFinite(lng) &&
          lat >= -90 && lat <= 90 && lng >= -180 && lng <= 180;
        const popup = document.createElement('div');
        const heading = document.createElement('strong');
        heading.textContent = asset.asset_title || asset.name || 'EGID asset';
        popup.appendChild(heading);
        const details = document.createElement('div');
        details.textContent = [asset.city,asset.industrial_zone,asset.asset_type].filter(Boolean).join(' · ');
        popup.appendChild(details);
        const state = document.createElement('small');
        state.textContent = isArabic() ? 'بيانات موقع/حدود راجعتها EGID' : 'EGID-reviewed location / boundary evidence';
        popup.appendChild(state);
        const apps = document.createElement('div');
        apps.innerHTML = hasPin ? window.EGIDPlot.links(lat, lng, asset.asset_title || asset.name, isArabic() ? 'ar' : 'en') : '';
        popup.appendChild(apps);
        if (hasPin) {
          const marker = window.L.marker([lat,lng]);
          marker.bindPopup(popup.cloneNode(true));
          marker.addTo(layer);
          bounds.push([lat,lng]);
        }
        // A parcel outline is drawn only when the server projection includes
        // WGS84 vertices after both CAD calibration and boundary approval.
        let mapVertices = null;
        try {
          const raw = asset.cad_map_vertices_json;
          mapVertices = Array.isArray(raw) ? raw : (typeof raw === "string" && raw ? JSON.parse(raw) : null);
        } catch (_) { mapVertices = null; }
        if (Array.isArray(mapVertices) && mapVertices.length >= 3) {
          const polygonPoints = mapVertices.map(point => [Number(point.latitude), Number(point.longitude)]);
          const validPolygon = polygonPoints.every(point =>
            Number.isFinite(point[0]) && Number.isFinite(point[1]) &&
            point[0] >= -90 && point[0] <= 90 && point[1] >= -180 && point[1] <= 180
          );
          if (validPolygon) {
            const polygon = window.L.polygon(polygonPoints, {
              color: "#bd9650", weight: 2, fillColor: "#bd9650", fillOpacity: 0.16
            });
            polygon.bindPopup(popup.cloneNode(true));
            polygon.addTo(layer);
            polygonPoints.forEach(point => bounds.push(point));
          }
        }
      });
      layer.addTo(map);
      window._egidLiveAssetLayer = layer;
      if (bounds.length) {
        map.fitBounds(bounds,{padding:[28,28],maxZoom:15});
        map.invalidateSize({pan:false});
        setMapStatus(isArabic()
          ? 'تُعرض المواقع المنشورة التي اجتازت مراجعة EGID فقط.'
          : 'Only published locations reviewed by EGID are displayed.', false);
      } else {
        setMapStatus(isArabic()
          ? 'الخريطة الأساسية متاحة، ولا توجد مواقع منشورة بإحداثيات معتمدة حتى الآن.'
          : 'The base map is available; no published assets with verified coordinates are available yet.', false);
      }
    }).catch(function(error){
      setMapStatus(isArabic()
        ? 'تعذر تحميل بيانات المواقع المعتمدة من خادم EGID. الخريطة الأساسية ما زالت متاحة.'
        : 'Could not load verified locations from EGID. The base map remains available.', false);
      window.dispatchEvent(new CustomEvent('egid:map-data-unavailable',{detail:{message:error && error.message || 'Unavailable'}}));
    });
  };

  if (typeof originalInit !== 'function' || originalInit._egidLiveWrapped) return;
  const wrapped = function(){
    const initialize = function(){
      originalInit();
      requestAnimationFrame(function(){
        if (!window._egidMap) {
          setMapStatus(isArabic()
            ? 'تعذر إنشاء الخريطة. تحقق من تحميل مكتبة الخرائط والاتصال.'
            : 'The map could not be initialized. Check the map library and connection.', true);
          return;
        }
        if (!window.EGID_API_BASE || !window.EGIDFrappeClient) {
          setMapStatus(isArabic()
            ? 'هذه معاينة للخريطة الأساسية فقط؛ المواقع الحية ستظهر بعد ربط خادم Frappe واعتماد الإحداثيات.'
            : 'Base-map preview only. Live locations will appear after Frappe is connected and coordinates are approved.', false);
          return;
        }
        loadLiveAssets();
      });
    };
    if (window.L) {
      initialize();
    } else if (typeof window.egidLoadLeaflet === 'function') {
      window.egidLoadLeaflet(function(error){
        if (error || !window.L) {
          setMapStatus(isArabic()
            ? 'تعذر تحميل مكتبة الخريطة. تحقق من الاتصال ثم أعد فتح الصفحة.'
            : 'Could not load the map library. Check the connection and reopen the page.', true);
          return;
        }
        initialize();
      });
    } else {
      setMapStatus(isArabic()
        ? 'مكتبة الخرائط غير مهيأة في هذه الصفحة.'
        : 'The map library is not configured on this page.', true);
    }
  };
  wrapped._egidLiveWrapped = true;
  window.egidInitMap = wrapped;
})();

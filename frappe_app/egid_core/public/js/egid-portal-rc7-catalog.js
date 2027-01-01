/* EGID V16: RC7 content parity surfaces. Frappe remains the sole data source. */
(() => {
  "use strict";
  const mount = () => {
  const root = document.getElementById("egid-portal");
  if (!root || !window.frappe || root.dataset.rc7CatalogMounted === "1") return;
  root.dataset.rc7CatalogMounted = "1";

  const safe = (value) => String(value == null || value === "" ? "غير متاح" : value)
    .replace(/[&<>"']/g, (ch) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
  const language = () => (root.getAttribute("lang") || "ar").startsWith("ar") ? "ar" : "en";
  const t = (ar, en) => language() === "ar" ? ar : en;
  const money = (amount, currency) => {
    if (amount == null || amount === "") return t("السعر عند الطلب / غير متاح", "Price on request / unavailable");
    const n = Number(amount);
    return Number.isFinite(n) ? new Intl.NumberFormat(language() === "ar" ? "ar-EG" : "en-US").format(n) + " " + (currency || "EGP") : safe(amount);
  };
  const safeMapUrl = (value) => {
    try {
      const url = new URL(String(value || ""));
      const allowed = ["maps.google.com", "www.google.com", "maps.apple.com", "www.openstreetmap.org", "maps.app.goo.gl"];
      return url.protocol === "https:" && allowed.includes(url.hostname) ? url.href : "";
    } catch (_) { return ""; }
  };

  const section = document.createElement("section");
  section.className = "egid-portal__rc7-content";
  section.innerHTML = `
    <div class="egid-portal__guide" id="egid-customer-guide">
      <div class="egid-portal__section-head">
        <h2>${t("المساعد الشخصي ودليل EGID", "EGID Personal Guide")}</h2>
        <span class="egid-portal__source-pill">${t("بحث وإرشاد", "Search & guidance")}</span>
      </div>
      <p class="egid-portal__catalog-note">${t("ابحث عن فرصة أو خدمة أو مرحلة أو مسار. سيعرض الدليل المحتوى المنشور أو يوضح إن كان المحتوى مرجعياً قيد المراجعة.", "Search opportunities, services, stages or workflows. The guide distinguishes published content from reference material pending review.")}</p>
      <div class="egid-portal__guide-search">
        <input id="egid-guide-query" type="search" maxlength="160" autocomplete="off" placeholder="${t("مثال: أرض صناعية، ترخيص، خطوط إنتاج، تمويل، تصدير…", "Try: industrial land, licensing, production lines, finance, export…")}" aria-label="${t("ابحث في أقسام ومحتوى EGID", "Search EGID sections and content")}">
        <button id="egid-guide-search" type="button">${t("ابحث", "Search")}</button>
      </div>
      <div class="egid-portal__guide-suggestions" aria-label="${t("اقتراحات بحث", "Suggested searches")}">
        <button type="button" data-guide-query="${t("الفرص الصناعية", "industrial opportunities")}">${t("الفرص الصناعية", "Opportunities")}</button>
        <button type="button" data-guide-query="${t("الخدمات", "services")}">${t("الخدمات", "Services")}</button>
        <button type="button" data-guide-query="${t("مراحل المشروع", "project stages")}">${t("مراحل المشروع", "Project stages")}</button>
        <button type="button" data-guide-query="${t("الخرائط والمعايرة", "maps and calibration")}">${t("الخرائط والمعايرة", "Maps & calibration")}</button>
      </div>
      <div id="egid-guide-results" class="egid-portal__guide-results" role="status" aria-live="polite">${t("ابدأ بالبحث أو اختر أحد الاقتراحات.", "Search or choose a suggested topic to get started.")}</div>
    </div>
    <div class="egid-portal__section-head">
      <h2>${t("الفرص الصناعية المنشورة", "Published Industrial Opportunities")}</h2>
      <span class="egid-portal__source-pill">Frappe V16</span>
    </div>
    <p class="egid-portal__catalog-note">${t("تظهر هنا الأصول التي اجتازت مراجعة EGID وتم نشرها فقط.", "Only assets reviewed and published by EGID appear here.")}</p>
    <div id="egid-v16-opportunities" class="egid-portal__catalog-grid"><p class="egid-portal__catalog-status">${t("جارٍ تحميل الفرص…", "Loading opportunities…")}</p></div>

    <div class="egid-portal__section-head">
      <h2>${t("الخدمات المعتمدة والمتاحة", "Reviewed & Available Services")}</h2>
      <span class="egid-portal__source-pill">Frappe Service Catalog</span>
    </div>
    <p class="egid-portal__catalog-note">${t("لا تظهر إلا الخدمات المنشورة من الإدارة؛ لا يتم اعتبار قائمة RC7 التجريبية دليلاً على إتاحة الخدمة.", "Only services published by EGID management are listed; RC7 demo entries do not imply service availability.")}</p>
    <div id="egid-v16-services" class="egid-portal__catalog-grid"><p class="egid-portal__catalog-status">${t("جارٍ تحميل الخدمات…", "Loading services…")}</p></div>

    <div class="egid-portal__section-head">
      <h2>${t("رحلة المشروع الصناعي", "Industrial Project Journey")}</h2>
      <span class="egid-portal__source-pill">${t("مرجع RC7", "RC7 reference")}</span>
    </div>
    <div class="egid-portal__reference-notice">${t("المراحل التالية محتوى مرجعي قيد مراجعة واعتماد EGID. لا تمثل حالة مشروعك الفعلية أو مددًا أو تكاليف أو موافقات حكومية.", "The following stages are RC7 reference content pending EGID review. They do not represent your live project status, durations, costs or government approvals.")}</div>
    <div id="egid-v16-project-stages" class="egid-portal__stage-list"><p class="egid-portal__catalog-status">${t("جارٍ تحميل محتوى الرحلة…", "Loading journey content…")}</p></div>
    <details class="egid-portal__workflow-details">
      <summary>${t("مسارات التشغيل المرجعية السبعة", "Seven reference operating workflows")}</summary>
      <div id="egid-v16-workflows" class="egid-portal__workflow-list"></div>
    </details>
    <details class="egid-portal__workflow-details">
      <summary>${t("المراحل الاختيارية الخمس", "Five optional project extensions")}</summary>
      <div id="egid-v16-optional-stages" class="egid-portal__stage-list"></div>
    </details>
  `;
  const metrics = root.querySelector(".egid-portal__metrics");
  const projectSection = root.querySelector("#egid-project-list")?.closest("section");
  const requestSection = root.querySelector("#egid-request-list")?.closest("section");
  const mapSection = root.querySelector("#egid-portal-map")?.closest("section");
  if (projectSection) projectSection.id = "egid-portal-projects";
  if (requestSection) requestSection.id = "egid-portal-requests";
  if (mapSection) mapSection.id = "egid-portal-map-section";
  const quickNav = document.createElement("nav");
  quickNav.className = "egid-portal__quick-nav";
  quickNav.setAttribute("aria-label", t("التنقل السريع داخل البوابة", "Quick portal navigation"));
  quickNav.innerHTML = [
    ["egid-customer-guide", t("الدليل", "Guide")],
    ["egid-v16-opportunities", t("الفرص", "Opportunities")],
    ["egid-v16-services", t("الخدمات", "Services")],
    ["egid-v16-project-stages", t("المراحل", "Stages")],
    ["egid-portal-projects", t("مشروعاتي", "Projects")],
    ["egid-portal-requests", t("طلباتي", "Requests")],
    ["egid-portal-map", t("الخريطة", "Map")]
  ].map(([id,label]) => `<a href="#${id}">${label}</a>`).join("");
  if (metrics) { metrics.before(quickNav); metrics.after(section); }
  else { root.querySelector(".egid-portal__wrap")?.prepend(quickNav); root.querySelector(".egid-portal__wrap")?.append(section); }

  const guideCatalog = {assets:[], services:[], categories:[], stages:[], optional:[], workflows:[], map:[], pages:[]};
  let lastAssets = [];
  let lastServices = [];
  let lastReference = null;
  const normalize = (value) => String(value || "").toLocaleLowerCase()
    .normalize("NFD").replace(/[\u0300-\u036f]/g, "")
    .replace(/[أإآ]/g, "ا").replace(/ة/g, "ه").replace(/ى/g, "ي")
    .replace(/[^\p{L}\p{N}]+/gu, " ").trim();
  const searchable = (value) => {
    if (Array.isArray(value)) return value.map(searchable).join(" ");
    if (value && typeof value === "object") return Object.values(value).map(searchable).join(" ");
    return String(value == null ? "" : value);
  };
  function guideItem(type, item, index, published) {
    const ar = language() === "ar";
    const title = type === "asset" ? (item.title_ar || item.asset_title || item.title_en || item.name)
      : type === "service" ? (ar ? item.title_ar : (item.title_en || item.title_ar))
      : (ar ? item.title_ar : (item.title_en || item.title_ar));
    const description = type === "asset" ? (item.description_ar || item.description_en || item.description || "")
      : type === "service" ? (ar ? item.description_ar : (item.description_en || item.description_ar))
      : (ar ? item.description_ar : (item.description_en || item.description_ar));
    const id = type === "category" ? "egid-v16-services" : type === "map" ? "egid-portal-map" : type === "page" ? (item.target_id || "") : type + "-" + index;
    return {type, id, title:title || t("محتوى EGID", "EGID content"), description:description || "",
      status:item.availability_status || (published ? t("منشور ومتاح", "Published and available") : t("مرجع قيد المراجعة", "Reference pending review")),
      search:normalize(searchable([title, description, item.category_ar, item.category_en, item.city, item.industrial_zone, item.asset_type, item.scope, item.scope_reference, item.participants, item.participants_reference, item.authority, item.completion_gate, item.keywords, item.documents, item.required_documents, item.required_documents_json, item.tasks, item.steps, item.deliverables_ar, item.limitations_ar]))};
  }
  function searchGuide(query) {
    const box = section.querySelector("#egid-guide-results");
    const q = normalize(query);
    if (!q) {
      box.textContent = t("اكتب كلمة أو عبارة للبحث في الفرص والخدمات ومراحل المشروع ومسارات التشغيل.", "Enter a term to search opportunities, services, project stages and operating workflows.");
      return;
    }
    const terms = new Set(q.split(/\s+/).filter(Boolean));
    const synonymGroups = [
      [["مصنع","انشاء مصنع","بداية مشروع","start factory","start a factory"], ["مشروع","الجدوى","التراخيص","الهندسة","الفرص","feasibility","licensing"]],
      [["ارض","قطعة","land","industrial land"], ["فرصة","أصل","عقار","الوساطة","opportunity","asset","brokerage"]],
      [["ترخيص","تراخيص","license","licensing","موافقة"], ["امتثال","مستندات","تأسيس","جهات","compliance","incorporation"]],
      [["تمويل","finance","funding","قرض"], ["محاسبة","ضرائب","جدوى","مالية","accounting","tax","feasibility"]],
      [["معدات","ماكينات","خط انتاج","machinery","equipment","production line"], ["مشتريات","توريد","مورد","تصنيع","procurement","supplier","manufacturing"]],
      [["عمالة","موظفين","توظيف","hr","workforce"], ["موارد بشرية","تدريب","استقطاب","human resources","recruitment"]],
      [["تصدير","export"], ["تسويق","مبيعات","توزيع","marketing","sales","distribution"]],
      [["خبير","خبراء","expert"], ["استشارات","تأهيل","مراجعة","consulting","vetting"]],
      [["مورد","موردين","supplier"], ["طلب عرض سعر","مشتريات","معدات","توريد","rfq","procurement"]],
      [["صفقة","تفاوض","بيع","ايجار","deal"], ["وساطة","تفويض","معاينة","عقار","brokerage","mandate"]],
      [["خريطة","احداثيات","ابعاد","معايرة","map","coordinates","cad"], ["قطعة","حدود","مساحة","geometry","parcel","calibration"]]
    ];
    for (const [triggers, additions] of synonymGroups) {
      if (triggers.some(trigger => terms.has(normalize(trigger)) || q.includes(normalize(trigger)))) {
        additions.forEach(term => terms.add(normalize(term)));
      }
    }
    const expandedTerms = Array.from(terms);
    const all = [
      ...guideCatalog.assets.map((x,i)=>guideItem("asset",x,i,true)),
      ...guideCatalog.services.map((x,i)=>guideItem("service",x,i,true)),
      ...guideCatalog.categories.map((x,i)=>guideItem("category",x,i,false)),
      ...guideCatalog.map.map((x,i)=>guideItem("map",x,i,false)),
      ...guideCatalog.pages.map((x,i)=>guideItem("page",x,i,false)),
      ...guideCatalog.stages.map((x,i)=>guideItem("stage",x,i,!!x._published)),
      ...guideCatalog.optional.map((x,i)=>guideItem("optional",x,i,false)),
      ...guideCatalog.workflows.map((x,i)=>guideItem("workflow",x,i,!!x._published))
    ];
    const matches = all.map(item => ({item,score:expandedTerms.reduce((n,term)=>n+(item.search.includes(term)?1:0),0)}))
      .filter(x=>x.score>0).sort((a,b)=>b.score-a.score).slice(0,8);
    if (!matches.length) {
      box.innerHTML = `<p>${t("لم نعثر على نتيجة منشورة تطابق بحثك. يمكنك مراجعة الأقسام الظاهرة أدناه أو التواصل مع EGID عبر القنوات الرسمية.", "No published result matched your search. Review the sections below or contact EGID through its official channels.")}</p>`;
      return;
    }
    box.innerHTML = matches.map(({item}) => `<article class="egid-portal__guide-result">
      <div><b>${safe(item.title)}</b><small>${safe(item.status)}</small><p>${safe(item.description)}</p></div>
      ${item.id ? `<button type="button" data-guide-target="${safe(item.id)}">${t("اذهب إلى المحتوى", "View content")}</button>` : `<small>${t("لا توجد صفحة مستقلة مفعلة لهذا القسم حالياً.", "No standalone customer page is enabled for this section yet.")}</small>`}
    </article>`).join("");
    box.querySelectorAll("[data-guide-target]").forEach(button => button.addEventListener("click", () => {
      const target = document.getElementById(button.dataset.guideTarget);
      if (target) { target.scrollIntoView({behavior:"smooth",block:"center"}); target.setAttribute("tabindex","-1"); target.focus({preventScroll:true}); }
    }));
  }
  const guideInput = section.querySelector("#egid-guide-query");
  section.querySelector("#egid-guide-search").addEventListener("click",()=>searchGuide(guideInput.value));
  guideInput.addEventListener("keydown",event=>{if(event.key==="Enter"){event.preventDefault();searchGuide(guideInput.value);}});
  section.querySelectorAll("[data-guide-query]").forEach(button=>button.addEventListener("click",()=>{
    guideInput.value=button.dataset.guideQuery;searchGuide(guideInput.value);
  }));

  function renderAssets(items) {
    lastAssets = Array.isArray(items) ? items : [];
    items = lastAssets;
    const box = section.querySelector("#egid-v16-opportunities");
    if (!items.length) {
      box.innerHTML = `<p class="egid-portal__catalog-status">${t("لا توجد فرص منشورة مطابقة حالياً.", "No matching published opportunities are available right now.")}</p>`;
      return;
    }
    guideCatalog.assets = items;
    box.innerHTML = items.map((a, index) => {
      const title = language() === "ar"
        ? (a.title_ar || a.asset_title || a.title_en || a.name)
        : (a.title_en || a.asset_title || a.title_ar || a.name);
      const price = money(a.asking_price, a.currency);
      const links = [];
      const googleUrl = safeMapUrl(a.google_maps_url);
      const appleUrl = safeMapUrl(a.apple_maps_url);
      if (googleUrl) links.push(`<a href="${safe(googleUrl)}" target="_blank" rel="noopener noreferrer">${t("Google Maps", "Google Maps")}</a>`);
      if (appleUrl) links.push(`<a href="${safe(appleUrl)}" target="_blank" rel="noopener noreferrer">${t("Apple Maps", "Apple Maps")}</a>`);
      if (a.coordinate_status === "Verified" && Number.isFinite(Number(a.latitude)) && Number.isFinite(Number(a.longitude))) {
        const osm = `https://www.openstreetmap.org/?mlat=${encodeURIComponent(Number(a.latitude))}&mlon=${encodeURIComponent(Number(a.longitude))}#map=17/${encodeURIComponent(Number(a.latitude))}/${encodeURIComponent(Number(a.longitude))}`;
        links.push(`<a href="${osm}" target="_blank" rel="noopener noreferrer">OpenStreetMap</a>`);
      }
      const mapLink = links.join("");
      const polygonReady = a.cad_calibration_status === "Approved" && a.cad_boundary_review_status === "Verified" && !!a.cad_map_vertices_json;
      const boundary = polygonReady
        ? t("حدود القطعة المعايرة معتمدة", "Calibrated parcel boundary approved")
        : t("الحدود المساحية غير متاحة للعرض العام", "Surveyed parcel boundary is not publicly available");
      const approvedGeometry = polygonReady ? (() => {
        let points = [], cadPoints = [];
        try { points = JSON.parse(a.cad_map_vertices_json || "[]"); } catch (_) { points = []; }
        try { cadPoints = JSON.parse(a.cad_transformed_vertices_json || "[]"); } catch (_) { cadPoints = []; }
        let sketch = "";
        if (cadPoints.length >= 3 && cadPoints.every(p => Number.isFinite(Number(p.x)) && Number.isFinite(Number(p.y)))) {
          const xs = cadPoints.map(p => Number(p.x)), ys = cadPoints.map(p => Number(p.y));
          const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys);
          const scale = Math.min(250 / Math.max(maxX - minX, 0.001), 145 / Math.max(maxY - minY, 0.001));
          const mapped = cadPoints.map(p => ({x:35 + (Number(p.x) - minX) * scale, y:15 + (maxY - Number(p.y)) * scale}));
          const path = mapped.map((p,i) => (i ? "L" : "M") + p.x.toFixed(2) + "," + p.y.toFixed(2)).join(" ") + " Z";
          const vertexLabels = mapped.map((p,i) => `<circle cx="${p.x}" cy="${p.y}" r="3.5" fill="currentColor"/><text x="${p.x + 5}" y="${p.y - 5}" font-size="10" fill="currentColor">P${i + 1}</text>`).join("");
          const sideLabels = mapped.map((p,i) => {
            const next = mapped[(i + 1) % mapped.length];
            const length = Math.hypot(cadPoints[(i + 1) % cadPoints.length].x - cadPoints[i].x, cadPoints[(i + 1) % cadPoints.length].y - cadPoints[i].y);
            return `<text x="${((p.x + next.x) / 2).toFixed(1)}" y="${((p.y + next.y) / 2 - 4).toFixed(1)}" font-size="9" text-anchor="middle" fill="currentColor">${length.toFixed(2)} m</text>`;
          }).join("");
          sketch = `<svg class="egid-portal__parcel-svg" viewBox="0 0 320 180" role="img" aria-label="${t("رسم CAD للحدود المعتمدة مع أبعاد الأضلاع", "Approved CAD boundary and side dimensions")}"><path d="${path}" fill="rgba(189,150,80,.12)" stroke="currentColor" stroke-width="2.5"/>${sideLabels}${vertexLabels}</svg>`;
        }
        return `<div class="egid-portal__geometry-evidence"><b>${t("رسم وأدلة الحدود المعتمدة", "Approved parcel drawing and boundary evidence")}</b>
          ${sketch}
          <p>${t("المساحة المعايرة", "Calibrated area")}: ${safe(a.cad_measured_area_sqm)} m² · ${t("المحيط", "Perimeter")}: ${safe(a.cad_perimeter_m)} m</p>
          <p>${t("نظام الإحداثيات المستهدف", "Target CRS")}: ${safe(a.cad_target_crs)} · ${t("وحدات ملف CAD الأصلية", "Original CAD units")}: ${safe(a.cad_source_units)} · ${t("نقاط الضبط", "Control points")}: ${safe(a.cad_control_points_count)} · RMS: ${safe(a.cad_rms_error_m)} m</p>
          ${points.length ? `<div class="egid-portal__vertices">${points.map((p, i) => `<span>P${i + 1}: ${safe(Number(p.latitude).toFixed(7))}, ${safe(Number(p.longitude).toFixed(7))}</span>`).join("")}</div>` : ""}
        </div>`;
      })() : "";
      return `<article id="asset-${index}" class="egid-portal__catalog-card">
        <div class="egid-portal__catalog-card-top"><span class="egid-portal__catalog-type">${safe(a.asset_type)}</span><span class="egid-portal__catalog-status-pill">${t("منشور بعد المراجعة", "Published after review")}</span></div>
        <h3>${safe(title)}</h3>
        <p>${safe([a.governorate, a.city, a.industrial_zone].filter(Boolean).join(" · "))}</p>
        <div class="egid-portal__catalog-facts">
          <span><b>${t("المساحة", "Area")}</b>${a.area_sqm == null ? t("غير متاح", "Unavailable") : safe(a.area_sqm) + " m²"}</span>
          <span><b>${t("السعر", "Price")}</b>${safe(price)}</span>
          <span><b>${t("نوع العملية", "Transaction")}</b>${safe(a.transaction_type)}</span>
        </div>
        <p class="egid-portal__catalog-boundary">${safe(boundary)}</p>
        <div class="egid-portal__catalog-links">${mapLink}</div>
        ${approvedGeometry}
        <details><summary>${t("تفاصيل الأصل", "Asset details")}</summary><p>${safe(language() === "ar" ? (a.description_ar || a.description || a.description_en) : (a.description_en || a.description || a.description_ar))}</p>
          <dl><dt>${t("حالة الترخيص", "License status")}</dt><dd>${safe(a.license_status)}</dd>
          <dt>${t("مساحة الأرض", "Land area")}</dt><dd>${a.land_area_sqm == null ? t("غير متاح", "Unavailable") : safe(a.land_area_sqm) + " m²"}</dd>
          <dt>${t("المساحة المبنية", "Built area")}</dt><dd>${a.built_area_sqm == null ? t("غير متاح", "Unavailable") : safe(a.built_area_sqm) + " m²"}</dd></dl>
        </details>
      </article>`;
    }).join("");
  }

  function renderServices(items) {
    lastServices = Array.isArray(items) ? items : [];
    items = lastServices;
    const box = section.querySelector("#egid-v16-services");
    if (!items.length) {
      box.innerHTML = `<p class="egid-portal__catalog-status">${t("لا توجد خدمات منشورة حالياً. هذا لا يعني أن الخدمات المرجعية غير موجودة؛ يلزم اعتمادها ونشرها من الإدارة.", "No services are currently published. Reference categories are not live until reviewed and published by EGID management.")}</p>`;
      return;
    }
    guideCatalog.services = items;
    box.innerHTML = items.map((s, index) => `<article id="service-${index}" class="egid-portal__catalog-card">
      <div class="egid-portal__catalog-card-top"><span class="egid-portal__catalog-type">${safe(language() === "ar" ? (s.category_ar || s.category_en) : (s.category_en || s.category_ar))}</span><span class="egid-portal__catalog-status-pill">${safe(s.availability_status)}</span></div>
      <h3>${safe(language() === "ar" ? s.title_ar : (s.title_en || s.title_ar))}</h3>
      <p>${safe(language() === "ar" ? s.description_ar : (s.description_en || s.description_ar))}</p>
      ${s.deliverables_ar ? `<details><summary>${t("المخرجات", "Deliverables")}</summary><p>${safe(s.deliverables_ar)}</p></details>` : ""}
    </article>`).join("");
  }

  function renderReference(data) {
    lastReference = data || {};
    data = lastReference;
    const publishedStages = data.published_project_stages || [];
    guideCatalog.categories = data.service_categories || [];
    guideCatalog.pages = data.guide_sections || [];
    guideCatalog.map = [{title_ar:"الخرائط والمعايرة والأبعاد",title_en:"Maps, CAD calibration and parcel dimensions",description_ar:"تُعرض مواقع الإحداثيات المنشورة وفق حالة التحقق. لا تظهر حدود القطعة وأبعادها للجمهور إلا بعد اعتماد معايرة CAD والتحقق من الحدود المساحية. نقطة Google أو Apple ليست حدوداً مساحية.",description_en:"Published coordinate pins follow their verification state. Parcel boundaries and dimensions are public only after approved CAD calibration and verified boundary review. Google or Apple map pins are not cadastral boundaries."}];
    guideCatalog.stages = (publishedStages.length ? publishedStages : (data.project_stages || [])).map((x)=>({...x,_published:publishedStages.length>0}));
    guideCatalog.optional = data.optional_project_stages || [];
    const usePublishedStages = publishedStages.length > 0;
    const visibleStages = usePublishedStages ? publishedStages : (data.project_stages || []);
    const notice = section.querySelector(".egid-portal__reference-notice");
    if (notice) notice.textContent = usePublishedStages
      ? t("تظهر المراحل التي راجعتها EGID واعتمدت نشرها. حالة مشروعك الفعلية تظهر من ملف المشروع.", "These stages were reviewed and published by EGID. Your live project state remains in your project record.")
      : t("المراحل التالية محتوى مرجعي قيد مراجعة واعتماد EGID. لا تمثل حالة مشروعك الفعلية أو مددًا أو تكاليف أو موافقات حكومية.", "The following stages are RC7 reference content pending EGID review. They do not represent your live project status, durations, costs or government approvals.");
    const stages = section.querySelector("#egid-v16-project-stages");
    stages.innerHTML = visibleStages.map((s, index) => `<article id="stage-${index}" class="egid-portal__stage-card">
      <span class="egid-portal__stage-number">${safe(s.number || s.sequence)}</span>
      <div><h3>${safe(language() === "ar" ? s.title_ar : s.title_en)}</h3>
      <p>${safe(language() === "ar" ? s.description_ar : s.description_en)}</p>
      <small>${usePublishedStages ? t("محتوى منشور بعد المراجعة", "Published after review") : t("محتوى مرجعي — قيد المراجعة", "Reference content — pending review")}</small></div>
    </article>`).join("");
    section.querySelector("#egid-v16-optional-stages").innerHTML = (data.optional_project_stages || []).map((s, index) => `<article id="optional-${index}" class="egid-portal__stage-card"><div><h3>${safe(language() === "ar" ? s.title_ar : s.title_en)}</h3><p>${safe(s.description_ar)}</p><small>${t("امتداد اختياري — قيد الاعتماد", "Optional extension — pending review")}</small></div></article>`).join("");
    const publishedWorkflows = data.published_operating_workflows || [];
    guideCatalog.workflows = (publishedWorkflows.length ? publishedWorkflows : (data.operating_workflows || [])).map((x)=>({...x,_published:publishedWorkflows.length>0}));
    const visibleWorkflows = publishedWorkflows.length ? publishedWorkflows : (data.operating_workflows || []);
    section.querySelector("#egid-v16-workflows").innerHTML = visibleWorkflows.map((w, index) => `<article id="workflow-${index}" class="egid-portal__workflow-card"><h3>${safe(language() === "ar" ? w.title_ar : w.title_en)}</h3><p>${safe(w.scope || w.scope_reference)}</p><ol>${(w.steps || []).map(step => `<li>${safe(typeof step === "string" ? step : (language() === "ar" ? (step.title_ar || step.label_ar || step.title_en || step.label_en) : (step.title_en || step.label_en || step.title_ar || step.label_ar)))}</li>`).join("")}</ol><small>${publishedWorkflows.length ? t("مسار منشور بعد المراجعة", "Published after review") : t("مسار مرجعي — لا يغير سير العمل الفعلي", "Reference workflow — does not change live workflow")}</small></article>`).join("");
  }

  function call(method, args, done, fail) {
    frappe.call({method, type:"GET", args:args || {}, callback:(r) => {
      const message = r && r.message;
      if (!message) { fail(); return; }
      done(message);
    }, error:fail});
  }
  const loadAssets = (start, before) => call("egid_core.api.v1.assets.list_published", {start, page_length:50}, (r) => {
    const items = before.concat(r.items || []);
    if ((r.items || []).length === 50 && start < 1950) loadAssets(start + 50, items); else renderAssets(items);
  }, () => {
    section.querySelector("#egid-v16-opportunities").textContent = t("تعذر تحميل الفرص المنشورة من الخادم.", "Published opportunities could not be loaded from the server.");
  });
  loadAssets(0, []);
  call("egid_core.api.v1.rc7_catalog.get_published_service_catalog", {start:0, page_length:100}, (r) => renderServices(r.items || []), () => {
    section.querySelector("#egid-v16-services").textContent = t("تعذر تحميل كتالوج الخدمات.", "The service catalog could not be loaded.");
  });
  call("egid_core.api.v1.rc7_catalog.get_reference_catalog", {}, renderReference, () => {
    section.querySelector("#egid-v16-project-stages").textContent = t("تعذر تحميل المحتوى المرجعي.", "Reference content could not be loaded.");
  });

  const languageButton = document.getElementById("egid-portal-language");
  if (languageButton) languageButton.addEventListener("click", () => {
    window.setTimeout(() => {
      if (root.dataset.rc7CatalogMounted === "1") {
        const current = section;
        current.querySelectorAll("[data-rc7-ar][data-rc7-en]").forEach((node) => {
          node.textContent = language() === "ar" ? node.dataset.rc7Ar : node.dataset.rc7En;
        });
        const ar = language() === "ar";
        const guide = current.querySelector("#egid-customer-guide");
        if (guide) {
          guide.querySelector("h2").textContent = ar ? "المساعد الشخصي ودليل EGID" : "EGID Personal Guide";
          guide.querySelector(".egid-portal__source-pill").textContent = ar ? "بحث وإرشاد" : "Search & guidance";
          guide.querySelector(".egid-portal__catalog-note").textContent = ar
            ? "ابحث عن فرصة أو خدمة أو مرحلة أو مسار. سيعرض الدليل المحتوى المنشور أو يوضح إن كان المحتوى مرجعياً قيد المراجعة."
            : "Search opportunities, services, stages or workflows. The guide distinguishes published content from reference material pending review.";
          const input = guide.querySelector("#egid-guide-query");
          input.placeholder = ar ? "مثال: أرض صناعية، ترخيص، خطوط إنتاج، تمويل، تصدير…" : "Try: industrial land, licensing, production lines, finance, export…";
          input.setAttribute("aria-label", ar ? "ابحث في أقسام ومحتوى EGID" : "Search EGID sections and content");
          guide.querySelector("#egid-guide-search").textContent = ar ? "ابحث" : "Search";
          const labels = ar ? ["الفرص الصناعية","الخدمات","مراحل المشروع","الخرائط والمعايرة"] : ["Opportunities","Services","Project stages","Maps & calibration"];
          const queries = ar ? ["الفرص الصناعية","الخدمات","مراحل المشروع","الخرائط والمعايرة"] : ["industrial opportunities","services","project stages","maps and calibration"];
          guide.querySelectorAll("[data-guide-query]").forEach((button,index)=>{button.textContent=labels[index];button.dataset.guideQuery=queries[index];});
          searchGuide(input.value);
        }
        quickNav.querySelectorAll("a").forEach((link,index)=>{
          const labels = ar ? ["الدليل","الفرص","الخدمات","المراحل","مشروعاتي","طلباتي","الخريطة"] : ["Guide","Opportunities","Services","Stages","Projects","Requests","Map"];
          link.textContent = labels[index];
        });
        const query = guide ? guide.querySelector("#egid-guide-query").value : "";
        if (lastAssets.length) renderAssets(lastAssets);
        if (lastServices.length) renderServices(lastServices);
        if (lastReference) renderReference(lastReference);
        if (guide) searchGuide(query);
      }
    }, 0);
  });
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount, {once:true});
  else mount();
})();

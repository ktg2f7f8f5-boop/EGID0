/* EGID V16: RC7 content parity surfaces. Frappe remains the sole data source. */
(() => {
  "use strict";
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

  const section = document.createElement("section");
  section.className = "egid-portal__rc7-content";
  section.innerHTML = `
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
  if (metrics) metrics.after(section);
  else root.querySelector(".egid-portal__wrap")?.append(section);

  function renderAssets(items) {
    const box = section.querySelector("#egid-v16-opportunities");
    if (!items.length) {
      box.innerHTML = `<p class="egid-portal__catalog-status">${t("لا توجد فرص منشورة مطابقة حالياً.", "No matching published opportunities are available right now.")}</p>`;
      return;
    }
    box.innerHTML = items.map((a) => {
      const title = a.title_ar || a.asset_title || a.title_en || a.name;
      const price = money(a.asking_price, a.currency);
      const links = [];
      if (a.google_maps_url) links.push(`<a href="${safe(a.google_maps_url)}" target="_blank" rel="noopener noreferrer">${t("Google Maps", "Google Maps")}</a>`);
      if (a.apple_maps_url) links.push(`<a href="${safe(a.apple_maps_url)}" target="_blank" rel="noopener noreferrer">${t("Apple Maps", "Apple Maps")}</a>`);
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
        let points = [];
        try { points = JSON.parse(a.cad_map_vertices_json || "[]"); } catch (_) { points = []; }
        return `<div class="egid-portal__geometry-evidence"><b>${t("دليل الحدود المعتمدة", "Approved boundary evidence")}</b>
          <p>${t("المساحة المعايرة", "Calibrated area")}: ${safe(a.cad_measured_area_sqm)} m² · ${t("المحيط", "Perimeter")}: ${safe(a.cad_perimeter_m)} m</p>
          <p>${t("نظام الإحداثيات", "Target CRS")}: ${safe(a.cad_target_crs)} · ${t("وحدات الرسم", "Drawing units")}: ${safe(a.cad_source_units)}</p>
          ${points.length ? `<div class="egid-portal__vertices">${points.map((p, i) => `<span>P${i + 1}: ${safe(Number(p.latitude).toFixed(7))}, ${safe(Number(p.longitude).toFixed(7))}</span>`).join("")}</div>` : ""}
        </div>`;
      })() : "";
      return `<article class="egid-portal__catalog-card">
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
        <details><summary>${t("تفاصيل الأصل", "Asset details")}</summary><p>${safe(a.description_ar || a.description_en || a.description)}</p>
          <dl><dt>${t("حالة الترخيص", "License status")}</dt><dd>${safe(a.license_status)}</dd>
          <dt>${t("مساحة الأرض", "Land area")}</dt><dd>${a.land_area_sqm == null ? t("غير متاح", "Unavailable") : safe(a.land_area_sqm) + " m²"}</dd>
          <dt>${t("المساحة المبنية", "Built area")}</dt><dd>${a.built_area_sqm == null ? t("غير متاح", "Unavailable") : safe(a.built_area_sqm) + " m²"}</dd></dl>
        </details>
      </article>`;
    }).join("");
  }

  function renderServices(items) {
    const box = section.querySelector("#egid-v16-services");
    if (!items.length) {
      box.innerHTML = `<p class="egid-portal__catalog-status">${t("لا توجد خدمات منشورة حالياً. هذا لا يعني أن الخدمات المرجعية غير موجودة؛ يلزم اعتمادها ونشرها من الإدارة.", "No services are currently published. Reference categories are not live until reviewed and published by EGID management.")}</p>`;
      return;
    }
    box.innerHTML = items.map((s) => `<article class="egid-portal__catalog-card">
      <div class="egid-portal__catalog-card-top"><span class="egid-portal__catalog-type">${safe(s.category_ar || s.category_en)}</span><span class="egid-portal__catalog-status-pill">${safe(s.availability_status)}</span></div>
      <h3>${safe(language() === "ar" ? s.title_ar : (s.title_en || s.title_ar))}</h3>
      <p>${safe(language() === "ar" ? s.description_ar : (s.description_en || s.description_ar))}</p>
      ${s.deliverables_ar ? `<details><summary>${t("المخرجات", "Deliverables")}</summary><p>${safe(s.deliverables_ar)}</p></details>` : ""}
    </article>`).join("");
  }

  function renderReference(data) {
    const publishedStages = data.published_project_stages || [];
    const usePublishedStages = publishedStages.length > 0;
    const visibleStages = usePublishedStages ? publishedStages : (data.project_stages || []);
    const notice = section.querySelector(".egid-portal__reference-notice");
    if (notice) notice.textContent = usePublishedStages
      ? t("تظهر المراحل التي راجعتها EGID واعتمدت نشرها. حالة مشروعك الفعلية تظهر من ملف المشروع.", "These stages were reviewed and published by EGID. Your live project state remains in your project record.")
      : t("المراحل التالية محتوى مرجعي قيد مراجعة واعتماد EGID. لا تمثل حالة مشروعك الفعلية أو مددًا أو تكاليف أو موافقات حكومية.", "The following stages are RC7 reference content pending EGID review. They do not represent your live project status, durations, costs or government approvals.");
    const stages = section.querySelector("#egid-v16-project-stages");
    stages.innerHTML = visibleStages.map((s) => `<article class="egid-portal__stage-card">
      <span class="egid-portal__stage-number">${safe(s.number || s.sequence)}</span>
      <div><h3>${safe(language() === "ar" ? s.title_ar : s.title_en)}</h3>
      <p>${safe(language() === "ar" ? s.description_ar : s.description_en)}</p>
      <small>${usePublishedStages ? t("محتوى منشور بعد المراجعة", "Published after review") : t("محتوى مرجعي — قيد المراجعة", "Reference content — pending review")}</small></div>
    </article>`).join("");
    section.querySelector("#egid-v16-optional-stages").innerHTML = (data.optional_project_stages || []).map((s) => `<article class="egid-portal__stage-card"><div><h3>${safe(language() === "ar" ? s.title_ar : s.title_en)}</h3><p>${safe(s.description_ar)}</p><small>${t("امتداد اختياري — قيد الاعتماد", "Optional extension — pending review")}</small></div></article>`).join("");
    const publishedWorkflows = data.published_operating_workflows || [];
    const visibleWorkflows = publishedWorkflows.length ? publishedWorkflows : (data.operating_workflows || []);
    section.querySelector("#egid-v16-workflows").innerHTML = visibleWorkflows.map((w) => `<article class="egid-portal__workflow-card"><h3>${safe(language() === "ar" ? w.title_ar : w.title_en)}</h3><p>${safe(w.scope || w.scope_reference)}</p><ol>${(w.steps || []).map(step => `<li>${safe(step)}</li>`).join("")}</ol><small>${publishedWorkflows.length ? t("مسار منشور بعد المراجعة", "Published after review") : t("مسار مرجعي — لا يغير سير العمل الفعلي", "Reference workflow — does not change live workflow")}</small></article>`).join("");
  }

  function call(method, args, done, fail) {
    frappe.call({method, type:"GET", args:args || {}, callback:(r) => {
      const message = r && r.message;
      if (!message) { fail(); return; }
      done(message);
    }, error:fail});
  }
  call("egid_core.api.v1.assets.list_published", {start:0, page_length:50}, (r) => renderAssets(r.items || []), () => {
    section.querySelector("#egid-v16-opportunities").textContent = t("تعذر تحميل الفرص المنشورة من الخادم.", "Published opportunities could not be loaded from the server.");
  });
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
        // Rebuild localized labels after the native portal toggles its language.
        const current = section;
        current.querySelectorAll("[data-rc7-ar][data-rc7-en]").forEach((node) => {
          node.textContent = language() === "ar" ? node.dataset.rc7Ar : node.dataset.rc7En;
        });
      }
    }, 0);
  });
})();
/* EGID live Frappe workflow bridge.
 * Static preview remains local/demo-only when EGID_API_BASE is empty.
 * When configured, Frappe session + server capabilities are authoritative.
 */
(function (window, document) {
  "use strict";

  const configured = () => Boolean(String(window.EGID_API_BASE || "").trim());
  const client = () => {
    if (!configured() || !window.EGIDFrappeClient) throw new Error("Frappe backend is not configured.");
    return window.EGIDFrappeClient.create({ basePath: String(window.EGID_API_BASE).trim(), timeoutMs: 15000 });
  };
  const isArabic = () => (document.documentElement.lang || "ar").toLowerCase().startsWith("ar");
  const tr = (ar, en) => isArabic() ? ar : en;
  const AVAILABILITY_EN = {
    "متاحة": "Available", "متاحة بشروط": "Available with conditions", "إحالة إلى مقدم خارجي معتمد": "Referral to an approved external provider",
    "قيد الإعداد": "In preparation", "متوقفة مؤقتًا": "Temporarily paused", "غير متاحة حاليًا": "Currently unavailable"
  };
  const availability = (status) => (isArabic() ? status : AVAILABILITY_EN[status] || status) || "";
  const esc = (value) => String(value == null ? "" : value).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[c]));
  const notify = (message) => {
    if (typeof window.toastM === "function") window.toastM(message);
    else window.alert(message);
  };
  const login = () => {
    const base = String(window.EGID_API_BASE || "").replace(/\/+$/, "");
    const returnTo = window.location.pathname + window.location.search + window.location.hash;
    (window.EGID_PREVIEW_STOP || ((path) => window.location.assign(path)))(base + "/login?redirect-to=" + encodeURIComponent(returnTo));
  };

  let contextPromise = null;
  let lastContext = null;
  async function getContext(force) {
    if (!configured()) return null;
    if (!contextPromise || force) {
      contextPromise = client().getContext().then((ctx) => {
        lastContext = ctx || null;
        updateAdminEntry(lastContext);
        applyLiveNavigation(lastContext);
        return lastContext;
      }).catch((error) => {
        contextPromise = null;
        throw error;
      });
    }
    return contextPromise;
  }

  function updateAdminEntry(ctx) {
    let button = document.getElementById("egidFrappeAdminEntry");
    const allowed = Boolean(ctx && ctx.authenticated && ctx.capabilities && ctx.capabilities.view_panel);
    if (!button && document.querySelector(".topbar .tools")) {
      button = document.createElement("button");
      button.id = "egidFrappeAdminEntry";
      button.type = "button";
      button.className = "ib";
      button.title = tr("إدارة التشغيل","Operations");
      button.setAttribute("aria-label", tr("إدارة التشغيل","Operations"));
      button.textContent = "⚙";
      document.querySelector(".topbar .tools").appendChild(button);
      button.addEventListener("click", () => {
        if (typeof window.go === "function") window.go("admin");
      });
    }
    if (button) button.hidden = !allowed;
  }

  const LICENCES = { under_review: ["قيد المراجعة", "Under review"], valid: ["سارية", "Valid"], renewed: ["مجددة", "Renewed"],
    renewal_required: ["تحتاج تجديد", "Renewal required"], expired: ["منتهية", "Expired"], unavailable: ["غير متاحة", "Unavailable"] };
  const STRUCTURES = { Steel: ["هيكل معدني (جمالون)", "Steel"], "Reinforced Concrete": ["خرساني", "Reinforced concrete"], Mixed: ["مختلط", "Mixed"], Other: ["أخرى", "Other"] };
  function mapAsset(row) {
    const typeAr = {
      "Industrial Land": "أرض صناعية", Factory: "مصنع", Warehouse: "مخزن",
      Workshop: "ورشة", "Full Project": "مشروع كامل", Opportunity: "فرصة متاحة"
    };
    const typeEn = {
      "Industrial Land": "Industrial Land", Factory: "Factory", Warehouse: "Warehouse",
      Workshop: "Workshop", "Full Project": "Full Project", Opportunity: "Opportunity"
    };
    const transactionAr = { Sale: "بيع", Lease: "إيجار", Investment: "شراكة / استثمار", Usufruct: "حق انتفاع" };
    // The server stores an empty number as 0; that means "not provided".
    const areaValue = Number(row.land_area_sqm) || Number(row.area_sqm) || null;
    const area = areaValue == null ? "" : Number(areaValue).toLocaleString();
    const name = (isArabic() ? row.title_ar : row.title_en) || row.asset_title || row.name;
    let cadVertices = null;
    try {
      const parsed = row.cad_transformed_vertices_json;
      cadVertices = Array.isArray(parsed) ? parsed : (typeof parsed === "string" && parsed ? JSON.parse(parsed) : null);
      if (!Array.isArray(cadVertices) || cadVertices.length < 3 ||
          cadVertices.some(point => !Number.isFinite(Number(point.x)) || !Number.isFinite(Number(point.y)))) {
        cadVertices = null;
      }
    } catch (_) { cadVertices = null; }
    let cadMapVertices = null;
    try {
      const parsedMap = row.cad_map_vertices_json;
      cadMapVertices = Array.isArray(parsedMap) ? parsedMap : (typeof parsedMap === "string" && parsedMap ? JSON.parse(parsedMap) : null);
      if (!Array.isArray(cadMapVertices) || cadMapVertices.length < 3 ||
          cadMapVertices.some(point => !Number.isFinite(Number(point.latitude)) || !Number.isFinite(Number(point.longitude)))) {
        cadMapVertices = null;
      }
    } catch (_) { cadMapVertices = null; }
    const listed = (kind, value) => ((window.EGID_SITE_CONTENT || {}).classification || [])
      .find((item) => item.kind === kind && (item.name === value || item.title_ar === value)) || {};
    const governorate = listed("Governorate", row.governorate), city = listed("Industrial City", row.city);
    const activity = listed("Industrial Activity", row.industrial_activity);
    return {
      id: row.name, name, nameEn: row.title_en || row.asset_title || row.name,
      gov: row.governorate || "", govEn: governorate.title_en || row.governorate || "",
      city: row.city || "", cityEn: city.title_en || row.city || "",
      zone: row.industrial_zone || "",
      sector: activity.title_ar || "—", sectorEn: activity.title_en || "—",
      priceNum: row.asking_price ? Number(row.asking_price) : null, currency: row.currency || "EGP",
      type: typeAr[row.asset_type] || row.asset_type || "",
      typeEn: typeEn[row.asset_type] || row.asset_type || "",
      op: transactionAr[row.transaction_type] || row.transaction_type || "",
      opEn: row.transaction_type || "",
      // Read each time, so these follow the language that is on.
      get area() { return area ? `${area} ${tr("م²", "m²")}` : tr("غير محدد","Not provided"); },
      areaNum: areaValue == null ? null : Number(areaValue),
      get price() { return !Number(row.asking_price) ? tr("السعر غير مدرج","Price not listed") : Number(row.asking_price).toLocaleString() + " " + (row.currency || "EGP"); },
      get power() { return Number(row.electrical_capacity_kva) ? Number(row.electrical_capacity_kva).toLocaleString() + " kVA" : tr("غير متاح","Not provided"); },
      struct: (STRUCTURES[row.building_structure_type] || ["غير محدد", "Not specified"])[0],
      structEn: (STRUCTURES[row.building_structure_type] || ["غير محدد", "Not specified"])[1],
      specs: row,
      license: (LICENCES[row.license_status] || ["غير مسجلة", ""])[0], licenseEn: (LICENCES[row.license_status] || ["", "Not recorded"])[1],
      desc: row.description_ar || row.description || "",
      descEn: row.description_en || row.description || "",
      locationAddress: row.location_address || "",
      locationUrl: row.google_maps_url || "",
      appleMapsUrl: row.apple_maps_url || "",
      latitude: row.latitude == null ? null : Number(row.latitude),
      longitude: row.longitude == null ? null : Number(row.longitude),
      coordinateSource: row.coordinate_source || "",
      coordinateStatus: row.coordinate_status || "Not Provided",
      cadSourceCrs: row.cad_source_crs || "",
      cadTargetCrs: row.cad_target_crs || "",
      cadSourceUnits: row.cad_source_units || "Unknown",
      cadCalibrationMethod: row.cad_calibration_method || "",
      cadCalibrationStatus: row.cad_calibration_status || "Evidence Required",
      cadControlPointsCount: row.cad_control_points_count == null ? null : Number(row.cad_control_points_count),
      cadRmsErrorM: row.cad_rms_error_m == null ? null : Number(row.cad_rms_error_m),
      cadMaxResidualM: row.cad_max_residual_m == null ? null : Number(row.cad_max_residual_m),
      cadMeasuredAreaSqm: row.cad_measured_area_sqm == null ? null : Number(row.cad_measured_area_sqm),
      cadPerimeterM: row.cad_perimeter_m == null ? null : Number(row.cad_perimeter_m),
      cadBoundaryReviewStatus: row.cad_boundary_review_status || "Not Submitted",
      cadTransformedVertices: cadVertices,
      cadMapVertices: cadMapVertices,
      verificationStage: (row.review_steps || []).filter((step) => ["Passed", "Not Applicable"].includes(step.result)).length,
      live: true
    };
  }

  function renderCadSourceSketch(item) {
    let vertices = null;
    try {
      const raw = item.cad_source_vertices_json;
      vertices = Array.isArray(raw) ? raw : (typeof raw === "string" && raw ? JSON.parse(raw) : null);
    } catch (_) { vertices = null; }
    if (!Array.isArray(vertices) || vertices.length < 3 || vertices.length > 50) return "";
    const normalized = vertices.map((point, index) => ({
      id: String(point.id || point.point || ("P" + (index + 1))),
      x: Number(point.x != null ? point.x : point.easting),
      y: Number(point.y != null ? point.y : point.northing)
    }));
    if (normalized.some(point => !Number.isFinite(point.x) || !Number.isFinite(point.y))) return "";
    const xs = normalized.map(point => point.x), ys = normalized.map(point => point.y);
    const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys);
    const spanX = Math.max(maxX - minX, 0.001), spanY = Math.max(maxY - minY, 0.001);
    const scale = Math.min(260 / spanX, 142 / spanY);
    const points = normalized.map(point => ({
      x: 28 + (point.x - minX) * scale,
      y: 18 + (maxY - point.y) * scale
    }));
    const path = points.map((point, index) => (index ? "L" : "M") + point.x.toFixed(2) + "," + point.y.toFixed(2)).join(" ") + " Z";
    const svg = '<svg viewBox="0 0 320 180" role="img" aria-label="' +
      tr("رسم إرشادي غير معتمد لرؤوس CAD","Indicative unapproved CAD vertex sketch") +
      '" style="width:100%;max-height:220px;background:var(--card);border:1px dashed var(--line);border-radius:12px">' +
      '<path d="' + path + '" fill="rgba(189,150,80,.08)" stroke="#bd9650" stroke-width="2.5" stroke-dasharray="6 4"/>' +
      points.map((point, index) => '<circle cx="' + point.x.toFixed(2) + '" cy="' + point.y.toFixed(2) + '" r="3.5" fill="#bd9650"/><text x="' + (point.x + 5).toFixed(2) + '" y="' + (point.y - 5).toFixed(2) + '" font-size="9" fill="currentColor">' + esc(normalized[index].id) + '</text>').join("") +
      '</svg>';
    const unitLabel = tr("وحدات الرسم فقط — غير مؤكدة","Drawing units only — unconfirmed");
    const rows = normalized.map((point, index) => {
      const next = normalized[(index + 1) % normalized.length];
      const length = Math.hypot(next.x - point.x, next.y - point.y);
      return '<div class="cell"><span>' + esc(point.id) + ' · X/Y</span><b class="val">' +
        point.x.toFixed(3) + ' / ' + point.y.toFixed(3) + '</b><small>' +
        tr("طول الضلع التالي: ","Next side length: ") + length.toFixed(3) + ' ' + unitLabel + '</small></div>';
    }).join("");
    return '<div class="card" style="margin:10px 0;background:var(--bg)"><b>📐 ' +
      tr("مخطط CAD إرشادي — غير معتمد","Indicative CAD sketch — not approved") +
      '</b><p class="note">' + tr("هذا رسم للرؤوس المحلية المدخلة فقط. لا يمثل حدوداً مساحية معتمدة ولا تُحوّل أطواله إلى أمتار قبل تأكيد وحدات الرسم ونظام الإحداثيات.","This sketch shows only the submitted local vertices. It is not an approved parcel boundary; do not treat side lengths as metres until drawing units and CRS are confirmed.") +
      '</p>' + svg + '<div class="group" style="margin-top:8px">' + rows + '</div></div>';
  }

  async function refreshPublishedAssets() {
    if (!configured()) return [];
    const response = await client().listPublishedAssets({ start: 0, page_length: 50 });
    const rows = Array.isArray(response && response.items) ? response.items : [];
    window.EGID_REMOTE_ASSETS = rows.map(mapAsset);
    window.EGID_REMOTE_ASSETS_LOADED = true;
    const current = typeof hist !== "undefined" && hist[hi];
    if (current && current.view === "opps" && typeof window.rerender === "function") window.rerender();
    return window.EGID_REMOTE_ASSETS;
  }

  async function requireLiveSession(label, callback) {
    if (!configured()) return false;
    try {
      const ctx = await getContext(true);
      if (!ctx || !ctx.authenticated) {
        notify(tr("يلزم تسجيل الدخول إلى حساب EGID على الخادم لإتمام هذه العملية. سيتم تحويلك إلى صفحة الدخول.","Sign in to your EGID server account to continue. Redirecting to sign-in."));
        login();
        return false;
      }
      if (typeof callback === "function") await callback(ctx);
      return true;
    } catch (error) {
      notify(tr("تعذر التحقق من جلسة EGID: ","Could not verify EGID session: ") + (error.message || "Unavailable"));
      return false;
    }
  }

  // Replace the preview's simulated authentication gate only in configured/live mode.
  if (typeof window.requireAuth === "function") {
    const previewRequireAuth = window.requireAuth;
    window.requireAuth = function (label, callback) {
      if (!configured()) return previewRequireAuth(label, callback);
      requireLiveSession(label, callback);
      return false;
    };
  }

  async function submitAsset(button) {
    const form = {
      asset_title: (document.getElementById("na-name")?.value || "").trim(),
      asset_type: document.getElementById("na-type")?.value || "مصنع",
      governorate: document.getElementById("na-gov")?.value || null,
      city: (document.getElementById("na-city")?.value || "").trim(),
      industrial_activity: document.getElementById("na-activity")?.value || null,
      area_sqm: document.getElementById("na-area")?.value || null,
      transaction_type: document.getElementById("na-op")?.value || null,
      location_address: (document.getElementById("na-location-address")?.value || "").trim() || null,
      google_maps_url: (document.getElementById("na-location-url")?.value || "").trim() || null,
      latitude: document.getElementById("na-latitude")?.value || null,
      longitude: document.getElementById("na-longitude")?.value || null,
      coordinate_source: document.getElementById("na-coordinate-source")?.value || null,
      title_ar: (document.getElementById("na-title-ar")?.value || "").trim() || null,
      title_en: (document.getElementById("na-title-en")?.value || "").trim() || null,
      land_area_sqm: document.getElementById("na-land-area")?.value || null,
      built_area_sqm: document.getElementById("na-built-area")?.value || null,
      asking_price: document.getElementById("na-asking-price")?.value || null,
      currency: document.getElementById("na-currency")?.value || "EGP",
      license_expiry_date: document.getElementById("na-license-expiry")?.value || null,
      description_ar: (document.getElementById("na-description-ar")?.value || "").trim() || null,
      description_en: (document.getElementById("na-description-en")?.value || "").trim() || null
    };
    if (!form.asset_title || !form.city) {
      notify(tr("أدخل اسم الأصل والمدينة قبل الإرسال.","Enter the asset name and city before submitting."));
      return;
    }
    const area = Number(form.area_sqm);
    if (form.area_sqm && (!Number.isFinite(area) || area <= 0)) {
      notify(tr("المساحة يجب أن تكون رقمًا أكبر من صفر.","Area must be a number greater than zero."));
      return;
    }
    if (button) button.disabled = true;
    try {
      const ctx = await getContext(true);
      if (!ctx || !ctx.authenticated) { login(); return; }
      if (!ctx.capabilities || !ctx.capabilities.submit_asset) {
        throw new Error(tr("حسابك لا يملك صلاحية تقديم أصل صناعي.","Your account cannot submit industrial assets."));
      }
      const result = await client().submitIndustrialAsset(form);
      if (typeof window.closeAll === "function") window.closeAll();
      notify(tr("تم استلام الأصل وإرساله للمراجعة. رقم الطلب: ","Asset submitted for review. Reference: ") + result.name);
      if (typeof window.logAudit === "function") window.logAudit("Live Frappe asset submission " + result.name);
    } catch (error) {
      notify(tr("لم يتم إرسال الأصل: ","Asset was not submitted: ") + (error.message || "Request failed"));
    } finally {
      if (button) button.disabled = false;
    }
  }

  function openInquiry(assetId) {
    requireLiveSession(tr("إرسال استفسار","Submit inquiry"), () => {
      const body = `
        <p class="note">${tr("سيُربط الاستفسار بالأصل المحدد ويصل إلى فريق الوساطة بعد الإرسال.","This inquiry will be linked to the selected asset and routed to EGID brokerage.")}</p>
        <input id="egid-iq-subject" placeholder="${tr("موضوع الاستفسار","Inquiry subject")}" />
        <input id="egid-iq-name" placeholder="${tr("الاسم الكامل","Full name")}" />
        <input id="egid-iq-phone" type="tel" autocomplete="tel" placeholder="${tr("رقم الهاتف","Phone number")}" />
        <input id="egid-iq-email" type="email" autocomplete="email" placeholder="${tr("البريد الإلكتروني (اختياري)","Email (optional)")}" />
        <textarea id="egid-iq-message" rows="4" placeholder="${tr("تفاصيل الاستفسار","Inquiry details")}"></textarea>
        <label for="egid-iq-contact-consent" class="note" style="display:flex;align-items:flex-start;gap:8px;margin:10px 2px;">
          <input id="egid-iq-contact-consent" type="checkbox" required style="width:18px;height:18px;flex:0 0 auto;margin-top:3px;" />
          <span>${tr("أوافق صراحةً على تخزين بيانات الاتصال التي قدمتها واستخدامها لمعالجة هذا الاستفسار والتواصل معي بشأنه.","I explicitly consent to EGID storing the contact details I provided and using them to process this inquiry and contact me about it.")}</span>
        </label>
        <button class="btn" id="egid-iq-submit" data-asset="${esc(assetId)}">${tr("إرسال الاستفسار رسميًا","Submit official inquiry")}</button>`;
      if (typeof window.showSheet === "function") window.showSheet(tr("استفسار رسمي إلى EGID","Official EGID Inquiry"), body);
    });
  }

  function renderAdminPanel(target, ctx) {
    if (!target) return;
    // Work panels show customer and staff records, so their text is never offered for site editing.
    target.dataset.egidFixed = "";
    const caps = (ctx && ctx.capabilities) || {};
    if (!ctx || !ctx.authenticated || !caps.view_panel) {
      target.innerHTML = `<div class="card"><h3>${tr("لوحة العمل","Work panel")}</h3><p>${tr("هذه اللوحة لفريق EGID والإدارة العليا فقط.","This panel is for the EGID team and senior management only.")}</p></div>`;
      return;
    }
    target.innerHTML = `<div id="egid-panel"><p class="note">${tr("جارٍ تحميل لوحة العمل...","Loading your panel...")}</p></div><div id="egid-live-ops-content"></div>`;
    loadPanel(target.querySelector("#egid-panel"));
    if (caps.review_assets || caps.manage_inquiries) loadAdminQueues(target.querySelector("#egid-live-ops-content"), caps);
  }

  async function loadPanel(box) {
    try {
      const panel = await client().getPanel();
      const role = ROLE_LABELS[panel.role] || [panel.role, panel.role];
      const link = (queue) => {
        const query = new URLSearchParams(Object.entries(queue.filters).map(([key, value]) => [key, Array.isArray(value) ? JSON.stringify(value) : value]));
        return `/app/${queue.doctype.toLowerCase().replace(/ /g, "-")}?${query}`;
      };
      box.innerHTML = `<div class="card"><h3>${panel.layer === "management" ? tr("👑 لوحة المالك والإدارة العليا","👑 Owner and senior management") : tr("⚙️ اللوحة الإدارية","⚙️ Administration panel")}</h3><p class="note">${esc(tr(role[0], role[1]))}</p></div>
        <div class="group">${panel.queues.map((queue) => `<a class="cell" data-egid-queue href="${esc(link(queue))}" style="display:flex;justify-content:space-between;gap:12px;padding:12px;color:inherit;text-decoration:none"><span>${esc(tr(queue.title_ar, queue.title_en))}</span><b>${esc(queue.count)}</b></a>`).join("")}</div>
        <a class="btn sec" href="/app" style="display:block;text-align:center;text-decoration:none;margin:12px 0">${tr("فتح مكتب العمل","Open the work desk")}</a>`;
    } catch (error) {
      box.innerHTML = `<div class="card"><p>${tr("تعذر تحميل لوحة العمل: ","Could not load your panel: ")}${esc(error.message || "Unavailable")}</p></div>`;
    }
  }

  async function loadAdminQueues(container, caps) {
    if (!container) return;
    const chunks = [];
    try {
      if (caps.review_assets) {
        const [pending, verified] = await Promise.all([
          client().listReviewQueue({ verification_status: "Pending Review", page_length: 50 }),
          client().listReviewQueue({ verification_status: "Verified", page_length: 50 })
        ]);
        const records = [...(pending.items || []), ...(verified.items || [])];
        chunks.push(`<h4>${tr("مراجعة واعتماد الفرص","Asset verification & publication")}</h4>`);
        chunks.push(records.length ? records.map((item) => `
          <div class="card" style="margin:8px 0">
            <b>${esc(item.asset_title || item.name)}</b>
            <p class="note">${esc(item.name)} · ${esc(item.city || "")} · ${esc(item.verification_status)}</p>
            <p class="note">${tr("الترخيص: ","Licence: ")}${esc(item.license_status || "under_review")} · ${esc(item.license_expiry_date || tr("تاريخ غير مؤكد","Date not verified"))}</p>
            <div class="row">
              <select id="egid-license-decision-${esc(item.name)}">
                ${[["valid",tr("ساري","Valid")],["renewed",tr("تم التجديد","Renewed")],["renewal_required",tr("يتطلب التجديد","Renewal required")],["expired",tr("منتهي","Expired")],["unavailable",tr("غير متاح","Unavailable")]].map(([value,label]) => `<option value="${value}" ${value === item.license_status ? "selected" : ""}>${label}</option>`).join("")}
              </select>
              <input type="date" id="egid-license-expiry-${esc(item.name)}" value="${esc(item.license_expiry_date || "")}" />
              <button class="pill" data-egid-license-review data-id="${esc(item.name)}">${tr("حفظ مراجعة الترخيص","Save licence review")}</button>
            </div>
            <p class="note">${tr("حالة الإحداثيات: ","Coordinate status: ")}${esc(item.coordinate_status || "Not Provided")} · ${esc(item.coordinate_source || tr("المصدر غير محدد","Source not supplied"))}</p>
            <div class="row" style="flex-wrap:wrap;margin:6px 0">
              ${item.google_maps_url ? `<a class="pill" href="${esc(item.google_maps_url)}" target="_blank" rel="noopener noreferrer">Google Maps · ${tr("موقع مرجعي","Reference pin")}</a>` : ""}
              ${item.apple_maps_url ? `<a class="pill" href="${esc(item.apple_maps_url)}" target="_blank" rel="noopener noreferrer">Apple Maps · ${tr("موقع مرجعي","Reference pin")}</a>` : ""}
            </div>
            ${(item.coordinate_status === "Submitted" || item.coordinate_status === "Verified") && item.latitude != null && item.longitude != null && Number.isFinite(Number(item.latitude)) && Number.isFinite(Number(item.longitude)) ? `
              <div class="card" style="margin:8px 0;background:var(--bg)">
                <b>${tr("خريطة الموقع المرجعي","Reference location map")}</b>
                <iframe title="${tr("خريطة موقع مرجعي غير معتمد","Unverified reference location map")}" src="https://maps.google.com/maps?q=${Number(item.latitude)},${Number(item.longitude)}&z=17&output=embed" loading="lazy" referrerpolicy="no-referrer-when-downgrade" style="width:100%;height:220px;border:0;border-radius:10px"></iframe>
                <p class="note">${tr("الدبوس مرجعي فقط ولا يثبت حدود القطعة.","The pin is a location reference only; it does not establish parcel boundaries.")}</p>
              </div>` : ""}
            ${renderCadSourceSketch(item)}
            ${ctx.capabilities.review_assets ? `
              <div class="card" style="margin:10px 0;background:var(--bg)">
                <b>📐 ${tr("معايرة أبعاد القطعة من ملف CAD","CAD parcel dimensions & calibration")}</b>
                <p class="note">${tr("الحالة: ","Status: ")}${esc(item.cad_calibration_status || "Evidence Required")} · ${tr("الحدود: ","Boundary: ")}${esc(item.cad_boundary_review_status || "Not Submitted")}</p>
                <div class="row">
                  <input id="egid-cad-source-crs-${esc(item.name)}" placeholder="${tr("نظام إحداثيات ملف CAD / EPSG","CAD source CRS / EPSG")}" value="${esc(item.cad_source_crs || "")}"/>
                  <input id="egid-cad-target-crs-${esc(item.name)}" placeholder="${tr("النظام المسقط المستهدف / EPSG","Target projected CRS / EPSG")}" value="${esc(item.cad_target_crs || "")}"/>
                  <select id="egid-cad-units-${esc(item.name)}">
                    <option value="" ${!["Meters","Millimeters","Feet"].includes(item.cad_source_units) ? "selected" : ""}>${tr("أكد وحدات الرسم أولاً","Confirm drawing units first")}</option>
                    ${["Meters","Millimeters","Feet"].map(unit => `<option value="${unit}" ${unit === item.cad_source_units ? "selected" : ""}>${unit}</option>`).join("")}
                  </select>
                </div>
                <label>${tr("رؤوس CAD الأصلية (للمراجعة فقط)","Raw CAD vertices (review only)")}</label>
                <textarea rows="4" id="egid-cad-vertices-${esc(item.name)}">${esc(item.cad_source_vertices_json || "")}</textarea><p class="note">${tr("سطر لكل ركن: الاسم، X، Y بترتيب الحدود. ينفع كمان تلصق محتوى ملف DXF أو CSV.","One corner on each line: name, X, Y in boundary order. You can also paste the content of a DXF or CSV file.")}</p>
                <label>${tr("أزواج نقاط التحكم المساحية — أدخل 4 نقاط موثقة على الأقل","Survey control point pairs — enter at least 4 documented points")}</label>
                <textarea rows="5" id="egid-cad-controls-${esc(item.name)}" placeholder="CP1, X, Y, E, N"></textarea>
                <p class="note">${tr("كل نقطة يجب أن تربط إحداثيات CAD بإحداثيات مساحية موثقة في النظام المستهدف. لا تستخدم دبوس Google وحده كمرجع معايرة.","Each pair must link CAD coordinates to surveyed coordinates in the target CRS. A Google pin alone is not a calibration control.")}</p>
                <button class="pill" data-egid-cad-calibrate data-id="${esc(item.name)}">${tr("حساب المعايرة والأبعاد","Calculate calibration & dimensions")}</button>
                ${item.cad_calibration_status === "Calculated - Pending Review" ? `
                  <p class="note">${tr("المساحة المحسوبة: ","Measured area: ")}${esc(item.cad_measured_area_sqm)} m² · ${tr("المحيط: ","Perimeter: ")}${esc(item.cad_perimeter_m)} m · RMS: ${esc(item.cad_rms_error_m)} m</p>
                  <textarea rows="2" id="egid-cad-review-note-${esc(item.name)}" placeholder="${tr("ملاحظة المراجع المساحي","Survey reviewer note")}"></textarea>
                  <div class="row">
                    <button class="pill" data-egid-cad-review="Approved" data-id="${esc(item.name)}">${tr("اعتماد نتيجة المعايرة والحدود","Approve calibration & boundary")}</button>
                    <button class="pill" data-egid-cad-review="Rejected" data-id="${esc(item.name)}">${tr("رفض الحدود","Reject boundary")}</button>
                  </div>` : ""}
              </div>` : ""}
            ${item.coordinate_status === "Submitted" ? `
              <div class="row">
                <input type="number" step="0.0000001" min="-90" max="90" id="egid-lat-${esc(item.name)}" value="${esc(item.latitude ?? "")}" placeholder="${tr("خط العرض","Latitude")}"/>
                <input type="number" step="0.0000001" min="-180" max="180" id="egid-lng-${esc(item.name)}" value="${esc(item.longitude ?? "")}" placeholder="${tr("خط الطول","Longitude")}"/>
              </div>
              <select id="egid-coordinate-source-${esc(item.name)}">
                ${["Owner supplied pin","Google Maps shared location","EGID field survey","Official GIS reference","Supporting document"].map((source) => `<option value="${source}" ${source === item.coordinate_source ? "selected" : ""}>${source}</option>`).join("")}
              </select>
              <div class="row">
                <button class="pill" data-egid-coordinate-review="Verified" data-id="${esc(item.name)}">${tr("اعتماد الموقع","Verify location")}</button>
                <button class="pill" data-egid-coordinate-review="Rejected" data-id="${esc(item.name)}">${tr("رفض الإحداثيات","Reject coordinates")}</button>
              </div>` : ""}
            ${item.verification_status === "Pending Review" ? `
              <textarea rows="2" id="egid-review-note-${esc(item.name)}" placeholder="${tr("ملاحظات المراجع (داخلية)","Reviewer notes (internal)")}"></textarea>
              <div class="row">
                <button class="pill" data-egid-review="Verified" data-id="${esc(item.name)}">${tr("اعتماد التحقق","Verify")}</button>
                <button class="pill" data-egid-review="Rejected" data-id="${esc(item.name)}">${tr("رفض","Reject")}</button>
              </div>` : `
              <button class="btn" data-egid-publish data-id="${esc(item.name)}">${tr("نشر الأصل المعتمد","Publish verified asset")}</button>`}
          </div>`).join("") : `<p class="note">${tr("لا توجد فرص في طابور المراجعة.","No assets in the review queue.")}</p>`);
      }
      if (caps.manage_inquiries) {
        const response = await client().listInquiries({ page_length: 50 });
        const items = response.items || [];
        chunks.push(`<h4>${tr("إدارة استفسارات العملاء وتوزيعها","Customer inquiries & assignment")}</h4>`);
        chunks.push(items.length ? items.map((item) => `
          <div class="card" style="margin:8px 0">
            <b>${esc(item.subject || item.name)}</b>
            <p class="note">${esc(item.name)} · ${esc(item.asset)} · ${esc(item.contact_name)} · ${esc(item.contact_phone)}</p>
            <p>${esc(item.message || "")}</p>
            <select id="egid-iq-status-${esc(item.name)}">
              ${["New","Under Review","Contacted","Closed"].map((status) => `<option value="${status}" ${status === item.status ? "selected" : ""}>${status}</option>`).join("")}
            </select>
            <input id="egid-iq-assignee-${esc(item.name)}" value="${esc(item.assigned_to || "")}" placeholder="${tr("بريد موظف الوساطة المسؤول (اختياري)","Brokerage staff user (optional)")}" />
            <button class="pill" data-egid-iq-update data-id="${esc(item.name)}">${tr("حفظ الحالة والتوزيع","Save status & assignment")}</button>
          </div>`).join("") : `<p class="note">${tr("لا توجد استفسارات حاليًا.","No inquiries yet.")}</p>`);
      }
      container.innerHTML = chunks.join("");
    } catch (error) {
      container.innerHTML = `<p class="note">${tr("تعذر تحميل قوائم التشغيل: ","Could not load operations queues: ")}${esc(error.message || "Unavailable")}</p>`;
    }
  }

  async function mountAdmin() {
    const page = document.querySelector("#main .page:last-child");
    if (!page) return;
    page.innerHTML = `<div class="card"><h3>${tr("التحقق من صلاحيات خادم EGID...","Checking EGID server permissions...")}</h3></div>`;
    try {
      const ctx = await getContext(true);
      if (page.isConnected) renderAdminPanel(page, ctx);
    } catch (error) {
      if (page.isConnected) page.innerHTML = `<div class="card"><p>${tr("تعذر الاتصال بخادم EGID: ","Could not reach EGID server: ")}${esc(error.message || "Unavailable")}</p></div>`;
    }
  }


  const ROLE_LABELS = {
    "EGID Owner": ["المالك والإدارة العليا", "Owner and senior management"],
    "System Manager": ["مدير النظام", "System Manager"],
    "EGID Client": ["عميل EGID", "EGID Client"],
    "EGID Verification Officer": ["مسؤول التحقق والاعتماد", "Verification Officer"],
    "EGID Brokerage Officer": ["مسؤول الوساطة", "Brokerage Officer"],
    "EGID Finance Officer": ["المسؤول المالي", "Finance Officer"],
    "EGID Project Manager": ["مدير المشروعات", "Project Manager"],
    "EGID Consultant": ["مستشار", "Consultant"],
    "EGID Expert": ["خبير خارجي", "External Expert"],
    "EGID Company": ["شركة متعاونة", "Partner company"],
    "EGID Read Only Auditor": ["مراجع اطلاع فقط", "Read-only Auditor"],
    "EGID AI Operations Manager": ["مدير عمليات الذكاء الاصطناعي", "AI Operations Manager"],
    "EGID AI Agent Supervisor": ["مشرف وكلاء الذكاء الاصطناعي", "AI Agent Supervisor"]
  };
  const CAPABILITY_LABELS = [
    ["read_published_assets", "تصفح الفرص المنشورة", "Browse published opportunities"],
    ["submit_asset", "تقديم أصل صناعي للمراجعة", "Submit an industrial asset"],
    ["create_inquiry", "إرسال استفسار رسمي", "Submit an official inquiry"],
    ["review_assets", "مراجعة واعتماد الأصول والتراخيص", "Review assets and licences"],
    ["manage_inquiries", "إدارة استفسارات العملاء", "Manage customer inquiries"],
    ["view_projects", "عرض المشروعات ضمن نطاق الإسناد", "View projects within assigned scope"],
    ["manage_projects", "إدارة دورة المشروع", "Manage project lifecycle"],
    ["manage_licenses", "إدارة ملفات التراخيص والامتثال", "Manage licensing and compliance"],
    ["manage_brokerage", "إدارة ملفات الوساطة", "Manage brokerage records"],
    ["review_consultation_payments", "مراجعة مدفوعات الاستشارات", "Review consultation payments"],
    ["audit_read_only", "التدقيق والاطلاع فقط", "Read-only audit"],
    ["manage_ai_operations", "إدارة ومراجعة عمليات الوكلاء", "Manage and review AI operations"]
  ];
  const DOCTYPE_LABELS = {
    "EGID Project": ["المشروع", "Project"],
    "EGID Service Request": ["طلبات الخدمات", "Service Requests"],
    "EGID Industrial Asset": ["الأصول الصناعية", "Industrial Assets"],
    "EGID License Compliance Record": ["التراخيص والامتثال", "Licensing & Compliance"],
    "EGID Brokerage Case": ["ملفات الوساطة", "Brokerage Cases"],
    "EGID Brokerage Mandate": ["تفويضات الوساطة", "Brokerage Mandates"],
    "EGID Brokerage Deal": ["الصفقات", "Brokerage Deals"],
    "EGID Brokerage Commission": ["العمولات", "Commissions"],
    "EGID Asset Inquiry": ["استفسارات الأصول", "Asset Inquiries"],
    "Task": ["المهام", "Tasks"],
    "Event": ["المواعيد والفعاليات", "Events"]
  };
  const permissionWord = (allowed) => allowed
    ? tr("مسموح", "Allowed") : tr("غير مسموح", "Not allowed");
  function permissionPanelMarkup(ctx) {
    if (!configured()) {
      const previewRole = (typeof state !== "undefined" && state.role && state.role !== "guest")
        ? String(state.role) : "guest";
      return `<div class="card">
        <h3>🔒 ${tr("فصل صلاحيات الحسابات وفق Frappe","Frappe account permission separation")}</h3>
        <p>${tr("هذه نسخة معاينة ثابتة. خادم Frappe غير مربوط؛ لذلك لا توجد جلسة حساب فعلية ولا يمكن إثبات صلاحيات مستخدم من هذه الصفحة.","This is a static preview. Frappe is not connected, so there is no live account session and no user permissions can be verified here.")}</p>
        <p class="note">${tr("الدور المحلي الحالي للمعاينة: ","Current local preview role: ")}<b>${esc(previewRole)}</b> — ${tr("ليس دور Frappe ولا يمنح وصولاً فعلياً.","not a Frappe role and grants no real access.")}</p>
        <p class="note">${tr("عند ربط Frappe ستظهر الأدوار الفعلية ومصفوفة صلاحيات القراءة والإنشاء والتعديل والحذف والإجراءات التشغيلية من جلسة الخادم.","After Frappe is connected, actual roles and read/create/write/delete and workflow capabilities will be loaded from the server session.")}</p>
      </div>`;
    }
    if (!ctx || !ctx.authenticated) {
      return `<div class="card"><h3>🔐 ${tr("لا توجد جلسة دخول","No active session")}</h3><p>${tr("سجّل الدخول بحساب Frappe لعرض صلاحياته الفعلية.","Sign in with a Frappe account to view its effective permissions.")}</p></div>`;
    }
    const roles = (ctx.egid_roles || []).map(role => {
      const label = ROLE_LABELS[role] || [role, role];
      return `<span class="pill" style="display:inline-flex;align-items:center;margin:3px">${esc(tr(label[0],label[1]))}</span>`;
    }).join("") || `<span class="note">${tr("لا توجد أدوار EGID مخصصة لهذا الحساب.","No EGID-specific roles assigned.")}</span>`;
    const caps = ctx.capabilities || {};
    const actions = CAPABILITY_LABELS.map(([key,ar,en]) => `
      <div class="cell" style="cursor:default">
        <span>${tr(ar,en)}</span><b style="color:${caps[key] ? "var(--ok-bright)" : "var(--red)"}">${permissionWord(Boolean(caps[key]))}</b>
      </div>`).join("");
    const matrix = ctx.permission_matrix || {};
    const rows = Object.entries(matrix).map(([doctype, perms]) => {
      const label = DOCTYPE_LABELS[doctype] || [doctype,doctype];
      return `<tr><td>${esc(tr(label[0],label[1]))}</td>${["read","create","write","delete","submit","cancel"].map(action =>
        `<td style="text-align:center;color:${perms[action] ? "var(--ok-bright)" : "var(--red)"}">${perms[action] ? "✓" : "—"}</td>`
      ).join("")}</tr>`;
    }).join("");
    return `<div class="card" data-egid-fixed>
      <h3>👤 ${esc(ctx.user || "")}</h3>
      <p class="note">${tr("الصلاحيات مستخرجة من جلسة Frappe الحالية، وليست من اختيار محلي.","Permissions are read from the current Frappe session, not a local role selector.")}</p>
      <h4 style="margin:12px 0 6px">${tr("الأدوار الفعلية","Effective roles")}</h4><div>${roles}</div>
      <h4 style="margin:14px 0 6px">${tr("صلاحيات الإجراءات","Workflow capabilities")}</h4><div class="group">${actions}</div>
      <h4 style="margin:14px 0 6px">${tr("صلاحيات سجلات Frappe","Frappe DocType permissions")}</h4>
      <div style="overflow-x:auto"><table style="width:100%;border-collapse:collapse;font-size:13px">
        <thead><tr><th style="text-align:start;padding:7px">${tr("السجل","Record")}</th>
        <th>R</th><th>C</th><th>W</th><th>D</th><th>S</th><th>X</th></tr></thead>
        <tbody>${rows}</tbody>
      </table></div>
      <p class="note" style="margin-top:10px">${tr("R قراءة · C إنشاء · W تعديل · D حذف · S اعتماد · X إلغاء. قد تضيف واجهات التشغيل قيوداً أدق على مستوى السجل أو الإجراء أو نطاق الإسناد؛ والمنع على الخادم هو المرجع النهائي.","R read · C create · W write · D delete · S submit · X cancel. Workflow endpoints may enforce stricter record-, action- or assignment-level rules; server-side denial is authoritative.")}</p>
    </div>`;
  }
  function openPermissionPanel() {
    if (!configured()) {
      if (typeof window.showSheet === "function") window.showSheet(tr("صلاحيات الحساب","Account permissions"), permissionPanelMarkup(null));
      return;
    }
    if (typeof window.showSheet === "function") window.showSheet(tr("صلاحيات الحساب","Account permissions"), `<div class="card">${tr("جارٍ قراءة صلاحيات Frappe...","Loading Frappe permissions...")}</div>`);
    getContext(true).then(ctx => {
      const body = document.getElementById("sheetBody");
      if (body) body.innerHTML = permissionPanelMarkup(ctx);
    }).catch(error => {
      const body = document.getElementById("sheetBody");
      if (body) body.innerHTML = `<div class="card">${tr("تعذر قراءة الصلاحيات: ","Could not load permissions: ")}${esc(error.message || "Unavailable")}</div>`;
    });
  }

  const LIVE_ROUTE_CAPABILITIES = {
    projects: ["view_projects","view_own_portal"], project: ["view_projects","view_own_portal"],
    addAsset: "submit_asset", admin: "view_panel"
  };
  function liveCanSee(viewName) {
    if (!configured()) return null;
    const ctx = lastContext;
    // Reference pages are public. Personal pages ask a guest to sign in and load no records.
    if (!ctx || !ctx.authenticated) return !["admin","addAsset"].includes(viewName);
    const required = LIVE_ROUTE_CAPABILITIES[viewName];
    if (!required) return true;
    const caps = ctx.capabilities || {};
    return Array.isArray(required) ? required.some(key => Boolean(caps[key])) : Boolean(caps[required]);
  }
  if (typeof window.canSee === "function") {
    const previewCanSee = window.canSee;
    window.canSee = function(viewName) {
      const liveResult = liveCanSee(viewName);
      return liveResult === null ? previewCanSee(viewName) : liveResult;
    };
  }
  function applyLiveNavigation(ctx) {
    if (!configured() || !ctx) return;
    const caps = ctx.capabilities || {};
    const operationsButton = document.getElementById("egidFrappeAdminEntry");
    if (operationsButton) operationsButton.hidden = !ctx.authenticated ||
      !caps.view_panel;
  }
  function installPermissionEntry() {
    const tools = document.querySelector(".topbar .tools");
    if (!tools || document.getElementById("egidAccountPermissions")) return;
    const button = document.createElement("button");
    button.type = "button";
    button.id = "egidAccountPermissions";
    button.className = "ib";
    button.textContent = "🔐";
    button.title = tr("صلاحيات الحساب","Account permissions");
    button.setAttribute("aria-label", button.title);
    button.addEventListener("click", openPermissionPanel);
    tools.appendChild(button);
  }
  installPermissionEntry();

  // Capture-phase handlers prevent demo writes from being mistaken for live transactions.
  document.addEventListener("click", async (event) => {
    const target = event.target && event.target.closest ? event.target : null;
    if (!target) return;
    if (configured() && target.closest("#btn-switch-auth")) {
      event.preventDefault(); event.stopPropagation(); event.stopImmediatePropagation();
      openPermissionPanel(); return;
    }
    const saveAsset = target.closest("#btn-save-new-asset-v10");
    const saveDeal = target.closest("#btn-save-new-deal-v10");
    if (saveDeal) {
      event.preventDefault(); event.stopPropagation(); event.stopImmediatePropagation();
      notify(configured()
        ? tr("طلب الوساطة غير مربوط بعد بمسار Frappe معتمد؛ لم تُحفظ أي بيانات.","Brokerage request submission is not yet connected to an approved Frappe workflow; nothing was saved.")
        : tr("هذه معاينة فقط. لم يتم حفظ طلب الوساطة محليًا؛ اربط خادم EGID أولًا.","Preview only. The brokerage request was not saved locally; connect the EGID backend first."));
      return;
    }
    if (saveAsset && !configured()) {
      event.preventDefault(); event.stopPropagation(); event.stopImmediatePropagation();
      notify(tr("هذه معاينة فقط. لم يتم حفظ الأصل؛ اربط خادم EGID لتقديمه للمراجعة.","Preview only. The asset was not saved; connect the EGID backend to submit it for review."));
      return;
    }
    if (saveAsset && configured()) {
      event.preventDefault(); event.stopPropagation(); event.stopImmediatePropagation();
      await submitAsset(saveAsset); return;
    }
    const inquiryOpen = target.closest("[data-egid-inquiry]");
    if (inquiryOpen && !configured()) {
      event.preventDefault(); event.stopPropagation(); event.stopImmediatePropagation();
      notify(tr("إرسال الاستفسارات الرسمي سيتاح بعد ربط خادم EGID. هذه معاينة فقط.","Official inquiries will be enabled when the EGID server is connected. This is a preview only."));
      return;
    }
    if (inquiryOpen && configured()) {
      event.preventDefault(); event.stopPropagation(); event.stopImmediatePropagation();
      openInquiry(inquiryOpen.getAttribute("data-egid-inquiry")); return;
    }
    const inquirySubmit = target.closest("#egid-iq-submit");
    if (inquirySubmit && configured()) {
      event.preventDefault(); event.stopPropagation(); event.stopImmediatePropagation();
      const id = inquirySubmit.getAttribute("data-asset");
      const form = {
        asset: id,
        subject: (document.getElementById("egid-iq-subject")?.value || "").trim(),
        contact_name: (document.getElementById("egid-iq-name")?.value || "").trim(),
        contact_phone: (document.getElementById("egid-iq-phone")?.value || "").trim(),
        contact_email: (document.getElementById("egid-iq-email")?.value || "").trim() || null,
        message: (document.getElementById("egid-iq-message")?.value || "").trim() || null,
        contact_data_consent: document.getElementById("egid-iq-contact-consent")?.checked === true
      };
      if (!form.subject || !form.contact_name || !form.contact_phone) {
        notify(tr("أكمل موضوع الاستفسار والاسم ورقم الهاتف.","Complete the subject, name and phone number."));
        return;
      }
      if (!form.contact_data_consent) {
        notify(tr("يجب الموافقة صراحةً على تخزين بيانات الاتصال قبل إرسال الاستفسار.","Explicit consent to store contact details is required before submitting the inquiry."));
        return;
      }
      inquirySubmit.disabled = true;
      try {
        const ctx = await getContext(true);
        if (!ctx || !ctx.authenticated || !ctx.capabilities.create_inquiry) { login(); return; }
        const result = await client().submitAssetInquiry(form);
        if (typeof window.closeAll === "function") window.closeAll();
        notify(tr("تم تسجيل الاستفسار رسميًا. الرقم: ","Inquiry registered. Reference: ") + result.name);
      } catch (error) {
        notify(tr("تعذر تسجيل الاستفسار: ","Could not submit inquiry: ") + (error.message || "Request failed"));
      } finally { inquirySubmit.disabled = false; }
      return;
    }
    const review = target.closest("[data-egid-review]");
    const licenseReview = target.closest("[data-egid-license-review]");
    const coordinateReview = target.closest("[data-egid-coordinate-review]");
    const cadCalibrate = target.closest("[data-egid-cad-calibrate]");
    const cadReview = target.closest("[data-egid-cad-review]");
    const publish = target.closest("[data-egid-publish]");
    const updateInquiry = target.closest("[data-egid-iq-update]");
    if ((review || licenseReview || coordinateReview || cadCalibrate || cadReview || publish || updateInquiry) && configured()) {
      event.preventDefault(); event.stopPropagation(); event.stopImmediatePropagation();
      try {
        const ctx = await getContext(true);
        if (!ctx || !ctx.authenticated) { login(); return; }
        if (review) {
          if (!ctx.capabilities.review_assets) throw new Error("Review permission required.");
          const id = review.dataset.id;
          const notes = document.getElementById("egid-review-note-" + id)?.value || "";
          await client().reviewAsset({ asset: id, decision: review.dataset.egidReview, notes });
        } else if (licenseReview) {
          if (!ctx.capabilities.review_assets) throw new Error("Licence review permission required.");
          const id = licenseReview.dataset.id;
          const decision = document.getElementById("egid-license-decision-" + id)?.value;
          const expiry_date = document.getElementById("egid-license-expiry-" + id)?.value || null;
          await client().reviewAssetLicense({ asset: id, decision, expiry_date });
        } else if (coordinateReview) {
          if (!ctx.capabilities.review_assets) throw new Error("Coordinate review permission required.");
          const id = coordinateReview.dataset.id;
          const decision = coordinateReview.dataset.egidCoordinateReview;
          const latitude = document.getElementById("egid-lat-" + id)?.value || null;
          const longitude = document.getElementById("egid-lng-" + id)?.value || null;
          const source = document.getElementById("egid-coordinate-source-" + id)?.value || null;
          await client().reviewAssetCoordinates({ asset: id, decision, latitude, longitude, source });
        } else if (cadCalibrate) {
          if (!ctx.capabilities.review_assets) throw new Error("CAD calibration permission required.");
          const id = cadCalibrate.dataset.id;
          const controls = (document.getElementById("egid-cad-controls-" + id)?.value || "").trim();
          const vertices = (document.getElementById("egid-cad-vertices-" + id)?.value || "").trim();
          if (!controls || !vertices) throw new Error(tr("أدخل رؤوس القطعة وأزواج نقاط التحكم المساحية أولاً.","Enter parcel vertices and survey control point pairs first."));
          let corners;
          try { corners = window.EGIDPlot.readPoints(vertices).shapes[0]; } catch (error) { throw new Error(window.EGIDPlot.problem(error, tr("ar", "en"))); }
          await client().calculateAssetCadCalibration({
            asset_name: id,
            source_crs: document.getElementById("egid-cad-source-crs-" + id)?.value || "",
            target_crs: document.getElementById("egid-cad-target-crs-" + id)?.value || "",
            source_units: document.getElementById("egid-cad-units-" + id)?.value || "",
            control_points_json: JSON.stringify(window.EGIDPlot.readControls(controls)),
            vertices_json: JSON.stringify(corners)
          });
          notify(tr("تم حساب المعايرة. النتيجة معلقة لمراجعة الحدود ولا تُنشر تلقائيًا.","Calibration calculated. Boundary review is pending; nothing was auto-published."));
          await mountAdmin();
          return;
        } else if (cadReview) {
          if (!ctx.capabilities.review_assets) throw new Error("CAD boundary review permission required.");
          const id = cadReview.dataset.id;
          const note = document.getElementById("egid-cad-review-note-" + id)?.value || "";
          await client().reviewAssetCadBoundary({ asset_name: id, decision: cadReview.dataset.egidCadReview, note });
          notify(tr("تم حفظ قرار مراجعة الحدود. النشر يظل خطوة مستقلة.","Boundary review decision saved. Publication remains a separate step."));
          await mountAdmin();
          return;
        } else if (publish) {
          if (!ctx.capabilities.review_assets) throw new Error("Publish permission required.");
          await client().publishAsset({ asset: publish.dataset.id });
        } else {
          if (!ctx.capabilities.manage_inquiries) throw new Error("Inquiry management permission required.");
          const id = updateInquiry.dataset.id;
          const status = document.getElementById("egid-iq-status-" + id)?.value;
          const assigned_to = document.getElementById("egid-iq-assignee-" + id)?.value.trim() || "";
          await client().updateInquiry({ inquiry: id, status, assigned_to });
        }
        notify(tr("تم حفظ الإجراء على خادم EGID.","The action was saved on the EGID server."));
        const page = document.querySelector("#main .page:last-child");
        if (page) renderAdminPanel(page, await getContext(true));
      } catch (error) {
        notify(tr("لم يكتمل الإجراء: ","Action failed: ") + (error.message || "Request failed"));
      }
    }
  }, true);

let publishedServiceItems = [];

  async function loadPublishedServiceItems() {
    const response = await client().listPublishedServiceCatalog({ start: 0, page_length: 50 });
    publishedServiceItems = Array.isArray(response && response.items) ? response.items : [];
    return publishedServiceItems;
  }

  async function mountServiceCatalog() {
    const page = document.querySelector("#main .page:last-child");
    if (!page) return;
    let panel = page.querySelector("#egid-live-service-catalog");
    if (!panel) {
      panel = document.createElement("section");
      panel.id = "egid-live-service-catalog";
      page.insertBefore(panel, page.querySelector("#v23-form"));
    }
    panel.innerHTML = `<div class="card"><h3>${tr("كتالوج خدمات EGID المعتمد","Approved EGID service catalogue")}</h3><p class="note">${tr("جارٍ تحميل الخدمات المنشورة والمعتمدة...","Loading published and approved services...")}</p></div>`;
    try {
      const items = await loadPublishedServiceItems();
      if (!page.isConnected || !panel.isConnected) return;
      if (!items.length) {
        panel.remove();
        return;
      }
      panel.innerHTML = `<div class="card"><h3>${tr("كتالوج خدمات EGID المعتمد","Approved EGID service catalogue")}</h3><p class="note">${tr("المحتوى التالي مصدره سجل الخدمات في Frappe، ولا يعرض الأسعار أو المدد قبل اعتمادها.","This content comes from the Frappe service register. Prices and durations are not shown unless formally approved.")}</p></div><div class="group">${items.map(item => {
        const title = isArabic() ? (item.title_ar || item.title_en) : (item.title_en || item.title_ar);
        const description = isArabic() ? (item.description_ar || item.description_en) : (item.description_en || item.description_ar);
        const category = isArabic() ? (item.category_ar || item.category_en) : (item.category_en || item.category_ar);
        return `<div class="cell" data-go="svc" data-arg="${esc(item.service_code)}"><div style="flex:1;min-width:0"><b>${esc(title || item.service_code)}</b><div class="s">${esc(category || "")}</div><p class="note">${esc(description || "")}</p><small class="bdg">${esc(availability(item.availability_status))}</small></div><span class="chev">›</span></div>`;
      }).join("")}</div>`;
    } catch (error) {
      if (page.isConnected && panel.isConnected) panel.innerHTML = `<div class="card"><h3>${tr("تعذر تحميل كتالوج الخدمات","Could not load service catalogue")}</h3><p class="note">${esc(error.message || "Unavailable")}</p></div>`;
    }
  }

  async function mountServiceDetail(serviceCode) {
    const page = document.querySelector("#main .page:last-child");
    if (!page) return;
    const general = DATA.services.some((row) => row.id === serviceCode) ? page.innerHTML : "";
    page.innerHTML = `<div class="card"><p class="note">${tr("جارٍ تحميل تفاصيل الخدمة...","Loading service details...")}</p></div>`;
    try {
      let items = publishedServiceItems;
      if (!items.length) items = await loadPublishedServiceItems();
      if (!page.isConnected) return;
      const item = items.find(row => row.service_code === serviceCode);
      if (!item) {
        page.innerHTML = general || `<div class="card"><h3>${tr("الخدمة غير متاحة للنشر","Service is not available for publication")}</h3><p class="note">${tr("قد تكون الخدمة قيد الإعداد أو المراجعة أو متوقفة مؤقتًا.","The service may be in preparation, under review or temporarily paused.")}</p></div>`;
        return;
      }
      const title = isArabic() ? (item.title_ar || item.title_en) : (item.title_en || item.title_ar);
      const description = isArabic() ? (item.description_ar || item.description_en) : (item.description_en || item.description_ar);
      const deliverables = isArabic() ? (item.deliverables_ar || item.deliverables_en) : (item.deliverables_en || item.deliverables_ar);
      const limitations = isArabic() ? (item.limitations_ar || item.limitations_en) : (item.limitations_en || item.limitations_ar);
      page.innerHTML = `<div class="hdr">${esc(title || item.service_code)}</div><div class="card"><p>${esc(description || "")}</p><p class="note">${tr("حالة الإتاحة: ","Availability: ")}${esc(availability(item.availability_status))}</p></div><div class="card"><h3>${tr("المخرجات المتوقعة","Expected deliverables")}</h3><p>${esc(deliverables || tr("تحدد المخرجات بعد تأهيل الطلب واعتماد النطاق.","Deliverables are defined after qualification and scope approval."))}</p></div><div class="card"><h3>${tr("حدود الخدمة","Service limitations")}</h3><p>${esc(limitations)}</p></div><button class="btn" type="button" data-egid-request-service="${esc(item.name)}" data-title="${esc(title || item.service_code)}">${tr("طلب هذه الخدمة","Request this service")}</button>`;
    } catch (error) {
      if (page.isConnected) page.innerHTML = `<div class="card"><p class="note">${tr("تعذر تحميل تفاصيل الخدمة: ","Could not load service details: ")}${esc(error.message || "Unavailable")}</p></div>`;
    }
  }


  // Route protected actions through the real Frappe session in live mode.
  if (typeof window.render === "function") {
    const originalRender = window.render;
    window.render = function (name, arg, push) {
      originalRender(name, arg, push);
      if (name === "admin" && configured()) mountAdmin();
      if (name === "services" && configured()) mountServiceCatalog();
      if (name === "svc" && configured()) mountServiceDetail(arg);
    };
  }
  if (typeof window.go === "function") {
    const originalGo = window.go;
    window.go = function (name, arg, push) {
      if (name === "admin" && configured()) {
        window.render("admin", arg, push);
        if (typeof window.chrome === "function") window.chrome();
        return;
      }
      return originalGo(name, arg, push);
    };
  }

  window.EGIDFrappeWorkflows = Object.freeze({
    getContext,
    refreshPublishedAssets,
    submitAsset: (payload) => client().submitIndustrialAsset(payload),
    submitInquiry: (payload) => client().submitAssetInquiry(payload),
    reviewAsset: (payload) => client().reviewAsset(payload),
    reviewAssetLicense: (payload) => client().reviewAssetLicense(payload),
    publishAsset: (payload) => client().publishAsset(payload),
    listReviewQueue: (filters) => client().listReviewQueue(filters),
    listInquiries: (filters) => client().listInquiries(filters),
    updateInquiry: (payload) => client().updateInquiry(payload)
  });

  if (configured()) {
    getContext(false).catch(() => {});
    refreshPublishedAssets().catch((error) => {
      window.EGID_REMOTE_ASSETS = [];
      window.EGID_REMOTE_ASSETS_LOADED = true;
      console.warn("EGID live catalogue unavailable:", error.message || error);
    });
  }
})(window, document);

/* EGID live customer journey.
 * Connects the approved interface to the signed-in customer's own Frappe records.
 * With a server configured, nothing on these screens is saved only in the browser:
 * every action either reaches an authorized API or says that nothing was sent.
 */
(function (window, document) {
  "use strict";
  if (!String(window.EGID_API_BASE || "").trim() || !window.EGIDFrappeClient) return;

  const api = window.EGIDFrappeClient.create({ basePath: "/", timeoutMs: 20000 });
  const ar = () => (document.documentElement.lang || "ar").startsWith("ar");
  const tr = (arabic, english) => ar() ? arabic : english;
  const esc = (value) => String(value == null ? "" : value).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[c]));
  const value = (id) => (document.getElementById(id)?.value || "").trim();
  // Dates and time ranges keep their order inside Arabic text.
  const ltr = (text) => `<bdi>${esc(text)}</bdi>`;
  const day = (text) => text ? String(text).slice(0, 10) : "—";
  const minute = (text) => text ? String(text).slice(0, 16) : "—";

  const LABELS = {
    "Received": "تم الاستلام", "Under Review": "تحت المراجعة", "Contacting": "جارٍ التواصل",
    "Qualified": "مؤهل", "Assigned": "تم الإسناد", "In Progress": "قيد التنفيذ",
    "Completed": "مكتمل", "Closed": "مغلق", "Rejected": "غير مقبول", "Requested": "موعد مطلوب",
    "Confirmed": "موعد مؤكد", "Not Requested": "لم يُطلب موعد", "Cancelled": "ملغي", "Excluded": "مستبعد",
    "Not Started": "لم يبدأ", "Blocked": "متوقف", "Deferred": "مؤجل", "Archived": "مؤرشف",
    "Rescheduled": "أعيدت الجدولة", "Awaiting Payment Review": "بانتظار مراجعة الدفع",
    "Awaiting Reference": "بانتظار مرجع التحويل",
    "Opportunity": "الفرصة", "Pre-Feasibility": "الجدوى المبدئية",
    "Site Selection": "اختيار الموقع", "Land / Facility Acquisition": "حيازة الأرض أو المنشأة",
    "Licensing": "التراخيص", "Design & Engineering": "التصميم والهندسة", "Financing": "التمويل",
    "Procurement": "المشتريات", "Construction & Installation": "الإنشاء والتركيب",
    "Pre-Operation": "ما قبل التشغيل", "Operation": "التشغيل", "Expansion": "التوسع",
    "On Hold": "موقوف مؤقتًا", "Active": "نشط", "Draft": "مسودة", "Approved": "معتمد",
    "Service Request": "طلب خدمة", "Consultation": "استشارة", "Industrial Opportunity": "فرصة صناعية / وساطة",
    "Product Quotation": "طلب عرض سعر", "Complaint": "شكوى", "Expert or Supplier Application": "طلب انضمام خبير أو مورد", "Personal Data Request": "طلب يخص البيانات الشخصية", "Partnership or Investment": "شراكة أو استثمار",
    "Contract Manufacturing": "تصنيع لدى الغير", "Supply Request": "طلب توريد",
    "Inquiry": "استفسار", "Viewing": "معاينة", "Deal": "بدء صفقة", "Flexible": "أي فترة مناسبة", "New": "جديد", "Contacted": "تم التواصل",
    "Scheduled": "مجدولة", "No Show": "لم يتم الحضور", "Owner or Lessor": "المالك أو المؤجر", "Buyer or Lessee": "المشتري أو المستأجر", "Both Parties": "الطرفان",
    "Tax Added to Commission": "تُضاف إلى العمولة", "Tax Included in Commission": "داخلة في العمولة", "To Be Confirmed by Accountant": "يؤكدها المحاسب", "In Stock": "متوفر", "Made to Order": "يُصنع عند الطلب", "Out of Stock": "غير متوفر حاليًا",
    "Waiting for Client": "بانتظارك", "External Party": "جهة خارجية", "Missing Document": "مستند ناقص", "Technical": "سبب فني",
    "Financial": "سبب مالي", "Management Decision": "قرار إداري", "Scope Change": "تغيير في النطاق",
    "Client": "العميل", "Government Authority": "جهة حكومية", "EGID": "EGID",
    "Online": "عن بُعد", "In Person": "حضوريًا", "Phone": "هاتفيًا", "Proposed": "موعد مقترح",
    "Feasibility": "دراسة الجدوى", "Engineering": "الهندسة", "Construction": "الإنشاءات", "Production Lines": "خطوط الإنتاج", "Legal": "الشؤون القانونية",
    "Accounting & Tax": "المحاسبة والضرائب", "Finance": "التمويل", "Logistics": "اللوجستيات", "Marketing & Export": "التسويق والتصدير", "Operations": "التشغيل",
    "Unpaid": "غير مدفوع", "Partially Paid": "مدفوع جزئيًا", "Paid": "مدفوع", "Not Required": "غير مطلوب"
  };
  const label = (text) => ar() ? (LABELS[text] || text || "—") : (text || "—");

  // Sample records belong to the static preview and must not look like account data.
  function clearSampleState() {
    Object.assign(state, {
      deals: [], activeDealId: null, wsItems: [], bookings: [], invoices: [], provisional: [],
      audit: [], notifications: [], customAssets: [], compareIds: [], prjIdx: 0, dealIdx: ((examples("Deal")[0] || {}).stage || 1) - 1,
      stageTasks: {}, stageNotes: {}, wsTab: "req", role: "guest", email: ""
    });
    DATA.assets.length = 0;
    DATA.finance.length = 0;
    if (typeof updateBellBadge === "function") updateBellBadge();
    chrome();
  }

  // RC1's examples, kept on the server so staff can edit or remove them. Every one is labelled as an example.
  const TYPE_AR = { "Industrial Land": "أرض", Factory: "مصنع", Warehouse: "مخزن", Workshop: "ورشة", "Full Project": "مشروع كامل" };
  const SUPPLY = { Machinery: "machinery", "Raw Materials": "materials", Packaging: "packaging", Utilities: "utilities" };
  const EXAMPLES = ((window.EGID_SITE_CONTENT || {}).examples || []).map((row) => ({
    ...row, title_ar: `🧪 مثال: ${row.title_ar}`, title_en: `🧪 Example: ${row.title_en}`
  }));
  const LISTS = (window.EGID_SITE_CONTENT || {}).classification || [];
  const listed = (kind) => LISTS.filter((item) => item.kind === kind);
  const title = (item) => ar() ? item.title_ar : item.title_en;
  const placeOf = (city) => {
    const row = listed("Industrial City").find((item) => item.title_ar === city);
    return LISTS.find((item) => item.name === (row || {}).governorate) || { title_ar: "—", title_en: "—" };
  };
  const examples = (kind) => EXAMPLES.filter((row) => row.kind === kind);
  window.EGID_EXAMPLE_ASSETS = examples("Opportunity").map((row) => ({
    id: row.name, example: true, name: row.title_ar, nameEn: row.title_en,
    gov: placeOf(row.place_ar).title_ar, govEn: placeOf(row.place_ar).title_en,
    city: row.place_ar, cityEn: row.place_en, sector: row.sector_ar, sectorEn: row.sector_en,
    type: TYPE_AR[row.category] || "", typeEn: row.category, op: { Sale: "بيع", Lease: "إيجار" }[row.operation] || "", opEn: row.operation,
    struct: { Steel: "جمالون", Concrete: "خرساني" }[row.structure] || "", structEn: row.structure,
    area: `${Number(row.area_sqm).toLocaleString()} م²`, areaNum: row.area_sqm, power: `${row.power_kva} ك.ف.أ`, powerNum: row.power_kva,
    get price() { return ar() ? row.terms_ar : row.terms_en; }, license: "مثال توضيحي", licenseEn: "Illustrative example",
    verificationStage: row.stage, desc: row.details_ar, descEn: row.details_en
  }));
  window.EGID_EXAMPLE_SUPPLIERS = examples("Supplier").map((row) => ({
    id: row.name, cat: SUPPLY[row.category], ar: row.title_ar, en: row.title_en, specAr: row.details_ar, specEn: row.details_en,
    originAr: row.place_ar, originEn: row.place_en, moqAr: row.terms_ar, moqEn: row.terms_en
  }));
  function setRooms() {
    DATA.rooms = Object.fromEntries(examples("Room").map((row) => [row.name, {
      title: row.title_ar, titleEn: row.title_en,
      members: (ar() ? row.details_ar : row.details_en).split("\n").filter(Boolean).map((line) => {
        const [name, badge] = line.split("|");
        return { name: name.trim(), badge: (badge || "").trim() };
      })
    }]));
  }
  const exampleAsset = (id) => window.EGID_EXAMPLE_ASSETS.find((row) => row.id === id);

  let context = null;
  let overview = null;
  let overviewRequest = null;

  async function loadContext() {
    context = await api.getContext();
    // The local role only selects labels; every permission is decided by the server.
    state.role = context.authenticated ? "investor" : "guest";
    state.email = context.authenticated ? context.user : "";
    const links = document.getElementById("egid-portal-links");
    // Staff keep working on a closed section, so show it again once we know who is here.
    if (context.capabilities.edit_site_content && ((window.EGID_SITE_CONTENT || {}).closed || []).length) window.rerender();
    if (links) {
      const register = links.querySelector('a[href="/egid-register"]');
      if (register) register.hidden = context.authenticated;
      document.querySelectorAll('.egid-home-links a[href="/egid-register"]').forEach((link) => { link.hidden = context.authenticated; });
    }
    loadNotices().catch(() => {});
    return context;
  }
  const isClient = () => Boolean(context && context.capabilities && context.capabilities.view_own_portal);
  const isCompany = () => Boolean(context && context.capabilities && context.capabilities.view_company_portal);

  function loadOverview(force) {
    if (force) { overview = null; overviewRequest = null; }
    if (!overviewRequest) {
      const sessions = api.getMySessions().then((data) => data.items).catch(() => null);
      overviewRequest = api.getMyPortalOverview().then(async (data) => (overview = { ...data, sessions: await sessions })).catch((error) => {
        overviewRequest = null;
        throw error;
      });
    }
    return overviewRequest;
  }

  const hide = (node) => { if (node) node.style.setProperty("display", "none", "important"); };

  const signInPanel = () => `<div class="card"><h3>🔐 ${tr("سجّل الدخول لعرض بياناتك", "Sign in to see your records")}</h3>
    <p class="note">${tr("طلباتك ومشروعاتك محفوظة في حسابك على خادم EGID.", "Your requests and projects are stored in your EGID account.")}</p>
    <a class="btn" href="/login?redirect-to=%2F" style="display:block;text-align:center;text-decoration:none">${tr("تسجيل الدخول", "Sign in")}</a>
    <a class="btn sec" href="/egid-register" style="display:block;text-align:center;text-decoration:none">${tr("طلب تسجيل حساب", "Apply for an account")}</a></div>`;
  const staffPanel = () => `<div class="card"><h3>${tr("حساب تشغيل", "Staff account")}</h3>
    <p class="note">${tr("شاشة العميل تعرض بيانات حسابات العملاء فقط. استخدم مكتب EGID لإدارة العمل.", "This screen shows client accounts only. Use the EGID desk to manage work.")}</p>
    <a class="btn" href="/app" style="display:block;text-align:center;text-decoration:none">${tr("فتح مكتب EGID", "Open EGID desk")}</a></div>`;
  const empty = (text) => `<div class="cell"><small style="color:var(--sec)">${text}</small></div>`;

  function requestRow(row) {
    const money = row.financial_summary;
    return `<div class="cell" data-egid-fixed style="display:block;padding:12px">
      <div style="display:flex;justify-content:space-between;gap:8px;align-items:center"><b>${esc(row.subject)}</b><span class="chip" style="font-size:12.5px">${esc(label(row.status))}</span></div>
      <small style="display:block;color:var(--sec);margin-top:3px">${esc(row.name)} · ${esc(label(row.request_type))} · ${esc(day(row.creation))}</small>
      ${row.project_reference ? `<small style="display:block;color:var(--gold);margin-top:2px">${tr("المشروع: ", "Project: ")}${esc(row.project_reference)}</small>` : ""}
      ${row.requested_consultation_datetime ? `<small style="display:block;color:var(--sec);margin-top:2px">📅 ${esc(minute(row.requested_consultation_datetime))} · ${esc(label(row.consultation_appointment_status))}</small>` : ""}
      ${row.can_message === false ? "" : `<button class="btn sec" type="button" data-egid-messages="${esc(row.name)}" style="margin:8px 0 0;padding:8px 12px;font-size:14px">💬 ${tr("الرسائل", "Messages")}</button>`}
      ${money && money.fee_amount ? `<small style="display:block;color:var(--sec);margin-top:2px">💳 ${tr("الرسوم", "Fee")} ${esc(money.fee_amount)} ${esc(money.currency)} · ${tr("المتبقي", "Remaining")} ${esc(money.remaining_balance)} · ${esc(label(money.payment_state))}</small>` : ""}
    </div>`;
  }
  function projectRow(project) {
    const milestones = project.milestones || [];
    const done = milestones.filter((item) => item.status === "Completed").length;
    const stopNote = (stop) => `<div data-egid-stop style="margin-top:6px;padding:8px 10px;border-radius:10px;border:1px solid var(--gold);font-size:13.5px">
      <b>⏸ ${stop.step_code ? tr("خطوة متوقفة", "Step stopped") : tr("المشروع متوقف", "Project stopped")}: ${esc(label(stop.cause))}</b>
      <div style="color:var(--sec);margin-top:2px">${tr("الجهة المسؤولة", "Responsible party")}: ${esc(label(stop.responsible_party))} · ${tr("موعد المتابعة", "Review date")}: ${esc(day(stop.review_date))}</div>
      ${stop.required_action ? `<div style="margin-top:3px">${tr("المطلوب منك", "Needed from you")}: ${esc(stop.required_action)}</div>` : ""}</div>`;
    // The current step is the started one, or the first that is not finished.
    const current = milestones.find((item) => ["In Progress", "Blocked"].includes(item.status)) || milestones.find((item) => item.status === "Not Started");
    const stops = project.stops || [];
    const cost = (number) => `${ltr(Number(number).toLocaleString())} ${esc(project.currency)}`;
    const small = (text) => `<small style="display:block;color:var(--sec);margin-inline-start:16px">${text}</small>`;
    const schedule = (item) => {
      const start = item.started_on || item.planned_start;
      return (start || item.target_date || item.completed_on ? small([
        start && `${item.started_on ? tr("بدأت", "Started") : tr("البداية المخططة", "Planned start")} ${ltr(day(start))}`,
        item.completed_on ? `${tr("اكتملت", "Completed")} ${ltr(day(item.completed_on))}` : item.target_date && `${tr("المستهدف", "Target")} ${ltr(day(item.target_date))}`
      ].filter(Boolean).join(" · ")) : "")
        + (item.planned_cost || item.actual_cost ? small([item.planned_cost && `${tr("التكلفة المخططة", "Planned cost")} ${cost(item.planned_cost)}`,
          item.actual_cost && `${tr("الفعلية", "Actual")} ${cost(item.actual_cost)}`].filter(Boolean).join(" · ")) : "")
        + (item.delay_reason ? small(`<span style="color:var(--gold)">⏱ ${tr("سبب التأخير", "Delay reason")}:</span> ${esc(item.delay_reason)}`) : "");
    };
    return `<div class="cell" data-egid-fixed style="display:block;padding:12px">
      <div style="display:flex;justify-content:space-between;gap:8px;align-items:center"><b>${esc(project.project_title || project.name)}</b><span class="chip" style="font-size:12.5px">${esc(label(project.project_status))}</span></div>
      <small style="display:block;color:var(--sec);margin-top:3px">${esc(project.name)} · ${tr("المرحلة", "Stage")}: ${esc(label(project.project_stage))}</small>
      ${stops.filter((stop) => !stop.step_code).map(stopNote).join("")}
      ${milestones.length ? `<small style="display:block;color:var(--gold);margin-top:4px">${tr("المراحل المكتملة", "Completed milestones")}: ${done}/${milestones.length}</small>` : ""}
      ${milestones.length > 1 ? stepFilter(done, milestones.length, Boolean(current)) : ""}
      ${milestones.length ? `<ol class="egid-line">` : ""}${milestones.map((item) => `<li class="${item.status === "Completed" ? "done" : item === current ? "now" : ""}"><div style="display:flex;justify-content:space-between;gap:8px"><span>${esc(ar() ? item.milestone_title : (item.title_en || item.milestone_title))}</span><span style="color:var(--sec)">${esc(label(item.status))}</span></div>${schedule(item)}${stops.filter((stop) => stop.step_code && stop.step_code === item.step_code).map(stopNote).join("")}</li>`).join("")}${milestones.length ? "</ol>" : ""}
    </div>`;
  }
  const stepFilter = (done, total, current) => `<div class="egid-choice egid-step-filter no-print" role="group" aria-label="${tr("عرض المراحل", "Show the steps")}">${[
    ["all", tr("الكل", "All"), total], ["done", tr("تم إنجازه", "Finished"), done], ["now", tr("الحالية", "Current"), current ? 1 : 0], ["next", tr("القادمة", "Next"), total - done - (current ? 1 : 0)]
  ].map(([name, text, count]) => `<button type="button" data-egid-show-steps="${name}" aria-pressed="${name === "all"}"${count ? "" : " disabled"}>${text} ${ltr(count)}</button>`).join("")}</div>`;
  document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-egid-show-steps]");
    if (!button) return;
    const group = button.parentElement;
    group.querySelectorAll("button").forEach((node) => node.setAttribute("aria-pressed", String(node === button)));
    group.nextElementSibling.dataset.show = button.dataset.egidShowSteps;
  });
  const section = (title, rows, none) =>
    `<div class="hdr">${title}</div><div class="group">${rows.length ? rows.join("") : empty(none)}</div>`;
  const projectsSection = (data) => section(tr("مشروعاتي", "My projects"), data.projects.map(projectRow),
    tr("لا توجد مشروعات بعد. يفتح فريق EGID المشروع بعد تأهيل طلبك.", "No projects yet. EGID opens a project once your request is qualified."));
  const requestsSection = (data, filter) => section(tr("طلباتي", "My requests"),
    data.requests.filter(filter || (() => true)).map(requestRow), tr("لا توجد طلبات بعد", "No requests yet"));

  // Colleagues' records appear only after the EGID manager and owner both approve. View only.
  const sharedSection = (data) => {
    const shared = data.shared || { requests: [], projects: [] };
    const from = (row) => `<small style="display:block;color:var(--gold);padding:0 12px 10px">👥 ${esc(row.colleague)}</small>`;
    const rows = [...shared.requests.map((row) => requestRow(row) + from(row)), ...shared.projects.map((row) => projectRow(row) + from(row))];
    return rows.length ? `<div id="egid-shared-records">${section(tr("مشترك معك من زملائك", "Shared by colleagues"), rows, "")}</div>` : "";
  };

  const newRequestButton = (type, text) =>
    `<button class="btn" type="button" data-egid-new-request="${type}">${text}</button>`;
  const STATUS_ORDER = ["Received", "Under Review", "Contacting", "Qualified", "Assigned", "In Progress", "Completed"];
  const progress = (step, total) => `<div class="v9-bar"><i style="width:${Math.max(4, Math.round(step / total * 100))}%"></i></div>`;
  function requestCard(row) {
    const step = STATUS_ORDER.indexOf(row.status) + 1;
    return `<div class="card" data-egid-fixed style="padding:4px 4px 12px">${requestRow(row)}
      <div style="padding:0 12px">${step ? `<small style="color:var(--sec)">${tr("المرحلة", "Stage")}: ${step}/${STATUS_ORDER.length}</small>${progress(step, STATUS_ORDER.length)}` : ""}
      ${row.request_type === "Product Quotation" ? "" : `<button class="pill" type="button" style="margin-top:8px" data-egid-again="${esc(row.name)}">🔄 ${tr("إعادة طلب", "Request again")}</button>`}
      ${row.status === "Received" ? `<button class="pill" type="button" style="margin-top:8px" data-egid-edit="${esc(row.name)}">✎ ${tr("تعديل الطلب", "Edit request")}</button> <button class="pill" type="button" style="margin-top:8px" data-egid-cancel="${esc(row.name)}">✕ ${tr("إلغاء الطلب", "Cancel request")}</button>` : ""}</div></div>`;
  }
  const exampleRequests = () => examples("Request").map((row) => `<div class="card" data-egid-fixed>
    <div style="display:flex;justify-content:space-between;gap:6px"><h3>${esc(ar() ? row.title_ar : row.title_en)}</h3><span class="bdg" style="margin:0">${esc(ar() ? row.terms_ar : row.terms_en)}</span></div>
    <p>${tr("المرحلة المرتبطة", "Linked stage")}: ${row.stage}/14</p>${progress(row.stage, 14)}</div>`).join("");
  const WS_TABS = [
    ["req", "طلباتي", "Requests", () => true],
    ["prj", "مشاريعي", "Projects"],
    ["bk", "حجوزاتي", "Bookings", (row) => row.requested_consultation_datetime],
    ["iq", "استفساراتي", "Inquiries", (row) => row.request_type === "Industrial Opportunity"]
  ];
  // Requests about a real asset, and the viewings that EGID arranged for this customer.
  const inquiryCard = (row) => `<div class="card"><h3>${esc(row.subject)}</h3><span class="bdg">${esc(label(row.status))}</span>
    <p class="note">${esc(label(row.inquiry_kind))} · ${esc(row.name)} · ${esc(row.asset)}</p>
    ${row.preferred_date ? `<p class="note">${tr("الموعد المفضل: ", "Preferred time: ")}${ltr(day(row.preferred_date))} · ${ltr(label(row.preferred_contact_window))}</p>` : ""}</div>`;
  const viewingCard = (row) => `<div class="card"><h3>${tr("معاينة", "Viewing")} ${esc(row.industrial_asset)}</h3><span class="bdg">${esc(label(row.status))}</span>
    <p class="note">${ltr(minute(row.scheduled_at))}</p>
    ${row.client_acknowledged_on ? `<p class="note">${tr("أكدت حضور المعاينة: ", "You confirmed this viewing: ")}${ltr(minute(row.client_acknowledged_on))}</p>`
      : row.status === "Completed" ? `<button class="btn sec" type="button" data-egid-acknowledge="${esc(row.name)}">${tr("أؤكد أنني عاينت هذا الأصل من خلال EGID", "I confirm that I viewed this asset through EGID")}</button>` : ""}</div>`;
  const mandateCard = (row) => `<div class="card"><h3>${tr("تفويض وساطة", "Brokerage mandate")} ${esc(row.industrial_asset)}</h3><span class="bdg">${esc(label(row.status))}</span>
    <p class="note">${tr("العمولة: ", "Commission: ")}${ltr(row.commission_value + (row.commission_basis === "Percentage" ? "%" : " " + row.currency))}
      ${row.commission_payer ? ` · ${tr("يدفعها: ", "Paid by: ")}${esc(label(row.commission_payer))}` : ""}</p>
    ${row.commission_tax_treatment ? `<p class="note">${tr("الضريبة: ", "Tax: ")}${esc(label(row.commission_tax_treatment))}</p>` : ""}
    <p class="note">${row.start_date ? `${tr("من ", "From ")}${ltr(day(row.start_date))} ` : ""}${row.end_date ? `${tr("إلى ", "to ")}${ltr(day(row.end_date))}` : ""}
      ${row.protection_period_months ? ` · ${tr("مدة الحماية بالشهور: ", "Protection months: ")}${esc(row.protection_period_months)}` : ""}</p></div>`;
  const assetCards = (data) => (data.mandates || []).map(mandateCard).join("") + (data.inquiries || []).map(inquiryCard).join("") + (data.viewings || []).map(viewingCard).join("");
  // Sessions with experts. The place or link comes from the server only after confirmation and full payment.
  const STARS = (rating) => `<span aria-label="${esc(rating)}/5">${"★".repeat(Math.round(rating))}${"☆".repeat(5 - Math.round(rating))}</span>`;
  const sessionCard = (row) => `<div class="card" data-egid-fixed><h3>${row.expert_ar ? esc(tr(row.expert_ar, row.expert_en)) : tr("جلسة مع خبير", "Expert session")}</h3><span class="bdg">${esc(label(row.session_status))}</span>
    <p class="note">${esc(row.service_request)}${row.scheduled_start ? ` · ${ltr(minute(row.scheduled_start))}` : ""}${row.session_mode ? ` · ${esc(label(row.session_mode))}` : ""}</p>
    ${!row.expert_ar && row.asked_ar ? `<p>${tr("الخبير الذي اخترته: ", "The expert you chose: ")}<b>${esc(tr(row.asked_ar, row.asked_en))}</b></p>` : ""}
    ${!row.expert_ar && row.session_status === "Requested" ? `<p class="note">${tr("يحدد فريق EGID الخبير والموعد ثم يظهران هنا.", "EGID assigns the expert and the time, then they appear here.")}</p>` : ""}
    ${row.location ? `<p class="note">📍 ${esc(row.location)}</p>` : ""}
    ${/^https:\/\//.test(row.meeting_url || "") ? `<a class="btn sec" href="${esc(row.meeting_url)}" target="_blank" rel="noopener noreferrer" style="display:block;text-align:center;text-decoration:none">${tr("رابط الجلسة", "Session link")}</a>` : ""}
    ${["Confirmed", "Rescheduled"].includes(row.session_status) && !row.location && !row.meeting_url ? `<p class="note">${tr("يظهر مكان الجلسة أو رابطها هنا بعد اكتمال السداد وتسجيله.", "The place or link appears here once payment is complete and recorded.")}</p>` : ""}
    ${row.can_rate ? `<button class="btn sec" type="button" data-egid-rate="${esc(row.name)}">⭐ ${tr("قيّم الجلسة", "Rate this session")}</button>` : row.rated ? `<p class="note">${tr("شكرًا، وصل تقييمك.", "Thank you, we received your rating.")}</p>` : ""}</div>`;
  const sessionCards = (data) => data.sessions ? data.sessions.map(sessionCard).join("")
    : `<div class="card"><p class="note">${tr("تعذر تحميل جلسات الخبراء. أعد فتح الصفحة.", "Could not load expert sessions. Open the page again.")}</p></div>`;
  function openRating(name) {
    showSheet(tr("تقييم الجلسة", "Rate this session"), `<div data-egid-fixed>
      <label class="note" for="egid-rate-value">${tr("التقييم من 1 إلى 5", "Rating from 1 to 5")}</label>
      <select id="egid-rate-value">${[5, 4, 3, 2, 1].map((n) => `<option value="${n}">${"★".repeat(n)} ${n}</option>`).join("")}</select>
      <textarea id="egid-rate-comment" rows="3" maxlength="1000" style="margin:8px 0;border-radius:12px;border:1px solid var(--line);background:var(--card);color:inherit;padding:10px 12px;font:inherit;width:100%" aria-label="${tr("تعليقك (اختياري)", "Your comment (optional)")}" placeholder="${tr("تعليقك (اختياري)", "Your comment (optional)")}"></textarea>
      <p class="note">${tr("يراجع فريق EGID التقييم قبل ظهوره، ويظهر من غير اسمك.", "EGID reviews the rating before it appears, and it appears without your name.")}</p>
      <button class="btn" type="button" data-egid-rate-send="${esc(name)}">${tr("إرسال التقييم", "Send rating")}</button></div>`);
  }
  async function sendRating(button) {
    button.disabled = true;
    try {
      await api.rateSession({ session: button.dataset.egidRateSend, rating: value("egid-rate-value"), comment: value("egid-rate-comment") });
      closeAll();
      await loadOverview(true);
      window.rerender();
      toastM(tr("تم إرسال تقييمك.", "Your rating was sent."));
    } catch (error) { button.disabled = false; toastM(tr("لم يُرسل التقييم: ", "The rating was not sent: ") + esc(error.message)); }
  }

  // Approved experts whose public listing is on, then the labelled examples.
  let experts = [];
  const rateOf = (row) => row.hourly_rate ? `${ltr(Number(row.hourly_rate).toLocaleString())} ${esc(row.rate_currency)} / ${tr("ساعة", "hour")}` : tr("السعر عند الطلب", "Price on request");
  const localized = (row, field) => (ar() ? row[field] : row[field + "_en"]) || row[field] || row[field + "_en"] || "";
  const expertName = (row) => (ar() ? row.provider_name : row.name_en) || row.provider_name;
  const expertCell = (id, name, photo, line, rating) => `<button type="button" class="cell" data-egid-expert="${esc(id)}" style="display:flex;gap:12px;align-items:center;width:100%;text-align:start;background:none;color:inherit;font:inherit">
    ${photo ? `<img src="${esc(photo)}" alt="" loading="lazy" style="width:52px;height:52px;object-fit:cover;border-radius:50%;flex:none">` : '<span class="ico-badge">👤</span>'}
    <span style="flex:1;min-width:0"><b>${esc(name)}</b><small style="display:block;color:var(--sec);margin-top:3px">${line}</small>${rating || ""}</span><span class="chev">›</span></button>`;
  function mountExperts(page) {
    const box = document.createElement("section");
    box.id = "egid-experts";
    box.dataset.egidFixed = "";
    const samples = examples("Expert").map((row) => expertCell(row.name, title(row), "", esc(tr(row.sector_ar, row.sector_en)))).join("");
    const draw = (rows) => { box.innerHTML = `<div class="hdr">${tr("خبراء ومكاتب معتمدون", "Approved experts and offices")}</div><div class="group">${rows}${samples}</div>`; };
    draw(empty(tr("جارٍ تحميل الخبراء…", "Loading experts…")));
    page.insertBefore(box, page.querySelector(":scope > .v13-page-actions"));
    api.listExperts().then((data) => {
      experts = data.items;
      draw(experts.map((row) => expertCell(row.name, expertName(row), row.photo, `${esc(localized(row, "specialties") || label(row.service_category))} · ${rateOf(row)}`,
        row.rating ? `<small style="color:var(--gold)">${STARS(row.rating)} ${row.rating} (${row.rating_count})</small>` : "")).join("")
        || empty(tr("لا يوجد خبراء منشورون بعد. يظهر الخبير هنا بعد مراجعة EGID واعتماده.", "No published experts yet. An expert appears here after EGID reviews and approves them.")));
    }).catch((error) => draw(empty(`${tr("تعذر تحميل الخبراء.", "Could not load the experts.")} ${esc(error.message)}`)));
  }
  function openExpert(id) {
    const sample = examples("Expert").find((row) => row.name === id);
    const paragraph = (text) => text ? `<div class="card"><p class="note" style="white-space:pre-line">${esc(text)}</p></div>` : "";
    const fact = (name, text) => text ? `<div class="cell" style="display:flex;justify-content:space-between;gap:12px"><span style="color:var(--sec)">${name}</span><span style="text-align:end">${text}</span></div>` : "";
    if (sample) {
      showSheet(esc(title(sample)), `<div data-egid-fixed>${paragraph(tr(sample.details_ar, sample.details_en))}<div class="group">
        ${fact(tr("التخصص", "Specialty"), esc(tr(sample.sector_ar, sample.sector_en)))}${fact(tr("المدينة", "City"), esc(tr(sample.place_ar, sample.place_en)))}${fact(tr("سعر الساعة", "Hourly rate"), esc(tr(sample.terms_ar, sample.terms_en)))}</div>
        <p class="note">${tr("مثال توضيحي وليس خبيرًا حقيقيًا، فلا يمكن حجزه.", "An illustration, not a real expert, so it cannot be booked.")}</p></div>`);
      return;
    }
    const row = experts.find((item) => item.name === id);
    if (!row) return;
    const work = (item) => `<div class="cell" style="display:block"><b>${esc(tr(item.title_ar, item.title_en))}</b>${item.work_year ? ` <small style="color:var(--sec)">${esc(item.work_year)}</small>` : ""}
      <small style="display:block;color:var(--sec);white-space:pre-line">${esc(tr(item.details_ar, item.details_en) || "")}</small></div>`;
    showSheet(esc(expertName(row)), `<div data-egid-fixed>
      ${row.photo ? `<img src="${esc(row.photo)}" alt="" style="width:110px;height:110px;object-fit:cover;border-radius:50%;display:block;margin:0 auto 10px">` : ""}
      ${paragraph(localized(row, "profile_summary"))}
      <div class="group">${fact(tr("التخصص", "Specialty"), esc(localized(row, "specialties") || label(row.service_category)))}
        ${fact(tr("سنوات الخبرة", "Years of experience"), row.years_of_experience ? esc(row.years_of_experience) : "")}
        ${fact(tr("المدينة", "City"), esc(row.city || row.governorate || ""))}${fact(tr("سعر الساعة", "Hourly rate"), rateOf(row))}
        ${fact(tr("التقييم", "Rating"), row.rating ? `${STARS(row.rating)} ${row.rating} (${row.rating_count})` : tr("لا يوجد تقييم بعد", "No ratings yet"))}</div>
      ${row.works.length ? `<div class="hdr">${tr("الأعمال السابقة", "Previous work")}</div><div class="group">${row.works.map(work).join("")}</div>` : ""}
      ${row.reviews.length ? `<div class="hdr">${tr("آراء العملاء", "Client reviews")}</div><div class="group">${row.reviews.map((item) => `<div class="cell" style="display:block"><small style="color:var(--gold)">${STARS(item.rating)}</small> <small style="color:var(--sec)">${ltr(item.on)}</small><div style="white-space:pre-line">${esc(item.comment)}</div></div>`).join("")}</div>` : ""}
      <button class="btn" type="button" data-egid-book-expert="${esc(row.name)}">${tr("احجز استشارة مع الخبير", "Book a consultation")}</button></div>`);
  }
  function bookExpert(id) {
    const row = experts.find((item) => item.name === id);
    if (row) openRequest({ request_type: "Consultation", preferred_expert: row.name, subject: (tr("استشارة مع ", "Consultation with ") + expertName(row)).slice(0, 140) });
  }

  // Sections that the control center closed, and when each opens again.
  const SECTION_VIEWS = {
    "Opportunities": ["opps", "opp", "map"], "Services": ["services", "egidsvc", "svc"], "Consulting and Experts": ["consult"], "Company Store": ["store"],
    "Supply": ["supply"], "Licences": ["lic"], "Projects": ["projects", "egidstage", "stage"], "Workspace": ["workspace"], "Deal Room": ["deal"],
    "Rooms": ["rooms", "room"], "Feasibility Calculator": ["calc", "req_analyzer"], "Messages": ["comms"], "Export and Print": ["export"], "Directories and News": ["entities9", "news"]
  };
  const closing = (name) => ((window.EGID_SITE_CONTENT || {}).closed || []).find((row) => (!row.reopens_at || row.reopens_at > Date.now())
    && (row.section === "Whole Site" ? name !== "settings" : (SECTION_VIEWS[row.section] || []).includes(name)));
  function closedCard(row, staff) {
    const back = row.reopens_at ? new Date(row.reopens_at).toLocaleString(ar() ? "ar-EG" : "en-GB", { dateStyle: "medium", timeStyle: "short" }) : "";
    return `<div class="card" id="egid-closed" data-egid-fixed role="status"><h3>🛠️ ${tr("تحت الصيانة", "Under maintenance")}</h3>
      <p style="white-space:pre-line">${esc(tr(row.message_ar, row.message_en) || tr("نعمل على تحسين هذا القسم، وسيعود قريبًا.", "We are improving this section. It will be back soon."))}</p>
      ${back ? `<p class="note">${tr("موعد الرجوع: ", "Opens again: ")}<bdi>${esc(back)}</bdi></p>` : ""}
      ${staff ? `<p class="note">${tr("القسم مقفول أمام الزوار والعملاء. أنت تراه لأنك من فريق الإدارة.", "Visitors and clients see this section as closed. You can see it because you manage the site.")}</p>`
    : `<button class="btn sec" type="button" data-egid-new-request="Complaint">${tr("تقديم شكوى", "Send a complaint")}</button>`}</div>`;
  }

  async function acknowledgeViewing(button) {
    button.disabled = true;
    try {
      await api.acknowledgeViewing(button.dataset.egidAcknowledge);
      await loadOverview(true);
      go("workspace");
      toastM(tr("تم تسجيل التأكيد.", "Your confirmation was recorded."));
    } catch (error) {
      button.disabled = false;
      toastM(tr("لم يُسجل التأكيد: ", "Not recorded: ") + error.message);
    }
  }
  function cancelRequest(button) {
    showSheet(tr("إلغاء الطلب", "Cancel request"), `<p>${tr("سيُلغى الطلب ويبقى في سجلك.", "The request will be cancelled and stay in your history.")} ${esc(button.dataset.egidCancel)}</p>
      <button class="btn" type="button" data-egid-cancel-confirm="${esc(button.dataset.egidCancel)}">${tr("نعم، ألغِ الطلب", "Yes, cancel it")}</button>`);
  }
  // A request can be corrected until EGID starts its review.
  async function editRequest(name) {
    try {
      const row = await api.getMyServiceRequest(name);
      const field = (key, text, attributes) => `<label class="note" for="egid-ed-${key}">${text}</label><input id="egid-ed-${key}" style="width:100%" value="${esc(row[key] || "")}" ${attributes}>`;
      const choice = (key, text, options) => `<label class="note" for="egid-ed-${key}">${text}</label><select id="egid-ed-${key}" style="width:100%">${
        options.map(([id, shown]) => `<option value="${esc(id)}"${id === row[key] ? " selected" : ""}>${esc(shown)}</option>`).join("")}</select>`;
      showSheet(tr("تعديل الطلب", "Edit request"), `<div data-egid-fixed><p class="note"><bdi>${esc(row.name)}</bdi></p>
        ${field("subject", tr("عنوان الطلب", "Request title"), 'maxlength="140"')}
        ${field("contact_name", tr("الاسم الكامل", "Full name"), 'autocomplete="name" maxlength="140"')}
        ${field("company_name", tr("اسم المنشأة (اختياري)", "Company (optional)"), 'autocomplete="organization" maxlength="140"')}
        ${field("contact_phone", tr("رقم الهاتف", "Phone number"), 'type="tel" autocomplete="tel"')}
        ${field("contact_email", tr("البريد الإلكتروني", "Email"), 'type="email" autocomplete="email"')}
        ${choice("preferred_channel", tr("وسيلة التواصل", "Contact by"), [["Phone", tr("الهاتف", "Phone")], ["WhatsApp", tr("واتساب", "WhatsApp")], ["Email", tr("البريد", "Email")]])}
        ${choice("preferred_contact_window", tr("فترة التواصل المفضلة", "Preferred contact window"), [["Flexible", tr("أي فترة مناسبة", "Any window")], ...Object.values(WINDOWS).map((item) => [item, item])])}
        <label class="note" for="egid-ed-request_details">${tr("تفاصيل إضافية", "More details")}</label>
        <textarea id="egid-ed-request_details" rows="5" style="width:100%">${esc(row.request_details || "")}</textarea>
        <button class="btn" type="button" data-egid-edit-save="${esc(row.name)}">${tr("حفظ التعديل", "Save changes")}</button></div>`);
    } catch (error) { toastM(esc(error.message)); }
  }
  async function saveEdit(button) {
    const fields = ["subject", "contact_name", "company_name", "contact_phone", "contact_email", "preferred_channel", "preferred_contact_window", "request_details"];
    if (!value("egid-ed-subject") || !value("egid-ed-contact_name")) { toastM(tr("اكتب عنوان الطلب والاسم.", "Enter the request title and your name.")); return; }
    if (!value("egid-ed-contact_phone") && !value("egid-ed-contact_email")) { toastM(tr("اكتب رقم هاتف أو بريدًا إلكترونيًا.", "Enter a phone number or an email.")); return; }
    button.disabled = true;
    try {
      await api.updateServiceRequest(button.dataset.egidEditSave, Object.fromEntries(fields.map((key) => [key, value("egid-ed-" + key)])));
      closeAll();
      await loadOverview(true);
      window.rerender();
      toastM(tr("تم حفظ التعديل.", "Your changes were saved."));
    } catch (error) {
      button.disabled = false;
      toastM(tr("لم يُحفظ: ", "Not saved: ") + esc(error.message));
    }
  }

  async function confirmCancel(button) {
    button.disabled = true;
    try {
      await api.cancelServiceRequest(button.dataset.egidCancelConfirm);
      closeAll();
      await loadOverview(true);
      go("workspace");
      toastM(tr("تم إلغاء الطلب.", "The request was cancelled."));
    } catch (error) {
      button.disabled = false;
      toastM(tr("لم يُلغَ الطلب: ", "Not cancelled: ") + error.message);
    }
  }
  function workspacePanel(data) {
    const [key, , , filter] = WS_TABS.find(([id]) => id === state.wsTab) || WS_TABS[0];
    const rows = filter ? data.requests.filter(filter) : [];
    const none = `<div class="group">${empty(tr("لا يوجد شيء هنا بعد", "Nothing here yet"))}</div>`;
    return `<div class="chips">${WS_TABS.map(([id, a, e]) => `<span class="chip ${id === key ? "on" : ""}" data-wstab="${id}">${tr(a, e)}</span>`).join("")}</div>`
      + (key === "iq" ? assetCards(data) : key === "bk" ? sessionCards(data) : "")
      + (filter ? rows.map(requestCard).join("") || (key === "iq" && assetCards(data)) || (key === "bk" && data.sessions && data.sessions.length ? "" : none) + (data.requests.length ? "" : exampleRequests()) : "")
      + (filter && key !== "req" ? "" : projectsSection(data))
      + sharedSection(data) + newRequestButton("Service Request", tr("طلب خدمة جديد", "New service request"))
      + newRequestButton("Complaint", tr("تقديم شكوى", "Send a complaint"))
      + newRequestButton("Personal Data Request", tr("طلب يخص بياناتي الشخصية", "Request about my personal data"));
  }
  const PANELS = {
    projects: (data) => projectsSection(data) + sharedSection(data),
    workspace: workspacePanel,
    acc: (data) => `<button class="btn sec" type="button" data-egid-requirement>🎯 ${tr("احتياجي الاستثماري", "What I am looking for")}</button><button class="btn sec" type="button" data-egid-matches>📊 ${tr("الفرص المطابقة لاحتياجي", "Opportunities that match my needs")}</button>` + requestsSection(data) + projectsSection(data) + sharedSection(data),
    deal: (data) => requestsSection(data, (row) => row.request_type === "Industrial Opportunity")
      + newRequestButton("Industrial Opportunity", tr("طلب وساطة جديد", "New brokerage request")),
    fin: (data) => section(tr("الرسوم المعتمدة", "Approved fees"),
      data.requests.filter((row) => row.financial_summary && row.financial_summary.fee_amount).map(requestRow),
      tr("لا توجد رسوم معتمدة على حسابك.", "There are no approved fees on your account.")),
    hr: () => `<div class="card"><h3>${tr("التوظيف والموارد البشرية", "Recruitment and HR")}</h3><p class="note">${tr("أرسل احتياجك الوظيفي وسيتابعه فريق EGID.", "Send your staffing needs and the EGID team will follow up.")}</p></div>`
      + newRequestButton("Service Request", tr("طلب خدمة توظيف", "Request recruitment service"))
  };
  function roomsNotice() {
    return `<div class="card" id="egid-rooms-notice"><h3>${tr("القاعات غير مفعّلة بعد", "Rooms are not open yet")}</h3><p class="note">${tr("ستظهر القاعات هنا بعد اعتماد قواعد المشاركة والإشراف.", "Rooms will appear here once participation and moderation rules are approved.")}</p></div>`;
  }
  // These preview pages hold only sample content, so the live panel replaces it.
  const REPLACED = new Set(["workspace", "fin", "hr"]);

  // Company store: products published by EGID. Prices are quoted by the team, never shown or paid here.
  let store = { category: "", search: "", items: [], more: false };
  const both = (row, field) => row[`${field}_${ar() ? "ar" : "en"}`] || "";
  const claim = (known) => known || tr("غير مُتحقق منه", "Not verified");

  const demoBadge = (row) => row.is_demo ? ` <span class="chip" style="font-size:12.5px;padding:2px 9px;color:var(--gold)">${tr("تجريبي", "Demo")}</span>` : "";

  function productCard(row) {
    return `<button type="button" class="cell" data-egid-product="${esc(row.name)}" style="display:flex;gap:12px;align-items:center;width:100%;text-align:start;background:none;color:inherit;font:inherit">
      ${row.image ? `<img src="${esc(row.image)}" alt="" loading="lazy" style="width:56px;height:56px;object-fit:cover;border-radius:10px;flex:none">` : '<span class="ico-badge">🏭</span>'}
      <span style="flex:1;min-width:0"><b>${esc(both(row, "title"))}</b>${demoBadge(row)}<small style="display:block;color:var(--sec);margin-top:3px">${tr("التوفر", "Availability")}: ${esc(claim(row.stock_status && label(row.stock_status)))}</small></span><span class="chev">›</span></button>`;
  }

  async function loadStore(append) {
    const list = document.getElementById("egid-store-products");
    if (!list) return;
    const wanted = store;
    if (!append) list.innerHTML = empty(tr("جارٍ تحميل المنتجات…", "Loading products…"));
    try {
      const data = await api.listStoreProducts({ category: wanted.category, search: wanted.search, start: append ? wanted.items.length : 0 });
      if (!list.isConnected || wanted !== store) return;
      store.items = append ? store.items.concat(data.items) : data.items;
      store.more = data.has_more;
      document.querySelectorAll("#egid-store-categories [data-store-category]").forEach((node) => {
        const count = data.counts[node.dataset.storeCategory] || 0;
        node.querySelector("[data-store-count]").textContent = count || tr("قريباً", "Coming soon");
        node.setAttribute("aria-pressed", String(node.dataset.storeCategory === store.category));
        node.style.outline = node.dataset.storeCategory === store.category ? "2px solid var(--gold)" : "";
      });
      const none = store.category || store.search
        ? tr("لا توجد منتجات مطابقة.", "No matching products.")
        : tr("لا توجد منتجات منشورة بعد. يظهر المنتج هنا بعد مراجعة EGID للمورد والمواصفات.", "No published products yet. A product appears here once EGID has reviewed its supplier and specifications.");
      list.innerHTML = (store.items.map(productCard).join("") || empty(none))
        + (store.more ? `<button class="btn sec" type="button" data-egid-store-more>${tr("عرض المزيد", "Show more")}</button>` : "");
    } catch (error) {
      if (list.isConnected && wanted === store) list.innerHTML = empty(`${tr("تعذر تحميل المنتجات.", "Could not load the products.")} ${esc(error.message)}`);
    }
  }

  function mountStore(page) {
    store = { category: "", search: "", items: [], more: false };
    page.querySelectorAll("[data-store-category]").forEach((node) => {
      node.setAttribute("role", "button");
      node.tabIndex = 0;
      node.style.cursor = "pointer";
    });
    const box = document.createElement("section");
    box.innerHTML = `<div class="hdr">${tr("المنتجات", "Products")}</div>
      <input id="egid-store-search" class="srch-inline" type="text" inputmode="search" maxlength="80" style="width:100%;margin-bottom:10px" aria-label="${tr("بحث في المنتجات", "Search products")}" placeholder="${tr("بحث في المنتجات", "Search products")}" />
      <div class="group" id="egid-store-products" aria-live="polite"></div>
      <div class="card"><h3>${tr("لم تجد طلبك؟", "Did not find it?")}</h3><p class="note">${tr("اطلب لشركتك أو لنفسك. تتابع EGID الطلب والردود مع الشركة المناسبة.", "Ask for your company or for yourself. EGID follows the request and the replies with the right company.")}</p>
        ${ASKS.slice(0, 2).map(([type, ar, en]) => `<button class="btn sec" type="button" data-egid-new-request="${type}">${tr(ar, en)}</button>`).join("")}</div>`;
    page.insertBefore(box, page.querySelector(":scope > .v13-page-actions"));
    let timer;
    box.querySelector("input").addEventListener("input", (event) => {
      clearTimeout(timer);
      timer = setTimeout(() => { store = { ...store, search: event.target.value.trim(), items: [] }; loadStore(); }, 300);
    });
    loadStore();
  }

  function openProduct(name) {
    const row = store.items.find((item) => item.name === name);
    if (!row) return;
    const fact = (title, text) => `<div class="cell" style="display:flex;justify-content:space-between;gap:12px"><span style="color:var(--sec)">${title}</span><span style="text-align:end;white-space:pre-line">${esc(text)}</span></div>`;
    showSheet(esc(both(row, "title")), `${row.image ? `<img src="${esc(row.image)}" alt="" style="width:100%;max-height:240px;object-fit:cover;border-radius:14px">` : ""}
      ${row.is_demo ? `<div class="card"><p class="note" role="note">🧪 ${tr("منتج تجريبي للعرض فقط، وليس عرضًا حقيقيًا. أي طلب عليه يُسجَّل كطلب تجريبي.", "Demo product for illustration only, not a real offer. Any request for it is recorded as a trial request.")}</p></div>` : ""}
      <div class="card"><p class="note" style="white-space:pre-line">${esc(both(row, "description"))}</p></div>
      ${both(row, "specifications") ? `<div class="hdr">${tr("المواصفات", "Specifications")}</div><div class="card"><p class="note" style="white-space:pre-line">${esc(both(row, "specifications"))}</p></div>` : ""}
      <div class="group">
        ${fact(tr("التوفر", "Availability"), claim(row.stock_status && label(row.stock_status)))}
        ${fact(tr("مدة التوريد", "Lead time"), claim(row.lead_time_days && `${row.lead_time_days} ${tr("يوم", "days")}`))}
        ${fact(tr("الضمان", "Warranty"), claim(row.warranty_months && `${row.warranty_months} ${tr("شهر", "months")}`))}
        ${fact(tr("الشهادات", "Certifications"), claim(row.certifications))}
        ${fact(tr("السعر", "Price"), tr("بعرض سعر من EGID", "Quoted by EGID"))}
        ${row.is_demo ? "" : fact(tr("آخر مراجعة", "Last reviewed"), day(row.last_verified_on))}
      </div>
      <button class="btn" type="button" data-egid-quote="${esc(row.name)}">${tr("اطلب عرض سعر", "Request a quotation")}</button>`);
  }

  function requestQuote(name) {
    const row = store.items.find((item) => item.name === name);
    if (row) openRequest({ request_type: "Product Quotation", subject: both(row, "title").slice(0, 140), store_product: row.name });
  }

  function currentPage() { return document.querySelector("#main .page:last-child"); }

  function mountPanel(name, page) {
    const build = PANELS[name];
    if (!build) return;
    const panel = document.createElement("section");
    panel.id = "egid-live-journey";
    panel.innerHTML = `<div class="card"><p class="note" role="status">${tr("جارٍ تحميل بيانات حسابك…", "Loading your account…")}</p></div>`;
    if (REPLACED.has(name)) {
      Array.from(page.children).forEach((node) => {
        if (!node.matches(".ios-nav-strip, .no-print") && !node.querySelector(".lbl") && !node.querySelector("img")) hide(node);
      });
      page.insertBefore(panel, page.querySelector(":scope > .v13-page-actions"));
    } else if (name === "acc") {
      page.insertBefore(panel, page.querySelector(":scope > .v13-page-actions"));
    } else {
      const firstHeading = page.querySelector(":scope > .hdr");
      page.insertBefore(panel, firstHeading || null);
    }
    (context ? Promise.resolve(context) : loadContext()).then((ctx) => {
      if (!ctx.authenticated) return signInPanel() + (name === "workspace" ? exampleRequests() : "");
      if (isCompany()) return companyPanel();
      if (!isClient()) return staffPanel();
      return loadOverview().then(build);
    }).catch((error) => `<div class="card"><h3>${tr("تعذر تحميل بياناتك", "Could not load your records")}</h3>
      <p class="note">${esc(error.message)}</p><button class="btn sec" type="button" data-egid-reload>${tr("إعادة المحاولة", "Try again")}</button></div>`)
      .then((html) => {
        if (!panel.isConnected) return;
        panel.innerHTML = html;
        if (name === "acc" && isCompany()) companyAccount(page);
        else if (name === "acc") refreshAccountCounts(page);
      });
  }

  // A company account has no projects, requests or bookings, so its page shows only its own work first.
  function companyAccount(page) {
    const card = page.querySelector(":scope > .dark-card");
    if (card) {
      card.querySelector(".tier-tag").textContent = tr("حساب شركة", "Company account");
      card.querySelector("h3").textContent = tr("شركة متعاونة مع EGID", "EGID partner company");
      card.after(page.querySelector("#egid-live-journey"));
    }
    page.querySelectorAll('.kpi3, .cell[data-go="workspace"], .cell[data-go="projects"], .cell[data-go="consult"]').forEach(hide);
  }

  function refreshAccountCounts(page) {
    const counts = { projects: overview ? overview.total_projects : 0, workspace: overview ? overview.total_requests : 0, comms: 0 };
    Object.entries(counts).forEach(([target, count]) => {
      const node = page.querySelector(`.kpi-pill[data-go="${target}"] b`);
      if (node) node.textContent = count;
    });
  }

  // Opportunity filters: governorate, then city, then activity. Each list offers only what exists under the choice above it.
  const pick = { gov: "", city: "", sector: "", op: "", area: "", price: "", power: "", natural_gas_status: "", water_status: "", drainage_status: "", licensed: "", sort: "" };
  const UTILITIES = [["natural_gas_status", "غاز طبيعي", "Natural gas"], ["water_status", "مياه", "Water"], ["drainage_status", "صرف", "Drainage"]];
  // Only a recorded utility or a licence that EGID confirmed counts. An example records neither.
  const equipped = (asset) => UTILITIES.every(([key]) => !pick[key] || ["Connected", "Available"].includes((asset.specs || {})[key]))
    && (!pick.licensed || ["valid", "renewed"].includes((asset.specs || {}).license_status))
    && (!pick.power || Number((asset.specs || {}).electrical_capacity_kva || asset.powerNum || 0) >= Number(pick.power));
  const LEVELS = [["gov", "المحافظة", "Governorate"], ["city", "المدينة", "City"], ["sector", "النشاط", "Activity"], ["op", "نوع التعامل", "Transaction"]];
  const matches = (asset, levels) => levels.every(([key]) => !pick[key] || asset[key] === pick[key]);
  function applyFilters(page) {
    const query = value("oppsSearch").toLowerCase();
    const cells = new Map([...page.querySelectorAll('.group .cell[data-go="opp"]')].map((cell) => [cell.dataset.arg, cell]));
    const shown = allAssets().filter((asset) => {
      const cell = cells.get(asset.id);
      if (!cell) return false;
      const words = [cell.textContent, asset.gov, asset.govEn, asset.zone, asset.sector, asset.sectorEn].join(" ").toLowerCase();
      // An asset without a listed area or price cannot be said to fit a limit on it.
      const fits = matches(asset, LEVELS) && equipped(asset) && (!query || words.includes(query))
        && (!pick.area || (asset.areaNum && asset.areaNum >= Number(pick.area)))
        && (!pick.price || (asset.priceNum && asset.currency === "EGP" && asset.priceNum <= Number(pick.price)));
      cell.style.display = fits ? "flex" : "none";
      return fits;
    });
    const by = { area: (asset) => -(asset.areaNum || 0), price: (asset) => asset.priceNum || Infinity }[pick.sort];
    if (by) [...shown].sort((a, b) => by(a) - by(b) || 0).forEach((asset) => cells.get(asset.id).parentElement.append(cells.get(asset.id)));
    const count = page.querySelector("#egid-opp-count");
    if (count) count.textContent = shown.length ? tr(`عدد النتائج: ${shown.length}`, `Results: ${shown.length}`)
      : tr("لا توجد فرص بهذه المواصفات. غيّر أحد الاختيارات.", "No opportunities match. Change one of the choices.");
  }
  function mountFilters(page) {
    const chips = page.querySelector(".chips [data-filter]")?.parentElement;
    if (!chips || page.querySelector("#egid-opp-filters") || !allAssets().length) return;
    const box = document.createElement("div");
    box.id = "egid-opp-filters";
    box.dataset.egidFixed = "";
    box.style.cssText = "display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:8px;margin:0 0 10px";
    const draw = () => {
      box.innerHTML = LEVELS.map(([key, arabic, english], index) => {
        const options = new Map(allAssets().filter((asset) => asset[key] && asset[key] !== "—" && matches(asset, LEVELS.slice(0, index)))
          .map((asset) => [asset[key], ar() ? asset[key] : asset[key + "En"] || asset[key]]));
        if (!options.has(pick[key])) pick[key] = "";
        return `<select data-pick="${key}" aria-label="${tr(arabic, english)}" style="margin:0"><option value="">${tr(arabic, english)}: ${tr("الكل", "All")}</option>${
          [...options].map(([id, text]) => `<option value="${esc(id)}"${id === pick[key] ? " selected" : ""}>${esc(text)}</option>`).join("")}</select>`;
      }).join("") + `<input data-pick="area" type="number" min="0" style="margin:0;border-radius:12px;border:1px solid var(--line);background:var(--card);color:inherit;padding:10px 12px;font:inherit;width:100%" value="${esc(pick.area)}" placeholder="${tr("أقل مساحة م²", "Minimum area m²")}" aria-label="${tr("أقل مساحة م²", "Minimum area m²")}">
        <input data-pick="price" type="number" min="0" style="margin:0;border-radius:12px;border:1px solid var(--line);background:var(--card);color:inherit;padding:10px 12px;font:inherit;width:100%" value="${esc(pick.price)}" placeholder="${tr("أعلى سعر ج.م", "Maximum price EGP")}" aria-label="${tr("أعلى سعر ج.م", "Maximum price EGP")}">
        <select data-pick="sort" aria-label="${tr("الترتيب", "Sort")}" style="margin:0">${[["", "الأحدث", "Newest"], ["area", "الأكبر مساحة", "Largest area"], ["price", "الأقل سعرًا", "Lowest price"]]
    .map(([id, arabic, english]) => `<option value="${id}"${id === pick.sort ? " selected" : ""}>${tr(arabic, english)}</option>`).join("")}</select>
        <input data-pick="power" type="number" min="0" style="margin:0;border-radius:12px;border:1px solid var(--line);background:var(--card);color:inherit;padding:10px 12px;font:inherit;width:100%" value="${esc(pick.power)}" placeholder="${tr("أقل قدرة كهرباء kVA", "Minimum power kVA")}" aria-label="${tr("أقل قدرة كهرباء kVA", "Minimum power kVA")}">
        <div style="grid-column:1/-1;display:flex;flex-wrap:wrap;gap:6px 14px">${[...UTILITIES, ["licensed", "ترخيص ساري", "Valid licence"]].map(([key, arabic, english]) =>
    `<label style="display:flex;align-items:center;gap:6px;min-height:36px;font-size:14px"><input type="checkbox" data-pick="${key}" style="width:18px;height:18px"${pick[key] ? " checked" : ""}>${tr(arabic, english)}</label>`).join("")}</div>
        <small id="egid-opp-count" role="status" style="grid-column:1/-1;color:var(--sec)"></small>`;
    };
    draw();
    box.addEventListener("input", (event) => {
      const key = event.target.dataset.pick;
      if (!key) return;
      pick[key] = event.target.type === "checkbox" ? (event.target.checked ? "1" : "") : event.target.value;
      if (key === "sort" && !pick.sort) { window.rerender(); return; }
      if (event.target.tagName === "SELECT") { draw(); box.querySelector(`[data-pick="${key}"]`).focus(); }
      applyFilters(page);
    });
    chips.after(box);
    applyFilters(page);
  }
  window.runOppsSearch = () => { const page = currentPage(); if (page) applyFilters(page); };

  // The submission form offers the listed governorates, cities and activities; an unlisted city can still be typed.
  function mountAssetLists() {
    const city = document.getElementById("na-city");
    if (!city || document.getElementById("na-gov") || !LISTS.length) return;
    const select = (id, kind, text) => `<select id="${id}" aria-label="${text}"><option value="">${text}</option>${
      listed(kind).map((item) => `<option value="${esc(kind === "Governorate" ? item.title_ar : item.name)}">${esc(title(item))}</option>`).join("")}</select>`;
    city.insertAdjacentHTML("beforebegin", select("na-gov", "Governorate", tr("المحافظة", "Governorate")));
    city.insertAdjacentHTML("afterend", `<datalist id="na-cities"></datalist>${select("na-activity", "Industrial Activity", tr("النشاط الصناعي (اختياري)", "Industrial activity (optional)"))}`);
    city.value = "";
    city.setAttribute("list", "na-cities");
    const governorate = document.getElementById("na-gov");
    const fill = () => {
      const chosen = listed("Governorate").find((item) => item.title_ar === governorate.value);
      document.getElementById("na-cities").innerHTML = listed("Industrial City")
        .filter((item) => !chosen || item.governorate === chosen.name).map((item) => `<option value="${esc(title(item))}">`).join("");
    };
    governorate.addEventListener("change", () => { city.value = ""; fill(); });
    city.addEventListener("change", () => {
      const row = listed("Industrial City").find((item) => [item.title_ar, item.title_en].includes(city.value.trim()));
      if (row) governorate.value = LISTS.find((item) => item.name === row.governorate)?.title_ar || governorate.value;
    });
    fill();
  }

  const previousSheet = window.showSheet;
  window.showSheet = (...args) => { previousSheet(...args); mountAssetLists(); };

  function cleanPage(name, page) {
    // Browser-only controls have no server meaning: saved notes, self-approved stages, sample reset.
    page.querySelectorAll("#btn-save-stgnote,#stg-note,#btn-stage-done,#btn-poa-action,#btn-reset-demo,#btn-prj-next,[data-v24-adv]")
      .forEach(hide);
    if (name === "acc") {
      page.querySelectorAll(":scope > .hdr").forEach((node) => {
        if (/طلبات العملاء|Client requests/.test(node.textContent)) {
          hide(node);
          hide(node.nextElementSibling);
        }
      });
    }
    if (name === "opps" && window.EGID_REMOTE_ASSETS_LOADED && !allAssets().length) {
      const list = page.querySelector(".group");
      if (list) list.innerHTML = empty(tr("لا توجد فرص منشورة حاليًا. تظهر الفرصة هنا بعد التحقق منها ونشرها.", "No published opportunities yet. An opportunity appears here once verified and published."));
    }
    if (name === "opps") mountFilters(page);
    if (name === "supply" && !window.EGID_EXAMPLE_SUPPLIERS.length) {
      page.querySelectorAll(".group, .chips, [data-supcat]").forEach(hide);
    }
    if (name === "rooms" || name === "room") {
      // Nobody can post yet, so the message box is not offered.
      const input = page.querySelector("#roomIn");
      if (input) hide(input.parentElement);
      page.insertAdjacentHTML("afterbegin", roomsNotice());
      page.prepend(...page.querySelectorAll(":scope > .ios-nav-strip"));
    }
    if (name === "deal") {
      const input = page.querySelector("#dealMsgIn");
      if (input) hide(input.closest(".card"));
      page.querySelectorAll("[data-matchok]").forEach((node) => {
        node.dataset.go = "opp"; node.dataset.arg = node.dataset.matchok; delete node.dataset.matchok;
        node.textContent = tr("عرض", "View");
      });
      if (!examples("Deal").length) page.querySelectorAll(":scope > .card:has(b + .v9-tag)").forEach(hide);
    }
    if (name === "settings") {
      page.querySelectorAll("p, .s, .note, small, div").forEach((node) => {
        if (!node.children.length && /البيانات تجريبية|demo data/i.test(node.textContent)) node.textContent = "EGID";
      });
    }
    if (name === "comms") {
      page.querySelectorAll("p, .s, .note").forEach((node) => {
        if (DEMO_CONTACT.test(node.textContent)) node.textContent = CONTACT_TEXT();
      });
    }
    // Visitor analytics are for staff, not customers or guests.
    if (!context || !context.authenticated || isClient() || isCompany()) {
      page.querySelectorAll('.v13-page-actions button[onclick="openPrintExportHub()"]').forEach(hide);
    }
    page.querySelectorAll(".crumb-mid").forEach((node) => {
      node.textContent = node.textContent.replace(/\bmap\b/g, tr("الخريطة", "Map"));
    });
    const form = page.querySelector("#v23-form");
    if (form) prepareRequestForm(form);
    if (form && !page.querySelector(".v23-scope")) {
      // Nothing to select, so this form cannot be sent.
      hide(form);
      const start = document.createElement("div");
      start.className = "card";
      start.innerHTML = `<h3>${tr("اطلب خدمة", "Request a service")}</h3><p class="note">${tr("اكتب احتياجك وسيتابعه فريق EGID.", "Describe what you need and the EGID team will follow up.")}</p><button class="btn" type="button" data-egid-new-request="Service Request">${tr("طلب خدمة جديد", "New service request")}</button>`;
      form.before(start);
    }
  }

  const DEMO_CONTACT = /support@demo\.egid\.eg|01000000000/;
  const CONTACT_TEXT = () => tr("أرسل رسالتك من المنصة وسيتابعها فريق EGID من حسابك.", "Send your message here and the EGID team will follow up through your account.");

  function prepareRequestForm(form) {
    hide(form.querySelector("#v24-newproj")?.parentElement);
    const select = form.querySelector("#v23-proj");
    if (!select) return;
    const fill = (projects) => {
      select.innerHTML = `<option value="">${tr("بدون ربط بمشروع", "Not linked to a project")}</option>` +
        projects.map((item) => `<option value="${esc(item.name)}">${esc(item.project_title || item.name)}</option>`).join("");
    };
    fill([]);
    if (isClient()) loadOverview().then((data) => { if (select.isConnected) fill(data.projects); }).catch(() => {});
  }

  // The preview deal screen expects a deal to exist. Lend it an empty one so its header renders.
  const previousView = window.view;
  window.view = function (name, arg) {
    if (name !== "deal" || state.deals.length) return previousView(name, arg);
    const row = examples("Deal")[0] || {};
    state.deals = [{ id: row.name || "", title: (ar() ? row.title_ar : row.title_en) || "", areaNeed: row.area_sqm || 0, kvaNeed: row.power_kva || 0,
      city: row.place_ar || "", op: { Sale: "بيع", Lease: "إيجار" }[row.operation] || "", stage: 0, matchedAssetId: "", poaSigned: false, msgs: [] }];
    try { return previousView(name, arg); } finally { state.deals = []; }
  };

  const previousRender = window.render;
  window.render = function (name, arg, push) {
    // An unpublished or unknown asset has no detail page.
    if (name === "opp" && !allAssets().some((asset) => asset.id === arg)) { name = "opps"; arg = undefined; }
    if (name === "rooms" || name === "room") setRooms();
    if (name === "room" && !DATA.rooms[arg]) { name = "rooms"; arg = undefined; }
    const result = previousRender(name, arg, push);
    const page = currentPage();
    const closed = page && closing(name);
    const staff = Boolean(context && context.capabilities && context.capabilities.edit_site_content);
    if (closed && !staff) { page.innerHTML = closedCard(closed); return result; }
    if (page) {
      cleanPage(name, page);
      mountPanel(name, page);
      if (name === "store") mountStore(page);
      if (name === "consult") mountExperts(page);
      if (name === "opp") {
        const plot = window.egidAssetPlot(allAssets().find((asset) => asset.id === arg)), box = page.querySelector("[data-egid-plot]");
        if (plot && box) window.EGIDPlot.mount(box, plot);
        mountSteps(page, arg);
        mountCity(page, arg);
        mountSources(page, arg);
      }
      if (closed) page.insertAdjacentHTML("afterbegin", closedCard(closed, true));
    }
    return result;
  };

  // Where each published detail came from, and when EGID checked it.
  const DATUM = { Area: "المساحة", Price: "السعر", Location: "الموقع", Ownership: "الملكية", Buildings: "المباني", Electricity: "الكهرباء", "Natural Gas": "الغاز الطبيعي",
    Water: "المياه", Drainage: "الصرف", "Industrial Licence": "الرخصة الصناعية", "Building Permit": "رخصة البناء", "Fire Safety": "الحماية من الحريق" };
  const SOURCE = { "Owner Statement": "إفادة المالك", "Official Document": "مستند رسمي", "EGID Site Visit": "معاينة EGID", "Survey Measurement": "رفع مساحي", "Utility Company": "شركة المرافق" };
  function mountSources(page, id) {
    const rows = ((allAssets().find((asset) => asset.id === id) || {}).specs || {}).data_sources || [];
    if (!rows.length || page.querySelector("#egid-sources")) return;
    page.insertAdjacentHTML("beforeend", `<div class="card" id="egid-sources" data-egid-fixed><h3>🔎 ${tr("مصدر البيانات وتاريخها", "Sources and dates of the details")}</h3>
      <div style="overflow-x:auto"><table class="v9-tbl"><thead><tr><th>${tr("البيان", "Detail")}</th><th>${tr("المصدر", "Source")}</th><th>${tr("تاريخ المراجعة", "Checked on")}</th></tr></thead>
      <tbody>${rows.map((row) => `<tr><td>${esc(tr(DATUM[row.datum] || row.datum, row.datum))}</td><td>${esc(tr(SOURCE[row.source] || row.source, row.source))}</td><td><bdi>${esc(row.checked_on)}</bdi></td></tr>`).join("")}</tbody></table></div>
      <p class="note">${tr("أي بيان غير مذكور هنا لم تُسجل له مراجعة بعد.", "A detail that is not listed here has no recorded check yet.")}</p></div>`);
  }

  // The 14 approval steps as EGID recorded them. Names and notes of the reviewers stay with the staff.
  const RESULT = { Passed: ["✅ تمت", "✅ Passed"], "Not Applicable": ["➖ لا تنطبق", "➖ Not applicable"], Failed: ["⛔ لم تُجتز", "⛔ Not passed"], "Not Started": ["⏳ لم تبدأ", "⏳ Not started"] };
  function mountSteps(page, id) {
    const steps = ((allAssets().find((asset) => asset.id === id) || {}).specs || {}).review_steps || [];
    if (!steps.length || page.querySelector("#egid-steps")) return;
    page.insertAdjacentHTML("beforeend", `<details class="card" id="egid-steps" data-egid-fixed><summary><b>🛡️ ${tr("خطوات اعتماد الأصل", "Approval steps of this asset")}</b></summary>
      ${steps.map((row, index) => `<div class="cell"><span>${esc((ar() ? DATA.verify14 : DATA.verify14En)[index])}</span><span class="val">${tr(...(RESULT[row.result] || RESULT["Not Started"]))}</span></div>`).join("")}</details>`);
  }

  // What an official source states about the city. Nothing shows until EGID records it.
  function mountCity(page, id) {
    const asset = allAssets().find((item) => item.id === id), city = asset && listed("Industrial City").find((item) => item.title_ar === asset.city);
    if (!city || page.querySelector("#egid-city")) return;
    const text = (name) => tr(city[`${name}_ar`], city[`${name}_en`]) || city[`${name}_ar`] || city[`${name}_en`] || "";
    const allowed = text("allowed").split("\n").map((line) => line.trim()).filter(Boolean);
    if (!text("details") && !allowed.length && !city.authority) return;
    page.insertAdjacentHTML("beforeend", `<div class="card" id="egid-city" data-egid-fixed><h3>🏙️ ${esc(title(city))}</h3>
      ${text("details") ? `<p style="white-space:pre-line">${esc(text("details"))}</p>` : ""}
      ${city.authority ? `<div class="cell"><span>${tr("الجهة المسؤولة", "Responsible authority")}</span><span class="val">${esc(city.authority)}</span></div>` : ""}
      ${allowed.length ? `<h4>${tr("الأنشطة المسموحة", "Allowed activities")}</h4><ul>${allowed.map((line) => `<li>${esc(line)}</li>`).join("")}</ul>` : ""}
      <p class="note">${city.checked_on ? `${tr("تاريخ المراجعة", "Checked on")}: <bdi>${esc(city.checked_on)}</bdi> · ` : ""}${/^https:\/\//.test(city.source_url || "") ? `<a href="${esc(city.source_url)}" target="_blank" rel="noopener noreferrer">${tr("المصدر الرسمي", "Official source")}</a> · ` : ""}${tr("راجع الجهة المسؤولة قبل أي قرار.", "Confirm with the authority before any decision.")}</p></div>`);
  }

  // The client's own priorities rank the compared opportunities. A missing value earns nothing and is named.
  const PRIORITY = [["price", "السعر الأقل", "Lower price"], ["area", "المساحة الأكبر", "Larger area"], ["power", "الكهرباء الأعلى", "More power"], ["services", "المرافق الموصلة", "Connected services"], ["license", "رخصة سارية", "Valid licence"]];
  const weights = { price: 2, area: 2, power: 1, services: 1, license: 1 };
  window.egidRank = (assets, given) => {
    const specs = (asset) => asset.specs || {}, best = (list, pick) => pick(...list.filter((value) => value > 0));
    const price = assets.map((a) => Number(a.priceNum) || 0), area = assets.map((a) => Number(a.areaNum) || 0);
    const power = assets.map((a) => Number(specs(a).electrical_capacity_kva || a.powerNum) || 0);
    const one = new Set(assets.filter((a) => Number(a.priceNum)).map((a) => a.currency || "EGP")).size < 2;
    const utilities = (a) => ["natural_gas_status", "water_status", "drainage_status"].map((name) => specs(a)[name]).filter(Boolean);
    const value = {
      price: (_a, i) => one && price[i] ? best(price, Math.min) / price[i] : null,
      area: (_a, i) => area[i] ? area[i] / best(area, Math.max) : null,
      power: (_a, i) => power[i] ? power[i] / best(power, Math.max) : null,
      services: (a) => utilities(a).length ? utilities(a).filter((state) => state === "Connected").length / 3 : null,
      license: (a) => specs(a).license_status ? Number(["valid", "renewed"].includes(specs(a).license_status)) : null,
    };
    const keys = Object.keys(value).filter((key) => given[key] > 0), total = keys.reduce((sum, key) => sum + given[key], 0);
    return assets.map((asset, index) => {
      const scores = keys.map((key) => [key, value[key](asset, index)]);
      return { id: asset.id, percent: total ? Math.round(scores.reduce((sum, [key, score]) => sum + given[key] * (score || 0), 0) * 100 / total) : 0, missing: scores.filter(([, score]) => score === null).map(([key]) => key) };
    });
  };
  const ranking = (assets) => {
    const name = (key) => { const row = PRIORITY.find(([id]) => id === key); return tr(row[1], row[2]); };
    const rows = window.egidRank(assets, weights).sort((a, b) => b.percent - a.percent);
    return rows.map((row) => { const asset = assets.find((item) => item.id === row.id);
      return `<div class="cell"><div style="flex:1"><b>${esc(tr(asset.name, asset.nameEn || asset.name))}</b>${row.missing.length ? `<div class="s">${tr("غير مسجل", "Not recorded")}: ${row.missing.map(name).join(tr("، ", ", "))}</div>` : ""}</div><span class="val"><bdi>${row.percent}%</bdi></span></div>`; }).join("");
  };
  const comparedNow = () => allAssets().filter((asset) => (state.compareIds || []).includes(asset.id));
  document.addEventListener("change", (event) => {
    const field = event.target.closest && event.target.closest("[data-egid-weight]"), box = document.getElementById("egid-ranking");
    if (!field || !box) return;
    weights[field.dataset.egidWeight] = Number(field.value);
    box.innerHTML = ranking(comparedNow());
  });
  const priorities = (assets) => `<h4 style="margin-top:14px">🎯 ${tr("رتّب حسب أولوياتك", "Rank by your priorities")}</h4>
    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px">${PRIORITY.map(([key, arabic, english]) => `<label style="display:block">${tr(arabic, english)}<select data-egid-weight="${key}" style="display:block;width:100%;margin-top:4px">
      ${[["غير مهم", "Not important"], ["عادي", "Normal"], ["مهم", "Important"], ["مهم جدًا", "Very important"]].map((level, index) => `<option value="${index}" ${weights[key] === index ? "selected" : ""}>${tr(...level)}</option>`).join("")}</select></label>`).join("")}</div>
    <div id="egid-ranking" style="margin-top:8px">${ranking(assets)}</div>
    <p class="note">${tr("النسبة تقارن بين الفرص المختارة فقط، وليست تقييمًا أو توصية بالشراء.", "The percentage compares only the chosen opportunities. It is not a valuation or a recommendation to buy.")}</p>`;

  // Up to three opportunities side by side. A value nobody recorded shows as missing, never as a guess.
  const SERVICE = { Connected: ["موصل", "Connected"], Available: ["متاح", "Available"], "Not Available": ["غير متاح", "Not available"], Pending: ["قيد التوصيل", "Pending"] };
  const PAYMENT = { Cash: ["نقدًا", "Cash"], Installments: ["تقسيط", "Installments"], "Cash or Installments": ["نقدًا أو تقسيط", "Cash or installments"], Negotiable: ["قابل للتفاوض", "Negotiable"] };
  window.egidCompareTable = (assets) => {
    const word = (list, id) => list[id] && tr(...list[id]);
    const metres = (number) => Number(number) ? `${Number(number).toLocaleString()} ${tr("م", "m")}` : "";
    const specs = (asset) => asset.specs || {};
    const rows = [
      [tr("النشاط", "Activity"), (a) => tr(a.sector, a.sectorEn)],
      [tr("المدينة", "City"), (a) => tr(a.city, a.cityEn)],
      [tr("المساحة", "Area"), (a) => a.area],
      [tr("المباني", "Built area"), (a) => Number(specs(a).built_area_sqm) ? `${Number(specs(a).built_area_sqm).toLocaleString()} ${tr("م²", "m²")}` : ""],
      [tr("أبعاد الأرض", "Plot size"), (a) => metres(specs(a).plot_length_m) && metres(specs(a).plot_width_m) ? `${metres(specs(a).plot_length_m)} × ${metres(specs(a).plot_width_m)}` : ""],
      [tr("الارتفاع الصافي", "Clear height"), (a) => metres(specs(a).clear_height_m)],
      [tr("الهيكل", "Structure"), (a) => tr(a.struct, a.structEn)],
      [tr("الكهرباء", "Power"), (a) => a.power],
      [tr("الغاز", "Gas"), (a) => word(SERVICE, specs(a).natural_gas_status)],
      [tr("المياه", "Water"), (a) => word(SERVICE, specs(a).water_status)],
      [tr("الصرف", "Drainage"), (a) => word(SERVICE, specs(a).drainage_status)],
      [tr("السعر", "Price"), (a) => a.price],
      [tr("السداد", "Payment"), (a) => word(PAYMENT, specs(a).payment_method)],
      [tr("المقدم", "Down payment"), (a) => Number(specs(a).down_payment_percent) ? `${Number(specs(a).down_payment_percent)}%` : ""],
      [tr("مدة التقسيط", "Installments"), (a) => Number(specs(a).installment_months) ? `${Number(specs(a).installment_months)} ${tr("شهر", "months")}` : ""]
    ];
    return `<div class="card" id="egid-compare"><h3>⚖️ ${tr("مقارنة الفرص المحددة", "Selected opportunities")}</h3><div style="overflow-x:auto"><table class="v9-tbl">
      <thead><tr><th></th>${assets.map((a) => `<th>${esc(tr(a.name, a.nameEn || a.name))}</th>`).join("")}</tr></thead>
      <tbody>${rows.map(([label, read]) => [label, assets.map(read)]).filter(([, values]) => values.some(Boolean))
        .map(([label, values]) => `<tr><th>${label}</th>${values.map((item) => `<td>${esc(item || "—")}</td>`).join("")}</tr>`).join("")}</tbody></table></div>${priorities(assets)}</div>`;
  };

  // The bell shows this account's own notices from the server.
  let notices = null;
  function loadNotices() {
    if (!isClient() && !isCompany()) return Promise.resolve();
    return api.getMyNotices().then((data) => {
      notices = data;
      const badge = document.getElementById("bellN");
      if (badge) { badge.textContent = data.unread; badge.hidden = !data.unread; }
    });
  }
  async function openNotices() {
    const title = "🔔 " + tr("الإشعارات", "Notifications");
    if (!context) await loadContext().catch(() => {});
    if (!isClient() && !isCompany()) { showSheet(title, context && context.authenticated ? staffPanel() : signInPanel()); return; }
    try {
      await loadNotices();
      showSheet(title, `<div data-egid-fixed><div class="group">${notices.items.length ? notices.items.map((item) => `<div class="cell" data-go="${item.about === "project" ? "projects" : "acc"}">
          <div style="flex:1">${item.read ? "" : "● "}${item.read ? esc(item.title) : `<b>${esc(item.title)}</b>`}<div class="s">${esc(minute(item.sent_on))}</div></div></div>`).join("") : empty(tr("لا توجد إشعارات", "No notifications"))}</div>
        ${notices.unread ? `<button class="btn sec" type="button" data-egid-notices-read>✓ ${tr("تحديد الكل كمقروء", "Mark all read")}</button>` : ""}</div>`);
    } catch (error) { toastM(esc(error.message)); }
  }
  document.getElementById("bellBtn").onclick = openNotices;

  // The conversation about one request. A reply appears here only after EGID has approved it.
  async function openMessages(name) {
    try {
      const { messages } = await api.getRequestMessages(name);
      showSheet(tr("رسائل الطلب", "Request messages") + " · " + esc(name), `<div data-egid-fixed>
        ${messages.length ? messages.map((item) => `<div style="margin:0 0 8px;padding:10px 12px;border-radius:12px;border:1px solid ${item.from_egid ? "var(--gold)" : "var(--line)"}">
          <small style="color:var(--sec)">${item.from_company ? tr("رد الشركة عبر EGID", "Company reply through EGID") : item.from_egid ? tr("رد رسمي من EGID", "Official EGID reply") : tr("رسالتك", "Your message")} · ${esc(minute(item.sent_on))}</small>
          <div style="white-space:pre-wrap;margin-top:3px">${esc(item.body)}</div></div>`).join("") : empty(tr("لا توجد رسائل بعد", "No messages yet"))}
        ${contactRule()}<textarea id="egid-message-body" rows="4" style="margin:8px 0;border-radius:12px;border:1px solid var(--line);background:var(--card);color:inherit;padding:10px 12px;font:inherit;width:100%" maxlength="5000" aria-label="${tr("رسالتك", "Your message")}" placeholder="${tr("اكتب رسالتك إلى فريق EGID", "Write to the EGID team")}"></textarea>
        <button class="btn" type="button" data-egid-send-message="${esc(name)}">${tr("إرسال الرسالة", "Send message")}</button></div>`);
    } catch (error) { toastM(esc(error.message)); }
  }
  // The company sees its assignments and its conversation with EGID, never the client.
  const contactRule = () => `<p class="note">🔒 ${tr("ممنوع كتابة أرقام أو عناوين أو إيميلات أو لينكات. الرسالة المخالفة لا تصل، ويوصل تنبيه لفريق EGID.", "Phone numbers, addresses, emails and links are not allowed. Such a message is not delivered, and the EGID team is alerted.")}</p>`;
  const blockedNotice = (result) => {
    const box = document.getElementById("egid-message-body");
    let note = document.getElementById("egid-message-blocked");
    if (!note) {
      note = document.createElement("p");
      note.id = "egid-message-blocked";
      note.className = "note";
      note.setAttribute("role", "alert");
      note.style.cssText = "border:1px solid #c0392b;border-radius:12px;padding:10px 12px";
      box.before(note);
    }
    note.textContent = "⛔ " + result.message;
  };
  const ASKS = [["Supply Request", "اطلب توريد منتج", "Request the supply of a product"], ["Contract Manufacturing", "اطلب تصنيعًا لدى الغير", "Request contract manufacturing"],
    ["Service Request", "اطلب خدمة", "Request a service"]];
  async function companyPanel() {
    const { company, items, requests } = await api.getMyAssignments();
    return `<div class="hdr">🏭 ${esc(company)} · ${tr("الطلبات المسندة إليكم", "Your assigned requests")}</div><div class="group">${items.length ? items.map((item) => `<button type="button" class="cell" data-egid-assignment="${esc(item.name)}" style="display:block;width:100%;text-align:start;background:none;color:inherit;font:inherit">
      <b>${esc(item.assignment_title)}</b><small style="display:block;color:var(--sec);margin-top:3px">${esc(item.name)} · ${item.status === "Open" ? tr("مفتوح", "Open") : tr("مغلق", "Closed")}</small></button>`).join("") : empty(tr("لا توجد طلبات مسندة إليكم الآن.", "No requests are assigned to you now."))}</div>
      <p class="note">${tr("ردكم يراجعه موظف EGID ثم يصل إلى العميل. بيانات العميل محفوظة لدى EGID.", "An EGID officer reviews your reply, then it reaches the client. The client's details stay with EGID.")}</p>
      <div class="hdr">🛒 ${tr("طلبات شركتكم من EGID", "Your company's own requests")}</div>
      ${ASKS.map(([type, ar, en]) => `<button class="btn sec" type="button" data-egid-new-request="${type}">${tr(ar, en)}</button>`).join("")}
      <div class="group">${requests.length ? requests.map(requestRow).join("") : empty(tr("لم تطلبوا منتجًا أو خدمة بعد.", "You have not asked for a product or a service yet."))}</div>`;
  }
  const COMPANY_STATUS = { New: ["قيد مراجعة EGID", "Under EGID review"], "Passed On": ["وصلت إلى العميل", "Delivered to the client"], Returned: ["أعادها EGID", "Returned by EGID"] };
  async function openAssignment(name) {
    try {
      const data = await api.getCompanyMessages(name);
      showSheet(esc(data.title), `<div data-egid-fixed><div class="card"><p class="note" style="white-space:pre-wrap">${esc(data.brief)}</p></div>
        ${data.messages.map((item) => `<div style="margin:0 0 8px;padding:10px 12px;border-radius:12px;border:1px solid ${item.from_egid ? "var(--gold)" : "var(--line)"}">
          <small style="color:var(--sec)">${item.from_egid ? tr("من خلال EGID", "Through EGID") : tr("رسالتكم", "Your message") + " · " + tr(...COMPANY_STATUS[item.status])} · ${esc(minute(item.sent_on))}</small>
          <div style="white-space:pre-wrap;margin-top:3px">${esc(item.body)}</div>${item.reason ? `<small>${tr("السبب", "Reason")}: ${esc(item.reason)}</small>` : ""}</div>`).join("") || empty(tr("لا توجد رسائل بعد", "No messages yet"))}
        ${data.open ? `${contactRule()}<textarea id="egid-message-body" rows="4" style="margin:8px 0;border-radius:12px;border:1px solid var(--line);background:var(--card);color:inherit;padding:10px 12px;font:inherit;width:100%" maxlength="5000" aria-label="${tr("ردكم", "Your reply")}" placeholder="${tr("اكتبوا ردكم", "Write your reply")}"></textarea>
        <button class="btn" type="button" data-egid-send-company="${esc(name)}">${tr("إرسال للمراجعة", "Send for review")}</button>` : `<p class="note">${tr("هذا الطلب مغلق.", "This request is closed.")}</p>`}</div>`);
    } catch (error) { toastM(esc(error.message)); }
  }
  async function sendCompanyMessage(node) {
    const body = value("egid-message-body");
    if (!body) { toastM(tr("اكتب الرسالة أولًا.", "Write the message first.")); return; }
    node.disabled = true;
    try {
      const result = await api.sendCompanyMessage(node.dataset.egidSendCompany, body);
      if (result.blocked) { node.disabled = false; blockedNotice(result); return; }
      toastM(tr("أُرسل ردكم لمراجعة EGID.", "Your reply was sent for EGID review."));
      await openAssignment(node.dataset.egidSendCompany);
    } catch (error) { node.disabled = false; toastM(tr("لم تُرسل الرسالة: ", "The message was not sent: ") + esc(error.message)); }
  }
  async function sendMessage(node) {
    const body = value("egid-message-body");
    if (!body) { toastM(tr("اكتب الرسالة أولًا.", "Write the message first.")); return; }
    node.disabled = true;
    try {
      const result = await api.sendRequestMessage(node.dataset.egidSendMessage, body);
      if (result.blocked) { node.disabled = false; blockedNotice(result); return; }
      toastM(tr("تم إرسال رسالتك.", "Your message was sent."));
      await openMessages(node.dataset.egidSendMessage);
    } catch (error) { node.disabled = false; toastM(tr("لم تُرسل الرسالة: ", "The message was not sent: ") + esc(error.message)); }
  }

  const NEEDS = [
    ["investor_type", "نوع المستثمر", "Investor type", [["Individual", "فرد", "Individual"], ["Company", "شركة", "Company"], ["Institution", "مؤسسة", "Institution"], ["Foreign Investor", "مستثمر أجنبي", "Foreign investor"]]],
    ["asset_type", "المطلوب", "Looking for", [["Industrial Land", "أرض صناعية", "Industrial land"], ["Factory", "مصنع", "Factory"], ["Warehouse", "مخزن", "Warehouse"], ["Workshop", "ورشة", "Workshop"], ["Full Project", "مشروع كامل", "Full project"]]],
    ["transaction_type", "نوع التعامل", "Transaction", [["Sale", "شراء", "Purchase"], ["Lease", "إيجار", "Lease"], ["Investment", "شراكة", "Partnership"], ["Usufruct", "حق انتفاع", "Usufruct"]]],
    ["funding_status", "التمويل", "Funding", [["Self Funded", "تمويل ذاتي", "Self funded"], ["Financing Required", "أحتاج تمويلًا", "Financing required"], ["Not Decided", "لم يتحدد", "Not decided"]]]
  ];
  async function openRequirement() {
    try {
      const saved = await api.getMyRequirement();
      const select = (field, text, options) => `<label class="note" for="egid-need-${field}">${text}</label><select id="egid-need-${field}"><option value="">${tr("اختر", "Choose")}</option>${
        options.map(([id, arabic, english]) => `<option value="${esc(id)}"${id === saved[field] ? " selected" : ""}>${esc(tr(arabic, english))}</option>`).join("")}</select>`;
      const cities = listed("Industrial City").map((item) => [item.title_ar, item.title_ar, item.title_en]);
      // A saved city that has since left the list stays selectable.
      const cityOptions = (field) => !saved[field] || cities.some(([id]) => id === saved[field]) ? cities : [...cities, [saved[field], saved[field], saved[field]]];
      const number = (field, text) => `<label class="note" for="egid-need-${field}">${text}</label><input id="egid-need-${field}" type="number" min="0" value="${esc(saved[field] || "")}">`;
      showSheet(tr("احتياجي الاستثماري", "What I am looking for"), `<div data-egid-fixed>
        <p class="note">${tr("يراه فريق EGID فقط ليرشح لك الفرص المناسبة.", "Only the EGID team sees this, to suggest suitable opportunities.")}</p>
        ${NEEDS.map(([field, arabic, english, options]) => select(field, tr(arabic, english), options)).join("")}
        ${select("industrial_activity", tr("النشاط الصناعي", "Industrial activity"), listed("Industrial Activity").map((item) => [item.name, item.title_ar, item.title_en]))}
        ${select("first_city", tr("المدينة المفضلة", "Preferred city"), cityOptions("first_city"))}
        ${select("second_city", tr("المدينة البديلة", "Alternative city"), cityOptions("second_city"))}
        ${number("minimum_area_sqm", tr("أقل مساحة م²", "Minimum area m²"))}${number("maximum_budget", tr("أقصى ميزانية ج.م", "Maximum budget EGP"))}
        <textarea id="egid-need-details" rows="3" style="margin:8px 0;border-radius:12px;border:1px solid var(--line);background:var(--card);color:inherit;padding:10px 12px;font:inherit;width:100%" maxlength="2000" aria-label="${tr("تفاصيل أخرى", "More details")}" placeholder="${tr("تفاصيل أخرى", "More details")}">${esc(saved.details || "")}</textarea>
        <button class="btn" type="button" data-egid-save-requirement>${tr("حفظ", "Save")}</button></div>`);
    } catch (error) { toastM(esc(error.message)); }
  }
  const CRITERIA = { asset_type: ["النوع", "Type"], transaction_type: ["نوع التعامل", "Transaction"], city: ["المدينة", "City"], minimum_area_sqm: ["المساحة", "Area"],
    maximum_budget: ["الميزانية", "Budget"], industrial_activity: ["النشاط", "Activity"] };
  async function openMatches() {
    try {
      const data = await api.getMyMatches();
      const names = (icon, text, fields) => fields.length ? `<small style="display:block;margin-top:3px">${icon} ${text}: ${fields.map((field) => tr(...CRITERIA[field])).join(tr("، ", ", "))}</small>` : "";
      const rows = data.items.map((row) => `<div class="cell" data-go="opp" data-arg="${esc(row.asset)}" style="display:block;cursor:pointer">
        <div style="display:flex;justify-content:space-between;gap:8px"><b>${esc(tr(row.title_ar, row.title_en))}</b><b style="color:var(--gold)">${row.percent}%</b></div>
        <div class="v9-bar" role="img" aria-label="${row.percent}%"><i style="width:${row.percent}%"></i></div>
        ${names("✓", tr("مطابق", "Matches"), row.matched)}${row.alternative_city ? `<small>${tr("في مدينتك البديلة", "In your alternative city")}</small>` : ""}
        ${names("✕", tr("غير مطابق", "Does not match"), row.unmatched)}${names("؟", tr("غير مسجل للأصل", "Not recorded for this asset"), row.not_recorded)}</div>`).join("");
      showSheet(tr("الفرص المطابقة لاحتياجي", "Opportunities that match my needs"), `<div data-egid-fixed>${rows ? `<div class="group">${rows}</div>
        <p class="note">${tr("النسبة تحسب المواصفات التي كتبتها فقط. البيان غير المسجل لا يُحسب مطابقًا، والسعر بعملة غير الجنيه لا يُقارن.", "The percentage counts only what you filled in. A value that is not recorded never counts as a match, and a price in another currency is not compared.")}</p>`
        : empty(data.has_requirement ? tr("لا توجد فرصة منشورة تطابق احتياجك الآن.", "No published opportunity matches your needs now.") : tr("اكتب احتياجك أولًا لنرتب لك الفرص.", "Fill in what you need first, then we can order the opportunities."))}
        <button class="btn sec" type="button" data-egid-requirement>${tr("تعديل احتياجي", "Edit my needs")}</button></div>`);
    } catch (error) { toastM(esc(error.message)); }
  }
  async function saveRequirement(node) {
    const fields = [...NEEDS.map(([field]) => field), "industrial_activity", "first_city", "second_city", "minimum_area_sqm", "maximum_budget", "details"];
    node.disabled = true;
    try {
      await api.saveMyRequirement(Object.fromEntries(fields.map((field) => [field, value("egid-need-" + field)])));
      toastM(tr("تم حفظ احتياجك.", "Your requirement was saved."));
      await openMatches();
    } catch (error) { node.disabled = false; toastM(tr("لم يُحفظ: ", "Not saved: ") + esc(error.message)); }
  }

  // Contact details and explicit consent are collected at the moment of sending.
  let draft = null;
  // What was typed stays for this visit if the window closes before sending. It is never written to the device.
  const typed = {};
  document.addEventListener("input", (event) => {
    if (draft && /^egid-rq-(subject|name|company|phone|email|details|quantity)$/.test(event.target.id)) typed[event.target.id] = [draft.request_type + (draft.asset || draft.store_product || ""), event.target.value];
  });
  async function openRequest(next) {
    try {
      await loadContext();
    } catch (error) {
      toastM(tr("تعذر الاتصال بالخادم؛ لم يُرسل الطلب.", "Could not reach the server; the request was not sent."));
      return;
    }
    if (!context.authenticated) { showSheet(tr("تسجيل الدخول", "Sign in"), signInPanel()); return; }
    if (!isClient() && !isCompany()) { showSheet(tr("حساب تشغيل", "Staff account"), staffPanel()); return; }
    draft = next;
    const input = 'style="width:100%"';
    showSheet(tr("تأكيد الطلب", "Confirm request"), `
      <div class="card"><h3>${esc(label(next.request_type))}</h3>${next.summary ? `<p class="note" style="white-space:pre-line">${esc(next.summary)}</p>` : ""}</div>
      <input id="egid-rq-subject" ${input} maxlength="140" value="${esc(next.subject || "")}" placeholder="${tr("عنوان الطلب", "Request title")}" />
      ${next.store_product ? `<input id="egid-rq-quantity" ${input} type="number" inputmode="decimal" min="0" step="any" placeholder="${tr("الكمية المطلوبة", "Quantity needed")}" />` : ""}
      <input id="egid-rq-name" ${input} autocomplete="name" value="${esc((context.contact || {}).full_name || "")}" placeholder="${tr("الاسم الكامل", "Full name")}" />
      ${isCompany() ? "" : `<select id="egid-rq-buyer" ${input} aria-label="${tr("الطلب لصالح", "Requested for")}"><option value="Individual">${tr("الطلب لفرد", "For an individual")}</option><option value="Company">${tr("الطلب لشركة أو منشأة", "For a company")}</option></select>
      <input id="egid-rq-company" ${input} autocomplete="organization" placeholder="${tr("اسم المنشأة (لطلبات الشركات)", "Company name (for company requests)")}" />`}
      <input id="egid-rq-phone" ${input} type="tel" autocomplete="tel" value="${esc((context.contact || {}).mobile_no || "")}" placeholder="${tr("رقم الهاتف", "Phone number")}" />
      <input id="egid-rq-email" ${input} type="email" autocomplete="email" value="${esc(context.user.includes("@") ? context.user : "")}" placeholder="${tr("البريد الإلكتروني", "Email")}" />
      <select id="egid-rq-channel" ${input}><option value="Phone">${tr("التواصل بالهاتف", "Contact by phone")}</option><option value="WhatsApp">${tr("التواصل بواتساب", "Contact by WhatsApp")}</option><option value="Email">${tr("التواصل بالبريد", "Contact by email")}</option></select>
      ${next.asset || next.preferred_expert ? `<label class="note" for="egid-rq-date">${tr("التاريخ المفضل (اختياري)", "Preferred date (optional)")}</label>
      <input id="egid-rq-date" ${input} type="date" min="${new Date().toLocaleDateString("en-CA")}" />
      <select id="egid-rq-window" ${input} aria-label="${tr("فترة التواصل المفضلة", "Preferred contact window")}"><option value="Flexible">${tr("أي فترة مناسبة", "Any window")}</option>${Object.values(WINDOWS).map((item) => `<option>${item}</option>`).join("")}</select>` : ""}
      <textarea id="egid-rq-details" rows="4" ${input} placeholder="${tr("تفاصيل إضافية", "More details")}">${esc(next.message || "")}</textarea>
      <label class="note" for="egid-rq-consent" style="display:flex;align-items:flex-start;gap:8px;margin:10px 2px">
        <input id="egid-rq-consent" type="checkbox" style="width:18px;height:18px;flex:0 0 auto;margin-top:3px" />
        <span>${tr("أوافق على حفظ بيانات التواصل التي أدخلتها واستخدامها للرد على هذا الطلب ومتابعته فقط، وفق سياسة خصوصية EGID.", "I consent to EGID storing these contact details and using them only to respond to and follow up on this request, under the EGID privacy policy.")}</span></label>
      <p class="note" id="egid-rq-error" role="alert" style="color:var(--red)" hidden></p>
      <button class="btn" type="button" id="egid-rq-send">${tr("إرسال الطلب", "Send request")}</button>`);
    const about = next.request_type + (next.asset || next.store_product || "");
    Object.entries(typed).forEach(([id, [key, text]]) => { const node = document.getElementById(id); if (node && key === about) node.value = text; });
  }

  async function sendRequest(button) {
    const problem = document.getElementById("egid-rq-error");
    const fail = (text) => { problem.textContent = text; problem.hidden = false; };
    problem.hidden = true;
    if (!draft || !value("egid-rq-subject") || !value("egid-rq-name")) return fail(tr("اكتب عنوان الطلب والاسم.", "Enter the request title and your name."));
    if (draft.store_product && !(Number(value("egid-rq-quantity")) > 0)) return fail(tr("اكتب الكمية المطلوبة.", "Enter the quantity you need."));
    if (value("egid-rq-buyer") === "Company" && !value("egid-rq-company")) return fail(tr("اكتب اسم المنشأة.", "Enter the company name."));
    if (!value("egid-rq-phone") && !value("egid-rq-email")) return fail(tr("اكتب رقم هاتف أو بريدًا إلكترونيًا.", "Enter a phone number or an email."));
    if (draft.asset && !value("egid-rq-phone")) return fail(tr("اكتب رقم الهاتف.", "Enter your phone number."));
    if (!document.getElementById("egid-rq-consent").checked) return fail(tr("يلزم الموافقة على حفظ بيانات التواصل.", "Consent to store your contact details is required."));
    if (draft.preferred_expert) {
      const date = value("egid-rq-date");
      const hour = SLOT_HOURS[Object.keys(WINDOWS).find((key) => WINDOWS[key] === value("egid-rq-window"))];
      if (date && !hour) return fail(tr("اختر فترة للموعد.", "Choose a window for the date."));
      draft.window = value("egid-rq-window");
      draft.slot = date ? `${date} ${hour}` : null;
    }
    button.disabled = true;
    try {
      if (draft.asset) {
        const company = value("egid-rq-company");
        const sent = await api.submitAssetInquiry({
          asset: draft.asset, inquiry_kind: draft.inquiry_kind, subject: value("egid-rq-subject"), contact_name: value("egid-rq-name"),
          contact_phone: value("egid-rq-phone"), contact_email: value("egid-rq-email") || null,
          preferred_date: value("egid-rq-date") || null, preferred_contact_window: value("egid-rq-window"),
          message: [company && tr("المنشأة: ", "Company: ") + company, tr("وسيلة التواصل: ", "Contact by: ") + document.getElementById("egid-rq-channel").selectedOptions[0].textContent, value("egid-rq-details")].filter(Boolean).join("\n"),
          contact_data_consent: 1
        });
        Object.keys(typed).forEach((id) => delete typed[id]);
        draft = null;
        closeAll();
        toastM(tr("تم إشعار EGID. رقم الطلب: ", "EGID was notified. Reference: ") + sent.name);
        state.wsTab = "iq";
        loadOverview(true).catch(() => {});
        go("workspace");
        return;
      }
      const created = await api.createServiceRequest({
        request_type: draft.request_type,
        subject: value("egid-rq-subject"),
        contact_name: value("egid-rq-name"),
        company_name: value("egid-rq-company") || null,
        buyer_type: value("egid-rq-company") ? "Company" : value("egid-rq-buyer") || null,
        contact_phone: value("egid-rq-phone") || null,
        contact_email: value("egid-rq-email") || null,
        preferred_channel: value("egid-rq-channel"),
        preferred_contact_window: draft.window || "Flexible",
        service_catalog_item: draft.service_catalog_item || null,
        store_product: draft.store_product || null,
        requested_quantity: draft.store_product ? value("egid-rq-quantity") : null,
        preferred_expert: draft.preferred_expert || null,
        project_reference: draft.project_reference || null,
        request_details: [draft.summary, value("egid-rq-details")].filter(Boolean).join("\n\n") || null,
        contact_data_consent: 1
      });
      Object.keys(typed).forEach((id) => delete typed[id]);
      let note = tr("تم إرسال الطلب. الرقم: ", "Request sent. Reference: ") + created.name;
      if (draft.slot) {
        // The request already exists here, so a rejected slot must not look like a failed request.
        try {
          await api.requestConsultationSlot({ name: created.name, requested_datetime: draft.slot });
        } catch (error) {
          note += " — " + tr("لم يُسجل الموعد: ", "The appointment was not recorded: ") + error.message;
        }
      }
      draft = null;
      closeAll();
      toastM(note);
      // Show the list that holds the new request.
      state.wsTab = "req";
      if (!isCompany()) loadOverview(true).catch(() => {});
      go("workspace");
    } catch (error) {
      fail(tr("لم يُرسل الطلب: ", "The request was not sent: ") + error.message);
    } finally {
      button.disabled = false;
    }
  }

  const SLOT_HOURS = { morning: "07:00:00", noon: "13:00:00", evening: "19:00:00" };
  // The three contact windows approved for EGID, exactly as the server stores them.
  const WINDOWS = { morning: "07:00–10:00", noon: "13:00–15:00", evening: "19:00–22:00" };
  function fromRequestForm() {
    const form = document.getElementById("v23-form");
    const points = Array.from(document.querySelectorAll(".v23-scope:checked")).map((node) => node.value);
    if (!points.length) { toastM(tr("حدّد نقطة واحدة على الأقل من القائمة", "Select at least one item from the list")); return; }
    const view = hist[hi] && hist[hi].view;
    const date = value("v23-date");
    const slot = form.querySelector('input[name="v23-slot"]:checked')?.value;
    const provider = document.getElementById("v23-prov-sel");
    const consultation = view === "consult";
    openRequest({
      request_type: consultation ? "Consultation" : view === "opp" ? "Industrial Opportunity" : "Service Request",
      subject: (value("v24-sup-kind") || form.dataset.svcname || "").slice(0, 140),
      message: value("v23-notes"),
      project_reference: value("v23-proj") || null,
      window: WINDOWS[slot] || "Flexible",
      slot: consultation && date && slot ? `${date} ${SLOT_HOURS[slot]}` : null,
      summary: [
        tr("البنود المطلوبة: ", "Requested items: ") + points.join(tr("، ", ", ")),
        provider ? tr("القائم بالعمل: ", "Handled by: ") + provider.selectedOptions[0].textContent : "",
        date && slot ? tr("موعد التواصل المفضل: ", "Preferred contact time: ") + `${date} ${WINDOWS[slot]}` : ""
      ].filter(Boolean).join("\n")
    });
  }

  const ASSET_ASKS = { Viewing: ["طلب معاينة: ", "Viewing request: "], Deal: ["طلب بدء صفقة: ", "Deal request: "], Inquiry: ["استفسار: ", "Inquiry: "] };
  function requestAsset(id, kind) {
    const asset = allAssets().find((row) => row.id === id);
    if (asset && !asset.example) {
      // A real asset goes to the brokerage team as a record linked to that asset.
      openRequest({
        asset: id, inquiry_kind: kind, request_type: kind === "Viewing" ? "Viewing" : kind === "Deal" ? "Deal" : "Inquiry",
        subject: (tr(...ASSET_ASKS[kind]) + (ar() ? asset.name : asset.nameEn || asset.name)).slice(0, 140),
        summary: `${tr("الأصل: ", "Asset: ")}${id}`
      });
      return;
    }
    openRequest({
      request_type: "Industrial Opportunity",
      subject: asset ? (ar() ? asset.name : asset.nameEn || asset.name).slice(0, 140) : "",
      summary: asset ? `${tr("الأصل: ", "Asset: ")}${id}` : ""
    });
  }

  function bookConsultation() {
    const service = document.getElementById("bk-svc");
    const date = value("bk-dt");
    const slot = value("bk-sl");
    if (!date) { toastM(tr("اختر تاريخ الموعد أولًا", "Choose the appointment date first")); return; }
    const slotDate = new Date(`${date}T${SLOT_HOURS[slot]}`);
    if (!(slotDate > new Date())) { toastM(tr("اختر موعدًا قادمًا", "Choose a future time")); return; }
    const type = service && service.selectedOptions[0] ? service.selectedOptions[0].textContent : "";
    openRequest({
      request_type: "Consultation",
      subject: type,
      window: WINDOWS[slot] || "Flexible",
      slot: `${date} ${SLOT_HOURS[slot]}`,
      summary: tr("موعد التواصل المفضل: ", "Preferred contact time: ") + `${date} ${WINDOWS[slot]}`
    });
  }

  const ACTIONS = [
    ["#egid-rq-send", (node) => sendRequest(node)],
    ["[data-egid-acknowledge]", (node) => acknowledgeViewing(node)],
    ["[data-egid-edit]", (node) => editRequest(node.dataset.egidEdit)],
    ["[data-egid-edit-save]", (node) => saveEdit(node)],
    ["[data-egid-matches]", () => openMatches()],
    ["[data-egid-cancel]", (node) => cancelRequest(node)],
    ["[data-egid-cancel-confirm]", (node) => confirmCancel(node)],
    ["[data-egid-reload]", () => { overviewRequest = null; context = null; rerender(); }],
    ["[data-egid-notices-read]", () => api.markNoticesRead().then(loadNotices).then(() => closeAll()).catch((error) => toastM(esc(error.message)))],
    ["[data-egid-messages]", (node) => openMessages(node.dataset.egidMessages)],
    ["[data-egid-assignment]", (node) => openAssignment(node.dataset.egidAssignment)],
    ["[data-egid-send-company]", (node) => sendCompanyMessage(node)],
    ["[data-egid-send-message]", (node) => sendMessage(node)],
    ["[data-egid-expert]", (node) => openExpert(node.dataset.egidExpert)],
    ["[data-egid-book-expert]", (node) => bookExpert(node.dataset.egidBookExpert)],
    ["[data-egid-rate]", (node) => openRating(node.dataset.egidRate)],
    ["[data-egid-rate-send]", (node) => sendRating(node)],
    ["[data-egid-requirement]", () => openRequirement()],
    ["[data-egid-save-requirement]", (node) => saveRequirement(node)],
    ["[data-egid-new-request]", (node) => openRequest({ request_type: node.dataset.egidNewRequest })],
    ["[data-egid-request-service]", (node) => openRequest({
      request_type: "Service Request", subject: node.dataset.title, service_catalog_item: node.dataset.egidRequestService })],
    ["[data-store-category]", (node) => {
      const category = node.dataset.storeCategory;
      store = { ...store, category: store.category === category ? "" : category, items: [] };
      loadStore();
    }],
    ["[data-egid-store-more]", () => loadStore(true)],
    ["[data-egid-product]", (node) => openProduct(node.dataset.egidProduct)],
    ["[data-egid-quote]", (node) => requestQuote(node.dataset.egidQuote)],
    ["#v23-submit", fromRequestForm],
    ["#btn-new-deal", () => openRequest({ request_type: "Industrial Opportunity" })],
    ["[data-createdeal]", (node) => requestAsset(node.dataset.createdeal, "Deal")],
    ["[data-add]", (node) => requestAsset(node.dataset.add, "Viewing")],
    ["[data-egid-inquiry]", (node) => requestAsset(node.dataset.egidInquiry, "Inquiry")],
    ["[data-egid-again]", (node) => {
      const row = ((overview && overview.requests) || []).find((item) => item.name === node.dataset.egidAgain);
      if (row) openRequest({ request_type: row.request_type, subject: row.subject });
    }],
    ["[data-reqsvc]", (node) => openRequest({ request_type: "Service Request", subject: node.dataset.reqsvc })],
    ["#btn-book-slot", bookConsultation],
    ["#sendComm", () => openRequest({ request_type: "Service Request", subject: tr("رسالة إلى خدمة العملاء", "Message to customer service") })],
    ["#btn-logout", () => (window.EGID_PREVIEW_STOP || ((path) => window.location.assign(path)))("/logout")],
    ["#btn-switch-auth", (node, event) => {
      if (context && context.authenticated) return false; // The permissions panel handles signed-in accounts.
      (window.EGID_PREVIEW_STOP || ((path) => window.location.assign(path)))("/login?redirect-to=%2F");
      return true;
    }]
  ];
  // No server action exists for these preview controls. Stop them before they report success.
  const PREVIEW_ONLY = "#btn-save-stgnote,#btn-stage-done,#btn-prj-next,#btn-poa-action,#btn-ws-send,[data-wsok],[data-wsdel],[data-wsre],[data-v24-adv],#v24-addproj,#btn-reset-demo,#sendDealMsg,#sendRoom,[data-stgtask],[data-matchok],[data-prvok],[data-prvno]";

  window.addEventListener("click", (event) => {
    const target = event.target && event.target.closest ? event.target : null;
    if (!target) return;
    const stop = () => { event.preventDefault(); event.stopPropagation(); event.stopImmediatePropagation(); };
    for (const [selector, run] of ACTIONS) {
      const node = target.closest(selector);
      if (!node) continue;
      if (run(node, event) !== false) stop();
      return;
    }
    if (target.closest(PREVIEW_ONLY)) {
      stop();
      toastM(tr("هذا الإجراء غير متاح من البوابة؛ لم يُحفظ شيء.", "This action is not available in the portal; nothing was saved."));
    }
  }, true);

  window.addEventListener("keydown", (event) => {
    if ((event.key === "Enter" || event.key === " ") && event.target.matches?.("[data-store-category]")) {
      event.preventDefault();
      event.target.click();
    }
  });

  // Sign-in, passwords and roles belong to Frappe; the preview dialogs only imitated them.
  window.openAccountSwitcher = () => (window.EGID_PREVIEW_STOP || ((path) => window.location.assign(path)))("/login?redirect-to=%2F");
  window.completeInPlaceAuth = window.openAccountSwitcher;
  window.openPasswordRecovery = () => (window.EGID_PREVIEW_STOP || ((path) => window.location.assign(path)))("/login#forgot");
  window.completePasswordRecovery = window.openPasswordRecovery;
  window.submitContactUs = () => {
    const message = value("cu-msg");
    if (!message) { toastM(tr("اكتب رسالتك أولاً", "Write your message first")); return; }
    openRequest({ request_type: "Service Request", subject: tr("رسالة إلى خدمة العملاء", "Message to customer service"), message });
  };
  document.getElementById("contactFab").addEventListener("click", () => {
    document.querySelectorAll("#sheetBody .card p").forEach((node) => {
      if (DEMO_CONTACT.test(node.textContent)) node.textContent = CONTACT_TEXT();
    });
  });

  clearSampleState();
  rerender();
  loadContext().then(() => { chrome(); renderTabs(); rerender(); }).catch(() => {});
})(window, document);

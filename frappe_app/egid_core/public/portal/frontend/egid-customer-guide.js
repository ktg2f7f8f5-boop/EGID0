/* EGID Customer Guide — read-only, bilingual, route-aware guidance for the V16 shell.
 * It does not access account records, submit requests, approve content, or execute transactions.
 * The internal staff assistant remains available separately through openInternal().
 */
(function (window, document) {
  "use strict";
  const isAr = () => (document.documentElement.lang || "ar").toLowerCase().startsWith("ar");
  const tr = (ar, en) => isAr() ? ar : en;
  const routeTitles = {
    home:["الرئيسية","Home"], opps:["الفرص الصناعية","Industrial opportunities"],
    asset:["تفاصيل الفرصة","Opportunity details"], addAsset:["تقديم أصل صناعي","Submit an industrial asset"],
    services:["الخدمات","Services"], project:["المشروع ومراحله","Project and stages"],
    brokerage:["الوساطة والصفقات","Brokerage and deals"], consult:["الاستشارات","Consulting"],
    lic:["التراخيص والامتثال","Licensing and compliance"], experts:["الخبراء","Experts"],
    export:["التسويق والتصدير","Marketing and export"], finance:["التمويل","Finance"],
    requests:["الطلبات","Requests"], workspace:["مساحة العمل","Workspace"],
    comms:["التواصل","Communications"], settings:["الإعدادات","Settings"]
  };
  const stages = [
    ["الفرصة وتحديد الاحتياج","Opportunity & requirements","opps","فرصة عقار مصنع أرض استثمار موقع opportunity property factory land investment site"],
    ["ما قبل دراسة الجدوى","Pre-feasibility","services","فكرة نشاط سوق مبدئي pre feasibility idea market"],
    ["دراسة الجدوى","Feasibility study","services","جدوى دراسة سوق فني مالي مخاطر feasibility market technical financial risk"],
    ["اختيار الموقع ومطابقة الأصل","Site selection & asset matching","opps","موقع مدينة منطقة صناعية مساحة مطابقة site city industrial zone area matching"],
    ["الاستحواذ أو التعاقد على الأصل","Asset acquisition & contracting","deal","شراء بيع إيجار تخصيص عقد تفاوض acquisition purchase sale lease allocation contract"],
    ["التراخيص والموافقات","Licensing & approvals","lic","ترخيص موافقة جهة حكومية بيئة دفاع مدني licensing approvals authority"],
    ["التصميم والهندسة","Design & engineering","services","تصميم هندسة معماري مدني كهرباء ميكانيكا design engineering"],
    ["التمويل والتخطيط المالي","Financing & financial planning","fin","تمويل قرض استثمار ميزانية تدفق نقدي financing loan investment budget cash flow"],
    ["المشتريات وخطوط الإنتاج","Procurement & production lines","services","شراء توريد معدات ماكينات خط انتاج خامات procurement supply equipment machinery production line raw materials"],
    ["الإنشاءات والتركيب","Construction & installation","services","مقاولات بناء إنشاء تركيب construction contracting installation"],
    ["ما قبل التشغيل والاختبارات","Pre-operation & testing","projects","اختبارات تشغيل تجريبي جودة pre operation testing commissioning quality"],
    ["التشغيل والإدارة","Operation & management","projects","تشغيل إدارة إنتاج عمالة صيانة operation management production workforce maintenance"],
    ["التوسع والتطوير","Expansion & development","projects","توسع تطوير خطوط جديدة تصدير expansion development new lines export"]
  ];
  const optional = [
    ["المعدات الإضافية وقطع الغيار","Additional equipment & spare parts","services","معدات قطع غيار machinery spare parts"],
    ["الخامات ومصادر التوريد","Raw materials & sourcing","services","خامات موردين توريد raw materials suppliers sourcing"],
    ["العمالة الفنية والتخصصية","Technical & specialist workforce","consult","عمالة فنيين مهندسين توظيف workforce technicians engineers hiring"],
    ["اللوجستيات والتصدير","Logistics & export","export","نقل شحن تخليص تصدير logistics transport shipping customs export"],
    ["الجودة والطاقة والاستدامة","Quality, energy & sustainability","services","جودة ايزو طاقة استدامة ISO energy sustainability"]
  ];
  const services = [
    ["الوساطة العقارية الصناعية","Industrial real-estate brokerage","deal","وساطة عقارية أرض مصنع مخزن بيع إيجار تفاوض صفقة"],
    ["دراسات الجدوى والاستشارات","Feasibility & consulting","consult","استشارات جدوى دراسة سوق فني مالي"],
    ["التأسيس والتراخيص","Company setup & licensing","lic","تأسيس شركة سجل صناعي رخصة موافقات"],
    ["الهندسة والتصميم","Engineering & design","services","هندسة تصميم معماري مدني كهرباء ميكانيكا"],
    ["الإنشاءات والمقاولات","Construction & contracting","services","إنشاءات مقاولات بناء تشطيب"],
    ["خطوط الإنتاج والمعدات","Production lines & equipment","services","خطوط إنتاج ماكينات معدات تشغيل"],
    ["الخدمات القانونية والعقود","Legal services & contracts","services","قانوني محامي عقود تأسيس تفويض"],
    ["المحاسبة والضرائب","Accounting & tax","fin","محاسبة ضرائب إقرارات حسابات"],
    ["التمويل والاستثمار","Finance & investment","fin","تمويل استثمار قروض رأس مال"],
    ["المشتريات والتوريدات","Procurement & supply","services","مشتريات توريدات خامات مورد"],
    ["الموارد البشرية والعمالة","Human resources & workforce","consult","موارد بشرية عمالة توظيف تدريب"],
    ["النقل واللوجستيات","Transport & logistics","export","نقل شحن تخزين لوجستيات"],
    ["التسويق والمبيعات","Marketing & sales","export","تسويق مبيعات توزيع عملاء"],
    ["التوزيع والتصدير","Distribution & export","export","توزيع تصدير أسواق خارجية"],
    ["الإشراف والتشغيل والتوسع","Supervision, operation & expansion","projects","إشراف تشغيل توسع إدارة مصنع"]
  ];
  const workflows = [
    ["الوساطة وإدارة الصفقة","Brokerage & deal management","deal","تفويض معاينة عرض تفاوض عقد عمولة"],
    ["الاستشارات ودراسة المشروع","Consulting & project study","consult","استشارة دراسة مشروع خبير"],
    ["تأهيل الخبراء ومقدمي الخدمات","Expert & provider qualification","consult","خبير استشاري مقدم خدمة اعتماد"],
    ["طلبات الموردين والتوريد","Supplier sourcing & procurement","services","مورد طلب عرض سعر مواصفات كمية"],
    ["خدمات الشركات والتعاملات B2B","B2B company services","services","شركة تعاملات شركات توريد تصنيع"],
    ["المقاولات وخدمات الموقع","Contracting & site services","services","مقاولات موقع إنشاءات تنفيذ"],
    ["تأسيس الشركات والتراخيص","Company incorporation & licensing","lic","تأسيس شركة ترخيص سجل موافقات"]
  ];
  const groups = [
    {id:"stages",ar:"مراحل المشروع الرئيسية",en:"Main project stages",items:stages},
    {id:"services",ar:"مجالات الخدمات",en:"Service domains",items:services},
    {id:"optional",ar:"الإضافات الاختيارية",en:"Optional extensions",items:optional},
    {id:"workflows",ar:"مسارات التشغيل",en:"Operating workflows",items:workflows}
  ];
  let general = [
    {keys:"خريطة خرائط احداثيات معايرة ابعاد قطعة 18 CAD GIS map coordinates calibration dimensions plot 18",title:["الخرائط والمعايرة وأبعاد العقارات","Maps, calibration & property dimensions"],route:"opps",body:["تظهر روابط الخرائط كنقاط مرجعية للموقع، ولا تعني اعتماد حدود القطعة. لا تُعرض الأبعاد المساحية المحوّلة إلا بعد اعتماد معايرة CAD ومراجعة الحدود والتحقق من وحدات الرسم ونظام الإحداثيات ومصادر نقاط التحكم.","Map links are location references, not approved parcel boundaries. Survey dimensions are not exposed as verified measurements until CAD calibration, boundary review, drawing units, CRS and control-point evidence are approved."]},
    {keys:"مقارنة مقارنة العقارات compare properties three assets",title:["مقارنة الفرص","Compare opportunities"],route:"opps",body:["يمكن مراجعة الفرص المتاحة ومقارنة خصائصها ومستنداتها وفق البيانات المنشورة والمعتمدة فقط. لا تعتبر البيانات الناقصة أو غير المتحقق منها ميزة مؤكدة.","Compare opportunities using published, reviewed fields only. Missing or unverified values must not be treated as confirmed advantages."]},
    {keys:"خصوصية موافقة هاتف بيانات اتصال قانون 151 privacy consent phone contact data",title:["الخصوصية وموافقة التواصل","Privacy & contact consent"],route:"workspace",body:["يجب أن يوافق العميل صراحة على حفظ بيانات الاتصال لغرض الرد على طلبه وفق سياسة الخصوصية والقانون المصري لحماية البيانات الشخصية رقم 151 لسنة 2020. هذه ليست موافقة تسويقية.","The client must explicitly consent to retaining contact details to respond to the request under the privacy policy and Egypt's Personal Data Protection Law 151/2020. This is not marketing consent."]},
    {keys:"مساعد ذكاء اصطناعي وكيل AI assistant agent",title:["دور المساعد الذكي","AI assistant boundaries"],route:"home",body:["المساعد يشرح محتوى EGID ويقترح المسارات وصفحات الوصول. لا يعتمد العقارات أو المستندات، ولا يؤكد المواعيد أو المدفوعات، ولا ينفذ قرارات أو إجراءات حساسة. الاعتماد النهائي لموظفي EGID المخولين.","The assistant explains EGID content and suggests routes and pages. It does not verify assets or documents, confirm appointments or payments, or execute sensitive actions. Authorized EGID staff retain approval authority."]}
  ];
  function currentRoute() {
    const route = String(window.EGID_CURRENT_ROUTE || "home");
    return {route,title:(routeTitles[route] || routeTitles.home)[isAr()?0:1]};
  }
  function normalize(value) {
    return String(value || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g,"").replace(/[أإآ]/g,"ا").replace(/ة/g,"ه").trim();
  }
  function itemSearch(item) { return normalize([item[0],item[1],item[3]].join(" ")); }
  let remoteCatalog = null;
  let remotePublishedServices = [];
  let remoteLoadStarted = false;
  const sectionRoutes = {home:"home",projects:"projects",market:"opps",deal:"deal",services:"services",licenses:"lic",account:"workspace",request:"workspace",detail:"opps"};
  function routeForCatalog(code, value) {
    if (sectionRoutes[code]) return sectionRoutes[code];
    const key = normalize(value || code);
    if (/license|ترخيص|امتثال|موافق/.test(key)) return "lic";
    if (/broker|deal|وساط|صفق/.test(key)) return "deal";
    if (/finance|account|tax|تمويل|محاسب|ضرائب/.test(key)) return "fin";
    if (/export|market|تصدير|تسويق|مبيعات/.test(key)) return "export";
    if (/consult|expert|استشار|خبير/.test(key)) return "consult";
    if (/project|مرحله|مشروع/.test(key)) return "projects";
    if (/opportunit|asset|عقار|فرص|ارض|مصنع/.test(key)) return "opps";
    return "services";
  }
  function remoteKnowledgeItems() {
    if (!remoteCatalog) return [];
    const items = [];
    const add = (group, row, route, status, details) => {
      const ar = row.title_ar || row.name || row.code || "";
      const en = row.title_en || row.name_en || ar;
      const descriptionAr = row.description_ar || row.scope || row.scope_reference || "";
      const descriptionEn = row.description_en || "";
      const keys = [row.code,row.keywords,row.category_ar,row.category_en,descriptionAr,descriptionEn,
        ...(row.documents || []),...(row.tasks || []),...(row.steps || [])].filter(Boolean).join(" ");
      items.push({group,ar,en,route,keys,descriptionAr,descriptionEn,status,details:details || []});
    };
    const publishedSequences = new Set((remoteCatalog.published_project_stages || []).map(row => Number(row.number || row.sequence)));
    (remoteCatalog.project_stages || []).filter(row => !publishedSequences.has(Number(row.number || row.sequence))).forEach(row =>
      add("project_stages",row,"projects",row.content_status || remoteCatalog.content_status,[
        ...((row.documents || row.required_documents || []).length ? [{ar:"المستندات المطلوبة",en:"Required documents",items:(row.documents || row.required_documents)}] : []),
        ...((row.tasks || []).length ? [{ar:"المهام",en:"Tasks",items:row.tasks}] : []),
        ...(row.completion_gate ? [{ar:"بوابة الإنجاز",en:"Completion gate",text:row.completion_gate}] : [])
      ]));
    (remoteCatalog.published_project_stages || []).forEach(row =>
      add("published_project_stages",row,"projects","منشور ومعتمد / Published & approved",[
        ...((row.documents || []).length ? [{ar:"المستندات المطلوبة",en:"Required documents",items:row.documents}] : []),
        ...((row.tasks || []).length ? [{ar:"المهام",en:"Tasks",items:row.tasks}] : []),
        ...(row.completion_gate ? [{ar:"بوابة الإنجاز",en:"Completion gate",text:row.completion_gate}] : [])
      ]));
    (remoteCatalog.optional_project_stages || []).forEach(row =>
      add("optional_project_stages",row,"services",remoteCatalog.content_status,[]));
    (remoteCatalog.service_categories || []).forEach(row =>
      add("service_categories",row,routeForCatalog(row.code,(row.category_ar || "")+" "+(row.title_ar || "")),remoteCatalog.content_status,[]));
    (remoteCatalog.operating_workflows || []).forEach(row =>
      add("operating_workflows",row,routeForCatalog(row.code,row.title_ar),remoteCatalog.content_status,[
        ...(row.participants ? [{ar:"الأطراف",en:"Participants",text:row.participants}] : []),
        ...(row.scope ? [{ar:"النطاق",en:"Scope",text:row.scope}] : []),
        ...((row.steps || []).length ? [{ar:"الخطوات",en:"Steps",items:row.steps}] : [])
      ]));
    (remoteCatalog.published_operating_workflows || []).forEach(row =>
      add("published_operating_workflows",row,routeForCatalog(row.workflow_code,row.title_ar),"منشور ومعتمد / Published & approved",[
        ...(row.participants ? [{ar:"الأطراف",en:"Participants",text:row.participants}] : []),
        ...(row.scope ? [{ar:"النطاق",en:"Scope",text:row.scope}] : []),
        ...((row.steps || []).length ? [{ar:"الخطوات",en:"Steps",items:row.steps}] : [])
      ]));
    (remoteCatalog.guide_sections || []).forEach(row =>
      add("guide_sections",row,sectionRoutes[row.code] || "services",row.availability_status || remoteCatalog.content_status,[]));
    remotePublishedServices.forEach(row =>
      add("published_services",row,"services",row.availability_status || "متاحة / Available",[
        ...(row.deliverables_ar ? [{ar:"المخرجات",en:"Deliverables",text:row.deliverables_ar}] : []),
        ...(row.limitations_ar ? [{ar:"حدود الخدمة",en:"Service limitations",text:row.limitations_ar}] : [])
      ]));
    return items;
  }
  function allItems() {
    const local = groups.flatMap(group => group.items.map(item => ({group:group.id,ar:item[0],en:item[1],route:item[2],keys:item[3],descriptionAr:""})));
    return local.concat(remoteKnowledgeItems());
  }
  async function loadRemoteCatalog() {
    if (remoteLoadStarted) return;
    remoteLoadStarted = true;
    const basePath = String(window.EGID_API_BASE || "").trim();
    if (!basePath || !window.EGIDFrappeClient) {
      const status = document.getElementById("egid-guide-data-status");
      if (status) status.textContent = tr("الفهرس المحلي متاح؛ المحتوى التفصيلي المنشور يُحمّل عند اتصال خلفية Frappe.","Local index is available; detailed catalog content loads when the Frappe backend is connected.");
      return;
    }
    try {
      const client = window.EGIDFrappeClient.create({basePath,timeoutMs:6000});
      const results = await Promise.allSettled([
        client.getReferenceCatalog(),
        client.getPublishedServiceCatalog({start:0,page_length:100})
      ]);
      if (results[0].status === "fulfilled") remoteCatalog = results[0].value || null;
      if (results[1].status === "fulfilled") remotePublishedServices = Array.isArray(results[1].value?.items) ? results[1].value.items : [];
      const status = document.getElementById("egid-guide-data-status");
      if (status) {
        const count = remotePublishedServices.length;
        status.textContent = remoteCatalog
          ? tr("تم تحميل المحتوى المرجعي للأقسام والمراحل والمسارات، وهو غير معتمد تشغيلياً حتى مراجعة EGID. الخدمات المنشورة المتاحة: "+count,"Reference sections, stages and workflows loaded; they are not operationally approved until EGID review. Published available services: "+count)
          : tr("تعذر تحميل كتالوج المعرفة الكامل؛ يعرض المساعد الفهرس المحلي فقط.","The full knowledge catalog could not be loaded; showing the local index only.");
      }
      const input = document.getElementById("egid-guide-query");
      renderCatalog();
      renderResults(input ? input.value : "");
    } catch (_error) {
      const status = document.getElementById("egid-guide-data-status");
      if (status) status.textContent = tr("تعذر الاتصال بكتالوج EGID؛ ما زال الفهرس المحلي متاحًا.","Could not connect to the EGID catalog; the local index remains available.");
    }
  }
  function appendGuideMessage(role, content) {
    const chat = document.getElementById("egid-guide-conversation");
    if (!chat) return null;
    const bubble = document.createElement("div");
    bubble.className = "egid-guide-message " + (role === "user" ? "me" : "bot");
    bubble.textContent = String(content || "");
    chat.appendChild(bubble);
    chat.scrollTop = chat.scrollHeight;
    return bubble;
  }
  function showPath(label, route, detail) {
    const title = (routeTitles[route] || routeTitles.home)[isAr()?0:1];
    appendGuideMessage("assistant", (detail ? detail + "\n\n" : "") + tr("المسار المقترح: ","Suggested destination: ") + label + " — " + title + ". " + tr("لم يتم الانتقال بعد؛ استخدم زر فتح الصفحة إذا كان هذا هو اختيارك.","You have not navigated yet; use Open page if this is the destination you want."));
    const chat = document.getElementById("egid-guide-conversation");
    if (!chat || typeof window.canSee === "function" && !window.canSee(route || "home")) return;
    const open = document.createElement("button");
    open.type = "button";
    open.className = "egid-guide-open-page";
    open.textContent = tr("فتح الصفحة المطلوبة","Open this page");
    open.addEventListener("click", event => {
      event.preventDefault();
      event.stopPropagation();
      navigate(route);
    });
    chat.appendChild(open);
    chat.scrollTop = chat.scrollHeight;
  }
  function createButton(label, route, className, detail) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = className || "egid-guide-result";
    button.textContent = label;
    const permitted = typeof window.canSee !== "function" || window.canSee(route || "home");
    button.disabled = !permitted;
    if (!permitted) {
      button.setAttribute("aria-disabled","true");
      button.title = tr("هذا القسم غير متاح وفق صلاحيات الحساب الحالي.","This section is unavailable for the current account role.");
    }
    button.addEventListener("click", event => {
      event.preventDefault();
      event.stopPropagation();
      if (permitted) showPath(label,route,detail || "");
    });
    return button;
  }
  // Staff change, add, delete and switch these from the management panel. Without a server the built-in answers stay.
  let guideEnabled = true;
  let guideTitle = null;
  async function loadGuide() {
    const basePath = String(window.EGID_API_BASE || "").trim();
    if (!basePath || !window.EGIDFrappeClient) return;
    try {
      const guide = await window.EGIDFrappeClient.create({basePath,timeoutMs:6000}).getVisitorGuide();
      if (!guide || !Array.isArray(guide.answers)) return;
      guideEnabled = guide.enabled === true;
      guideTitle = guide.title_ar ? [guide.title_ar,guide.title_en || guide.title_ar] : null;
      general = guide.answers.map(row => ({keys:row.keywords,title:[row.title_ar,row.title_en],route:row.route || "home",body:[row.answer_ar,row.answer_en]}));
      const button = document.getElementById("aiBtn");
      if (button) button.style.display = guideEnabled ? "" : "none";
    } catch (_error) { /* The built-in answers stay when the server does not reply. */ }
  }
  function submitQuestion(value) {
    const query = String(value || "").trim();
    if (!query) return;
    appendGuideMessage("user",query);
    const q = normalize(query);
    const page = currentRoute();
    let answer = "";
    if (/اشرح.*(الصفحه|صفحة)|explain.*page|current page/.test(q)) {
      answer = tr("أنت الآن في صفحة «"+page.title+"». أستطيع شرح القسم واقتراح الخطوة التالية. اختر أحد المسارات أدناه، وسأوضح وجهته قبل فتحها.","You are on “"+page.title+"”. I can explain this section and suggest the next step. Choose a path below and I will explain its destination before opening it.");
    } else {
      const generalHit = general.find(item => {
        const haystack = normalize(item.keys + " " + item.title.join(" "));
        return haystack.includes(q) || q.split(/\s+/).some(token => token.length > 1 && haystack.includes(token));
      });
      const matches = allItems().filter(item => {
        const haystack = normalize([item.ar,item.en,item.keys,item.descriptionAr,item.descriptionEn].join(" "));
        return haystack.includes(q) || q.split(/\s+/).some(token => token.length > 1 && haystack.includes(token));
      }).filter(item => typeof window.canSee !== "function" || window.canSee(item.route)).slice(0,3);
      if (generalHit) answer = tr(generalHit.body[0],generalHit.body[1]);
      else if (matches.length) answer = tr("وجدت "+matches.length+" مسارًا قريبًا من سؤالك. اختر أحد النتائج لأشرح وجهته، ولن أفتح صفحة جديدة إلا بطلبك.","I found "+matches.length+" related paths. Choose a result to see its destination; I will not navigate until you ask.");
      else answer = tr("لم أجد إجابة مباشرة في الفهرس المحلي لهذا السؤال. جرّب اسم خدمة أو مرحلة أو أصل صناعي، أو اختر أحد التصنيفات. لن أفتح أي صفحة دون تأكيدك.","I could not find a direct answer in the local index. Try a service, stage or industrial asset, or choose a category. I will not open a page without your confirmation.");
    }
    appendGuideMessage("assistant",answer);
    renderResults(query);
    const input = document.getElementById("egid-guide-query");
    if (input) input.value = "";
  }
  function navigate(route) {
    const target = route || "home";
    if (typeof window.go !== "function") {
      if (typeof window.toastM === "function") window.toastM(tr("التنقل غير متاح في هذه الصفحة.","Navigation is unavailable on this page."));
      return;
    }
    window.go(target);
    if (typeof window.closeAll === "function") window.closeAll();
  }
  function openGuide() {
    if (!guideEnabled) {
      if (typeof window.toastM === "function") window.toastM(tr("المساعد متوقف الآن.","The assistant is off now."));
      return;
    }
    const page = currentRoute();
    const body = '<div class="egid-customer-guide">'+
      '<p class="note" role="status">'+tr("مساعد إرشادي يشرح أقسام EGID ويقترح مسارات الوصول. لا ينفذ طلبات أو يعتمد بيانات.","A guidance assistant for EGID sections and navigation. It does not submit requests or approve data.")+'</p>'+
      '<div class="egid-guide-context">'+tr("الصفحة الحالية: ","Current page: ")+page.title+'</div>'+
      '<div id="egid-guide-conversation" class="egid-guide-conversation" aria-live="polite"><div class="egid-guide-message bot">'+tr("مرحبًا، أنا مساعد EGID الشخصي. اكتب سؤالك أو اختر موضوعًا. سأعرض لك الإرشاد هنا، ولن أنقلك إلى صفحة أخرى إلا بعد اختيارك زر فتح الصفحة.","Hello, I am your EGID personal guide. Ask a question or choose a topic. I will show guidance here and will not navigate until you select Open page.")+'</div></div>'+
      '<p class="egid-guide-context" id="egid-guide-data-status" role="status"></p><div class="egid-guide-search"><input id="egid-guide-query" type="search" maxlength="180" placeholder="'+tr("اكتب سؤالك للمساعد...","Ask your assistant...")+'"><button id="egid-guide-search-btn" type="button">'+tr("إرسال","Send")+'</button></div>'+
      '<div class="egid-guide-quick" id="egid-guide-quick"></div>'+
      '<div id="egid-guide-results" aria-live="polite"></div>'+
      '<details class="egid-guide-details"><summary>'+tr("استعراض المنظومة كاملة","Browse the full EGID system")+'</summary><div id="egid-guide-catalog"></div></details>'+
      '<p class="egid-guide-foot">'+tr("المعلومات الإرشادية لا تعني أن الخدمة متاحة أو أن الفرصة منشورة. حالة كل سجل تُحدد من بيانات EGID المعتمدة.","Guidance does not imply that a service is available or an opportunity is published. Record status comes from approved EGID data.")+'</p>'+
      '</div>';
    if (typeof window.showSheet === "function") window.showSheet(guideTitle ? tr(guideTitle[0],guideTitle[1]) + " — EGID" : tr("المساعد الشخصي — EGID","EGID Personal Guide"),body);
    mount();
    const status = document.getElementById("egid-guide-data-status");
    if (status && remoteCatalog) status.textContent = tr("تم تحميل الأقسام والمراحل والمسارات؛ المحتوى المرجعي يظل غير معتمد حتى مراجعة EGID. الخدمات المنشورة المتاحة: "+remotePublishedServices.length,"Sections, stages and workflows loaded; reference content remains unapproved until EGID review. Published available services: "+remotePublishedServices.length) + (remoteCatalog.content_status ? " · " + remoteCatalog.content_status : "");
    loadRemoteCatalog();
  }
  function renderCatalog() {
    const box = document.getElementById("egid-guide-catalog");
    if (!box) return;
    box.replaceChildren();
    groups.forEach(group => {
      const heading = document.createElement("h4");
      heading.textContent = tr(group.ar,group.en);
      box.appendChild(heading);
      const list = document.createElement("div");
      list.className = "egid-guide-grid";
      group.items.forEach(item => list.appendChild(createButton(tr(item[0],item[1]),item[2])));
      box.appendChild(list);
    });
    const dynamic = remoteKnowledgeItems();
    const titles = {
      project_stages:["مراحل المشروع المرجعية","Reference project stages"],
      published_project_stages:["مراحل منشورة ومعتمدة","Published and approved stages"],
      optional_project_stages:["المراحل والإضافات الاختيارية","Optional stages and extensions"],
      service_categories:["كتالوج مجالات الخدمات","Service domain catalog"],
      operating_workflows:["مسارات التشغيل المرجعية","Reference operating workflows"],
      published_operating_workflows:["مسارات تشغيل منشورة","Published workflows"],
      guide_sections:["أقسام بوابة EGID","EGID portal sections"],
      published_services:["الخدمات المنشورة المتاحة","Published available services"]
    };
    const buckets = new Map();
    dynamic.forEach(item => {
      if (!buckets.has(item.group)) buckets.set(item.group,[]);
      buckets.get(item.group).push(item);
    });
    buckets.forEach((items,key) => {
      const heading = document.createElement("h4");
      const title = titles[key] || [key,key];
      heading.textContent = tr(title[0],title[1]);
      box.appendChild(heading);
      const list = document.createElement("div");
      list.className = "egid-guide-grid";
      items.forEach(item => list.appendChild(createButton(tr(item.ar,item.en),item.route,"egid-guide-chip")));
      box.appendChild(list);
    });
  }
  function renderResults(query) {
    const box = document.getElementById("egid-guide-results");
    if (!box) return;
    box.replaceChildren();
    const q = normalize(query);
    let matches = [];
    if (!q) {
      const suggestions = {
        opps:[
          {ar:"قارن بين الفرص الصناعية",en:"Compare industrial opportunities",route:"opps",keys:""},
          {ar:"راجع الخرائط والأبعاد وحالة المعايرة",en:"Review maps, dimensions and calibration status",route:"opps",keys:""},
          {ar:"اطلب معاينة أو استفسر عن فرصة",en:"Request a viewing or inquire about an opportunity",route:"opps",keys:""}
        ],
        asset:[
          {ar:"تحقق من حالة الترخيص والمستندات",en:"Check licence and document status",route:"opps",keys:""},
          {ar:"راجع الخرائط والأبعاد المعتمدة",en:"Review approved maps and dimensions",route:"opps",keys:""},
          {ar:"تابع طلب الاستفسار المرتبط بالأصل",en:"Track the asset inquiry",route:"workspace",keys:""}
        ],
        services:[
          {ar:"ابدأ بدراسة الجدوى وتحديد الاحتياج",en:"Start with feasibility and requirements",route:"consult",keys:""},
          {ar:"استعرض التراخيص والهندسة وخطوط الإنتاج",en:"Explore licensing, engineering and production lines",route:"services",keys:""},
          {ar:"ابحث عن مورد أو خبير مناسب",en:"Find a suitable supplier or expert",route:"consult",keys:""}
        ],
        project:[
          {ar:"راجع مراحل المشروع وبوابات الإنجاز",en:"Review project stages and completion gates",route:"projects",keys:""},
          {ar:"حدد مسؤولية EGID وفريقك ومقدمي الخدمات",en:"Assign EGID, internal-team and provider responsibilities",route:"projects",keys:""},
          {ar:"حدد الخطوة التالية في التراخيص أو التجهيز",en:"Choose the next licensing or setup step",route:"lic",keys:""}
        ],
        lic:[
          {ar:"استعرض التراخيص والموافقات",en:"Browse licences and approvals",route:"lic",keys:""},
          {ar:"راجع المستندات المطلوبة للمرحلة",en:"Review stage document requirements",route:"projects",keys:""},
          {ar:"اطلب إرشادًا من مختص",en:"Request specialist guidance",route:"consult",keys:""}
        ],
        finance:[
          {ar:"استكشف خيارات التمويل",en:"Explore financing options",route:"fin",keys:""},
          {ar:"اطلب إحالة لمختص محاسبة أو ضرائب",en:"Request an accounting or tax specialist",route:"fin",keys:""},
          {ar:"راجع دراسة الجدوى والتدفقات المالية",en:"Review feasibility and cash flow",route:"consult",keys:""}
        ],
        brokerage:[
          {ar:"راجع خطوات الوساطة والتفاوض",en:"Review brokerage and negotiation steps",route:"deal",keys:""},
          {ar:"استكمل بيانات التفويض والمعاينة",en:"Complete mandate and viewing details",route:"deal",keys:""},
          {ar:"استكشف فرصًا صناعية أخرى",en:"Explore other industrial opportunities",route:"opps",keys:""}
        ],
        consult:[
          {ar:"اطلب استشارة أو دراسة جدوى",en:"Request a consultation or feasibility study",route:"consult",keys:""},
          {ar:"استعرض الخبراء ومقدمي الخدمات",en:"Browse experts and service providers",route:"consult",keys:""},
          {ar:"حدد خدمات تأسيس وتشغيل مشروعك",en:"Identify setup and operation services",route:"services",keys:""}
        ]
      };
      matches = suggestions[currentRoute().route] || [
        {ar:"أبحث عن أرض أو مصنع أو مخزن",en:"Find land, a factory or warehouse",route:"opps",keys:""},
        {ar:"أريد تأسيس مشروع صناعي",en:"Set up an industrial project",route:"projects",keys:""},
        {ar:"أحتاج خدمة أو استشارة",en:"I need a service or consultation",route:"services",keys:""},
        {ar:"أريد متابعة التراخيص",en:"Track licences and approvals",route:"lic",keys:""}
      ];
    } else {
      matches = allItems().filter(item => itemSearch([item.ar,item.en,item.route,item.keys]) .includes(q) || q.split(/\s+/).some(token => token.length>1 && itemSearch([item.ar,item.en,item.route,item.keys]).includes(token)));
      general.forEach(item => { if (normalize(item.keys+" "+item.title.join(" ")).includes(q) || q.split(/\s+/).some(token=>token.length>1 && normalize(item.keys).includes(token))) matches.unshift({ar:item.title[0],en:item.title[1],route:item.route,body:item.body}); });
      matches = matches.filter(item => typeof window.canSee !== "function" || window.canSee(item.route)).slice(0,8);
    }
    matches = matches.filter(item => typeof window.canSee !== "function" || window.canSee(item.route));
    if (!matches.length) {
      const empty = document.createElement("p");
      empty.className = "note";
      empty.textContent = tr("لم أجد تطابقًا مباشرًا. جرّب اسم الخدمة أو النشاط أو المرحلة، أو استعرض أقسام المنظومة.","No direct match. Try a service, activity or stage name, or browse the full system.");
      box.appendChild(empty);
      return;
    }
    const heading = document.createElement("h4");
    heading.textContent = tr("المسارات المقترحة","Suggested paths");
    box.appendChild(heading);
    matches.forEach(item => {
      const detail = item.body ? tr(item.body[0],item.body[1]) : tr(item.descriptionAr || "",item.descriptionEn || item.descriptionAr || "");
      const button = createButton(tr(item.ar,item.en),item.route,"egid-guide-result",detail);
      box.appendChild(button);
      const description = item.body ? tr(item.body[0],item.body[1]) : tr(item.descriptionAr || "",item.descriptionEn || item.descriptionAr || "");
      if (description) {
        const note = document.createElement("p");
        note.className = "note";
        note.textContent = description;
        box.appendChild(note);
      }
      if (item.status) {
        const status = document.createElement("small");
        status.className = "egid-guide-foot";
        status.textContent = tr("حالة المحتوى: ","Content status: ") + item.status;
        box.appendChild(status);
      }
      (item.details || []).forEach(section => {
        const wrap = document.createElement("div");
        wrap.className = "egid-guide-detail";
        const heading = document.createElement("strong");
        heading.textContent = tr(section.ar,section.en);
        wrap.appendChild(heading);
        if (section.text) {
          const p = document.createElement("p");
          p.textContent = section.text;
          wrap.appendChild(p);
        }
        if (Array.isArray(section.items) && section.items.length) {
          const list = document.createElement("ul");
          section.items.forEach(value => {
            const li = document.createElement("li");
            li.textContent = String(value);
            list.appendChild(li);
          });
          wrap.appendChild(list);
        }
        box.appendChild(wrap);
      });
    });
  }
  function mount() {
    const quick = document.getElementById("egid-guide-quick");
    if (quick) {
      quick.replaceChildren();
      [["الفرص","Opportunities","opps"],["الخدمات","Services","services"],["المشروعات","Projects","projects"],["التراخيص","Licensing","lic"],["الخبراء","Experts","consult"]].forEach(item => quick.appendChild(createButton(tr(item[0],item[1]),item[2],"egid-guide-chip")));
    }
    renderCatalog();
    renderResults("");
    const input = document.getElementById("egid-guide-query");
    const search = document.getElementById("egid-guide-search-btn");
    if (input) {
      input.addEventListener("keydown", event => {
        event.stopPropagation();
        if (event.key === "Enter") { event.preventDefault(); submitQuestion(input.value); }
      });
    }
    if (search) search.addEventListener("click", event => {
      event.preventDefault();
      event.stopPropagation();
      submitQuestion(input ? input.value : "");
    });
  }
  function installStyles() {
    if (document.getElementById("egid-customer-guide-styles")) return;
    const style = document.createElement("style");
    style.id = "egid-customer-guide-styles";
    style.textContent = `
      .egid-customer-guide{display:grid;gap:10px;max-height:min(76dvh,760px);overflow:auto;padding:2px}
      .egid-guide-context,.egid-guide-foot{font-size:13px;color:var(--muted,#888);line-height:1.6}
      .egid-guide-search{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:7px}
      .egid-guide-search input{min-width:0;width:100%;border:1px solid var(--line);border-radius:12px;padding:11px;background:var(--card);color:var(--text)}
      .egid-guide-search button,.egid-guide-result,.egid-guide-chip,.egid-guide-open-page{border:1px solid var(--line);border-radius:12px;background:var(--card);color:var(--text);padding:9px 11px;text-align:start;font:inherit}
      .egid-guide-conversation{display:grid;gap:8px;max-height:28dvh;overflow:auto;padding:8px;border:1px solid var(--line);border-radius:12px;background:var(--card)}
      .egid-guide-message{white-space:pre-wrap;border-radius:12px;padding:9px 11px;line-height:1.6;font-size:14px}
      .egid-guide-message.me{background:var(--gold);color:#111;justify-self:end;max-width:92%}
      .egid-guide-message.bot{background:var(--card2);color:var(--text);justify-self:start;max-width:100%}
      .egid-guide-open-page{justify-self:start;background:var(--gold);color:#111;font-weight:700;cursor:pointer}
      .egid-guide-quick,.egid-guide-grid{display:flex;flex-wrap:wrap;gap:7px}
      .egid-guide-chip{font-size:13px}
      .egid-guide-result{display:block;width:100%;margin:5px 0;cursor:pointer}
      .egid-guide-details{border:1px solid var(--line);border-radius:12px;padding:10px}
      .egid-guide-details summary{cursor:pointer;font-weight:700}
      .egid-guide-details h4,#egid-guide-results h4{margin:12px 0 6px;font-size:14px}
      .egid-guide-foot{border-top:1px solid var(--line);padding-top:8px}.egid-guide-detail{border-inline-start:2px solid var(--line);padding:5px 9px;margin:6px 0;font-size:13px;line-height:1.65}.egid-guide-detail ul{margin:4px 0;padding-inline-start:20px}
      .egid-customer-guide button:focus-visible{outline:2px solid var(--gold,#bd9650);outline-offset:2px}.egid-customer-guide button:disabled{opacity:.48;cursor:not-allowed}
      @media(max-width:480px){.egid-guide-search{grid-template-columns:1fr}.egid-guide-search button{width:100%}.egid-customer-guide{max-height:72dvh}}
    `;
    document.head.appendChild(style);
  }
  function install() {
    installStyles();
    const internal = window.EGIDGPTAssistant || null;
    window.EGIDInternalAssistant = internal;
    const openInternal = internal && typeof internal.open === "function"
      ? (...args) => internal.open.apply(internal,args) : function(){};
    window.sendAiMessage = (...args) => openInternal(...args);
    window.EGIDGPTAssistant = Object.freeze(Object.assign({}, internal || {}, {
      open:openGuide,
      openInternal,
      send:(...args) => openInternal(...args)
    }));
    const button = document.getElementById("aiBtn");
    if (button) {
      button.onclick = openGuide;
      button.setAttribute("aria-label",tr("المساعد الشخصي","Personal assistant"));
      button.setAttribute("title",tr("إرشادك إلى أقسام وخدمات EGID","Guide to EGID sections and services"));
    }
    window.EGIDCustomerGuide = Object.freeze({open:openGuide,navigate:navigate,search:renderResults});
  }
  install();
  loadGuide();
  window.addEventListener("egid:backend-config-changed", () => {
    remoteLoadStarted = false;
    loadGuide();
    loadRemoteCatalog();
  });
  document.addEventListener("egid:languagechange", () => {
    const panel = document.getElementById("egid-guide-query");
    if (panel) openGuide();
  });
})(window,document);

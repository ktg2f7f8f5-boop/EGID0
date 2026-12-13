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
  const general = [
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
  function allItems() {
    return groups.flatMap(group => group.items.map(item => ({group:group.id,ar:item[0],en:item[1],route:item[2],keys:item[3],description:group.ar})));
  }
  function createButton(label, route, className) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = className || "egid-guide-result";
    button.textContent = label;
    button.addEventListener("click", () => navigate(route));
    return button;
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
    const page = currentRoute();
    const body = '<div class="egid-customer-guide">'+
      '<p class="note" role="status">'+tr("مساعد إرشادي يشرح أقسام EGID ويقترح مسارات الوصول. لا ينفذ طلبات أو يعتمد بيانات.","A guidance assistant for EGID sections and navigation. It does not submit requests or approve data.")+'</p>'+
      '<div class="egid-guide-context">'+tr("الصفحة الحالية: ","Current page: ")+page.title+'</div>'+
      '<div class="egid-guide-search"><input id="egid-guide-query" type="search" maxlength="180" placeholder="'+tr("ابحث عن احتياجك أو الخدمة أو الإجراء...","Search a need, service or process...")+'"><button id="egid-guide-search-btn" type="button">'+tr("بحث","Search")+'</button></div>'+
      '<div class="egid-guide-quick" id="egid-guide-quick"></div>'+
      '<div id="egid-guide-results" aria-live="polite"></div>'+
      '<details class="egid-guide-details"><summary>'+tr("استعراض المنظومة كاملة","Browse the full EGID system")+'</summary><div id="egid-guide-catalog"></div></details>'+
      '<p class="egid-guide-foot">'+tr("المعلومات الإرشادية لا تعني أن الخدمة متاحة أو أن الفرصة منشورة. حالة كل سجل تُحدد من بيانات EGID المعتمدة.","Guidance does not imply that a service is available or an opportunity is published. Record status comes from approved EGID data.")+'</p>'+
      '</div>';
    if (typeof window.showSheet === "function") window.showSheet(tr("المساعد الشخصي — EGID","EGID Personal Guide"),body);
    mount();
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
  }
  function renderResults(query) {
    const box = document.getElementById("egid-guide-results");
    if (!box) return;
    box.replaceChildren();
    const q = normalize(query);
    let matches = [];
    if (!q) {
      matches = [
        {ar:"أبحث عن أرض أو مصنع أو مخزن",en:"Find land, a factory or warehouse",route:"opps",keys:""},
        {ar:"أريد تأسيس مشروع صناعي",en:"Set up an industrial project",route:"project",keys:""},
        {ar:"أحتاج خدمة أو استشارة",en:"I need a service or consultation",route:"services",keys:""},
        {ar:"أريد متابعة التراخيص",en:"Track licences and approvals",route:"lic",keys:""}
      ];
    } else {
      matches = allItems().filter(item => itemSearch([item.ar,item.en,item.keys,""]) .includes(q) || q.split(/\s+/).some(token => token.length>1 && itemSearch([item.ar,item.en,item.keys,""]).includes(token)));
      general.forEach(item => { if (normalize(item.keys+" "+item.title.join(" ")).includes(q) || q.split(/\s+/).some(token=>token.length>1 && normalize(item.keys).includes(token))) matches.unshift({ar:item.title[0],en:item.title[1],route:item.route,body:item.body}); });
      matches = matches.slice(0,8);
    }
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
      const button = createButton(tr(item.ar,item.en),item.route);
      box.appendChild(button);
      if (item.body) {
        const note = document.createElement("p");
        note.className = "note";
        note.textContent = tr(item.body[0],item.body[1]);
        box.appendChild(note);
      }
    });
  }
  function mount() {
    const quick = document.getElementById("egid-guide-quick");
    if (quick) {
      quick.replaceChildren();
      [["الفرص","Opportunities","opps"],["الخدمات","Services","services"],["المشروعات","Projects","project"],["التراخيص","Licensing","lic"],["الخبراء","Experts","experts"]].forEach(item => quick.appendChild(createButton(tr(item[0],item[1]),item[2],"egid-guide-chip")));
    }
    renderCatalog();
    renderResults("");
    const input = document.getElementById("egid-guide-query");
    const search = document.getElementById("egid-guide-search-btn");
    if (input) {
      input.addEventListener("input", () => renderResults(input.value));
      input.addEventListener("keydown", event => { if (event.key === "Enter") renderResults(input.value); });
    }
    if (search) search.addEventListener("click", () => renderResults(input ? input.value : ""));
  }
  function installStyles() {
    if (document.getElementById("egid-customer-guide-styles")) return;
    const style = document.createElement("style");
    style.id = "egid-customer-guide-styles";
    style.textContent = `
      .egid-customer-guide{display:grid;gap:10px;max-height:min(76dvh,760px);overflow:auto;padding:2px}
      .egid-guide-context,.egid-guide-foot{font-size:12px;color:var(--muted,#888);line-height:1.6}
      .egid-guide-search{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:7px}
      .egid-guide-search input{min-width:0;width:100%;border:1px solid var(--line);border-radius:12px;padding:11px;background:var(--card);color:var(--text)}
      .egid-guide-search button,.egid-guide-result,.egid-guide-chip{border:1px solid var(--line);border-radius:12px;background:var(--card);color:var(--text);padding:9px 11px;text-align:start;font:inherit}
      .egid-guide-quick,.egid-guide-grid{display:flex;flex-wrap:wrap;gap:7px}
      .egid-guide-chip{font-size:12px}
      .egid-guide-result{display:block;width:100%;margin:5px 0;cursor:pointer}
      .egid-guide-details{border:1px solid var(--line);border-radius:12px;padding:10px}
      .egid-guide-details summary{cursor:pointer;font-weight:700}
      .egid-guide-details h4,#egid-guide-results h4{margin:12px 0 6px;font-size:13px}
      .egid-guide-foot{border-top:1px solid var(--line);padding-top:8px}
      .egid-customer-guide button:focus-visible{outline:2px solid var(--gold,#bd9650);outline-offset:2px}
      @media(max-width:480px){.egid-guide-search{grid-template-columns:1fr}.egid-guide-search button{width:100%}.egid-customer-guide{max-height:72dvh}}
    `;
    document.head.appendChild(style);
  }
  function install() {
    installStyles();
    const internal = window.EGIDGPTAssistant || null;
    window.EGIDInternalAssistant = internal;
    window.EGIDGPTAssistant = Object.freeze(Object.assign({}, internal || {}, {
      open:openGuide,
      openInternal:internal && typeof internal.open === "function" ? (...args) => internal.open.apply(internal,args) : function(){},
      send:internal && typeof internal.send === "function" ? (...args) => internal.send.apply(internal,args) : function(){}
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
  document.addEventListener("egid:languagechange", () => {
    const panel = document.getElementById("egid-guide-query");
    if (panel) openGuide();
  });
})(window,document);

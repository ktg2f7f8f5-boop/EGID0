/* EGID Assistant Hub: honest local knowledge + server-side GPT/Gemini only. */
(function (window, document) {
  "use strict";
  const history = [];
  const MAX_LOCAL_HISTORY_ITEMS = 40;
  let provider = "local";
  let busy = false;
  // The assistants and ready answers that EGID enabled. null means that no server is connected.
  let team = null;
  const engines = () => (team ? team.assistants : []).filter(item => item.provider !== "EGID Knowledge");
  const localOn = () => !team || team.assistants.some(item => item.provider === "EGID Knowledge");
  const titleOf = item => tr(item.title_ar, item.title_en || item.title_ar);
  const safe = value => String(value || "").replace(/[&<>"']/g, mark => "&#" + mark.charCodeAt(0) + ";");
  const isAr = () => (document.documentElement.lang || "ar").toLowerCase().startsWith("ar");
  const tr = (ar, en) => isAr() ? ar : en;
  const routeTitles = {
    home:["الرئيسية","Home"],opps:["الفرص الصناعية","Industrial opportunities"],asset:["تفاصيل الأصل","Asset details"],
    addAsset:["إضافة أصل صناعي","Submit an industrial asset"],services:["الخدمات","Services"],project:["المشروع","Project"],
    workspace:["مساحة العمل","Workspace"],consult:["الاستشارات","Consultations"],lic:["التراخيص","Licensing"],
    admin:["الإدارة","Administration"],experts:["الخبراء","Experts"],export:["التصدير","Export"],
    comms:["التواصل","Communications"],settings:["الإعدادات","Settings"],finance:["التمويل","Finance"],
    brokerage:["الوساطة","Brokerage"],requests:["الطلبات","Requests"]
  };
  function pageContext() {
    const route = typeof window.EGID_CURRENT_ROUTE === "string" ? window.EGID_CURRENT_ROUTE : "home";
    const pair = routeTitles[route] || routeTitles.home;
    return {route:route,title:pair[isAr()?0:1],language:isAr()?"ar":"en"};
  }
  function localAnswer(question) {
    const q = String(question || "").toLowerCase();
    const p = pageContext();
    const pairs = team ? team.answers.map(item => ({keys:String(item.keywords || "").toLowerCase().split(",").map(word => word.trim()).filter(Boolean),ar:item.answer_ar,en:item.answer_en})) : [
      {keys:["egid","بوابة مصر","المنصة","platform","what is"],ar:"EGID هي منظومة مُدارة لدورة حياة الاستثمار الصناعي، وليست سوق إعلانات مفتوحًا. تبدأ الرحلة من الفرصة والعقار الصناعي، ثم التحقق والوساطة والطلب والخدمات وتأسيس المشروع وصولًا إلى التشغيل والتوسع. نشر الأصول يخضع لمراجعة EGID.",en:"EGID is a managed industrial-investment lifecycle platform, not an open listings marketplace. The journey connects industrial opportunities and property with verification, brokerage, requests, services, project setup, operation and expansion. Asset publication is subject to EGID review."},
      {keys:["عقار","أصل","فرصة","property","asset","opportunity","brokerage","وساطة"],ar:"مسار الوساطة يبدأ بتسجيل بيانات الأصل، ثم مراجعة EGID والتحقق من المستندات والبيانات، وبعدها يمكن اعتماد النشر. يلي ذلك الاستفسار والمعاينة والتفاوض وإدارة الصفقة وفق الصلاحيات. لا تعتبر بيانات المعاينة أو الأمثلة بيانات عقار معتمدة.",en:"The brokerage workflow starts with submitting property details, followed by EGID review and evidence checks. Only then can publication be approved. Inquiries, visits, negotiation and deal handling follow under controlled permissions. Preview examples are not verified property records."},
      {keys:["البيانات","المستندات","مطلوب","requirements","documents","information"],ar:"لإعداد ملف أصل صناعي، جهّز: نوع الأصل، المحافظة والمدينة والمنطقة الصناعية، العنوان أو الموقع، المساحة، نوع المعاملة (بيع/إيجار/استثمار)، السعر والعملة إن توفرا، وصفًا عربيًا وإنجليزيًا، ومستندات الملكية أو التخصيص والترخيص والمرافق عند توفرها. تُراجع المستندات بشريًا، ولا تعني إضافتها اعتمادها.",en:"For an industrial asset record, prepare: asset type, governorate, city and industrial zone, address or location, area, transaction type (sale/lease/investment), asking price and currency if available, Arabic and English descriptions, and ownership/allocation, licence and utilities evidence where available. Documents require human review; uploading them does not certify them."},
      {keys:["الخطوة التالية","بعد ذلك","next step","what next","التالي"],ar:"الخطوة التالية تعتمد على الصفحة: في صفحة الفرص راجع تفاصيل الأصل وحالة التحقق؛ في إضافة أصل أكمل الحقول المتاحة وأرسل للمراجعة؛ في المشروع حدّد المرحلة الحالية والخدمات المطلوبة ومسؤولية كل خدمة. أي إجراء اعتماد أو نشر يظل خاضعًا لموظف EGID المخوّل.",en:"The next step depends on the page: in Opportunities, review the asset details and verification state; in Submit Asset, complete available fields and submit for review; in Project, identify the current stage, required services and each service owner. Approval and publication remain restricted to authorized EGID staff."},
      {keys:["عمولة","commission","consultation fee","رسوم الاستشارة"],ar:"لا توجد نسبة وساطة عامة يجوز للمساعد تأكيدها؛ تُراجع عمولة الوساطة في التفويض/الاتفاق المعتمد وسجل الصفقة. رسوم الاستشارة منفصلة عن تكلفة الخدمة ويحددها مسؤول EGID. لا تؤكد أي مبلغ غير ظاهر في سجل معتمد.",en:"The assistant must not state a universal brokerage commission; check the approved mandate/agreement and deal record. The consultation fee is separate from service cost and set by EGID administration. Never confirm an amount absent from an approved record."},
      {keys:["استشارة","consultation","appointment","موعد"],ar:"الاستشارة مدتها الافتراضية 60 دقيقة. يحدد مسؤول EGID الرسوم، ويُرسل العميل مرجع التحويل البنكي كنص مرجعي فقط؛ هذا لا يثبت الدفع. يراجع فريق المالية التحويل يدويًا، ثم يؤكد الحجز بإجراء منفصل. الوقت المفضل للتواصل ليس موعدًا مؤكدًا.",en:"A consultation defaults to 60 minutes. EGID administration sets the fee. A bank-transfer reference is only a reference, not proof of payment. Finance manually reviews payment, then a separate action confirms the booking. A preferred contact time is not a confirmed appointment."},
      {keys:["خصوصية","موافقة","consent","privacy","حفظ رقم الهاتف"],ar:"عند إرسال طلب، يجب أن يوافق العميل صراحةً على حفظ بيانات الاتصال لغرض الرد على طلبه وفق سياسة الخصوصية وقانون حماية البيانات الشخصية المصري رقم 151 لسنة 2020. هذه الموافقة ليست موافقة تسويقية. لا تطلب بيانات لا تحتاجها لمعالجة الطلب.",en:"When submitting a request, the client must explicitly consent to retaining contact data solely to respond to the request under the privacy policy and Egypt Personal Data Protection Law 151/2020. This is not marketing consent. Do not request unnecessary data."},
      {keys:["مرحلة المشروع","مراحل المشروع","project stage","project lifecycle","رحلة المشروع"],ar:"يربط ملف المشروع المراحل التالية: الفرصة، ما قبل الجدوى، الجدوى، اختيار الموقع، الاستحواذ على الأرض أو المنشأة، التراخيص، التصميم والهندسة، التمويل، التوريد، الإنشاء والتركيب، ما قبل التشغيل، التشغيل، التوسع، ثم الإغلاق. حالة كل مرحلة تُراجع من سجل المشروع ولا تُفترض من السؤال.",en:"The central project journey links Opportunity, Pre-Feasibility, Feasibility, Site Selection, Land/Facility Acquisition, Licensing, Design & Engineering, Financing, Procurement, Construction & Installation, Pre-Operation, Operation, Expansion and Closure. Verify the current stage from the project record; do not infer it."},
      {keys:["ترخيص","license","licensing","موافقة حكومية"],ar:"تساعد EGID في تنظيم ملف التراخيص والموافقات ومتابعته وتحديد المسؤولية والمستندات والحالة. لا يضمن المساعد صدور ترخيص أو موافقة حكومية، ولا يستبدل اشتراطات الجهة الرسمية أو المراجعة القانونية والفنية المتخصصة.",en:"EGID helps organize and track licensing and approvals, responsibilities, evidence and status. The assistant cannot guarantee a government licence or approval and does not replace official authority requirements or specialist legal/technical review."},
      {keys:["خدمات","service","engineering","هندسة","finance","تمويل","logistics","لوجست"],ar:"تشمل مجالات الخدمة: الجدوى والاستشارات، التراخيص، الهندسة والتصميم والإنشاء، خطوط الإنتاج، القانون والمحاسبة والضرائب والتمويل، المشتريات، العمالة واللوجستيات، التسويق والتوزيع والتصدير، والإشراف والتشغيل والتوسع. توافر كل خدمة وحالتها يجب التحقق منهما داخل سجل EGID.",en:"Service domains include feasibility and consulting, licensing, engineering/design/construction, production lines, legal/accounting/tax/finance, procurement, workforce and logistics, marketing/distribution/export, and supervision/operation/expansion. Availability and status must be checked in EGID records."},
      {keys:["ai","ذكاء اصطناعي","وكيل","agent","مساعد"],ar:"مساعدو EGID أدوات دعم داخلية لتحليل المعرفة والعمليات وتحسين الجودة. لا يعتمدون العقارات أو المستندات ولا ينشرون الأصول أو ينفذون قرارات حساسة بصورة مستقلة؛ تظل المراجعة والاعتمادات بيد المسؤول البشري.",en:"EGID assistants support internal knowledge, operations and quality. They do not independently verify property, approve documents, publish assets or execute sensitive decisions. Human owners retain review and approval authority."}
    ];
    const hit = pairs.find(item => item.keys.some(key => q.includes(key)));
    if (hit) return isAr() ? hit.ar : hit.en;
    const title = (routeTitles[p.route] || routeTitles.home)[isAr()?0:1];
    return isAr()
      ? "المعرفة المحلية تعمل دون اتصال خارجي، لكنها لا تحتوي إجابة موثقة لهذا السؤال بعد. أنت في صفحة «"+title+"». جرّب السؤال عن EGID أو الوساطة أو بيانات الأصل أو الخدمات، أو اختر مساعدًا آخر إن كان مفعّلًا لحسابك."
      : "The offline knowledge pack does not yet contain a verified answer to this question. Current page: \""+title+"\". Ask about EGID, brokerage, asset requirements or services, or choose another assistant if one is enabled for your account.";
  }
  function append(role, content) {
    const chat = document.getElementById("egid-ai-hub-chat");
    if (!chat) return null;
    const bubble = document.createElement("div");
    bubble.className = "bub " + (role === "user" ? "me" : "bot");
    bubble.textContent = content;
    chat.appendChild(bubble);
    chat.scrollTop = chat.scrollHeight;
    return bubble;
  }
  function statusText(text) {
    const node = document.getElementById("egid-ai-hub-status");
    if (node) node.textContent = text;
  }
  function render() {
    const title = tr("المساعد الشخصي — EGID", "EGID Personal Assistant");
    const body = '<div class="egid-ai-provider" role="group" aria-label="'+tr("اختيار المساعد","Choose assistant")+'">'+
      (localOn() ? '<button type="button" data-provider="local" class="'+(provider==="local"?"sel":"")+'">🧠 '+tr("معرفة EGID","EGID knowledge")+'</button>' : "")+
      engines().map(item => '<button type="button" data-provider="'+safe(item.name)+'" title="'+safe(tr(item.purpose_ar,item.purpose_en))+'" class="'+(provider===item.name?"sel":"")+'">'+(item.kind==="Agent"?"👤 ":"✨ ")+safe(titleOf(item))+'</button>').join("")+'</div>'+
      '<p id="egid-ai-hub-status" class="note" role="status">'+(provider==="local"?tr("يجيب من الردود الجاهزة المعتمدة، ولا يرسل سؤالك خارج EGID.","Answers from the approved ready answers. Your question stays inside EGID."):tr("جارٍ فحص إعداد الخادم...","Checking server configuration..."))+'</p>'+
      '<div class="egid-ai-quick"><button type="button" data-prompt="explain">'+tr("اشرح الصفحة الحالية","Explain this page")+'</button><button type="button" data-prompt="next">'+tr("ما الخطوة التالية؟","What is next?")+'</button><button type="button" data-prompt="requirements">'+tr("ما البيانات المطلوبة؟","Required information")+'</button></div>'+
      '<div id="egid-ai-hub-chat" class="egid-ai-chat" aria-live="polite"><div class="bub bot">'+tr("مرحبًا، أنا مساعد EGID. اختر المساعد ثم اكتب سؤالك. تظهر هنا المساعدات التي فعّلتها الإدارة فقط.","Welcome to EGID Assistant. Choose an assistant, then write your question. Only the assistants enabled by management appear here.")+'</div></div>'+
      '<div class="egid-ai-compose"><textarea id="egid-ai-hub-input" rows="2" maxlength="4000" placeholder="'+tr("اكتب سؤالك...","Ask a question...")+'"></textarea><button id="egid-ai-hub-send" type="button">'+tr("إرسال","Send")+'</button></div>'+
      '<p class="egid-ai-privacy">'+tr("لا تدخل كلمات مرور أو مفاتيح أو بيانات دفع أو بيانات عملاء. معرفة EGID لا ترسل سؤالك للخارج، وباقي المساعدين يرسلون السؤال إلى مزود الذكاء الاصطناعي عبر خادم EGID.","Do not enter passwords, keys, payment data or client data. EGID knowledge sends nothing outside. The other assistants send the question to the AI provider through the EGID server.")+'</p>';
    if (typeof window.showSheet === "function") window.showSheet(title, body);
    const chat = document.getElementById("egid-ai-hub-chat");
    history.forEach(item => {
      const bubble = document.createElement("div");
      bubble.className = "bub " + (item.role === "user" ? "me" : "bot");
      bubble.textContent = item.content;
      chat.appendChild(bubble);
    });
    chat.scrollTop = chat.scrollHeight;
    document.querySelectorAll("#sheetBody [data-provider]").forEach(button => button.addEventListener("click", async event => {
      event.preventDefault();
      event.stopPropagation();
      provider = button.dataset.provider;
      render();
    }));
    document.querySelectorAll("#sheetBody [data-prompt]").forEach(button => button.addEventListener("click", event => {
      event.preventDefault();
      event.stopPropagation();
      const prompts = {
        explain:tr("اشرح الصفحة الحالية والغرض منها وطريقة استخدامها.","Explain the current page, its purpose and how to use it."),
        next:tr("ما الخطوة التالية المناسبة في الصفحة الحالية؟","What is the next appropriate step on this page?"),
        requirements:tr("ما البيانات والمستندات المطلوبة في هذه المرحلة؟","What information and documents are required at this stage?")
      };
      send(prompts[button.dataset.prompt]);
    }));
    const input = document.getElementById("egid-ai-hub-input");
    document.getElementById("egid-ai-hub-send").addEventListener("click", event => {
      event.preventDefault();
      event.stopPropagation();
      send();
    });
    input.addEventListener("keydown", event => {
      event.stopPropagation();
      if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); send(); }
    });
    if (provider !== "local") checkProvider();
  }
  async function getClient() {
    const basePath = String(window.EGID_API_BASE || "").trim();
    if (!basePath || !window.EGIDFrappeClient) throw new Error(tr("خادم EGID غير مربوط في هذه المعاينة.","EGID Frappe server is not connected in this preview."));
    const api = window.EGIDFrappeClient.create({basePath:basePath,timeoutMs:40000});
    const context = await api.getContext();
    if (!context || !context.authenticated) throw new Error(tr("يلزم تسجيل الدخول إلى EGID.","Sign in to EGID first."));
    return api;
  }
  async function checkProvider() {
    try {
      const api = await getClient();
      const status = await api.getAssistantStatus();
      const chosen = engines().find(item => item.name === provider);
      if (!chosen) return;
      statusText((chosen.provider === "Gemini" ? status.gemini_configured : status.configured)
        ? tr("المحرك مُعد على الخادم، ويتأكد الاتصال بعد أول إجابة ناجحة.","The engine is set up on the server. The connection is confirmed by the first successful answer.")
        : tr("المساعد مفعّل، لكن مفتاح المحرك غير مضبوط على الخادم.","The assistant is enabled, but the engine key is not set on the server."));
    } catch (error) { statusText(error.message || tr("تعذر التحقق من الخادم.","Could not verify the server.")); }
  }
  async function send(suggested) {
    if (busy) return;
    const input = document.getElementById("egid-ai-hub-input");
    const sendButton = document.getElementById("egid-ai-hub-send");
    const message = String(suggested || (input && input.value) || "").trim();
    if (!message) return;
    busy = true;
    if (input) { input.value = ""; input.disabled = true; }
    if (sendButton) sendButton.disabled = true;
    history.push({role:"user",content:message});
    append("user",message);
    const wait = append("assistant",tr("جارٍ إعداد الإجابة...","Preparing answer..."));
    try {
      let answer;
      if (provider === "local") answer = localAnswer(message);
      else {
        const api = await getClient();
        const chosen = engines().find(item => item.name === provider) || {};
        const payload = {message:message,history:history.slice(-9,-1),page_context:pageContext(),assistant:provider};
        const result = chosen.provider === "Gemini" ? await api.askGeminiAssistant(payload) : await api.askAssistant(payload);
        if (!result || result.ok !== true || typeof result.answer !== "string") {
          const error = new Error(result && result.message || tr("لم تُرجع الخدمة إجابة صالحة.","The provider returned no valid answer."));
          error.code = result && result.code;
          throw error;
        }
        answer = result.answer;
      }
      if (wait) wait.textContent = answer;
      history.push({role:"assistant",content:answer});
      if (history.length > MAX_LOCAL_HISTORY_ITEMS) history.splice(0, history.length - MAX_LOCAL_HISTORY_ITEMS);
      statusText(provider === "local" ? tr("المحرك المحلي يعمل — معرفة EGID المضمّنة فقط.","Local engine active — bundled EGID knowledge only.") : tr("وصل رد فعلي من المزود عبر خادم EGID.","A live provider response was received through EGID."));
    } catch (error) {
      if (wait) wait.remove();
      const messageText = error.code === "assistant_not_configured"
        ? tr("مفتاح OpenAI غير مضبوط على الخادم.","OpenAI secret is not configured on the server.")
        : error.code === "gemini_not_configured"
          ? tr("مفتاح Gemini غير مضبوط على الخادم.","Gemini secret is not configured on the server.")
          : (error.message || tr("تعذر الاتصال بالمساعد.","Assistant connection failed."));
      append("assistant",messageText);
      statusText(messageText);
      history.pop();
    } finally {
      busy = false;
      if (input) { input.disabled = false; input.focus(); }
      if (sendButton) sendButton.disabled = false;
    }
  }
  async function open() {
    const basePath = String(window.EGID_API_BASE || "").trim();
    if (!basePath || !window.EGIDFrappeClient) {
      if (typeof window.showSheet === "function") {
        window.showSheet(tr("المساعد الداخلي", "Internal assistant"),
          '<p class="note" role="status">'+tr("المساعد الداخلي غير متاح في المعاينة العامة. يلزم ربط خادم EGID والتحقق من حساب موظف مخوّل.", "The internal assistant is unavailable in the public preview. Connect EGID Frappe and verify an authorized staff account.")+'</p>');
      }
      return;
    }
    {
      try {
        const api = window.EGIDFrappeClient.create({basePath:basePath,timeoutMs:12000});
        const context = await api.getContext();
        const roles = new Set(context && Array.isArray(context.egid_roles) ? context.egid_roles : []);
        const status = await api.getAssistantStatus().catch(() => null);
        if (status && status.ok) team = {assistants:status.assistants || [],answers:status.answers || []};
        const allowed = [
          "System Manager", "EGID Verification Officer", "EGID Brokerage Officer",
          "EGID Finance Officer", "EGID Project Manager", "EGID Read Only Auditor",
          "EGID AI Operations Manager", "EGID AI Agent Supervisor"
        ];
        if (!context || !context.authenticated || !allowed.some(role => roles.has(role))) {
          if (typeof window.showSheet === "function") {
            window.showSheet(tr("المساعد الداخلي","Internal assistant"),
              '<p class="note" role="status">'+tr("هذه الأداة مخصصة لموظفي EGID والمراجعين المخولين فقط.","This tool is restricted to authorized EGID staff and reviewers.")+'</p>');
          }
          return;
        }
      } catch (_error) {
        if (typeof window.showSheet === "function") {
          window.showSheet(tr("المساعد الداخلي","Internal assistant"),
            '<p class="note" role="status">'+tr("تعذر التحقق من صلاحيات الحساب. لم يتم فتح المساعد.","Could not verify account permissions. The assistant was not opened.")+'</p>');
        }
        return;
      }
    }
    if (provider === "local" ? !localOn() : !engines().some(item => item.name === provider)) provider = localOn() ? "local" : (engines()[0] || {name:"local"}).name;
    if (!localOn() && !engines().length) {
      if (typeof window.showSheet === "function") window.showSheet(tr("المساعد الداخلي","Internal assistant"),
        '<p class="note" role="status">'+tr("لا يوجد مساعد مفعّل لحسابك الآن.","No assistant is enabled for your account now.")+'</p>');
      return;
    }
    render();
  }
  try { window.sessionStorage.removeItem("egid_v15_gemini_key"); } catch (_storageError) {}
  window.saveSessionGeminiKey = function () { statusText(tr("أوقفنا تخزين مفاتيح Gemini داخل المتصفح. يجب ضبط المفتاح سرّيًا على خادم EGID.","Browser-side Gemini keys are disabled. Configure the secret on the EGID server.")); };
  window.sendAiMessage = send;
  window.EGIDGPTAssistant = Object.freeze({open:open,send:send});
  const button = document.getElementById("aiBtn");
  if (button) button.onclick = open;
  let lastLocale = document.documentElement.lang + "|" + document.documentElement.dir;
  new MutationObserver(() => {
    const locale = document.documentElement.lang + "|" + document.documentElement.dir;
    if (locale === lastLocale) return;
    lastLocale = locale;
    if (document.getElementById("egid-ai-hub-chat")) render();
  }).observe(document.documentElement,{attributes:true,attributeFilter:["lang","dir"]});
})(window,document);

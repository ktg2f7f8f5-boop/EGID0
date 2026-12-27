/* EGID GPT Personal Assistant UI — real server-backed responses only. */
(function (window, document) {
  "use strict";

  const thread = [];
  const isAr = () => (document.documentElement.lang || "ar").toLowerCase().startsWith("ar");
  const tr = (ar, en) => isAr() ? ar : en;
  const escapeText = (value) => String(value == null ? "" : value);
  const configured = () => Boolean(String(window.EGID_API_BASE || "").trim());
  const appendBubble = (role, text) => {
    const chat = document.getElementById("egid-gpt-chat");
    if (!chat) return;
    const bubble = document.createElement("div");
    bubble.className = "bub " + (role === "user" ? "me" : "bot");
    bubble.textContent = escapeText(text);
    chat.appendChild(bubble);
    chat.scrollTop = chat.scrollHeight;
  };

  function openAssistant() {
    const status = !configured()
      ? tr("المعاينة فقط — لم يتم ربط خادم EGID.","Preview only — EGID server is not connected.")
      : tr("مساعد EGID الذكي","EGID GPT Assistant");
    const body = `
      <div class="note" id="egid-gpt-status" role="status">${status}</div>
      <div class="egid-assistant-guides" style="display:flex;gap:6px;flex-wrap:wrap;margin:8px 0;">
        <button class="pill" type="button" data-egid-guide="explain">${tr("اشرح الصفحة الحالية","Explain this page")}</button>
        <button class="pill" type="button" data-egid-guide="next">${tr("ما الخطوة التالية؟","What is my next step?")}</button>
        <button class="pill" type="button" data-egid-guide="requirements">${tr("ما البيانات المطلوبة؟","What information is needed?")}</button>
      </div>
      <div id="egid-gpt-chat" style="max-height:42vh;min-height:160px;overflow-y:auto;padding:6px 2px;" aria-live="polite">
        <div class="bub bot">${tr("مرحبًا، أنا مساعد EGID الشخصي. أستطيع مساعدتك في فهم خطوات الاستثمار الصناعي وخدمات المنصة. لا أؤكد بيانات أو إجراءات غير موجودة في سجلات EGID.","Hello. I am your EGID personal assistant. I can help explain the industrial investment journey and platform services. I will not claim records or actions that are not available in EGID.")}</div>
      </div>
      <div class="chat-bar">
        <input id="egid-gpt-input" maxlength="4000" placeholder="${tr("اكتب سؤالك للمساعد...","Ask your assistant...")}" autocomplete="off" />
        <button id="egid-gpt-send" class="chat-send" type="button">${tr("إرسال","Send")}</button>
      </div>
      <p class="note" style="font-size:12.5px;margin-top:6px;">${tr("تُرسل رسالتك إلى OpenAI API لمعالجتها والرد عليها. لا ترسل كلمات مرور أو بيانات دفع أو معلومات سرية. لا تُحفظ المحادثة كسجل دائم في EGID حاليًا.","Your message is processed by the OpenAI API to generate a reply. Do not send passwords, payment details, or secrets. EGID does not persistently store this chat at this stage.")}</p>
    `;
    if (typeof window.showSheet === "function") window.showSheet(tr("المساعد الشخصي — GPT","Personal Assistant — GPT"), body);
    const input = document.getElementById("egid-gpt-input");
    const send = document.getElementById("egid-gpt-send");
    if (send) send.addEventListener("click", () => sendMessage());
    document.querySelectorAll("[data-egid-guide]").forEach(button => {
      button.addEventListener("click", () => {
        const prompts = {
          explain: tr("اشرح لي الصفحة التي أستخدمها الآن، وما الغرض منها وكيف أستخدمها خطوة بخطوة.", "Explain the page I am using now, its purpose, and how to use it step by step."),
          next: tr("ما الخطوة التالية المناسبة لي في هذه الصفحة؟ اذكر ما يجب فعله وما الذي لا يزال غير متاح.", "What is the right next step on this page? Explain what to do and what is not yet available."),
          requirements: tr("ما البيانات والمستندات المطلوبة في هذه المرحلة؟ ميّز بين المطلوب والمؤكد وما يحتاج مراجعة EGID.", "What information and documents are needed at this stage? Distinguish requirements from items that need EGID review.")
        };
        sendMessage(prompts[button.dataset.egidGuide] || prompts.explain);
      });
    });
    if (input) input.addEventListener("keydown", event => {
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        sendMessage();
      }
    });
    const chat = document.getElementById("egid-gpt-chat");
    if (chat) {
      thread.forEach(item => appendBubble(item.role, item.content));
      chat.scrollTop = chat.scrollHeight;
    }
    if (input) input.focus();
    refreshAssistantStatus();
  }


  async function refreshAssistantStatus() {
    const status = document.getElementById("egid-gpt-status");
    if (!status) return;
    if (!configured() || !window.EGIDFrappeClient) {
      status.textContent = tr(
        "وضع المعاينة: الواجهة تعمل دون خادم Frappe. لن يتم توليد إجابات GPT في هذه النسخة.",
        "Preview mode: the interface is running without a Frappe server. GPT replies are disabled in this build."
      );
      return;
    }
    status.textContent = tr("جارٍ التحقق من خادم EGID...","Checking the EGID server...");
    try {
      const api = window.EGIDFrappeClient.create({
        basePath: String(window.EGID_API_BASE).trim(),
        timeoutMs: 12000
      });
      const context = await api.getContext();
      if (!context || !context.authenticated) {
        status.textContent = tr(
          "خادم EGID متاح. سجّل الدخول لتفعيل المساعد الشخصي.",
          "EGID server is reachable. Sign in to use the personal assistant."
        );
        return;
      }
      const readiness = await api.getAssistantStatus();
      if (!readiness || readiness.ok !== true) {
        status.textContent = tr("تعذر التحقق من إعداد المساعد على الخادم.","Could not verify assistant configuration on the server.");
      } else if (!readiness.configured) {
        status.textContent = tr(
          "خادم EGID متاح، لكن إعداد OpenAI غير مكتمل. يلزم ضبط المفتاح السري على الخادم.",
          "EGID server is reachable, but OpenAI is not configured. An administrator must set the server-side secret."
        );
      } else {
        status.textContent = tr(
          "إعداد المساعد موجود على الخادم. لم يتم تأكيد اتصال OpenAI بعد؛ يؤكده أول رد ناجح.",
          "Assistant configuration is present. OpenAI connectivity is not yet verified; the first successful reply will confirm it."
        );
      }
    } catch (error) {
      status.textContent = tr(
        "تعذر الوصول إلى خادم EGID أو التحقق من الجلسة. لم يتم إرسال سؤالك إلى GPT.",
        "Could not reach EGID or verify the session. Your question was not sent to GPT."
      );
    }
  }

  function getPageContext() {
    const current = Array.isArray(window.hist) && Number.isInteger(window.hi) ? window.hist[window.hi] : null;
    const page = document.querySelector("#main .page:last-child");
    const heading = page && page.querySelector("h1, h2, h3");
    return {
      route: typeof window.EGID_CURRENT_ROUTE === "string" ? window.EGID_CURRENT_ROUTE : "",
      title: heading ? heading.textContent.trim().slice(0, 120) : "",
      language: isAr() ? "ar" : "en"
    };
  }

  async function sendMessage(suggestedMessage) {
    const input = document.getElementById("egid-gpt-input");
    const send = document.getElementById("egid-gpt-send");
    const status = document.getElementById("egid-gpt-status");
    if (!input || !send || send.disabled) return;
    const message = String(suggestedMessage || input.value || "").trim();
    if (!message) return;
    if (!configured() || !window.EGIDFrappeClient) {
      if (status) status.textContent = tr("مساعد GPT غير متاح في المعاينة. يلزم ربط خادم Frappe وتفعيل إعداد OpenAI على الخادم.","GPT is unavailable in preview. Connect Frappe and configure OpenAI on the server.");
      return;
    }

    send.disabled = true;
    document.querySelectorAll("[data-egid-guide]").forEach(button => { button.disabled = true; });
    input.disabled = true;
    const previous = thread.slice(-8).map(item => ({ role: item.role, content: item.content }));
    thread.push({ role: "user", content: message });
    appendBubble("user", message);
    input.value = "";
    if (status) status.textContent = tr("جارٍ الاتصال بالمساعد...","Connecting to assistant...");
    try {
      const api = window.EGIDFrappeClient.create({
        basePath: String(window.EGID_API_BASE).trim(),
        timeoutMs: 40000
      });
      const context = await api.getContext();
      if (!context || !context.authenticated) {
        thread.pop();
        if (status) status.textContent = tr("يلزم تسجيل الدخول إلى حساب EGID لاستخدام المساعد الشخصي.","Sign in to your EGID account to use the personal assistant.");
        const base = String(window.EGID_API_BASE).replace(/\/+$/, "");
        (window.EGID_PREVIEW_STOP || ((path) => window.location.assign(path)))(base + "/login?redirect-to=" + encodeURIComponent(window.location.pathname + window.location.search + window.location.hash));
        return;
      }
      const result = await api.askAssistant({
        message,
        history: previous,
        page_context: getPageContext()
      });
      if (!result || result.ok !== true || typeof result.answer !== "string") {
        const err = new Error((result && result.message) || tr("خدمة المساعد غير مفعلة بعد.","Assistant service is not activated yet."));
        err.code = result && result.code;
        throw err;
      }
      thread.push({ role: "assistant", content: result.answer });
      appendBubble("assistant", result.answer);
      if (status) status.textContent = tr("متصل عبر خادم EGID","Connected through EGID server");
    } catch (error) {
      thread.pop();
      if (status) {
        status.textContent = error.code === "assistant_not_configured"
          ? tr("الخادم متصل، لكن مفتاح OpenAI لم يُضبط بعد في إعدادات الخادم السرية.","Server connected, but the OpenAI key is not configured in server secrets.")
          : tr("تعذر الحصول على رد GPT: ","Could not get a GPT response: ") + (error.message || "Unavailable");
      }
      if (typeof window.toastM === "function") window.toastM(status ? status.textContent : error.message);
    } finally {
      send.disabled = false;
      document.querySelectorAll("[data-egid-guide]").forEach(button => { button.disabled = false; });
      input.disabled = false;
      input.focus();
    }
  }

  if (typeof window.render === "function" && !window.render.__egidAssistantWrapped) {
    const previousRender = window.render;
    const trackedRender = function (name, arg, push) {
      if (typeof name === "string") window.EGID_CURRENT_ROUTE = name;
      return previousRender(name, arg, push);
    };
    trackedRender.__egidAssistantWrapped = true;
    window.render = trackedRender;
  }

  window.EGID_CURRENT_ROUTE = window.EGID_CURRENT_ROUTE || "home";
  window.sendAiMessage = sendMessage;
  const button = document.getElementById("aiBtn");
  if (button) button.onclick = openAssistant;
  window.EGIDGPTAssistant = Object.freeze({ open: openAssistant, send: sendMessage });
})(window, document);

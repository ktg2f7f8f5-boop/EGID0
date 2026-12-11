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
      <div id="egid-gpt-chat" style="max-height:48vh;min-height:180px;overflow-y:auto;padding:6px 2px;" aria-live="polite">
        <div class="bub bot">${tr("مرحبًا، أنا مساعد EGID الشخصي. أستطيع مساعدتك في فهم خطوات الاستثمار الصناعي وخدمات المنصة. لا أؤكد بيانات أو إجراءات غير موجودة في سجلات EGID.","Hello. I am your EGID personal assistant. I can help explain the industrial investment journey and platform services. I will not claim records or actions that are not available in EGID.")}</div>
        ${thread.map(item => `<div class="bub ${item.role === "user" ? "me" : "bot"}">${window.EGIDAssistantEscape ? window.EGIDAssistantEscape(item.content) : ""}</div>`).join("")}
      </div>
      <div class="chat-bar">
        <input id="egid-gpt-input" maxlength="4000" placeholder="${tr("اكتب سؤالك للمساعد...","Ask your assistant...")}" autocomplete="off" />
        <button id="egid-gpt-send" class="chat-send" type="button">${tr("إرسال","Send")}</button>
      </div>
      <p class="note" style="font-size:11px;margin-top:6px;">${tr("لا ترسل كلمات مرور أو بيانات دفع أو معلومات سرية. المحادثة لا تُحفظ في سجل دائم حاليًا.","Do not send passwords, payment details, or secrets. Chats are not persistently stored at this stage.")}</p>
    `;
    if (typeof window.showSheet === "function") window.showSheet(tr("المساعد الشخصي — GPT","Personal Assistant — GPT"), body);
    const input = document.getElementById("egid-gpt-input");
    const send = document.getElementById("egid-gpt-send");
    if (send) send.addEventListener("click", sendMessage);
    if (input) input.addEventListener("keydown", event => {
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        sendMessage();
      }
    });
    const chat = document.getElementById("egid-gpt-chat");
    if (chat) chat.scrollTop = chat.scrollHeight;
    if (input) input.focus();
  }

  async function sendMessage() {
    const input = document.getElementById("egid-gpt-input");
    const send = document.getElementById("egid-gpt-send");
    const status = document.getElementById("egid-gpt-status");
    if (!input || !send) return;
    const message = input.value.trim();
    if (!message) return;
    if (!configured() || !window.EGIDFrappeClient) {
      if (status) status.textContent = tr("مساعد GPT غير متاح في المعاينة. يلزم ربط خادم Frappe وتفعيل إعداد OpenAI على الخادم.","GPT is unavailable in preview. Connect Frappe and configure OpenAI on the server.");
      return;
    }

    send.disabled = true;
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
        window.location.assign(base + "/login?redirect-to=" + encodeURIComponent(window.location.pathname + window.location.search + window.location.hash));
        return;
      }
      const result = await api.askAssistant({ message, history: previous });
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
      input.disabled = false;
      input.focus();
    }
  }

  window.sendAiMessage = sendMessage;
  const button = document.getElementById("aiBtn");
  if (button) button.onclick = openAssistant;
  window.EGIDGPTAssistant = Object.freeze({ open: openAssistant, send: sendMessage });
})(window, document);

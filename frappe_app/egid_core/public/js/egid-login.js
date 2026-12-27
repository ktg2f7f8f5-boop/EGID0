/* Sign-in page: phones in one written form, and password recovery by a code sent to the phone. */
(function () {
  "use strict";
  if (window.location.pathname !== "/login") return;
  const tr = (arabic, english) => document.documentElement.lang === "en" ? english : arabic;
  const phoneForm = (value) => {
    const text = value.replace(/[٠-٩]/g, (digit) => "٠١٢٣٤٥٦٧٨٩".indexOf(digit)).replace(/[\s().-]/g, "").replace(/^00/, "+");
    const local = text.match(/^(?:\+?20)?0?(1[0125]\d{8})$/);
    return local ? "0" + local[1] : value;
  };
  const call = (method, args) => window.frappe.call({ method: "egid_core.api.v1.account_security." + method, args, type: args ? "POST" : "GET" }).then((reply) => reply.message);

  // Someone who lost the authenticator uses a one-time code, then signs in again to set up a new one.
  function offerRecoveryCode() {
    const step = document.getElementById("otp_div");
    if (!step || document.getElementById("egid-lost-device")) return;
    const open = Object.assign(document.createElement("button"), { type: "button", id: "egid-lost-device", className: "es-button w-full", textContent: tr("فقدت تطبيق المصادقة؟", "Lost your authenticator?") });
    open.style.marginTop = "12px";
    step.parentElement.append(open);
    open.addEventListener("click", () => {
      const code = Object.assign(document.createElement("input"), { className: "form-control", id: "egid-lost-code", autocomplete: "off", dir: "ltr", placeholder: tr("كود الاسترداد", "Recovery code") });
      const send = Object.assign(document.createElement("button"), { type: "button", className: "es-button w-full", textContent: tr("استخدم الكود", "Use the code") });
      code.setAttribute("aria-label", code.placeholder);
      code.style.margin = "12px 0";
      open.replaceWith(code, send);
      code.focus();
      send.addEventListener("click", () => {
        send.disabled = true;
        call("use_recovery_code", { tmp_id: window.frappe.get_cookie("tmp_id") || "", code: code.value }).then((reply) => {
          const done = document.createElement("p");
          done.setAttribute("role", "status");
          done.textContent = reply.message;
          send.replaceWith(done);
          code.remove();
          setTimeout(() => window.location.assign("/login"), 4000);
        }, () => { send.disabled = false; });
      });
    });
  }

  function setup() {
    new MutationObserver(offerRecoveryCode).observe(document.body, { childList: true, subtree: true });
    const signIn = document.getElementById("login_email");
    if (signIn) signIn.addEventListener("change", () => { signIn.value = phoneForm(signIn.value.trim()); });
    const forgot = document.querySelector(".form-forgot");
    if (!forgot) return;
    const box = document.createElement("div");
    box.id = "egid-phone-recovery";
    box.style.cssText = "display:flex;flex-direction:column;gap:10px;margin-top:18px";
    let asked = false;
    const load = () => {
      if (asked || window.location.hash !== "#forgot") return;
      asked = true;
      forgot.after(box);
      call("get_recovery_options").then((ready) => {
        const note = (text) => { const node = document.createElement("p"); node.className = "text-p-sm"; node.textContent = text; box.append(node); };
        if (!ready.email) note(tr("الاستعادة بالبريد غير مفعّلة بعد. تواصل مع EGID.", "Recovery by email is not active yet. Contact EGID."));
        if (!ready.phone) { note(tr("الاستعادة برقم الهاتف غير مفعّلة بعد.", "Recovery by phone is not active yet.")); return; }
        const input = (id, label, options) => {
          const title = document.createElement("label");
          title.htmlFor = id;
          title.textContent = label;
          const field = Object.assign(document.createElement("input"), { id, className: "form-control", ...options });
          box.append(title, field);
          return field;
        };
        const button = (text) => { const node = Object.assign(document.createElement("button"), { type: "button", className: "es-button w-full", textContent: text }); box.append(node); return node; };
        const phone = input("egid-recovery-phone", tr("أو استعد كلمة المرور برقم الهاتف", "Or recover the password by phone"), { type: "tel", autocomplete: "tel", inputMode: "tel" });
        const send = button(tr("أرسل الرمز", "Send the code"));
        const status = document.createElement("p");
        status.setAttribute("role", "status");
        box.append(status);
        let code;
        send.addEventListener("click", () => {
          send.disabled = true;
          call("request_phone_code", { phone: phone.value }).then((result) => {
            status.textContent = result.message;
            if (code) return;
            code = input("egid-recovery-code", tr("الرمز المكوّن من 6 أرقام", "The 6-digit code"), { type: "text", autocomplete: "one-time-code", inputMode: "numeric", maxLength: 6 });
            const confirm = button(tr("تأكيد الرمز", "Confirm the code"));
            confirm.addEventListener("click", () => {
              confirm.disabled = true;
              call("confirm_phone_code", { phone: phone.value, code: code.value })
                .then((reply) => window.location.assign(reply.link), () => { confirm.disabled = false; });
            });
            code.focus();
          }, () => {}).then(() => { send.disabled = false; });
        });
      });
    };
    window.addEventListener("hashchange", load);
    load();
  }
  window.frappe.ready(setup);
})();

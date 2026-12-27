/* A staff member creates their own one-time codes for a lost authenticator. */
frappe.ui.form.on("User", {
  refresh(frm) {
    if (frm.doc.name !== frappe.session.user || frm.doc.user_type !== "System User" || !cint(frappe.sys_defaults.enable_two_factor_auth)) return;
    frm.add_custom_button(__("Recovery Codes"), () => frappe.confirm(__("New codes cancel the old ones. Continue?"), () => {
      frappe.call({ method: "egid_core.api.v1.account_security.create_recovery_codes", type: "POST" }).then(({ message }) => frappe.msgprint({
        title: __("Recovery Codes"),
        message: `<p>${__("Keep these codes on paper, away from your phone. Each one works once, and they are not shown again.")}</p><pre dir="ltr">${message.codes.map(frappe.utils.escape_html).join("\n")}</pre>`,
      }));
    }));
  },
});

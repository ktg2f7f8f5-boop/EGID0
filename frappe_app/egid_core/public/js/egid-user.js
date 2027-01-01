/* A staff member creates their own one-time codes for a lost authenticator. */
const tell = (frm, about, text, color) => { // above the tabs. The dashboard of this form is in its last tab, where nobody looks
  frm.layout.wrapper.find(`[data-egid="${about}"]`).remove(); // two refreshes, one answer each
  frm.layout.show_message(text, color, true);
  frm.layout.message.children().last().attr("data-egid", about);
};
const askForMoneySeat = (frm) => frappe.prompt([
  { fieldname: "password", fieldtype: "Password", label: __("Current Password"), reqd: 1, no_strength: 1 },
  { fieldname: "new_password", fieldtype: "Password", label: __("New Password"), reqd: 1, description: __("Choose a password that nobody else knows and that was not used before.") },
], (values) => frappe.call({ method: "egid_core.api.v1.money_seats.ask_for_money_seat", type: "POST", freeze: true, args: values }).then(({ message }) => {
  const told = frappe.msgprint({
    title: __("Code for the Owner"),
    message: `<p>${__("Tell the owner this code yourself, by phone or face to face. Do not write it in a message. It is not shown again.")}</p><pre dir="ltr">${frappe.utils.escape_html(message.code)}</pre>`,
  });
  told.onhide = () => window.location.reload(); // the new password opened a new session
}), __("Confirm My Account for Money"));

frappe.ui.form.on("User", {
  refresh(frm) {
    frm.layout.wrapper.find("[data-egid]").remove();
    if (!frm.is_new() && (frm.doc.name === frappe.session.user || frappe.user.has_role("System Manager")) && !["Administrator", "Guest"].includes(frm.doc.name)) {
      frappe.call({ method: "egid_core.api.v1.role_grants.roles_of_account", type: "GET", args: { account: frm.doc.name } }).then(({ message }) => {
        if (message.waiting.length) tell(frm, "waiting", __("Waiting for the owner: {0}", [message.waiting.map((role) => __(role)).join(", ")]), "orange");
        if (!message.not_asked.length) return;
        tell(frm, "without", __("Without an approval: {0}", [message.not_asked.map((role) => __(role)).join(", ")]), "red");
        if (frm.doc.name !== frappe.session.user) frm.add_custom_button(__("Ask the Owner for These Roles"), () => frappe.prompt([{ fieldname: "note", fieldtype: "Small Text", label: __("Reason"), reqd: 1 }],
          (values) => frappe.call({ method: "egid_core.api.v1.role_grants.ask_for_roles", type: "POST", freeze: true, args: { account: frm.doc.name, ...values } }).then(() => frm.reload_doc()), __("Ask the Owner for These Roles")));
      });
    }
    if (frm.doc.name === frappe.session.user && frm.doc.user_type === "System User") { // without a seat some roles are not in the list of the session, so the server says who needs one
      frappe.call({ method: "egid_core.api.v1.money_seats.my_money_seat", type: "GET" }).then(({ message }) => {
        if (!message || !message.needed) return;
        tell(frm, "money", __("Money: {0}", [__(message.status)]), message.status === "Confirmed" ? "green" : "orange");
        if (message.owner && message.signed_in_with_password) frm.add_custom_button(__("Enter My Password Again"), () => frappe.prompt(
          [{ fieldname: "password", fieldtype: "Password", label: __("Current Password"), reqd: 1, no_strength: 1 }],
          (values) => frappe.call({ method: "egid_core.api.v1.money_seats.enter_password_again", type: "POST", freeze: true, args: values })
            .then(() => frappe.show_alert({ message: __("You can change your sign-in for five minutes. Afterwards you sign in again."), indicator: "green" })), __("Enter My Password Again")));
        if (message.status !== "Confirmed") frm.add_custom_button(__("Confirm My Account for Money"), () => askForMoneySeat(frm));
      });
    }
    if (frm.doc.name !== frappe.session.user || frm.doc.user_type !== "System User" || !cint(frappe.sys_defaults.enable_two_factor_auth)) return;
    frm.add_custom_button(__("Recovery Codes"), () => frappe.confirm(__("New codes cancel the old ones. Continue?"), () => {
      frappe.call({ method: "egid_core.api.v1.account_security.create_recovery_codes", type: "POST" }).then(({ message }) => frappe.msgprint({
        title: __("Recovery Codes"),
        message: `<p>${__("Keep these codes on paper, away from your phone. Each one works once, and they are not shown again.")}</p><pre dir="ltr">${message.codes.map(frappe.utils.escape_html).join("\n")}</pre>`,
      }));
    }));
  },
});

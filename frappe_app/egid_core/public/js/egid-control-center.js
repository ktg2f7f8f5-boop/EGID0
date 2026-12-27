/* Sign-in protection, shown to the owner and the system manager. */
frappe.ui.form.on("EGID Control Center", {
  refresh(frm) {
    if (!["EGID Owner", "System Manager"].some((role) => frappe.user.has_role(role))) return;
    const method = "egid_core.api.v1.account_security.";
    frm.add_custom_button(__("Sign-in Protection"), () => {
      frappe.call({ method: method + "get_security_status", type: "GET" }).then(({ message: now }) => {
        const state = (on) => on ? __("Active") : __("Not active yet");
        const dialog = new frappe.ui.Dialog({
          title: __("Sign-in Protection"),
          fields: [{ fieldtype: "HTML", options: [
            [__("Password recovery by email"), now.email], [__("Password recovery by phone"), now.sms],
            [__("Sign in with a phone number"), now.phone_sign_in], [__("Two-step sign-in for staff"), now.two_step],
          ].map(([name, on]) => `<p>${on ? "✅" : "⏳"} ${frappe.utils.escape_html(name)}: <b>${state(on)}</b></p>`).join("") }],
          primary_action_label: now.two_step ? __("Turn off two-step sign-in") : __("Turn on two-step sign-in"),
          primary_action() {
            frappe.confirm(__("This changes sign-in for every staff account. Continue?"), () => {
              frappe.call({ method: method + "set_two_step", args: { enabled: now.two_step ? 0 : 1 } }).then(() => dialog.hide());
            });
          },
        });
        if (now.two_step) dialog.set_secondary_action_label(__("Reset a staff authenticator"));
        if (now.two_step) dialog.set_secondary_action(() => frappe.prompt([
          { fieldname: "account", label: __("Staff Email"), fieldtype: "Data", options: "Email", reqd: 1 },
          { fieldname: "reason", label: __("Reason"), fieldtype: "Small Text", reqd: 1, description: __("Confirm the person's identity by a call or in person first.") },
        ], (values) => frappe.call({ method: method + "reset_staff_authenticator", args: values })
          .then(() => frappe.show_alert({ message: __("The authenticator was reset. A new setup code is sent at the next sign-in."), indicator: "green" })), __("Reset a staff authenticator")));
        dialog.show();
      });
    });
  },
});

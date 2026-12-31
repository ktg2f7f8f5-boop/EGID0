/* A scheduled report goes out as a link, and only to people whom the owner approved for it. */
frappe.ui.form.on("Auto Email Report", {
  refresh(frm) {
    if (frm.is_new()) return;
    frm.set_intro(__("Each recipient gets a link, not the report itself. The owner approves each of them, for this content and for a time."), "blue");
    frm.add_custom_button(__("Ask for a Recipient"), () => {
      if (frm.is_dirty()) return frappe.msgprint(__("Save your changes first."));
      frappe.prompt([
        { fieldname: "recipient", fieldtype: "Select", label: __("Recipient"), options: (frm.doc.email_to || "").split(/\s+/).filter(Boolean), reqd: 1 },
        { fieldname: "days", fieldtype: "Int", label: __("Days"), default: 90, reqd: 1 },
        { fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
      ], (args) => frappe.call({ method: "egid_core.api.v1.report_recipients.ask_for_recipient", type: "POST", freeze: true, args: { auto_report: frm.doc.name, ...args } })
        .then(({ message }) => frappe.show_alert({ message: `${message.name}: ${__(message.status)}`, indicator: "green" })), __("Ask for a Recipient"));
    });
  },
});

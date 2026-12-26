/* The conversation with the client, opened from the request. */
frappe.ui.form.on("EGID Service Request", {
  refresh(frm) {
    if (frm.is_new()) return;
    const group = __("Conversation");
    if (frappe.model.can_read("EGID Request Message")) {
      frm.add_custom_button(__("Show messages"), () => frappe.set_route("List", "EGID Request Message", { service_request: frm.doc.name }), group);
    }
    if (!frappe.user.has_role("EGID Project Manager") && !frappe.user.has_role("EGID Brokerage Officer")) return;
    frm.add_custom_button(__("Write an official reply"), () => frappe.prompt(
      [{ fieldname: "body", label: __("Message Text"), fieldtype: "Text", reqd: 1 }],
      ({ body }) => frappe.call({
        method: "egid_core.api.v1.messages.write_reply", type: "POST", args: { service_request: frm.doc.name, body }, freeze: true,
        callback: ({ message }) => frappe.set_route("Form", "EGID Request Message", message.name),
      }), __("Write an official reply")), group);
  },
});

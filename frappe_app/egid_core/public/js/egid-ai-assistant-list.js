/* The one step that stops every assistant and agent that sends questions outside EGID. */
frappe.listview_settings["EGID AI Assistant"] = {
  onload(listview) {
    if (!["EGID Owner", "EGID AI Operations Manager", "EGID AI Agent Supervisor"].some((role) => frappe.user.has_role(role))) return;
    listview.page.add_inner_button(__("Stop All Outside Engines"), () => frappe.prompt(
      [{ fieldname: "note", label: __("Reason"), fieldtype: "Small Text", reqd: 1 }],
      ({ note }) => frappe.call({
        method: "egid_core.api.v1.ai_team.stop_outside_engines", type: "POST", freeze: true, args: { note },
        callback: ({ message }) => { frappe.show_alert(__("Stopped: {0}", [message.stopped])); listview.refresh(); },
      }), __("Stop All Outside Engines")));
  },
};

/* Frappe Desk actions for one message. The writer, the reviewer and the approver are different people; the server checks it. */
frappe.ui.form.on("EGID Request Message", {
  refresh(frm) {
    const { kind, status, author, name, service_request: request, body } = frm.doc;
    const has = (role) => frappe.user.has_role(role);
    const run = (method, args) => frappe.call({
      method: "egid_core.api.v1.messages." + method, type: "POST", args: { name, ...args }, freeze: true, callback: () => frm.reload_doc(),
    });
    const button = (label, action) => frm.add_custom_button(__(label), action);
    const withReason = (title, action) => () => frappe.prompt(
      [{ fieldname: "reason", label: __("Reason"), fieldtype: "Small Text", reqd: 1 }], (values) => action(values.reason), __(title));
    const decide = (method, approve) => {
      button(approve, () => frappe.confirm(__(approve) + "?", () => run(method, { decision: "Approved" })));
      button("Reject", withReason("Reject", (reason) => run(method, { decision: "Rejected", reason })));
    };
    if (kind === "Client Message") {
      if (status === "New" && (has("EGID Project Manager") || has("EGID Brokerage Officer"))) button("Mark as read", () => run("mark_read"));
      return;
    }
    if (author === frappe.session.user) {
      if (["Draft", "Rejected"].includes(status)) button("Edit the reply", () => frappe.prompt(
        [{ fieldname: "body", label: __("Message Text"), fieldtype: "Text", reqd: 1, default: body }],
        (values) => run("write_reply", { service_request: request, body: values.body }), __("Edit the reply")));
      if (status === "Draft") button("Send for review", () => run("submit_reply"));
      if (["Draft", "Pending Review", "Reviewed", "Rejected"].includes(status)) button("Withdraw", withReason("Withdraw", (reason) => run("withdraw_reply", { reason })));
      return;
    }
    if (status === "Pending Review" && has("EGID Verification Officer")) decide("review_reply", "Approve the review");
    if (status === "Reviewed" && (has("EGID Owner") || has("EGID Project Manager"))) decide("approve_reply", "Approve and send to client");
  },
});

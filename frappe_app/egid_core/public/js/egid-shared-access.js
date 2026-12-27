/* Frappe Desk actions: the manager approves first, then the owner. */
if (!window.egidSharedAccessActions) for (const doctype of ["EGID Shared Access", "EGID Company Member"]) frappe.ui.form.on(doctype, {
  refresh(frm) {
    if (frm.is_new()) return;
    const manager = frappe.user.has_role("EGID Project Manager");
    const owner = frappe.user.has_role("EGID Owner");
    const status = frm.doc.status;
    if (status !== "Draft") frm.disable_form();
    const run = (method, args) => frappe.call({
      method: "egid_core.api.v1.shared_access." + method,
      args: { name: frm.doc.name, doctype, ...args }, freeze: true, callback: () => frm.reload_doc(),
    });
    const button = (label, action) => frm.add_custom_button(__(label), action, __("EGID Review"));
    const withReason = (title, action) => () => frappe.prompt(
      [{ fieldname: "reason", label: __("Reason"), fieldtype: "Small Text", reqd: 1 }],
      (values) => action(values.reason), __(title));
    if (status === "Draft" && manager) {
      button("Approve and send to owner", () => {
        if (frm.is_dirty()) return frappe.msgprint(__("Save your changes first."));
        frappe.prompt([
          { fieldname: "employment_verified", label: __("Both Work for This Company, Verified"), fieldtype: "Check", reqd: 1 },
          { fieldname: "records_owner_agreed", label: __("Records Owner Agreed to Share"), fieldtype: "Check", reqd: 1 },
        ], (values) => run("manager_approve", values), __("Approve and send to owner"));
      });
    }
    if (status === "Awaiting Owner" && owner) {
      button("Approve access", () => frappe.prompt([
        { fieldtype: "HTML", options: `<p>${doctype === "EGID Company Member"
          ? __("This employee will see the requests and projects of the company, and colleagues will see theirs. Approve?")
          : __("This colleague will see a summary of the other account's requests and projects. Approve?")}</p>` },
        { fieldname: "conditions_confirmed", label: __("I reviewed the reason and the manager's checks"), fieldtype: "Check", reqd: 1 },
      ], (values) => run("owner_decide", { decision: "Approved", ...values }), __("Approve access")));
      button("Reject access", withReason("Reject access", (reason) => run("owner_decide", { decision: "Rejected", reason })));
    }
    if ((status === "Awaiting Owner" || status === "Active") && (manager || owner)) {
      button("Revoke access", withReason("Revoke access", (reason) => run("revoke", { reason })));
    }
  },
});
// Both forms load this file, so the buttons are registered once.
window.egidSharedAccessActions = true;

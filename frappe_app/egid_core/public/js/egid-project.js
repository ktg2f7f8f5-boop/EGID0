/* Frappe Desk actions for a project: its path, its steps, documented stops and sub-projects. The server checks every step. */
frappe.ui.form.on("EGID Project", {
  setup(frm) {
    frm.set_query("parent_project", () => ({ filters: { name: ["!=", frm.doc.name || ""], project_status: ["not in", ["Completed", "Cancelled", "Archived"]] } }));
    frm.set_query("prerequisite_project", () => ({ filters: { name: ["!=", frm.doc.name || ""] } }));
  },
  refresh(frm) {
    const doc = frm.doc;
    if (frm.is_new() || ["Completed", "Cancelled", "Archived"].includes(doc.project_status)) return;
    const manager = frappe.user.has_role("EGID Project Manager");
    const verifier = frappe.user.has_role("EGID Verification Officer");
    if (!manager && !verifier) return;
    const run = (method, args) => {
      if (frm.is_dirty()) return frappe.msgprint(__("Save your changes first."));
      return frappe.call({
        method: "egid_core.api.v1.projects." + method, type: "POST",
        args: { project: doc.name, ...args }, freeze: true, callback: () => frm.reload_doc(),
      });
    };
    const button = (label, action) => frm.add_custom_button(__(label), action, __("Project path"));
    const askStop = (title, action) => frappe.prompt(
      ["cause", "reason", "responsible_party", "responsible_name", "required_action", "review_date", "delay_impact", "management_decision"].map((name) => {
        const { fieldname, label, fieldtype, options, reqd, description } = frappe.meta.get_docfield("EGID Project Stop", name);
        return { fieldname, label: __(label), fieldtype, options, reqd, description: __(description || "") };
      }), (values) => action(JSON.stringify(values)), title);
    const note = (label, action) => frappe.prompt([{ fieldname: "note", label: __(label), fieldtype: "Small Text", reqd: 1 }], (values) => action(values.note));
    const steps = doc.milestones || [];
    const choice = (row) => ({ value: row.name, label: `${row.step_code} · ${row.milestone_title} (${__(row.status)})` });

    if (manager && !steps.length) {
      button("Apply project path", () => frappe.confirm(
        __("Add the ready steps of this project type? Each step waits for the one before it."), () => run("apply_egid_project_path")));
    }
    if (steps.length) {
      const next = {
        "Not Started": manager ? ["In Progress", "Deferred"] : [],
        "In Progress": [...(verifier ? ["Completed"] : []), ...(manager ? ["Blocked", "Deferred"] : [])],
        "Blocked": manager ? ["In Progress", "Deferred"] : [],
        "Deferred": manager ? ["Not Started", "In Progress"] : [],
      };
      button("Update a step", () => {
        const open = steps.filter((row) => (next[row.status] || []).length);
        if (!open.length) return frappe.msgprint(__("No step can change now."));
        const dialog = new frappe.ui.Dialog({
          title: __("Update a step"),
          fields: [
            { fieldname: "milestone", label: __("Step"), fieldtype: "Select", options: open.map(choice), reqd: 1,
              onchange: () => {
                const row = open.find((item) => item.name === dialog.get_value("milestone"));
                dialog.set_df_property("status", "options", row ? next[row.status].map((value) => ({ value, label: __(value) })) : []);
              } },
            { fieldname: "status", label: __("New status"), fieldtype: "Select", options: [], reqd: 1 },
            { fieldname: "delay_reason", label: __("Delay Reason"), fieldtype: "Small Text", depends_on: "eval:doc.status=='Completed'",
              description: __("Shown to the client. Needed only when the step ends after its date.") },
          ],
          primary_action_label: __("Update"),
          primary_action({ milestone, status, delay_reason }) {
            dialog.hide();
            const row = open.find((item) => item.name === milestone);
            const send = (extra) => run("update_egid_project_milestone", { milestone, status, delay_reason, ...extra });
            if (status === "Blocked") askStop(__("Stop step {0}", [row.step_code]), (stop) => send({ stop }));
            else if (row.status === "Blocked") note("How It Was Resolved", (milestone_note) => send({ milestone_note }));
            else send();
          },
        });
        dialog.show();
      });
      if (manager) button("Change step dependencies", () => frappe.prompt([
        { fieldname: "milestone", label: __("Step"), fieldtype: "Select", options: steps.map(choice), reqd: 1 },
        { fieldname: "depends_on", label: __("Starts After Steps"), fieldtype: "Data", description: __("Step codes separated by commas, for example S01, S02.") },
        { fieldname: "milestone_note", label: __("Reason"), fieldtype: "Small Text", reqd: 1 },
      ], (values) => run("update_egid_project_milestone", { depends_on: "", ...values }), __("Change step dependencies")));
    }
    if (!manager) return;
    if (["Active", "Under Review"].includes(doc.project_status)) {
      button("Stop the project", () => askStop(__("Stop the project"), (stop) => run("transition_egid_project", { project_status: "On Hold", stop })));
    }
    if (doc.project_status === "On Hold") {
      button("Resume the project", () => note("How It Was Resolved", (text) => run("transition_egid_project", { project_status: "Active", note: text })));
    }
    button("Add a sub-project", () => frappe.new_doc("EGID Project", {
      parent_project: doc.name, client_name: doc.client_name, company_name: doc.company_name,
      client_phone: doc.client_phone, client_email: doc.client_email,
    }));
    button("Sub-projects", () => frappe.set_route("List", "EGID Project", { parent_project: doc.name }));
  },
});

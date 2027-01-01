/* Only listed activities can classify an asset. A calculated plot can be drawn, shown on the map, printed and exported. */
frappe.ui.form.on("EGID Industrial Asset", {
  setup(frm) {
    frm.set_query("industrial_activity", () => ({ filters: { kind: "Industrial Activity", enabled: 1 } }));
  },
  refresh(frm) {
    if (frm.is_new()) return;
    frm.add_custom_button(__("Plot Drawing and Map"), () => frappe.require("/assets/egid_core/portal/frontend/egid-plot.js", () => {
      const tools = window.EGIDPlot, lang = frappe.boot.lang === "en" ? "en" : "ar", style = "btn btn-default btn-sm";
      const plot = tools.fromAsset(frm.doc, { lang, button: style, drawing: true });
      const dialog = new frappe.ui.Dialog({ title: __("Plot Drawing and Map"), size: "large", fields: [{ fieldname: "plot", fieldtype: "HTML" }] });
      const box = dialog.fields_dict.plot.$wrapper;
      box.html(plot ? tools.html(plot) : `<p>${__("This asset has no calculated boundary yet. Calibrate it from the asset review page.")}</p>
        ${tools.links(frm.doc.latitude, frm.doc.longitude, frm.doc.asset_title, lang, style)}`);
      dialog.show();
      dialog.$wrapper.one("shown.bs.modal", () => plot && tools.mount(box[0], plot));
    }));
    const mine = { "EGID Project Manager": ["Supervisor Review"], "EGID Owner": ["Owner Approval"],
      "EGID Verification Officer": ["Identity and Ownership", "Legal Deed", "Survey and Boundaries", "Current Licences", "Utilities and Power", "Environmental Requirements",
        "Civil Defence", "Site Inspection", "Reference Valuation", "Final Document Check"] };
    const role = Object.keys(mine).find((name) => frappe.user_roles.includes(name));
    if (role && frm.doc.publication_status !== "Published") frm.add_custom_button(__("Record a Check"), () => {
      const steps = mine[role], done = Object.fromEntries((frm.doc.review_steps || []).map((row) => [row.step, row.result]));
      const options = (values) => values.map((value) => ({ value, label: __(value) }));
      frappe.prompt([
        { fieldname: "step", label: __("Approval Step"), fieldtype: "Select", reqd: 1, options: options(steps), default: steps.find((step) => !done[step]) || steps[0],
          description: role === "EGID Verification Officer" ? __("The survey and the current licence pass by themselves after their own approval. Enter them here only when they are not applicable.") : "" },
        { fieldname: "result", label: __("Result"), fieldtype: "Select", reqd: 1, options: options(role === "EGID Verification Officer" ? ["Passed", "Not Applicable", "Failed"] : ["Passed", "Failed"]) },
        { fieldname: "note", label: __("Note"), fieldtype: "Small Text", description: __("Required unless the check passed. Staff only.") },
      ], (values) => frappe.call({ method: "egid_core.asset_steps.record_step", args: { asset: frm.doc.name, ...values, egid_seen: [frm.doctype, frm.doc.name, frm.doc.modified].join("|") }, freeze: true }).then(() => frm.reload_doc()),
      __("Record a Check"), __("Save"));
    });
    if (frappe.user.has_role(["EGID Verification Officer", "System Manager"])) frm.add_custom_button(__("Asset Review"), () => frappe.set_route("egid-asset-review"));
  },
});

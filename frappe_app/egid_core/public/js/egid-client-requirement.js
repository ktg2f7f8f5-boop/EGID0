/* Published assets ordered by how far they meet this client's requirement. */
frappe.ui.form.on("EGID Client Requirement", {
  refresh(frm) {
    if (frm.is_new()) return;
    frm.add_custom_button(__("Matching Assets"), () => {
      frappe.call({ method: "egid_core.api.v1.requirements.get_requirement_matches", args: { requirement: frm.doc.name }, type: "GET" }).then(({ message }) => {
        const safe = frappe.utils.escape_html;
        const label = (field) => __({ city: "City", minimum_area_sqm: "Area", maximum_budget: "Budget" }[field] || frappe.meta.get_label(frm.doctype, field));
        const names = (text, fields) => fields.length ? `<div class="text-muted small">${text}: ${fields.map((field) => safe(label(field))).join(" · ")}</div>` : "";
        frappe.msgprint({
          title: __("Matching Assets"), wide: true,
          message: message.items.map((row) => `<div class="mb-3"><b>${row.percent}%</b> <a href="/desk/egid-industrial-asset/${encodeURIComponent(row.asset)}">${safe(frappe.boot.lang === "ar" ? row.title_ar : row.title_en)}</a>
            ${names(__("Matches"), row.matched)}${names(__("Does not match"), row.unmatched)}${names(__("Not recorded"), row.not_recorded)}</div>`).join("") || __("No published asset matches this requirement."),
        });
      });
    });
  },
});

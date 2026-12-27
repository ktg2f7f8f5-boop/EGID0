/* The owner or the auditor compares the governance log with its daily seals. */
for (const doctype of ["EGID Governance Log", "EGID Log Seal"]) {
  frappe.listview_settings[doctype] = {
    onload(list) {
      list.page.add_inner_button(__("Check the Log Seals"), () => frappe.call({ method: "egid_core.log_seal.verify_log", type: "GET", freeze: true }).then(({ message }) => {
        const safe = (value) => frappe.utils.escape_html(String(value));
        const counted = `<p>${__("{0} records in {1} seals were checked.", [safe(message.entries), safe(message.seals)])}</p>`;
        frappe.msgprint({ title: __("Check the Log Seals"), indicator: message.broken.length ? "red" : message.seals ? "green" : "orange", message: message.broken.length
          ? `<p>${__("The log was changed outside the system in these periods:")}</p><ul>${message.broken.map((row) => `<li><bdi>${safe(row.from)} – ${safe(row.until)}</bdi>: ${__("{0} records were sealed, {1} are found now.", [safe(row.sealed), safe(row.found)])}</li>`).join("")}</ul>${counted}`
          : message.seals ? `<p>${__("The log matches all its seals.")}</p>${counted}` : `<p>${__("There is no seal yet. The daily run writes the first one.")}</p>` });
      }));
    },
  };
}

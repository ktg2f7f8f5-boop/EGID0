/* The owner decides here from which amount on a deal needs the owner, and who confirms the deals that the owner wrote. The server checks again. */
frappe.listview_settings["EGID Deal Rule"] = {
  onload(list) {
    if (!frappe.user_roles.includes("EGID Owner")) return;
    const reason = { fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 };
    const ask = (label, method, fields) => list.page.add_inner_button(__(label), () => frappe.prompt([...fields, reason],
      (args) => frappe.call({ method: `egid_core.api.v1.deal_rules.${method}`, type: "POST", freeze: true, args }).then(() => list.refresh()), __(label)));
    ask("Set the Limit", "set_deal_limit", [
      { fieldname: "amount", fieldtype: "Float", label: __("Amount"), reqd: 1 },
      { fieldname: "currency", fieldtype: "Select", label: __("Currency"), options: ["EGP", "USD", "EUR"], default: "EGP", reqd: 1 },
      { fieldname: "effective_from", fieldtype: "Datetime", label: __("Effective From"), description: __("Leave it empty to start now.") }]);
    ask("Name a Substitute", "name_deal_substitute", [{ fieldname: "person", fieldtype: "Link", options: "User", label: __("Substitute"), reqd: 1 }]);
    ask("End a Substitute", "end_deal_substitute", [{ fieldname: "name", fieldtype: "Link", options: "EGID Deal Rule", label: __("Substitute"), reqd: 1,
      get_query: () => ({ filters: { kind: "Substitute", ended_on: ["is", "not set"] } }) }]);
  },
};

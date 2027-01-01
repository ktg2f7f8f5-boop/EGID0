/* Desk buttons for the EGID workflow steps. They only call the server, which checks every role and every step again. */
if (!window.egidRecordActions) {
  window.egidRecordActions = true;
  const BROKER = ["EGID Brokerage Officer"], FINANCE = ["EGID Finance Officer"], OWNER = ["EGID Owner"];
  const SYSTEM = ["System Manager"], MANAGER = ["EGID Project Manager"], VERIFIER = ["EGID Verification Officer"];
  const field = (fieldname, label, fieldtype, extra) => ({ fieldname, label, fieldtype, reqd: 1, ...extra });
  const optional = { reqd: 0 };
  const pick = (fieldname, label, options, extra) => field(fieldname, label, "Select", { options, ...extra });
  const decision = pick("decision", "Decision", ["Approved", "Rejected"]);
  const CURRENCY = pick("currency", "Currency", ["EGP", "USD", "EUR"], { default: "EGP" });
  const PROOF = ["Settlement Document", "Settlement Statement", "Manual Confirmation"];
  const TYPES = () => (frappe.meta.get_docfield("EGID Project", "project_type") || {}).options || "";
  const project = () => [field("project_title", "Project Title", "Data"), pick("project_type", "Project Type", TYPES()),
    field("project_manager", "Project Manager", "Link", { options: "User", ...optional })];
  // A status button offers only the steps that the server accepts from the present status.
  const move = (method, roles, next, extra) => ({
    label: "Change Status", method, roles, when: (doc) => (next[doc.status] || []).length,
    fields: (doc) => [pick("status", "Status", next[doc.status]), ...(extra || [])],
  });

  const submit = (doctype, statuses) => ({ label: "Submit for Approval", method: "contracting.submit_for_review", roles: MANAGER, args: { doctype },
    when: (doc) => statuses.includes(doc.status) });
  const ruling = () => [pick("decision", "Decision", ["Approved", "Returned"]), field("note", "Note", "Small Text", optional)];
  const compareBids = (doc) => frappe.call({ method: "egid_core.api.v1.contracting.compare_bids", type: "GET", args: { name: doc.name } }).then(({ message }) => {
    const safe = (value) => frappe.utils.escape_html(String(value));
    const bids = message.bids, number = (value) => format_number(value, null, 2);
    const row = (title, cells) => `<tr><th>${title}</th>${cells.map((cell) => `<td>${cell}</td>`).join("")}</tr>`;
    const lowest = (item) => Math.min(...Object.values(item.prices).filter(Boolean));
    const why = (bid) => bid.unpriced_items ? __("{0} items not priced", [bid.unpriced_items]) : !bid.qualified ? __("Not qualified") : __("Bid expired");
    frappe.msgprint({ title: __("Compare Bids"), wide: true, message: !bids.length ? __("No bids are recorded yet.") : `
      <div class="table-responsive"><table class="table table-bordered table-sm"><thead>${row(__("Contractor"), bids.map((bid) => `<b>${safe(bid.contractor_name)}</b><br>${safe(bid.name)}`))}</thead><tbody>
      ${row(__("Score out of 100"), bids.map((bid) => bid.score === null ? `<span class="text-danger">${why(bid)}</span>` : `<b>${bid.score}</b>`))}
      ${row(`${__("Total")} (${safe(message.currency)})`, bids.map((bid) => number(bid.total)))}
      ${row(__("Duration in Days"), bids.map((bid) => bid.duration_days))}${row(__("Warranty in Months"), bids.map((bid) => bid.warranty_months))}
      ${row(__("Technical Score"), bids.map((bid) => bid.technical_score))}
      ${bids.some((bid) => bid.changes) ? row(__("Changed after It Was Recorded"), bids.map((bid) => bid.changes ? `<span class="text-danger">${bid.changes} · <bdi>${safe(bid.changed_on)}</bdi></span><br><small>${safe(bid.changed_by)}</small>` : "—")) : ""}
      ${message.items.map((item) => row(`${safe(item.item_code)} · ${safe(item.description)}<br><small>${item.quantity} ${safe(item.unit)}</small>`,
    bids.map((bid) => item.prices[bid.name] ? (item.prices[bid.name] === lowest(item) ? `<b>${number(item.prices[bid.name])} ✓</b>` : number(item.prices[bid.name])) : "—"))).join("")}
      </tbody></table></div><p class="text-muted">${__("✓ marks the lowest price of an item. The score advises only; the manager proposes and the owner decides.")}</p>` });
  });

  // The officer calls a number that was here before the request. The server lists those numbers and checks the choice again.
  const recordCall = (doc) => frappe.call({ method: "egid_core.api.v1.master_data.trusted_numbers", type: "GET", args: { name: doc.name } }).then(({ message }) => {
    const numbers = message || [], none = "eval:doc.result=='Number Unreachable'";
    const dialog = new frappe.ui.Dialog({ title: __("Record the Call"), fields: [
      { fieldtype: "HTML", options: `<p>${numbers.length ? __("Call one of these numbers. Never call a number that came with the request.") : __("No number was recorded long enough before this request. Record it as an exception.")}</p>
        <ul>${numbers.map((row) => `<li>${frappe.utils.escape_html(row.person || row.contact)} · <bdi>${frappe.utils.escape_html(row.number)}</bdi></li>`).join("")}</ul>` },
      pick("result", __("Result"), [...(numbers.length ? ["Confirmed"] : []), "Refused", "Number Unreachable"]),
      { ...pick("number", __("Recorded Number"), numbers.map((row) => row.number)), reqd: 0, depends_on: "eval:doc.result=='Confirmed'", mandatory_depends_on: "eval:doc.result=='Confirmed'" },
      field("exception_reason", __("Why the Recorded Number Failed"), "Small Text", { reqd: 0, depends_on: none, mandatory_depends_on: none }),
      field("exception_evidence", __("Other Evidence"), "Small Text", { reqd: 0, depends_on: none, mandatory_depends_on: none }),
      field("note", __("Note"), "Small Text")],
    primary_action_label: __("Save"),
    primary_action: (values) => frappe.call({ method: "egid_core.api.v1.master_data.review_supplier_change", type: "POST", freeze: true, args: { name: doc.name, ...values } })
      .then(() => { dialog.hide(); cur_frm.reload_doc(); }) });
    dialog.show();
  });

  // Whoever confirms a deal reads the contract and writes down what stands in it. The server compares that with the deal.
  const compareContract = (doc) => frappe.call({ method: "egid_core.api.v1.brokerage.deal_to_check", type: "GET", args: { name: doc.name } }).then(({ message }) => {
    const safe = (value) => frappe.utils.escape_html(String(value ?? ""));
    const lines = [["Client", message.client], ["Industrial Asset", message.industrial_asset], ["Mandate Type", __(message.mandate_type)], ["Completion Asked By", message.requested_by]];
    const dialog = new frappe.ui.Dialog({ title: __("Compare with the Contract"), fields: [
      { fieldtype: "HTML", options: `<p>${__("Open the contract, read it, and write what stands in it. Do not copy it from the deal.")}</p>
        <p><a href="${encodeURI(message.contract_file)}" target="_blank" rel="noopener">${__("Signed Contract")}</a></p>
        <ul>${lines.map(([title, value]) => `<li>${__(title)}: <bdi>${safe(value)}</bdi></li>`).join("")}</ul>` },
      field("agreement_reference", __("Agreement Reference"), "Data"), field("amount", __("Amount"), "Float"), { ...CURRENCY, label: __("Currency"), default: "" }],
    primary_action_label: __("Confirm Deal"),
    primary_action: (values) => frappe.call({ method: "egid_core.api.v1.brokerage.confirm_deal", type: "POST", freeze: true, args: { name: doc.name, contract_hash: message.contract_hash, egid_seen: `${doc.doctype}|${doc.name}|${doc.modified}`, ...values } })
      .then(() => { dialog.hide(); cur_frm.reload_doc(); }) });
    dialog.show();
  });

  // Both sides of a request in one window. Staff read everything here and pass a waiting message on without leaving it.
  const followConversation = (request) => {
    const dialog = new frappe.ui.Dialog({ title: `${__("Follow the Conversation")} · ${request}`, size: "large", fields: [{ fieldname: "thread", fieldtype: "HTML" }] });
    const safe = (value) => frappe.utils.escape_html(String(value ?? ""));
    const box = dialog.fields_dict.thread.$wrapper;
    const load = () => frappe.call({ method: "egid_core.api.v1.partners.get_conversation", type: "GET", args: { service_request: request } }).then(({ message }) => {
      const open = message.assignments.filter((row) => row.status === "Open");
      const act = (row, index, action, label) => `<button type="button" class="btn btn-xs btn-default" data-row="${index}" data-act="${action}">${__(label)}</button>`;
      box.html(`<p class="text-muted">${message.assignments.map((row) => `${safe(row.company)} · ${safe(row.title)} · ${__(row.status)}`).join("<br>") || __("No company is assigned to this request.")}</p>
        ${message.messages.map((row, index) => `<div style="margin:0 0 8px;padding:10px 12px;border:1px solid ${row.status === "Blocked" ? "var(--red-500)" : "var(--border-color)"};border-radius:10px">
          <small class="text-muted"><b>${row.side === "Client" ? __("Client") : safe(row.side)}</b> · ${__(row.status)} · <bdi>${safe(String(row.creation).slice(0, 16))}</bdi></small>
          <div style="white-space:pre-wrap;margin:4px 0">${safe(row.body)}</div>
          ${row.blocked_for ? `<small class="text-danger">${row.blocked_for.split(", ").map((kind) => __(kind)).join(" · ")}</small>` : ""}
          ${message.can_pass && row.kind === "From Company" && row.status === "New" ? act(row, index, "client", "Pass to the Client") + " " + act(row, index, "return", "Return to the Company") : ""}
          ${message.can_pass && row.kind === "Client Message" && ["New", "Read"].includes(row.status) && open.length ? act(row, index, "company", "Pass to the Company") : ""}
        </div>`).join("") || `<p>${__("No messages yet.")}</p>`}`);
      const text = (row) => field("body", __("Message Text"), "Text", { default: row.body });
      const send = (method, args) => frappe.call({ method: "egid_core.api.v1.partners." + method, type: "POST", args, freeze: true }).then(load);
      box.find("[data-act]").on("click", (event) => {
        const { act: action, row: index } = event.currentTarget.dataset, row = message.messages[Number(index)], name = row.name;
        if (action === "client") frappe.prompt([text(row)], ({ body }) => send("pass_to_client", { name, body }), __("Pass to the Client"));
        if (action === "return") frappe.prompt([field("reason", __("Reason"), "Small Text")], ({ reason }) => send("return_to_company", { name, reason }), __("Return to the Company"));
        if (action === "company") frappe.prompt([pick("assignment", __("Company Assignment"), open.map((item) => ({ value: item.name, label: `${item.company} · ${item.title}` })), { default: open[0].name }), text(row)],
          ({ assignment, body }) => send("pass_to_company", { name, assignment, body }), __("Pass to the Company"));
      });
    });
    dialog.show();
    load();
  };
  const FOLLOWERS = [...MANAGER, ...BROKER, ...OWNER, ...VERIFIER, "EGID Read Only Auditor"];

  // Assistants, agents and ready answers share the same steps: prepare, enable, stop, replace.
  const AI_MANAGER = ["EGID AI Operations Manager"], AI_STAFF = [...AI_MANAGER, "EGID AI Agent Supervisor"];
  const aiSteps = (doctype, copied) => [
    { label: "Submit for Approval", method: "ai_team.submit_record", roles: AI_MANAGER, args: { doctype }, when: (doc) => ["Draft", "Returned", "Disabled"].includes(doc.status) },
    { label: "Decide", method: "ai_team.decide_record", roles: OWNER, args: { doctype }, when: (doc) => doc.status === "Awaiting Approval",
      fields: () => [pick("decision", "Decision", ["Enabled", "Returned"]), field("note", "Note", "Small Text", optional)] },
    { label: "Disable", method: "ai_team.disable_record", roles: [...OWNER, ...AI_STAFF], args: { doctype }, when: (doc) => ["Enabled", "Awaiting Approval"].includes(doc.status),
      fields: () => [field("note", "Reason", "Small Text")] },
    { label: "Prepare a Replacement", roles: AI_MANAGER, when: (doc) => doc.status === "Enabled",
      run: (doc) => frappe.new_doc(doctype, { ...Object.fromEntries(copied.map((name) => [name, doc[name]])), replaces: doc.name }) },
  ];
  // One question to an enabled assistant. A draft never sends anything to an outside engine.
  const tryAssistant = (doc) => frappe.prompt([{ ...field("message", "Question", "Small Text"), label: __("Question") }], ({ message }) => frappe.call({
    method: `egid_core.api.v1.assistant.${doc.provider === "Gemini" ? "ask_gemini" : "ask"}`, type: "POST", freeze: true, args: { message, assistant: doc.name },
  }).then(({ message: reply }) => frappe.msgprint({ title: __("Trial Answer"), message: frappe.utils.escape_html(reply.ok ? reply.answer : reply.message).replace(/\n/g, "<br>") })), __("Try It"));

  const ACTIONS = {
    "EGID AI Assistant": [
      ...aiSteps("EGID AI Assistant", ["title_ar", "title_en", "kind", "provider", "model", "sort_order", "purpose_ar", "purpose_en", "mission", "deliverables",
        "boundaries", "instructions", "human_manager", "daily_limit", "runtime_agent_id"]),
      { label: "Try It", roles: AI_STAFF, when: (doc) => doc.provider !== "EGID Knowledge" && doc.status === "Enabled", run: tryAssistant },
    ],
    "EGID AI Answer": aiSteps("EGID AI Answer", ["title_ar", "title_en", "audience", "keywords", "answer_ar", "answer_en", "route", "sort_order"]),
    "EGID Asset Inquiry": [
      { label: "Open Brokerage Case", method: "brokerage.open_case_from_inquiry", roles: BROKER, key: "inquiry", opens: "EGID Brokerage Case",
        fields: () => [pick("request_type", "Request Type", ["Purchase", "Sale", "Lease", "Investment"])] },
    ],
    "EGID Brokerage Case": [
      { label: "Qualify Case", method: "brokerage.qualify_brokerage_case", roles: BROKER, when: (doc) => doc.status === "New",
        fields: () => [field("qualification_notes", "Qualification Notes", "Small Text")] },
      { label: "Assign Broker", method: "brokerage.assign_brokerage_case", roles: BROKER, when: (doc) => ["Qualified", "Assigned"].includes(doc.status),
        fields: () => [field("broker", "Assigned Broker", "Link", { options: "User" })] },
      move("brokerage.transition_brokerage_case", BROKER, {
        Qualified: ["On Hold", "Lost"], Assigned: ["Viewing", "Offer", "Negotiation", "On Hold", "Lost"], Viewing: ["Offer", "Negotiation", "On Hold", "Lost"],
        Offer: ["Negotiation", "On Hold", "Lost"], Negotiation: ["On Hold", "Lost"], "On Hold": ["Qualified", "Assigned", "Lost"],
      }, [field("transition_notes", "Note", "Small Text", optional)]),
      ...[["New Viewing", "EGID Brokerage Viewing"], ["New Mandate", "EGID Brokerage Mandate"]].map(([label, doctype]) => ({
        label, roles: BROKER, when: (doc) => !["New", "Lost", "On Hold"].includes(doc.status),
        run: (doc) => frappe.new_doc(doctype, { brokerage_case: doc.name, industrial_asset: doc.industrial_asset, client: doc.client }) })),
    ],
    "EGID Brokerage Mandate": [
      { label: "Submit for Approval", method: "brokerage.submit_mandate", roles: BROKER, when: (doc) => doc.status === "Draft" },
      { label: "Approve Mandate", method: "brokerage.approve_mandate", roles: SYSTEM, sends: (doc) => ({ seen: doc.modified }), when: (doc) => doc.status === "Pending Approval" },
      { label: "Return to Draft", method: "brokerage.return_mandate", roles: [...BROKER, ...SYSTEM], when: (doc) => doc.status === "Pending Approval",
        fields: () => [field("note", "Reason", "Small Text")] },
      { label: "New Offer", roles: BROKER, when: (doc) => doc.status === "Active",
        run: (doc) => frappe.new_doc("EGID Brokerage Offer", { brokerage_case: doc.brokerage_case, mandate: doc.name, industrial_asset: doc.industrial_asset, currency: doc.currency }) },
    ],
    "EGID Brokerage Viewing": [
      move("brokerage.transition_viewing", BROKER, { Scheduled: ["Confirmed", "Cancelled", "No Show"], Confirmed: ["Completed", "Cancelled", "No Show"] }),
    ],
    "EGID Brokerage Offer": [
      move("brokerage.transition_offer", BROKER, { Submitted: ["Countered", "Accepted", "Rejected", "Withdrawn"], Countered: ["Accepted", "Rejected", "Withdrawn"] }),
      { label: "New Deal", roles: BROKER, when: (doc) => doc.status === "Accepted",
        run: (doc) => frappe.db.get_value("EGID Brokerage Mandate", doc.mandate, "client").then(({ message }) => frappe.new_doc("EGID Brokerage Deal", {
          brokerage_case: doc.brokerage_case, mandate: doc.mandate, accepted_offer: doc.name, industrial_asset: doc.industrial_asset,
          client: message.client, agreed_amount: doc.amount, currency: doc.currency })) },
    ],
    "EGID Brokerage Deal": [
      { label: "Complete Deal", method: "brokerage.complete_deal", roles: BROKER, when: (doc) => doc.status === "Pending",
        fields: () => [field("agreement_reference", "Agreement Reference", "Data"), field("contract_file", "Signed Contract", "Attach")] },
      { label: "Compare with the Contract", roles: [...OWNER, ...VERIFIER], when: (doc) => doc.status === "Awaiting Contract Check", run: (doc) => compareContract(doc) },
      { label: "Return Deal", method: "brokerage.return_deal", roles: [...BROKER, ...OWNER, ...VERIFIER], when: (doc) => doc.status === "Awaiting Contract Check",
        fields: () => [field("note", "Reason", "Small Text")] },
      { label: "Create Project", method: "projects.create_project_from_brokerage_deal", roles: MANAGER, key: "brokerage_deal", opens: "EGID Project",
        when: (doc) => doc.status === "Completed", needs: "EGID Project", fields: project },
    ],
    "EGID Report Recipient": [
      { label: "Decide", method: "report_recipients.decide_recipient", roles: OWNER, when: (doc) => doc.status === "Awaiting Owner", fields: () => [decision, field("note", "Note", "Small Text", optional)] },
      { label: "End", method: "report_recipients.end_recipient", roles: [...OWNER, ...FINANCE, ...MANAGER, ...BROKER, ...VERIFIER], when: (doc) => ["Awaiting Owner", "Approved"].includes(doc.status), fields: () => [field("reason", "Reason", "Small Text")] },
    ],
    "EGID Report Link": [
      { label: "Cancel the Link", method: "report_recipients.cancel_link", roles: OWNER, when: (doc) => !doc.cancelled_on },
    ],
    "EGID Brokerage Commission": [
      { label: "Record Settlement", method: "brokerage.record_commission_receipt", roles: FINANCE, key: "commission", when: (doc) => !["Paid", "Waived"].includes(doc.status),
        fields: (doc) => [field("amount", "Amount", "Currency"), { ...CURRENCY, default: doc.currency }, pick("confirmation_type", "Confirmation Type", PROOF),
          field("evidence_file", "Evidence File", "Attach", optional), field("payment_reference", "Payment Reference", "Data", optional),
          field("confirmation_note", "Confirmation Note", "Small Text", optional)] },
    ],
    "EGID Brokerage Payment Receipt": [
      ...[["Confirm Settlement", "Reconciled", optional], ["Reject Settlement", "Rejected", {}]].map(([label, reconciliation_status, extra]) => ({
        label, method: "brokerage.reconcile_commission_receipt", roles: FINANCE, args: { reconciliation_status }, when: (doc) => doc.reconciliation_status === "Pending Reconciliation",
        fields: () => [field("reconciliation_note", "Note", "Small Text", extra)] })),
      { label: "Owner Decision", method: "brokerage.review_commission_receipt_owner_approval", roles: OWNER,
        when: (doc) => doc.reconciliation_status === "Reconciled" && doc.owner_approval_status === "Pending Owner Approval",
        fields: () => [decision, field("approval_note", "Note", "Small Text", optional)] },
    ],
    "EGID Industrial Asset": [
      { label: "Pause Publication", method: "assets.pause_asset_publication", roles: VERIFIER, key: "asset", when: (doc) => doc.publication_status === "Published",
        fields: () => [field("reason", "Reason", "Small Text")] },
    ],
    "EGID Service Request": [
      { label: "Follow the Conversation", roles: FOLLOWERS, run: (doc) => followConversation(doc.name) },
      { label: "Assign to a Company", method: "partners.assign_request", roles: MANAGER, key: "service_request", opens: "EGID Company Assignment",
        when: (doc) => !["Completed", "Closed", "Rejected", "Excluded", "Cancelled"].includes(doc.status),
        fields: (doc) => [field("partner_company", "Company", "Link", { options: "EGID Partner Company", get_query: () => ({ filters: { status: "Active" } }), ...optional,
          description: __("Leave it empty to use the supplier of the requested product.") }),
        field("title", "Title for the Company", "Data", { default: doc.subject }), field("brief", "What the Company Sees", "Text", { default: doc.request_details,
          description: __("Write the need only. The client's name, phone, email and address stay with EGID.") })] },
      { ...move("requests.transition_service_request", [...MANAGER, ...SYSTEM], {}), when: (doc) => !["Closed", "Rejected"].includes(doc.status),
        fields: () => [pick("status", "Status", ["Under Review", "Contacting", "Qualified", "Assigned", "In Progress", "Completed", "Closed", "Rejected"]),
          field("assigned_to", "Assigned To", "Link", { options: "User", ...optional })] },
      { label: "Create Project", method: "projects.create_project_from_service_request", roles: MANAGER, key: "service_request", opens: "EGID Project",
        when: (doc) => !doc.project_reference, needs: "EGID Project", fields: project },
      { label: "Confirm Provider Agreement", method: "requests.confirm_external_provider_agreement", roles: [...MANAGER, ...SYSTEM],
        when: (doc) => doc.external_provider_selected && !doc.external_provider_agreement_signed, args: { agreement_signed: 1 },
        fields: () => [field("agreement_file", "Agreement File", "Attach"), field("agreement_reference", "Agreement Reference", "Data", optional)] },
      { label: "Confirm Service Cost", method: "requests.confirm_service_cost", roles: FINANCE, when: (doc) => doc.request_type === "Service Request",
        fields: () => [field("service_cost", "Service Cost", "Currency"), field("confirmation_file", "Confirmation File", "Attach")] },
      { label: "Set Consultation Fee", method: "requests.set_consultation_fee", roles: FINANCE, when: (doc) => doc.request_type === "Consultation",
        fields: () => [field("fee_amount", "Amount", "Currency"), CURRENCY, field("due_date", "Due Date", "Date", optional)] },
      { label: "Record Consultation Payment", method: "requests.record_consultation_payment", roles: FINANCE,
        when: (doc) => doc.request_type === "Consultation" && doc.consultation_remaining_balance > 0,
        fields: (doc) => [field("amount", "Amount", "Currency", { default: doc.consultation_remaining_balance }), { ...CURRENCY, default: doc.consultation_fee_currency },
          pick("confirmation_type", "Confirmation Type", PROOF), field("evidence_file", "Evidence File", "Attach", optional),
          field("settlement_reference", "Settlement Reference", "Data", optional), field("confirmation_note", "Confirmation Note", "Small Text", optional)] },
      { label: "Finance Review", method: "requests.review_service_request_financials", roles: FINANCE,
        fields: () => [decision, field("review_note", "Note", "Small Text", optional)] },
      { label: "Owner Decision", method: "requests.approve_service_request_financial_disclosure", roles: OWNER, when: (doc) => doc.finance_review_status === "Approved",
        fields: () => [decision, field("approval_note", "Note", "Small Text", optional)] },
      { label: "Confirm Appointment", method: "requests.confirm_consultation_appointment", roles: [...MANAGER, ...SYSTEM],
        when: (doc) => doc.request_type === "Consultation" && doc.requested_consultation_datetime && !doc.consultation_event },
    ],
    "EGID Expert Session": [
      { label: "Manage Session", method: "expert_sessions.manage_expert_session", roles: [...MANAGER, ...SYSTEM], key: "session_name", payload: true,
        when: (doc) => !["Cancelled", "Completed"].includes(doc.session_status),
        fields: (doc) => [pick("session_status", "Status", ["Requested", "Proposed", "Confirmed", "Rescheduled", "Cancelled", "Completed"], { default: doc.session_status }),
          field("expert_user", "Expert User", "Link", { options: "User", default: doc.expert_user, ...optional }),
          field("scheduled_start", "Scheduled Start", "Datetime", { default: doc.scheduled_start, ...optional }),
          field("scheduled_end", "Scheduled End", "Datetime", { default: doc.scheduled_end, ...optional }),
          pick("session_mode", "Session Mode", ["Online", "In Person", "Phone"], { default: doc.session_mode, ...optional })] },
    ],
    "EGID Session Review": [
      { label: "Publish", method: "experts.decide_review", roles: [...MANAGER, ...VERIFIER], args: { decision: "Published" }, when: (doc) => doc.status !== "Published" },
      { label: "Hide", method: "experts.decide_review", roles: [...MANAGER, ...VERIFIER], args: { decision: "Hidden" }, when: (doc) => doc.status !== "Hidden",
        fields: () => [field("reason", "Reason", "Small Text")] },
    ],
    "EGID License Compliance Record": [
      move("compliance.transition_license_compliance_record", [...MANAGER, ...VERIFIER], {
        Identified: ["Preparing", "On Hold", "Not Required"], Preparing: ["Submitted", "On Hold", "Not Required"],
        Submitted: ["Under Review", "Additional Information Required", "Approved", "Rejected", "On Hold"],
        "Under Review": ["Additional Information Required", "Approved", "Rejected", "On Hold"], "Additional Information Required": ["Preparing", "Submitted", "On Hold"],
        Approved: ["Expired", "On Hold"], Rejected: ["Preparing", "On Hold"], Expired: ["Preparing", "On Hold"], "On Hold": ["Preparing", "Submitted", "Not Required"], "Not Required": ["Identified"],
      }, [field("application_reference", "Application Reference", "Data", optional), field("note", "Note", "Small Text", optional)]),
      { label: "Assign Responsibility", method: "compliance.assign_compliance_responsibility", roles: [...MANAGER, ...VERIFIER],
        fields: (doc) => [pick("responsibility", "Responsibility", ["EGID", "Client Internal Team", "External Approved Party", "Deferred / Not Required"], { default: doc.responsibility }),
          field("responsible_user", "Responsible User", "Link", { options: "User", ...optional }),
          field("external_agreement_signed", "External Agreement Signed", "Check", optional),
          field("external_agreement_file", "Agreement File", "Attach", optional), field("external_agreement_reference", "Agreement Reference", "Data", optional)] },
    ],
    "EGID Service Catalog Item": [
      { label: "Submit for Review", method: "content.submit_service_for_review", roles: [...MANAGER, ...SYSTEM], when: (doc) => doc.publication_status === "Draft" },
      { label: "Review", method: "content.review_service_catalog_item", roles: SYSTEM, when: (doc) => doc.publication_status === "In Review",
        fields: () => [pick("technical_review_status", "Technical Review", ["Not Required", "Approved"]), pick("legal_review_status", "Legal Review", ["Not Required", "Approved"]),
          field("review_notes", "Note", "Small Text", optional)] },
      { label: "Publish", method: "content.publish_service_catalog_item", roles: SYSTEM, when: (doc) => doc.publication_status === "Approved",
        fields: () => [field("index_page", "Show in Search Engines", "Check", optional)] },
      { label: "Set Availability", method: "content.set_service_availability", roles: [...MANAGER, ...SYSTEM],
        fields: (doc) => [pick("availability_status", "Availability", frappe.meta.get_docfield("EGID Service Catalog Item", "availability_status").options, { default: doc.availability_status }),
          field("reason", "Reason", "Small Text", optional)] },
    ],
    "EGID Project": [
      { label: "Change Client Account", method: "projects.change_project_client", roles: OWNER, key: "project", when: (doc) => doc.client_user && !["Draft", "Under Review", "Archived"].includes(doc.project_status),
        fields: () => [field("client_user", "Client Account", "Link", { options: "User" }), field("reason", "Reason", "Small Text")] },
    ],
    "EGID Finance Policy": [
      { label: "Approve", method: "finance.approve_finance_policy", roles: SYSTEM, when: (doc) => doc.status === "Draft" },
      { label: "Retire", method: "finance.retire_finance_policy", roles: SYSTEM, when: (doc) => doc.status === "Approved" },
    ],
    "EGID Document Template": [
      { label: "Approve", method: "documents.approve_template", roles: OWNER, when: (doc) => doc.status === "Draft",
        fields: () => [field("reviewed_by_name", "Reviewed by Lawyer", "Data")] },
      { label: "Retire", method: "documents.retire_template", roles: OWNER, when: (doc) => doc.status === "Approved" },
    ],
    "EGID Contractor": [
      submit("EGID Contractor", ["Draft", "Rejected", "Suspended", "Qualified"]),
      { label: "Review Contractor", method: "contracting.review_contractor", roles: VERIFIER, when: (doc) => doc.status === "Awaiting Review",
        fields: () => [pick("decision", "Decision", ["Qualified", "Rejected"]), field("qualified_until", "Qualified Until", "Date", optional), field("note", "Note", "Small Text")] },
      { label: "Suspend", method: "contracting.suspend_contractor", roles: MANAGER, when: (doc) => doc.status === "Qualified", fields: () => [field("note", "Reason", "Small Text")] },
    ],
    "EGID BOQ": [
      { label: "Issue to Contractors", method: "contracting.issue_boq", roles: MANAGER, when: (doc) => doc.status === "Draft" },
      { label: "New Bid", roles: MANAGER, when: (doc) => doc.status === "Issued", run: (doc) => frappe.new_doc("EGID Contractor Bid", { boq: doc.name }) },
      { label: "Compare Bids", roles: [...MANAGER, ...OWNER, ...VERIFIER, "EGID Read Only Auditor"], when: (doc) => doc.status !== "Draft", run: compareBids },
      { label: "Propose Award", method: "contracting.propose_award", roles: MANAGER, when: (doc) => doc.status === "Issued",
        fields: (doc) => [field("bid", "Bid", "Link", { options: "EGID Contractor Bid", get_query: () => ({ filters: { boq: doc.name } }) }), field("reason", "Reason", "Small Text")] },
      { label: "Decide Award", method: "contracting.decide_award", roles: OWNER, when: (doc) => doc.status === "Awaiting Owner", fields: ruling },
      { label: "Cancel Bill", method: "contracting.cancel_boq", roles: MANAGER, when: (doc) => ["Draft", "Issued"].includes(doc.status), fields: () => [field("note", "Reason", "Small Text")] },
    ],
    "EGID Project Drawing": [
      submit("EGID Project Drawing", ["Draft", "Returned"]),
      { label: "Review Drawing", method: "contracting.review_drawing", roles: VERIFIER, when: (doc) => doc.status === "Awaiting Review", fields: ruling },
      { label: "New Revision", roles: MANAGER, when: (doc) => ["Approved", "Superseded"].includes(doc.status), run: (doc) => frappe.new_doc("EGID Project Drawing", {
        project: doc.project, drawing_number: doc.drawing_number, drawing_title: doc.drawing_title, discipline: doc.discipline }) },
    ],
    "EGID Handover Certificate": [
      submit("EGID Handover Certificate", ["Draft", "Returned"]),
      { label: "Decide Handover", method: "contracting.decide_handover", roles: OWNER, when: (doc) => doc.status === "Awaiting Owner", fields: ruling },
    ],
    "EGID Partner Company": [
      { label: "Submit for Approval", method: "partners.submit_company", roles: MANAGER, when: (doc) => ["Draft", "Rejected", "Suspended"].includes(doc.status) },
      { label: "Review Company", method: "partners.review_company", roles: VERIFIER, when: (doc) => doc.status === "Awaiting Review",
        fields: () => [pick("decision", "Decision", ["Active", "Rejected"]), field("note", "Note", "Small Text")] },
      { label: "Suspend", method: "partners.suspend_company", roles: MANAGER, when: (doc) => doc.status === "Active", fields: () => [field("note", "Reason", "Small Text")] },
    ],
    "EGID Company Assignment": [
      { label: "Submit for Approval", method: "partners.submit_assignment", roles: MANAGER, when: (doc) => ["Draft", "Returned"].includes(doc.status) },
      { label: "Decide Assignment", method: "partners.decide_assignment", roles: [...OWNER, ...MANAGER], when: (doc) => doc.status === "Awaiting Approval", fields: ruling },
      { label: "Write to the Company", method: "partners.write_to_company", roles: [...MANAGER, ...BROKER], when: (doc) => doc.status === "Open",
        fields: () => [field("body", "Message Text", "Text")] },
      { label: "Follow the Conversation", roles: FOLLOWERS, run: (doc) => followConversation(doc.service_request) },
      { label: "Close Assignment", method: "partners.close_assignment", roles: MANAGER, when: (doc) => doc.status === "Open", fields: () => [field("note", "Reason", "Small Text")] },
    ],
    "EGID Company Message": [
      { label: "Pass to the Client", method: "partners.pass_to_client", roles: [...MANAGER, ...BROKER], when: (doc) => doc.kind === "From Company" && doc.status === "New",
        fields: (doc) => [field("body", "Message Text", "Text", { default: doc.body })] },
      { label: "Return to the Company", method: "partners.return_to_company", roles: [...MANAGER, ...BROKER], when: (doc) => doc.kind === "From Company" && doc.status === "New",
        fields: () => [field("reason", "Reason", "Small Text")] },
    ],
    "EGID Request Message": [
      { label: "Pass to the Company", method: "partners.pass_to_company", roles: [...MANAGER, ...BROKER], when: (doc) => doc.kind === "Client Message" && ["New", "Read"].includes(doc.status),
        fields: (doc) => [field("assignment", "Company Assignment", "Link", { options: "EGID Company Assignment",
          get_query: () => ({ filters: { service_request: doc.service_request, status: "Open" } }) }), field("body", "Message Text", "Text", { default: doc.body })] },
    ],
    "EGID Customer Request": [
      { label: "Submit for Approval", method: "master_data.submit_customer", roles: MANAGER, when: (doc) => ["Draft", "Rejected"].includes(doc.status) },
      { label: "Decide", method: "master_data.decide_customer", roles: FINANCE, when: (doc) => doc.status === "Awaiting Review",
        fields: (doc) => [decision, field("note", "Note", "Small Text"),
          field("existing_customer", "Existing Customer", "Link", { options: "Customer", ...optional, description: __("Choose it when this client is already an ERPNext customer."),
            get_query: () => ({ filters: { customer_name: ["like", `%${doc.customer_name}%`] } }) }),
          field("not_the_same", "A customer with the same name is someone else", "Check", optional)] },
    ],
    "EGID Supplier Change": [
      { label: "Submit for Approval", method: "master_data.submit_supplier_change", roles: FINANCE, when: (doc) => doc.status === "Draft" },
      { label: "Record the Call", roles: VERIFIER, when: (doc) => doc.status === "Awaiting Review", run: recordCall },
      { label: "Decide Exception", method: "master_data.confirm_supplier_exception", roles: MANAGER, when: (doc) => doc.status === "Awaiting Second Review",
        fields: () => [decision, field("note", "Note", "Small Text")] },
      { label: "Decide", method: "master_data.decide_supplier_change", roles: OWNER, when: (doc) => doc.status === "Awaiting Owner",
        fields: () => [decision, field("note", "Note", "Small Text")] },
    ],
    "EGID Supplier Payment": [
      { label: "Submit for Approval", method: "supplier_payments.submit_supplier_payment", roles: FINANCE, when: (doc) => doc.status === "Draft" },
      { label: "Review", method: "supplier_payments.review_supplier_payment", roles: FINANCE,
        when: (doc) => doc.status === "Awaiting Review" && ![doc.owner, doc.submitted_by].includes(frappe.session.user),
        fields: () => [decision, field("note", "Note", "Small Text")] },
      { label: "Decide", method: "supplier_payments.decide_supplier_payment", roles: OWNER, when: (doc) => doc.status === "Awaiting Owner",
        fields: () => [decision, field("note", "Note", "Small Text")] },
      { label: "Pay Now", method: "supplier_payments.pay_supplier", roles: FINANCE, when: (doc) => doc.status === "Approved" },
      { label: "Withdraw", method: "supplier_payments.withdraw_supplier_payment", roles: FINANCE, when: (doc) => ["Awaiting Review", "Awaiting Owner", "Approved"].includes(doc.status),
        fields: () => [field("note", "Note", "Small Text")] },
      { label: "Reverse Payment", method: "supplier_payments.reverse_supplier_payment", roles: OWNER, when: (doc) => doc.status === "Paid",
        fields: () => [field("note", "Note", "Small Text")] },
    ],
    "EGID Payment Release": [
      { label: "Submit for Approval", method: "payment_releases.submit_payment_release", roles: FINANCE, when: (doc) => doc.status === "Draft" },
      { label: "Review", method: "payment_releases.review_payment_release", roles: FINANCE,
        when: (doc) => doc.status === "Awaiting Review" && ![doc.owner, doc.submitted_by].includes(frappe.session.user),
        fields: () => [decision, field("note", "Note", "Small Text")] },
      { label: "Decide", method: "payment_releases.decide_payment_release", roles: OWNER, when: (doc) => doc.status === "Awaiting Owner",
        fields: () => [decision, field("note", "Note", "Small Text")] },
      { label: "Pay Now", method: "payment_releases.pay_release", roles: FINANCE, when: (doc) => doc.status === "Approved" },
      { label: "Withdraw", method: "payment_releases.withdraw_payment_release", roles: FINANCE, when: (doc) => ["Awaiting Review", "Awaiting Owner", "Approved"].includes(doc.status),
        fields: () => [field("note", "Note", "Small Text")] },
      { label: "Reverse Payment", method: "payment_releases.reverse_payment_release", roles: OWNER, when: (doc) => doc.status === "Paid",
        fields: () => [field("note", "Note", "Small Text")] },
    ],
    "EGID Money Seat": [
      { label: "Decide", method: "money_seats.decide_money_seat", roles: OWNER, when: (doc) => doc.status === "Awaiting Owner" && doc.account !== frappe.session.user,
        fields: () => [pick("decision", "Decision", ["Confirmed", "Rejected"]),
          field("code", "Code", "Data", { ...optional, description: __("Ask the person for the code by phone or face to face. Do not accept it from anybody else.") }), field("note", "Note", "Small Text")] },
      { label: "Close", method: "money_seats.close_money_seat", roles: OWNER, when: (doc) => ["Awaiting Owner", "Confirmed"].includes(doc.status),
        fields: () => [field("note", "Note", "Small Text")] },
    ],
    "EGID Role Grant": [
      { label: "Decide", method: "role_grants.decide_role_grant", roles: OWNER, when: (doc) => doc.status === "Awaiting Owner" && ![doc.account, doc.asked_by].includes(frappe.session.user),
        fields: () => [pick("decision", "Decision", ["Confirmed", "Refused"]), field("note", "Note", "Small Text")] },
      { label: "Withdraw", method: "role_grants.withdraw_role_grant", roles: OWNER, when: (doc) => ["Awaiting Owner", "Confirmed"].includes(doc.status),
        fields: () => [field("note", "Note", "Small Text")] },
    ],
    "EGID Company Bank Change": [
      { label: "Submit for Approval", method: "company_accounts.submit_company_bank_change", roles: FINANCE, when: (doc) => doc.status === "Draft" },
      { label: "Review", method: "company_accounts.review_company_bank_change", roles: VERIFIER, when: (doc) => doc.status === "Awaiting Review",
        fields: () => [decision, field("note", "Note", "Small Text")] },
      { label: "Decide", method: "company_accounts.decide_company_bank_change", roles: OWNER, when: (doc) => doc.status === "Awaiting Owner",
        fields: () => [decision, field("note", "Note", "Small Text")] },
    ],
    "EGID Site Item": [
      { label: "Approve Content", method: "site_content.approve_item", roles: OWNER, when: (doc) => doc.review_status === "Under Review" },
    ],
    "EGID Project Stage Template": [
      { label: "Review Stage Mapping", method: "rc7_catalog.approve_rc7_stage_mapping", roles: SYSTEM, when: (doc) => ["Draft", "In Review"].includes(doc.publication_status),
        fields: () => [decision, field("note", "Note", "Small Text", optional)] },
    ],
  };
  for (const doctype of ["EGID Project Stage Template", "EGID Operating Workflow Template"]) {
    (ACTIONS[doctype] = ACTIONS[doctype] || []).push(
      { label: "Review", method: "rc7_catalog.review_rc7_reference_template", roles: SYSTEM, args: { doctype }, when: (doc) => ["Draft", "In Review"].includes(doc.publication_status),
        fields: () => [decision, field("note", "Note", "Small Text", optional)] },
      { label: "Publish", method: "rc7_catalog.publish_rc7_reference_template", roles: SYSTEM, args: { doctype }, when: (doc) => doc.publication_status === "Approved",
        fields: () => [field("allow_indexing", "Show in Search Engines", "Check", optional)] });
  }

  const freeLedgers = async (frm) => {
    if (frm.doc.status !== "Draft" || !frm.doc.company || !FINANCE.some((role) => frappe.user_roles.includes(role))) return;
    const { message } = await frappe.call({ method: "egid_core.api.v1.company_accounts.free_ledgers", type: "GET", args: { company: frm.doc.company } });
    frm.fields_dict.use_ledger.set_data(message || []);
  };
  frappe.ui.form.on("EGID Payment Release", {
    setup(frm) {
      frm.set_query("voucher_no", () => ({ filters: { company: frm.doc.company, docstatus: 0 } }));
    },
  });
  frappe.ui.form.on("EGID Company Bank Change", {
    setup(frm) {
      frm.set_query("bank_account", () => ({ filters: { company: frm.doc.company, is_company_account: 1, include_disabled: 1 } }));
    },
    refresh: freeLedgers,
    company: freeLedgers,
  });

  for (const [doctype, actions] of Object.entries(ACTIONS)) {
    frappe.ui.form.on(doctype, {
      refresh(frm) {
        if (frm.is_new()) return;
        for (const action of actions) {
          if (!action.roles.some((role) => frappe.user_roles.includes(role)) || (action.when && !action.when(frm.doc))) continue;
          frm.add_custom_button(__(action.label), async () => {
            if (frm.is_dirty()) return frappe.msgprint(__("Save your changes first."));
            if (action.run) return action.run(frm.doc);
            const send = (values) => frappe.call({
              method: "egid_core.api.v1." + action.method, type: "POST", freeze: true,
              args: { [action.key || "name"]: frm.doc.name, egid_seen: [frm.doctype, frm.doc.name, frm.doc.modified].join("|"), ...action.args, ...action.sends?.(frm.doc), ...(action.payload ? { payload: JSON.stringify(values) } : values) },
              callback: ({ message }) => action.opens && message && message.name ? frappe.set_route("Form", action.opens, message.name) : frm.reload_doc(),
            });
            if (!action.fields) return frappe.confirm(__("{0}?", [__(action.label)]), () => send({}));
            if (action.needs) await new Promise((done) => frappe.model.with_doctype(action.needs, done));
            const fields = action.fields(frm.doc).map((item) => ({ ...item, label: __(item.label),
              options: item.fieldtype === "Select" ? [].concat(typeof item.options === "string" ? item.options.split("\n") : item.options)
                .filter(Boolean).map((value) => ({ value, label: __(value) })) : item.options }));
            // Empty answers are left out, so the server keeps its own defaults.
            frappe.prompt(fields, (values) => send(Object.fromEntries(Object.entries(values).filter(([, value]) => value !== undefined && value !== null && value !== ""))), __(action.label));
          }, __("EGID Steps"));
        }
      },
    });
  }
}

/* Top management: decisions that wait, then the state of the whole work. The server decides what each role may see. */
frappe.pages["egid-management"].on_page_load = (wrapper) => {
  const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Management Dashboard"), single_column: true });
  const safe = (value) => frappe.utils.escape_html(String(value ?? ""));
  const body = document.createElement("div");
  body.className = "egid-management";
  page.body.append(body);
  let lists = [];

  const card = (item, waiting) => {
    const look = `egid-management__card${item.alert ? " is-alert" : waiting && item.count ? " is-waiting" : ""}`;
    const inside = `<span>${safe(__(item.label))}</span><strong>${safe(item.count)}</strong>`;
    if (!item.doctype) return `<div class="${look}">${inside}</div>`;
    lists.push(item);
    return `<button type="button" class="${look}" data-list="${lists.length - 1}">${inside}</button>`;
  };
  const section = (title, items, waiting) => `<section><h4>${safe(title)}</h4><div class="egid-management__cards">${items.map((item) => card(item, waiting)).join("")}</div></section>`;

  const load = () => frappe.call({ method: "egid_core.api.v1.management.get_management_overview", type: "GET" }).then(({ message }) => {
    lists = [];
    const waiting = message.decisions.filter((item) => item.count);
    const closed = message.closed.map((row) => row.section);
    body.innerHTML = (message.decisions.length ? waiting.length ? section(__("Waiting for your decision"), waiting, true)
      : `<section><h4>${__("Waiting for your decision")}</h4><p class="text-muted">${__("Nothing waits for you now.")}</p></section>` : "")
      + message.groups.map((group) => section(__(group.title), group.items)).join("")
      + `<section><h4>${__("Readiness to Operate")}</h4><div class="egid-management__ready">${message.readiness.map((item) =>
        `<span>${item.ready ? "✅" : "⏳"} ${safe(__(item.label))}: <b>${item.ready ? __("Ready") : __("Not ready yet")}</b></span>`).join("")}</div>
        ${closed.length ? `<p class="mt-3">🔧 ${__("Closed for maintenance")}: ${closed.map((name) => safe(__(name))).join(" · ")}</p>` : ""}</section>`;
  });
  body.addEventListener("click", (event) => {
    const target = event.target.closest("[data-list]");
    if (!target) return;
    const { doctype, filters } = lists[Number(target.dataset.list)];
    frappe.set_route("List", doctype, "List", filters);
  });
  page.set_primary_action(__("Refresh"), load);
  const month = (back) => {
    const day = frappe.datetime.add_months(frappe.datetime.month_start(), -back);
    return [day, back ? frappe.datetime.add_days(frappe.datetime.add_months(day, 1), -1) : frappe.datetime.get_today()];
  };
  const table = (head, rows) => `<table><thead><tr>${head.map((text) => `<th>${safe(text)}</th>`).join("")}</tr></thead>
    <tbody>${rows.map((row) => `<tr>${row.map((text) => `<td>${safe(text)}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
  const report = (data) => `<!doctype html><html lang="${frappe.boot.lang}" dir="${frappe.utils.is_rtl() ? "rtl" : "ltr"}"><head><meta charset="utf-8">
    <title>EGID · ${safe(__("Management Report"))} · ${safe(data.from_date)}</title><style>
    @page{size:A4;margin:14mm}body{font:14px/1.6 "IBM Plex Sans Arabic",Tahoma,Arial,sans-serif;color:#1c1c1e;max-width:190mm;margin:0 auto;padding:12px}
    h1{font-size:22px;margin:0;color:#7a5a1e}h2{font-size:16px;margin:20px 0 6px;color:#7a5a1e}table{width:100%;border-collapse:collapse;page-break-inside:avoid}
    th,td{border:1px solid #d8d3c7;padding:5px 9px;text-align:start}th{background:#f6f1e6}td+td,th+th{width:26%}p{margin:4px 0}</style></head><body>
    <h1>EGID · ${safe(__("Management Report"))}</h1><p>${safe(__("Period"))}: <bdi>${safe(data.from_date)}</bdi> – <bdi>${safe(data.to_date)}</bdi></p>
    <h2>${safe(__("Activity in the Period"))}</h2>${table([__("Item"), __("This Period"), __("Previous Period")], data.activity.map((row) => [__(row.label), row.count, row.previous]))}
    ${data.money ? `<h2>${safe(__("Recorded Money"))}</h2>${table([__("Item"), __("Total")], data.money.map((row) => [__(row.label),
      row.totals.map((sum) => `${format_number(sum.amount, null, 2)} ${sum.currency}`).join(" · ") || __("Nothing recorded")]))}
      <p>${safe(__("EGID records payments made outside the system. This is not an accounting statement."))}</p>` : ""}
    ${data.groups.map((group) => `<h2>${safe(__(group.title))} · ${safe(__("Now"))}</h2>${table([__("Item"), __("Count")], group.items.map((row) => [__(row.label), row.count]))}`).join("")}
    <p>${safe(__("Made on"))} <bdi>${safe(data.made_on)}</bdi></p></body></html>`;
  page.add_inner_button(__("Print Period Report"), () => {
    const [from_date, to_date] = month(1);
    frappe.prompt([
      { fieldname: "from_date", label: __("From Date"), fieldtype: "Date", reqd: 1, default: from_date },
      { fieldname: "to_date", label: __("To Date"), fieldtype: "Date", reqd: 1, default: to_date },
    ], (values) => {
      // Opened by the click itself, so the browser does not block it.
      const view = window.open("", "_blank");
      frappe.call({ method: "egid_core.api.v1.management.get_management_report", type: "GET", args: values }).then(({ message }) => {
        if (!view) { frappe.msgprint(__("Allow pop-up windows to print the report.")); return; }
        view.document.write(report(message));
        view.document.close();
        view.focus();
        view.print();
      }, () => view && view.close());
    }, __("Management Report"), __("Print"));
  });
  page.add_inner_button(__("EGID Control Center"), () => frappe.set_route("Form", "EGID Control Center"));
  wrapper.egidLoad = load;
};
frappe.pages["egid-management"].on_page_show = (wrapper) => wrapper.egidLoad();

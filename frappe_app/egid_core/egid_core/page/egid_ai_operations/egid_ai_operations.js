frappe.pages["egid-ai-operations"].on_page_load = function (wrapper) {
    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __("EGID AI Operations"),
        single_column: true
    });

    const esc = (value) => frappe.utils.escape_html(String(value == null ? "—" : value));
    let humanAuthority = "manager";
    const root = $(`<div class="egid-ai-ops">
        <div class="alert alert-info">
            <strong>${__("Human-supervised AI operations")}</strong>
            <div>${__("Agents are advisory-only. Human managers review outputs; owner and senior management remain the escalation authority.")}</div>
        </div>
        <div class="row">
            <div class="col-md-6"><div class="egid-ops-panel">
                <h4>${__("Agent supervision")}</h4>
                <div class="egid-agent-list text-muted">${__("Loading agent supervision…")}</div>
            </div></div>
            <div class="col-md-6"><div class="egid-ops-panel">
                <h4>${__("Human review queue")}</h4>
                <div class="egid-review-list text-muted">${__("Loading review queue…")}</div>
            </div></div>
        </div>
        <div class="egid-ops-panel egid-worker-panel">
            <h4>${__("Worker and execution health")}</h4>
            <div class="egid-worker-status text-muted">${__("Checking private runtime…")}</div>
        </div>
        <div class="text-muted small egid-ops-footnote">
            ${__("Workers run only as a separately controlled server process. Every result requires human review; external communications and business decisions remain outside agent authority.")}
        </div>
    </div>`);
    page.main.append(root);
    page.add_inner_button(__("Refresh"), () => refresh());

    function call(method, args) {
        // The server accepts reading only as GET and saving only as POST.
        const type = /^(assign|review)_/.test(method) ? "POST" : "GET";
        return frappe.call({ method: "egid_core.api.v1.ai_operations." + method, type, args: args || {} });
    }

    function assignManager(agent) {
        const dialog = new frappe.ui.Dialog({
            title: __("Assign human manager"),
            fields: [
                {fieldname: "manager_user", label: __("Direct manager"), fieldtype: "Link", options: "User", reqd: 1},
                {fieldname: "backup_manager_user", label: __("Backup manager"), fieldtype: "Link", options: "User"},
                {fieldname: "scope", label: __("Review scope"), fieldtype: "Data", reqd: 1,
                    default: "full_agent_workflow_review"},
                {fieldname: "reason", label: __("Assignment reason"), fieldtype: "Small Text", reqd: 1}
            ],
            primary_action_label: __("Save assignment"),
            primary_action(values) {
                dialog.disable_primary_action();
                call("assign_agent_manager", {
                    agent_id: agent.agent_id,
                    manager_user: values.manager_user,
                    backup_manager_user: values.backup_manager_user || "",
                    scope: values.scope,
                    reason: values.reason
                }).then(() => {
                    dialog.hide();
                    frappe.show_alert({message: __("Human manager assignment saved"), indicator: "green"});
                    refresh();
                }).catch(() => dialog.enable_primary_action());
            }
        });
        dialog.show();
    }

    function reviewTask(task, decision) {
        const labels = {
            confirm: __("Confirm output"),
            return: __("Return for correction"),
            escalate: __("Escalate to owner / senior management")
        };
        frappe.prompt([
            {fieldname: "reason", label: __("Review reason / evidence checked"), fieldtype: "Small Text", reqd: 1}
        ], (values) => {
            call("review_agent_task", {
                task_id: task.task_id,
                decision,
                reason: values.reason
            }).then(() => {
                frappe.show_alert({message: __("Review decision recorded"), indicator: "green"});
                refresh();
            });
        }, labels[decision], __("Record decision"));
    }

    function reassignTask(task) {
        call("eligible_agents_for_task", {
            task_type: task.task_type,
            exclude_agent_id: task.assigned_agent_id || ""
        }).then((response) => {
            const candidates = (response.message || response).eligible_agents || [];
            if (!candidates.length) {
                frappe.msgprint(__("No other Active agent currently has the required capability and a direct human manager."));
                return;
            }
            const options = candidates.map((item) => ({
                label: item.display_name + " (" + item.agent_id + ")",
                value: item.agent_id
            }));
            const dialog = new frappe.ui.Dialog({
                title: __("Reassign task to an eligible substitute"),
                fields: [
                    {fieldname: "agent_id", label: __("Substitute agent"), fieldtype: "Select",
                        options: options.map((item) => item.label).join("\n"), reqd: 1},
                    {fieldname: "reason", label: __("Substitution reason"), fieldtype: "Small Text", reqd: 1}
                ],
                primary_action_label: __("Reassign task"),
                primary_action(values) {
                    const selected = options.find((item) => item.label === values.agent_id || item.value === values.agent_id);
                    if (!selected) {
                        frappe.msgprint(__("Select a valid eligible agent."));
                        return;
                    }
                    dialog.disable_primary_action();
                    call("assign_agent_task", {
                        task_id: task.task_id,
                        agent_id: selected.value,
                        reason: values.reason,
                        substitute_for_agent_id: task.assigned_agent_id || ""
                    }).then(() => {
                        dialog.hide();
                        frappe.show_alert({message: __("Task reassigned to the selected agent"), indicator: "green"});
                        refresh();
                    }).catch(() => dialog.enable_primary_action());
                }
            });
            dialog.show();
            dialog.set_value("agent_id", options[0].label);
        }).catch(() => {
            frappe.msgprint(__("Unable to load eligible substitutes from the private runtime."));
        });
    }

    function showAgentHistory(agent) {
        call("get_agent_supervision_history", {agent_id: agent.agent_id}).then((response) => {
            const data = response.message || response;
            const events = data.events || [];
            const rows = events.map((event) => `
                <tr>
                    <td>${esc(event.created_at)}</td>
                    <td>${esc(event.manager_id)}</td>
                    <td>${esc(event.backup_manager_id)}</td>
                    <td>${esc(event.assigned_by)}</td>
                    <td>${esc(event.reason)}</td>
                </tr>`).join("");
            const body = rows
                ? `<div class="table-responsive"><table class="table table-bordered table-condensed">
                    <thead><tr><th>${__("Recorded at")}</th><th>${__("Direct manager")}</th>
                    <th>${__("Backup manager")}</th><th>${__("Assigned by")}</th><th>${__("Reason")}</th></tr></thead>
                    <tbody>${rows}</tbody></table></div>`
                : `<p class="text-muted">${__("No manager assignment history is recorded for this agent.")}</p>`;
            frappe.msgprint({title: __("Human supervision history") + " — " + esc(agent.display_name || agent.agent_id),
                message: body, wide: true});
        }).catch(() => frappe.msgprint(__("Unable to load the supervision audit history.")));
    }

    function renderAgents(items) {
        const canAssignManagers = frappe.user.has_role("System Manager") ||
            frappe.user.has_role("EGID AI Operations Manager");
        const html = items.map((item) => {
            const assigned = item.manager_id;
            const status = assigned ? __("Manager assigned") : __("Owner / senior management fallback — direct manager required");
            return `<div class="egid-ops-item">
                <div class="egid-ops-item-head">
                    <strong>${esc(item.display_name || item.agent_id)}</strong>
                    <span class="indicator-pill ${assigned ? "green" : "orange"}">${esc(status)}</span>
                </div>
                <div class="text-muted small">${__("Agent ID")}: ${esc(item.agent_id)} · ${__("Lifecycle")}: ${esc(item.lifecycle_status || "unknown")} · ${__("Version")}: ${esc(item.version || "—")}</div>
                <div class="text-muted small">${__("Direct manager")}: ${esc(item.manager_id || __("Not assigned"))}</div>
                <div class="text-muted small">${__("Backup manager")}: ${esc(item.backup_manager_id || __("Not assigned"))}</div>
                <div class="text-muted small">${__("Escalation")}: ${esc(item.escalation_authority)}</div>
                <div class="text-muted small">${__("Last manager assignment")}: ${esc(item.updated_at || item.effective_at || __("Not recorded"))}</div>
                <div class="text-muted small">${esc(item.purpose || "")}</div>
                <button class="btn btn-xs btn-default egid-agent-history" data-agent="${esc(item.agent_id)}">${__("Assignment history")}</button>
                ${canAssignManagers ? `<button class="btn btn-xs btn-default egid-assign-manager" data-agent="${esc(item.agent_id)}">
                    ${assigned ? __("Change manager") : __("Assign manager")}
                </button>` : ""}
            </div>`;
        }).join("");
        root.find(".egid-agent-list").html(html || `<p class="text-muted">${__("No agents registered.")}</p>`);
        root.find(".egid-assign-manager").on("click", function () {
            const id = $(this).attr("data-agent");
            const item = items.find((x) => x.agent_id === id);
            if (item) assignManager(item);
        });
        root.find(".egid-agent-history").on("click", function () {
            const id = $(this).attr("data-agent");
            const item = items.find((x) => x.agent_id === id);
            if (item) showAgentHistory(item);
        });
    }

    function showTaskEvidence(task) {
        call("get_agent_task_execution_results", {task_id: task.task_id}).then((response) => {
            const data = response.message || response;
            const results = data.results || [];
            const blocks = results.map((item) => {
                const status = item.integrity_verified
                    ? __("Checksum verified")
                    : __("Integrity check failed — do not rely on this output");
                const rendered = esc(JSON.stringify(item.result, null, 2));
                return `<div class="egid-evidence-block">
                    <div><strong>${__("Attempt")} ${esc(item.attempt)}</strong>
                        <span class="indicator-pill ${item.integrity_verified ? "green" : "red"}">${esc(status)}</span></div>
                    <div class="text-muted small">${__("Created")}: ${esc(item.created_at)} · SHA-256: ${esc(item.result_sha256)}</div>
                    <pre class="egid-evidence-json">${rendered}</pre>
                </div>`;
            }).join("");
            const body = blocks || `<p class="text-muted">${__("No execution evidence is stored for this task yet.")}</p>`;
            frappe.msgprint({
                title: __("Agent execution evidence") + " — " + esc(task.title || task.task_id),
                message: body,
                wide: true
            });
        }).catch(() => frappe.msgprint({
            title: __("Execution evidence unavailable"),
            message: __("The private runtime could not provide evidence for this task. The review decision remains pending.")
        }));
    }

    function renderReviewHistory(events) {
        const reviews = (events || []).filter((event) =>
            String(event.event_type || "").startsWith("human_review_")
        ).slice(-5).reverse();
        if (!reviews.length) {
            return `<div class="egid-review-history text-muted small">${__("No previous human review decisions are recorded.")}</div>`;
        }
        const rows = reviews.map((event) => {
            const decision = String(event.event_type || "").replace("human_review_", "").replaceAll("_", " ");
            return `<div class="egid-review-history-item">
                <strong>${esc(decision)}</strong>
                <span class="text-muted small">${esc(event.occurred_at)} · ${esc(event.actor_id)}</span>
                <div>${esc(event.reason || __("No reason supplied"))}</div>
            </div>`;
        }).join("");
        return `<div class="egid-review-history"><strong>${__("Recent review history")}</strong>${rows}</div>`;
    }

    function renderQueue(items) {
        const html = items.map((task) => {
            const review = task.human_review || {};
            const buttons = review.review_status === "pending" || review.review_status === "returned" || review.review_status === "escalated";
            const principal = "human:" + frappe.session.user;
            const isAssignedReviewer = review.manager_id === principal || review.backup_manager_id === principal;
            const isOperationsAdmin = frappe.user.has_role("System Manager") ||
                frappe.user.has_role("EGID AI Operations Manager");
            const isOwner = humanAuthority === "owner";
            const canReview = isAssignedReviewer || isOwner;
            const canEscalate = canReview || isOperationsAdmin;
            return `<div class="egid-ops-item">
                <div class="egid-ops-item-head"><strong>${esc(task.title)}</strong>
                    <span class="indicator-pill orange">${esc(review.review_status)}</span></div>
                <div class="text-muted small">${__("Task")}: ${esc(task.task_id)}</div>
                <div class="text-muted small">${__("Agent")}: ${esc(task.assigned_agent_id)}</div>
                <div class="text-muted small">${__("Responsible manager")}: ${esc(review.manager_id)}</div>
                <p>${esc(task.result_summary || task.description || __("No summary supplied"))}</p>
                ${renderReviewHistory(task.events)}
                <button class="btn btn-xs btn-default egid-task-evidence" data-task="${esc(task.task_id)}">${__("View execution evidence")}</button>
                ${buttons && canEscalate ? `<div class="egid-review-actions">
                    ${canReview ? `<button class="btn btn-xs btn-primary" data-task="${esc(task.task_id)}" data-decision="confirm">${__("Confirm")}</button>
                    <button class="btn btn-xs btn-default" data-task="${esc(task.task_id)}" data-decision="return">${__("Return")}</button>
                    <button class="btn btn-xs btn-info egid-reassign-task" data-task="${esc(task.task_id)}">${__("Reassign")}</button>` : ""}
                    <button class="btn btn-xs btn-warning" data-task="${esc(task.task_id)}" data-decision="escalate">${__("Escalate")}</button>
                </div>` : ""}
            </div>`;
        }).join("");
        root.find(".egid-review-list").html(html || `<p class="text-muted">${__("No tasks awaiting human review.")}</p>`);
        root.find(".egid-review-actions button[data-decision]").on("click", function () {
            const task = items.find((x) => x.task_id === $(this).attr("data-task"));
            if (task) reviewTask(task, $(this).attr("data-decision"));
        });
        root.find(".egid-task-evidence").on("click", function () {
            const task = items.find((x) => x.task_id === $(this).attr("data-task"));
            if (task) showTaskEvidence(task);
        });
        root.find(".egid-reassign-task").on("click", function () {
            const task = items.find((x) => x.task_id === $(this).attr("data-task"));
            if (task) reassignTask(task);
        });
    }

    function renderWorkerStatus(data) {
        const status = data || {};
        const processes = status.worker_processes || [];
        const leases = status.lease_counts || {};
        const enabled = status.worker_enabled === true;
        const html = `<div class="egid-worker-grid">
            <div><strong>${__("Worker switch")}</strong><div>${esc(enabled ? __("Enabled") : __("Disabled by configuration"))}</div></div>
            <div><strong>${__("Execution adapter")}</strong><div>${esc(status.execution_backend || "not_verified")}</div></div>
            <div><strong>${__("Configured providers")}</strong><div>${esc(status.configured_provider_count || 0)} / 4</div></div>
            <div><strong>${__("Circuit breaker")}</strong><div>${esc((status.circuit_breaker || {}).state || "not_verified")}</div></div>
            <div><strong>${__("Active leases")}</strong><div>${esc(leases.leased || 0)}</div></div>
            <div><strong>${__("Retry queue")}</strong><div>${esc(leases.retry || 0)}</div></div>
            <div><strong>${__("Dead-letter tasks")}</strong><div>${esc(leases.dead_letter || 0)}</div></div>
            <div><strong>${__("Human review required")}</strong><div>${esc(status.human_review_required ? __("Yes") : __("Not verified"))}</div></div>
        </div>` + (processes.length ? processes.map((item) => `<div class="text-muted small">${esc(item.worker_id)} · ${esc(item.state)} · ${item.healthy ? __("Heartbeat healthy") : __("Heartbeat stale")} · ${__("Completed")}: ${esc(item.completed_count)} · ${__("Failed")}: ${esc(item.failed_count)}</div>`).join("") : `<p class="text-muted">${enabled ? __("No worker heartbeat received yet.") : __("No worker process is configured as enabled.")}</p>`);
        root.find(".egid-worker-status").html(html);
    }

    function refresh() {
        humanAuthority = "manager";
        root.find(".egid-agent-list,.egid-review-list,.egid-worker-status").text(__("Loading…"));
        Promise.allSettled([
            call("list_agent_supervision"),
            call("list_human_review_queue", {limit: 100}),
            call("worker_operations_status")
        ]).then(([agents, queue, workers]) => {
            if (agents.status === "fulfilled") {
                const data = agents.value.message || agents.value;
                humanAuthority = data.authority || "manager";
                renderAgents(data.supervision || []);
            } else {
                root.find(".egid-agent-list").text(__("Agent supervision is unavailable; verify the private runtime connection."));
            }
            if (queue.status === "fulfilled") {
                const data = queue.value.message || queue.value;
                renderQueue(data.items || []);
            } else {
                root.find(".egid-review-list").text(__("Human review queue is unavailable; verify the assigned manager identity."));
            }
            if (workers.status === "fulfilled") {
                renderWorkerStatus(workers.value.message || workers.value);
            } else {
                root.find(".egid-worker-status").text(__("Worker health is not verified because the private runtime could not be reached."));
            }
        });
    }

    $("<style>").text(`
        .egid-ai-ops { padding: 8px 0 24px; }
        .egid-worker-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:12px; margin:12px 0; }
        .egid-worker-grid > div { border:1px solid var(--border-color); border-radius:8px; padding:10px; }
        .egid-ops-panel { background: var(--card-bg); border: 1px solid var(--border-color);
            border-radius: 10px; padding: 16px; margin-bottom: 16px; min-height: 240px; }
        .egid-ops-item { border-top: 1px solid var(--border-color); padding: 12px 0; }
        .egid-ops-item-head { display:flex; align-items:center; justify-content:space-between; gap:8px; flex-wrap:wrap; }
        .egid-ops-item p { margin: 8px 0; white-space: pre-wrap; }
        .egid-evidence-block { border-top:1px solid var(--border-color); padding:12px 0; }
        .egid-review-history { border-top:1px solid var(--border-color); margin-top:10px; padding-top:8px; }
        .egid-review-history-item { border-inline-start:2px solid var(--border-color); padding:5px 9px; margin:7px 0; }
        .egid-review-history-item > .text-muted { display:block; }
        .egid-evidence-json { max-height:55vh; overflow:auto; white-space:pre-wrap; overflow-wrap:anywhere; }

        .egid-ops-item .btn { margin: 6px 4px 0 0; }
        .egid-ops-footnote { padding-top: 8px; }
    `).appendTo(document.head);
    refresh();
};

/* EGID Frappe API client — same-origin session integration.
 * Do not put API keys, passwords, owner codes or session tokens in this file.
 * It is safe to load in the static preview: no requests are sent until a
 * same-origin Frappe base path is explicitly configured.
 */
(function (global) {
  "use strict";

  // Prefer the message written for the user over the raw exception class and traceback.
  function serverMessage(payload) {
    try {
      const messages = JSON.parse(payload._server_messages || "[]")
        .map((entry) => JSON.parse(entry).message)
        .filter(Boolean)
        .map((message) => new DOMParser().parseFromString(String(message), "text/html").body.textContent.trim())
        .filter(Boolean);
      if (messages.length) return messages.join(" ");
    } catch (_parseError) { /* fall through to the exception text */ }
    const text = String(payload.exception || payload.message || "EGID service request failed");
    return text.replace(/^[\w.]+(Error|Exception):\s*/, "");
  }

  function createClient(options) {
    const config = options || {};
    const baseUrl = new URL(config.basePath || "/", global.location.origin);
    if (baseUrl.origin !== global.location.origin || baseUrl.search || baseUrl.hash) {
      throw new TypeError("Frappe basePath must be a same-origin path without query or fragment");
    }
    const base = baseUrl.pathname.replace(/\/+$/, "");
    const requestedTimeout = Number(config.timeoutMs || 15000);
    const timeoutMs = Number.isFinite(requestedTimeout) ? Math.min(Math.max(requestedTimeout, 1000), 60000) : 15000;

    let csrfToken = "";
    async function sessionCsrfToken(refresh) {
      if (csrfToken && !refresh) return csrfToken;
      csrfToken = "";
      const context = await request("egid_core.api.v1.bootstrap.get_context");
      csrfToken = String((context && context.csrf_token) || "");
      if (!csrfToken) throw new Error("Sign in to your EGID account before sending this request");
      return csrfToken;
    }

    async function request(methodPath, args, httpMethod, isRetry) {
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), timeoutMs);
      const method = httpMethod || "GET";
      const url = new URL(base + "/api/method/" + methodPath, global.location.origin);
      const headers = { Accept: "application/json" };
      const init = {
        method,
        headers,
        credentials: "same-origin",
        signal: controller.signal
      };

      const language = global.document && global.document.documentElement.lang === "en" ? "en" : "ar";
      if (method === "GET") url.searchParams.set("_lang", language);
      if (method === "GET" && args) {
        Object.entries(args).forEach(([key, value]) => {
          if (value !== undefined && value !== null && value !== "") url.searchParams.set(key, String(value));
        });
      } else if (method !== "GET") {
        headers["Content-Type"] = "application/json";
        let csrf = "";
        try {
          csrf = await sessionCsrfToken(isRetry);
        } catch (error) {
          clearTimeout(timeout);
          throw error;
        }
        headers["X-Frappe-CSRF-Token"] = csrf;
        init.body = JSON.stringify({ ...(args || {}), _lang: language });
      }

      try {
        const response = await fetch(url.toString(), init);
        let payload;
        try {
          payload = await response.json();
        } catch (_parseError) {
          throw new Error("EGID service returned a non-JSON response");
        }
        if (!response.ok) {
          // An expired token is rejected before the method runs, so one retry cannot duplicate a write.
          if (method !== "GET" && !isRetry && payload.exc_type === "CSRFTokenError") {
            return await request(methodPath, args, httpMethod, true);
          }
          const error = new Error(serverMessage(payload));
          error.status = response.status;
          error.payload = payload;
          throw error;
        }
        return payload.message !== undefined ? payload.message : payload;
      } finally {
        clearTimeout(timeout);
      }
    }

    async function uploadSiteImage(file) {
      if (!file) throw new Error("Choose an image first");
      const body = new FormData();
      body.append("file", file);
      body.append("is_private", "0");
      const response = await fetch(base + "/api/method/upload_file", {
        method: "POST", credentials: "same-origin", headers: { Accept: "application/json", "X-Frappe-CSRF-Token": await sessionCsrfToken() }, body
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(serverMessage(payload));
      return payload.message.file_url;
    }

    return Object.freeze({
      getPanel: () => request("egid_core.api.v1.panels.get_panel"),
      getSiteContent: () => request("egid_core.api.v1.site_content.get_content"),
      siteContent: (method, input) => request("egid_core.api.v1.site_content." + method, input, "POST"),
      uploadSiteImage,
      getHealth: () => request("egid_core.api.v1.health.get_health"),
      getContext: () => request("egid_core.api.v1.bootstrap.get_context"),
      getReferenceCatalog: () => request("egid_core.api.v1.rc7_catalog.get_reference_catalog"),
      getPublishedServiceCatalog: (filters) => request("egid_core.api.v1.rc7_catalog.get_published_service_catalog", filters || {}),
      listPublishedServiceCatalog: (filters) => request("egid_core.api.v1.rc7_catalog.get_published_service_catalog", filters || {}),
      // The server gives fifty at a time. The site shows them all, so an older asset does not vanish behind the fiftieth.
      listPublishedAssets: async (filters) => {
        const found = new Map();
        for (let start = 0; start < 2000; start += 50) {
          const page = await request("egid_core.api.v1.assets.list_published", { ...filters, start, page_length: 50 });
          const rows = (page && page.items) || [];
          rows.forEach((row) => found.set(row.name, row));
          if (rows.length < 50) break;
        }
        return { items: [...found.values()] };
      },
      listStoreProducts: (filters) => request("egid_core.api.v1.store.list_products", filters || {}),
      submitIndustrialAsset: (input) => request("egid_core.api.v1.assets.submit_asset", input, "POST"),
      submitAssetInquiry: (input) => request("egid_core.api.v1.assets.submit_inquiry", input, "POST"),
      cancelServiceRequest: (name) => request("egid_core.api.v1.requests.cancel_service_request", { name }, "POST"),
      acknowledgeViewing: (name) => request("egid_core.api.v1.brokerage.acknowledge_viewing", { name }, "POST"),
      getMyPortalOverview: () => request("egid_core.api.v1.projects.get_my_egid_portal_overview"),
      listExperts: () => request("egid_core.api.v1.experts.list_experts"),
      getMySessions: () => request("egid_core.api.v1.experts.get_my_sessions"),
      rateSession: (input) => request("egid_core.api.v1.experts.rate_session", input, "POST"),
      getMyNotices: () => request("egid_core.api.v1.notices.get_my_notices"),
      markNoticesRead: () => request("egid_core.api.v1.notices.mark_all_read", {}, "POST"),
      getRequestMessages: (name) => request("egid_core.api.v1.messages.get_messages", { service_request: name }),
      sendRequestMessage: (name, body) => request("egid_core.api.v1.messages.send_message", { service_request: name, body }, "POST"),
      getMyAssignments: () => request("egid_core.api.v1.partners.get_my_assignments"),
      getCompanyMessages: (assignment) => request("egid_core.api.v1.partners.get_company_messages", { assignment }),
      sendCompanyMessage: (assignment, body) => request("egid_core.api.v1.partners.send_company_message", { assignment, body }, "POST"),
      getMyRequirement: () => request("egid_core.api.v1.requirements.get_my_requirement"),
      saveMyRequirement: (requirement) => request("egid_core.api.v1.requirements.save_my_requirement", { requirement: JSON.stringify(requirement) }, "POST"),
      getMyMatches: () => request("egid_core.api.v1.requirements.get_my_matches"),
      getMyServiceRequest: (name) => request("egid_core.api.v1.requests.get_my_service_request", { name }),
      updateServiceRequest: (name, changes) => request("egid_core.api.v1.requests.update_service_request", { name, changes: JSON.stringify(changes) }, "POST"),
      createServiceRequest: (input) => request("egid_core.api.v1.requests.create_service_request", input, "POST"),
      requestConsultationSlot: (input) => request("egid_core.api.v1.requests.request_consultation_slot", input, "POST"),
      reviewAsset: (input) => request("egid_core.api.v1.assets.review_asset", input, "POST"),
      reviewAssetLicense: (input) => request("egid_core.api.v1.assets.review_asset_license", input, "POST"),
      reviewAssetCoordinates: (input) => request("egid_core.api.v1.assets.review_asset_coordinates", input, "POST"),
      calculateAssetCadCalibration: (input) => request("egid_core.api.v1.assets.calculate_asset_cad_calibration", input, "POST"),
      reviewAssetCadBoundary: (input) => request("egid_core.api.v1.assets.review_asset_cad_boundary", input, "POST"),
      publishAsset: (input) => request("egid_core.api.v1.assets.publish_asset", input, "POST"),
      listReviewQueue: (filters) => request("egid_core.api.v1.assets.list_review_queue", filters || {}),
      listInquiries: (filters) => request("egid_core.api.v1.assets.list_inquiries", filters || {}),
      updateInquiry: (input) => request("egid_core.api.v1.assets.update_inquiry", input, "POST"),
      getAssistantStatus: () => request("egid_core.api.v1.assistant.get_status"),
      getVisitorGuide: () => request("egid_core.api.v1.ai_team.get_visitor_guide"),
      askAssistant: (input) => request("egid_core.api.v1.assistant.ask", input, "POST"),
      askGeminiAssistant: (input) => request("egid_core.api.v1.assistant.ask_gemini", input, "POST"),
      getAgentSupervision: () => request("egid_core.api.v1.ai_operations.list_agent_supervision"),
      getHumanReviewQueue: (filters) => request("egid_core.api.v1.ai_operations.list_human_review_queue", filters || {}),
      assignAgentManager: (input) => request("egid_core.api.v1.ai_operations.assign_agent_manager", input, "POST"),
      reviewAgentTask: (input) => request("egid_core.api.v1.ai_operations.review_agent_task", input, "POST"),
      getAgentTaskExecutionResults: (input) => request("egid_core.api.v1.ai_operations.get_agent_task_execution_results", input)
    });
  }

  global.EGIDFrappeClient = Object.freeze({ create: createClient });
})(window);

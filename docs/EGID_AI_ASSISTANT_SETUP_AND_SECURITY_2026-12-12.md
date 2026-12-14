# EGID AI Assistant — Setup, Knowledge and Security

**Date:** 12 December 2026  
**Implementation baseline:** Frappe v16 / ERPNext v16 / Frappe CRM v16  
**Branch:** `EGID-UNIFIED-FRAPPE-CORE`  
**Knowledge pack:** `2026-12-12.2`

## 1. Current implementation

- The single supported assistant interface is `frontend/egid-assistant-hub.js`.
- The hub offers three modes: bundled local EGID knowledge, OpenAI GPT, and Gemini.
- GPT uses the OpenAI Responses API through the authenticated Frappe endpoint.
- The OpenAI default model is `gpt-6.2-astra`; an administrator may override it through server configuration.
- The GPT-6.2 request places EGID policy and curated knowledge in the first `developer` input item, before user history and the current question.
- Gemini is optional and also calls through the authenticated Frappe server.
- No provider key is accepted from the browser. Legacy browser-key prompts and session-key flows have been retired.
- The local mode works in the static preview using the bundled knowledge pack; it does not access live customer records.

## 2. Server-side provider configuration

Configure secrets only in the Frappe site's private configuration or the server's secret environment. Never commit secrets to Git, put them in HTML/JavaScript, or send them in chat.

| Provider | Secret | Optional model override | Default |
|---|---|---|---|
| OpenAI | `openai_api_key` or `OPENAI_API_KEY` | `openai_model` or `OPENAI_MODEL` | `gpt-6.2-astra` |
| Gemini | `gemini_api_key` or `GEMINI_API_KEY` | `gemini_model` or `GEMINI_MODEL` | `gemini-3.5-flash-lite` |

The actual upstream connection is not considered verified by a configuration flag. A successful authenticated assistant request is required to verify the provider path.

## 3. Frappe API behavior

- `get_status`: authenticated, non-secret provider configuration status and knowledge version.
- `ask`: authenticated OpenAI Responses API request.
- `ask_gemini`: authenticated Gemini request.
- Guest requests are rejected.
- API secrets are read only from server configuration/environment.
- Conversation content is not persisted by the assistant endpoints.
- Input limits: 4,000 characters per message; at most 8 prior messages and 8,000 history characters.
- A per-user 3-second cooldown limits accidental rapid repeats.
- Upstream request timeout: 5-second connect / 35-second read.
- Only allowlisted page-route keys are passed as page context; page headings and arbitrary browser data are not sent.
- Provider configuration state does not claim a successful upstream connection.

## 4. Knowledge and business rules

The bilingual knowledge pack covers EGID identity, industrial-only controlled brokerage, the complete industrial project lifecycle, service categories, licensing/compliance, contact consent, external-provider agreements, written service-cost confirmation, consultation handling, finance safeguards and AI governance.

Important response rules:
- Do not invent property listings, prices, current availability, approvals, project statuses or completed actions.
- Brokerage commission is based on the approved mandate/agreement and deal record; do not state a universal rate.
- The 15% consultation commission is separate from service cost. Consultation duration defaults to 60 minutes; EGID administration sets the fee.
- A bank-transfer reference is not proof of payment. Finance must review payment before a separate appointment confirmation.
- A preferred contact window is not a confirmed appointment.
- AI is advisory only. It cannot approve, publish, assign, pay, send final customer replies, or make legal/financial/engineering decisions.
- Human EGID staff retain approval and audit responsibility.

## 5. Release gates still required

The following are intentionally not marked complete:
1. Deploy the Frappe v16 site to an approved host.
2. Configure the provider secret in the private server environment.
3. Verify authenticated status and one successful provider response from the deployed site.
4. Verify rate limits, permissions and error handling in the deployed environment.
5. Confirm privacy notice, retention and legal wording before customer-facing production use.

Until these gates pass, the static GitHub Pages build is only a preview. It is not a live Frappe customer portal and must not be described as connected to live EGID records.

## 6. Internal assistant access boundary — 13 December 2026

The GPT/Gemini assistant endpoints and live assistant interface are restricted to authenticated internal EGID roles:

- System Manager
- EGID Verification Officer
- EGID Brokerage Officer
- EGID Finance Officer
- EGID Project Manager
- EGID Read Only Auditor
- EGID AI Operations Manager
- EGID AI Agent Supervisor

EGID Client and EGID Expert accounts are denied by the server with an authorization response. The UI checks the Frappe role context for usability, but server-side authorization remains authoritative. A client-facing assistant, if approved in the future, must be designed as a separate service with its own approved policy, knowledge scope, privacy review and release gate.

The static GitHub Pages preview may demonstrate bundled local knowledge only. It has no access to live customer records and does not demonstrate a connected provider.


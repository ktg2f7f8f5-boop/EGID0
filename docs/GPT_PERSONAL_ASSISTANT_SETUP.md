# EGID GPT Personal Assistant — Deployment Notes

## Scope

The EGID interface includes a bilingual personal-assistant panel. In live mode it sends authenticated requests to the Frappe endpoint:

- `egid_core.api.v1.assistant.get_status` — authenticated, non-secret configuration/readiness status.
- `egid_core.api.v1.assistant.ask`
- OpenAI Responses API: `POST https://api.openai.com/v1/responses`

The assistant is informational. It does not publish industrial assets, create inquiries, change user records, assign work, or perform payments. Those actions remain in the authenticated EGID workflows.

The assistant loads its approved bilingual EGID knowledge from `frappe_app/egid_core/api/v1/assistant_knowledge.py`. The knowledge pack covers EGID identity, managed industrial brokerage, opportunity and inquiry workflows, project lifecycle, service domains, module availability labels, regional focus, map limitations, privacy boundaries, and page-specific guidance. The browser sends only the current route key and language as context; it does not send the page heading, full page DOM, or page record contents. The server accepts only allowlisted route keys and uses the route to select relevant guidance.

## Secure configuration

The OpenAI credential must be configured by the authorized EGID server administrator in the Frappe site's private configuration or server environment:

- Frappe site configuration key: `openai_api_key`
- Environment variable alternative: `OPENAI_API_KEY`
- Optional model override: `openai_model` or `OPENAI_MODEL`
- Default model identifier: `gpt-6.2-astra`

Do not place the credential in `index.html`, browser JavaScript, GitHub repository files, a public build artifact, a chat message, or a client-side setting. Do not commit a real site configuration file containing secrets.

Example server-side configuration shape (placeholder only):

```json
{
  "openai_api_key": "SET_THIS_ONLY_IN_PRIVATE_SERVER_CONFIGURATION",
  "openai_model": "gpt-6.2-astra"
}
```

The administrator must provision the secret through the server's approved secret-management process. Never send the key to the EGID frontend or store it in this repository. The configured default model is `gpt-6.2-astra`; the model can be overridden server-side with `openai_model` / `OPENAI_MODEL`.

## Authentication, privacy and limits

- Guest sessions are rejected; the personal assistant requires an authenticated Frappe session.
- Browser requests use the existing same-origin Frappe client and CSRF protection.
- Message length is limited to 4,000 characters; the recent conversation context is limited to eight messages and 8,000 characters.
- A short per-user cooldown reduces accidental rapid submissions.
- Requests use `store: false`; this endpoint does not create a persistent EGID chat transcript.
- The server does not return raw upstream error bodies or credentials.
- The UI discloses that messages are processed by the OpenAI API to generate replies; users are warned not to enter passwords, payment data, or confidential secrets.
- The assistant sends only the current route key and language; it does not transmit page headings, the full page DOM, or underlying customer records.
- Assistant answers are informational and must not be represented as verified legal, tax, financial, engineering, or regulatory determinations.

## Activation gate

The assistant is not considered active until all of the following are true:

1. Frappe and its database are deployed and reachable through the same-origin EGID route.
2. The authorized administrator has configured the OpenAI API key privately on that server.
3. The configured model is enabled for the project's API account.
4. An authenticated end-to-end test receives a real response.
5. The server's error and usage monitoring are reviewed.

Until then, the static GitHub Pages preview explicitly reports that GPT is unavailable; it must not show canned/demo answers as real GPT responses.

## Operational note

OpenAI API usage is separate from a ChatGPT subscription and may incur API charges according to the API project's billing and limits. Configure budget and usage alerts at the API project level before enabling the assistant for end users.


## Public preview owner-console boundary

The published GitHub Pages interface is a public, browser-only preview. Its admin console is a **local UI demonstration**, not owner authentication or authorization. No owner password, password hash, or owner credential is embedded in the page. The preview's demo control may switch the local interface into the admin-preview role so the UI can be reviewed; this state is not trusted by any server and must never protect real records or privileged operations.

Before production:
- remove the preview-only role switch from the production build;
- authenticate users through the deployed Frappe session;
- enforce every admin action and record-level permission on the server;
- verify the end-to-end workflow against a staging Frappe/MariaDB deployment.

Do not treat the public preview's local admin panel as evidence of a secure owner login.


## Readiness status behavior

The frontend first checks the authenticated Frappe session, then calls
`egid_core.api.v1.assistant.get_status`. This endpoint reports whether the
server-side OpenAI key is configured and returns the configured model and
knowledge-pack version. It never returns the key. It deliberately reports
`upstream_verified: false`: configuration presence is not proof of a working
OpenAI connection. Only a successful authenticated `assistant.ask` response
confirms the live request path. In the static GitHub Pages preview, no GPT
request is made and the UI explicitly remains in preview mode.


## Unified local, GPT and Gemini assistant

The preview now uses one assistant panel with three explicit providers:

- **Local:** offline, deterministic EGID knowledge-pack answers. It does not read account records, invent property facts, or pretend to call an AI model. Unknown questions receive an explicit knowledge-gap response.
- **GPT:** authenticated Frappe endpoint `egid_core.api.v1.assistant.ask` using the OpenAI Responses API.
- **Gemini:** authenticated Frappe endpoint `egid_core.api.v1.assistant.ask_gemini` using Gemini `generateContent`.

Gemini server configuration:
- Frappe private site config: `gemini_api_key`
- Server environment alternative: `GEMINI_API_KEY`
- Optional model override: `gemini_model` or `GEMINI_MODEL`
- Default model: `gemini-3.5-flash-lite`

Both GPT and Gemini secrets remain server-side and are never accepted from the browser. The former session-storage Gemini-key flow has been disabled and any legacy session key is cleared by the unified assistant. Both provider endpoints require an authenticated Frappe session, use bounded context, curated EGID knowledge, request timeouts and per-user cooldowns. A configured key is not treated as proof of upstream connectivity; a successful answer is required.

The static GitHub Pages preview can use the local knowledge provider immediately. GPT/Gemini remain unavailable until a Frappe backend is deployed, the user is authenticated there, and the corresponding server secret/model access are configured. The preview must not claim either external provider is live.

## Mobile layout and iOS safe areas

The page loads `frontend/egid-mobile-polish.css` after the base styles. It applies viewport-fit safe-area insets to the app shell, drawers, sheets, scrims and bottom notifications; uses dynamic viewport units for sheet sizing; prevents horizontal overflow in narrow layouts; and compacts the sheet/chat layout in landscape orientation. The assistant hub refreshes its visible labels when the document language/direction changes.

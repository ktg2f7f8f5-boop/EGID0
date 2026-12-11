# EGID GPT Personal Assistant — Deployment Notes

## Scope

The EGID interface includes a bilingual personal-assistant panel. In live mode it sends authenticated requests to the Frappe endpoint:

- `egid_core.api.v1.assistant.ask`
- OpenAI Responses API: `POST https://api.openai.com/v1/responses`

The assistant is informational. It does not publish industrial assets, create inquiries, change user records, assign work, or perform payments. Those actions remain in the authenticated EGID workflows.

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

The administrator must provision the secret through the server's approved secret-management process. Never send the key to the EGID frontend or store it in this repository.

## Authentication, privacy and limits

- Guest sessions are rejected; the personal assistant requires an authenticated Frappe session.
- Browser requests use the existing same-origin Frappe client and CSRF protection.
- Message length is limited to 4,000 characters; the recent conversation context is limited to eight messages and 8,000 characters.
- A short per-user cooldown reduces accidental rapid submissions.
- Requests use `store: false`; this endpoint does not create a persistent EGID chat transcript.
- The server does not return raw upstream error bodies or credentials.
- Users are warned not to enter passwords, payment data, or confidential secrets.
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

# Gemini API setup for EGID0

This guide covers the Gemini Developer API credential used by the private `agent-runtime` service. It does not configure Vertex AI or expose credentials to the browser.

## Target configuration

- Google Cloud project: `egid0-516706` (EGID0)
- API service: Gemini API / Generative Language API
- Service name: `generativelanguage.googleapis.com`
- Credential: API key restricted to the Gemini API and, where available, bound to a dedicated service account as an authorization key
- Runtime environment variable: `GEMINI_API_KEY`
- Model setting: `EGID_GEMINI_MODEL=gemini/gemini-3.8-flash`

## Create the key in Google Cloud Console

1. Confirm the project selector shows **EGID0** (`egid0-516706`).
2. Open **APIs & Services → Credentials** and choose **Create credentials → API key**.
3. Give the key a descriptive display name, for example `EGID0-Gemini-Backend`. This is a label, not a pre-existing option.
4. Under API restrictions, restrict the key to **Gemini API** (the service name is `generativelanguage.googleapis.com`). Do not leave the key unrestricted.
5. If the console offers **Authenticate API calls through a service account**, select it and bind the key to a dedicated EGID0 service account. This creates an authorization key. Do not select Vertex AI / Agent Platform unless the project is intentionally switching to that separate service.
6. Create the key and copy its secret value once. Do not paste it into chat, source files, screenshots, GitHub, or client-side variables.

Google's Cloud Console documentation describes authorization keys as API keys bound to a service account. For key creation, the documented project roles are:
- API Keys Admin: `roles/serviceusage.apiKeysAdmin`
- Service Usage Viewer: `roles/serviceusage.serviceUsageViewer`
- For authorization-key binding, also Service Account User: `roles/iam.serviceAccountUser`
- For authorization-key binding, also Service Account API Key Binding Admin: `roles/iam.serviceAccountApiKeyBindingAdmin`

If Google returns `permission denied`, do not keep retrying or grant broad Owner access. Ask the project administrator to verify these roles on EGID0 and whether the selected service account is available. Gemini-only authorization-key restrictions are allowed by default; do not change organization policy as a first response.

## Store the credential

Add the key only to the private server-side secret manager for the EGID0 agent runtime:

```dotenv
GEMINI_API_KEY=<secret value>
EGID_GEMINI_MODEL=gemini/gemini-3.8-flash
```

Never use a `VITE_*` variable or place the key in browser JavaScript. Do not commit a real `.env` file.

## Verify

From the private runtime environment, run:

```bash
cd agent-runtime
python scripts/check_live_connections.py
```

The checker prints pass/fail and HTTP status only; it must not print the key or provider response body. A Gemini PASS confirms that the configured credential can reach the selected Gemini endpoint. It does not certify privacy, billing, model quality, or production readiness.

The runtime's mocked acceptance tests do not require live provider keys and must remain runnable without spending API credits.

## References

- [Google Cloud: Manage API keys](https://docs.cloud.google.com/docs/authentication/api-keys)
- [Gemini API: Get started](https://ai.google.dev/gemini-api/docs/get-started)
- [Gemini API: API keys](https://ai.google.dev/gemini-api/docs/api-key)

# EGID frontend runtime assets

The published standalone entry point at the repository root loads these first-party runtime assets:

- `egid-frappe-client.js` — same-origin Frappe session/CSRF API adapter.
- `egid-frappe-workflows.js` — controlled workflow helpers.
- `egid-gpt-assistant.js` — legacy assistant compatibility layer.
- `egid-assistant-hub.js` — unified Local/GPT/Gemini assistant interface.
- `egid-mobile-polish.css` — iOS safe-area, viewport, rotation and assistant layout corrections.

The root preview can use the offline Local knowledge pack. GPT and Gemini require a deployed same-origin Frappe server, authenticated session, and server-side provider secrets. A configured secret is not proof of upstream connectivity.

The service worker caches all first-party runtime assets as part of its app shell. Remote services and live account data are not represented as available offline.

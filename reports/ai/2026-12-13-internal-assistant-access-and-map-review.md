# EGID review report — 13 December 2026

## Scope and baseline

- Repository: `ktg2f7f8f5-boop/EGID0`
- Base: `EGID-UNIFIED-FRAPPE-CORE`
- Work branch: `fix/internal-ai-access-and-lifecycle-validation-2026-12-13`
- Current reviewed branch head: `77a9e47acc8bfb7fd5b39ec26c8cfa57b3af1e9f`
- Pull request: #74 — https://github.com/ktg2f7f8f5-boop/EGID0/pull/74
- Protected boundaries: EGID1, production hosting/data/secrets, frozen v29 reference and deferred GIS/PostGIS were not changed.

## Findings

### High — internal AI access boundary

The approved EGID AI Constitution defines the AI layer as internal operational support and states that any client-facing assistant requires a separate approved policy. The GPT and Gemini endpoints previously checked only whether a user was authenticated. This allowed customer/external-expert accounts to reach the internal assistant APIs.

**Fix prepared:** server-side role authorization now protects status, GPT and Gemini endpoints. Allowlisted roles are System Manager, EGID Verification Officer, EGID Brokerage Officer, EGID Finance Officer, EGID Project Manager, EGID Read Only Auditor, EGID AI Operations Manager and EGID AI Agent Supervisor. EGID Client and EGID Expert are excluded. The live UI checks the verified Frappe role context; server-side checks remain authoritative.

### Medium — project responsibility validation coverage

Existing controller validation already requires EGID assignees, client internal contacts, verified/contracted external providers, completion dates and valid deferred states. Added regression tests for missing EGID ownership, missing client contact and deferred work incorrectly marked In Progress.

### Low — map and local-link review

- Map presentation uses an Egypt regional overview only; this is not a property coordinate.
- Static/demo pins are suppressed. Live pins are sourced only from published Frappe assets with verified coordinates.
- Popups use text nodes; the map explains that pins are reference points, not cadastral boundaries or legal surveys.
- Literal local href/src assets in the preview were checked against the repository tree; no missing literal local asset was found. Dynamic template-generated URLs were excluded from that static check and still need browser runtime validation.
- Industrial-zone official overlays, plot polygons, CAD imports and PostGIS remain intentionally deferred.

## Files changed in this work

- `frappe_app/egid_core/api/v1/assistant.py`
- `frontend/egid-assistant-hub.js`
- `tests/test_assistant_endpoint.py`
- `tests/egid-gpt-assistant.test.mjs`
- `tests/egid-assistant-governance.test.mjs`
- `tests/egid-preview-link-integrity.test.mjs`
- `frappe_app/egid_core/tests/test_egid_project.py`
- `docs/EGID_AI_ASSISTANT_SETUP_AND_SECURITY_2026-12-12.md`

## Validation

- Python compile step passed on an earlier PR run before the final role-gate correction.
- First assistant endpoint test run exposed that the Gemini endpoint still lacked the new role gate. That defect was fixed on this branch; the earlier failing run is not treated as a pass.
- Latest static CI run: `49091310741` — in progress at report creation.
- Latest Frappe v16 + MariaDB CI run: `49091310911` — in progress at report creation.
- Do not merge or deploy until both latest checks pass and the final PR head is confirmed.

## Remaining risks and release gates

1. Complete the latest static tests/build and Frappe v16 migrations/app tests.
2. Perform a browser-level iPhone/tablet/desktop smoke test of all navigation, map tile loading, base-layer toggles, map empty/unavailable states and dynamic links.
3. Deploy an approved Frappe v16 site separately, configure provider secrets only in server-side secret storage, then verify authenticated staff GPT/Gemini responses.
4. Confirm the customer-facing service model separately before exposing any assistant to client or external-expert accounts.
5. Do not claim the GitHub Pages preview is connected to live Frappe records.

## Browser smoke test — deployed static preview

A live browser inspection of the current deployed GitHub Pages preview completed successfully (read-only; no forms submitted):

- Home and Opportunities navigation loaded; the Projects tab loaded placeholder content. No broken navigation or visible JavaScript runtime errors were observed.
- The preview explicitly displayed that Frappe is not connected, all displayed data are preliminary/demo data, and the current session is a guest with no real permissions.
- The Opportunities page displayed seven static sample records and a map-entry card labelled satellite by default / verified locations only. These sample records are not live Frappe listings and must remain visibly identified as demo/unverified.
- The browser run did not open the dedicated map route or verify the map tiles/base-layer switching. Therefore map tile rendering and live map behavior remain unverified in browser; the source-level checks confirm the Leaflet loader, Esri satellite/street layers, resize handling and explicit preview-only status.


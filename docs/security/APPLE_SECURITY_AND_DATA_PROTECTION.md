# EGID0 — Apple Platform Security & Data Protection Specification

**Status:** implementation specification; not a claim that Apple Keychain or native Secure Enclave integration is already active.
**Scope:** EGID0 only. Do not inspect, modify, or connect EGID1.
**Target branch:** architecture/autonomous-agent-orchestrator
**Current client architecture:** React 19 + TypeScript + Vite web application with Supabase Auth/Postgres/Storage. A native iOS wrapper is not currently established.

## 1. Security objectives
1. Let iOS/iPadOS/macOS use the operating system's native password manager and AutoFill without EGID ever reading or storing saved passwords.
2. Prefer passkeys (WebAuthn/FIDO2) where the deployed origin and authentication provider support them.
3. Protect application data in transit, at rest, and in backups; apply stronger application-layer encryption to designated sensitive fields.
4. Keep provider API keys, GitHub credentials, signing secrets, encryption keys, and admin credentials out of browser bundles, source control, prompts, logs, and ordinary database rows.
5. Preserve owner-controlled access, auditability, recovery, and data minimization.

## 2. Apple integration — correct platform boundary

### Web application (current architecture)
- Use semantic HTML forms and correct autocomplete tokens: username, current-password, new-password, one-time-code, name, email, tel, and address tokens where appropriate.
- Use HTTPS on every deployed origin. Do not disable password managers, paste, or AutoFill.
- Do not build a custom password vault or attempt to read iCloud Keychain. Safari/iOS Password AutoFill is controlled by the operating system and browser.
- Configure a stable authentication domain and test AutoFill on physical iPhone/iPad devices and Safari.
- Passkeys use WebAuthn in the browser; the OS mediates Face ID/Touch ID/device passcode and private-key use. EGID receives public-key credentials and assertion results, never the private key or biometric template.
- Do not claim that a website can directly invoke arbitrary Keychain items or export saved passwords.

### Optional native iOS/iPadOS application (future phase)
- If a native app is commissioned, use Apple's AuthenticationServices APIs for passkeys and supported credential-provider experiences.
- Use Associated Domains and the webcredentials entitlement only after the production domain and Apple app identifiers are established and verified.
- Use Keychain Services for app-owned refresh tokens and small secrets. Use Secure Enclave-backed keys where supported for key protection/signing; do not store bulk records in Keychain.
- Use LocalAuthentication for user-presence/biometric gating. Biometric templates remain under Apple's OS control and must never be collected by EGID.
- A native wrapper and Apple Developer account/capabilities are prerequisites. Do not add speculative entitlements or claim native integration before a signed-device test.

## 3. Authentication and credential policy
- Supabase Auth remains the identity provider unless a separately reviewed migration is approved.
- Never store raw passwords, password hints, recovery codes, OTP values, or passkey private keys in EGID tables, Storage, analytics, logs, or agent context.
- Use the provider's supported password hashing and session lifecycle; do not implement password hashing or credential verification in frontend code.
- Enable MFA for owner/admin accounts; prefer passkeys or authenticator-based MFA. Recovery must be documented and audited.
- Short-lived access tokens; rotate/revoke refresh sessions on credential reset, suspected compromise, and role removal.
- Re-authenticate for sensitive actions (role changes, exports, payment/bank details, credential changes, bulk access, and security settings).
- Rate-limit login, OTP, recovery, and passkey challenge endpoints; use generic authentication errors to reduce account enumeration.

## 4. Encryption and key management
- Enforce TLS 1.2+ (prefer TLS 1.3) for all network paths; reject mixed content and insecure callback URLs.
- Use Supabase/provider-managed encryption at rest for database, object storage, and backups, and verify actual project/region configuration before release.
- For highly sensitive fields selected by a data classification review, add application-layer envelope encryption using a managed KMS/HSM. Generate a data-encryption key per record or bounded data set; wrap it with a KMS-managed key. Store ciphertext, nonce, algorithm/version, and key version only.
- Do not invent cryptography, hard-code keys, or keep a master encryption key in Vite variables, GitHub, Supabase SQL, or the same database as ciphertext.
- Keep KMS access in a server-side worker/API identity with least privilege. Browser clients must never receive the wrapping key.
- Define key rotation, re-encryption, backup/restore, revocation, and incident procedures before enabling field-level encryption.
- Voice evidence and documents remain private objects with owner-scoped policies and short-lived signed URLs; avoid public buckets.

## 5. Secrets and agent isolation
- Store model API keys, GitHub App private keys, webhook secrets, Supabase service-role credentials, and KMS credentials only in a dedicated server-side secret manager.
- The browser may receive only public/publishable configuration. Never expose service-role or provider keys through VITE_ variables, source maps, client logs, or API responses.
- Inject secrets at runtime into the specific worker that needs them. Do not place secrets in Temporal workflow payloads, LangGraph state, GitHub issues/PRs, model prompts, or audit event bodies.
- Use a separate runtime identity and environment for orchestration workers; no production DB credentials in model-review sandboxes.
- Redact before persistence and before any cross-provider handoff. Keep a tested allowlist for outbound context.
- GitHub App permissions: minimum repository scope; read-only initially. Draft-PR write access is a separate explicit capability. Never grant merge or deployment permission to agents.

## 6. Data classification and access
Classify data before implementation:
- Public: published industrial listings and public company information.
- Internal: workflow metadata, task status, non-sensitive project operations.
- Confidential: client identity/contact data, negotiations, contracts, financial and legal records.
- Restricted: authentication secrets, government identity documents, bank credentials, encryption keys, security incident evidence.

Controls:
- RLS on every user-owned table and private Storage bucket; server-side authorization for admin operations.
- Separate owner/admin, staff, expert, broker, and client roles; deny by default.
- Agents receive only minimum task-specific data. Default agent context excludes client contact details, private documents, voice recordings, and financial identifiers.
- Mask or tokenize identifiers in reports and test fixtures. Use synthetic data for offline tests.
- Define retention/deletion schedules, export controls, audit access, and legal holds per data class.
- Log access metadata and security decisions, not raw sensitive values.

## 7. Required security tests
- iOS Safari AutoFill: sign-in, sign-up, password change, password reset, OTP and one-time-code suggestion.
- Passkey registration/authentication, challenge expiry, replay rejection, origin/RP-ID validation, and account recovery.
- No credential/private-key/OTP leakage in browser bundles, source maps, logs, analytics, Git history, model prompts, workflow payloads, or audit events.
- RLS cross-user denial tests for every private table and Storage object; admin authorization tests on server-side paths.
- TLS/mixed-content and callback-origin checks.
- Encryption round-trip, tamper detection, key-version compatibility, rotation, backup restore, and revoked-key behavior.
- Secret scanning and dependency/security scanning in CI.
- Verify no route or credential can access EGID1.

## 8. Phased implementation
**S0 — inventory and threat model:** inspect current Supabase Auth settings, schema/RLS/storage policies, domains, CI, secrets, and deployment. Do not expose decrypted secrets in reports.
**S1 — web AutoFill baseline:** add correct autocomplete semantics to existing auth forms; validate password manager behavior on iOS Safari. No Keychain-reading code.
**S2 — passkeys/MFA:** verify current Supabase Auth support and supported configuration against official docs; implement only after a test environment and recovery plan exist.
**S3 — server-side secrets:** select and configure a secret manager for the actual hosting environment; move provider/GitHub/KMS secrets out of ordinary env files where supported.
**S4 — data protection:** classify fields, verify managed encryption at rest, design KMS envelope encryption only for justified restricted fields, and test rotation/recovery.
**S5 — native Apple capability (optional):** only if EGID approves a native iOS app; implement AuthenticationServices, Associated Domains, Keychain Services, and Secure Enclave-backed key operations with signed-device acceptance tests.

## 9. Acceptance gates
- No raw password, OTP, passkey private key, biometric template, provider API key, or KMS master key is stored by EGID.
- iOS AutoFill works through native OS/browser behavior; no attempt is made to read iCloud Keychain.
- Passkey private keys and biometrics remain device/OS controlled.
- Restricted data is inaccessible to unauthorized users and all AI agents by default.
- Encryption keys are separated from ciphertext and managed outside the application database.
- All security tests are reproducible in CI or a documented isolated test environment.
- No production changes, paid infrastructure, account creation, secret rotation, or live migration without explicit owner approval.

## 10. Immediate Codex assignment
1. Inspect existing authentication forms, Supabase Auth configuration (metadata only), RLS policies, Storage policies, environment-variable references, and CI.
2. Produce a verified gap report with file paths and evidence. Do not print secret values.
3. Implement only S1 where existing forms can be safely updated, plus offline/unit tests for autocomplete semantics where practical.
4. Do not invent a native iOS target, add Apple entitlements, change live Supabase settings, create KMS resources, or migrate authentication without approval.
5. Report what was inspected, exact files changed, tests run, tests not run, and any dashboard/device actions still required from the owner.

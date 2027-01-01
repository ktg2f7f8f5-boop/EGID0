# What needs somebody or something outside

**Date:** 27 December 2026. **State of every line:** `DEFERRED / EXTERNAL_DEPENDENCY`. None of them holds up the local work, and none counts as passed.

| Item | Why it cannot be done here | What is needed | Ready here already | Next step, and whose |
|---|---|---|---|---|
| Restore on an independent server (REQ-048) | everything here runs on one machine that is thrown away | a second server, a storage place with another provider, a place for the key | the runbook, a backup with checksums, and a [restore between two separate environments](stages/STAGE-05.md) on this machine: 66 seconds | the owner names the server and the storage |
| R5: only the Node live-updates server runs (REQ-026) | the process list of the real server decides | the real server and its supervisor | the Node server is tested, also with the web server stopped and Redis frozen. The optional Python server has no EGID check and stays off | the owner chooses the host, then we check the list |
| R6: the visitor's address behind real proxies (REQ-027) | the number of proxies belongs to the real network | the real server, its proxy, two networks to sign in from | the setting `egid_proxy_hops` and its tests with false addresses | the same |
| R7: outside penetration test (REQ-034) | our own tests are not independent | a specialist, and a running test site with synthetic data | the risk files in `docs/security/`, the acceptance register, the checks that anybody can run | the owner hires the specialist |
| WhatsApp with a real account (REQ-049) | it needs a business account and a public address for messages | an account with Meta, an approved number and texts, the real server | nothing is installed. 10 tests of the CRM's own suite count as **not run** | the owner opens the account |

To start any of the first four: REQ-033, hosting and domain.

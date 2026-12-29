# Stage 23: two people complete a deal

**Date:** 29 December 2026 (UTC). **State:** IMPLEMENTED, tested by ourselves. An earlier form was read by a second model, the final one was not. That is no independent check. Not ready for production.

The broker sends a deal with its signed contract, and somebody who did not touch it compares and confirms. The rule: [two people complete a deal](../security/DEAL_CHECK.md).

| What is asked | Where it is tested |
|---|---|
| Whoever wrote or sent the deal confirms it, alone or with a second role | `test_deal_check`, `deal_attack_acceptance` |
| Another number, amount, currency or file than the contract shows, also when the file is replaced on the disk | `deal_attack_acceptance`, `contracts` |
| Who may confirm: no limit, below it, the limit itself, above it, another currency, a limit that starts tomorrow | `deal_attack_acceptance`, `limits` |
| The substitute: named before the deal was made, still named, and never somebody who touched it | the same |
| The status written in the form or for many at once | `deal_attack_acceptance` |
| The status written by an import or by a job | `test_egid_full_project_lifecycle` |
| Two decisions in the same moment | `races` |
| The lawful way, up to one commission | `lawful`, D01 in `tenant_acceptance` |

**Tests that changed, because the rule is stricter now.** A broker no longer completes a deal alone. So the steps of a sale in `tenant_acceptance`, `test_egid_full_project_lifecycle`, `test_egid_brokerage_workflow` and `test_egid_foundation` have one more person. In `test_egid_foundation` a receipt with made-up answers does not ask about its deal, since there is none; `deal_attack_acceptance` asks.

**Update:** `bench migrate` marks deals that were completed before. Nothing else in them changes. The owner sets the limit when it is decided. Until then the owner confirms every deal.

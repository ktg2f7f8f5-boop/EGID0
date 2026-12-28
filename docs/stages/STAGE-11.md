# Stage 11: code and settings that act through somebody else

**Goal:** one administrator of accounts does not approve a payment by writing a script or a setting that works in the owner's name. Found in the reverse review of stages 01 to 07.
**Date:** 28 December 2026 (UTC). **State:** TESTED by its own authors. Not VERIFIED by anyone independent, not ACCEPTED_BY_OWNER. Synthetic data only.
**Base:** stage 10, `a769dba646a82d7f7f5e3cb47a311e9e8cd21637`.

## What was open

**This contradicts what stages 03, 06 and 07 say about three people for a payment.** Those checks attacked the steps and the accounts. They did not try code that runs in the approver's own browser.

- **An administrator stored a script on the form of a payment. The owner only opened the page, and the payment was approved in the owner's name.** Shown in a real browser: `before-repair-browser.txt`, SHA-256 `92023ff59b2245ab1633da3486aa6a7afae835bb2012ae2f815a41ad663ba0cc`.
- **A notification of Frappe wrote "Approved" and the owner's name into a payment while the second accountant did an own step.** The owner did nothing at all.
- A setting could hide or rename the receiver's account on the page that the owner reads, or fill it from another record.
- Every member of staff could write a block with a script. No administrator was needed for that.
- Two-step sign-in could be switched off without a lasting record.

| Raw output before the repair | SHA-256 |
|---|---|
| `before-repair-code.txt` | `17fe0dc52a3ff9f9c0caa5e3a0f9db485b92cd4e7ac4ac9ca27816c96b1c8b88` |
| `before-repair-forms.txt` | `b5ea11b6bc6fd16888be060aaf77aff0d6f45bfb5473405d25fa223a7256321d` |
| `before-repair-steps.txt` | `d7617625310ec9c9362aeb801cd70a26fab09e43f71e83705ae962148025e087` |
| `before-repair-protections.txt` | `9dee06aa33a307c41a8025c5a3fa069c0302f29ce36fe34ec3dfa9c6f09c391b` |

## The repair

One guard on every record, in [SITE_CODE.md](../security/SITE_CODE.md). After it, the same proof in the browser: the script is refused with 403, the owner opens the page, and the payment still waits.

## Faults of the check itself

- Some first attempts were refused because a required field was missing. They did not count as refused by the rule, and were completed.
- The first version of the guard also stopped ERPNext's own switch for amounts in words. The lawful part found it.
- **The clean run on `2b94fe66` failed in the browser test, and so may GitHub's on the same commit.** The lawful part of this check had saved the settings of the site in Arabic, so the sign-in page of the next check had no button "Continue". The clean site showed it: language `ar`, saved by an account of this check, and the page in Arabic. The first correction, `bf952d29`, changed one of two places, and the clean run failed again. The check now saves the settings as it finds them in both, and tests that itself. The product was not changed for this.
- Frappe itself cleans workspaces and translations. These are named so, and not counted as our rule.

## What stays open

- File imports go through the same guard, but were not tried here: **NOT RUN**.
- No outside penetration test. That such a way was open after three stages on payments is a reason for one.

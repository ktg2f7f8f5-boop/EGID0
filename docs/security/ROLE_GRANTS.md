# Sensitive roles work after the owner approved them

> An administrator of accounts can write a role into an account. That is a request. The role works when the owner approved it for this account, and not before.

**State:** TESTED by its own authors, on synthetic data. Not VERIFIED by anyone independent, not ACCEPTED_BY_OWNER.

## Which roles

| Kind | Roles | What they need |
|---|---|---|
| The owner | `EGID Owner` | named on the server, see [the one owner](OWNER_RECOVERY.md) |
| About money | `EGID Finance Officer`, `EGID Read Only Auditor`, `Accounts Manager`, `Accounts User`, `Auditor` | a [money seat](MONEY_SEATS.md) |
| **Sensitive** | every other role that is not in the next line: `System Manager`, the other roles of EGID's staff, and those of sales, purchase, stock, staff, production and projects in ERPNext and the CRM, and `Newsletter Manager`, `Support Team`, `Inbox User`, `Prepared Report User`, `Fleet Manager`, `Marketing Manager` | an approval on this page |
| Ordinary | `Employee`, `Desk User`, `Academics User`, `Analytics`, `Knowledge Base Contributor`, `Knowledge Base Editor`, `Fulfillment User` | nothing |
| From outside | `EGID Client`, `EGID Company`, `EGID Expert`, `EGID Consultant`, `Customer`, `Supplier` | their own way in |

A role that is on no list is sensitive, also one that somebody makes tomorrow. The list is `ORDINARY` in `egid_core/role_grants.py`. A verification officer and a broker need both: this approval for the role, and the seat for a step of money.

## How a role is given

1. An administrator of accounts adds the role to the account, in any way that Frappe has. The role stands there, does nothing, and the owner finds an `EGID Role Grant` that waits.
2. The owner opens it and decides, with a reason. This needs a session with the password, as each decision of the owner does.
3. From the next request on the role works, also in a session that is open.

- Nobody gives a role to the own account, and nobody decides about the own account or about an own request.
- A role that excludes another role of the account is not approved.
- The person chooses a password first. An approval that is given before would end with that password.
- Every request, approval, refusal and withdrawal is in the governance log.

## What ends an approval

At once, and the open sessions end with it:

- the role is taken from the account, or the owner takes the approval back
- somebody else than the holder changes the password, the address, the name to sign in with, the telephone, the hours or the places a sign-in is allowed from, the second sign-in step, a key or a door of another sign-in service
- the holder sets a new password by the link from an e-mail, because somebody else may have read that e-mail

The owner is then asked again. The holder keeps the approval when the own password is changed with the old one, or an own key or telephone is changed, in a session with the password.

A change that was written past every page ends the approval as well: a few seconds later the role does nothing, also in a session that is open. On a site that has an owner, the daily look then ends the sessions and asks the owner. When somebody takes back exactly what was changed before that look, the approval counts again.

There are three states, and each step asks for them by name (`standing()` in `role_grants.py`):

| State | The role | The approval and the sessions |
|---|---|---|
| Sound | works | stay |
| Ended | does nothing | the daily look ends the sessions and asks the owner |
| Could not be read, for now | does nothing for as long as that lasts | stay. The error log says so, and the holder cannot change the own sign-in until it can be read again |

**The key of a link for a forgotten password is not part of the seal.** Any visitor can ask for such a link with an address, and would end the approvals of somebody else. The link alone opens nothing that counts here: whoever uses it sets a new password, and that ends the approval.

## What makes it hold

An approval is signed with the key of the site over the account, the role, the state of its sign-in, who decided and when, and a number that stands in the owner's file on the server. A row that is written, copied or put back in the database gives nothing. Without that file nobody has an approval.

Two places ask, and neither relies on the other:

1. `frappe.get_roles`, where Frappe, ERPNext and the CRM ask what somebody is, gives such a role the name "… Unconfirmed". It grants nothing. It still excludes other roles.
2. Each request, each job and each question about a right looks once more whether a sensitive role came through without an approval. Then it ends there.

## The update, and a new site

- **The update to this version:** the administrators of accounts who are there go on until the owner decides. `bench migrate` prints their names, once, and the list is closed for good. This holds as well for a site whose setup page was never finished. All other sensitive roles stop until the owner approves them. Each later `bench migrate` prints whose roles do nothing. Nothing is approved by itself, and no role is deleted.
- **The update to stage 26:** the seal reads more of an account than before. An approval whose older seal and signature still hold is sealed anew, once, and goes on. Any other one waits for the owner. The owner's file keeps when this was done, and it is never done again. `bench migrate` prints how many.
- **Before the update:** the owner needs an account that works, because the owner approves the staff afterwards.
- **A new site:** the first person of the setup administers it and has no other sensitive role. That person cannot name an owner. Whoever holds the server does, see [the one owner](OWNER_RECOVERY.md).
- **Back:** through a pull request that takes this change out. No role was deleted, so the roles work again as they stand.

## What this does not do

- Whoever holds the server or the database key of the site is outside of this.
- It does not know who sits behind an account. That is what the code of the [money seat](MONEY_SEATS.md) is for.
- One owner means that the owner's own account gets no further sensitive role, because nobody decides about the own account.

Tests: `test_role_grants.py`, `role_grant_acceptance.py`.

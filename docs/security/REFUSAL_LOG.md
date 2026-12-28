# The record of refused attempts

> A refusal is a success of the guard only when the right rule refused and the attempt can be found afterwards.

**State:** TESTED by its own authors, on synthetic data. Not VERIFIED by anyone independent.
**Where:** `EGID Governance Log`, action **Refused**. The same log holds the steps that succeeded, nobody edits it, and it is sealed every day.

## What one record says

| Field | Contents |
|---|---|
| User, Roles | who, with the roles of that moment |
| Operation, Channel | the address or job, and whether by session, key, job or not signed in |
| Record Type, Record | the document. `(not stored)` before a name means that the document never came to exist and its number was given back |
| Target Account | the ledgers, bank accounts and receivers in the document. Account numbers show their last four characters |
| Rule That Refused, Reason | our guard by name, or `HTTP 403` and the like when Frappe or ERPNext refused by itself |
| Time, Request ID | the number that the refused request got back in `X-Frappe-Request-Id` |

Amounts are not in it.

## How it is written

| Case | What happens |
|---|---|
| One of our guards refuses, in a form, an API call, an import or a job | stored at that moment by a connection of its own. Undoing the request does not undo it, and neither does killing the process |
| Frappe or ERPNext refuses a write on money by itself | stored when the request ends |
| A bulk action answers "done" and hides what failed, also `frappe.client.bulk_update` | each failed document is stored |
| A step or a record of a [sale](DEAL_CHAIN.md): asset, case, mandate, offer, deal, commission, receipt. Also a consultation's costs and payments, and a finance policy | the same as for payments |
| A file import | each failed row is stored. The import's own log can be deleted by whoever imports |

## When the recording fails

| What fails | The attempt | Its trace |
|---|---|---|
| The table is held, or no connection | refused all the same, after 3 seconds at most | waits in a file on the server and is stored within the hour, once, with its own time |
| Database and disk | refused all the same | the error output of the server process only |
| The record of a payment that **succeeds** | the payment does not happen | |

So a payment never succeeds without a trace. A refusal can end without a stored record only when database and disk fail in the same moment. Whoever runs the server has to keep its error output.

## Who can change it

Nobody inside the application: not by form, list, API, bulk action, rename, import or rights given to oneself, and not as Administrator. No one can add a false record either.
Whoever has the database password can, and the daily seal shows it afterwards. **Two limits:** records of the last hour are not sealed yet, and whoever has the database password **and** the key in the
site configuration can write a new seal. A copy outside the server closes both, and it depends on the storage that the owner chooses (DEFERRED).

## What is not recorded

- Reading. A refused read of financial data goes to the file `egid_security.log` as before.
- Requests turned away by the request limit (429). They are counted in `egid_shield.log`, so that a flood cannot fill the log.
- What somebody does in the database without the application.

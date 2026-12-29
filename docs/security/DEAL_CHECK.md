# Two people complete a deal

The broker sends a deal with its signed contract. It then waits, and the mandate, the case and the asset stay as they are. Somebody who did not touch the deal opens the contract, writes down its number, amount and currency, and confirms. Only then is the deal completed, and only then can finance record the commission.

| Deal | Who confirms |
|---|---|
| no limit is set | the owner |
| below the limit, in its currency | the verification officer, or the owner |
| the limit itself or more | the owner |
| another currency than that of the limit | the owner |
| the owner wrote the deal or its offer, or sent it, whatever the amount | a substitute whom the owner named before the deal was made. Without one it waits |

- Whoever wrote the deal or its offer, or sent it, never confirms it. Whoever confirms needs a [seat](MONEY_SEATS.md).
- The digest of the contract file is stored with the request. Another file, or another content of the same file, is refused at the confirmation, and later when a project, the commission or a receipt is written down or a receipt is approved.
- The broker takes a waiting deal back, or whoever checks returns it with a reason. Otherwise only its note changes.
- The number, the amount, the currency and the start of the limit that counted stand in the deal.
- Two decisions at the same moment: one counts. The limit, the substitute and the seat are read as they stand when the step is stored.
- What a former owner decided about the limit and the substitute does not count for the next one.

## What the owner decides

**EGID Deal Rule** in the Desk has three buttons, for the owner only: set the limit, name a substitute, end a substitute. Each decision is a new record with its reason. None counts for the past, none is deleted. Only the end of a substitute is added to a record, with its own reason. A substitute is a verification officer whom the owner confirmed for money.

## Deals from before

Deals that were completed before this version are marked once, at the migration, and are not changed otherwise. Their commissions go on as before. Deals that were still pending go the new way.

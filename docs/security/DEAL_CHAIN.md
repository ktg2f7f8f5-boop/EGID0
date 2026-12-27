# A sale, from the published asset to the commission

> What somebody approved stays as it was approved. Whoever wants something else asks again.

**State:** TESTED by its own authors, on synthetic data. Not VERIFIED by anyone independent.
**Check:** `egid_core.tests.deal_attack_acceptance`, over HTTP with a session for each role. An attack counts as refused only when the database is unchanged, the right rule is named, and the attempt is in the [record of refusals](REFUSAL_LOG.md).

## Who decides what

| Step | Writes | Decides | What is fixed from then on |
|---|---|---|---|
| Asset is published | verification officer | project manager, then the owner | everything the owner saw, with the place on the map |
| Mandate | brokerage officer | system manager ([open](#what-stays-open)) | all its terms, from the moment it is sent |
| Offer | brokerage officer | the same person ([open](#what-stays-open)) | price and terms, once accepted |
| Deal | brokerage officer | the same person ([open](#what-stays-open)) | the price is the accepted one |
| Commission | finance officer | calculated from the mandate and the deal | amount, rate, invoice and payment details |
| Receipt | finance officer | another finance officer, then the owner | everything |

## Rules

- **Mandate.** After it is sent, only a note may change. Its broker takes it back, or the approver returns it, with a reason: then it is a draft again. The approval button sends which version was on the screen, and a newer version is refused.
- **Offer.** None under a mandate that has ended. An offer that was accepted in time can still become a deal.
- **Case.** Only a completed deal makes it "Won".
- **Asset sold twice.** After a completed sale, the next one needs a new publication. Leases are not limited, because parts of a building can be let to several tenants.
- **Commission.** Finance changes the due date and the note. The rest belongs to the approved steps.
- **Receipt.** Whoever wrote it does not confirm it. A payment that is already recorded for another commission needs that commission's number in the note.
- **Published asset.** Price, area, texts and place change only after a pause. The owner approves again. Licence state, sources and the internal note can change at any time.
- **The owner.** Every decision needs a [confirmed account](MONEY_SEATS.md), also on contract texts, awards and publications. So does every step of finance on commissions and consultations.

The management page counts completed deals without a commission record, and published assets that are already sold.

## What stays open

| Way | Why it is open | Who decides |
|---|---|---|
| Somebody who administers accounts makes a broker account, writes a mandate with a low commission, and approves it alone | [EGID-SECURITY-SOD.md](../EGID-SECURITY-SOD.md) gives this approval to the system manager. The check shows this way on every run as STILL OPEN | the owner: should the owner approve mandates instead? |
| One broker writes the offer, accepts it and completes the deal. Nobody else confirms that the price is the real one | the only proof is the agreement's reference, typed by hand | the owner: should a second person compare the signed contract? |
| Broker and client agree outside EGID and close the case as lost | no software sees it | commission terms and protection period in the contract |

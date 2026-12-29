# Stage 21: the price of an award

**Date:** 28 December 2026 (UTC). **State:** IMPLEMENTED, and tested by ourselves. Separate readers, who did not write it, read it, and what they found is repaired. That is no independent check. Not ready for production.

The price that the owner approves is the price that stays on the bid.

| Rule | Where | Test in `test_award_price.py` |
|---|---|---|
| Whoever writes, changes or deletes a bid holds its bill of quantities until the step is stored, as the proposal and the award do. One comes after the other, and the later one reads what the earlier one stored | `egid_contractor_bid.py` | `test_a_change_that_began_before_the_award_…`, `test_the_awarded_bid_is_not_taken_away_…`, `test_a_change_that_is_being_stored_comes_first_…` |
| The proposal and the decision read the bids and the contractors of now, not of the moment in which the request began | `contracting.py`, `_ranked` | `test_a_proposal_names_the_price_of_now_…`, `test_the_owner_decides_on_the_bids_and_contractors_of_now` |
| The bill keeps the price that was proposed, visible to the owner. Another price on the bid stops the approval, on record | `contracting.py`, `decide_award` | `test_the_owner_approves_no_other_price_…` |
| One contractor has one bid on a bill, also when two people write it down at the same moment | `egid_contractor_bid.py` | `test_one_contractor_has_one_bid_…` |
| A line of a bid or a bill is written with its record, and never by itself. This counts for the lines of all our records | `controlled_record.py`, `line_alone` | `test_a_line_is_written_with_its_record_only` |
| A record is saved with its own lines and new ones, never with a line of another record. This counts for every record of the site, when it is saved, submitted, changed after that or cancelled | `controlled_record.py`, `lines_of_another` | `test_a_line_stays_in_its_record`, `test_the_role_of_a_person_stays_with_the_person`, `test_no_step_of_a_record_takes_the_line_of_another` |
| Work before the award goes on as it was | | `test_an_ordinary_change_before_the_award_still_works` |

The tests ran on the code before the repair. Two steps at the same moment can refuse one of them (409), and that one is asked again. No older test was changed.

**What changes in daily work:** in ERPNext, "Get Items From" with "merge taxes" into an invoice or receipt that is already saved carries the tax lines of the source along by their name, and the source would lose them. This is refused now. Fill in a new document, or write the taxes there by hand. Read in the source, not tested.

**Update:** `bench migrate` adds one field and one index. An award that already waited for the owner has no price recorded. The owner returns it, and it is proposed again. Awards that were decided earlier are not looked at again: compare their price with the contract by hand.

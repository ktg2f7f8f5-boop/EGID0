# Stage 21: the price of an award

**Date:** 28 December 2026 (UTC). **State:** IMPLEMENTED, and tested by ourselves. A commit of its own, not part of [the owner protection](STAGE-20.md). Not reviewed by anybody else, not merged. Not ready for production.

The price that the owner approves is the price that stays on the bid.

| Rule | Where | Test in `test_award_price.py` |
|---|---|---|
| Whoever writes, changes or deletes a bid holds its bill of quantities until the step is stored, as the proposal and the award do. One comes after the other, and the later one reads what the earlier one stored | `egid_contractor_bid.py` | `test_a_change_that_began_before_the_award_…`, `test_the_awarded_bid_is_not_taken_away_…`, `test_a_change_that_is_being_stored_comes_first_…` |
| The proposal and the decision read the bids and the contractors of now, not of the moment in which the request began | `contracting.py`, `_ranked` | `test_a_proposal_names_the_price_of_now_…` |
| The bill keeps the price that was proposed, visible to the owner. Another price on the bid stops the approval, on record | `contracting.py`, `decide_award` | `test_the_owner_approves_no_other_price_…` |
| One contractor has one bid on a bill, also when two people write it down at the same moment | `egid_contractor_bid.py` | `test_one_contractor_has_one_bid_…` |
| Work before the award goes on as it was | | `test_an_ordinary_change_before_the_award_still_works` |

The tests ran on the code before the repair, and each rule was taken out once afterwards. No older test was changed.

**Update:** `bench migrate` adds one field and one index. An award that already waited for the owner has no price recorded. The owner returns it, and it is proposed again. Awards that were decided earlier are not looked at again: compare their price with the contract by hand.

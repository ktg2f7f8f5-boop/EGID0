# EGID Services

Service catalogue, client requests, conversations, experts, sessions, the store and partner companies.

**Status:** implemented and tested on Frappe v16. Not approved for production; see `docs/CURRENT_READINESS_2026-12-12.md`.

## Records

- `EGID Service Request`, `EGID Client Requirement`: what the client asks for, with consent, assignment and status.
- `EGID Request Message`: the client's conversation. An official reply needs a writer, a reviewer and an approver who are different people.
- `EGID Partner Company`, `EGID Company Assignment`, `EGID Company Message`: the company's side (below).
- `EGID Service Catalog Item`, `EGID Store Product`: published after review. The supplier is not shown to the public.
- `EGID Expert Profile`, `EGID Expert Availability`, `EGID Expert Session`, `EGID Session Review`: experts and 60-minute sessions.

## The company and the client never meet

1. The project manager records the company. A verification officer reviews it, and only then does its account open, with the role `EGID Company` and nothing else.
2. The project manager writes an assignment: a title and a brief without the client's identity. The owner or a second project manager approves it.
3. A company's message goes to staff. Staff pass it on (with corrections if needed) or return it with a reason. The client sees it as a company reply through EGID, without the company's name.
4. A client's message reaches the company the same way: staff read it, then pass it on.
5. Suspending the company removes its role and ends its sessions. Closing the request or the assignment stops the conversation.

The same path serves every request: store quotations, supply, contract manufacturing and services. `assign_request` prepares the assignment
from the request itself; a store request goes to the active company that is linked to the product's ERPNext supplier.
"Follow the Conversation" on the request shows staff both sides in one window, with the buttons to pass a waiting message on.

A request says who it is for: an individual (B2C) or a company (B2B). A partner company can also ask for a product, supply, contract
manufacturing or a service for itself, always in its reviewed name, and it is never assigned its own request.

`contact_filter.py` stops phone numbers, email addresses, links and postal addresses in both directions, on the server. A blocked message is not
delivered; it is kept for staff, the sender is told why, and staff are alerted. From the third blocked message by one person in a day, the owner is alerted too.
Text that staff pass on is checked again, and it may not contain the name, phone or email of the other side.

**Limit:** no filter catches every trick, for example a number hidden in a riddle. The human review is the real barrier; the filter supports it.
Attachments are not accepted in the conversation.

## Tests

`test_partners.py`, `test_request_messages.py`, `test_company_store.py`, `test_experts.py`, and `tenant_acceptance.py` with real HTTP sessions.

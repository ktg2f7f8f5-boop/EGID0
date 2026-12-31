# Money and e-mail

A letter cannot be taken back, so the site sends no letter in which it finds an amount, a balance or an account number, and none with a paper or print of a record about money. `report_mail.py` holds the whole rule.

## Scheduled reports

Frappe's record "Auto Email Report" stays, and what it sends is a link. The letter does not name the report.

How much a report tells is read from its columns and rows, never from its name:

| Level | What stands in it | Who may receive it |
|---|---|---|
| High | balances, banks, payments, commissions, and whatever is not understood | the owner, and finance people whom the owner confirmed |
| Medium | amounts of deals and tenders, and any names | the owner, and confirmed people whose role reads these records |
| Ordinary | counts without amounts and names | whoever may read the report |

1. Whoever prepares the report writes the recipients into it, in the own name. For that a finance officer also needs Frappe's role Report Manager. Each is an open account of this site that may read the report itself.
2. For each recipient that person presses **Ask for a Recipient**, with a reason and a number of days. The owner approves or rejects.
3. An approval belongs to one person, one content and one time. When the report, its filters or its number of rows change, or when it tells more than before, the approval no longer counts, and a new one is needed.
4. A recipient without an approval gets nothing, and the owner is told who was left out.

The link lives seven days at most, never longer than the approval. It opens nothing by itself: the recipient signs in with the own password. The seat, the rights, the approval and the content are asked again at that moment. The maker or the owner can end the approval, and the owner or the recipient can cancel one link.
Only a digest of the key is stored, and each opening is counted.

## Every other letter

`guard_mail` stands before the queue through which each letter of Frappe, ERPNext and the CRM goes. A refused letter is an entry of the governance log. Messages inside the site keep working, and so do ordinary letters.

A person can still type words about money into a letter. The rule finds amounts with a currency, account numbers, and the amounts of the record to which the letter belongs. A measured total, such as "Total area 25000 m2", is no amount, unless another number stands beside it. A mobile number of Egypt, a date, a time and the number of a plot or of a request may stand there. **Known limit:** any other number beside a measure keeps the letter back, also when it is no price. It does not read pictures or files. So a file goes only when it was uploaded and belongs to no record about money. What a program made for the letter, such as the statement of a customer, does not go.

## Not tested

Letters over a real mail server: `NOT TESTED`. The tests stop at the queue.

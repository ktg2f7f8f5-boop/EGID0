# No code on the running site

> Whoever can put a script into a form acts with the session of everybody who opens it.

**State:** TESTED by its own authors, on synthetic data. Not VERIFIED by anyone independent.
**Check:** `egid_core.tests.site_code_acceptance`, over HTTP as one administrator of accounts who gave the own account every helping role. **Guard:** `egid_core/site_code.py`.

## The rule

The running site refuses these from everybody, `Administrator` included, and each attempt is in the [record of refusals](REFUSAL_LOG.md):

| Refused | Why |
|---|---|
| Scripts for the Desk, the CRM, the site, blocks, reports, web forms, menu entries | they run in the browser of whoever opens the page |
| Conditions that start with `eval:`, and filters of cards and shortcuts that are not plain values | they are scripts too |
| Hidden code in texts of pages, print formats, letter heads, fields, templates | also with entities, inside JSON, or put together by a template |
| Server scripts, and queries written as text | they run on the server |
| Webhooks | they send records to the outside by themselves |
| Packages, and every import that skips the checks of a record | they go past all guards at once |
| New scheduled jobs, and changes to those of this application | a job runs with every right |
| Assistants with an outside model ("Flow"): address, tools, triggers | they work with somebody's rights, and what they read leaves the site |
| Other labels, hidden fields, conditions or sources in the forms of EGID, payments, bank accounts and users | the approver would see something else than what is approved |
| A notification that writes into such a record, or a Frappe workflow on it | it acts in the middle of somebody else's step |
| An automation that works in another person's name. Without a name, Frappe takes `Administrator` | the person is part of every approval |

Code is found by the kind of its field, so a new kind of record in a later version of Frappe is covered when its field says that it is code.

**What stays possible on the site:** texts, translations, notices, letter heads, reports without code, print formats from the designer with simple placeholders, new fields in leads and in other records, settings of ERPNext.

**How code gets in:** with a reviewed version of the application. Whoever holds the server can also do it there, or set `egid_allow_site_code` in the server's own settings. That key has to stay off, like server scripts.

## Weaker sign-in, and other doors

Whoever switches off the scheduler or changes another protection leaves a line in the governance log, and the owner is told. A change that weakens how the owner signs in, or moves its codes and links elsewhere, is [refused](OWNER_RECOVERY.md) as soon as there is an owner.

## Before the update

The rule stops new code. What was written before still runs. The management page shows whether there is any, and `egid_core.site_code.written_on_the_site` lists it.

## What stays open

- An administrator can translate the label of a button wrongly. Each change of a translation is in the governance log, and nobody compares it with the original.
- The server's holder is above this rule, as above all others.

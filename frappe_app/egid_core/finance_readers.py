"""Who reads money: the owner, and whoever the owner confirmed for finance or as an auditor. A role is not enough.

An administrator of accounts can give any role to any account. So the roles below count only with an unbroken EGID Money Seat, which the owner confirms,
and only in a session that was opened with the password. That is answered in one place, `frappe.get_roles`, see owner_identity.install(). Every list, record, report,
export, print, file and function asks there, so a role without a seat opens none of them, and the moment a seat ends they all close, in sessions that are open too.

Three things do not ask for a role, and are looked after here:
  - what was made earlier and lies ready: a stored report, an exported file, a paper of a record. Its maker loses it with the seat;
  - functions of the accounting module that answer with amounts and look at no record;
  - records about banks that ERPNext shows to people of sales and purchasing.
"""
import posixpath
import re
import time
from urllib.parse import unquote, urlsplit

import frappe
from frappe import _

from egid_core.security import UNCONFIRMED_AUDITOR, UNCONFIRMED_FINANCE

FINANCE, AUDITOR = "EGID Finance Officer", "EGID Read Only Auditor"
# What a role turns into without a seat behind it. The names of EGID still exclude other roles. The ones of ERPNext vanish.
SEATED = {FINANCE: UNCONFIRMED_FINANCE, AUDITOR: UNCONFIRMED_AUDITOR, "Accounts User": None, "Accounts Manager": None, "Auditor": None}
READERS = {"EGID Owner", *SEATED}
MODULES = ("erpnext.accounts.",)
# Names, dates, tax and price rules that ordinary forms ask for. No balance is in them. With the module, because another one answers under the same name with a balance.
HARMLESS = {"erpnext.accounts." + name for name in (
    "doctype.accounting_dimension.accounting_dimension.get_dimensions", "doctype.accounting_dimension.accounting_dimension.get_dimensions_for_user",
    "doctype.accounting_dimension.accounting_dimension.get_checks_for_pl_and_bs_accounts", "doctype.accounts_settings.accounts_settings.get_posting_date_confirmation",
    "doctype.pricing_rule.pricing_rule.apply_pricing_rule", "doctype.pricing_rule.pricing_rule.remove_pricing_rule_for_item", "doctype.pricing_rule.pricing_rule.remove_pricing_rules",
    "party.get_party_details", "party.get_party_account", "party.get_due_date", "party.get_address_tax_category", "party.set_taxes", "utils.get_company_default", "utils.get_fiscal_year", "utils.get_party_types_from_account_type")}
# And these stand in another module.
ELSEWHERE = {"erpnext.selling.doctype.customer.customer.send_emails"}
FUNCTION = re.compile(r"^erpnext(\.\w+)+$")


def confirmed_reader(account):
    """An unbroken seat, and this is a session of that person which was opened with the password: a key, a link or another service opens nothing about money, and
    neither does somebody else who writes the name into a question. The scheduler, which has no person behind it, makes the reports of confirmed people.
    Whatever goes wrong here means no."""
    from egid_core.owner_identity import _scheduler, by_password

    if not seated(account):
        return False
    try:
        return by_password() if account == frappe.session.user else bool(getattr(frappe.local, "egid_task", None) or _scheduler())
    except Exception:
        frappe.logger("egid_security").exception("a reader of money could not be recognised")
        return False


def seated(account):
    """Whoever is signed in. Only to find whom to tell or to give a task. Kept for this request only, for a few seconds, so that a long job notices when it ends."""
    from egid_core.money_seats import confirmed
    from egid_core.owner_identity import forget

    try:
        known, until = getattr(frappe.local, "egid_readers", None) or ({}, 0)
        if until < time.monotonic():
            forget()  # the file on the server is read again too
            known, until = {}, time.monotonic() + 5
            frappe.local.egid_readers = known, until
        if account not in known:
            known[account] = bool(confirmed(account))
        return known[account]
    except Exception:
        frappe.logger("egid_security").exception("a reader of money could not be recognised")
        return False


def without_a_seat(roles, account):
    """The roles that count. Always a new list, because the one that comes in may be shared."""
    if not SEATED.keys() & set(roles) or confirmed_reader(account):
        return roles
    return [other for other in (SEATED.get(role, role) for role in roles) if other]


def reads_finance(user=None):
    """`Administrator` stands for the server here: jobs, updates and our own steps. Nobody comes in with it, see administrator_is_shut in owner_identity.py."""
    user = user or frappe.session.user
    return user == "Administrator" or bool(READERS & set(frappe.get_roles(user)))


# -- records about banks -------------------------------------------------------------------------------------------
def bank_query(user=None, doctype=None):
    return "" if reads_finance(user) else "1=0"


def bank_has_permission(doc, ptype="read", user=None, debug=False):
    return reads_finance(user)


CHANGES = ("EGID Company Bank Change", "EGID Supplier Change")  # new bank data that waits for a check


def _checks_changes(user):
    from egid_core.owner_identity import live

    return reads_finance(user) or not live() or confirmed_reader(user)


def change_query(user=None, doctype=None):
    """The check of new bank data belongs to confirmed people as well. A project manager sees what they asked for themselves."""
    user = user or frappe.session.user
    if _checks_changes(user):
        return ""
    return f"`tab{doctype}`.owner = {frappe.db.escape(user)}" if doctype else "1=0"


def change_has_permission(doc, ptype="read", user=None, debug=False):
    user = user or frappe.session.user
    return _checks_changes(user) or isinstance(doc, str) or doc.get("owner") in (None, user)


# -- what was made earlier and lies ready --------------------------------------------------------------------------
def report_opens(name, user):
    """The report itself, asked now and for this person: its roles, the kind of record under it, and our own rule for reports about money."""
    if not frappe.db.exists("Report", name):
        return False
    report = frappe.get_doc("Report", name)
    allowed = {row.role for row in report.roles} | set(frappe.get_all("Has Role", {"parenttype": "Custom Role", "parent": ["in", frappe.get_all("Custom Role", {"report": name}, pluck="name") or [""]]}, pluck="role"))
    return bool((not allowed or allowed & set(frappe.get_roles(user))) and frappe.has_permission(report.ref_doctype, "report", user=user) and report.has_permission("read", user=user))


def stored_report_query(user=None, doctype=None):
    user = user or frappe.session.user
    if user == "Administrator":
        return ""
    names = frappe.get_all("Prepared Report", {"owner": user}, pluck="report_name", distinct=True)
    open_ones = ", ".join(frappe.db.escape(name) for name in names if report_opens(name, user))
    return f"`tabPrepared Report`.owner = {frappe.db.escape(user)} and `tabPrepared Report`.report_name in ({open_ones})" if open_ones else "1=0"


def kind_has_permission(old):
    """A rule for one record is not asked when somebody only wants to know whether a kind of record may be read. ERPNext asks like that before it adds up all invoices of a customer."""
    def has_permission(doctype, *args, **kwargs):
        from egid_core.permissions import ERP_FINANCIAL_REPORT_DOCTYPES
        from egid_core.role_grants import came_through

        ptype, doc, user = [*args, *(None,) * 3][:3]
        ptype, doc, user = kwargs.get("ptype", ptype) or "read", kwargs.get("doc", doc), kwargs.get("user", user)
        if came_through(user or frappe.session.user):  # a role that nobody approved gives no right, whatever let it through
            return False
        # A list asks with its parent or for "select". It stays an empty list, each record has its own rule.
        if ptype in ("read", "report", "export", "print", "email") and not doc and not kwargs.get("parent_doctype") and (doctype in BANKS or doctype in ERP_FINANCIAL_REPORT_DOCTYPES):
            if not reads_finance(user):
                return False
        return old(doctype, *args, **kwargs)
    return has_permission


def none_is_no_error(old):
    """Frappe asks the database for `in ()` when no report opens for somebody, which is an error and no answer. Nobody loses or gains a row by this."""
    def get_permission_query_condition(user):
        return (old(user) or "").replace(" in ()", " in ('')") or None
    return get_permission_query_condition


def stored_report_has_permission(doc, ptype="read", user=None, debug=False):
    """Its maker, for as long as the report itself opens. Frappe shows the stored reports of everybody to every administrator."""
    user = user or frappe.session.user
    if user == "Administrator" or doc.get("report_name") is None:
        return True
    return doc.owner == user and report_opens(doc.report_name, user)


def own_paths(doc):
    """Where a file of this site lies, however its address is written. Without an address Frappe takes the name, as get_full_path does."""
    address = str(doc.file_url or doc.file_name or "").strip()
    if address and "/" not in address:
        address = ("/private/files/" if doc.is_private else "/files/") + address
    ways = {unquote(urlsplit(address).path), re.sub("^[a-zA-Z]+://[^/]*", "", address)}  # as an address, and letter by letter
    return {"/" + posixpath.normpath("/" + way).lstrip("/") for way in ways if way}


def file_has_permission(old):
    """Frappe gives a private file to whoever made it, for good. A file about money opens as long as what it belongs to opens."""
    def has_permission(doc, ptype=None, user=None, debug=False):
        user = user or frappe.session.user
        if not old(doc, ptype, user, debug):
            return False
        paths = own_paths(doc)
        if user == "Administrator" or not (doc.is_private or any(path.startswith("/private/") for path in paths)):
            return True
        # The same file can stand in several records, also in one that somebody made for it later. Each of them has to open.
        places = {(doc.attached_to_doctype, doc.attached_to_name)}
        for path in paths:
            places |= set(frappe.get_all("File", {"file_url": ["like", "%" + path.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")], "attached_to_doctype": ["is", "set"]}, ["attached_to_doctype", "attached_to_name"], as_list=True, limit=0))
        return all(_still_opens(kind, name, user) for kind, name in places if kind)
    return has_permission


def _still_opens(kind, name, user):
    from egid_core.export_rights import file_stays
    from egid_core.permissions import ERP_FINANCIAL_REPORT_DOCTYPES
    from egid_core.refusals import MONEY

    if file_stays(kind, name, user):
        return False
    if kind == "Report":  # an export that was made in the background. A list carries the name of its kind of record
        if frappe.db.exists("Report", name):
            return report_opens(name, user)
        return bool(frappe.db.exists("DocType", name)) and bool(frappe.has_permission(name, "read", user=user))
    if kind == "Prepared Report" or kind in MONEY or kind in BANKS or kind in ERP_FINANCIAL_REPORT_DOCTYPES:
        if not frappe.db.exists(kind, name):
            return kind != "Prepared Report" and reads_finance(user)
        return bool(frappe.has_permission(kind, "read", doc=frappe.get_doc(kind, name), user=user))
    return True


# Every kind of record of the accounting module that is not in OPEN and has no rule of its own in hooks.py. A test compares this with ERPNext itself.
BANKS = (
    "Bank", "Bank Account", "Bank Account Balance", "Bank Clearance", "Bank Guarantee", "Bank Reconciliation Tool", "Bank Statement Import", "Bank Statement Import Log", "Bank Transaction Rule",
    "Account Closing Balance", "Bisect Accounting Statements", "Bisect Nodes", "Budget", "Cashier Closing", "Dunning", "Exchange Rate Revaluation", "Invoice Discounting", "Journal Entry Template",
    "Ledger Health", "Ledger Merge", "Loyalty Point Entry", "Opening Invoice Creation Tool", "Party Link", "Payment Order", "Payment Reconciliation", "Period Closing Voucher", "POS Closing Entry",
    "POS Invoice", "POS Invoice Merge Log", "POS Opening Entry", "Process Deferred Accounting", "Process Payment Reconciliation", "Process Payment Reconciliation Log", "Process Period Closing Voucher",
    "Process Statement Of Accounts", "Process Subscription", "Repost Accounting Ledger", "Repost Payment Ledger", "Share Transfer", "Shareholder", "Subscription", "Unreconcile Payment")
# Names, settings, tax and price rules, which people of sales and purchasing and administrators need. They hold no balance and no movement of money.
OPEN = (
    "Account", "Account Category", "Accounting Dimension", "Accounting Dimension Filter", "Accounting Period", "Accounts Settings", "Bank Account Subtype", "Bank Account Type", "Chart of Accounts Importer",
    "Cheque Print Template", "Cost Center", "Cost Center Allocation", "Coupon Code", "Currency Exchange Settings", "Dunning Type", "Finance Book", "Financial Report Template", "Fiscal Year", "Item Tax Template",
    "Ledger Health Monitor", "Loyalty Program", "Mode of Payment", "Monthly Distribution", "Payment Gateway Account", "Payment Term", "Payment Terms Template", "Pegged Currencies", "POS Profile", "POS Settings",
    "Pricing Rule", "Promotional Scheme", "Purchase Taxes and Charges Template", "Sales Taxes and Charges Template", "Share Type", "Shipping Rule", "Subscription Plan", "Subscription Settings", "Tax Category",
    "Tax Rule", "Tax Withholding Category", "Tax Withholding Group")


# -- functions that answer with amounts ----------------------------------------------------------------------------
def fresh_menus():
    """Frappe keeps menus and lists of allowed reports for each person, and not for each session. When the same person comes with a seat after having come without one,
    or the other way round, they are made anew."""
    account = frappe.session.user
    from egid_core.role_grants import approved, sensitive

    roles = set(frappe.get_all("Has Role", {"parent": account, "parenttype": "User"}, pluck="role")) if account != "Guest" else set()
    if not any(role in SEATED or sensitive(role) for role in roles):
        return
    key, now = f"egid:reads:{account}", [int(confirmed_reader(account)), *sorted(roles & approved(account))]
    if frappe.cache.get_value(key) != now:
        frappe.clear_cache(user=account)
        frappe.cache.set_value(key, now)


def guard_calls():
    """Before every request. The function counts and not the name that was used for it: Frappe also finds one where another module imported it."""
    if frappe.session.user == "Administrator":
        return
    fresh_menus()
    form = frappe.form_dict
    path = re.sub("/+", "/", frappe.local.request.path)
    asked = [form.get("cmd"), re.sub(r"^/api/(v\d+/)?method/", "", path).strip("/") if "/method/" in path else None, *(value for value in form.values() if isinstance(value, str) and FUNCTION.match(value))]
    for name in filter(None, asked):
        if about_money(str(name)) and not reads_finance():
            from egid_core.security import record_refusal

            record_refusal("finance_reader", f"{str(name)[:120]}: only for the owner and for people of finance whom the owner confirmed")
            frappe.throw(_("Only the owner, and people of finance and auditors whom the owner confirmed, read this."), frappe.PermissionError)


def about_money(name):
    kind, _slash, short = name.partition("/")  # the second version of the interface also takes the kind of record and the name of a function in its module
    if not short and "." not in name:
        return False
    try:
        function = getattr(frappe.modules.load_doctype_module(kind), short) if short else frappe.get_attr(name)
    except Exception:
        return frappe.db.get_value("DocType", kind, "module") == "Accounts" if short else name.startswith(MODULES)
    module = str(getattr(function, "__module__", ""))
    if f"{module}.{getattr(function, '__name__', '')}" in ELSEWHERE:
        return True
    return module.startswith(MODULES) and f"{module}.{getattr(function, '__name__', '')}" not in HARMLESS

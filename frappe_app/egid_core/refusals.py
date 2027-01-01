"""Every refused attempt on money leaves one record in the governance log, which nobody edits and which is sealed every day.

A refusal rolls its request back. So the record is stored by a connection of its own, at the moment of the refusal: it stays when the request is undone, and when the process dies.
Our guards write it themselves. What Frappe refuses by itself, or refuses and hides (bulk actions, file imports), is written when the request or job ends.
If the database does not take the record, it waits in a file and the next hour stores it. If the disk does not take it either, it goes to the server's error output.
The refusal itself never depends on any of this.
"""
import fcntl
import json
import os
import re
import sys
import uuid

import frappe
from frappe.utils import now_datetime, strip_html

from egid_core.governance import LOG

MONEY = {
    "Payment Entry", "Journal Entry", "Payment Request", "Payment Order", "Purchase Invoice", "Sales Invoice", "POS Invoice", "GL Entry", "Payment Ledger Entry", "Bank Account", "Bank", "Account",
    "Bank Transaction", "Supplier", "Company", "Transaction Deletion Record", "Payment Reconciliation", "Process Payment Reconciliation", "Unreconcile Payment", "Repost Accounting Ledger",
    "Repost Payment Ledger", "Auto Repeat", "EGID Supplier Payment", "EGID Payment Release", "EGID Company Bank Change", "EGID Supplier Change", "EGID Money Seat", "EGID Role Grant",
    "EGID Brokerage Case", "EGID Brokerage Mandate", "EGID Brokerage Offer", "EGID Brokerage Deal", "EGID Deal Rule", "EGID Report Recipient", "EGID Report Link", "EGID Brokerage Commission", "EGID Brokerage Payment Receipt", "EGID Consultation Payment Receipt", "EGID Industrial Asset", "EGID Finance Policy", "EGID Service Request"}
# The method of our own interface, or the start of its name, and the kind of record that it works on.
STEPS = {"supplier_payments": "EGID Supplier Payment", "payment_releases": "EGID Payment Release", "company_accounts": "EGID Company Bank Change", "master_data": "EGID Supplier Change", "money_seats": "EGID Money Seat", "role_grants": "EGID Role Grant",
    **dict.fromkeys(("brokerage.submit_mandate", "brokerage.return_mandate", "brokerage.approve_mandate"), "EGID Brokerage Mandate"), "brokerage.transition_offer": "EGID Brokerage Offer", "deal_rules": "EGID Deal Rule", "report_recipients": "EGID Report Recipient",
    **dict.fromkeys(("brokerage.complete_deal", "brokerage.confirm_deal", "brokerage.return_deal", "projects.create_project_from_brokerage_deal"), "EGID Brokerage Deal"),
    **dict.fromkeys(("assets.publish_asset", "assets.pause_asset", "assets.review_asset", "asset_steps"), "EGID Industrial Asset"),
    **dict.fromkeys(("brokerage.issue_commission", "brokerage.record_commission"), "EGID Brokerage Commission"), **dict.fromkeys(("brokerage.reconcile_commission", "brokerage.review_commission"), "EGID Brokerage Payment Receipt"),
    **dict.fromkeys(("brokerage.transition_brokerage_case", "brokerage.assign_brokerage_case", "brokerage.qualify_brokerage_case"), "EGID Brokerage Case"),
    **dict.fromkeys(("finance_approvals", "requests.record_consultation_payment", "requests.review_consultation_payment", "requests.set_consultation_fee", "requests.confirm_service_cost", "requests.approve_service_request_financial", "requests.review_service_request_financials"), "EGID Service Request"),
    **dict.fromkeys(("finance.approve_finance_policy", "finance.retire_finance_policy"), "EGID Finance Policy")}
AIM = ("payee_account", "our_account", "party_bank_account", "bank_account", "paid_from", "paid_to", "account", "receiver_account", "new_iban", "iban", "bank_account_no")
COLUMNS = ("rule", "reason", "operation", "channel", "target_account", "request_id", "recipient", "approved_by")
ACCOUNT_NUMBER = re.compile(r"\b[A-Za-z]{2}\d{2}(?:[A-Za-z0-9]{11,30}|(?: [A-Za-z0-9]{1,4}){3,8})\b|\d(?: ?\d){9,}")  # an IBAN or ten digits in a row, but not the number of a document


def record(rule, reason, doc=None, record_type=None, record_name=None, user=None, roles=None, action="Refused", recipient=None, approved_by=None):
    """Stores one refusal, or with another action something that left the site, and says whether it is kept: in the database, or in the file that waits for it."""
    row = line(rule, reason, doc, record_type, record_name, user, roles, action, recipient, approved_by)
    if action == "Refused":
        frappe.local.egid_refusals = [*getattr(frappe.local, "egid_refusals", []), (row["record_type"], row["record_name"])]
    return _store(row) or _wait(row)


def line(rule, reason, doc=None, record_type=None, record_name=None, user=None, roles=None, action="Refused", recipient=None, approved_by=None):
    from egid_core.security import _roles_for

    user = user or frappe.session.user or "Guest"
    request = getattr(frappe.local, "request", None)
    job = getattr(frappe.local, "job", None)
    if request and not doc and not record_type:
        record_type, record_name, doc = _aimed_at(request.path, frappe.local.form_dict or {})
    row = {
        "name": frappe.generate_hash(length=20), "user": user, "rule": rule, "reason": reason, "record_type": doc.get("doctype") if doc else record_type,
        "record_name": (doc.get("name") or "(new)") if doc else record_name, "target_account": _target(doc) if doc else "", "request_id": request_id(),
        "operation": f"{request.method} {request.path}" if request else f"job {job.get('method')}" if job else "server",
        "channel": ("API key" if request.headers.get("Authorization") else "Guest" if user == "Guest" else "Session") if request else "Job" if job else "Server",
        "roles": ", ".join(sorted(role for role in (roles or _roles_for(user)) if role not in ("All", "Guest", "Desk User"))),
    }
    limits = {"reason": 300, "roles": 1000, "target_account": 300}
    row = {field: value if field in ("name", "request_id") else _plain(value, limits.get(field, 140)) for field, value in row.items()}
    # An address is kept as it is. Who got something is the point of the line.
    row |= {"action": action, "logged_at": str(now_datetime()), "recipient": " ".join(str(recipient or "").split())[:300], "approved_by": str(approved_by or "")[:140]}
    return row


def same_moment(reason, table):
    """The step lost against another one in the same moment, and the database undid it. Called after the rollback. A job or a command names only the table that it was about."""
    request = getattr(frappe.local, "request", None)
    aimed = _aimed_at(request.path, frappe.local.form_dict or {}) if request else (None, None, None)
    return record("same_moment", reason, record_type=aimed[0] or table, record_name=aimed[1], doc=aimed[2] if aimed[0] else None)


def request_id():
    """The same for everything one request or job was refused. A refused request gets it back in its answer."""
    from frappe.monitor import get_trace_id

    if not getattr(frappe.local, "egid_request_id", None):
        frappe.local.egid_request_id = get_trace_id() or str(uuid.uuid4())
    return frappe.local.egid_request_id


def _plain(value, limit):
    """Whatever somebody typed must not be able to stop the record: no markup, no broken characters, no overlong text, no full account number."""
    text = strip_html(str(value or "")).encode("utf-8", "replace").decode().replace("\x00", "")
    masked = lambda number: "…" + number[0][-4:] if sum(map(str.isdigit, number[0])) >= 10 else number[0]
    return ACCOUNT_NUMBER.sub(masked, " ".join(text.split()))[:limit]


def _target(doc):
    rows = [row for row in doc.get("accounts") or [] if hasattr(row, "get")]
    names = [doc.get(field) for field in AIM] + [row.get(field) for row in rows for field in ("account", "party", "bank_account")]
    return " → ".join(dict.fromkeys(str(name) for name in names if name and isinstance(name, str)))


def _connect():
    from frappe.database import get_db

    conf = frappe.local.conf
    return get_db(socket=conf.db_socket, host=conf.db_host, port=conf.db_port, user=conf.db_user or conf.db_name, password=conf.db_password, cur_db_name=conf.db_name)


def _store(row):
    db = None
    try:
        db = _connect()
        db.sql("set session innodb_lock_wait_timeout = 3, lock_wait_timeout = 3")  # a refusal does not hang because somebody holds the table
        row = {"recipient": "", "approved_by": "", "action": "Refused", **row}  # a line that waited since before these existed
        row["record_name"] = _known(db, row["record_type"], row["record_name"])
        # It is created when it is stored: a record that waited must not slip behind a seal that is already written.
        values = {**row, "owner": row["user"], "modified_by": row["user"], "now": now_datetime()}
        db.sql(f"""insert into `tab{LOG}` (name, creation, modified, owner, modified_by, docstatus, idx, logged_at, action, record_type, record_name, user, roles, {', '.join(COLUMNS)})
            values (%(name)s, %(now)s, %(now)s, %(owner)s, %(modified_by)s, 0, 0, %(logged_at)s, %(action)s, %(record_type)s, %(record_name)s, %(user)s, %(roles)s, {', '.join(f'%({field})s' for field in COLUMNS)})
            on duplicate key update name = values(name)""", values)  # a row that waited in the file is stored once
        db.commit()
        return True
    except Exception as error:
        _shout(f"EGID refusal not in the database ({type(error).__name__}), it waits in the file: {row['name']}")
        return False
    finally:
        if db:
            try:
                db.close()
            except Exception:
                pass


def _known(db, doctype, name):
    """A refused new document gives its number back, and another one will carry it. The record must not look as if it were about that one."""
    if doctype not in MONEY or not name or name.startswith("("):
        return name
    try:
        return name if db.sql(f"select 1 from `tab{doctype}` where name = %s", name) else f"(not stored) {name}"[:140]
    except Exception:  # a form without a table of its own
        return name


def _file():
    return frappe.get_site_path("logs", "egid_refusals_waiting.log")


def _wait(row):
    try:
        with open(os.open(_file(), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o640), "a", encoding="utf-8") as file:
            fcntl.flock(file, fcntl.LOCK_EX)
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
            file.flush()
            os.fsync(file.fileno())
        return True
    except Exception as error:
        _shout(f"EGID refusal neither in the database nor in the file ({type(error).__name__}): {json.dumps(row)}")


def _shout(text):
    print(text, file=sys.stderr, flush=True)


def store_waiting():
    """Hourly: what waited in the file goes to the database. A line leaves the file only when the database has it."""
    if not os.path.exists(_file()):
        return 0
    with open(_file(), "r+", encoding="utf-8") as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        lines = [line for line in file.read().splitlines() if line.strip()]
        left = [line for line in lines if not _store(json.loads(line))]
        file.seek(0)
        file.truncate()
        file.write("".join(line + "\n" for line in left))
    return len(lines) - len(left)


# -- what Frappe refuses by itself -------------------------------------------------------------------------------
def after_request(response=None, request=None):
    """A write on money that failed, for whatever reason, and that none of our guards recorded."""
    if not request or response is None or response.status_code == 429:  # the request limit counts these, or a flood would fill the log
        return
    form = frappe.local.form_dict or {}
    doctype, name, doc = _aimed_at(request.path, form)
    if response.status_code < 400:
        _hidden(doctype, name, _answer(response).get("message"), request.path)
    elif not getattr(frappe.local, "egid_refusals", None) and (request.method not in ("GET", "HEAD", "OPTIONS")) and (doctype in MONEY or _step(form.get("cmd") or request.path) or _beside_money(doctype, name, form)):
        answer = _answer(response)
        lost = getattr(frappe.local, "egid_same_moment", None)
        record("same_moment" if lost else f"HTTP {response.status_code}", lost or _said(answer) or response.status, record_type=doctype, record_name=name, doc=doc)
    if getattr(frappe.local, "egid_refusals", None):
        response.headers["X-Frappe-Request-Id"] = request_id()


def _beside_money(doctype, name, form):
    """The paper behind a payment, or a share of it: Frappe refuses some of these before a guard of ours is asked."""
    if doctype == "File" and name:
        from egid_core.papers import supports

        return (supports(frappe.db.get_value("File", name, "file_url")) or [None])[0] in MONEY
    if doctype == "DefaultValue":  # Frappe keeps the secret of the second sign-in step there
        from egid_core.owner_identity import owner_account

        return owner_account(str((name and frappe.db.get_value(doctype, name, "defkey")) or form.get("defkey") or "").rpartition("_")[0])
    if doctype in ("User", "Has Role", "User Role Profile", "User Social Login"):  # the account of an owner
        from egid_core.owner_identity import OWNER, owner_account

        return form.get("role") == OWNER or owner_account(name if doctype == "User" else frappe.db.get_value(doctype, name, "parent") if name else form.get("parent"))
    return doctype in ("DocShare", "Document Share Key") and (form.get("share_doctype") or form.get("reference_doctype")) in MONEY


def after_job(method=None, kwargs=None, result=None, transaction_type=None):
    kwargs = kwargs or {}
    _hidden(kwargs.get("doctype"), None, result, method)


def _hidden(doctype, name, result, method):
    """Frappe's bulk actions answer "done" and name what failed. What a guard of ours refused among them is recorded already."""
    done = getattr(frappe.local, "egid_refusals", [])
    if isinstance(result, dict) and isinstance(result.get("failed_docs"), list):  # frappe.client.bulk_update
        for failed in result["failed_docs"]:
            doc = failed.get("doc") if isinstance(failed, dict) else None
            kind, number = (doc.get("doctype"), doc.get("docname") or doc.get("name")) if isinstance(doc, dict) else (None, None)
            if kind in MONEY and (kind, _plain(number, 140)) not in done:
                lines = [line for line in str(failed.get("exc") or "").splitlines() if line.strip()]
                record("bulk action", lines[-1] if lines else "failed inside a bulk action", record_type=kind, record_name=number)
    if isinstance(doctype, str) and doctype in MONEY and isinstance(result, list) and str(method).rstrip("/").endswith(("submit_cancel_or_update_docs", "_bulk_action")):
        for failed in result:
            if (doctype, _plain(failed, 140)) not in done:
                record("bulk action", "failed inside a bulk action", record_type=doctype, record_name=failed)


def import_ended(doc, method=None):
    """on_change of Data Import: each row that failed. Its own log can be deleted by whoever imports."""
    if doc.reference_doctype not in MONEY or doc.status not in ("Error", "Partial Success"):
        return
    for row in frappe.get_all("Data Import Log", {"data_import": doc.name, "success": 0}, ["name", "row_indexes", "exception", "messages"], order_by="log_index", limit=0):
        if (doc.reference_doctype, f"{doc.name} {row.name}") in getattr(frappe.local, "egid_refusals", []) or frappe.db.exists(LOG, {"record_name": f"{doc.name} {row.name}"}):
            continue
        lines = [line for line in (row.exception or "").splitlines() if line.strip()]
        record("file import", f"rows {row.row_indexes}: {lines[-1] if lines else row.messages}", record_type=doc.reference_doctype, record_name=f"{doc.name} {row.name}")


def _answer(response):
    try:
        answer = json.loads(response.get_data(as_text=True)) if "json" in (response.content_type or "") else {}
        return answer if isinstance(answer, dict) else {}
    except Exception:
        return {}


def _said(answer):
    """The reason as both versions of the API give it."""
    try:
        errors = [error for error in answer.get("errors") or [] if isinstance(error, dict)]
        words = [answer.get("exc_type"), *(json.loads(line).get("message") for line in json.loads(answer.get("_server_messages") or "[]")), *(error.get(field) for error in errors for field in ("type", "message"))]
        return " ".join(str(word) for word in words if word)
    except Exception:
        return ""


def _aimed_at(path, form):
    """Which record a request is about: from its address, from the document it carries, or from its arguments."""
    parts = [part for part in path.split("/") if part]
    doc = {}
    for field in ("doc", "docs"):
        try:
            sent = form.get(field)
            sent = json.loads(sent) if isinstance(sent, str) else sent
            sent = sent[0] if isinstance(sent, list) and sent else sent
            doc = sent if isinstance(sent, dict) else doc
        except Exception:
            pass
    if "resource" in parts[:3] or "document" in parts[:3]:
        rest = [_unquoted(part) for part in parts[parts.index("resource" if "resource" in parts else "document") + 1:]]
        doctype, name = rest[0] if rest else None, rest[1] if len(rest) > 1 else None
        return doctype, name, frappe._dict(form, doctype=doctype, name=name)
    method = form.get("cmd") or (parts[-1] if "method" in parts[:3] else "")
    step = _step(method)
    doctype = doc.get("doctype") or next((form.get(field) for field in ("doctype", "dt", "reference_doctype") if form.get(field)), None) or step
    if doctype not in MONEY and method.startswith(("erpnext.accounts.", "erpnext.buying.")):
        doctype = next((name for name in MONEY if f".{frappe.scrub(name)}." in method), "Journal Entry" if "journal" in method else "Payment Entry")
    name = doc.get("name") or next((form.get(field) for field in ("name", "docname", "dn", "commission", "service_request", "asset") if form.get(field)), None)
    return doctype, name, frappe._dict({**form, **doc}, doctype=doctype, name=name)


def _step(method):
    return next((STEPS[start] for start in STEPS if f"egid_core.{start}" in method.replace(".api.v1.", ".")), None)


def _unquoted(part):
    from urllib.parse import unquote

    return unquote(part)

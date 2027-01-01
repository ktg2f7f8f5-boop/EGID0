"""What about money leaves by e-mail: nothing but a link, and only to staff of this site whom the owner approved for this one report. An address outside is always refused.

A letter cannot be taken back. So a scheduled report is never in it, not as text and not as a file. The letter says that a report is ready and carries a link.
The link alone opens nothing: the recipient signs in with the own password, and the rights of that person, the approval and the content are asked again at that moment.

How much a report tells is read from the report itself, from its columns and rows, and never from its name:
  High      balances, banks, payments, commissions          the owner, and finance people whom the owner confirmed
  Medium    amounts of deals and tenders, and any names     the owner, and confirmed people whose role reads these records
  Ordinary  counts without amounts and names                whoever may read the report
Whatever is not understood counts as High.

Every other letter of the site goes through `guard_mail`: no amount that it recognises, and no paper or print of a record about money.
"""
import hashlib
import html
import json
import re
from datetime import timedelta
from email import message_from_string
from email.header import decode_header, make_header

import frappe
from frappe import _
from frappe.email.doctype.auto_email_report.auto_email_report import AutoEmailReport
from frappe.utils import cint, now_datetime, strip_html

from egid_core.finance_readers import BANKS, report_opens
from egid_core.security import EXTERNAL_ACTOR_ROLES, INTERNAL_ACTOR_ROLES, as_they_are

APPROVAL, LINK, REPORT = "EGID Report Recipient", "EGID Report Link", "Auto Email Report"
LEVELS = ("Ordinary", "Medium", "High")
FINANCE_ROLES = {"EGID Finance Officer", "Accounts User", "Accounts Manager"}
LINK_DAYS = 7
# What a report is about when it only names one of these. Deals and tenders are amounts of a smaller circle.
MIDDLE = {"EGID Brokerage Case", "EGID Brokerage Mandate", "EGID Brokerage Offer", "EGID Brokerage Deal", "EGID BOQ", "EGID Contractor Bid", "EGID Industrial Asset", "EGID Service Request", "EGID Project", "Quotation", "Supplier Quotation",
          "Company", "Supplier"}
COUNTS = {"Int", "Percent", "Check", "Date", "Datetime", "Time", "Duration", "Select"}
# Banks, payments, commissions and balances are never of the smaller circle, whatever the record is.
HIGH_WORD = re.compile(r"balance|debit|credit|paid|payment|receipt|outstanding|commission|salary|bank|iban|swift|account|profit|revenue|turnover|رصيد|مدين|دائن|دفع|مدفوع|سداد|عمولة|راتب|بنك|حساب|آيبان|ربح|أرباح|إيراد", re.I)
MONEY_WORD = re.compile(HIGH_WORD.pattern + r"|amount|balance|debit|credit|price|value|total|cost|fee|مبلغ|سعر|قيمة|إجمالي|تكلفة|رسوم", re.I)
SIGN = r"(?:EGP|USD|EUR|SAR|AED|GBP|QAR|KWD|BHD|OMR|JOD|CHF|CNY|JPY|TRY|INR|E£|L\.?E\b\.?|[$€£¥]|pounds?\b|dollars?\b|euros?\b|riyals?\b|dirhams?\b|dinars?\b|جنيه|ج\.\s?م|دولار|يورو|ريال|درهم|دينار)"
NUMBER = r"\d[\d,٬.٫]*"
SCALE = r"(?:\s{0,3}(?:k|m|mn|bn|thousand|million|billion|ألف|آلاف|الف|مليون|ملايين|مليار)(?![a-z]))?"
BIG = r"(?:\d{1,3}(?:[,٬]\d{3})+|\d{5,})"
SUM_WORD = r"(?:balance|amount|total|price|outstanding|commission|رصيد|الرصيد|مبلغ|المبلغ|إجمالي|الإجمالي|السعر|العمولة)"
NUMBERED = r"(?:account\s{0,3}(?:no\.?|number|#)|bank account|رقم الحساب|حساب بنكي|الحساب البنكي)"
AMOUNT = re.compile(rf"(?<![a-z]){SIGN}\s{{0,3}}-?{NUMBER}|{NUMBER}{SCALE}\s{{0,3}}{SIGN}(?![a-z])|\b{SUM_WORD}[^\d\n]{{0,20}}{BIG}|{NUMBERED}[^\d\n]{{0,20}}\d[\d\s-]{{6,}}", re.I)
# Two things look like an amount and are none: a measured area, length or weight behind "total", and "try 3 times", where TRY is no currency.
UNIT = r"(?:m2|m²|sqm|sq\.?\s?m|(?:square\s)?met(?:er|re)s?|km2|km²|feddans?|acres?|hectares?|kg|tons?|م2|م²|(?:متر|أمتار|مترا|مترًا)(?:\s(?:مربع|مربعة|مربعا|مربعًا))?|فدان|قيراط|هكتار|كجم|طن)(?!\w)"
OF_WHAT = r"(?:\s|:|\b(?:of|the|is|land|built(?:-up)?|plot|area|space|surface|length|weight)\b|\b(?:هي|هو|مساحة|المساحة|الأرض|أرض|المباني|القطعة|الطول|الوزن)\b)"
MEASURED = re.compile(rf"\b(?:total|إجمالي|الإجمالي|المساحة\s(?:الإجمالية|الاجمالية))\b{OF_WHAT}{{1,8}}(?:\d{{1,3}}(?:[,٬]\d{{3}}){{1,2}}|\d{{5,7}})\s{{0,3}}{UNIT}", re.I)
TRIES = re.compile(r"(?<![\w\d])[Tt]ry\s{1,3}\d{1,2}\s{1,3}(?:more\s|other\s)?(?:times|days|hours|minutes|browsers|options|steps|ways)\b")
# Beside a measure only these numbers say nothing about money: a mobile number of Egypt, a date, a time, a number of ours, a plot. Any other number may be its price.
HARMLESS = re.compile(r"(?<![\w+,.٬٫])(?:\+20|[0٠])[1١][0125٠١٢٥]\d{8}(?![\d,.٬٫]*\d)|\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}:\d{2}\b|\bEGID-[A-Z]+-\d+\b|\b(?:plot|block|phase|قطعة|القطعة|بلوك|مرحلة|المرحلة)\s\d{1,4}\b(?!\s{0,3}(?:/|per\b))", re.I)
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){3,7}")


def _high():
    from egid_core.refusals import MONEY

    return MONEY - MIDDLE


def has_amount(text):
    """An amount in the text. What is doubtful counts as one."""
    if not AMOUNT.search(text):
        return False
    rest = TRIES.sub(lambda found: found[0] if re.search(r"\d\s*$", text[max(0, found.start() - 20):found.start()]) else " ", text)
    without = MEASURED.sub(" ", rest)
    if without == rest:
        return bool(AMOUNT.search(rest))
    return bool(AMOUNT.search(without) or re.search(r"\d", HARMLESS.sub(" ", without)))


def _plain(text):
    return html.unescape(strip_html(text)).replace("\u00a0", " ")


# -- how much a report tells ------------------------------------------------------------------------------------------
def level_of(columns, rows, about):
    """From what stands in it. `about` is the kind of record under the report."""
    kinds = {about} | {column.get("options") for column in columns if column.get("fieldtype") == "Link"}
    texts = [column for column in columns if column.get("fieldtype") not in COUNTS]
    amounts = [column for column in columns if column.get("fieldtype") == "Currency" or column.get("fieldtype") not in ("Date", "Datetime", "Check") and MONEY_WORD.search(f"{column.get('label')} {column.get('fieldname')}")]
    said = [_plain(value) for row in rows for value in (row.values() if isinstance(row, dict) else row) if isinstance(value, str)]
    if kinds & _high() or any(HIGH_WORD.search(f"{column.get('label')} {column.get('fieldname')}".replace("_", " ")) for column in columns) or any(IBAN.search(text) for text in said):
        return "High"
    if amounts or any(has_amount(text) for text in said):
        return "Medium" if about in MIDDLE else "High"
    return "Medium" if texts else "Ordinary"


def _data(schedule, user):
    """The rows as this person sees them now."""
    copy = frappe.get_doc(schedule.as_dict())
    copy.filters = frappe.parse_json(copy.filters) if copy.filters else {}
    if copy.report_type == "Report Builder" and copy.data_modified_till:
        if not isinstance(copy.filters, dict):
            frappe.throw(_("The filters of this report cannot be read."))
        copy.filters["modified"] = (">", now_datetime() - timedelta(hours=copy.data_modified_till))
    if copy.report_type != "Report Builder" and copy.dynamic_date_filters_set():
        copy.prepare_dynamic_filters()
    return frappe.get_doc("Report", copy.report).get_data(limit=copy.no_of_rows or 100, user=user, filters=copy.filters, as_dict=True, ignore_prepared_report=True, are_default_filters=False)


def measured(schedule, user=None):
    report = frappe.get_doc("Report", schedule.report)
    try:
        with as_they_are():  # the maker, also when the owner asks. The rows themselves are shown to nobody here
            columns, rows = _data(schedule, user or schedule.user)
        return level_of(columns, rows, report.ref_doctype)
    except Exception:
        frappe.clear_last_message()
        return "High"


def digest(schedule, person):
    """What was approved: the report itself as it is written, what is asked of it, and the address it goes to. Another content or another address is another approval."""
    report = frappe.get_doc("Report", schedule.report)
    plain = lambda value: str(value) if value else ""  # a new record holds None where a stored one holds 0
    said = {"report": [plain(report.get(field)) for field in ("name", "report_type", "ref_doctype", "json", "query", "report_script", "javascript", "reference_report", "disabled")],
            "columns": [[plain(row.get(field)) for field in ("fieldname", "fieldtype", "options")] for row in report.get("columns") or []],
            "to": [person, plain(frappe.db.get_value("User", person, "email")).lower()],
            "asked": [plain(schedule.get(field)) for field in ("user", "report", "filters", "dynamic_date_period", "from_date_field", "to_date_field", "use_first_day_of_period", "data_modified_till", "no_of_rows")]}
    return hashlib.sha256(frappe.as_json(said, indent=None).encode()).hexdigest()


# -- who may receive -------------------------------------------------------------------------------------------------
def _staff(person):
    """Works for EGID, and is nobody from outside. The roles are read as they are stored: what a seat opens is asked in may_receive. A role that waits for the owner does not count."""
    from egid_core.owner_identity import stored_roles
    from egid_core.role_grants import approved_now, sensitive

    stored = set(stored_roles(person))
    waiting = {role for role in stored if sensitive(role)}
    roles = stored - (waiting - approved_now(person)) if waiting else stored
    if stored & EXTERNAL_ACTOR_ROLES:
        return False
    return bool(roles & INTERNAL_ACTOR_ROLES) and not roles & EXTERNAL_ACTOR_ROLES


def account_of(address):
    """The open account of somebody of EGID's staff that has this address. Every other address is outside, and nothing goes there."""
    found = frappe.get_all("User", {"email": address, "enabled": 1, "user_type": "System User", "name": ["not in", ["Administrator", "Guest"]]}, pluck="name", limit=2)
    return found[0] if len(found) == 1 and _staff(found[0]) else None


def may_receive(person, level, report):
    """What the person is, whoever asks. Opening the report asks again, for the person who then is signed in."""
    from egid_core.money_seats import confirmed
    from egid_core.owner_identity import owner, owner_ready

    if frappe.db.get_value("User", person, ["enabled", "user_type"]) != (1, "System User") or person == "Administrator" or not _staff(person):
        return False
    if person == owner():
        return bool(owner_ready())
    with as_they_are():
        roles = set(frappe.get_roles(person))
        if level == "High" and not (confirmed(person) and roles & FINANCE_ROLES) or level == "Medium" and not confirmed(person):
            return False
        return report_opens(report, person)


def approval(schedule, person, level=None):
    """The approval that counts now for this person and exactly this content, if there is one."""
    for row in frappe.get_all(APPROVAL, {"auto_report": schedule.name, "recipient": person, "status": "Approved", "valid_until": [">", now_datetime()]}, ["name", "digest", "level", "valid_until"], order_by="valid_until desc"):
        if row.digest == digest(schedule, person) and LEVELS.index(level or measured(schedule)) <= LEVELS.index(row.level):
            return row
    return None


# -- the scheduled report ----------------------------------------------------------------------------------------------
class LinkedReport(AutoEmailReport):
    """Frappe's own record of a scheduled report. What it sends is a link."""

    def validate(self):
        from egid_core.site_code import in_own_name

        in_own_name(self)
        super().validate()
        level = measured(self)
        for address in self.email_to.split():
            person = account_of(address)
            if not person or not may_receive(person, level, self.report):
                from egid_core.security import record_refusal

                record_refusal("report_recipient", "a recipient who may not read this report", self, address)
                frappe.throw(_("{0} cannot receive this report. A recipient is an open account of this site's staff that may read the report itself.").format(frappe.bold(frappe.utils.escape_html(address))), frappe.PermissionError)

    def _is_empty(self):
        try:
            with as_they_are():
                return not _data(self, self.user)[1]
        except Exception:
            frappe.clear_last_message()
            return False

    def get_report_content(self):
        """The file of the report, for whoever takes it and with the rights of the person that it names."""
        from egid_core.export_rights import of_report, refuse

        for person in {frappe.session.user, self.user}:
            refuse(of_report(self.report), person)
        return super().get_report_content()

    def send(self):
        """At the moment of sending everything is asked again. Whoever is left out is named to the owner, nobody disappears without a word."""
        from egid_core.money_trail import not_sent

        if not self.enabled:
            frappe.throw(_("This report is switched off. Its links would open nothing."))
        if cint(self.send_if_data) and self._is_empty():
            return {"sent": 0, "left_out": []}
        level, left = measured(self), []
        for address in dict.fromkeys(self.email_to.split()):
            person = account_of(address)
            given = person and may_receive(person, level, self.report) and approval(self, person, level)
            if given:
                send_link(self, person, given)
            else:
                not_sent(self, address)
                left.append(person or _("(no account)"))
        if left:
            from egid_core.notices import report_not_sent

            report_not_sent(self, left)
        return {"sent": len(set(self.email_to.split())) - len(left), "left_out": left}


def _hashed(key):
    return hashlib.sha256(str(key or "").encode()).hexdigest()


def send_link(schedule, person, given):
    """Neither the letter nor the address of the link says what the report is about."""
    from egid_core.money_trail import link_sent
    from egid_core.workflow_flags import preserve_workflow_flags

    key = frappe.generate_hash(length=40)
    until = min(given.valid_until, frappe.utils.add_days(now_datetime(), LINK_DAYS))
    with preserve_workflow_flags("egid_report_mail_action"):
        frappe.get_doc({"doctype": LINK, "approval": given.name, "auto_report": schedule.name, "recipient": person, "key_digest": _hashed(key), "valid_until": until}).insert(ignore_permissions=True)
    language = frappe.db.get_value("User", person, "language") or "ar"
    address = frappe.utils.get_url(f"/egid-report?key={key}")
    text = _("A report is ready for you. Sign in with your own account to read it. This link opens nothing for anybody else.", lang=language)
    frappe.sendmail(recipients=[frappe.db.get_value("User", person, "email")], subject=_("A report is ready", lang=language), message=f'<p>{text}</p><p><a href="{address}">{_("Open the Report", lang=language)}</a></p>', add_unsubscribe_link=0)
    link_sent(schedule, person, given.name)


def opened(key):
    """The page behind the link. Returns the record of the link and the report, or says no without a reason that helps somebody else."""
    from egid_core.owner_identity import by_password
    from egid_core.security import record_refusal

    link = frappe.db.get_value(LINK, {"key_digest": _hashed(key)}, ["name", "approval", "auto_report", "recipient", "valid_until", "cancelled_on"], as_dict=True)
    me = frappe.session.user
    if link and link.recipient == me and by_password() and not link.cancelled_on and link.valid_until > now_datetime() and frappe.db.exists(REPORT, link.auto_report):
        schedule = frappe.get_doc(REPORT, link.auto_report)
        level = measured(schedule, me)
        given = approval(schedule, me, level)
        if schedule.enabled and given and given.name == link.approval and may_receive(me, level, schedule.report) and report_opens(schedule.report, me):
            return link, schedule
    record_refusal("report_link", "a link that does not open for this account", link and frappe._dict(doctype=LINK, name=link.name))
    frappe.throw(_("This link does not open a report for your account. It may have ended. Ask whoever prepares the report."), frappe.PermissionError)


def page(key):
    link, schedule = opened(key)
    columns, rows = _data(schedule, frappe.session.user)
    from egid_core.money_trail import opened as trail
    from egid_core.workflow_flags import preserve_workflow_flags

    trail(schedule, frappe.session.user, link.approval)
    seen = frappe.get_doc(LINK, link.name, for_update=True)
    seen.update({"opened_on": now_datetime(), "times_opened": cint(seen.times_opened) + 1})
    with preserve_workflow_flags("egid_report_mail_action"):
        seen.save(ignore_permissions=True)
    frappe.local.flags.commit = True  # Frappe takes back what a page wrote, unless it is told not to
    show = lambda value, column, row: frappe.format_value(value, {**column, "fieldtype": "Data" if column.get("fieldtype") in ("Link", "Dynamic Link") else column.get("fieldtype")}, doc=None, currency=row.get("currency") if isinstance(row, dict) else None)
    return {"title": _(schedule.report), "columns": [_(column.get("label") or "") for column in columns], "rows": [[strip_html(str(show(row.get(column.get("fieldname")), column, row) or "")) for column in columns] for row in rows]}


# -- every other letter ----------------------------------------------------------------------------------------------
def _texts(source):
    for part in message_from_string(source or "").walk():
        if part.get_content_maintype() == "text":
            raw = part.get_payload(decode=True) or b""
            yield re.sub(r"<(style|head)\b.*?</\1>", " ", raw.decode(part.get_content_charset() or "utf-8", "replace"), flags=re.S | re.I)


UNKNOWN = "(unknown)"


def _origins(key):
    """Every kind of record in which the same file stands. Frappe copies a file for the letter, and the copy says nothing about where it comes from."""
    file = frappe.db.get_value("File", key, ["name", "file_url", "content_hash"], as_dict=True)
    if not file:
        return {UNKNOWN}
    same = [{field: file[field]} for field in ("name", "file_url", "content_hash") if file[field]]
    return {kind for one in same for kind in frappe.get_all("File", one, pluck="attached_to_doctype", limit=0) if kind}


def _files(doc):
    """Kinds of record whose papers or prints are in the letter, and whether it is a print. What a program made for this letter says nothing about itself, so it counts as unknown."""
    for one in frappe.parse_json(doc.attachments or "[]") or []:
        one = one if isinstance(one, dict) else {"fid": one}
        if one.get("print_format_attachment"):
            yield one.get("doctype"), True
        else:
            yield from ((kind, False) for kind in _origins({"name": one["fid"]} if one.get("fid") else {"file_url": one.get("file_url") or ""}))
    for part in message_from_string(doc.message or "").walk():
        if part.get_filename() and not (part.get("Content-Disposition") or "").startswith("inline") and part.get_content_type() != "text/calendar":
            yield UNKNOWN, False


def _papers_of_money():
    from egid_core.permissions import ERP_FINANCIAL_REPORT_DOCTYPES
    from egid_core.refusals import MONEY

    return {UNKNOWN, "Report", "Prepared Report", *MONEY, *BANKS, *ERP_FINANCIAL_REPORT_DOCTYPES}


def about_money(doctype):
    from egid_core.refusals import MONEY

    return bool(doctype) and (doctype in MONEY or frappe.db.exists("DocType", doctype) and any(field.fieldtype == "Currency" for field in frappe.get_meta(doctype).fields))


def _amounts_of(doctype, name):
    """The amounts that stand in the record, in the ways in which a text may write them."""
    if not (doctype and name and frappe.db.exists(doctype, name)):
        return set()
    meta = frappe.get_meta(doctype)
    fields = [field.fieldname for field in meta.fields if field.fieldtype == "Currency" and not field.get("is_virtual")]
    values = (frappe.db.get_singles_dict(doctype) if meta.issingle else frappe.db.get_value(doctype, name, fields, as_dict=True)) if fields else {}
    return {text for field in fields if (value := frappe.utils.flt((values or {}).get(field))) >= 10 for text in (f"{value:.2f}", f"{value:,.2f}", f"{value:.1f}", *([f"{value:.0f}", f"{value:,.0f}"] if value == int(value) else []))}


def why_not(doc):
    """The reason why this letter does not go, or None."""
    try:
        subject = str(make_header(decode_header(str(message_from_string(doc.message or "").get("Subject") or ""))))
    except Exception:  # a letter that cannot be read is not sent
        return "a subject that cannot be read"
    text = _plain(" ".join(_texts(doc.message))) + " \n" + subject
    files, papers = list(_files(doc)), _papers_of_money()
    kind, name = doc.reference_doctype, doc.reference_name
    if kind in ("Email Digest", REPORT):
        return "a summary of the books inside a letter"
    if has_amount(text) or IBAN.search(text):
        return "an amount inside a letter"
    if any(one in papers or printed and about_money(one) for one, printed in files) or files and kind in papers:
        return "a paper or print of a record about money"
    if about_money(kind):
        written = set(re.findall(r"\d[\d,.]*\d|\d", text))
        if {one.rstrip(".,") for one in written} & _amounts_of(kind, name):
            return "an amount inside a letter"
        if kind in _high() and not all(_reads(row.recipient, kind, name) for row in doc.recipients):
            return "a letter about money to somebody who may not read the record"
    return None


def _reads(address, doctype, name):
    person = account_of(re.sub(r".*<|>.*", "", address or "").strip())
    with as_they_are():
        return bool(person and frappe.has_permission(doctype, "read", doc=name if name and frappe.db.exists(doctype, name) else None, user=person))


class MoneyInLetter(frappe.PermissionError, frappe.OutgoingEmailError):
    """Frappe goes on with its message inside the site when only the letter to it could not go."""


def guard_mail(doc, method=None):
    """Email Queue: before_insert. Every letter of Frappe, ERPNext and the CRM passes here, from a page, a job or a scheduled task."""
    if reason := why_not(doc):
        from egid_core.security import record_refusal

        record_refusal("mail_about_money", reason, frappe._dict(doctype=doc.reference_doctype or "Email Queue", name=doc.reference_name or "(new)"), ", ".join(row.recipient for row in doc.recipients))
        frappe.throw(_("Amounts, and papers of records about money, do not leave by e-mail. Send the person a link inside the site, or a scheduled report that the owner approved."), MoneyInLetter)

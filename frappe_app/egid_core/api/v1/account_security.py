"""Password recovery by phone for clients, and two-step sign-in for staff."""
import hmac
import secrets

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit

from egid_core.account_phone import normalize_phone

CODE_SECONDS = 600
TICKET_SECONDS = 8 * 86400  # longer than a failed job stays in the queue
MAX_TRIES = 5
CODES_PER_HOUR = 3
# Staff accounts reset by email only: a stolen SIM card must never open an internal account.
PHONE_ROLES = {"EGID Client", "EGID Expert", "EGID Company"}
STAFF_ROLES = (
    "System Manager", "EGID Owner", "EGID Finance Officer", "EGID Project Manager", "EGID Verification Officer",
    "EGID Brokerage Officer", "EGID Consultant", "EGID Read Only Auditor", "EGID AI Operations Manager", "EGID AI Agent Supervisor",
)


def _sms_ready():
    return bool(frappe.db.get_single_value("SMS Settings", "sms_gateway_url"))


def _email_ready():
    return bool(frappe.db.exists("Email Account", {"enable_outgoing": 1, "default_outgoing": 1}))


def _code_key(phone):
    return f"egid:phone-recovery:{phone}"


def _count(name, seconds):
    key = frappe.cache.make_key(name)
    count = frappe.cache.incr(key)
    if count == 1:
        frappe.cache.expire(key, seconds)
    return count


def _account(phone):
    """The one enabled customer account with this phone, or nothing."""
    names = frappe.get_all("User", {"mobile_no": phone, "enabled": 1, "user_type": "Website User"}, pluck="name")
    if len(names) != 1:
        return None
    roles = set(frappe.get_roles(names[0]))
    from egid_core.security import INTERNAL_ACTOR_ROLES

    return names[0] if roles & PHONE_ROLES and not roles & {*STAFF_ROLES, *INTERNAL_ACTOR_ROLES} else None


@frappe.whitelist(allow_guest=True)
def get_recovery_options():
    return {"phone": _sms_ready(), "email": _email_ready()}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=10, seconds=3600)
def request_phone_code(phone):
    """Always the same answer, so nobody learns which phones have an account. The account is looked up in the background."""
    phone = normalize_phone(phone)
    if not phone:
        frappe.throw(_("Enter a valid mobile number."))
    if not _sms_ready():
        frappe.throw(_("Recovery by phone is not active yet. Use your email or contact EGID."))
    if _count(f"egid:phone-recovery-sent:{phone}", 3600) <= CODES_PER_HOUR:
        frappe.enqueue(send_phone_code, queue="short", phone=phone, ticket=frappe.generate_hash())
    return {"message": _("If this phone belongs to an account, a code was sent to it. The code works for 10 minutes.")}


def send_phone_code(phone, ticket):
    """One message for each request. A job that runs again, after a crash or by hand, finds its ticket used; the person asks again."""
    if not frappe.cache.set(frappe.cache.make_key(f"egid:phone-code-ticket:{ticket}"), 1, nx=True, ex=TICKET_SECONDS):
        return
    user = _account(phone)
    if not user:
        return
    from frappe.core.doctype.sms_settings.sms_settings import send_request

    code = f"{secrets.randbelow(10**6):06d}"
    frappe.cache.delete_value(_code_key(phone) + ":tries")
    frappe.cache.set_value(_code_key(phone), {"user": user, "code": frappe.utils.sha256_hash(code)}, expires_in_sec=CODE_SECONDS)
    settings = frappe.get_doc("SMS Settings")
    # Sent without Frappe's SMS Log, which would keep the code in readable text.
    send_request(settings.sms_gateway_url, {
        **{row.parameter: row.value for row in settings.parameters if not row.header},
        settings.message_parameter: _("EGID password code: {0}. Never share it. EGID staff will not ask for it.").format(code),
        settings.receiver_parameter: phone,
    }, headers={row.parameter: row.value for row in settings.parameters if row.header}, use_post=settings.use_post)


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=20, seconds=3600)
def confirm_phone_code(phone, code):
    """Exchange a correct code for Frappe's own one-time page that sets a new password."""
    phone = normalize_phone(phone) or ""
    key = _code_key(phone)
    saved = frappe.cache.get_value(key)
    tries = _count(f"{key}:tries", CODE_SECONDS)
    given = frappe.utils.sha256_hash(str(code or "").strip())
    if not saved or tries > MAX_TRIES or not hmac.compare_digest(saved["code"], given) or _account(phone) != saved["user"]:
        if tries >= MAX_TRIES:
            frappe.cache.delete_value(key)
        frappe.throw(_("The code is wrong or has expired. Request a new code."))
    frappe.cache.delete_value(key)
    doc = frappe.get_doc("User", saved["user"])
    doc.validate_reset_password()
    link = doc._reset_password()
    doc.add_comment("Info", _("Password recovery was started by a code sent to the account phone."))
    return {"link": link[link.index("/update-password"):]}


def _require_account_manager():
    from egid_core.security import require_owner_approver, require_system_manager

    if "System Manager" in frappe.get_roles():
        return require_system_manager("account_security")
    return require_owner_approver("account_security")


@frappe.whitelist()
def get_security_status():
    _require_account_manager()
    settings = frappe.get_cached_doc("System Settings")
    return {"email": _email_ready(), "sms": _sms_ready(), "phone_sign_in": bool(settings.allow_login_using_mobile_number),
            "two_step": bool(settings.enable_two_factor_auth)}


@frappe.whitelist(methods=["POST"])
def set_two_step(enabled):
    """Two-step sign-in with an authenticator app, for staff roles only."""
    user = _require_account_manager()
    enabled = frappe.utils.cint(enabled)
    if enabled and not _email_ready():
        # Frappe sends the first setup code by email, so without email every staff member would be locked out.
        frappe.throw(_("Set up the official outgoing email first. Staff receive their setup code by email."))
    settings = frappe.get_doc("System Settings")
    settings.update({"enable_two_factor_auth": enabled, "two_factor_method": "OTP App", "otp_issuer_name": "EGID"})
    settings.flags.ignore_mandatory = True
    settings.save(ignore_permissions=True)
    from frappe.twofactor import toggle_two_factor_auth

    # Frappe switches it on for every role, clients included, so narrow it to staff.
    toggle_two_factor_auth(False, roles=["All"])
    toggle_two_factor_auth(enabled, roles=[role for role in STAFF_ROLES if frappe.db.exists("Role", role)])
    settings.add_comment("Info", (_("Two-step sign-in was turned on by {0}.") if enabled else _("Two-step sign-in was turned off by {0}.")).format(user or frappe.session.user))
    return get_security_status()


RECOVERY_CODES = 8


def _forget_authenticator(user):
    """The next sign-in sends a new setup code to the account's own email. Every open session ends."""
    from egid_core.account_sessions import end_sessions
    from frappe.twofactor import clear_default

    clear_default(user + "_otplogin")
    clear_default(user + "_otpsecret")
    end_sessions(user)


def _log(user, field, before, after, reason=False):
    """The append-only governance log also keeps who changed a sign-in protection, for whom, and when."""
    from egid_core.governance import _write

    _write(frappe.get_doc("User", user), "State changed", {field: [before, after]}, reason=reason)


def _recovery_hash(user, code):
    return frappe.utils.sha256_hash(f"{user}:{str(code or '').replace('-', '').strip().lower()}")


@frappe.whitelist(methods=["POST"])
def create_recovery_codes():
    """One-time codes for a lost authenticator. Shown once, stored as hashes; a new set cancels the old one."""
    from frappe.twofactor import set_default, two_factor_is_enabled

    user = frappe.session.user
    if user in ("Guest", "Administrator") or not two_factor_is_enabled(user):
        frappe.throw(_("Two-step sign-in is not active for your account."), frappe.PermissionError)
    from egid_core.owner_identity import two_step_kept

    two_step_kept(user)
    codes = [secrets.token_hex(8) for _index in range(RECOVERY_CODES)]
    set_default(user + "_recovery", frappe.as_json([_recovery_hash(user, code) for code in codes]))
    frappe.get_doc("User", user).add_comment("Info", _("New two-step recovery codes were created."))
    _log(user, "recovery_codes_status", None, "Created")
    return {"codes": ["-".join(code[index:index + 4] for index in range(0, 16, 4)) for code in codes]}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=10, seconds=3600)
def use_recovery_code(tmp_id, code):
    """Only after a correct password in this same sign-in. It never signs in: it lets the person set up a new authenticator."""
    from frappe.twofactor import get_default, set_default

    tmp_id = str(tmp_id or "")
    user = frappe.cache.get_value(tmp_id + "_usr", use_local_cache=False) if tmp_id else None
    given = _recovery_hash(user, code)
    allowed = bool(user) and _count(f"egid:recovery-code-tries:{user}", 3600) <= MAX_TRIES
    saved = frappe.parse_json(get_default(user + "_recovery") or "[]") if allowed else []
    found = any([hmac.compare_digest(item, given) for item in saved])
    # Claimed in one step, so two requests at the same moment cannot both use the code.
    claimed = found and frappe.cache.set(frappe.cache.make_key(f"egid:recovery-code-used:{given}"), 1, nx=True, ex=CODE_SECONDS)
    if not claimed:
        frappe.throw(_("The code is wrong or was already used. Sign in again, or ask the system manager to reset your authenticator."))
    set_default(user + "_recovery", frappe.as_json([item for item in saved if item != given]))
    for suffix in ("_usr", "_pwd", "_otp_secret", "_token"):
        frappe.cache.delete_value(tmp_id + suffix)
    _forget_authenticator(user)
    frappe.get_doc("User", user).add_comment("Info", _("A two-step recovery code was used. The old authenticator no longer works."))
    _log(user, "authenticator_status", "Active", "Reset by recovery code")
    return {"message": _("Sign in again. A new setup code will be sent to your email."), "left": len(saved) - 1}


@frappe.whitelist(methods=["POST"])
def reset_staff_authenticator(account, reason):
    """For someone who lost both the phone and the codes. Never for one's own account."""
    actor = _require_account_manager() or frappe.session.user
    account, reason = str(account or "").strip().lower(), str(reason or "").strip()
    if account == actor:
        frappe.throw(_("Another authorized person must reset your authenticator."), frappe.PermissionError)
    if not reason:
        frappe.throw(_("A reason is required."))
    if account == "administrator" or not frappe.db.exists("User", {"name": account, "enabled": 1, "user_type": "System User"}):
        frappe.throw(_("Enter the email of an active staff account."))
    from egid_core.owner_identity import two_step_kept
    from egid_core.role_grants import stop
    from frappe.twofactor import clear_default

    two_step_kept(account)
    stop(account, "The second sign-in step was taken away by somebody else")
    clear_default(account + "_recovery")
    _forget_authenticator(account)
    frappe.get_doc("User", account).add_comment("Info", _("The authenticator was reset by {0}. Reason: {1}").format(actor, frappe.utils.escape_html(reason)))
    _log(account, "authenticator_status", "Active", "Reset by another person", reason=True)
    return {"account": account}

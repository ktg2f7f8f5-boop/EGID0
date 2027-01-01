"""How the tests seat somebody. There is one owner on a site, so the next one that a test seats takes the place of the one before."""
from frappe.utils import now_datetime

from egid_core import money_seats, owner_identity


def seated(account):
    """As whoever holds the server named the owner, and as the owner confirmed the others. How that really happens is tested in takeover_acceptance and owner_role_acceptance."""
    roles = money_seats.money_roles(account)
    if owner_identity.OWNER in roles:
        owner_identity.set_owner(account)
    if roles:
        money_seats.store(account, "Confirmed", decided_by="test")
    approved(account)


def approved(account, *roles):
    """As the owner approved the sensitive roles that stand in the account, or these. How that really happens is tested in role_grant_acceptance."""
    from egid_core import role_grants

    for role in roles or sorted(role_grants.held(account)):
        role_grants.store(account, role, role_grants.CONFIRMED, "test", decided_by="test", decided_on=now_datetime())


def one_owner(case, account):
    """For a unit test: the account is the owner of the site until the test is over."""
    import frappe

    keep_file(case)
    caller = frappe.session.user
    frappe.set_user("Administrator")
    seated(account)
    frappe.set_user(caller)


def keep_file(case):
    """A unit test is taken back in the database. The file on the server is put back here."""
    import os

    import frappe

    path = frappe.get_site_path(owner_identity.FILE)
    whole = open(path).read() if os.path.exists(path) else None

    def back():
        if whole is None:
            if os.path.exists(path):
                os.remove(path)
        else:
            with open(path, "w") as file:
                file.write(whole)
        owner_identity.forget()

    owner_identity.ensure_file()
    case.addCleanup(back)

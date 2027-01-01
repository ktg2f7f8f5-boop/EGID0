"""bench --site <site> egid-owner-recovery. Passwords are asked for and never stand in the command, where the history of the shell would keep them."""
import json

import click
import frappe
from frappe.commands import get_site, pass_context

from egid_core import conflicts

conflicts.own_connections()  # every bench program loads this file before it connects


@click.command("egid-owner-recovery")
@click.argument("action", type=click.Choice(["check", "candidates", "confirm", "restore", "revoke"]))
@click.option("--account", help="The account that is, or becomes, the owner.")
@click.option("--operator", help="Your own administrator account on this site.")
@click.option("--reason", help="What happened. It is kept in the governance log.")
@click.option("--second", help="The owner who stands now, or another administrator, who signs here too.")
@click.option("--alone", help="Why nobody else can sign. A restore only, or a confirm on a site where nobody else could sign.")
@click.option("--seat", help="With confirm: the confirmation from the list of candidates.")
@click.option("--set-password", is_flag=True, help="The holder types a new password.")
@click.option("--reset-two-step", is_flag=True, help="With restore: the phone is lost. The next sign-in sets up the second step again.")
@click.option("--without-backup", help="Why no backup can be taken. For a restore with a second person only.")
@pass_context
def owner_recovery(context, action, account=None, operator=None, reason=None, second=None, alone=None, seat=None, set_password=False, reset_two_step=False, without_backup=None):
    """Name the one owner of the site, or bring a locked-out one back. See docs/security/OWNER_RECOVERY.md

    check and candidates only look. They change nothing."""
    from egid_core import owner_identity as identity
    from egid_core import owner_recovery as recovery

    frappe.init(site=get_site(context))
    frappe.connect()
    try:
        if action == "candidates":
            return click.echo(json.dumps({"owner": identity.owner(), "waiting": identity.candidates()}, indent=1, default=str))
        account = account or (identity.owner() if action == "check" else None)
        if action == "check":
            return click.echo(json.dumps({"owner": identity.owner(), "owner_can_decide": identity.owner_ready(), "account": account, "state": account and recovery.snapshot(account), "file_on_the_server_reads_well": identity.anchor()["generations"] is not None,
                                          "others_with_the_role_who_get_nothing_by_it": len(identity.others_with_the_role()), "recovery_records_changed_behind_the_application": recovery.broken_records()}, indent=1, default=str))
        if not account or not operator or not reason or (action == "confirm") != bool(seat):
            raise click.UsageError("--account, --operator and --reason are needed, and --seat with confirm.")
        ask = lambda text, **more: click.prompt(text, hide_input=True, err=True, **more)
        signed = ask(f"Password of {operator}")
        also = ask(f"Password of {second}") if second else None
        new = ask(f"New password, typed by the holder of {account}", confirmation_prompt=True) if set_password else None
        done = recovery.recover(action, account, operator, signed, reason, second=second, second_password=also, alone=alone, new_password=new, without_backup=without_backup, reset_two_step=reset_two_step, seat=seat)
        click.echo(json.dumps(done, indent=1, default=str))
    except recovery.Refused as why:
        raise click.ClickException(f"Refused, and recorded: {why}") from None
    finally:
        frappe.destroy()


commands = [owner_recovery]

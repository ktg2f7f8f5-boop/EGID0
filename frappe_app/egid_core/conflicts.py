"""Two people change the same thing in the same moment, and the database lets one of them win.

The other one gets error 1213 (a deadlock), or 1020 (the record changed since this request first looked) on a connection with `innodb_snapshot_isolation = ON`, which is how
MariaDB 11.8 starts. MariaDB has then already undone everything the loser wrote, and the next statement begins something new. So code that swallows the error and goes on
would store the second half of a step without the first. Here the loser stops for good:
  - after such an error the connection only reads, until a full rollback. A write, a savepoint or a commit raises the error again, whoever swallowed it before;
  - the answer is 409 with a plain sentence, not "HTTP 500";
  - if the step was about money, the refusal is recorded after the rollback, by the connection of its own that all refusals use. The record never decides anything:
    if it cannot be written, the step is refused all the same;
  - a job that lost while it wrote about money is not run again by itself. Somebody has to look first;
  - what runs after a commit is not part of the step any more. If one piece of it loses, only that piece is undone, and the ones behind it still run: they end
    sessions and raise the number of a confirmation.
A lock that nobody let go in time (1205) undoes one statement only. A step about money that meets it stops for good like the others, whoever swallows the error: a step
that has written about money at once, and any other one as soon as it is about to write about money. Any other request that meets it is undone whole and gets the same answer, unless its code expects that error and goes on.
"""
import re
import threading
from functools import wraps

import frappe
from frappe import _
from frappe.database.database import Database
from frappe.database.utils import get_query_type
from frappe.utils import CallbackManager

READS = {"select", "show", "explain", "describe", "desc", "with", "analyze", "rollback", "start"}
TABLE = re.compile(r"\btab([A-Z][A-Za-z ]*[A-Za-z])")
stopped = threading.local()  # what the job of this thread lost. frappe.local does not live as long


class SameMoment(frappe.QueryDeadlockError):
    http_status_code = 409


def _money(query):
    from egid_core.refusals import MONEY

    return next((name for name in TABLE.findall(query) if name in MONEY), None)


def sql(run):
    def asks(self, query, *args, **kwargs):
        kind = get_query_type(str(query)) if kwargs.get("run", True) else "select"
        if lost := getattr(self, "egid_lost", None):
            if kind not in READS:
                raise SameMoment(lost)
        elif kind not in READS and not getattr(self, "egid_money", None):
            self.egid_money = _money(str(query)[:300])  # what this transaction is about, should it be lost later
            if self.egid_money and (held := getattr(self, "egid_held", None)):
                self.egid_lost = held  # somebody swallowed it further up, and what was missing there is missing here
                raise SameMoment(held)
        try:
            return run(self, query, *args, **kwargs)
        except SameMoment:
            raise
        except frappe.QueryDeadlockError as error:
            self.egid_money = getattr(self, "egid_money", None) or _money(str(query))
            self.egid_lost = f"somebody else changed the same in the same moment, and everything of this step was undone: {error}"
            raise SameMoment(self.egid_lost) from error
        except frappe.QueryTimeoutError as error:
            self.egid_held = f"somebody else held the same for too long, and everything of this step was undone: {error}"
            if money := getattr(self, "egid_money", None) or _money(str(query)):
                self.egid_money, self.egid_lost = money, self.egid_held
            raise
    return asks


def commit(run):
    def stores(self, **kwargs):
        if (lost := getattr(self, "egid_lost", None)) and not self._disable_transaction_control:
            self.rollback(**kwargs)
            raise SameMoment(lost)
        run(self, **kwargs)
        self.egid_money = self.egid_held = None
    return stores


def rollback(run):
    def undoes(self, *, save_point=None, chain=False):
        lost, money = getattr(self, "egid_lost", None), getattr(self, "egid_money", None)
        if save_point and lost:
            raise SameMoment(lost)  # the database forgot the savepoint as well
        if save_point or self._disable_transaction_control:
            return run(self, save_point=save_point, chain=chain)
        self.egid_lost = self.egid_money = self.egid_held = None
        kept = [work for work in self.after_commit._functions if any(work is one for one in getattr(self, "egid_waiting", None) or [])]
        run(self, chain=chain)
        self.after_commit._functions.extend(kept)  # Frappe drops them together with the undone work, but they belong to a step that is stored
        if lost:
            _on_record(lost, money, getattr(self, "egid_waiting", None) is None)
    return undoes


def after(run):
    """One by one, so that a piece that lost leaves the connection clean for the next one."""
    def runs(self, callbacks):
        outer = getattr(self, "egid_waiting", None)
        if outer is None:
            self.egid_money = self.egid_held = None  # the step is stored. What a piece behind it is about shows in its own writes
        while len(callbacks):
            one = CallbackManager()
            one.add(callbacks._functions.popleft())
            self.egid_waiting = list(callbacks._functions)
            try:
                run(self, one)
                if getattr(self, "egid_lost", None):
                    self.rollback()
            finally:
                self.egid_waiting = outer
    return runs


def _on_record(lost, money, whole):
    """Nothing here may raise: the refusal stands, with or without its record. `whole`: it was the step itself, and not something behind its commit."""
    from egid_core import refusals

    try:
        if whole:
            frappe.local.egid_same_moment = lost  # the end of the request records it too, if the request was about money and the lost table was not
        if money:
            if getattr(frappe.local, "job", None):
                stopped.job = lost
            refusals.same_moment(lost, money)
    except Exception as error:
        refusals._shout(f"EGID conflict without a record ({type(error).__name__}): {lost}")


def answer(run):
    """Around whatever answers a request, before Frappe stores what it did."""
    def answers(*args, **kwargs):
        try:
            result = run(*args, **kwargs)
            if lost := getattr(frappe.db, "egid_lost", None):
                frappe.local.response = frappe._dict(docs=[])  # it says that all went well
                raise SameMoment(lost)
            return result
        except (frappe.QueryDeadlockError, frappe.QueryTimeoutError) as error:
            error.http_status_code = 409
            frappe.local.egid_same_moment = str(error)
            frappe.local.message_log = []
            frappe.msgprint(_("Somebody else changed the same thing in the same moment. Nothing of your step was stored. Look at the record again before you repeat it."), title=_("Changed in the same moment"), indicator="orange")
            raise
    return answers


def execute_job(run):
    def runs(*args, **kwargs):
        lost, stopped.job = getattr(stopped, "job", None), None
        if kwargs.get("retry") and lost:
            raise SameMoment(f"This job is not run again by itself. {lost}")
        return run(*args, **kwargs)
    return runs


def connect(run):
    def opens(self, *args, **kwargs):
        run(self, *args, **kwargs)
        _own_setting(self)
    return opens


def _own_setting(db):
    """Whatever the server starts with, our own connections run with OFF, see database_setting.py. That this really holds is asked before each step of money."""
    db.egid_set, db.egid_differs = True, None
    if db.db_type != "mariadb":
        return
    try:
        db.sql("set session innodb_snapshot_isolation = OFF")
    except Exception as error:  # a server from before this setting behaves like that anyway
        db.logger.warning(f"innodb_snapshot_isolation is not set: {error}")


def own_connections():
    """commands.py loads this before any `bench` program connects: the workers, the scheduler, the console, a migration."""
    _around("connect", connect)


def _around(name, make):
    old = getattr(Database, name)
    if not getattr(old, "egid", None):
        setattr(Database, name, wraps(old)(make(old)))
        getattr(Database, name).egid = old


def install():
    """Loaded with the guard of the sessions, before every request and job."""
    import frappe.api
    import frappe.handler
    import frappe.utils.background_jobs as jobs
    import frappe.website.serve as website

    from egid_core.owner_identity import _instead

    for name, make in (("connect", connect), ("sql", sql), ("commit", commit), ("rollback", rollback), ("run_after_transaction_callbacks", after)):
        _around(name, make)
    for module, name, make in ((frappe.api, "handle", answer), (frappe.handler, "handle", answer), (website, "get_response", answer), (jobs, "execute_job", execute_job)):
        _instead(module, name, make)
    if getattr(frappe.db, "_conn", None) and not getattr(frappe.db, "egid_set", None):
        # A web server that is no `bench` program has opened this one before it knew us, and has only looked who asks.
        if getattr(frappe.local, "request", None) and not frappe.db.transaction_writes:
            frappe.db.rollback()  # so that nothing was read yet in the transaction that follows
        _own_setting(frappe.db)

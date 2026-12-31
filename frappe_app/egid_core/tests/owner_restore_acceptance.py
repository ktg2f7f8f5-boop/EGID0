"""The database comes back on another site, and the owner with it, but only with the key of the site and the file of the owner. A real backup and a real restore, synthetic data only.

Run with: EGID_DB_ROOT_PASSWORD=... bench --site <site> execute egid_core.tests.owner_restore_acceptance.run    (disposable sites only)
It makes one site of its own and takes it away again. Both sites are on one machine: a second server is not tested here.
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

import frappe
import requests
from frappe.utils.password import set_encrypted_password

from egid_core import owner_identity, owner_secrets
from egid_core.tests.diagnostics import stopped
from egid_core.tests.owner_role_acceptance import OwnerRole
from egid_core.tests.takeover_acceptance import DECIDE

PORT = 8057
RELEASE = "EGID Payment Release"
LOOK = """import json, sys, frappe
frappe.init(sys.argv[1], sites_path='.'); frappe.connect()
from frappe.utils.password import get_decrypted_password
from egid_core import owner_identity as o
from egid_core.money_seats import SEAT
def proof():
    try: return get_decrypted_password('System Settings', 'System Settings', 'egid_restore_proof')
    except Exception: return None
seats = [frappe.get_doc(SEAT, name) for name in frappe.get_all(SEAT, {'status': 'Confirmed'}, pluck='name', order_by='name')]
print('LOOK' + json.dumps({'owner': o.owner(), 'ready': bool(o.owner_ready()), 'seats': [seat.name for seat in seats if o.bound(seat)], 'proof': proof(), 'accounts': frappe.db.count('User'), 'log': frappe.db.count('EGID Governance Log')}))
"""


class OwnerRestore(OwnerRole):
    def words(self, *command, given=None):
        return subprocess.run(command, cwd=self.bench, input=given, capture_output=True, text=True, timeout=600, env={**os.environ, "PYTHONWARNINGS": "ignore"}, start_new_session=True)

    def look(self, site):
        done = subprocess.run([sys.executable, "-c", LOOK, site], cwd=self.bench + "/sites", capture_output=True, text=True, timeout=120, env={**os.environ, "PYTHONWARNINGS": "ignore"})
        lines = [line for line in done.stdout.splitlines() if line.startswith("LOOK")]
        if not lines:
            raise stopped("the site does not answer", said=done.stderr)
        return json.loads(lines[0][4:])

    def secrets(self, action, site, file, passphrase):
        return self.words(sys.executable, owner_secrets.__file__, action, f"sites/{site}", file, given=f"{passphrase}\n" * 2)

    def drill(self):
        self.bench, self.folder, source = frappe.utils.get_bench_path(), tempfile.mkdtemp(), frappe.local.site
        self.copy, web = f"restored-{frappe.generate_hash(length=8)}.local", None
        phrase, key = frappe.generate_hash(length=40), frappe.conf.encryption_key
        try:
            owner, release = self.owner(), self.waiting()
            proof = frappe.generate_hash(length=20)
            set_encrypted_password("System Settings", "System Settings", proof, "egid_restore_proof")
            frappe.db.commit()
            before = self.look(source)
            self.check("scene: the owner stands, and the secret opens", (owner, True, proof), (before["owner"], before["ready"], before["proof"]))

            # -- two copies, kept apart
            done = self.words("bench", "--site", source, "backup", "--backup-path", self.folder)
            dump = glob.glob(self.folder + "/*-database.sql.gz")
            self.check("the database is copied", (0, 1), (done.returncode, len(dump)), done.stderr[-300:])
            self.check("the ordinary backup does not hold the file of the owner", [], [name for name in os.listdir(self.folder) if "identity" in name])
            held = os.path.join(self.folder, "owner.egid")
            done = self.secrets("save", source, held, phrase)
            self.check("the key and the file of the owner are saved, encrypted", (0, 0o600), (done.returncode, os.path.exists(held) and os.stat(held).st_mode & 0o777), done.stderr[-300:])
            with open(held, "rb") as file:
                sealed = file.read()
            self.check("neither the key nor the owner can be read in it", (False, False), (key.encode() in sealed, owner.encode() in sealed))
            self.check("and none of it is printed", False, any(word in done.stdout + done.stderr for word in (key, owner, phrase)))
            self.check("an older copy is not overwritten", True, self.secrets("save", source, held, phrase).returncode != 0)
            inside = f"sites/{source}/private/backups/owner.egid"
            self.check("it is not put beside the backups", (True, False), (self.secrets("save", source, inside, phrase).returncode != 0, os.path.exists(os.path.join(self.bench, inside))))

            # -- another site from the copy of the database alone
            done = self.words("bench", "new-site", self.copy, "--source-sql", dump[0], "--db-root-password", os.environ["EGID_DB_ROOT_PASSWORD"], "--admin-password", frappe.generate_hash(length=20), "--mariadb-user-host-login-scope", "%")
            self.check("the database comes back on another site", 0, done.returncode, (done.stdout + done.stderr)[-400:])
            alone = self.look(self.copy)
            self.check("without the two: everything is there, nobody is the owner, no confirmation counts and no secret opens", (before["accounts"], None, False, [], None), tuple(alone[what] for what in ("accounts", "owner", "ready", "seats", "proof")))
            here, there = os.path.join(self.bench, "sites", source), os.path.join(self.bench, "sites", self.copy)
            shutil.copyfile(os.path.join(here, "egid_identity.json"), os.path.join(there, "egid_identity.json"))
            half = self.look(self.copy)
            self.check("with the file of the owner and another key: still nobody decides", (False, [], None), (half["ready"], half["seats"], half["proof"]))
            os.remove(os.path.join(there, "egid_identity.json"))
            config = os.path.join(there, "site_config.json")
            with open(config, encoding="utf-8") as file:
                fresh = file.read()
            with open(config, "w", encoding="utf-8") as file:
                json.dump({**json.loads(fresh), "encryption_key": key}, file)
            half = self.look(self.copy)
            self.check("with the key alone: the secret opens, and still nobody is the owner", (None, False, [], proof), (half["owner"], half["ready"], half["seats"], half["proof"]))
            with open(config, "w", encoding="utf-8") as file:
                file.write(fresh)

            # -- the two come back
            changed = os.path.join(self.folder, "changed.egid")
            with open(changed, "wb") as file:
                file.write(sealed[:-9] + bytes([sealed[-9] ^ 1]) + sealed[-8:])
            self.check("a copy that somebody changed does not open", (True, False), (self.secrets("restore", self.copy, changed, phrase).returncode != 0, os.path.exists(os.path.join(there, "egid_identity.json"))))
            done = self.secrets("restore", self.copy, held, "wrong " + phrase)
            with open(config, encoding="utf-8") as file:
                self.check("a wrong passphrase changes nothing", (True, True, False), (done.returncode != 0, file.read() == fresh, os.path.exists(os.path.join(there, "egid_identity.json"))))
            done = self.secrets("restore", self.copy, held, phrase)
            self.check("the right one brings both back, for the account of the server only", (0, 0o600, 0o600), (done.returncode, *(os.stat(os.path.join(there, name)).st_mode & 0o777 for name in ("site_config.json", "egid_identity.json"))), done.stderr[-300:])
            self.words("bench", "--site", self.copy, "clear-cache")
            after = self.look(self.copy)
            self.check("the same owner, the same confirmations and the same secret as before", [before[what] for what in ("owner", "ready", "seats", "proof")], [after[what] for what in ("owner", "ready", "seats", "proof")])
            done = self.words("bench", "--site", self.copy, "egid-owner-recovery", "check")
            said = json.loads(done.stdout[done.stdout.index("{"):]) if done.returncode == 0 else {}
            self.check("the command on the server says the same", (owner, True, []), (said.get("owner"), said.get("owner_can_decide"), said.get("recovery_records_changed_behind_the_application")), done.stderr[-300:])

            # -- and the owner works there
            with open(os.path.join(self.folder, "web.log"), "wb") as log:
                web = subprocess.Popen(["bench", "--site", self.copy, "serve", "--port", str(PORT), "--noreload"], cwd=self.bench, stdout=log, stderr=log, start_new_session=True)
            base = f"http://127.0.0.1:{PORT}"
            for _second in range(60):
                try:
                    if requests.get(base + "/api/method/ping", timeout=5).ok:
                        break
                except requests.RequestException:
                    time.sleep(1)
            self.check("a wrong password of the owner is refused there", 401, requests.post(base + "/api/method/login", data={"usr": owner, "pwd": "wrong"}, timeout=60).status_code)
            person = requests.Session()
            self.check("the owner signs in there with the password from before", 200, person.post(base + "/api/method/login", data={"usr": owner, "pwd": self.password}, timeout=60).status_code)
            person.headers["X-Frappe-CSRF-Token"] = self.token(person, base)
            answer = person.post(f"{base}/api/method/{DECIDE}", json={"name": release, "decision": "Approved", "note": "checked"}, timeout=60)
            stored = person.get(f"{base}/api/resource/{RELEASE}/{release}", timeout=60)
            self.check("and approves the payment that waited", (200, "Approved"), (answer.status_code, stored.json()["data"]["status"] if stored.ok else stored.status_code), answer.text[:300])
            frappe.db.rollback()
            self.check("the site from which the copy came is untouched", ("Awaiting Owner", owner), (frappe.db.get_value(RELEASE, release, "status"), (owner_identity.forget(), owner_identity.owner())[1]))
        finally:
            if web:
                import signal

                os.killpg(web.pid, signal.SIGTERM)  # the server that this test started, and nothing else
            if os.path.isdir(os.path.join(self.bench, "sites", self.copy)):
                self.words("bench", "drop-site", self.copy, "--db-root-password", os.environ["EGID_DB_ROOT_PASSWORD"], "--no-backup", "--force", "--archived-sites-path", self.folder)
            shutil.rmtree(self.folder)

    @staticmethod
    def token(person, base):
        import re

        found = re.search(r'csrf_token\s*=\s*"([^"]+)"', person.get(base + "/desk", timeout=60).text)
        return found[1] if found else ""


def run():
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("Attacks run on disposable test sites only.")
    if not os.environ.get("EGID_DB_ROOT_PASSWORD"):
        raise SystemExit("EGID_DB_ROOT_PASSWORD is not set, so no second site can be made. This is not a pass.")
    frappe.local.conf.throttle_user_limit = 100000  # synthetic accounts, in this process only
    suite = OwnerRestore()
    suite.prepare()
    try:
        suite.drill()
    finally:
        suite.as_before()
    print(f"owner restore checks {suite.count} failed {len(suite.open)}")
    if suite.open:
        raise SystemExit("Open: " + ", ".join(suite.open))
    return "PASS"

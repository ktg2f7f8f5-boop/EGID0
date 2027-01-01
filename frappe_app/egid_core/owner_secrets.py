"""The two things that `bench backup` leaves out and without which nobody is the owner after a restore: the key of the site, and egid_identity.json.

  env/bin/python apps/egid_core/egid_core/owner_secrets.py save    sites/<site> /media/keys/<site>.egid
  env/bin/python apps/egid_core/egid_core/owner_secrets.py restore sites/<site> /media/keys/<site>.egid

It asks for a passphrase and encrypts with it (scrypt, then Fernet: AES with a check that nothing was changed). Keep the file apart from the copy of the database, and the passphrase apart from both.
See docs/OPERATIONS_RUNBOOK.md. It needs no database and no running site. Nothing secret is printed, and nothing is written unencrypted outside the folder of the site.
"""
import base64
import getpass
import json
import os
import sys
import time

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

IDENTITY, CONFIG = "egid_identity.json", "site_config.json"
SHORTEST = 15
COST = {"n": 2**17, "r": 8, "p": 1}


def _passphrase(again=False):
    phrase = getpass.getpass("Passphrase: ")
    if again and (len(phrase) < SHORTEST or getpass.getpass("The same once more: ") != phrase):
        sys.exit(f"At least {SHORTEST} characters, twice the same. Nothing was written.")
    return phrase


def _lock(phrase, salt, cost):
    return Fernet(base64.urlsafe_b64encode(Scrypt(salt=salt, length=32, **cost).derive(phrase.encode())))


def _closed(held, phrase):
    salt = os.urandom(16)
    return json.dumps({"scrypt": COST, "salt": base64.b64encode(salt).decode(), "fernet": _lock(phrase, salt, COST).encrypt(json.dumps(held).encode()).decode()}).encode()


def _open(path, phrase):
    try:
        kept = _read(path)
        return json.loads(_lock(phrase, base64.b64decode(kept["salt"]), {name: int(kept["scrypt"][name]) for name in COST}).decrypt(kept["fernet"].encode()))
    except (InvalidToken, KeyError, TypeError, ValueError):
        sys.exit("Another passphrase, or the file was changed. Nothing was done.")


def _read(path):
    with open(path, encoding="utf-8") as file:
        return json.load(file)


def _write(path, data):
    """Whole or not at all, and for the account of the server only."""
    fresh = f"{path}.{os.getpid()}"
    with open(os.open(fresh, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
    os.replace(fresh, path)


def _whole(held):
    identity = held.get("identity") if isinstance(held, dict) else None
    return isinstance(identity, dict) and "owner" in identity and isinstance(identity.get("generations"), dict) and bool(held.get("encryption_key"))


def save(site, target):
    if os.path.exists(target):
        sys.exit("This file is there already. Choose another name, an older copy is never overwritten.")
    if os.path.realpath(target).startswith(os.path.realpath(os.path.join(site, "..")) + os.sep):
        sys.exit("Not inside the folder of the sites. This file is kept apart from the backups.")
    held = {"made": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "site": os.path.basename(os.path.normpath(site)), "encryption_key": _read(os.path.join(site, CONFIG)).get("encryption_key"), "identity": _read(os.path.join(site, IDENTITY))}
    if not _whole(held):
        sys.exit("The key of the site or the file of the owner is not whole. Nothing was written.")
    phrase = _passphrase(again=True)
    _write(target, _closed(held, phrase))
    if _open(target, phrase) != held:  # read once more, as a restore would
        sys.exit("The file does not open to the same contents. Do not rely on it.")
    print("Saved, encrypted and read back:", target)


def restore(site, source):
    held = _open(source, _passphrase())
    if not _whole(held):
        sys.exit("This file does not hold a key and an owner. Nothing was changed.")
    config, identity = os.path.join(site, CONFIG), os.path.join(site, IDENTITY)
    settings = _read(config)
    for path in (config, identity):  # what stood there is put aside, never deleted
        if os.path.exists(path):
            with open(path, "rb") as file:
                _write(f"{path}.before-{int(time.time())}", file.read())
    _write(config, json.dumps({**settings, "encryption_key": held["encryption_key"]}, indent=1).encode())
    _write(identity, json.dumps(held["identity"], indent=1, sort_keys=True).encode())
    print("Restored, made", held["made"], "from", held["site"] + ". Now: bench --site <site> clear-cache, restart, and egid-owner-recovery check")


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] not in ("save", "restore"):
        sys.exit(__doc__)
    {"save": save, "restore": restore}[sys.argv[1]](sys.argv[2], sys.argv[3])

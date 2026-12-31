"""What a check of an acceptance suite says. The log of a public run is read by everybody, so it gets the name of the check and nothing that was answered.

Whoever runs a suite on an own machine names a private folder, and there each failed check stands with all its details:
  EGID_PRIVATE_DIAGNOSTICS=/home/me/private bench --site <site> execute egid_core.tests.<suite>.run
On GitHub the folder is not named. Then nothing is kept, and the public log says so. The file is for the account that runs the suite only, and never a part of the evidence that is published.
"""
import json
import os

import frappe

FOLDER = "EGID_PRIVATE_DIAGNOSTICS"


def told(passed, label, wanted, got, why=""):
    """The one line for the public log, and the details of a failure for the private file."""
    print("ok  " if passed else "OPEN", label, "" if passed else keep(label, wanted, got, why), flush=True)
    return passed


def note(label, **details):
    """Something worth reading later that is no check. It goes to the private file only."""
    _write({"note": label, **details})


def stopped(what, **details):
    """The error to raise when a suite cannot go on. The public log gets the first words only."""
    _write({"stopped": what, **details})
    return AssertionError(what)


def keep(label, wanted, got, why=""):
    number = _write({"check": label, "wanted": wanted, "got": got, "why": why})
    return f"(details: line {number} of the private file)" if number else f"(details are kept only where {FOLDER} is set)"


def _private(folder):
    """Not in the code, which is published, and not under a site, whose files the web server gives out."""
    place = os.path.realpath(folder) + os.sep
    bench = os.path.realpath(frappe.utils.get_bench_path()) + os.sep
    if place.startswith(bench) or os.environ.get("GITHUB_ACTIONS"):
        raise SystemExit(f"{FOLDER} names a place that is not private. Choose a folder outside the bench, and none on GitHub.")
    os.makedirs(place, mode=0o700, exist_ok=True)
    return place


def _write(row):
    if not os.environ.get(FOLDER):
        return 0
    path = os.path.join(_private(os.environ[FOLDER]), f"{frappe.local.site}-{os.getpid()}.jsonl")
    with open(os.open(path, os.O_RDWR | os.O_APPEND | os.O_CREAT, 0o600), "a+", encoding="utf-8") as file:
        file.write(json.dumps({"at": str(frappe.utils.now_datetime()), **row}, default=str, ensure_ascii=False) + "\n")
        file.flush()
        file.seek(0)
        return sum(1 for _line in file)

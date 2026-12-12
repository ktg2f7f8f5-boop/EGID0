#!/usr/bin/env python3
"""Assemble the nested EGID Frappe source into a standalone Bench app folder."""
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "frappe_app"
OUTPUT = ROOT / "frappe_app_dist"
PACKAGE = SOURCE / "egid_core"

REQUIRED = [
    PACKAGE / "__init__.py",
    PACKAGE / "hooks.py",
    PACKAGE / "modules.txt",
    PACKAGE / "api.py",
    SOURCE / "setup.py",
    SOURCE / "MANIFEST.in",
]

missing = [str(path.relative_to(ROOT)) for path in REQUIRED if not path.is_file()]
if missing:
    raise SystemExit("Cannot package EGID Core; missing: " + ", ".join(missing))

if OUTPUT.exists():
    shutil.rmtree(OUTPUT)
OUTPUT.mkdir(parents=True)
shutil.copytree(PACKAGE, OUTPUT / "egid_core")
for name in ("setup.py", "MANIFEST.in", "README.md", "TESTING.md"):
    source = SOURCE / name
    if source.exists():
        shutil.copy2(source, OUTPUT / name)

# Compile every Python source file and parse every DocType JSON before packaging.
python_files = list((OUTPUT / "egid_core").rglob("*.py"))
json_files = list((OUTPUT / "egid_core").rglob("*.json"))
for path in python_files:
    compile(path.read_text(encoding="utf-8"), str(path), "exec")
for path in json_files:
    import json
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("doctype") == "DocType":
        fieldnames = [field.get("fieldname") for field in data.get("fields", [])]
        if len(fieldnames) != len(set(fieldnames)):
            raise SystemExit(f"Duplicate DocType fieldname: {path}")

print(f"Packaged standalone EGID Core app: {len(python_files)} Python files, {len(json_files)} JSON files.")
print(f"Output: {OUTPUT}")

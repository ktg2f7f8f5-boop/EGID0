"""Verified SQLite backup utility for EGID's private runtime audit database.

Production backups must target a separately mounted, access-controlled backup volume.
The tool never uploads data or deletes older snapshots.
"""
import argparse
import hashlib
import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create_backup(source_path: str, backup_dir: str, allow_same_device: bool = False):
    source = Path(source_path).expanduser().resolve()
    destination = Path(backup_dir).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError("Runtime database file does not exist.")
    destination.mkdir(parents=True, exist_ok=True)
    if not destination.is_dir():
        raise NotADirectoryError("Backup destination is not a directory.")
    if not allow_same_device and os.stat(source).st_dev == os.stat(destination).st_dev:
        raise RuntimeError(
            "Backup destination is on the same filesystem as the source database. "
            "Mount a separate private backup volume; local testing may explicitly allow this."
        )

    created = datetime.now(timezone.utc)
    stamp = created.strftime("%Y%m%dT%H%M%SZ")
    backup_name = f"egid-runtime-{stamp}-{uuid.uuid4().hex[:8]}.sqlite3"
    final_path = destination / backup_name
    temp_path = destination / (backup_name + ".partial")
    manifest_path = destination / (backup_name + ".manifest.json")
    temp_manifest = destination / (backup_name + ".manifest.json.partial")

    try:
        source_db = sqlite3.connect(str(source), timeout=30)
        backup_db = sqlite3.connect(temp_path, timeout=30)
        try:
            source_db.backup(backup_db, pages=256, sleep=0.05)
            check = backup_db.execute("PRAGMA integrity_check").fetchone()[0]
            if check != "ok":
                raise RuntimeError("Backup integrity check failed.")
            schema_version = backup_db.execute("PRAGMA user_version").fetchone()[0]
            backup_db.commit()
        finally:
            backup_db.close()
            source_db.close()
        os.chmod(temp_path, 0o600)
        with temp_path.open("rb+") as stream:
            os.fsync(stream.fileno())
        os.replace(temp_path, final_path)
        manifest = {
            "backup_file": backup_name,
            "created_at_utc": created.isoformat(),
            "sha256": _sha256(final_path),
            "size_bytes": final_path.stat().st_size,
            "integrity_check": "ok",
            "sqlite_user_version": schema_version,
            "source_database_name": source.name,
            "restore_tested": False,
            "notes": "Snapshot verified with SQLite integrity_check; restore drill must be performed separately.",
        }
        with temp_manifest.open("w", encoding="utf-8") as stream:
            json.dump(manifest, stream, ensure_ascii=False, sort_keys=True, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temp_manifest, 0o600)
        os.replace(temp_manifest, manifest_path)
        directory_fd = os.open(destination, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        return {"backup_path": str(final_path), "manifest_path": str(manifest_path), **manifest}
    finally:
        for partial in (temp_path, temp_manifest):
            try:
                partial.unlink()
            except FileNotFoundError:
                pass


def main():
    parser = argparse.ArgumentParser(description="Create and verify an EGID runtime SQLite snapshot.")
    parser.add_argument("--source", default=os.getenv("EGID_AGENT_AUDIT_DB", "/data/egid0-agent-audit.sqlite3"))
    parser.add_argument("--destination", default=os.getenv("EGID_AUDIT_BACKUP_DIR", ""))
    parser.add_argument("--allow-same-device", action="store_true",
                        help="Development/testing only; production backups must use a separate volume.")
    args = parser.parse_args()
    if not args.destination:
        parser.error("Set EGID_AUDIT_BACKUP_DIR or pass --destination to a separately mounted backup volume.")
    result = create_backup(args.source, args.destination, args.allow_same_device)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

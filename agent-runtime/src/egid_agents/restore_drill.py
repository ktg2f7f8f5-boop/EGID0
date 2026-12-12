"""Isolated, non-destructive SQLite backup restore verification.

This command never overwrites an existing database and never changes the source
backup or its manifest. Use a disposable isolated target for restore drills.
"""
import argparse
import hashlib
import json
import os
import sqlite3
from pathlib import Path
import tempfile


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_restore(backup_path: str, manifest_path: str, target_path: str):
    backup = Path(backup_path).expanduser().resolve()
    manifest_file = Path(manifest_path).expanduser().resolve()
    target = Path(target_path).expanduser().resolve()
    if not backup.is_file() or not manifest_file.is_file():
        raise FileNotFoundError("Backup file and manifest must both exist.")
    if target.exists():
        raise FileExistsError("Restore target already exists; refusing to overwrite.")
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    actual_hash = sha256_file(backup)
    if manifest.get("backup_file") != backup.name or manifest.get("sha256") != actual_hash:
        raise ValueError("Backup manifest filename or SHA-256 does not match the backup.")
    if manifest.get("integrity_check") != "ok":
        raise ValueError("Backup manifest does not record a successful integrity check.")

    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=target.name + ".", suffix=".restore-partial",
                                     dir=str(target.parent))
    os.close(fd)
    temp_path = Path(temp_name)
    try:
        source_db = sqlite3.connect(str(backup), timeout=30)
        target_db = sqlite3.connect(str(temp_path), timeout=30)
        try:
            source_db.backup(target_db, pages=256, sleep=0.05)
            integrity = target_db.execute("PRAGMA integrity_check").fetchone()[0]
            if integrity != "ok":
                raise RuntimeError("Restored database integrity check failed.")
            table_count = target_db.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchone()[0]
            target_db.commit()
        finally:
            target_db.close()
            source_db.close()
        os.chmod(temp_path, 0o600)
        with temp_path.open("rb+") as stream:
            os.fsync(stream.fileno())
        # Exclusive promotion: target must remain absent.
        if target.exists():
            raise FileExistsError("Restore target appeared during the drill; refusing to overwrite.")
        os.link(temp_path, target)
        temp_path.unlink()
        return {
            "restore_path": str(target),
            "source_backup": backup.name,
            "source_sha256": actual_hash,
            "integrity_check": integrity,
            "user_table_count": table_count,
            "restore_drill_passed": True,
            "production_restore_authorized": False,
            "note": "Isolated restore verification only; no production database was changed.",
        }
    finally:
        try:
            temp_path.unlink()
        except FileNotFoundError:
            pass


def main():
    parser = argparse.ArgumentParser(description="Verify an EGID SQLite backup in an isolated target.")
    parser.add_argument("--backup", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--target", required=True,
                        help="New disposable target path; existing files are never overwritten.")
    args = parser.parse_args()
    print(json.dumps(verify_restore(args.backup, args.manifest, args.target),
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

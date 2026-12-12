"""Verified offline SQLite backup tests."""
import hashlib
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

from egid_agents.backup import create_backup


class RuntimeBackupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "runtime.sqlite3"
        self.destination = self.root / "separate-backups"
        with sqlite3.connect(self.source) as db:
            db.execute("CREATE TABLE sample_evidence (id INTEGER PRIMARY KEY, value TEXT NOT NULL)")
            db.execute("INSERT INTO sample_evidence(value) VALUES('preserved audit evidence')")

    def tearDown(self):
        self.temp.cleanup()

    def test_backup_is_integrity_checked_checksummed_and_manifested(self):
        result = create_backup(str(self.source), str(self.destination), allow_same_device=True)
        backup = Path(result["backup_path"])
        manifest_path = Path(result["manifest_path"])
        self.assertTrue(backup.is_file())
        self.assertTrue(manifest_path.is_file())
        self.assertEqual(result["integrity_check"], "ok")
        self.assertFalse(result["restore_tested"])
        self.assertEqual(result["sha256"], hashlib.sha256(backup.read_bytes()).hexdigest())
        with sqlite3.connect(backup) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(db.execute("SELECT value FROM sample_evidence").fetchone()[0],
                             "preserved audit evidence")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest["sha256"], result["sha256"])
        self.assertEqual(os.stat(backup).st_mode & 0o777, 0o600)

    def test_backup_refuses_same_filesystem_without_explicit_override(self):
        if os.stat(self.source).st_dev != os.stat(self.root).st_dev:
            self.skipTest("Temporary source and destination are on different devices.")
        with self.assertRaisesRegex(RuntimeError, "same filesystem"):
            create_backup(str(self.source), str(self.destination))

    def test_backup_refuses_missing_source(self):
        with self.assertRaises(FileNotFoundError):
            create_backup(str(self.root / "missing.sqlite3"),
                          str(self.destination), allow_same_device=True)


if __name__ == "__main__":
    unittest.main()

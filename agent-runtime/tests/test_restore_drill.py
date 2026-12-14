"""Isolated backup restore-drill tests."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from egid_agents.backup import create_backup
from egid_agents.restore_drill import verify_restore


class RestoreDrillTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "runtime.sqlite3"
        with sqlite3.connect(self.source) as db:
            db.execute("CREATE TABLE evidence (id INTEGER PRIMARY KEY, value TEXT NOT NULL)")
            db.execute("INSERT INTO evidence(value) VALUES ('audit-row-001')")
            db.execute("INSERT INTO evidence(value) VALUES ('audit-row-002')")
        result = create_backup(str(self.source), str(self.root / "backups"),
                               allow_same_device=True)
        self.backup = Path(result["backup_path"])
        self.manifest = Path(result["manifest_path"])
        self.target = self.root / "isolated-restore" / "restored.sqlite3"

    def tearDown(self):
        self.temp.cleanup()

    def test_restore_drill_recreates_data_and_preserves_source_manifest(self):
        before = json.loads(self.manifest.read_text(encoding="utf-8"))
        result = verify_restore(str(self.backup), str(self.manifest), str(self.target))
        self.assertTrue(result["restore_drill_passed"])
        self.assertFalse(result["production_restore_authorized"])
        self.assertEqual(result["integrity_check"], "ok")
        with sqlite3.connect(self.target) as db:
            rows = db.execute("SELECT value FROM evidence ORDER BY id").fetchall()
        self.assertEqual(rows, [("audit-row-001",), ("audit-row-002",)])
        after = json.loads(self.manifest.read_text(encoding="utf-8"))
        self.assertEqual(before, after)
        self.assertFalse(after["restore_tested"])

    def test_restore_refuses_existing_target(self):
        self.target.parent.mkdir(parents=True)
        self.target.write_text("do-not-overwrite", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            verify_restore(str(self.backup), str(self.manifest), str(self.target))
        self.assertEqual(self.target.read_text(encoding="utf-8"), "do-not-overwrite")

    def test_restore_rejects_manifest_checksum_mismatch(self):
        data = json.loads(self.manifest.read_text(encoding="utf-8"))
        data["sha256"] = "0" * 64
        self.manifest.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            verify_restore(str(self.backup), str(self.manifest), str(self.target))
        self.assertFalse(self.target.exists())


if __name__ == "__main__":
    unittest.main()

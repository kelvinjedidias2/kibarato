import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from desktop.storage import LocalERP
from desktop.tests import FakeAPI
from .backup import BackupError, Postgres, manifest_path, sqlite_backup, sqlite_restore, verify, sqlite_check


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.source=self.root/"local.sqlite3"
        self.db=LocalERP(self.source)
        self.api=FakeAPI()
        self.db.synchronize(self.api)
        self.db.record({1:2},"cash",3000,2460)
        self.archive=self.root/"backup.sqlite3"

    def test_backup_restore_preserves_outbox_and_uuid(self):
        original=self.db.sales()[0]
        info=sqlite_backup(self.source,self.archive)
        self.assertEqual(info["rows"]["sales"],1)
        self.assertEqual(verify(self.archive,"sqlite-erp")["sha256"],info["manifest"]["sha256"])
        dest=self.root/"restored.sqlite3"
        sqlite_restore(self.archive,dest)
        restored=LocalERP(dest)
        self.assertEqual(restored.sales(),self.db.sales())
        self.assertEqual(restored.offers(),self.db.offers())
        self.assertEqual(restored.sales()[0]["id"],original["id"])
        self.assertEqual(restored.synchronize(self.api)["accepted"],1)
        # Restaurar backup anterior e reenviar o mesmo UUID não duplica.
        again=self.root/"again.sqlite3"
        sqlite_restore(self.archive,again)
        LocalERP(again).synchronize(self.api)
        self.assertEqual(len(self.api.committed),1)
        if os.name=="posix":
            self.assertEqual(self.archive.stat().st_mode & 0o777,0o600)

    def test_wal_committed_data_is_copied(self):
        conn=sqlite3.connect(self.source)
        self.addCleanup(conn.close)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("UPDATE offers SET stock=19")
        conn.commit()
        self.assertTrue(Path(str(self.source)+"-wal").exists())
        sqlite_backup(self.source,self.archive)
        self.assertEqual(LocalERP(self.archive).offers()[0]["stock"],19)

    def test_no_overwrite_or_missing_source(self):
        self.archive.write_text("do not touch")
        with self.assertRaises(BackupError):
            sqlite_backup(self.source,self.archive)
        self.assertEqual(self.archive.read_text(),"do not touch")
        missing=self.root/"missing.sqlite3"
        with self.assertRaises(BackupError):
            sqlite_backup(missing,self.root/"new.sqlite3")
        self.assertFalse(missing.exists())
        self.assertFalse((self.root/"new.sqlite3").exists())

    def test_tampered_backup_rejected_before_restore(self):
        sqlite_backup(self.source,self.archive)
        with self.archive.open("ab") as handle:
            handle.write(b"corruption")
        dest=self.root/"restored.sqlite3"
        with self.assertRaises(BackupError):
            sqlite_restore(self.archive,dest)
        self.assertFalse(dest.exists())

    def test_wrong_schema_and_manifest_rejected(self):
        bad=self.root/"not-erp.sqlite3"
        with sqlite3.connect(bad) as conn:
            conn.execute("CREATE TABLE other(id INTEGER)")
        with self.assertRaises(BackupError):
            sqlite_backup(bad,self.archive)
        sqlite_backup(self.source,self.archive)
        with self.assertRaises(BackupError):
            verify(self.archive,"postgres-custom")
        manifest_path(self.archive).unlink()
        with self.assertRaises(BackupError):
            verify(self.archive,"sqlite-erp")

    def test_postgres_restore_requires_verified_archive_and_new_name(self):
        pg=Postgres("test",container="ci")
        with patch.object(pg,"run") as run:
            with self.assertRaises(BackupError):
                pg.restore(self.archive,"newdb")
            run.assert_not_called()
        for value in ("--option","postgresql://host/db","db; DROP"):
            with self.assertRaises(BackupError):
                pg.backup(value,self.archive)


if __name__=="__main__":
    unittest.main()

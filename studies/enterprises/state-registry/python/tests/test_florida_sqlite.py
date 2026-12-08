from contextlib import closing
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from gvmt_registry.states import florida_sqlite as intake


class FloridaSQLiteTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.source = self.root / "projected"
        self.work = self.root / "database"
        for path in (self.source, self.work):
            path.mkdir(mode=0o700)

    def input(self, rows):
        member = "cordata0.txt"
        body = (",".join(intake.FIELDS) + "\n" + rows).encode()
        zipped = gzip.compress(body)
        (self.source / (member + ".csv.gz")).write_bytes(zipped)
        (self.source / (member + ".receipt.json")).write_text(json.dumps({
            "source_family": "quarterly-master", "member": member, "source_sha256": "a" * 64,
            "output_sha256": sha256(zipped).hexdigest(), "projected": len(rows.splitlines()),
        }))
        return self.source, self.work, "a" * 64, {
            "member": member, "rows": len(rows.splitlines()), "csv_sha256": sha256(body).hexdigest(),
        }

    def test_reconciles_and_reuses_private_ledger(self):
        args = self.input("F12000000000,EXAMPLE INC,I,FORP,2025-02-01,7\n")
        with patch.object(intake, "reserve"):
            self.assertEqual(intake.load(args)["rows"], 1)
            self.assertEqual(intake.load(args)["rows"], 1)
        with closing(sqlite3.connect(self.work / "quarterly-part-0.sqlite")) as db:
            first, key, payload = db.execute("SELECT state,entity_key,payload FROM registry_record").fetchone()
            self.assertEqual(first, "FL")
            self.assertEqual(key, "US-FL:registry:F12000000000")
            self.assertEqual(json.loads(payload)["registry_reported_filing_on"], "2025-02-01")
            self.assertNotIn("registry_reported_formation_on", json.loads(payload))

    def test_hash_mismatch_does_not_publish(self):
        args = self.input("F12000000000,EXAMPLE INC,I,FORP,2025-02-01,7\n")
        args[3]["csv_sha256"] = "b" * 64
        with self.assertRaisesRegex(ValueError, "checksum"):
            intake.load(args)
        self.assertFalse(list(self.work.glob("*.sqlite")))

    def test_wrong_partition_or_duplicate_does_not_publish(self):
        for lines, error in (
            ("F12000000001,OTHER INC,I,FORP,,7\n", ValueError),
            ("F12000000000,EXAMPLE INC,A,FORP,,1\nF12000000000,EXAMPLE INC,I,FORP,,2\n", sqlite3.IntegrityError),
        ):
            args = self.input(lines)
            with TemporaryDirectory(dir=self.root) as isolated, patch.object(intake, "reserve"):
                work = Path(isolated)
                with self.assertRaises(error):
                    intake.load((args[0], work, args[2], args[3]))
                self.assertFalse(list(work.glob("*.sqlite")))

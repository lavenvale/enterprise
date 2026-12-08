import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

project_root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("projected_socrata", project_root / "tools" / "projected_socrata.py")
assert spec is not None and spec.loader is not None
projected_socrata = importlib.util.module_from_spec(spec)
spec.loader.exec_module(projected_socrata)


class DelawareLicensesProjectionTests(unittest.TestCase):
    def test_page_accepts_publisher_alias_and_excludes_contacts(self):
        source = "DE-active-licenses"
        fields = projected_socrata.SOURCES[source][2]
        header = ",".join(part.rsplit(" AS ", 1)[-1] for part in fields.split(","))
        self.assertNotIn("address", fields)
        self.assertNotIn("geocoded_location", fields)
        body = (header + "\nrow-1,Demo Inc,,,2026-01-01,2026-12-31,123\n").encode()
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            projected_socrata,
            "fetch",
            side_effect=[(b'{"name":"License data"}', None), (b'[{"count":"1"}]', "v1"), (body, "v1")],
        ), patch.object(projected_socrata.time, "sleep"):
            root = Path(tmp)
            projected_socrata.download(source, root, 50000, 1)
            receipt = json.loads((root / source / "receipt.json").read_text())
            self.assertTrue(receipt["complete"])
            self.assertEqual(receipt["fields"][0], "publisher_row_id")
            self.assertEqual(receipt["imported_rows"], 1)

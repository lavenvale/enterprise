from collections import Counter
import unittest

from gvmt_registry.states.florida_events import project


class FloridaEventTests(unittest.TestCase):
    @staticmethod
    def valid():
        row = bytearray(b" " * 662)
        row[:12] = b"L26000000001"
        row[12:17] = b"00007"
        row[17:25] = b"CORAPMER"
        row[37:50] = b"NOT PROJECTED"
        row[77:85] = b"12072026"
        row[85:93] = b"11302026"
        row[198:210] = b"L26000000002"
        row[414:426] = b"NOT RETAINED"
        return row

    def test_keeps_only_minimized_source_fields(self):
        issues, counts = Counter(), Counter()
        row = bytes(self.valid()) + b"\r\n"
        self.assertEqual(project(row, 11, issues, counts),
                         ("L26000000001", "00007", "CORAPMER", "2026-12-07", "2026-11-30", "L26000000002", 11))
        self.assertEqual(counts, {"CORAPMER": 1})
        self.assertFalse(issues)

    def test_dates_and_invalid_reference_stay_unresolved(self):
        issues, counts = Counter(), Counter()
        row = self.valid()
        row[77:85] = b"02302026"
        row[198:210] = b"INVALID!ID  "
        record = project(bytes(row), 4, issues, counts)
        self.assertEqual(record[3], "")
        self.assertEqual(record[5], "")
        self.assertEqual(issues, {"invalid_effective_date": 1, "invalid_conversion_merger_number": 1})

    def test_blank_sequence_rejected(self):
        issues, counts = Counter(), Counter()
        row = self.valid()
        row[12:17] = b"     "
        self.assertIsNone(project(bytes(row), 4, issues, counts))
        self.assertEqual(issues, {"missing_or_invalid_key": 1})

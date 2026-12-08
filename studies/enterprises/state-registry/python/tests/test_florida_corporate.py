"""Exercise the Florida registry projection and its excluded fields."""

from collections import Counter
import unittest

from gvmt_registry.states.florida_corporate import project


class FloridaCorporateTests(unittest.TestCase):
    def record(self, status=b"A", date=b"01022020"):
        row = bytearray(b" " * 1440)
        row[:12] = b"L20000000001"
        row[12:27] = b"EXAMPLE COMPANY"
        row[204:205] = status
        row[205:209] = b"FLAL"
        row[220:227] = b"ADDRESS"
        row[472:480] = date
        row[544:549] = b"AGENT"
        return bytes(row) + b"\r\n"

    def test_projection_excludes_private_fields(self):
        issues, statuses = Counter(), Counter()
        data = project(self.record(), 10, issues, statuses, b"1")
        self.assertEqual(data, ("L20000000001", "EXAMPLE COMPANY", "A", "FLAL", "2020-01-02", 10))
        self.assertEqual(statuses, {"A": 1})
        self.assertFalse(issues)

    def test_bad_width_or_shard_is_not_silently_recovered(self):
        issues, statuses = Counter(), Counter()
        self.assertIsNone(project(self.record()[:550], 1, issues, statuses))
        self.assertIsNone(project(self.record(), 1, issues, statuses, b"2"))
        self.assertEqual(issues, {"invalid_width": 1, "bad_record_key_or_name": 1})

    def test_inactive_bad_date_does_not_prove_dissolution(self):
        issues, statuses = Counter(), Counter()
        data = project(self.record(b"I", b"02302020"), 1, issues, statuses)
        self.assertEqual(data[2], "I")
        self.assertEqual(data[4], "")
        self.assertEqual(issues, {"invalid_date": 1})

import unittest

from gvmt_registry import codec, get_adapter
from gvmt_registry.models import Access


class TexasSupplementTests(unittest.TestCase):
    def test_supplement_keeps_namespace_and_projects_only_business_fields(self):
        adapter = get_adapter("TX")
        source = adapter.source("franchise-active-sos")
        self.assertIs(adapter.source("registry").access, Access.ORDER)
        self.assertEqual(source.order, ":id")
        row = {
            ":id": "row-example",
            "secretary_of_state_sos_or_coa_file_number": "012345",
            "taxpayer_name": "Example LLC",
            "taxpayer_organizational_type": "LLC",
            "taxpayer_number": "not retained",
            "taxpayer_address": "not retained",
        }
        projected = adapter.project(source, row)
        self.assertEqual(projected.entity_key, "US-TX:comptroller-franchise:012345")
        self.assertEqual(projected.record_key, "source-row:row-example")
        self.assertNotIn("not retained", str(codec.unstructure(projected)))
        self.assertIsNone(adapter.project(source, row | {"secretary_of_state_sos_or_coa_file_number": ""}))

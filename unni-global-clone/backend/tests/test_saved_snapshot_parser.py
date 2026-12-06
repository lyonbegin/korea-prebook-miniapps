import json
import unittest

from app.metadata_ingest import (
    snapshot_count,
    snapshot_decimal,
    snapshot_jsonld_objects,
    _snapshot_id_from_url,
)


class SavedSnapshotParserTests(unittest.TestCase):
    def test_currency_and_numeric_parsing(self):
        self.assertEqual(snapshot_decimal("$245.59"), 245.59)
        self.assertEqual(snapshot_decimal("₩165,000"), 165000.0)
        self.assertEqual(snapshot_decimal("49%"), 49.0)
        self.assertEqual(snapshot_count("78,986"), 78986)

    def test_concatenated_schema_org_objects(self):
        clinic = {
            "@context": "https://schema.org",
            "@type": "MedicalClinic",
            "@id": "https://unni.app/us/hospitals/250",
            "name": "DA Plastic Surgery Clinic",
        }
        doctor = {
            "@context": "https://schema.org",
            "@type": "Physician",
            "@id": "https://unni.app/us/doctors/1636",
            "name": "Sangwoo Lee",
        }
        source = "visible page text" + json.dumps(clinic) + json.dumps(doctor)
        objects = snapshot_jsonld_objects(source)
        self.assertEqual(len(objects), 2)
        self.assertEqual(objects[0]["@type"], "MedicalClinic")
        self.assertEqual(objects[1]["name"], "Sangwoo Lee")

    def test_entity_ids_are_taken_from_canonical_paths(self):
        self.assertEqual(
            _snapshot_id_from_url("https://unni.app/us/doctors/1636", "doctors"),
            "1636",
        )
        self.assertEqual(_snapshot_id_from_url("/events/154305", "events"), "154305")
        self.assertIsNone(_snapshot_id_from_url("/events/not-an-id", "events"))


if __name__ == "__main__":
    unittest.main()

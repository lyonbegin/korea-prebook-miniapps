import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from scripts.db_import_discovery_evidence import prepare_evidence


class DiscoveryEvidenceImportTests(unittest.TestCase):
    def sample(self):
        discovered = {
            "ids": [["events", "100"], ["hospitals", "200"]],
            "links": ["/us/events?categoryId=12", "/us/events?q=Secret+Laser&categoryId=76", "/us/events/100", "/us/hospitals/200"],
            "articles": ["/us/contents/3c0d9338-d3d4-8134-807a-d517e5c9a48f"],
            "unvisited_pagination": [],
        }
        summary = {
            "attempted": {"events": 2, "hospitals": 1},
            "discovered": {"events": 1, "hospitals": 1},
            "sql_verified": {"hospitals": 1},
            "failed": [{"kind": "events", "id": "101"}],
            "verified_pagination": [],
            "complete": False,
            "limitations": ["pagination was not verified"],
        }
        attempts = [
            {"kind": "events", "id": "100", "source_status": 302, "cache": "BYPASS", "sql_http": 404, "sql_verified": False},
            {"kind": "events", "id": "101", "source_status": 302, "cache": "BYPASS", "sql_http": 404, "sql_verified": False},
            {"kind": "hospitals", "id": "200", "source_status": 200, "cache": "BYPASS", "sql_http": 200, "sql_verified": True, "related": 2, "source_title": "Clinic", "sql_id": "200", "sql_title": "Clinic", "fetched_at": "2026-12-05T17:57:18.014120+00:00"},
        ]
        pagination = {
            "metadata": {
                "/us/events": {
                    "ids": 20,
                    "pagination_fields": [{"path": ".props.pageProps.data.serviceOfferPagination.recordsTotal", "value": "1421"}],
                },
                "/us/hospitals": {
                    "ids": 20,
                    "pagination_fields": [{"path": ".props.pageProps.dehydratedState.queries[0].state.data.pages[0].recordsTotal", "value": "3317"}],
                },
            }
        }
        return discovered, summary, attempts, pagination

    def test_union_of_discovered_and_attempted_ids_is_preserved(self):
        plan = prepare_evidence(*self.sample())
        self.assertEqual(plan["attempt_counts"], {"events": 2, "hospitals": 1})
        self.assertEqual(plan["unique_counts"], {"events": 2, "hospitals": 1})
        self.assertEqual(len(plan["refs"]), 3)
        self.assertEqual(len(plan["attempts"]), 3)
        self.assertEqual(len(plan["links"]), 4)
        self.assertEqual(plan["listed_event_total"], 1421)
        self.assertEqual(plan["listed_hospital_total"], 3317)
        self.assertFalse(plan["complete"])

    def test_rejects_sensitive_or_external_links(self):
        discovered, summary, attempts, pagination = self.sample()
        discovered["links"].append("/us/events?token=secret")
        with self.assertRaises(ValueError):
            prepare_evidence(discovered, summary, attempts, pagination)

    def test_rejects_attempt_count_mismatch(self):
        discovered, summary, attempts, pagination = self.sample()
        summary["attempted"]["events"] = 3
        with self.assertRaises(ValueError):
            prepare_evidence(discovered, summary, attempts, pagination)


if __name__ == "__main__":
    unittest.main()

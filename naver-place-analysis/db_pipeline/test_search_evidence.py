import tempfile,unittest,json
from pathlib import Path
from search_evidence import analyze
class SearchEvidenceTest(unittest.TestCase):
 def test_echo_not_replay_proof(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/"source.jsonl"
   data=[{"placeList":{"businesses":{"total":901,"queryString":"start=1&display=70&so=rel.dsc&q=example","siteSort":"rel.dsc","items":[{"id":"p1"},{"id":"p2","bookingBusinessId":"b1"}]}}},{"placeDetail":{"id":"p3"}},{"bookingItems":{"items":[{"id":"i1","businessId":"b1"},{"id":"i1","businessId":"b1"}]}}]
   p.write_text("\n".join(json.dumps({"event":"AJAX_BODY","status":200,"body":[{"data":d}]}) for d in data))
   r=analyze(p)
   self.assertEqual(r["list_responses"][0]["echo_display"],70)
   self.assertEqual(r["distinct_response_offsets"],[1])
   self.assertFalse(r["pagination_verified"])
   self.assertEqual(r["list_detail_matches"],0)
   self.assertEqual(r["list_details_missing"],2)
   self.assertEqual(r["booking_items"],1)
   self.assertEqual(r["matched_booking_places"],1)
   self.assertNotIn("example",json.dumps(r))
if __name__=="__main__":unittest.main()

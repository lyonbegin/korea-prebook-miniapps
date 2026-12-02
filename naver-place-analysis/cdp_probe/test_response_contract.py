import unittest
from response_contract import inspect_body,operation_names,root_names
class ContractTest(unittest.TestCase):
 def test_batched_search(self):
  v=[{"data":{"placeList":{"businesses":{"total":901,"items":[{"id":"fixture","detailCid":{"c0":"x"},"representativePrice":{"price":1}}]},"filtersInfo":{"filters":[{"items":[{},{}]}]}}}},{"data":{"user":{"private":"not retained"}}}]
  r=inspect_body("https://pcmap-api.place.naver.com/graphql",v);c=r["public_contracts"][0]
  self.assertTrue(r["batch"]);self.assertEqual(c["total"],901);self.assertEqual(c["item_count"],1);self.assertEqual(c["filter_option_count"],2);self.assertEqual(c["category_fields"],["c0"]);self.assertEqual(c["price_fields"],["price"]);self.assertNotIn("private",str(r))
 def test_post_names(self):
  self.assertEqual(operation_names([{"operationName":"placeList"},{"operationName":"bookingItems"}]),["bookingItems","placeList"])
 def test_single_and_null(self):
  self.assertEqual(root_names({"data":{"bookingItems":None}}),["bookingItems"]);self.assertEqual(inspect_body("https://pcmap-api.place.naver.com/graphql",{"data":{"bookingItems":None}})["public_contracts"],[])
 def test_booking(self):
  r=inspect_body("https://pcmap-api.place.naver.com/graphql",[{"data":{"bookingItems":{"items":[{"id":1,"type":"stylist"}]},"bookableSchedules":[{"isBookable":True},{"isBookable":False}]}}])
  self.assertEqual(r["public_contracts"][0]["item_count"],1);self.assertEqual(r["public_contracts"][1]["bookable_count"],1)
 def test_rest(self):
  r=inspect_body("https://map.naver.com/p/api/place/summary/fixture",{"data":{"placeDetail":{"id":"fixture","name":"example"}}})
  self.assertEqual(r["public_contracts"][0]["field_names"],["id","name"])
 def test_error(self):
  r=inspect_body("https://pcmap-api.place.naver.com/graphql",{"errors":[{"message":"example"}],"data":{"placeList":{}}});self.assertEqual(r["graphql_error_count"],1);self.assertFalse(r["public_contracts"])
if __name__=="__main__":unittest.main()

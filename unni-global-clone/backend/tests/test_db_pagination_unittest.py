import unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from db_pagination_collect import pagination_confirmed
class PaginationConfirmationTest(unittest.TestCase):
    def test_same_ids_never_confirm_next_page(self):
        ids={("events","1"),("events","2")}
        self.assertFalse(pagination_confirmed("events","start",20,{"start":20},ids,ids))
    def test_wrong_query_parameter_never_confirms(self):
        ids={("events","3")}
        self.assertFalse(pagination_confirmed("events","offset",20,{"start":0},ids,{("events","1")}))
    def test_events_need_changed_source_start(self):
        ids={("events","3")}
        self.assertTrue(pagination_confirmed("events","start",20,{"start":20},ids,{("events","1")}))
        self.assertFalse(pagination_confirmed("events","start",20,{"start":0},ids,{("events","1")}))
    def test_contents_need_changed_source_offset(self):
        ids={("contents","c")}
        self.assertTrue(pagination_confirmed("contents","offset",20,{"offset":20},ids,{("contents","a")}))
        self.assertFalse(pagination_confirmed("contents","offset",20,{"offset":0},ids,{("contents","a")}))
    def test_hospital_requires_actual_page_param(self):
        ids={("hospitals","3")}
        self.assertTrue(pagination_confirmed("hospitals","start",20,{"queries":[{"pageParams":[20]}]},ids,{("hospitals","1")}))
        self.assertFalse(pagination_confirmed("hospitals","start",20,{"queries":[{"pageParams":[0],"pageMeta":{"start":0}}]},ids,{("hospitals","1")}))

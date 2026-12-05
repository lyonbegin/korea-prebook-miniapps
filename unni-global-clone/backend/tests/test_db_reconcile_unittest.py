import unittest,json
from app import __name__ as app_name
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from db_reconcile import discover
class ReconcileDiscoverTest(unittest.TestCase):
    def test_public_ssr_doctor_ids_are_discovered(self):
        html='''<main><a href="/us/hospitals/826">Clinic</a></main>
        <script id="__NEXT_DATA__" type="application/json">{"props":{"pageProps":{"data":{"doctors":[
        {"doctorId":1502,"name":"Public Doctor"},{"doctorId":966,"name":"Second Doctor"},{"doctorId":"bad","name":"Ignore"}
        ]}}}}</script>'''
        self.assertEqual(discover(html),{("hospitals","826"),("doctors","1502"),("doctors","966")})
    def test_no_doctor_ssr_is_safe(self):
        self.assertEqual(discover("<main></main>"),set())

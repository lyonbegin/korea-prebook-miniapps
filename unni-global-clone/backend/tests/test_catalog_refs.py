import unittest
from app.catalog_refs import extract, image_ref, safe_link
class ReferenceTest(unittest.TestCase):
    def test_listing(self):
        html=b'<main><a href="/us/events/123">Treatment</a><a href="/us/hospitals/456">Clinic</a><a href="/us/login">Login</a></main>'
        facts=extract("/us/events","categoryId=411&q=private",html)
        self.assertEqual(facts["category"],411)
        self.assertEqual(facts["links"],["/us/events/123","/us/hospitals/456"])
        self.assertEqual(facts["page"],"/us/events?categoryId=411")
        self.assertFalse(facts["images"])
    def test_detail(self):
        html=b'<main><h1>Treatment</h1><img src="https://image2.gnsister.com/abc.webp"><img src="https://image2.gnsister.com/private?token=x"><img src="https://example.org/a.jpg"></main>'
        facts=extract("/us/events/123","",html)
        self.assertEqual(facts["detail"],("events","123"))
        self.assertEqual(facts["images"],["https://image2.gnsister.com/abc.webp"])
    def test_region(self):
        html=b'<main></main><script id="__NEXT_DATA__">{"props":{"pageProps":{"data":{"district":{"cityList":[{"code":"N11","name":"Seoul","neighborhoodVicinityList":[{"id":"N1102","name":"Gangnam"}]}]}}}}}</script>'
        self.assertEqual(extract("/us/district-filter","",html)["regions"],[("N11",None,"Seoul"),("N1102","N11","Gangnam")])
    def test_article(self):
        facts=extract("/us/contents/abcd1234","",b'<main><h1>Example public title</h1><p>Not retained.</p></main>')
        self.assertEqual(facts["article"],"abcd1234")
        self.assertEqual(facts["title"],"Example public title")
        self.assertNotIn("Not retained",str(facts))
    def test_reject(self):
        self.assertIsNone(safe_link("/us/login"))
        self.assertIsNone(image_ref("https://image2.gnsister.com/abc?signature=x"))
        self.assertIsNone(extract("/us/private","",b"<main>private</main>"))

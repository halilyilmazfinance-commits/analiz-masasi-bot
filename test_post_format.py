import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from post_format import build, FormatError
from quality import within_x_limit


def example():
    x=json.loads(Path("reviewed.json").read_text(encoding="utf8"))[0]
    i=dict(title=x["exact_title"],summary=x["exact_title"],url=x["url"],source="Anadolu Ajansı",stamp=1796730518)
    return i,x


class FormatContractTests(unittest.TestCase):
    def setUp(self):
        self.item,self.x=example()

    def blocked(self,key,value):
        self.x[key]=value
        with self.assertRaises(FormatError): build(self.item,self.x)

    def test_all_sections_and_seven_tags(self):
        full,short=build(self.item,self.x)
        body,count,_=short
        self.assertGreaterEqual(count,7)
        self.assertTrue(within_x_limit(body,self.item["url"]))
        for fragment in ("★★","Maden hisseleri","↔",self.x["question"],"#AnalizMasası"):
            self.assertIn(fragment,body)
        if full: self.assertIn("finansmana",full[0])

    def test_missing_asset(self): self.blocked("products",[])
    def test_missing_stars(self): self.blocked("stars",None)
    def test_missing_news(self): self.blocked("headline","")
    def test_missing_question(self): self.blocked("question","")
    def test_generic_question(self): self.blocked("question","Bu konuda ne düşünüyorsunuz?")

    def test_off_topic_product(self):
        self.x["products"][0]["asset"]="Bitcoin"
        with self.assertRaises(FormatError): build(self.item,self.x)

    def test_unsupported_direction(self):
        self.x["products"][0]["direction"]="tavan"
        with self.assertRaises(FormatError): build(self.item,self.x)

    def test_missing_reason(self):
        self.x["products"][0]["reason"]=""
        with self.assertRaises(FormatError): build(self.item,self.x)

    def test_invented_quote(self):
        self.x["products"][0]["quote"]="Bu kaynakta bulunmayan maden verisi"
        with self.assertRaises(FormatError): build(self.item,self.x)

    def test_guaranteed_return(self):
        self.x["products"][0]["reason"]="Madencilik hisseleri kesinlikle yükselecek ve kazanç sağlayabilir."
        with self.assertRaises(FormatError): build(self.item,self.x)

    def test_source_free_number(self):
        self.x["products"][0]["reason"]="Proje değeri yüzde 80 artabilir."
        with self.assertRaises(FormatError): build(self.item,self.x)

    def test_no_irrelevant_trending_tags(self):
        _,short=build(self.item,self.x,["#Bitcoin","#Gümüş"])
        self.assertNotIn("#Bitcoin",short[0])
        self.assertNotIn("#Gümüş",short[0])

    @unittest.skipUnless(importlib.util.find_spec("PIL"),"Pillow installed on hosted runner")
    def test_real_story_card_and_three_rows_fit(self):
        from impact_card import render_card
        from PIL import Image
        with tempfile.TemporaryDirectory() as folder:
            for count in (1,2,3):
                self.x["products"]=[copy.deepcopy(self.x["products"][0]) for _ in range(count)]
                path=render_card(self.item,self.x,str(Path(folder)/"card.png"))
                with Image.open(path) as img:
                    self.assertEqual(img.size,(1600,1200))
                    img.verify()

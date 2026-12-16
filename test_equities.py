import unittest
from unittest.mock import patch
from equities import drafts
from editorial_assurance import audit
from post_format import build
from quality import within_x_limit
from topics import tagged
import radar
from datetime import datetime

class EquityTests(unittest.TestCase):
    def setUp(self):
        self.items=[dict(id=str(i),title=title,summary="",owner=str(i),source=str(i),primary=False,wire="",stamp=100,url=f"https://news{i}.com/a")
            for i,title in enumerate(["Kuvva Gıda’nın yüzde 1.349 bedelsiz sermaye artırımı onaylandı",
                "Kuvva Gıda’nın bedelsiz sermaye artırımına SPK’dan onay çıktı"])]

    def test_pair(self):
        d,=drafts(self.items)
        audit(self.items[0],d)
        body,count,_=build(self.items[0],d)[0]
        self.assertTrue(10<=count<=15)
        self.assertIn("#KUVVA",body)
        self.assertNotIn("#Altın",body)
        self.assertTrue(within_x_limit(body,self.items[0]["url"]))
        self.assertNotIn("1.349",body)
        self.assertEqual(d["products"][0]["direction"],"belirsiz")

    def test_reject(self):
        for k,v in [("owner","0"),("stamp",15000),("title","THY bedelsiz sermaye artırımı onaylandı"),("title","Kuvva Gıda bedelsiz sermaye artırımı onaylanmadı"),("title","Kuvva Gıda yüzde 22 bedelsiz sermaye artırımı onaylandı")]:
            self.assertFalse(list(drafts([self.items[0],dict(self.items[1],**{k:v})])))

    def test_radar(self):
        t=int(datetime(2026,12,16,14,tzinfo=radar.TR).timestamp())
        self.assertNotIn("THYAO",radar.active(t+86400*3))
        state={"seen":{},"events":[],"submissions":[]}
        def prices(name,now,b):
            return ({t-960+60*i:100+i*.1 for i in range(16)} if name=="THYAO" else {}),"test"
        radar.scan(state,t,prices)
        row,=state["moves"]
        self.assertNotIn("dolar",str(radar.commentary(row)))
        with patch("publisher.submit") as submit,patch("publisher.image_asset",return_value="image"),patch("publisher.channel"),patch("radar.chart"):
            radar.publish(state,None,t,12,[])
            body=submit.call_args.args[3]
            self.assertIn(" TL",body)
            self.assertIn("#THYAO",body)
            self.assertGreaterEqual(body.count("#"),10)

    def test_tags(self):
        body=tagged("Altın için hangi seviyeyi izliyorsunuz?")
        self.assertIn("#Foreks",body)
        self.assertNotIn("#BIST",body)
        self.assertTrue(10<=body.count("#")<=15)

    def test_tender(self):
        a,b=self.items
        a["title"]="Europower Enerji, 329,3 milyon TL’lik ihalede birinci oldu"
        b["title"]="Europower Enerji, 329,3 milyon TL’lik TEİAŞ ihalesinde birinci oldu"
        d,=drafts([a,b])
        audit(a,d)
        self.assertIn("teklif",d["headline"])
        self.assertNotIn("imzaladı",d["headline"])
        b["title"]=b["title"].replace("329,3","328,3")
        self.assertFalse(list(drafts([a,b])))

import unittest
from market_wire import drafts,shortlist
from post_format import build
from editorial_assurance import audit
from turkish_copy import edited

class MarketWireTests(unittest.TestCase):
    def setUp(self):
        self.now=1797236300
        def item(n,title,summary):
            return dict(id=n,owner=n,source=n,wire="",primary=False,title=title,summary=summary,
                        url="https://"+n+".com/news",stamp=self.now-1500)
        self.a=item("a","BIST 100 endeksi haftaya yükselişle başladı","BIST 100 endeksi haftanın ilk işlem gününe yüzde 0,97 oranında artışla 10.880,26 puandan başladı.")
        self.b=item("b","Borsa güne yükselişle başladı","Borsa İstanbul'da BIST 100 endeksi, güne yüzde 0,97 yükselişle 10.880,26 puandan başladı.")

    def test_open(self):
        draft,=drafts([self.a,self.b],self.now)
        x=audit(self.a,edited(draft))
        self.assertIn("10.880,26",build(self.a,x)[0][0])
        self.assertEqual(len(x["evidence"]),2)

    def test_block(self):
        for other in [dict(self.b,owner="a"),dict(self.b,wire="AA"),dict(self.b,stamp=self.now-8000),
                      dict(self.b,summary=self.a["summary"]),dict(self.b,summary=self.b["summary"].replace("0,97","0,98")),
                      dict(self.b,summary=self.b["summary"].replace("yükselişle","düşüşle"))]:
            self.assertFalse(list(drafts([self.a,other],self.now)))

    def test_pair(self):
        noise=[dict(self.a,id=str(n),title="Gündem",summary="Piyasa notu") for n in range(40)]
        ids=[i["id"] for i in shortlist(noise+[self.a,self.b])]
        self.assertEqual(len(set(ids)),32)
        self.assertEqual(set(ids[:2]),{"a","b"})

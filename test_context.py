import json,unittest
from unittest.mock import patch,MagicMock
from context_editor import body,drafts,moves
from verification import verify
from desk import measure,lessons,supervise
from post_format import build
from editorial_assurance import audit

class ContextChecks(unittest.TestCase):
    def setUp(self):
        self.t=1797250344
        self.a=dict(id="a",source="A",owner="A",wire="",primary=False,stamp=self.t,
            title="Serbest bölgelerde ihracat rekoru: 11 ayda 12 milyar doları aştı",
            url="https://a.com/news",summary="Türkiye'deki 19 serbest bölgenin ocak-kasım dönemindeki ticaret hacmi 26,9 milyar dolara ulaşırken ihracat yüzde 6,8 artarak 12 milyar 80 milyon dolara yükseldi.")
        self.b=dict(self.a,id="b",source="B",owner="B",url="https://b.com/news",
            title="Serbest bölgelerden ihracat rekoru: 11 ayda 12 milyar dolar aşıldı",
            summary="Türkiye'nin üretim ve ihracat üsleri arasında yer alan serbest bölgelerden yapılan ihracat, ocak-kasım döneminde yıllık yüzde 6,8 artarak 12 milyar 80 milyon dolarla rekor kırdı.")
        self.noise=[dict(self.a,id=str(k),title="Petrol",summary="Brent petrol fiyatları") for k in range(10)]

    def test_exports(self):
        d=next(drafts([self.a,self.b]+self.noise))
        self.assertTrue(build(self.a,audit(self.a,d))[0])
        self.assertEqual(d["products"][0]["direction"],"belirsiz")
        for b in [dict(self.b,owner="A"),dict(self.b,wire="AA"),dict(self.b,summary=self.b["summary"].replace("80","81"))]:
            self.assertFalse(list(drafts([self.a,b]+self.noise)))

    def test_timing(self):
        e=dict(kind="haber",time=self.t,link="https://x.com/a/status/1",products=[dict(asset="USDTRY",direction="yükseliş")])
        s=dict(events=[e])
        get=lambda a,t:({t:100,t+900:101,t+1800:102,t+3600:103},"sample")
        measure(s,self.t+1050,get)
        self.assertEqual(list(e["windows"]["USDTRY"]),["15"])
        measure(s,self.t+3800,get)
        self.assertEqual(len(e["windows"]["USDTRY"]),3)
        self.assertTrue(lessons(s)["USDTRY"])
        e["series"]="Piyasa açılış ve kapanışları"
        self.assertFalse(lessons(s))
        self.assertTrue(supervise(s,self.t+7201,lambda message:True))

    def test_verification(self):
        e=dict(submitted_text="Haber https://a.com",image=True)
        verify(e,dict(text="Haber https://t.co/abc",assets=[{"__typename":"ImageAsset"}]))
        self.assertIn("eşleşti",e["delivery_check"])
        verify(e,dict(text="Yanlış",assets=[]))
        self.assertIn("görsel",e["delivery_check"])
        self.assertIn("metin",e["delivery_check"])
        verify(e,{})
        self.assertIn("Doğrulanamadı",e["delivery_check"])

    @patch("context_editor.requests.get")
    def test_article(self,get):
        self.assertFalse(body(self.a,"b.com"))
        get.assert_not_called()
        r=get.return_value.__enter__.return_value
        r.status_code=200
        r.headers={"Content-Type":"text/html"}
        doc={"@type":"NewsArticle","articleBody":"Makalenin içeriği. "*20,"headline":self.a["title"]}
        r.iter_content.return_value=[('<script type="application/ld+json">'+json.dumps(doc)+'</script>').encode()]
        self.assertIn("Makalenin",body(self.a,"a.com"))
        r.status_code=302
        self.assertFalse(body(self.a,"a.com"))
        self.assertFalse(moves("Önce yükseldi ardından düştü"))

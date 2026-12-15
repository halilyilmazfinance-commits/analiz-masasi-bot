import unittest
from datetime import datetime
from types import SimpleNamespace
from finance_review import review,revise,retired,blocked
from public_copy import clean
from post_format import FormatError
from release_monitor import check
from event_desk import topic,official,secondary_releases
from editorial_assurance import audit
from session_review import drafts

class ReviewTests(unittest.TestCase):
    def test_advisory(self):
        i=dict(title="ECB adopts opinions on appointment of its future President and two Executive Board members",summary="The Governing Council had no objection to the proposed candidates.")
        x=dict(headline="ECB atamaları onayladı",text="Başkan atandı.")
        with self.assertRaises(FormatError): review(i,x)
        y=revise(i,x)
        review(i,y)
        self.assertIn("görüş",y["headline"])
        self.assertEqual(y["products"][0]["direction"],"belirsiz")

    def test_language(self):
        for text in ("Editör uygun taslak üretmedi","Kaynak hatası","Görsel yüklenemedi","Bağımsız teyit eksik"):
            self.assertFalse(clean(text))
        for source,headline in (("ECB cuts rates","ECB faizi artırdı"),("Fed expected to ease","Fed faizi indirdi"),("Rate cut of 25 basis points","Faiz %25 düştü")):
            with self.assertRaises(FormatError): review(dict(title=source),dict(headline=headline))

    def test_removal(self):
        link="https://x.com/a/status/2132607457482445174"
        s=dict(events=[dict(kind="hareket",link=link),dict(kind="özet",link="other",evidence=[link]),dict(kind="haber",link="new")],submissions=[1,2,3])
        retired(s); retired(s)
        self.assertEqual(len(s["events"]),1)
        self.assertEqual(len(s["submissions"]),3)
        self.assertTrue(blocked(s,link,{}))
        self.assertFalse(blocked(s,"Bitcoin",{}))

    def test_release(self):
        now=datetime.fromisoformat("2026-12-15T13:35:00+00:00").timestamp()
        def get(url,**kw):
            return SimpleNamespace(status_code=200 if url.endswith("ppi.htm") else 403,text="December 15, 2026 The Producer Price Index for final demand increased 0.3 percent in November.")
        s={}
        result=check(s,[],now,get)
        self.assertEqual(len(result),1)
        self.assertEqual(topic(result[0]),"ppi")
        self.assertEqual(topic(dict(title="ABD TÜFE açıklandı")),"cpi")
        audit(result[0],official(result[0]))
        self.assertEqual(s["release_monitor"]["fed"]["status"],"planlı açıklama yok")
        self.assertEqual(s["release_monitor"]["ppi"]["attempts"][-1]["code"],200)

    def test_midday(self):
        a=dict(id="1",title="Borsa ilk yarıda geriledi",owner="a",wire="",url="https://a.com/a",stamp=1797330180,
            summary="BIST 100 endeksi, günün ilk yarısında yüzde 0,11 değer kaybederek 10.876,04 puana düştü.")
        b=dict(a,id="2",title="Piyasada gün ortası",owner="b",url="https://b.com/b",
            summary="BIST 100 endeksi saat 13.00 itibarıyla yüzde 0,11 değer kaybıyla 10.876,04 puanda bulunuyor.")
        now=1797331338
        audit(a,next(drafts([a,b],now)))
        for bad in [dict(b,owner="a"),dict(b,wire="AA"),dict(b,summary=b["summary"].replace("0,11","0,15")),dict(b,summary=b["summary"].replace("kaybıyla","kazanarak"))]:
            self.assertFalse(list(drafts([a,bad],now)))

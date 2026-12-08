import time
import unittest
from datetime import datetime, timezone
from quality import canonical, duplicate, validate, hashtag_policy
from newsroom import evidence_ok, fresh, parse_entry, reserve, score_of
from reporting import optimize
from offline import local_item


class NewsroomTests(unittest.TestCase):
    def setUp(self):
        self.now=time.time()
        self.a=dict(id="a",title="Merkez Bankası politika faizini sabit tuttu",summary="",owner="A",source="A",
                    wire="",primary=False,url="https://a.test/haber",stamp=self.now)
        self.b=dict(self.a,id="b",owner="B",url="https://b.test/haber",title="Merkez Bankası toplantısında politika faizini sabit tuttu")

    def checked(self):
        rows=[self.a,self.b]
        return evidence_ok(self.a,rows,[dict(id=r["id"],quote=r["title"]) for r in rows])

    def test_independent_agreement(self):
        self.assertTrue(self.checked())

    def test_duplicate_ownership(self):
        self.b["owner"]="A"
        self.assertFalse(self.checked())

    def test_reprints(self):
        self.b["wire"]="aa"
        self.assertFalse(self.checked())

    def test_opposite_direction(self):
        self.b["title"]="Merkez Bankası toplantısında politika faizini düşürdü"
        self.assertFalse(self.checked())

    def test_disputed_number(self):
        self.a["title"]+=" yüzde 30"
        self.b["title"]+=" yüzde 40"
        self.assertFalse(self.checked())

    def test_primary_requires_exact_quote(self):
        self.a["primary"]=True
        self.assertFalse(evidence_ok(self.a,[self.a],[dict(id="a",quote="bu metin kaynakta yok")]))

    def test_stale_future(self):
        self.assertFalse(fresh(self.now+1,self.now))
        self.assertFalse(fresh(self.now-21601,self.now))

    def test_host_spoof(self):
        src=dict(name="A",url="https://a.test/rss",owner="A",host="a.test",primary=True)
        entry=dict(link="https://a.test.invalid/id",title="başlık",published_parsed=time.gmtime(self.now))
        self.assertIsNone(parse_entry(entry,src,self.now))

    def test_quota_reservation(self):
        state={}
        for t in (20,21):
            self.assertTrue(reserve(state,lambda s:None,"calls",[(10,2),(30,3)],t))
        self.assertFalse(reserve(state,lambda s:None,"calls",[(10,2),(30,3)],22))
        self.assertTrue(reserve(state,lambda s:None,"calls",[(10,2),(30,3)],30))
        self.assertFalse(reserve(state,lambda s:None,"calls",[(10,2),(30,3)],31))

    def test_canonical_preserves_news_ids(self):
        self.assertEqual(canonical("https://a.test/?id=17&utm_source=x"),"https://a.test?id=17")
        self.assertNotEqual(canonical("https://a.test/?id=17"),canonical("https://a.test/?id=19"))

    def test_score_caps(self):
        self.assertEqual(score_of(dict(points=[30,25,20,15,10])),100)
        self.assertEqual(score_of(dict(points=[31,24,20,15,10])),0)

    def test_invented_figure(self):
        self.assertFalse(validate(self.a,dict(headline="Karar geldi",text="Faiz %42 oldu")))

    def test_missing_metrics_no_adjustment(self):
        from newsroom import MIX
        self.assertEqual(optimize([dict(time=self.now-90000,kind="soru")],self.now),MIX)

    def test_measured_adjustment(self):
        rows=[dict(kind=k,time=self.now-100000,metrics=dict(impressions=400,replies=r))
              for k,r in (("haber",2),("analiz",10)) for _ in range(5)]
        weights=optimize(rows,self.now)
        self.assertAlmostEqual(weights["analiz"],.17)
        self.assertAlmostEqual(sum(weights.values()),1)

    def test_offline_rejects_forecast(self):
        self.a.update(source="Federal Reserve",primary=True,title="Committee expected to maintain the target range")
        self.assertEqual(local_item([self.a]),{})

    def test_offline_official_decision(self):
        self.a.update(source="Federal Reserve",primary=True,title="The Committee decided to maintain the target range.")
        self.assertEqual(local_item([self.a])["stars"],3)

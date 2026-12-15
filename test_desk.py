import unittest
from desk import *
from editorial_assurance import enrich

class DeskTests(unittest.TestCase):
    def setUp(self):
        self.now=datetime(2026,12,14,14,tzinfo=TR).timestamp()
        self.event=dict(kind="haber",time=self.now-3000,link="https://x.com/ac/status/123",post_id="123",
                        products=[dict(asset="USDTRY",direction="yükseliş")])
        self.s=dict(events=[self.event],seen={})

    def test_price(self):
        measure(self.s,self.now,lambda a,t:({t:10,t+1800:10.1},"test"))
        self.assertEqual(lessons(self.s)["USDTRY"],[True])
        choice=extra(self.s,self.now,12)
        self.assertEqual(choice[0],"tepki-123")
        self.s["seen"][choice[0]]=self.now
        self.assertIsNone(extra(self.s,self.now,12))
        self.assertIsNone(extra(self.s,self.now,2))

    def test_missing(self):
        measure(self.s,self.now,lambda a,t:({t:10,t+1740:10.1},"test"))
        self.assertFalse(lessons(self.s))
        self.assertIsNone(extra(self.s,self.now,12))

    def test_education(self):
        self.s.update(events=[],recovery=True)
        self.assertIsNone(extra(self.s,self.now,12,True))
        self.s["sources"]={"a":{"checked":self.now,"status":"ok"}}
        self.assertIsNone(extra(self.s,self.now,12,True))
        self.assertIsNone(extra(self.s,self.now,2,True))

    def test_cpi(self):
        item=dict(title="US Consumer Price Index",summary="CPI (m/m): actual 0.3%, forecast 0.2%, previous 0.1%")
        x=enrich(item,dict(story_key="cpi",products=[]))
        self.assertEqual(x["products"][0]["direction"],"yükseliş")
        self.assertEqual(len(x["facts"]),3)

    def test_health(self):
        self.s["scan_clock"]=dict(started=self.now-1900)
        self.event["time"]-=16000
        notices=[]
        self.assertTrue(supervise(self.s,self.now,notices.append))
        supervise(self.s,self.now,notices.append)
        self.assertEqual(len(notices),1)
        self.s["sources"]={"<unsafe>":{"failures":3}}
        self.assertTrue(recover(self.s,[],self.now))
        self.assertNotIn("<unsafe>",dashboard(self.s,self.now))

    def test_learning(self):
        events=[dict(kind="soru",time=self.now-8000,question="Petrol",metrics=dict(impressions=200,replies=3))]*3
        pool=[("x","Faiz"),("y","Petrol")]
        self.assertEqual(choose(pool,dict(events=events),self.now,pool[0]),pool[1])

    def test_rank_and_penalty(self):
        items=[dict(id="ordinary",title="Piyasalar",summary="",stamp=self.now),
               dict(id="critical",title="ABD TÜFE açıklandı",summary="",stamp=self.now-200,primary=True)]
        self.assertEqual(rank(self.s,items,self.now)[0]["id"],"critical")
        self.s["events"]=[{"observed":{"USDTRY":{"hit":False}}} for _ in range(12)]
        stream=[("a",dict(id="a",products=[dict(asset="USDTRY")])),("b",dict(id="b"))]
        self.assertEqual(ordered(stream,{"a":{"priority":15},"b":{"priority":14}},self.s)[0][0],"b")

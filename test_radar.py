import unittest
from unittest.mock import patch
import radar, strategy, desk
from editorial_assurance import enrich,audit
from post_format import build
from datetime import datetime

class RadarTests(unittest.TestCase):
    def setUp(self):
        self.t=int(datetime(2026,12,14,14,tzinfo=radar.TR).timestamp())
        self.s=dict(events=[],seen={},calls=[],submissions=[])
        self.bars={self.t-960+60*i:100+i*.1 for i in range(16)}

    def test_driver(self):
        a="Petrol arz kesintisi nedeniyle yükseldi"
        self.assertEqual(radar.attribution(a,"Arz kesintisi etkisiyle petrol yükseldi"),"arz kesintisi")
        self.assertFalse(radar.attribution(a,"Faiz indirimi nedeniyle petrol yükseldi"))
        self.assertFalse(radar.attribution(a,"Petrol arz kesintisi sonrası yükseldi"))

    def test_no_bad_prices(self):
        for bars in (dict(list(self.bars.items())[1:]),dict(self.bars)|{self.t-60:float("nan")},dict(self.bars)|{self.t-60:-1}):
            self.assertIsNone(radar.window((bars,"source"),self.t))
        self.assertIsNone(radar.window((self.bars,"source"),self.t+1800))
        self.assertIsNone(radar.window((self.bars,"source"),self.t-1))

    def test_observation(self):
        radar.scan(self.s,self.t,lambda n,t,b:(self.bars,"test"))
        row=self.s["moves"][0]
        self.assertEqual(row["change"],1.5)
        self.assertEqual(row["end"]-row["start"],900)
        self.assertIn("DXY",row["context"])
        self.assertEqual(radar.related(row,[],self.s),"")
        with patch("publisher.submit") as submit,patch("publisher.image_asset",return_value="image"),patch("publisher.channel"),patch("radar.chart"):
            self.assertFalse(radar.publish(self.s,None,self.t,2,[]))
            submit.assert_not_called()
            radar.publish(self.s,None,self.t,8,[])
            submit.assert_called_once()
            self.s["pending"]={"event":"a"}
            self.assertFalse(radar.publish(self.s,None,self.t,8,[]))

    def test_heal(self):
        def reader(n,t,b):
            if not b: raise ValueError()
            return self.bars,"source"
        radar.scan(self.s,self.t,reader)
        self.assertEqual(self.s["market_feeds"]["Bitcoin"]["status"],"yedek")
        def bad(): raise ValueError()
        for j in range(2):
            with self.assertRaises(ValueError): list(strategy.run_editor(self.s,"test",bad,self.t))
        self.assertFalse(list(strategy.run_editor(self.s,"test",bad,self.t+100)))
        self.assertEqual(list(strategy.run_editor(self.s,"test",lambda:[1],self.t+1000)),[1])

    def test_missed(self):
        i=dict(id="abc",primary=True,title="Yeni yaptırım paketi açıklandı",stamp=self.t,summary="")
        strategy.track(self.s,[i],self.t)
        sent=[]
        strategy.review(self.s,self.t+86400,sent.append)
        strategy.review(self.s,self.t+86400,sent.append)
        self.assertEqual(len(sent),1)
        self.assertFalse(strategy.urgent(dict(title="Yaptırım ihtimali var mı?")))
        self.s["calendar"]=[dict(stamp=self.t+1200,name="Federal Reserve")]
        self.assertEqual(strategy.reserve(self.s,self.t),3)

    def test_cpi(self):
        i=dict(title="ABD TÜFE açıklandı",summary="TÜFE Aylık: Açıklanan %0,3 – Beklenti %0,2 – Önceki %0,1")
        d=dict(story_key="cpi",products=[],stars=3,headline="ABD TÜFE beklentiyi aştı",text="ABD TÜFE beklentiyi aştı.",question="TÜFE sonrası hangi ürünü izliyorsunuz?")
        x=enrich(i,d)
        self.assertEqual([p["direction"] for p in x["products"]],["yükseliş","yükseliş","düşüş"])
        i["url"]="https://example.org/data"
        body=build(i,audit(i,x))[0][0]
        self.assertIn("DXY",body)
        self.assertIn("Ons altın",body)

    def test_learning(self):
        e=dict(kind="haber",headline="Veri",time=self.t-86410,metrics=dict(impressions=200,likes=4),image=True,category="macro")
        self.s["events"]=[e]*4
        self.assertFalse(strategy.learn(self.s,self.t))
        self.s["events"].append(e)
        self.assertEqual(strategy.learn(self.s,self.t)["görsel macro"]["rate"],2)

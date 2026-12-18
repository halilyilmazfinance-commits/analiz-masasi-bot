import unittest
from datetime import datetime
from unittest.mock import patch
from desk import TR,DAY
from topics import tagged,hashtags
import growth as g
from engagement import candidate
T=datetime(2026,12,19,11,tzinfo=TR).timestamp()

class GrowthTests(unittest.TestCase):
    def test_trial(self):
        text=tagged("Fed faiz kararı https://example.com/x")
        s={"events":[]}
        counts=[]
        for n in range(2):
            r=dict(kind="haber",time=T)
            tx,arm=g.trial(s,r,text,T)
            counts.append(arm)
            self.assertIn("https://example.com/x",tx)
            self.assertGreaterEqual(len(hashtags(tx)),arm)
            s["events"].append(r)
        self.assertEqual(set(counts),{2,10})
        self.assertEqual(g.trial(s,{},text,T+14*DAY),(text,10))
    def test_quiz(self):
        s={"events":[],"seen":{}}
        key,body,_=candidate(s,T,12)
        self.assertTrue(key.startswith("discussion-quiz-"))
        s["seen"][key]=T
        self.assertFalse(candidate(s,T+3600,12))
        self.assertFalse(g.answer(s,T+3600))
        self.assertTrue(g.answer(s,T+7200))
        s["seen"]["answer-"+key]=T+7200
        self.assertFalse(g.answer(s,T+8000))
    def test_result(self):
        e=dict(kind="haber",time=T,post_id="p",link="https://x.com/a/status/123",products=[dict(asset="EURUSD",direction="yükseliş",reason="Euro destek bulabilir.")])
        s=dict(events=[e])
        start=int(T//60+1)*60
        def prices(k,t):return {t:100,t+3600:99},"test"
        for n in (240,1440):g.long_windows(s,start+n*60+120,prices)
        self.assertIn("ters yönde",g.review(s,T+DAY+300)[2])
        e["windows"]={};e["long_retry"]={}
        g.long_windows(s,T+DAY+300,lambda k,t:({}, "test"))
        self.assertIsNone(g.review(s,T+DAY+300))
    def test_buzz(self):
        rows=[dict(title="Fed haber "+str(j),owner=str(j),url="https://example.com/"+str(j),id=str(j),stamp=T) for j in range(3)]
        self.assertEqual(g.buzz(rows,T)[0],{"Fed":3})
        rows[1]["owner"]="0"
        self.assertFalse(g.buzz(rows,T)[0])
    def test_comparison(self):
        q={"BIST 100":dict(t=T),"THYAO":dict(day=2,t=T),"PGSUS":dict(day=-1,t=T)}
        self.assertEqual(g.peers(q)[0],3)
        q["PGSUS"]["t"]-=300
        self.assertIsNone(g.peers(q))
    def test_metrics(self):
        s={"events":[dict(time=T,kind="soru",metrics=dict(impressions=100,comments=1,reposts=1))]}
        g.report(s,T+2*DAY)
        self.assertEqual(s["audience"]["konu soru"]["rate"],20)
        self.assertIsNone(s["audience"]["konu soru"]["follows"])
        s["audience"]={"saat 10":dict(n=5,views=500,rate=1),"saat 11":dict(n=6,views=600,rate=3)}
        self.assertEqual(g.question_hour(s,10),11)

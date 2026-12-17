import unittest
from unittest.mock import patch
import x_brief as b
from market_events import drafts
from editorial_assurance import audit
from topics import hashtags
from public_copy import clean

T=b.stamp("2026-12-18T10:08:00+03:00")
def row(k,move):
    return dict(name=k,prev=100,v=100+move,day=move,t=T-300,pts=[(T-300*(4-i),100+m) for i,m in enumerate([0,.5,move*.9,move])])
class Editions(unittest.TestCase):
    def test_risk(self):
        rows=[dict(title=t,id=str(i),stamp=T-60,url=f"https://news{i}.com/a",owner=str(i),primary=False,summary="",source="AA") for i,t in enumerate(["Hürmüz'de saldırılar arttı: Petrol tankerlerinin sefer süresi yüzde 30 uzadı","Hürmüz'de petrol tankerlerine saldırılar sefer sürelerini uzattı, maliyetleri artırdı"])]
        d,=drafts(rows,T)
        self.assertEqual(d["products"][0]["asset"],"Brent")
        audit(rows[0],d)
        for changed in [dict(owner="0"),dict(title=rows[0]["title"]),dict(stamp=T-86400),dict(title="Hürmüz petrol tanker trafiği normalleşiyor mu?")]:
            self.assertFalse(list(drafts([rows[0],dict(rows[1],**changed)],T)))
    def test_shares(self):
        q={b.INDEX:row(b.INDEX,.5),"THYAO":row("THYAO",3)}
        self.assertEqual(len(b.analyse(q)[1]),1)
        q["THYAO"]["pts"][-2]=(T-600,99)
        self.assertFalse(b.analyse(q)[1])
    def test_morning(self):
        e=dict(timeMode="exact",importance="high",countryCode="US",name="CPI",time="2026-12-18T13:30:00Z")
        self.assertEqual(len(b.agenda([e,e,dict(e,importance="low",name="x")],T)),1)
        for i in [0,1]:
            now=T+10800*i
            q={k:row(k,.3) for k in b.CORE} if not i else {b.INDEX:row(b.INDEX,.5),"THYAO":row("THYAO",3)}
            with patch("x_brief.get",return_value=[e]),patch("x_brief.collect",return_value=q),patch("publisher.image_asset",return_value="image"),patch("publisher.channel"),patch("publisher.submit",return_value=True) as send:
                s={}
                self.assertTrue(b.scheduled(s,None,now,12))
                key,body=send.call_args.args[2:4]
                self.assertTrue(clean(body))
                self.assertTrue(10<=len(hashtags(body))<=15)
                self.assertLessEqual(b.x_weight(body),280)
                s["seen"]={key:now}
                self.assertFalse(b.scheduled(s,None,now,12))

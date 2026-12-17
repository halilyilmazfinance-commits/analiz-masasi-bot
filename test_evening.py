import unittest
from unittest.mock import patch
from x_brief import stamp, x_weight
from topics import hashtags
import evening as e
from engagement import evening_slot
T=stamp("2026-12-18T20:30:00+03:00")

class EveningTests(unittest.TestCase):
    def test_window(self):
        q={k:(105,100,5,T-300) for k in e.SYMBOLS}
        s={"events":[dict(kind="haber",link="link",headline="TCMB faiz oranını sabit tuttu",time=T-60,products=[dict(asset="USDTRY",reason="Faiz farkı kurun yönünü etkileyebilir.")])]}
        with patch("evening.collect",return_value=q),patch("publisher.image_asset",return_value="image"),patch("publisher.channel"),patch("publisher.submit",return_value=True) as push:
            self.assertFalse(e.run(s,None,T-1,12))
            self.assertEqual(evening_slot(s,T),1)
            self.assertTrue(e.run(s,None,T,12))
            key,text=push.call_args.args[2:4]
            self.assertLessEqual(x_weight(text),280)
            self.assertTrue(10<=len(hashtags(text))<=15)
            for k in e.FOCUS:self.assertIn(k,text)
            s["seen"]={key:T}
            self.assertEqual(evening_slot(s,T),0)
            self.assertFalse(e.run(s,None,T+1200,12))
            push.assert_called_once()
    def test_stale(self):
        with patch("evening.get",return_value={"chart":{"result":[{"meta":dict(symbol="^NDX",regularMarketTime=T-4000,regularMarketPrice=100,chartPreviousClose=101)}]}}):
            self.assertIsNone(e.price("Nasdaq 100",T))
        with patch("evening.collect",return_value={}),patch("publisher.submit") as push:
            self.assertFalse(e.run({},None,T,12))
            push.assert_not_called()
        self.assertFalse(e.stories({"events":[dict(kind="haber",link="x",time=T-86400,headline="eski",products=[{}])]},T))

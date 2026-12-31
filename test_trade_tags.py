import unittest
from unittest.mock import patch
import karinca
from trade_tags import format_trade
from topics import hashtags
from quality import x_weight
from public_copy import clean


def example(code,side,closed):
    return dict(symbol=code,side=side,closed=closed,bist=code in ("THYAO","ASELS"),
                entry="321,10",sl="300,00",tp="342,20",term="Kısa (1–6 saat)",score=92,
                delayed=code=="THYAO",delay="15",relay_parent=26 if closed else None,
                original="https://x.com/Analizmasasi1/status/1234567890123456789",
                relay_source="Karincaislem",relay_id=27,kind="hareket",image=True)


class TradeTags(unittest.TestCase):
    def test_signal_and_tp(self):
        cases={"THYAO":"THYAO TürkHavaYolları BIST BIST100","ASELS":"ASELS Aselsan BIST100",
               "AAPL":"Apple Nasdaq AAPL","NVDA":"Nvidia Nasdaq NVDA","XAUUSD":"XAUUSD OnsAltın Foreks",
               "EURUSD":"EURUSD EuroDolar Foreks","BTC-USD":"BTC Bitcoin BTCUSD Kripto",
               "WTI":"WTI HamPetrol Emtia","DAX":"DAX DAX40 Endeks","NASDAQ":"NASDAQ Nasdaq100 Endeks"}
        for symbol,expected in cases.items():
            for side in ("BUY","SELL"):
                for closed in (True,False):
                    with self.subTest(symbol=symbol,side=side,closed=closed):
                        record=example(symbol,side,closed)
                        raw=karinca.caption(record)
                        text=format_trade(raw,record)
                        self.assertTrue(text.startswith(raw.removesuffix(karinca.WARNING)))
                        self.assertTrue(text.endswith("\n\nİşlem robotu önerisidir. Yatırım tavsiyesi değildir."))
                        self.assertEqual(text.count(karinca.WARNING),1)
                        self.assertTrue(clean(text))
                        self.assertEqual(format_trade(text,record),text)
                        self.assertLessEqual(x_weight(text),280)
                        tags=hashtags(text)
                        self.assertTrue(10<=len(tags)<=15)
                        self.assertEqual(len(tags),len(set(t.casefold() for t in tags)))
                        self.assertTrue(set(expected.split()+[side])<=set(tags))
                        self.assertEqual("TP" in tags,closed)
                        if symbol=="XAUUSD":
                            self.assertNotIn("Gümüş",tags)

    def test_buffer_payload(self):
        import publisher
        for closed in (False,True):
            record=example("THYAO","BUY",closed)
            state={"seen":{}}
            draft=format_trade(karinca.caption(record),record)
            with patch.object(publisher,"gql",return_value={"createPost":{"post":{"id":"mock","status":"pending"}}}) as send:
                self.assertTrue(publisher.submit(state,lambda s:None,"test",draft,",assets:[]",{"id":"mock"},record))
                self.assertIn("#TürkHavaYolları",send.call_args.args[2])
                self.assertIn("#BIST100",record["tags"])
                self.assertEqual(record["submitted_text"],draft)
                self.assertTrue(draft.endswith("İşlem robotu önerisidir. Yatırım tavsiyesi değildir."))

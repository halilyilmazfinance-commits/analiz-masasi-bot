import unittest
from editorial_assurance import comparison,enrich,audit,update
from turkey_policy import important
from post_format import FormatError

class EditorialAssuranceTests(unittest.TestCase):
    def test_series_are_separate(self):
        item={"title":"ABD TÜFE açıklandı","summary":"TÜFE Aylık: Açıklanan %0,3 – Beklenti %0,2 – Önceki %0,1. Çekirdek TÜFE Yıllık: Açıklanan %3 – Beklenti %3,1 – Önceki %3,2"}
        rows=comparison(item)
        self.assertEqual(len(rows),2)
        draft={"story_key":"cpi","products":[{"quote":item["title"]}]}
        self.assertEqual(enrich(item,draft)["products"][0]["direction"],"belirsiz")
    def test_official_speech_requires_policy(self):
        self.assertFalse(important({"title":"Cumhurbaşkanı açılış töreninde konuştu","summary":""}))
        self.assertTrue(important({"title":"TCMB Başkanı enflasyon tahminini açıkladı","summary":""}))
    def test_ledger_survives_calendar_expiry(self):
        state={"calendar":[{"name":"Consumer Price Index","stamp":1000}],"events":[]}
        update(state,4000)
        self.assertEqual(next(iter(state["release_ledger"].values()))["status"],"gecikti")
        state["calendar"]=[]
        update(state,5000)
        self.assertEqual(len(state["release_ledger"]),1)

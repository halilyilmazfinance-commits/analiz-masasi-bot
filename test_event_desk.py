import unittest
from event_desk import releases, persist_queue, followups, official, card_facts
from post_format import build

def item(key, title, source="media", primary=False, summary=""):
    return dict(id=key,title=title,summary=summary,source=source,primary=primary,owner=key,wire="",
                stamp=100,url="https://example.org/"+key)

class DeskTests(unittest.TestCase):
    def test_later_scan_confirms_decision(self):
        a=item("a","Kanada Merkez Bankası'ndan üst üste ikinci faiz artışı")
        b=item("b","Kanada Merkez Bankası'ndan üst üste ikinci faiz artırımı")
        state={}
        persist_queue(state,[a],110)
        self.assertEqual(list(releases([a],set())),[])
        pool=state["queue"]+[b]
        persist_queue(state,pool,140)
        draft=next(releases(pool,set()))
        self.assertEqual(a["first_seen"],110)
        self.assertEqual(b["first_seen"],140)
        self.assertTrue(any(build(a,draft)))
        self.assertFalse(list(releases([a,dict(b,owner="a")],set())))

    def test_official_cpi(self):
        r=item("c","Consumer Price Index", "BLS",True,
               "The Consumer Price Index for All Urban Consumers (CPI-U) rose 0.2 percent on a seasonally adjusted basis in November.")
        draft=official(r)
        self.assertTrue(any(build(r,draft)))
        self.assertEqual(card_facts(r,draft),[("Aylık değişim","0.2%")])
        self.assertIsNone(official(dict(r,primary=False)))

    def test_tcmb(self):
        r=item("t","Faiz kararı","TCMB",True,
               "Kurul, politika faizi olan bir hafta vadeli repo ihale faiz oranının yüzde 40'tan yüzde 39'a indirilmesine karar vermiştir.")
        draft=official(r)
        self.assertTrue(any(build(r,draft)))
        self.assertEqual(card_facts(r,draft),[("Önceki","%40"),("Karar","%39")])

    def test_reaction_needs_initial_and_verification(self):
        r=item("x","Fed faiz kararı sonrası ons altın yüzde 1 yükseldi",primary=True)
        self.assertFalse(list(followups([r],[])))
        x=next(followups([r],[dict(story_key="fed:date",time=98)]))
        self.assertTrue(x["followup"])
        self.assertTrue(any(build(r,x)))

    def test_two_independent_releases_with_matching_month_and_value(self):
        from event_desk import secondary_releases
        a=item("a","ABD'de TÜFE kasım ayında aylık yüzde 0,5 arttı")
        b=item("b","ABD enflasyon verisini yayımladı","media",False,"ABD'de tüketici fiyatları kasım ayında aylık bazda yüzde 0,5 yükseldi.")
        reasons=set()
        self.assertFalse(list(secondary_releases([a],reasons)))
        draft=next(secondary_releases([a,b],set()))
        self.assertTrue(any(build(a,draft)))
        self.assertFalse(list(secondary_releases([a,dict(b,summary=b["summary"].replace("0,5","0,4"))],reasons)))
        self.assertIn("Kaynak rakamları uyuşmuyor",reasons)

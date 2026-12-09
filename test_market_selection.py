import unittest
from market_selection import calendar_draft, shortlist

def row(key,title,summary=""):
    return dict(id=key, source=key, owner=key, primary=False, wire="", stamp=100,
                url="https://example.org/"+key, title=title, summary=summary)

class MarketSelectionTests(unittest.TestCase):
    def test_calendar_confirmation(self):
        a=row("a","Asgari ücrette toplantı tarihi","Asgari Ücret Tespit Komisyonu’nun ikinci toplantısı 15 Aralık Salı günü gerçekleştirilecek")
        b=row("b","Ücret görüşmelerinde yeni tarih","Asgari Ücret Tespit Komisyonu ikinci toplantısını 15 Aralık&amp;#039;ta yapacak.")
        self.assertFalse(calendar_draft([a]))
        self.assertFalse(calendar_draft([a,dict(b,owner="a")]))
        self.assertFalse(calendar_draft([a,dict(b,summary=b["summary"].replace("15","16"))]))
        self.assertIn("15 Aralık",calendar_draft([a,b])["headline"])

    def test_market_news_before_unrelated_recent_stories(self):
        pool=[row(str(i),"Süper Lig derbisi") for i in range(40)]
        story=row("b","EIA petrol fiyatı tahminini revize etti")
        self.assertEqual(shortlist(pool+[story])[0],story)

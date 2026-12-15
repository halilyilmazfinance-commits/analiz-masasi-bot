import unittest
from unittest.mock import patch
from datetime import datetime,timezone
from macro_feed import parse,holding,fetch
from example_card import select
from daily_editions import publish_edition
from public_copy import clean
from event_desk import US_PPI

class Guard(unittest.TestCase):
    def test_legacy(self):
        self.assertFalse(clean("EKONOMİ OKULU • Beklenti farkı"))
        self.assertFalse(publish_edition({},None,("old","body","ders-1",[]),1))

    def test_month(self):
        t=1797341400
        rows=[dict(year="2026",period=p,value=v) for p,v in [("M10","159.931"),("M11","159.731")]]
        data=dict(status="REQUEST_SUCCEEDED",Results=dict(series=[dict(seriesID="WPSFD4",data=rows)]))
        self.assertIn("%0,1 azaldı",parse(data,"ppi",t)["title"])
        rows.pop()
        with self.assertRaises(ValueError): parse(data,"ppi",t)
        with self.assertRaises(ValueError): parse(data,"cpi",t)

    def test_pending(self):
        t=1797341400
        s=dict(calendar=[dict(name="Producer Price Index",stamp=t)])
        self.assertTrue(holding(s,t+7200))
        with patch("macro_feed.requests.get",side_effect=ValueError) as get:
            self.assertFalse(fetch(s,t-100))
            fetch(s,t)
            fetch(s,t+10)
            self.assertEqual(get.call_count,1)
        s["events"]=[dict(story_key="ppi:2026-12-15",link="https://x.com/a/status/12")]
        self.assertFalse(holding(s,t+7200))

    def test_language(self):
        for word in ["gerilerken","azalırken","düşerken"]:
            self.assertEqual(US_PPI.search("ABD'de Üretici Fiyat Endeksi (ÜFE), Kasım'da aylık bazda yüzde 0,1 "+word+" yıllık yüzde 5,7 arttı.")[2],"0,1")

    def test_no_image(self):
        now=datetime(2026,12,13,12,tzinfo=timezone.utc).timestamp()
        row=dict(first=100,last=101,start=now-4000,end=now-2200,change=1,provider="Test")
        s=dict(events=[dict(time=now-4100,kind="haber",post_id="123",headline="BIST 100 açılışı",source="Test",link="https://x.com/a/status/123",observed={"BIST 100":row})])
        entry=select(s,now)
        self.assertTrue(entry)
        with patch("reaction_card.reaction_card"),patch("publisher.image_asset",return_value="") as upload,patch("publisher.channel") as channel:
            self.assertFalse(publish_edition(s,None,entry,now))
            upload.assert_called_once()
            channel.assert_not_called()
        row["last"]=110
        self.assertFalse(select(s,now))

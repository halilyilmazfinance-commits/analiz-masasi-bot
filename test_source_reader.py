import importlib.util
import unittest

@unittest.skipUnless(importlib.util.find_spec("feedparser"),"Requires feedparser")
class SourceReaderTests(unittest.TestCase):
    def test_local_turkish_clock(self):
        import calendar
        from datetime import datetime,timezone
        from source_reader import normalize_entry
        e=normalize_entry({"published":"08 Ara 2026 10:00:00","link":"/press/123"},"https://www.tcmb.gov.tr/feed",{"name":"TCMB"})
        self.assertEqual(e["link"],"https://www.tcmb.gov.tr/press/123")
        self.assertEqual(calendar.timegm(e["published_parsed"]),datetime(2026,12,8,7,tzinfo=timezone.utc).timestamp())

    def test_date_only_not_fresh(self):
        from source_reader import normalize_entry
        e=normalize_entry({"updated":"2026-12-08","updated_parsed":(2026,12,8,0,0,0,0,0,0)},"https://example.org/feed",{"name":"X"})
        self.assertNotIn("updated_parsed",e)

    def test_article_needs_published_timestamp(self):
        from source_reader import article
        html='<meta property="og:title" content="Data"><meta property="article:modified_time" content="2026-12-08T09:00:00Z">'
        self.assertIsNone(article(html,"https://example.org/story"))
        self.assertIsNotNone(article(html.replace("modified","published"),"https://example.org/story"))

    def test_other_publisher_rejected(self):
        from source_reader import same_host
        self.assertFalse(same_host("https://tcmb.gov.tr.example.com/news","tcmb.gov.tr"))

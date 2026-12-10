import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from release_monitor import check
from turkish_copy import edited
from quality import validate

NOW=datetime(2026,12,10,13,40,tzinfo=timezone.utc).timestamp()
REPORT="The Consumer Price Index for All Urban Consumers (CPI-U) decreased 0.1 percent on a seasonally adjusted basis in November."
class ReleaseResilience(unittest.TestCase):
    def test_empty_queue_and_first_endpoint_down(self):
        def get(url,**kwargs):
            ok=url.endswith("cpi.nr0.htm")
            return SimpleNamespace(status_code=200 if ok else 403,text="December 10, 2026 "+REPORT)
        rows=check({},[],NOW,get)
        self.assertEqual([r["source"] for r in rows],["BLS"])
    def test_stale_current_page_and_retry(self):
        calls=[]
        def get(url,**kwargs):
            calls.append(url)
            return SimpleNamespace(status_code=200 if "nr0" in url else 403,text="November 10, 2026 "+REPORT)
        state={}
        self.assertEqual(check(state,[],NOW,get),[])
        count=len(calls)
        self.assertEqual(check(state,[],NOW+60,get),[])
        self.assertEqual(len(calls),count)
    def test_turkish_copy_and_source_preservation(self):
        draft={"headline":"Yıllık %3.7","text":"Yıllık %3.7","products":[{"reason":"Fed'in faiz patikasına bağlı.","quote":"%3.7"}]}
        x=edited(draft)
        self.assertEqual(x["products"][0],{"reason":"Fed’in faiz politikasına bağlı.","quote":"%3.7"})
        self.assertEqual(x["headline"],"Yıllık %3,7")
        self.assertTrue(validate({"title":"%3.7","summary":""},x))

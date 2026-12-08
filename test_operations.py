import time
import unittest
from operations import daily_budget, revision, calendar_entries
from quality import within_x_limit
from reporting import observed_preferences

class OperationsTests(unittest.TestCase):
    def test_month_cap_pacing(self):
        now=time.time()
        self.assertEqual(daily_budget({"calls":[now]*850},now),0)

    def test_long_source_url(self):
        self.assertTrue(within_x_limit("a"*256,"https://source.test/"+"b"*500))
        self.assertFalse(within_x_limit("a"*257,"https://source.test/x"))

    def test_unicode(self):
        self.assertFalse(within_x_limit("🚀"*130,"https://source.test/x"))

    def test_explicit_correction(self):
        item=dict(title="Düzeltme: istihdam revize edildi",summary="Yeni veri",url="https://source.test/x",stamp=101)
        previous=dict(title="İstihdam verisi",url=item["url"],time=100,link="https://x.com/a/status/1")
        self.assertTrue(revision(item,[previous]))
        self.assertFalse(revision(item,[dict(previous,revision=item["revision"])]))

    def test_calendar_time(self):
        raw="BEGIN:VEVENT\nDTSTART:20261208T150000Z\nSUMMARY:Release\nEND:VEVENT"
        self.assertEqual(len(calendar_entries(raw,1796730000)),1)

    def test_no_false_performance_rank(self):
        self.assertEqual(observed_preferences([],time.time()),{})

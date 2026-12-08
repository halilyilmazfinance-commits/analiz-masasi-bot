import importlib.util
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from reporting import report

@unittest.skipUnless(importlib.util.find_spec("PIL"),"Pillow installed on hosted runner")
class DeliveryTests(unittest.TestCase):
    def test_sent_needs_url(self):
        from publisher import confirm
        self.assertFalse(confirm({"pending":{}},{"status":"sent","externalLink":None},lambda s:None))

    def test_confirmed_receipt(self):
        from publisher import confirm
        s={"pending":{"event":"a","post_id":"p","record":{"title":"haber"}}}
        post=dict(status="sent",externalLink="https://x.com/Analizmasasi1/status/123",sentAt="2026-12-08T12:00:00Z",id="p")
        self.assertTrue(confirm(s,post,lambda s:None))
        self.assertIsNone(s["pending"])
        self.assertEqual(s["events"][0]["post_id"],"p")

    def test_uncertain_never_reposts(self):
        from publisher import publish
        self.assertFalse(publish({"pending":{"phase":"transmitting"}},lambda s:None,{},{}))

    def test_safe_pre_request_recovery(self):
        from publisher import reconcile
        s={"pending":{"phase":"prepared","event":"abc"}}
        self.assertTrue(reconcile(s,lambda s:None))
        self.assertIsNone(s["pending"])

    def test_all_graphic_templates(self):
        from graphics import render,THEMES
        from PIL import Image
        with tempfile.TemporaryDirectory() as folder:
            for category in THEMES:
                path=str(Path(folder)/(category+".png"))
                render("Tedarik zincirinde yeni gelişme","Kurum",85,path,category,series="Bilgi Notu",stamp=time.time(),fact="9 ülkede 19 proje",impact="Alternatif tedarik")
                with Image.open(path) as image:
                    self.assertEqual(image.size,(1600,900))
                    image.verify()

    def test_report_delivery_ack(self):
        s={}
        with patch.dict("os.environ",{"GITHUB_STEP_SUMMARY":""}):
            report(s,lambda s:None,lambda msg:False,1796736361)
            self.assertNotIn("last_report",s)
            self.assertTrue(s["reports"])
            report(s,lambda s:None,lambda msg:True,1796741000)
            self.assertIn("last_report",s)

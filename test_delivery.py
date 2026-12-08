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


    def test_bind_private_admin_only(self):
        try:
            import cryptography
        except ImportError:
            self.skipTest("cryptography unavailable")
        from admin_messages import notify
        from unittest.mock import Mock
        def telegram(url,json,timeout):
            method=url.rsplit("/",1)[1]
            expected={"id":404,"type":"private","username":"KazananKl"}
            results={"getChat":None,"getMe":{"username":"AnalizMasasixRapor_bot"},
                     "getWebhookInfo":{"url":""},
                     "getUpdates":[{"message":{"chat":expected,"from":expected,"text":"/start rapor"}}],
                     "sendMessage":{"chat":expected}}
            reply=Mock(ok=True)
            reply.json.return_value={"result":results[method]}
            if method=="sendMessage": self.assertEqual(json["chat_id"],404)
            return reply
        with patch.dict("os.environ",{"TELEGRAM_BOT_TOKEN":"fixture","TELEGRAM_CHAT_ID":""}),patch("requests.post",side_effect=telegram):
            state={}
            self.assertTrue(notify("rapor",state,lambda s:None))
            self.assertIn("admin_binding",state)

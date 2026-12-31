import unittest
from unittest.mock import patch,Mock
import karinca as k

SIGNAL = """🥇 XAUUSD | BUY ⬆️

⏳ Vade: Kısa (yarım gün)

🎯 Giriş: 3.600,00
🟢 TP: 3.605,00
🔴 SL: 3.595,00

🏆 İşlem Kalitesi: 85/100 ⭐⭐

📊 Teknik Analiz

🔻 Destek: 3.590,00
🔺 Direnç: 3.610,00

Yatırım tavsiyesi değildir."""
TP = """🥇 XAUUSD | BUY ⬆️

✅ TP oldu · 3.605,00

Yatırım tavsiyesi değildir."""
IMG = "https://cdn4.cdn-telegram.org/file/test.jpg"


def page(body, mid=1, parent=None):
    attachment = (f'<a class="tgme_widget_message_reply" href="https://t.me/example/{parent}"></a>'
                  if parent else f'<a class="tgme_widget_message_photo_wrap" style="background-image:url(\'{IMG}\')"></a>')
    return f"""<div class="tgme_widget_message" data-post="example/{mid}">{attachment}
    <div class="tgme_widget_message_text">{body.replace(chr(10),'<br/>')}</div>
    <time datetime="2026-12-31T10:0{mid}:00+00:00"></time></div>"""


class Relay(unittest.TestCase):
    def setUp(self):
        self.rows=list(k.read_page(page(SIGNAL)+page(TP,2,1),"example"))
        self.now=self.rows[-1]["stamp"]+1
        self.event=dict(relay_id=1,relay_source="example",relay_image=IMG,
                        symbol="XAUUSD",side="BUY",tp="3.605,00",time=self.now-30,
                        link="https://x.com/Analizmasasi1/status/11")

    def test_first(self):
        from topics import tagged
        first=k.choose(self.rows[:1],[],self.now,"example")
        self.assertEqual(first["image"],IMG)
        self.assertIn("3.595,00",tagged(k.caption(first)))
        self.assertIsNone(k.choose(self.rows[:1],[],self.now+901,"example"))
        self.assertIsNone(k.choose(self.rows[:1],[self.event],self.now,"example"))

    def test_only_matched(self):
        self.assertIsNone(k.choose(self.rows,[],self.now,"example"))
        for change in [dict(tp="4"),dict(side="SELL"),dict(symbol="USD"),dict(link=""),dict(relay_id=4)]:
            self.assertIsNone(k.choose(self.rows,[dict(self.event,**change)],self.now,"example"))
        hit=k.choose(self.rows,[self.event],self.now,"example")
        self.assertIn(self.event["link"],k.caption(hit))
        self.assertIsNone(k.choose(self.rows,[self.event,dict(self.event,relay_id=2)],self.now,"example"))

    def test_reject(self):
        for msg in (TP.replace("TP","SL"),TP.replace("TP oldu","İptal"),SIGNAL.replace("85/100","60/100"),SIGNAL.replace("BUY","SELL")):
            self.assertIsNone(k.parse(msg))
        self.assertFalse(list(k.read_page(page(TP),"example")))
        self.assertFalse(list(k.read_page(page(SIGNAL).replace("cdn4.cdn-telegram.org","other.org"),"example")))

    def test_no_io_when_disabled(self):
        with patch.object(k,"LIVE",False),patch.object(k,"prepare") as mock:
            self.assertIsNone(k.replace_move({},None,self.now))
            mock.assert_not_called()

    @patch("requests.get")
    def test_draft(self,get):
        get.return_value=Mock(status_code=200,content=page(SIGNAL).encode())
        key,body,record=k.prepare({},self.now,"example")
        self.assertEqual(record["relay_image"],IMG)
        self.assertEqual(key,"karinca-example-1")
        self.assertIsNone(k.prepare({"seen":{key:1}},self.now,"example"))


    @patch("requests.get")
    def test_shared_slot(self,get):
        import sys
        get.return_value=Mock(status_code=200,content=page(SIGNAL).encode())
        pub=Mock()
        pub.submit.return_value=True
        with patch.dict(sys.modules,{"publisher":pub}),patch.object(k,"LIVE",True),patch.object(k,"SOURCE","example"):
            self.assertTrue(k.replace_move({},None,self.now))
            self.assertIn(IMG,pub.submit.call_args.args[4])
            pub.image_asset.assert_not_called()
            state={"events":[dict(self.event,relay_id=i) for i in (5,6,7)]}
            self.assertIsNone(k.replace_move(state,None,self.now))
            pub.submit.assert_called_once()

    def test_threshold_and_priority(self):
        bist=SIGNAL.replace("🥇 XAUUSD","🇹🇷 THYAO")
        for msg in [bist,SIGNAL]:
            for score in [70,79,80,81,90,100]:
                self.assertEqual(bool(k.parse(msg.replace("85/100",str(score)+"/100"))),score>80)
        rows=list(k.read_page(page(bist.replace("85/100","81/100"))+page(SIGNAL.replace("85/100","99/100"),2),"example"))
        winner=k.choose(rows,[],self.now,"example")
        self.assertEqual(winner["symbol"],"THYAO")
        self.assertIn("BIST",k.caption(winner))

    @patch("requests.get")
    def test_reserved(self,get):
        state={"events":[dict(self.event,relay_id=42)]}
        get.return_value=Mock(status_code=200,content=page(SIGNAL).encode())
        self.assertIsNone(k.prepare(state,self.now,"example"))
        get.return_value.content=page(SIGNAL.replace("🥇 XAUUSD","🇹🇷 ASELS")).encode()
        self.assertTrue(k.prepare(state,self.now,"example")[2]["bist"])

    @patch("requests.get")
    def test_tp_after_cap(self,get):
        state={"events":[self.event,dict(self.event,relay_id=6),dict(self.event,relay_id=7)]}
        get.return_value=Mock(status_code=200,content=page(TP,2,1).encode())
        draft=k.prepare(state,self.now,"example")
        self.assertIn(self.event["link"],draft[1])
        self.assertEqual(draft[2]["relay_parent"],1)

    @patch("requests.get")
    def test_redirect(self,get):
        get.side_effect=[Mock(status_code=302,headers={"Location":"/s/Example/"}),Mock(status_code=200,content=page(SIGNAL).encode())]
        self.assertTrue(k.prepare({},self.now,"example"))
        get.side_effect=[Mock(status_code=302,headers={"Location":"https://t.me/other"})]
        self.assertIsNone(k.prepare({},self.now,"example"))

    @patch("requests.get")
    def test_verified_reply(self,get):
        quote='<span class="tgme_widget_message_text">quoted signal</span>'
        html=page(TP,27,26).replace("example","Karincaislem").replace("</a>",quote+"</a>")
        author='<a class="tgme_widget_message_author_name" href="https://t.me/islemKarincasi_bot">Bot</a>'
        html=html.replace("<time",author+"<time").replace("10:027","10:27")
        get.return_value=Mock(status_code=200,content=html.encode())
        exists,row=k.message(27)
        self.assertTrue(exists)
        self.assertEqual(row["parent"],26)
        get.return_value.content=html.replace("islemKarincasi_bot","another_bot").encode()
        self.assertEqual(k.message(27),(True,None))

    @patch("karinca.message")
    def test_group_cursor(self,read):
        hit=dict(self.rows[0],mid=29)
        read.side_effect=lambda n:(True,hit) if n==29 else (False,None)
        state={}
        self.assertEqual(k.group_rows(state,self.now),[hit])
        self.assertEqual(state["karinca_cursor"],29)
        self.assertEqual(k.group_rows(state,self.now+901),[])

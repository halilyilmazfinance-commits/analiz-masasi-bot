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
            for score in [0,1,69,70,79,80,81,90,100]:
                self.assertEqual(bool(k.parse(msg.replace("85/100",str(score)+"/100"))),msg==bist or score>80)
        rows=list(k.read_page(page(bist.replace("85/100","70/100"))+page(SIGNAL.replace("85/100","99/100"),2),"example"))
        winner=k.choose(rows,[],self.now,"example")
        self.assertEqual(winner["symbol"],"THYAO")
        self.assertIn("BIST",k.caption(winner))

    @patch("requests.get")
    def test_reserved(self,get):
        state={"events":[dict(self.event,relay_id=42)]}
        state["events"].append(dict(self.event,relay_id=43))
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

    def test_delayed_and_sized_bist(self):
        from topics import tagged
        msg=SIGNAL.replace("🥇 XAUUSD","🇹🇷 THYAO")
        for size in ["SimpleFX referansı • 3.5 lot × 100 pay","Pay bazlı örnek • 230 adet"]:
            sized=msg.replace("📊",size+" • Brüt ±500,00 USD\n📊")
            self.assertTrue(k.parse(sized)["bist"])
            delayed="Gecikmeli analiz • Veri 12:34:10 TSİ • 15 dk gecikme\n"+sized.replace("📊","Giriş yayın sonrası teyit edilir. TP/SL takibi gecikmelidir.\n\n📊")
            row=k.parse(delayed)
            self.assertTrue(row["delayed"])
            self.assertIn("15 dk gecikmeli",tagged(k.caption(row)))
            self.assertTrue(k.parse(delayed.replace("85/100","80/100")))
        hit=k.parse("Gecikmeli BIST analizi • Giriş sonrası teyit\n"+TP.replace("🥇 XAUUSD","🇹🇷 THYAO"))
        self.assertTrue(hit["closed"] and hit["delayed"])

    def test_priority_before_normal_wait(self):
        import sys
        s={"sources":{"ok":1},"last_sent":self.now-20}
        room=Mock(return_value=1)
        with patch.dict(sys.modules,{"engagement":Mock(room=room),"macro_feed":Mock(holding=lambda s,t:False)}),patch.object(k,"replace_move",return_value=True) as relay:
            self.assertTrue(k.first_bist(s,None,self.now,12))
            relay.assert_called_once_with(s,None,self.now,bist_only=True)
            room.return_value=0
            self.assertFalse(k.first_bist(s,None,self.now,12))
            room.return_value=1
            s["pending"]={"event":"test"}
            self.assertFalse(k.first_bist(s,None,self.now,12))
            relay.assert_called_once()

    @patch("requests.get")
    def test_priority_excludes_other(self,get):
        get.return_value=Mock(status_code=200,content=page(SIGNAL).encode())
        self.assertIsNone(k.prepare({},self.now,"example",bist_only=True))
        get.return_value.content=page(SIGNAL.replace("🥇 XAUUSD","🇹🇷 ASELS")).encode()
        self.assertTrue(k.prepare({},self.now,"example",bist_only=True)[2]["bist"])
        self.assertEqual(k.reserve_bist([]),1)
        self.assertEqual(k.reserve_bist([dict(relay_source=k.SOURCE,bist=True)]),0)

    def test_inline_delay_v711(self):
        from topics import tagged
        msg=SIGNAL.replace("🥇 XAUUSD","🇹🇷 THYAO").replace("BUY ⬆️","BUY ⬆️ · 15 dk gecikmeli")
        row=k.parse(msg)
        self.assertTrue(row["bist"] and row["delayed"])
        self.assertIn("15 dk gecikmeli",tagged(k.caption(row)))
        self.assertTrue(k.parse(msg.replace("85/100","80/100")))
        self.assertFalse(k.parse(msg.replace("🇹🇷","🥇")))
        self.assertTrue(k.parse(msg.replace("85/100","81/100")))

    def test_v711_tp_from_original(self):
        signal=dict(self.rows[0],bist=True,symbol="THYAO",delayed=True,delay="15")
        reply=dict(self.rows[1],symbol="THYAO",delayed=False)
        event=dict(self.event,symbol="THYAO",relay_source="Karincaislem",bist=True)
        with patch.object(k,"group_rows",return_value=[reply]),patch.object(k,"message",return_value=(True,signal)):
            draft=k.prepare({"events":[event]},self.now,"Karincaislem")
            self.assertIn("Gecikmeli BIST",draft[1])
            self.assertIn(event["link"],draft[1])

    @patch("requests.get")
    def test_bist_without_minimum(self,get):
        msg=SIGNAL.replace("🥇 XAUUSD","🇹🇷 THYAO").replace("85/100 ⭐⭐","0/100")
        get.return_value=Mock(status_code=200,content=page(msg).encode())
        _,body,record=k.prepare({},self.now,"example",bist_only=True)
        self.assertEqual(record["score"],"0")
        self.assertIn("0/100",body)
        self.assertFalse(k.parse(msg.replace("0/100","101/100")))
        self.assertFalse(k.parse(msg.replace("🇹🇷 THYAO","🇺🇸 AAPL")))

    @patch("karinca.message")
    def test_tavhl_first_pass(self,read):
        from publisher import submit
        import publisher
        signal=dict(self.rows[0],symbol="TAVHL",score="74",mid=29,
                    bist=True,delayed=True,delay="15",stamp=self.now-840)
        state={"sources":{"ok":1},"seen":{},"karinca_cursor":28,"events":[]}
        read.side_effect=[(True,signal)]+[(False,None)]*3
        with patch.object(publisher,"channel",return_value={"id":"mock"}),patch.object(
                publisher,"gql",return_value={"createPost":{"post":{"id":"mock","status":"pending"}}}) as api:
            self.assertTrue(k.first_bist(state,lambda s:None,self.now,12))
            self.assertIn("#TAVHL",state["pending"]["text"])
            self.assertEqual(read.call_count,4)
            self.assertFalse(k.first_bist(state,lambda s:None,self.now+5,12))
            api.assert_called_once()

    @patch("karinca.message")
    def test_no_late_or_finished_entry(self,read):
        signal=dict(self.rows[0],symbol="TAVHL",mid=29,bist=True,stamp=self.now-840)
        reply=dict(self.rows[1],symbol="TAVHL",mid=30,parent=29)
        for rows in [[signal,reply],[dict(signal,stamp=self.now-901)]]:
            with patch.object(k,"group_rows",return_value=rows):
                self.assertIsNone(k.prepare({},self.now,"Karincaislem",True))
        read.assert_not_called()

    def test_bist_backup(self):
        from scan_clock import bist_backup,due
        now=1798711200+420
        s={"sources":{"ok":1},"scan_clock":{"started":now-420}}
        self.assertFalse(due(now,now-420,"schedule"))
        self.assertTrue(bist_backup(now,s))
        self.assertFalse(bist_backup(now,dict(s,karinca_checked=now-20)))
        self.assertFalse(bist_backup(now,dict(s,pending={"id":1})))

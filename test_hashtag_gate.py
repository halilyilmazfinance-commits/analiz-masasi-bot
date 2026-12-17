import unittest
from unittest.mock import patch
from topics import tagged,hashtags
from quality import x_weight
from publisher import submit

class HashtagGate(unittest.TestCase):
    def test_topics(self):
        for text,required in [
            ("BIST 100 gündemi",{"BIST","Borsa","Hisse","HisseSenedi","Piyasa"}),
            ("Altın fiyatları",{"Altın","Gümüş","Kuyumcu"}),
            ("Fed faiz toplantısı",{"Fed","Faiz"}),
            ("Akşam özeti\n• KUVVA bedelsiz sermaye artırımı https://example.com/"+"a"*250+"\n• EUPWR ihalesi https://example.net/"+"b"*320,{"KUVVA","EUPWR","BIST"}),
            ("Bitcoin ve işlem hacmi",{"BTC","Bitcoin"})]:
            out=tagged(text)
            tags=hashtags(out)
            self.assertTrue(required<=set(tags))
            self.assertTrue(10<=len(tags)<=15)
            self.assertLessEqual(x_weight(out),280)
            self.assertTrue(out.startswith(text))
            self.assertEqual(len(tags),len({t.casefold() for t in tags}))

    def test_all_paths(self):
        for kind in ["soru","özet","haber","tepki","eğitim","hareket","veri analizi"]:
            s={}
            record=dict(kind=kind,image=True,series="ornek-1")
            with patch("publisher.gql",side_effect=RuntimeError("offline")) as gql:
                with self.assertRaisesRegex(RuntimeError,"offline"):
                    submit(s,lambda s:None,"test","Fed faiz kararı #Borsa #Borsa","image",{"id":"x"},record)
                content=s["pending"]["text"]
                self.assertIn("#Fed",content)
                self.assertNotIn("#Borsa",content)
                self.assertTrue(10<=len(hashtags(content))<=15)
                self.assertEqual(record["tags"],["#"+t for t in hashtags(content)])
                gql.assert_called_once()

    def test_no_room(self):
        with patch("publisher.gql") as gql:
            s={}
            self.assertFalse(submit(s,None,"test","Altın "*48,"",{},dict(kind="haber")))
            self.assertNotIn("pending",s)
            gql.assert_not_called()

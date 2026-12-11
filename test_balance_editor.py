import unittest
from balance_editor import drafts
from post_format import build
def row(key,title,summary):
    return dict(id=key,title=title,summary=summary,owner=key,source=key,wire="",stamp=100,primary=False,url="https://example.org/"+key)

class BalanceTests(unittest.TestCase):
    def test_independent_sources_and_variants(self):
        a=row("a","Bakan Bolat cari dengeyi değerlendirdi","Böylece cari işlemler dengesinde art arda dört ay fazla verilmiştir.")
        b=row("b","Cari işlemler hesabı art arda dört ay fazla verdi","")
        result=next(drafts([a,b]))
        self.assertTrue(build(a,result))
        self.assertEqual(list(drafts([a])),[])
        self.assertEqual(list(drafts([a,dict(b,owner="a")])),[])
    def test_conflict_is_rejected(self):
        a=row("a","Cari işlemler hesabı art arda dört ay fazla verdi","")
        b=row("b","Cari işlemler dengesinde art arda dört ay açık verildi","")
        self.assertEqual(list(drafts([a,b])),[])

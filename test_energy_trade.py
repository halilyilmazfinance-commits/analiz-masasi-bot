import unittest
from energy_trade import drafts
from editorial_assurance import audit
from scan_clock import due

def item(i,summary):
    return dict(id=str(i),title='Enerji raporu '+str(i),summary=summary,owner=str(i),source=str(i),
                wire='',primary=False,stamp=100+i,url='https://example.org/'+str(i))

class TradeTests(unittest.TestCase):
    def test_backup(self):
        self.assertFalse(due(1440,1020,'backup'))
        self.assertTrue(due(2340,1020,'backup'))

    def test_period_and_conflict(self):
        a=item(1,"Türkiye'nin LPG ithalatı, ekimde geçen yılın aynı ayına göre yüzde 27,81 artarak 321 bin 145 ton oldu.")
        b=item(2,"Türkiye’nin LPG ithalatı ekimde yıllık bazda yüzde 27,81 artarak 321 bin 145 tona ulaştı.")
        x=next(drafts([a,b]))
        audit(a,x)
        self.assertEqual(x['products'][0]['direction'],'belirsiz')
        for c in (dict(b,owner='1'),dict(b,summary=a['summary']),dict(b,wire='aa'),dict(b,summary=b['summary'].replace('ekimde','martta'))):
            self.assertFalse(list(drafts([a,c])))
        self.assertFalse(list(drafts([a,b,item(3,b['summary'].replace('27,81','10'))])))

    def test_encoded_apostrophe(self):
        from energy_trade import normalize_source
        row=item(4,'Türkiye&amp;#039;nin ithalatı yüzde 0,32 azaldı')
        normalize_source(row)
        self.assertEqual(row['summary'],"Türkiye'nin ithalatı yüzde 0,32 azaldı")

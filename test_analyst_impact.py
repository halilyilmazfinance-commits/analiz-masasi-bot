import unittest
from event_desk import releases, official
from post_format import build
from test_event_desk import item

class ImpactCases(unittest.TestCase):
    def test_bank_is_issuer_specific(self):
        a=item("a","Garanti BBVA sendikasyon kredisi sağladı",primary=True)
        d=next(releases([a],set()))
        body=build(a,d)[0][0]
        self.assertIn("Garanti BBVA hissesi ↔️",body)
        self.assertIn("net faiz marjına",body)

    def test_fed_hike_and_cut(self):
        for verb,fx,gold in (("raise","⬆️","⬇️"),("lower","⬇️","⬆️")):
            a=item("f","Federal Reserve issues FOMC statement","Federal Reserve",True,
                   "The Committee decided to "+verb+" the target range for the federal funds rate.")
            d=official(a)
            body=build(a,d)[0][0]
            self.assertIn("\nDXY "+fx,body)
            self.assertIn("\nOns altın "+gold,body)

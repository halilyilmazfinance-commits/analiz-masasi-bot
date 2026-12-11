import unittest
from unittest.mock import patch
from close_editor import select_close
from event_desk import grouped_shortlist

class RecoveryTests(unittest.TestCase):
    def test_close_inside_summary(self):
        row=dict(id="a",title="Borsa İstanbul'da gün sonu",summary="BIST 100 günü yüzde 0,4 yükselişle kapattı.",
                 owner="official",source="official",primary=True,stamp=100,url="https://example.org/a",wire="")
        self.assertTrue(select_close([row]))
    def test_forecast_is_not_a_close(self):
        row=dict(id="a",title="Borsa tahmini",summary="Analistler BIST 100 günü yüzde 0,4 yükselişle kapattı ifadesini yarın için bekleniyor diye tartıştı.",
                 owner="official",source="official",primary=True,stamp=100,url="https://example.org/a",wire="")
        self.assertFalse(select_close([row]))

import unittest
from public_copy import clean
from radar import commentary,caption
class PublicCopy(unittest.TestCase):
    def test_diagnostics(self):
        for msg in ("Neden doğrulanamadı.","EK GÖSTERGE DOĞRULANMADI","Teyit edilemedi","Veri yok"):
            self.assertFalse(clean(msg))
    def test_btc(self):
        row={"start":1797287280,"end":1797288180,"values":[46260.32,46264.92,46265.35,46301.14,46288.16,46233.49,45838.69,45660.52,45688.11,45788.72,45824.68,45681.15,45759.98,45710.56,45683.94,45703.44],"change":-1.2038,"source":"Coinbase","asset":"Bitcoin","context":{},"headlines_checked":1,"related":""}
        self.assertTrue(clean(commentary(row)))
        self.assertIn("01:33–01:34",commentary(row)[1])
        self.assertIn("556,88",commentary(row)[0])
        self.assertIn("45.703,44",caption(row,"Bitcoin","#BTC"))
        self.assertTrue(clean(caption(row,"Bitcoin","#BTC")))

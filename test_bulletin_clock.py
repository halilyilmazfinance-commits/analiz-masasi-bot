import unittest
from unittest.mock import patch
from bulletin_clock import slot,waiting,check,TR,datetime
class Clock(unittest.TestCase):
    def test_recovery(self):
        for h,m,kind in [(9,55,"morning"),(10,0,"morning"),(11,59,"morning"),(20,25,"evening"),(22,59,"evening")]:
            now=datetime(2026,12,18,h,m,tzinfo=TR).timestamp()
            name,key,t=slot(now)
            self.assertEqual(name,kind)
            self.assertTrue(waiting({},now))
            self.assertFalse(waiting({"seen":{key:t}},now))
            with patch("x_brief.scheduled" if kind=="morning" else "evening.run",return_value=True) as send:
                self.assertTrue(check({},lambda s:None,now,12,lambda msg:True))
                self.assertEqual(send.call_args.kwargs["ready_at"],t)
                self.assertTrue(check({"pending":{"event":key}},None,now,12,None))
                send.assert_called_once()
    def test_expiry(self):
        for h in (9,12,20,23):
            self.assertFalse(slot(datetime(2026,12,18,h,0,tzinfo=TR).timestamp()))

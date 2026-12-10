import unittest
from datetime import datetime
from operations import weekly_entries

class WeeklyCalendarTests(unittest.TestCase):
    def test_currency_period_and_offset(self):
        day="2026-12-10T08:30:00-05:00"
        now=datetime.fromisoformat(day).timestamp()
        rows=[dict(country=c,title=t,date=d) for c,t,d in [
            ("USD","CPI m/m",day),("USD","Core CPI m/m",day),("CAD","CPI m/m",day),
            ("USD","CPI y/y","2026-12-10T08:30:00"),("USD","CPI m/m","2026-11-10T08:30:00-05:00")]]
        self.assertEqual(weekly_entries(rows,now),[{"name":"Consumer Price Index","stamp":now}])

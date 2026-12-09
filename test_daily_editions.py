import unittest
from datetime import datetime
from unittest.mock import Mock
from engagement import candidate, ISTANBUL
from daily_editions import edition, analysis

def ts(day,hour):
    return datetime(2026,12,day,hour,tzinfo=ISTANBUL).timestamp()

class PlanTests(unittest.TestCase):
    def test_two_slots_and_weekly_experience(self):
        morning=ts(8,10)
        state={"seen":{}}
        first=candidate(state,morning,9)
        state["seen"][first[0]]=morning
        self.assertFalse(candidate(state,ts(8,16),9))
        second=candidate(state,ts(8,18),9)
        self.assertIn("discussion-exp-",second[0])
        state["seen"][second[0]]=ts(8,18)
        self.assertFalse(candidate(state,ts(8,23),9))

    def test_poll_and_budget(self):
        s={"seen":{"discussion-old":ts(9,10)}}
        self.assertIn("A)",candidate(s,ts(9,18),9)[1])
        s["pending"]={"phase":"transmitting"}
        self.assertIsNone(candidate(s,ts(9,18),9))

    def test_briefs_require_sources_and_comparison(self):
        s={"calendar":[{"name":"Consumer Price Index","stamp":ts(9,16)}]}
        self.assertIn("16.00",edition(s,ts(9,8),9)[1])
        self.assertFalse(edition({},ts(9,19),9))
        self.assertIn("25 baz puan",analysis({"facts":[("Önceki","%4,25"),("Karar","%4,50")]}))
        self.assertFalse(analysis({"facts":[("İstihdam değişimi","150.000")]}))

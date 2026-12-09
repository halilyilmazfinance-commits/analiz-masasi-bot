import os
import time
import unittest
from unittest.mock import Mock, patch
import bot
from newsroom import evidence_ok
from post_format import build
from quality import validate


class EditorFallbackTests(unittest.TestCase):
    def test_quota_and_outage(self):
        item = dict(id="a", source="BLS", primary=True, title="Employment Situation",
                    summary="Total nonfarm payroll employment rose by 120,000 in November.",
                    url="https://example.org/jobs")
        state = {"events": [], "gemini": [time.time()-500]*24}
        limited = Mock(status_code=429, headers={})
        limited.json.return_value = {"error":{"details":[{"retryDelay":"1800s"}]}}
        ok = Mock(status_code=200)
        ok.json.return_value = {"candidates":[{"content":{"parts":[{"text":'{"id":"a"}'}]}}]}
        with patch.dict(os.environ, GEMINI_FREE_TIER="true", GEMINI_API_KEY="test", GEMINI_FREE_BACKUP_MODEL="test-backup"), patch.object(bot,"save"):
            with patch.object(bot.requests,"post",side_effect=[limited,ok]) as api:
                self.assertEqual(bot.editorial(state,[item],"haber","yok"), {"id":"a"})
                self.assertEqual(api.call_count,2)
                self.assertGreater(max(state["gemini_model_after"].values()),time.time()+1799)
            with patch.object(bot.requests,"post") as api:
                draft = bot.editorial(state,[item],"haber","yok")
                api.assert_not_called()
                self.assertTrue(validate(item,draft))
                self.assertTrue(evidence_ok(item,[item],draft["evidence"]))
                self.assertTrue(build(item,draft)[0])
            with patch.object(bot.requests,"post",side_effect=bot.requests.Timeout) as api:
                self.assertEqual(bot.editorial({"events":[]},[item],"haber","yok")["id"],"a")
                self.assertEqual(api.call_count,2)

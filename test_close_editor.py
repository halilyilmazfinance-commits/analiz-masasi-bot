import json
import time
import unittest
from contextlib import ExitStack
from unittest.mock import patch

import bot
from close_editor import select_close


def row(key, title, primary=False, stamp=None):
    return dict(id=key, source=key, owner=key, title=title, summary="", primary=primary,
                url="https://example.org/"+key, wire="", stamp=stamp or time.time()-10)


class CloseEditorTests(unittest.TestCase):
    def test_whole_pool_and_independent_confirmation(self):
        pool = [row(str(i), "Market update") for i in range(60)]
        a = row("a", "BIST 100 endeksi günü yüzde 2 yükselişle kapattı")
        b = row("b", "BIST 100 endeksi işlem gününü yüzde 2 yükselişle tamamladı")
        self.assertFalse(select_close(pool+[a]))
        self.assertFalse(select_close(pool+[a,dict(b,owner="a")]))
        self.assertFalse(select_close(pool+[a,dict(b,title=b["title"].replace("2","3"))]))
        self.assertIn(select_close(pool+[a,b])["id"], ("a","b"))
        self.assertFalse(select_close([row("c","Nasdaq Composite could close up 2%", True)]))

    def test_measured_release_and_forecast(self):
        report = row("gold","Altın üretimi yüzde 4 arttı",True)
        self.assertEqual(select_close([report])["products"][0]["asset"],"XAUUSD")
        self.assertFalse(select_close([dict(report,primary=False)]))
        self.assertFalse(select_close([dict(report,title="Altın üretimi tahmini yüzde 4 arttı")]))

    def run_news(self, pool, valid):
        state = dict(seen={}, events=[], sources={}, calls=[])
        with ExitStack() as stack:
            mock = lambda name, **kw: stack.enter_context(patch(name, **kw))
            mock("bot.STATE").read_text.return_value=json.dumps(state)
            mock("bot.Path.read_text", return_value="[]")
            mock("bot.scan", return_value=pool)
            mock("bot.save")
            mock("operations.update_calendar")
            mock("operations.alerts")
            mock("reporting.report")
            mock("engagement.candidate",return_value=None)
            mock("bot.editorial",return_value={"id":pool[0]["id"]})
            mock("offline.local_item",side_effect=ValueError("fixture"))
            metrics=mock("reporting.collect_metrics")
            publish=mock("publisher.publish",return_value=False)
            gql=mock("publisher.gql")
            reconcile=mock("publisher.reconcile")
            bot.main()
            if valid:
                self.assertEqual(publish.call_args.args[2]["id"], pool[-1]["id"])
                publish.assert_called_once()
            else:
                publish.assert_not_called()
            gql.assert_not_called()
            reconcile.assert_not_called()
            metrics.assert_not_called()

    def test_no_buffer_on_failure(self):
        self.run_news([row("x","Market update")], False)

    def test_rejected_online_and_failed_local_reach_full_reserve_pool(self):
        self.run_news([row(str(i),"Market update") for i in range(55)] +
                      [row("z","Nasdaq Composite closed up 2%",True)], True)

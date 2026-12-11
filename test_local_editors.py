import unittest
import time
from contextlib import ExitStack
from unittest.mock import patch
from rate_editor import drafts as rates
from flow_editor import drafts as flows
from local_editors import drafts, guarded, editors
from editorial_assurance import audit
from offline import local_drafts
from close_editor import close_drafts

def row(key, title, summary='', primary=True):
    return dict(id=key,title=title,summary=summary,primary=primary,owner=key,
                source=key,wire='',stamp=100,url='https://example.org/'+key)

class LocalEditorsTests(unittest.TestCase):
    def test_four_editors(self):
        self.assertEqual(len(editors()),4)

    def test_rate_decisions_pass_publication_audit(self):
        for bank in ('TCMB','Fed','ECB','İngiltere Merkez Bankası'):
            for decision in ('25 baz puan indirerek yüzde 4,25’e çekti',
                             'yüzde 4,25 seviyesinde sabit tuttu',
                             'yüzde 4,25’e yükseltti'):
                with self.subTest(bank=bank,decision=decision):
                    r=row('a',bank+' politika faizini '+decision+'.')
                    x=next(rates([r]))
                    audit(r,x)
                    self.assertEqual(x['products'][0]['direction'],'belirsiz')

    def test_forecast_history_conflict_and_secondary_without_confirmation(self):
        title='TCMB politika faizini yüzde 40 seviyesinde sabit tuttu'
        for r in (row('a','Geçen ay '+title), row('a',title+' beklentisi var'),row('a',title,primary=False)):
            self.assertEqual(list(rates([r])),[])
        self.assertEqual(list(rates([row('a',title),row('b',title.replace('40','42'))])),[])

    def test_independent_rate_confirmation(self):
        a=row('a','Faiz kararı açıklandı','TCMB politika faizini yüzde 40 seviyesinde sabit tuttu.',False)
        b=row('b','Para politikası kararı','TCMB politika faizini yüzde 40 düzeyinde korudu.',False)
        self.assertTrue(list(rates([a,b])))
        self.assertFalse(list(rates([a,dict(b,owner='a')])))

    def test_flows_and_inventory_pass_audit(self):
        for title in ('Dün spot Bitcoin ETF’lerine 250 milyon dolar net giriş oldu.',
                      'Bu hafta spot Ethereum fonlarından 2 milyar dolar net çıkış kaydedildi.',
                      'ABD ham petrol stokları haftalık bazda 2,5 milyon varil azaldı.'):
            r=row('a',title)
            x=next(flows([r]))
            audit(r,x)

    def test_flow_forecast_conflict_and_missing_evidence(self):
        title='Dün spot Bitcoin ETF’lerine 250 milyon dolar net giriş oldu'
        for r in (row('a',title+' tahmini'),row('a',title,primary=False)):
            self.assertFalse(list(flows([r])))
        self.assertFalse(list(flows([row('a',title),row('b',title.replace('250','300'))])))

    def test_editor_exception_does_not_stop_next_editor(self):
        def broken(items):
            raise RuntimeError('bad source')
        def good(items):
            yield {'id':'ok'}
        status={}
        with patch('local_editors.editors',return_value=(('broken',broken),('good',good))):
            self.assertEqual(list(drafts([],status)),[('good',{'id':'ok'})])
        self.assertEqual(status['broken']['status'],'hata')

    def test_existing_editors_offer_more_than_one_candidate(self):
        a=row('a','TCMB faizi sabit tuttu')
        b=row('b','Fed faizi indirdi')
        self.assertEqual(len(list(local_drafts([a,b]))),2)
        a=row('a','BIST 100 günü yüzde 1 yükselişle kapattı.')
        b=row('b','Nasdaq Composite closed up 2 percent.')
        self.assertEqual(len(list(close_drafts([a,b]))),2)

    def run_news(self, items, submissions=0, monthly=False):
        import bot
        now=time.time()
        state=dict(seen={},events=[],sources={},calls=[],calendar=[],
                   submissions=[now-86400 if monthly else now]*submissions)
        items=[dict(r,stamp=now-30) for r in items]
        with ExitStack() as stack:
            mock=lambda name,**kwargs:stack.enter_context(patch(name,**kwargs))
            mock('bot.NOW',new=now)
            mock('bot.save')
            mock('bot.Path.read_text',return_value='[]')
            mock('operations.daily_budget',return_value=12)
            mock('bot.editorial',return_value={})
            mock('reporting.collect_metrics')
            mock('publisher.reconcile')
            publish=mock('publisher.publish',return_value=False)
            gql=mock('publisher.gql')
            gemini=mock('bot.requests.post')
            bot.news(state,items)
            gemini.assert_not_called()
            gql.assert_not_called()
            return publish,state

    def test_quality_news_after_seven_posts_and_two_reserved_questions(self):
        publish,_=self.run_news([row('a','Dün spot Bitcoin ETF’lerine 250 milyon dolar net giriş oldu.')],7)
        publish.assert_called_once()

    def test_day_and_month_caps_still_hold(self):
        r=row('a','Dün spot Bitcoin ETF’lerine 250 milyon dolar net giriş oldu.')
        publish,state=self.run_news([r],10)
        publish.assert_not_called()
        self.assertIn('Günlük yayın kotası',state['last_news_scan']['reasons'])
        publish,state=self.run_news([r],358,monthly=True)
        publish.assert_not_called()
        self.assertIn('Aylık yayın kotası',state['last_news_scan']['reasons'])

    def test_bad_first_local_candidate_continues_to_second(self):
        a=row('a','Nasdaq Composite closed up 2 percent.')
        b=row('b','BIST 100 günü yüzde 1 yükselişle kapattı.')
        from editorial_assurance import audit as real_audit
        from post_format import FormatError
        def selective(item,draft):
            if item['id']=='a':
                raise FormatError('Rejected first candidate')
            return real_audit(item,draft)
        with patch('editorial_assurance.audit',side_effect=selective):
            publish,_=self.run_news([a,b])
        self.assertEqual(publish.call_args.args[2]['id'],'b')

    def test_all_editors_empty_does_not_publish(self):
        publish,state=self.run_news([row('a','Açıklama bekleniyor')])
        publish.assert_not_called()
        for label,_ in editors():
            self.assertIn(label,state['local_editor_status'])

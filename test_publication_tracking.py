import json
import time
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, Mock
from critical_watch import update, watch
from story_trace import record, trace_editor
from tcmb_watch import entries, check, stamp

class TrackingTests(unittest.TestCase):
    def test_x_receipt_survives_expiry_and_repairs_old_reports(self):
        from story_trace import observe
        item=dict(id='story',title='Cari denge',url='https://example.org/a',stamp=1000)
        state={}
        link='https://twitter.com/Analizmasasi1/status/2131443913487450527'
        record(state,item,'X','yayımlandı',link,1100)
        record(state,item,'Tarama','süresi doldu','Eski',24000)
        row=state['story_decisions']['story']
        self.assertEqual(row['status'],'yayımlandı')
        row.update(status='tekrar',reason='Eski',retry_at=25000)
        observe(state,[],24000)
        self.assertEqual((row['status'],row['reason'],row['retry_at']),('yayımlandı',link,None))

    def test_event_survives_calendar_expiry_and_needs_x_receipt(self):
        state={'calendar':[{'name':'Consumer Price Index','stamp':1000}]}
        update(state,3000)
        key=next(iter(state['release_ledger']))
        state['calendar']=[]
        state['pending']={'record':{'story_key':key}}
        update(state,90000)
        self.assertEqual(state['release_ledger'][key]['status'],'doğrulandı, teslimat bekleniyor')
        state['events']=[{'story_key':key,'time':2000,'link':'https://example.org/not-x'}]
        update(state,90000)
        self.assertNotEqual(state['release_ledger'][key]['status'],'yayımlandı')
        state['events'][0]['link']='https://x.com/Analizmasasi1/status/123'
        update(state,90000)
        self.assertEqual(state['release_ledger'][key]['status'],'yayımlandı')
        state['events']=[]
        update(state,100000)
        self.assertEqual(state['release_ledger'][key]['status'],'yayımlandı')

    def test_alerts_throttled_even_when_delivery_fails(self):
        s={'calendar':[{'name':'FOMC statement','stamp':100000}], 'calendar_status':'ok'}
        notify=Mock(return_value=False)
        watch(s,102000,notify)
        watch(s,102500,notify)
        self.assertEqual(notify.call_count,1)
        watch(s,124000,notify)
        self.assertEqual(notify.call_count,2)

    def test_story_reason_and_retry_expiry(self):
        item=dict(id='a',title='Haber',url='https://example.org/a',stamp=1000)
        s={}
        record(s,item,'Birinci','reddedildi','Bağımsız teyit eksik',2000)
        self.assertIn('Bağımsız kaynak',s['story_decisions']['a']['retry_condition'])
        record(s,item,'İkinci','reddedildi','Yayın aralığı',22000,23000)
        self.assertIsNone(s['story_decisions']['a']['retry_at'])
        self.assertEqual(len(s['story_decisions']['a']['editors']),2)

    def test_no_draft_is_not_reported_as_unknown_editor_evaluation(self):
        item=dict(id='a',title='Haber',url='https://example.org/a',stamp=1000)
        s={}
        list(trace_editor(s,[item],'Yerel',iter([]),2000))
        self.assertEqual(s['story_decisions']['a']['editors']['Yerel']['reason'],'Yayına uygun taslak sunmadı')

    def test_tcmb_only_decision_column_and_dated_link(self):
        now=stamp('10 Aralık 2026')+60
        table='<table><tr><td>Para Politikası Kurulu Toplantı Kararı</td><td>Toplantı Özeti</td></tr><tr><td>10 Aralık 2026</td><td>17 Aralık 2026</td></tr></table>'
        calendar=entries(table,now)
        self.assertEqual(len(calendar),1)
        real=next(c for c in json.loads(Path('replay_cases.json').read_text()) if c['expect']=='tcmb')['item']
        calls=[]
        def get(url,**kwargs):
            calls.append(url)
            text='<a href="/wps/wcm/connect/tr/tcmb+tr/main+menu/duyurular/basin/2026/duy2026-53">10 Aralık 2026</a>' if '/PPK/' in url else real['summary']
            return SimpleNamespace(status_code=200,text=text)
        s={'calendar':calendar}
        self.assertEqual(check(s,[],now,get)[0]['source'],'TCMB')
        self.assertEqual(check(s,[],now+30,get),[])
        self.assertEqual(len(calls),2)

class ReplayTests(unittest.TestCase):
    def test_recorded_sources_through_actual_selection_without_network(self):
        import bot
        cases=json.loads(Path('replay_cases.json').read_text())
        reviewed=Path('reviewed.json').read_text()
        for case in cases:
            with self.subTest(case=case['expect']):
                now=time.time()
                item=dict(case['item'],stamp=now-30)
                state=dict(seen={},events=[],sources={},calls=[],calendar=[],submissions=[])
                with ExitStack() as stack:
                    mock=lambda name,**kw:stack.enter_context(patch(name,**kw))
                    mock('bot.NOW',new=now)
                    mock('bot.save')
                    mock('bot.Path.read_text',return_value=reviewed)
                    mock('bot.editorial',return_value={})
                    mock('reporting.collect_metrics')
                    mock('publisher.reconcile')
                    publish=mock('publisher.publish',return_value=False)
                    network=mock('requests.sessions.Session.request',side_effect=AssertionError('Replay must be offline'))
                    bot.news(state,[item])
                    network.assert_not_called()
                if case['expect']=='reject':
                    publish.assert_not_called()
                    self.assertIn(item['id'],state['story_decisions'])
                else:
                    publish.assert_called_once()
                    draft=publish.call_args.args[3]
                    self.assertTrue(draft['story_key'].startswith(case['expect']))
                    self.assertEqual(draft['products'][0]['direction'],'belirsiz')
                    self.assertIn('Doğrulama',state['story_decisions'][item['id']]['editors'])

    def test_gemini_503_still_returns_local_release(self):
        import bot
        import os
        item=next(c['item'] for c in json.loads(Path('replay_cases.json').read_text()) if c['expect']=='cpi')
        # The direct editor fallback supports payroll as well as failed API requests.
        item=dict(item,title='Employment Situation',summary='Total nonfarm payroll employment rose by 120,000 in November.')
        response=Mock(status_code=503,headers={})
        with patch.dict(os.environ,GEMINI_FREE_TIER='true',GEMINI_API_KEY='fixture'),patch('bot.save'),patch('bot.requests.post',return_value=response) as request:
            draft=bot.editorial({'events':[]},[item],'haber','yok')
        self.assertEqual(draft['id'],item['id'])
        self.assertEqual(request.call_count,2)

    def test_conflicting_cpi_never_reaches_buffer(self):
        from event_desk import secondary_releases
        base=dict(source='a',owner='a',primary=False,wire='',stamp=1000,url='https://example.org/a',summary='')
        a=dict(base,id='a',title='ABD TÜFE Kasım ayında aylık yüzde 0,1 arttı')
        b=dict(base,id='b',owner='b',url='https://example.org/b',title='ABD TÜFE Kasım ayında aylık yüzde 0,3 arttı')
        reasons=set()
        self.assertEqual(list(secondary_releases([a,b],reasons)),[])
        self.assertIn('Kaynak rakamları uyuşmuyor',reasons)

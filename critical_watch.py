"""Persistent release-to-X lifecycle; receipt required, alerts throttled."""
import re
from event_desk import topic, release_id

LINK=re.compile(r'https://(?:www\.)?(?:x|twitter)\.com/(?:i/(?:web/)?|[\w]+/)status/\d+(?:\?.*)?$')

def update(state,now):
    ledger=state.setdefault('release_ledger',{})
    for entry in state.get('calendar',[]):
        family=topic({'title':entry['name']})
        if family:
            key=release_id(family,entry['stamp'])
            ledger.setdefault(key,dict(name=entry['name'],stamp=entry['stamp'],family=family,origin='takvim'))
    # Actual official dated releases can establish an event even if calendar feeds fail.
    for item in state.get('queue',[]):
        family=topic(item)
        if family not in ('cpi','ppi','payroll','fed','tcmb') or not item.get('primary'):
            continue
        from event_desk import official
        if not official(item): continue
        key=release_id(family,item['stamp'])
        ledger.setdefault(key,dict(name=item['title'],stamp=item['stamp'],family=family,origin='resmî bülten'))
    pending=state.get('pending') or {}
    for key,row in ledger.items():
        family=row.get('family') or key.split(':')[0]
        row['family']=family
        event=next((e for e in state.get('events',[]) if e.get('story_key')==key and LINK.fullmatch(e.get('link',''))),None)
        candidates=[i for i in state.get('queue',[]) if topic(i)==family and row['stamp']<=i['stamp']<=row['stamp']+21600]
        decisions=[state.get('story_decisions',{}).get(i['id'],{}) for i in candidates]
        confirmed=any(any(v.get('status')=='teyitli' for v in d.get('editors',{}).values()) for d in decisions)
        waiting=(pending.get('record') or {}).get('story_key')==key
        receipt=row.get('link','')
        if event:
            row.update(status='yayımlandı',link=event['link'],delay=round(event['time']-row['stamp']),reason='')
        elif LINK.fullmatch(receipt):
            row['status']='yayımlandı'
        else:
            status='doğrulandı, teslimat bekleniyor' if waiting else 'teyit edildi' if confirmed else 'veri adayı geldi' if candidates else 'bekleniyor' if now<row['stamp']+1800 else 'gecikti'
            row.update(status=status,link='',delay=None,
                       reason='; '.join(sorted({d.get('reason','') for d in decisions if d.get('reason')})) or 'Açıklanan veri ve X yayın kanıtı bekleniyor')
        row['checked_at']=now
    state['release_ledger']={k:v for k,v in ledger.items() if now-v['stamp']<90*86400}

def watch(state,now,notify):
    update(state,now)
    messages=[]
    for key,row in state['release_ledger'].items():
        age=now-row['stamp']
        if row['status']=='yayımlandı' or not 1800<=age<=7*86400:
            continue
        if now-row.get('alert_attempt',0)<21600:
            continue
        messages.append((key,row))
    if messages:
        text='Analiz Masası • Kritik yayın takibi\n'+'\n'.join(f"{r['name']}: {r['status']}. {r['reason']}" for _,r in messages[:5])
        for _,row in messages: row['alert_attempt']=now
        if notify(text):
            for _,row in messages: row['alert_sent']=now
    if state.get('calendar_status')!='ok' and now-state.get('calendar_alert_attempt',0)>=21600:
        state['calendar_alert_attempt']=now
        notify('Analiz Masası • Kritik veri takvimi alınamadı veya boş. Kaynak taraması devam ediyor; planlı olay kapsamı doğrulanamıyor.')

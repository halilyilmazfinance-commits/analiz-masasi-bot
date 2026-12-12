"""Bounded per-story decisions; no network requests or publication side effects."""
import json
from html import escape
from pathlib import Path

CONDITIONS = {
    'Bağımsız teyit eksik':'Bağımsız kaynak aynı veriyi doğruladığında',
    'Kaynak rakamları uyuşmuyor':'Kaynaklar düzeltildiğinde veya aynı rakamda uzlaştığında',
    'Aynı olay yayımlandı':'Yalnızca yeni ve teyitli bilgi veya düzeltme geldiğinde',
    'Günlük yayın kotası':'Günlük kota yenilendiğinde ve haber hâlâ güncelse',
    'Aylık yayın kotası':'Yuvarlanan aylık kotada yer açıldığında ve haber hâlâ güncelse',
    'Bekleyen teslimat':'Mevcut teslimatın sonucu kesinleştiğinde',
}

def restore_receipt(row):
    receipt=row.get('editors',{}).get('X',{})
    if receipt.get('status')!='yayımlandı' or not receipt.get('reason'):
        return False
    receipt.update(retry_at=None,retry_condition='X yayını doğrulandı, yeniden gönderilmez')
    row.update(receipt)
    return True

def record(state,item,editor,status,reason,now,retry_at=None):
    rows=state.setdefault('story_decisions',{})
    ident=item['id']
    row=rows.setdefault(ident,dict(id=ident,title=item['title'][:400],url=item['url'],source=item.get('source',''),
                                   stamp=item['stamp'],first_seen=now,editors={},history=[]))
    if restore_receipt(row): return
    expiry=item['stamp']+21600
    retry=retry_at if retry_at is not None else now+900
    condition=CONDITIONS.get(reason,'Sonraki taramada yeni kaynak veya uygun taslak varsa; altı saatlik tazelik sınırı içinde')
    if status in ('yayımlandı','tekrar','süresi doldu') or retry>=expiry:
        retry=None
        if status=='süresi doldu' or now>=expiry:
            condition='Eski haber yeniden yayımlanmaz; yeni tarihli gelişme gerekir'
    detail=dict(time=now,status=status,reason=reason,retry_at=retry,retry_condition=condition)
    previous=row['editors'].get(editor)
    row['editors'][editor]=detail
    row.update(detail)
    restore_receipt(row)
    if not previous or (previous['status'],previous['reason'])!=(status,reason):
        row['history']=(row['history']+[dict(detail,editor=editor)])[-16:]
    # Keep a bounded seven-day diagnostic window, independent of publication state.
    state['story_decisions']=dict(sorted(((k,v) for k,v in rows.items() if now-v['time']<7*86400),
                                        key=lambda p:p[1]['time'],reverse=True)[:1500])

def observe(state,items,now):
    for row in state.get('story_decisions',{}).values():
        restore_receipt(row)
    for item in items:
        if item['id'] not in state.get('story_decisions',{}):
            record(state,item,'Tarama','bulundu','Editör değerlendirmesi bekleniyor',now)

def trace_editor(state,items,label,producer,now):
    offered=set()
    try:
        for draft in producer:
            if isinstance(draft,dict) and isinstance(draft.get('id'),str):
                offered.add(draft['id'])
                item=next((i for i in items if i['id']==draft['id']),None)
                if item: record(state,item,label,'taslak','Taslak doğrulama bekliyor',now)
            yield label,draft
    finally:
        # This also runs when selection stops the generator early. Never claim an
        # unconsumed editor evaluated every remaining story.
        pass
    diagnostic=state.get('local_editor_status',{}).get(label,{})
    for item in items:
        if item['id'] not in offered:
            reason='Editör hatası: '+diagnostic.get('error','bilinmiyor') if diagnostic.get('status')=='hata' else 'Yayına uygun taslak sunmadı'
            record(state,item,label,'taslak yok',reason,now)

def write_report(state):
    rows=sorted(state.get('story_decisions',{}).values(),key=lambda r:r['time'],reverse=True)
    Path('story-decisions.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
    parts=[]
    for row in rows:
        decisions='; '.join(f"{k}: {v['status']} — {v['reason']}" for k,v in row['editors'].items())
        cells=[row['title'],row['status'],decisions,row['retry_condition'],str(row.get('retry_at') or '—')]
        parts.append('<tr>'+''.join('<td>'+escape(str(c))+'</td>' for c in cells)+'</tr>')
    Path('story-decisions.html').write_text('<meta charset="utf-8"><title>Haber kararları</title><style>body{font:15px system-ui}td,th{padding:12px;border:1px solid #bbb}table{border-collapse:collapse}</style><h1>Haber bazında karar ve yeniden kontrol kaydı</h1><p>retry_at: en erken kontrol zamanı (Unix saniyesi); yayın garantisi değildir.</p><table><tr><th>Haber</th><th>Durum</th><th>Editörler ve nedenler</th><th>Yeniden değerlendirme koşulu</th><th>En erken kontrol</th></tr>'+''.join(parts)+'</table>',encoding='utf8')

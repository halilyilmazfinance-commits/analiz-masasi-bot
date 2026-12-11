"""Read official decision dates and dated decision links independently of RSS."""
import html
import re
import hashlib
from datetime import datetime
from urllib.parse import urljoin, urlsplit
from zoneinfo import ZoneInfo
import requests

CALENDAR='https://www.tcmb.gov.tr/wps/wcm/connect/tr/tcmb%20tr/main%20menu/duyurular/takvim'
INDEX='https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB%2BTR/Main%2BMenu/Temel%2BFaaliyetler/Para%2BPolitikasi/PPK/'
MONTHS={m:i+1 for i,m in enumerate('ocak şubat mart nisan mayıs haziran temmuz ağustos eylül ekim kasım aralık'.split())}

def plain(text):
    return ' '.join(html.unescape(re.sub('<[^>]+>',' ',text)).split())

def stamp(text):
    m=re.fullmatch(r'(\d{1,2})\s+([\w]+)\s+(20\d{2})',plain(text))
    if not m or m[2].lower() not in MONTHS: return None
    try: return datetime(int(m[3]),MONTHS[m[2].lower()],int(m[1]),14,tzinfo=ZoneInfo('Europe/Istanbul')).timestamp()
    except ValueError: return None

def entries(raw,now):
    found=[]
    for table in re.findall(r'<table\b[^>]*>.*?</table>',raw,re.S|re.I):
        if 'Para Politikası Kurulu Toplantı Kararı' not in plain(table): continue
        for row in re.findall(r'<tr\b[^>]*>(.*?)</tr>',table,re.S|re.I):
            cells=re.findall(r'<td\b[^>]*>(.*?)</td>',row,re.S|re.I)
            when=stamp(cells[0]) if cells else None
            if when is not None and now-21600<=when<now+7*86400:
                found.append(dict(name='TCMB Para Politikası Kurulu kararı',stamp=when))
    return found

def calendar(state,now,get=None):
    if now<state.get('tcmb_calendar_after',0): return
    get=get or requests.get
    try:
        r=get(CALENDAR,timeout=8)
        r.raise_for_status()
        if 'Para Politikası Kurulu Toplantı Kararı' not in plain(r.text): raise ValueError('missing table')
        state.setdefault('calendar_cache',{})['TCMB']=entries(r.text,now)
        state.update(tcmb_calendar_status='ok',tcmb_calendar_after=now+86400)
    except (requests.RequestException,ValueError):
        state.update(tcmb_calendar_status='erişilemedi',tcmb_calendar_after=now+3600)

def check(state,items,now,get=None):
    from event_desk import TCMB, release_id
    get=get or requests.get
    due=[e for e in state.get('calendar',[]) if 'TCMB' in e['name'] and 0<=now-e['stamp']<=21600]
    if not due: return []
    event=max(due,key=lambda e:e['stamp'])
    key=release_id('tcmb',event['stamp'])
    if any(e.get('story_key')==key and e.get('link') for e in state.get('events',[])): return []
    monitor=state.setdefault('release_monitor',{}).get('tcmb',{})
    if now<monitor.get('retry',0): return []
    result=[]
    status='resmî karar bulunamadı'
    try:
        index=get(INDEX+str(datetime.fromtimestamp(now,ZoneInfo('Europe/Istanbul')).year),timeout=5,allow_redirects=False)
        if index.status_code!=200: raise ValueError('index')
        links=[]
        for href,text in re.findall(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',index.text,re.S|re.I):
            if stamp(text)!=event['stamp']: continue
            url=urljoin('https://www.tcmb.gov.tr',html.unescape(href))
            parsed=urlsplit(url)
            if parsed.scheme=='https' and parsed.hostname=='www.tcmb.gov.tr' and '/duyurular/basin/' in parsed.path:
                links.append(url)
        for url in list(dict.fromkeys(links))[:2]:
            r=get(url,timeout=5,allow_redirects=False)
            text=plain(r.text)
            m=TCMB.search(text)
            if r.status_code!=200 or not m: continue
            # The index explicitly ties the link to the scheduled decision date.
            result.append(dict(id=hashlib.sha256(url.encode()).hexdigest(),source='TCMB',owner='TCMB',primary=True,wire='',
                               title='TCMB Para Politikası Kurulu kararı',summary=m[0],url=url,stamp=event['stamp'],enriched=True))
            status='resmî karar bulundu'
            break
    except (requests.RequestException,ValueError):
        status='resmî karar erişim hatası'
    state['release_monitor']['tcmb']=dict(status=status,retry=now+900)
    return result

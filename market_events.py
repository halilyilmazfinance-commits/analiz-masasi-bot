"""Match two reports on the event itself, without borrowing unrelated numbers."""
import re
from collections import defaultdict
from difflib import SequenceMatcher
from event_desk import make
from newsroom import fresh,canonical

def find(p,s): return re.search(p,s,re.I)

def oil(t):
    if not find(r'hürmüz|hormuz',t) or not find(r'petrol|crude|\boil\b',t): return
    if not find(r'tanker|ticari gemi|shipping|vessel|sevkiyat',t): return
    if find(r'\?|iddia|söylenti|tatbikat|yalanla|ihtimal|olabilir|bekleniyor|saldırı olmad|uğramadı|denied|no attack|could|unconfirmed|might',t): return
    if find(r'trafik normalleşti|shipping resumed|flows restored|geçişler yeniden başladı',t): return 'normal'
    if find(r'saldırılar|saldırıya uğradı|vuruldu|hedef alındı|attacks?\b|attacked|struck|hit by',t):
        return 'freight' if find(r'sefer süre.{0,32}uzad|sefer süre.{0,32}uzattı|maliyet.{0,32}(artırdı|yukarı çekti)|freight rates rose',t) else 'risk'

def extract(i):
    title=i['title']
    body=title+' '+i.get('summary','')
    t=body[:390].strip()
    if find(r'\?|iddia|bekleniyor|söylenti|yalanla|geçen ay|öncesi|expected to|set to',title): return
    event=oil(t)
    if event: return 'hormuz',event,t
    for k,bank in [('ecb',r'Avrupa Merkez Bankası|\bECB\b'),('boe',r'İngiltere Merkez Bankası|Bank of England')]:
        if not find(bank,title): continue
        for q in [title]+re.split(r'(?<=[.!?])\s+',i.get('summary','')[:390]):
            if not find(bank,q) or find(r'bekleniyor|geçen|önceki|öngörülüyor|yapabilir|tahmin ed|olabilir',q): continue
            m=find(r'(?:faiz\w*|faiz oran\w*)\s+(\d{1,3})(?:[’\']er)? baz puan (artırdı|yükseltti|indirdi|düşürdü)',q)
            if m: return k,('up' if m[2].lower() in ('artırdı','yükseltti') else 'down',m[1]),q.strip()
            m=find(r'(?:faizi(?:ni)?|faiz oranını)\s+(?:yüzde\s+|%)(\d+(?:[.,]\d+)?)(?:[’\']?(?:te|ta|de|da)| seviyesinde)? sabit (?:tut|bırak)',q) or find(r'(?:holds?|kept|held) (?:interest )?rates? (?:steady )?at (\d+(?:[.,]\d+)?)%',q)
            if m and (k=='boe' or find('mevduat',q)): return k,('hold',m[1].replace(',','.')),q.strip()
    if find(r'\bTCMB\b',t) and not find(r'net rezerv|altın rezerv|döviz rezerv|swap hariç',t):
        m=find(r'rezervleri.{0,75}?(\d+[.,]\d+) milyar dolara (yükseldi|geriledi|çıktı|düştü)',t)
        if m:return 'reserves',('up' if m[2] in ('yükseldi','çıktı') else 'down',m[1].replace(',','.')),t
    if find('yabancı yatırımcı',title):
        m=find(r'(\d+[.,]\d+) milyon dolar\w* (?:hisse (?:senedi )?)?(alım|aldı|satış|sattı)',title)
        if m and find('borsaya|hisse',title[:m.end()]): return 'flow',('up' if m[2].startswith('al') else 'down',m[1].replace(',','.')),title
    person=find(r'\b(Hammack|Waller|Williams|Bowman|Goolsbee|Schmid|Daly|Logan|Musalem|Jefferson)\b',title)
    if person and find(r'\bfed\b',title) and not find('not |no more|gerek yok|beklemiyor',title):
        if find('faiz artış.{0,25}(?:bekliyor|gerekli|savundu)|rate hikes? (?:needed|required)',title):
            return 'speaker',('up',person[1].capitalize()),title
        if find('faiz indirim.{0,25}(?:bekliyor|gerekli|savundu)|rate cuts? (?:needed|required)',title):
            return 'speaker',('down',person[1].capitalize()),title

def independent(a,b):
    if not a.get('owner') or not b.get('owner') or a['owner']==b['owner'] or a.get('wire') or b.get('wire'): return False
    if canonical(a['url'])==canonical(b['url']) or abs(a['stamp']-b['stamp'])>10800: return False
    norm=lambda s:re.sub(r'\W+',' ',s.casefold()).strip()
    if norm(a['title'])==norm(b['title']): return False
    x,y=[norm(i.get('summary',''))[:190] for i in (a,b)]
    return not (min(len(x),len(y))>55 and SequenceMatcher(None,x,y).ratio()>.8)

def compose(a,key,v,q):
    category='centralbank'
    stars=3
    if key=='hormuz':
        category='energy'
        asset='Brent'
        headline,reason,summary,watch={
            'freight':('Hürmüz’de saldırılar petrol taşımacılığını zorlaştırdı','Seferler uzarsa arz gecikebilir ve Brent’in risk primi artabilir.','Uzayan seferler, aynı tanker filosuyla taşınabilen petrol miktarını sınırlar.','Navlun ve sigorta primleri geriler, geçişler hızlanırsa fiyat baskısı hafifleyebilir.'),
            'risk':('Hürmüz’de petrol taşımacılığında saldırı riski arttı','Sevkiyat aksarsa arz riski Brent’i destekleyebilir.','Tanker trafiğindeki güvenlik riski petrolün teslim maliyetini yükseltebilir.','Tanker geçişleri kesintisiz sürerse risk primindeki artış kısa sürebilir.'),
            'normal':('Hürmüz’de petrol sevkiyatında normalleşme','Petrol akışı hızlanırsa Brent’in risk primi azalabilir.','Daha kısa bekleme süreleri teslimat belirsizliğini azaltabilir.','Tanker trafiğindeki toparlanma kalıcı olmazsa arz riski yeniden fiyatlanabilir.')}[v]
        direction='düşüş' if v=='normal' else 'yükseliş'
        key+='-normal' if v=='normal' else '-risk'
    else:
        action,n=v
        n=n.replace('.',',')
        up=action=='up'
        direction='yükseliş' if up else 'düşüş'
        if key in ('boe','ecb'):
            bank,asset,unit=('BoE','GBPUSD','Sterlin') if key=='boe' else ('ECB','EURUSD','Euro')
            if action=='hold':
                headline=bank+(' politika' if key=='boe' else ' mevduat')+f' faizini %{n} seviyesinde tuttu'
                direction='belirsiz'
                reason=unit+' için yön, ABD ile beklenen faiz farkına bağlı.'
                summary='Faiz değişmedi. Piyasa, bir sonraki toplantıya ilişkin mesajları fiyatlayabilir.'
            else:
                headline=f'{bank} faizi {n} baz puan '+('artırdı' if up else 'indirdi')
                reason=unit+(', faiz avantajı artarsa dolara karşı güçlenebilir.' if up else ', getiri farkı daralırsa dolara karşı zayıflayabilir.')
                summary='Kararın kura etkisi, piyasanın önceden fiyatladığı faiz değişimine bağlı.'
            watch='ABD tahvil getirilerinin daha hızlı yükselmesi paritede aşağı yönlü baskı oluşturabilir.'
        elif key=='speaker':
            stars=2
            asset='DXY'
            headline=f'Fed’den {n}, faiz '+('artışına' if up else 'indirimine')+' işaret etti'
            summary='Bu açıklama tek bir üyenin görüşü. Karar için diğer üyelerin tutumu da önemli.'
            reason='Faiz beklentisi ABD getirilerini yükseltirse dolar güçlenebilir.' if up else 'Faiz indirimi beklentisi ABD getirilerini düşürürse dolar zayıflayabilir.'
            watch='Kısa vadeli tahvil getirileri mesajı teyit etmezse doların tepkisi sınırlı kalabilir.'
            key+='-'+n+'-'+action
        elif key=='reserves':
            stars,category,asset=2,'turkey','USDTRY'
            headline=f'TCMB rezervleri {n} milyar dolara '+('yükseldi' if up else 'geriledi')
            direction='düşüş' if up else 'yükseliş'
            reason='Net rezervler de artarsa lira güçlenebilir.' if up else 'Net rezervler de azalırsa kur baskısı artabilir.'
            summary='Brüt rezerv değişimi altın fiyatından ve parite hareketlerinden de etkilenebilir.'
            watch='Swap hariç net rezervlerin seyri, kur üzerindeki etkinin kalıcılığını değerlendirmek için izlenmeli.'
        else:
            stars,category,asset=2,'equities','BIST 100'
            headline=f'Yabancı yatırımcıdan {n} milyon dolarlık hisse '+('alımı' if up else 'satışı')
            reason='Alımlar yayılırsa hisse talebi endeksi destekleyebilir.' if up else 'Satışlar yayılırsa hisse fiyatları baskı altında kalabilir.'
            summary='Yabancı işlemlerinin birkaç hissede yoğunlaşması endeksteki etkiyi sınırlayabilir.'
            watch='Banka ve sanayi hisselerindeki hacim ile takip eden haftanın akımları izlenmeli.'
    x=make(a,headline,asset,reason,q,key,category,stars)
    x.update(text=summary,watch=watch,question=f'{asset if key!="flow" else "Borsa İstanbul"} için hangi göstergeyi izliyorsunuz?')
    x['products'][0]['direction']=direction
    return x

def drafts(items,now):
    groups=defaultdict(list)
    for i in items:
        if not fresh(i['stamp'],now):continue
        match=extract(i)
        if match:
            key,v,q=match
            groups[key].append((i,v,q))
    for key in ('ecb','boe','hormuz','flow','reserves','speaker'):
        rows=groups[key]
        if key=='hormuz':
            if len({v=='normal' for _,v,_ in rows})>1: continue
            rows.sort(key=lambda r:r[1]!='freight')
        elif len({v for _,v,_ in rows})>1: continue
        for a,v,q in rows:
            peer=next(((b,t) for b,w,t in rows if w==v and independent(a,b)),None)
            if peer:
                x=compose(a,key,v,q)
                x['evidence'].append(dict(id=peer[0]['id'],quote=peer[1]))
                yield x
                break

def indicator(x,p):
    if x.get("watch") and x.get("editor")=="Olay karşılaştırması":return x["watch"]
    a=p["asset"]
    from equities import NAMES
    if a in NAMES:return "Hissenin sektör endeksine göre getirisi ve işlem hacmi birlikte artarsa alımın şirkete özgü olma ihtimali güçlenir."
    if a=="BIST 100":return "Bankalarla sanayi hisselerinin aynı yönde hareket etmesi, endeksteki eğilimin daha geniş tabana yayıldığını gösterebilir."
    if find("altın|gümüş|xau|xag",a):return "ABD reel tahvil getirilerindeki artış faiz getirisi olmayan metalleri baskılayabilir. Doların zayıflaması bu etkiyi sınırlayabilir."
    if find("brent|wti|petrol",a):return "Yakın vadeli kontratların daha hızlı yükselmesi fiziksel arz kaygısını destekler. Sevkiyat normale dönerse risk primi gerileyebilir."
    if find("eurusd|eur/usd",a):return "ABD ve Almanya’nın iki yıllık tahvil getirileri arasındaki fark dolar lehine açılırsa avro baskı görebilir."
    if find("dxy|tahvil",a):return "Fed beklentilerindeki değişimi izlemek için iki yıllık ABD tahvil getirisi ile doların tepkisi karşılaştırılmalı."

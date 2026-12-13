"""Match reported Turkish monthly energy imports across independent reports."""
import html
import re
from collections import defaultdict
from event_desk import make
from newsroom import evidence_ok
from quality import words

REPORT = re.compile(
    r"Türkiye(?:['’]|&(?:amp;)?#0?39;)nin (?:toplam )?"
    r"(doğal gaz|LPG|petrol ve petrol ürünleri) ithalatı,? "
    r"(ocak|şubat|mart|nisan|mayıs|haziran|temmuz|ağustos|eylül|ekim|kasım|aralık)"
    r"(?:['’]?(?:da|de|ta|te)| ayında) (?:geçen yılın aynı ayına göre|yıllık bazda) "
    r"yüzde (\d+(?:,\d+)?) (artarak|azalarak) "
    r"((?:\d+ (?:milyar|milyon|bin) )*\d+(?: (?:milyar|milyon|bin))?) "
    r"(ton|metreküp)(?:a|e)? (oldu|ulaştı|geriledi|yükseldi)[.!]?$",re.I)

def normalize_source(row):
    for field in ('title','summary'):
        row[field]=re.sub(r'&(?:amp;)?#0?39;', "'",row[field])

def drafts(items):
    groups=defaultdict(list)
    for row in items:
        if re.search(r"tahmin|bekleniyor|öngörü|iddia|[?]",row['title'],re.I): continue
        for sentence in re.split(r"(?<=[.!?])\s+",row.get('summary','')):
            match=REPORT.search(sentence.strip())
            if not match: continue
            if match.start() and not re.fullmatch(r"Enerji Piyasası Düzenleme Kurumu \(EPDK\) verilerine göre, ",sentence.strip()[:match.start()],re.I): continue
            product,month,pct,move,amount,unit,verb=match.groups()
            gas=product.lower()=='doğal gaz'
            if gas != (unit.lower()=='metreküp'): continue
            up=move.lower()=='artarak'
            if (up and verb.lower()=='geriledi') or (not up and verb.lower()=='yükseldi'): continue
            asset='Doğal gaz' if gas else 'LPG' if product.lower()=='lpg' else 'Petrol ürünleri'
            groups[asset,month.lower(),pct,up,amount.lower(),unit.lower()].append((row,match[0]))
    for key,rows in groups.items():
        if any(k[:2]==key[:2] and k!=key for k in groups): continue
        asset,month,pct,up,amount,unit=key
        for row,quote in rows:
            refs=[dict(id=row['id'],quote=quote)]
            normalized=lambda q: words(html.unescape(html.unescape(q)))
            for other,q in rows:
                if normalized(q)==normalized(quote): continue
                pair=refs+[dict(id=other['id'],quote=q)]
                if evidence_ok(row,items,pair):
                    refs=pair
                    break
            if not evidence_ok(row,items,refs): continue
            name='petrol ve petrol ürünleri' if asset=='Petrol ürünleri' else asset if asset=='LPG' else 'doğal gaz'
            title=f"Türkiye’nin {name} ithalatı {month} ayında yıllık %{pct} "+('arttı.' if up else 'azaldı.')
            reason='İthalat artışı talep veya stok alımından kaynaklanabilir. Fiyat etkisi arz koşullarına bağlı.' if up else 'İthalat düşüşü stok kullanımından da kaynaklanabilir. Fiyat etkisi iç talebe bağlı.'
            x=make(row,title,asset,reason,quote,'tr-import:'+asset+':'+month,'energy',2,
                   [('Yıllık değişim',('+' if up else '−')+'%'+pct),('İthalat',amount+' '+unit)])
            x['evidence']=refs
            x['question']=f"{asset} ithalatında stokları mı, tüketimi mi izliyorsunuz?"
            yield x
            break

"""Local editor for dated, realized ETF flows and weekly US oil inventories."""
import re
from collections import defaultdict
from event_desk import make
from newsroom import evidence_ok

FLOW = re.compile(r"(?P<period>dün|bugün|bu hafta|geçen hafta)\s+(?:ABD[’']deki\s+)?spot\s+"
                  r"(?P<asset>Bitcoin|Ethereum)\s+(?:ETF[’']?(?:lerine|lerinden)|fonlarına|fonlarından)\s+"
                  r"(?P<value>\d+(?:[.,]\d+)?)\s+(?P<scale>milyon|milyar)\s+dolar(?:lık)?\s+"
                  r"net\s+(?P<move>giriş|çıkış)\s+(?:oldu|gerçekleşti|kaydedildi)\b", re.I)
STOCK = re.compile(r"ABD(?:[’']de)?\s+(?:ticari\s+)?ham petrol stokları\s+"
                   r"(?P<period>bu hafta|geçen hafta|haftalık bazda)\s+"
                   r"(?P<value>\d+(?:[.,]\d+)?)\s+(?P<scale>milyon|bin)\s+varil\s+"
                   r"(?P<move>arttı|azaldı|düştü|yükseldi)\b", re.I)
UNCERTAIN = re.compile(r'beklen|tahmin|öngör|iddia|söylenti|olabilir|senaryo|[?]', re.I)

def drafts(items):
    groups = defaultdict(list)
    for row in items:
        for sentence in [row['title']] + re.split(r'(?<=[.!?])\s+', row.get('summary','')):
            if UNCERTAIN.search(sentence):
                continue
            flow, stock = FLOW.search(sentence), STOCK.search(sentence)
            m = flow or stock
            if not m:
                continue
            asset = m['asset'].capitalize() if flow else 'WTI'
            action = m['move'].lower()
            if stock:
                action = 'arttı' if action in ('arttı','yükseldi') else 'azaldı'
            key = (asset, m['period'].lower(), m['value'].replace(',','.'), m['scale'].lower(), action)
            groups[key].append((row,m[0],m['value']))
    for (asset,period,value,scale,action), rows in groups.items():
        if any(key[:2] == (asset,period) and key[2:] != (value,scale,action) for key in groups):
            continue
        refs = [dict(id=r['id'],quote=q) for r,q,_ in rows]
        for row,quote,original in rows:
            if not evidence_ok(row,items,refs):
                continue
            if asset == 'WTI':
                title = f'ABD ham petrol stokları {period} {original} {scale} varil {action}.'
                reason = 'Stok artışı arz fazlasına işaret edebilir; petrolün yönü beklenti farkına ve talebe bağlı.' if action == 'arttı' else 'Stok düşüşü arzı sıkılaştırabilir; petrolün yönü beklenti farkına ve talebe bağlı.'
                category, fact = 'energy', original+' '+scale+' varil'
            else:
                title = f'Spot {asset} fonlarında {period} {original} {scale} dolar net {action} oldu.'
                reason = f'Fon girişi {asset} talebini destekleyebilir; hareketin devamı akışların sürmesine bağlı.' if action == 'giriş' else f'Fon çıkışı {asset} talebini zayıflatabilir; fiyat tepkisi diğer alımlara da bağlı.'
                category, fact = 'crypto', original+' '+scale+' dolar'
            x = make(row,title,asset,reason,quote,'flow:'+asset+':'+period,category,2,[('Bildirilen değişim',fact)])
            # Flow direction is not a guarantee of a price move.
            x['evidence'] = refs
            yield x
            break

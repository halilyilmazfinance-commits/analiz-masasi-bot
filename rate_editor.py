"""Local editor for explicitly completed Turkish-language rate decisions."""
import re
from collections import defaultdict
from event_desk import make
from newsroom import evidence_ok

BANKS = {
    "tcmb": ("TCMB", "USDTRY", "tcmb"),
    "fed": ("Fed", "DXY", "fed"),
    "avrupa merkez bankası": ("Avrupa Merkez Bankası", "EURUSD", "ecb"),
    "ecb": ("ECB", "EURUSD", "ecb"),
    "ingiltere merkez bankası": ("İngiltere Merkez Bankası", "GBPUSD", "boe"),
}
PATTERN = re.compile(
    r"(?P<bank>TCMB|Fed|ECB|Avrupa Merkez Bankası|İngiltere Merkez Bankası)"
    r"[,]?\s+(?:politika faizini|faiz oranını|faizi)\s+"
    r"(?:(?P<step>\d+(?:[.,]\d+)?)\s+baz puan\s+)?"
    r"(?:(?P<verb>indirerek|artırarak|yükselterek)\s+)?"
    r"(?:yüzde\s+|%\s*)(?P<rate>\d+(?:[.,]\d+)?)"
    r"(?:[’']?(?:e|a|ye|ya)\s+(?P<move>indirdi|düşürdü|yükseltti|artırdı)|"
    r"\s+(?:seviyesinde|düzeyinde)\s+(?P<hold>sabit tuttu|korudu)|"
    r"[’']?(?:e|a|ye|ya)\s+(?P<set>çekti))\b", re.I)
UNCERTAIN = re.compile(r"beklen|tahmin|öngör|iddia|söylenti|geçen|geçtiğimiz|önceki|geçmiş|olursa|olsaydı|[?]", re.I)

def drafts(items):
    groups = defaultdict(list)
    for row in items:
        for sentence in [row['title']] + re.split(r'(?<=[.!?])\s+', row.get('summary', '')):
            if UNCERTAIN.search(sentence):
                continue
            m = PATTERN.search(sentence)
            if not m or (m['set'] and not m['verb']) or len(m[0]) > 250:
                continue
            verb = m['move'] or m['verb'] or 'korudu'
            action = 'indirdi' if verb.startswith(('indir','düşür')) else 'artırdı' if verb.startswith(('artır','yüksel')) else 'korudu'
            # Inconsistent action words must not silently choose one of them.
            if m['verb'] and m['move'] and (m['verb'].startswith('indir') != m['move'].startswith(('indir','düşür'))):
                continue
            bank = m['bank'].lower().replace('i̇', 'i')
            label, asset, family = BANKS[bank]
            groups[family, m['rate'].replace(',', '.'), action].append((row, m[0], label, asset, m['rate']))
    for (family, rate, action), rows in groups.items():
        if any(key[0] == family and key != (family, rate, action) for key in groups):
            continue
        refs = [dict(id=r['id'], quote=q) for r,q,_,_,_ in rows]
        for row, quote, bank, asset, original in rows:
            if not evidence_ok(row, items, refs):
                continue
            title = f'{bank} politika faizini yüzde {original} seviyesinde korudu.' if action == 'korudu' else f'{bank} politika faizini yüzde {original} seviyesine {action}.'
            reason = {'USDTRY':'Faiz kararı lira talebini etkileyebilir; kurun yönü kararın beklentiden farkına bağlı.',
                      'DXY':'Faiz farkı doları etkileyebilir; yön, kararın beklentiden farkına bağlı.',
                      'EURUSD':'Faiz farkı euro talebini etkileyebilir; yön, kararın beklentiden farkına bağlı.',
                      'GBPUSD':'Faiz farkı sterlin talebini etkileyebilir; yön, kararın beklentiden farkına bağlı.'}[asset]
            x = make(row, title, asset, reason, quote, family, 'centralbank', 3, [('Politika faizi', '%'+original)])
            x['evidence'] = refs
            yield x
            break

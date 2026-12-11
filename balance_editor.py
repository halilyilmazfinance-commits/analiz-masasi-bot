"""Extract recurring external-balance reports with independent source confirmation."""
import re
from collections import defaultdict
from newsroom import evidence_ok
from event_desk import make

BALANCE=re.compile(r"cari işlemler (?:hesab[ıi](?:nda)?|denge(?:si|sinde))\s+(?:art arda|üst üste)\s+(\d+|iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on)\s+ay\s+(fazla|açık)\s+(?:verilmiştir|verildi|verdi)",re.I)

def drafts(items):
    yield from monthly_drafts(items)
    groups=defaultdict(list)
    for row in items:
        for match in BALANCE.finditer(row["title"]+" "+row["summary"]):
            prefix=(row["title"]+" "+row["summary"])[max(0,match.start()-80):match.start()]
            if re.search(r"beklen|tahmin|öngör|senaryo",prefix,re.I):
                continue
            groups[match[1].lower(),match[2].lower()].append((row,match[0]))
            break
    for (period,result),rows in groups.items():
        if (period,"açık" if result=="fazla" else "fazla") in groups:
            continue
        refs=[dict(id=row["id"],quote=quote) for row,quote in rows]
        for row,quote in rows:
            if not evidence_ok(row,items,refs):
                continue
            title=f"Cari işlemler dengesi art arda {period} ay {result} verdi."
            reason=("Cari fazla döviz ihtiyacını azaltabilir; kurun yönü sermaye akımlarına da bağlı." if result=="fazla" else
                    "Cari açık dış finansman ihtiyacını artırabilir; kurun yönü sermaye girişlerine bağlı.")
            x=make(row,title,"USDTRY",reason,quote,"external-balance:"+result+":"+period,"turkey",2)
            x["evidence"]=refs
            yield x
            break


def monthly_drafts(items):
    pattern=re.compile(r"(20\d{2}) yılı (Ocak|Şubat|Mart|Nisan|Mayıs|Haziran|Temmuz|Ağustos|Eylül|Ekim|Kasım|Aralık) ayında cari işlemler dengesi ([\d.,]+) (milyon|milyar) dolar (fazla|açık) (?:vermiştir|verdi)",re.I)
    groups=defaultdict(list)
    for row in items:
        for sentence in [row['title']]+re.split(r'(?<=[.!?])\s+',row.get('summary','')):
            m=pattern.search(sentence)
            if m and not re.search(r'beklen|tahmin|öngör|[?]',sentence,re.I):
                groups[m[1],m[2].lower(),m[3],m[4].lower(),m[5].lower()].append((row,m[0]))
    for key,rows in groups.items():
        if any(k[:2]==key[:2] and k!=key for k in groups): continue
        refs=[dict(id=r['id'],quote=q) for r,q in rows]
        for row,q in rows:
            if not evidence_ok(row,items,refs): continue
            year,month,value,scale,result=key
            title=f'{year} {month.capitalize()} cari dengesi {value} {scale} dolar {result} verdi.'
            reason='Cari fazla döviz ihtiyacını azaltabilir; kurun yönü sermaye akımlarına da bağlı.' if result=='fazla' else 'Cari açık dış finansman ihtiyacını artırabilir; kurun yönü sermaye girişlerine bağlı.'
            x=make(row,title,'USDTRY',reason,q,'external-balance:'+year+':'+month,'turkey',2,[('Cari denge',value+' '+scale+' dolar')])
            x['evidence']=refs
            yield x
            break


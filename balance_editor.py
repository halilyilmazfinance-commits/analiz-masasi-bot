"""Extract recurring external-balance reports with independent source confirmation."""
import re
from collections import defaultdict
from newsroom import evidence_ok
from event_desk import make

BALANCE=re.compile(r"cari işlemler (?:hesab[ıi](?:nda)?|denge(?:si|sinde))\s+(?:art arda|üst üste)\s+(\d+|iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on)\s+ay\s+(fazla|açık)\s+(?:verilmiştir|verildi|verdi)",re.I)

def drafts(items):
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

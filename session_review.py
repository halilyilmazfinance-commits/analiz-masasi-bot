"""Strict structured matches for independently reported BIST midday levels."""
import re
from datetime import datetime
from zoneinfo import ZoneInfo
from newsroom import canonical, words

TR=ZoneInfo("Europe/Istanbul")
MID=re.compile(r"\bBIST 100 endeksi,?\s+(?:günün ilk yarısında|saat 13[.:]00 itibarıyla)\s+yüzde\s+(\d{1,2},\d{2})\s+(değer kaybıyla|değer kaybederek|düşüşle|değer kazanarak|artışla|yükselişle)\s+(\d{1,3}\.\d{3},\d{2})\s+puan(?:a|da|dan)\b",re.I)

def drafts(items,now):
    rows=[]
    today=datetime.fromtimestamp(now,TR)
    if not 13<=today.hour<15: return
    for i in items:
        stamp=datetime.fromtimestamp(i["stamp"],TR)
        if not (today.date()==stamp.date() and 13<=stamp.hour<15 and 0<=now-i["stamp"]<=5400): continue
        if i.get("wire") or not i.get("owner"): continue
        for match in MID.finditer(i["summary"]):
            if re.search(r"dün|beklen|geçen|önceki|tahmin",i["summary"][max(0,match.start()-65):match.start()],re.I): continue
            pct,move,level=match.groups()
            if not 0<float(pct.replace(",","."))<=10: continue
            up=move.lower() in ("değer kazanarak","artışla","yükselişle")
            rows.append(((pct,up,level),i,match[0]))
    if len({r[0] for r in rows})!=1: return
    for (pct,up,level),i,a in rows:
        for _,j,b in rows:
            if i["id"]==j["id"] or i["owner"]==j["owner"] or canonical(i["url"])==canonical(j["url"]): continue
            if words(a)==words(b) or words(i["title"])==words(j["title"]): continue
            move="yükseliş" if up else "düşüş"
            yield dict(id=i["id"],headline=f"BIST 100 ilk yarıyı %{pct} {move}le {level} puanda tamamladı",
                text="Gün ortasında endeks önceki kapanışın "+("üzerindeydi." if up else "altındaydı."),
                kind="haber",cta="yok",series="Piyasa hareketi",category="equities",observed_move=True,stars=2,
                points=[22,23,18,12,8],story_key="bist-ogle",facts=[("Gün ortası",level),("Değişim",("+" if up else "−")+"%"+pct)],
                products=[dict(asset="BIST 100",direction=move,quote=a,reason="Alımlar az sayıda hisseyle sınırlı kalırsa kazanımlar kırılgan olabilir." if up else "Satışlar yüksek hacimle daha fazla hisseye yayılırsa baskı sürebilir.")],
                question="BIST 100 için ikinci yarıda hangi sektörün performansını izliyorsunuz?",
                evidence=[dict(id=i["id"],quote=a),dict(id=j["id"],quote=b)])
            return

def exact(draft,items,now):
    return any(draft==candidate for candidate in drafts(items,now))

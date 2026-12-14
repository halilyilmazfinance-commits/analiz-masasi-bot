"""Match specific market events before passing both original quotes to the standard checks."""
import re
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo
from newsroom import evidence_ok

TR=ZoneInfo("Europe/Istanbul")
INDEX=re.compile(r"\bBIST 100 endeksi,?\s+(?:haftanın ilk işlem günün[eü]|haftaya|gün[eü]|açılışta|haftayı|seansı|kapanışta)?\s*(?:yüzde\s*|%)(\d{1,2},\d{1,2})\s+(?:oranında\s+)?(artışla|yükselişle|düşüşle|azalışla|değer kazanarak|değer kaybederek)\s+(\d{1,3}\.\d{3},\d{2}|\d{4,6},\d{2})\s+puandan\s+(başladı|açıldı|kapandı|tamamladı|bitirdi)",re.I)
PRODUCTS={
    "Brent":(r"Brent petrol(?:ün varil fiyatı| fiyatları| fiyatı)?","energy","Arz riski sürerse petrol fiyatı destek bulabilir.","Arz kaygıları hafiflerse petrol üzerindeki baskı sürebilir.","Brent için arz riski mi, talep görünümü mü ağır basıyor?"),
    "Gram altın":(r"Gram altın(?:ın fiyatı)?","metals","Ons altın ve kur birlikte yükselirse hareket güçlenebilir.","Ons altındaki kaybı kur dengelemezse baskı sürebilir.","Gram altın için kur mu, ons fiyatı mı daha belirleyici?"),
    "XAUUSD":(r"(?:Ons altın|Altının ons fiyatı)","metals","Reel getiriler düşerse altın talebi güçlenebilir.","Reel getiriler yükselirse altın baskı altında kalabilir.","Altın için dolar mı, reel faiz mi daha belirleyici?"),
    "Bitcoin":(r"Bitcoin","crypto","Spot talep güçlenirse yükseliş sürebilir.","Spot talep zayıf kalırsa satış baskısı sürebilir.","Bitcoin için spot talepte hangi işareti izliyorsunuz?"),
    "USDTRY":(r"Dolar/TL","turkey","Döviz talebi artarsa kurda yükseliş sürebilir.","TL talebi artarsa kurda gerileme sürebilir.","Dolar/TL için hangi veriyi yakından izliyorsunuz?")
}

def extract(sentence):
    m=INDEX.search(sentence)
    if m and re.match(r"^(?:Borsa İstanbul['’]da )?BIST 100 endeksi",sentence,re.I):
        pct,move,level,verb=m.groups()
        if not 0<float(pct.replace(",","."))<=10:
            return
        opening=verb.lower() in ("başladı","açıldı")
        up=move.lower() in ("artışla","yükselişle","değer kazanarak")
        phase="açılış" if opening else "kapanış"
        direction="yükseliş" if up else "düşüş"
        headline=f"BIST 100 %{pct} {direction}le {level} puandan "+("açıldı" if opening else "kapandı")
        body=("Endeks önceki kapanışın üzerinde " if up else "Endeks önceki kapanışın altında ")+("açıldı." if opening else "kapandı.")
        reason=("Alımlar birkaç hisseyle sınırlı kalırsa yükseliş kırılgan olabilir." if up else
                "Satışlar yüksek hacimle daha fazla hisseye yayılırsa baskı sürebilir.")
        facts=[(phase.capitalize(),level),("Değişim",("+" if up else "−")+"%"+pct)]
        return ("bist-"+phase,direction,pct,level),("BIST 100","equities",headline,body,reason,"BIST 100 hareketinin kalıcı olması için hangi sektör öne çıkmalı?",facts)
    for asset,(pat,category,bull,bear,question) in PRODUCTS.items():
        m=re.match(pat+r",?\s+(?:yeni )?(?:güne|haftaya|haftanın ilk işlem gününe)\s+(?:sınırlı |hafif )?(yükselişle|düşüşle|artışla|azalışla) başladı[.!]?$",sentence,re.I)
        if m:
            up=m[1].lower() in ("yükselişle","artışla")
            direction="yükseliş" if up else "düşüş"
            name={"XAUUSD":"Ons altın","USDTRY":"Dolar/TL"}.get(asset,asset)
            return ("seans-"+asset,direction),(asset,category,name+" güne "+direction+"le başladı",sentence,bull if up else bear,question,[])

def drafts(items,now):
    groups=defaultdict(list)
    variants=defaultdict(set)
    for i in items:
        if not 0<=now-i["stamp"]<=7200 or datetime.fromtimestamp(now,TR).date()!=datetime.fromtimestamp(i["stamp"],TR).date():
            continue
        for raw in (i["summary"],i["title"]):
            sentence=re.split(r"(?<=[.!?])\s+",raw.strip(),1)[0]
            if not 15<len(sentence)<=225 or re.search(r"dün|önceki hafta|geçen|bekleniyor|tahmin|iddia|[?]",sentence,re.I):
                continue
            match=extract(sentence)
            if not match:
                continue
            key,fields=match
            groups[key].append((i,sentence,fields))
            variants[key[0]].add(key)
            break
    for key,rows in groups.items():
        if len(variants[key[0]])!=1:
            continue
        for i,a,fields in rows:
            for j,b,_ in rows:
                if i["id"]==j["id"] or a.casefold()==b.casefold() or abs(i["stamp"]-j["stamp"])>3600:
                    continue
                refs=[dict(id=i["id"],quote=a),dict(id=j["id"],quote=b)]
                if i["owner"]==j["owner"] or i.get("wire") or j.get("wire") or not evidence_ok(i,[i,j],refs) or not evidence_ok(j,[j,i],refs):
                    continue
                asset,category,headline,body,reason,question,facts=fields
                yield dict(id=i["id"],kind="haber",cta="yok",series="Piyasa açılış ve kapanışları",
                           category=category,stars=2,points=[24,22,18,12,8],headline=headline,text=body,
                           story_key=key[0],facts=facts,question=question,evidence=refs,
                           products=[dict(asset=asset,direction=key[1],reason=reason,quote=a)])
                break
            else:
                continue
            break

# Select source pairs from the full pool rather than spending both model attempts
# on the same high-ranking headlines. This is retrieval, never publication approval.
def shortlist(items,limit=32):
    from event_desk import grouped_shortlist
    from newsroom import words
    lookup={i["id"]:i for i in items}
    if len(items)<=limit or not all({"summary","owner","primary","url","wire","stamp","title"}<=i.keys() for i in items):
        return grouped_shortlist(items,limit)
    ranked=grouped_shortlist(items,len(items))
    index=defaultdict(list)
    chosen={}
    clusters=[]
    generic=set("haftanın haftaya işlem gününe başladı yeni fiyatları aralık pazartesi bugün güne eylül ekim kasım ocak şubat mart nisan mayıs haziran temmuz ağustos".split())
    for i in ranked:
        if i.get("primary") and len(chosen)<4:
            chosen[i["id"]]=i
        text=i["title"]+" "+i["summary"]
        if not re.search(r"faiz|merkez bankası|enflasyon|tüfe|istihdam|petrol|brent|altın|gümüş|borsa|bist|bitcoin|ethereum|dolar|euro|tahvil|ihracat|ithalat|fed\b|tcmb|büyüme|cari denge|üfe|doğal gaz",text,re.I):
            continue
        if i.get("wire"):
            continue
        for quote in (i["title"],re.split(r"(?<=[.!?])\s+",i["summary"].strip(),1)[0]):
            tokens={w for w in words(quote) if len(w)>=4}
            if not 3<=len(tokens)<=55:
                continue
            candidates=defaultdict(int)
            for token in tokens:
                for entry in index[token][-30:]:
                    candidates[entry]+=1
            for (ident,b),n in sorted(candidates.items(),key=lambda pair:-pair[1])[:6]:
                if n<3 or ident==i["id"] or b.casefold()==quote.casefold():
                    continue
                other=lookup[ident]
                overlap=tokens & words(b)
                if len(overlap-generic)<2 or not any(w.isalpha() for w in overlap-generic):
                    continue
                if i["owner"]==other["owner"]:
                    continue
                refs=[dict(id=i["id"],quote=quote),dict(id=ident,quote=b)]
                if not evidence_ok(i,[i,other],refs):
                    continue
                if any(len(tokens & old)>=min(len(tokens),len(old))*.5 for old in clusters):
                    continue
                chosen[i["id"]]=i
                chosen[ident]=other
                clusters.append(tokens)
                break
            for token in tokens:
                index[token].append((i["id"],quote))
            if len(chosen)>=limit//2:
                break
        if len(chosen)>=limit//2:
            break
    for i in ranked:
        chosen[i["id"]]=i
        if len(chosen)>=limit:
            break
    return list(chosen.values())[:limit]

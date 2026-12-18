"""X audience experiments and local editorial formats."""
import re,math
from collections import defaultdict
from desk import DAY,local

def trial(s,record,text,now):
    from topics import hashtags,TAG
    tags=hashtags(text)
    if not 10<=len(tags)<=15 or "events" not in s:return text,10
    start=s.setdefault("tag_trial_start",now)
    if not 0<=now-start<14*DAY:return text,10
    category=record.get("kind","")
    count=sum(e.get("kind")==category and e.get("tag_arm") in (2,10) and start<=e["time"] for e in s["events"])
    arm=2 if (count+sum(map(ord,category)))%2 else 10
    record["tag_arm"]=arm
    if arm==2:
        # tagged always appends a final tag line. Preserve URLs and body verbatim.
        head,sep,last=text.rpartition("\n")
        if not sep or len(hashtags(last))!=len(tags) or TAG.sub("",last).strip():
            record["tag_arm"]=10
            return text,10
        return head+"\n#"+" #".join(tags[:2]),2
    return text,10

def report(s,now):
    groups=defaultdict(list)
    for e in s.get("events",[]):
        if not DAY<=now-e["time"]<30*DAY:continue
        m=e.get("trial_metrics") or e.get("metrics") or {}
        if not m.get("impressions"):continue
        key=e.get("market") or next((p["asset"] for p in e.get("products",[]) if p.get("asset")),None) or e.get("kind")
        groups["konu "+str(key)].append(m)
        if e.get("kind")=="soru":groups["saat "+str(local(e["time"]).hour)].append(m)
        if e.get("tag_arm") and e["time"]>=s.get("tag_trial_start",0) and e.get("trial_metrics"):
            groups["etiket "+str(e["tag_arm"])].append(m)
    stats={}
    for k,rows in groups.items():
        views=sum(m["impressions"] for m in rows)
        responses=sum(m.get("comments",m.get("replies",0))+m.get("reposts",0) for m in rows)
        follows=[m.get("follows",m.get("newfollowers")) for m in rows]
        stats[k]=dict(n=len(rows),views=views,rate=round(1000*responses/views,2),follows=sum(follows) if all(v is not None for v in follows) else None)
    s["audience"]=stats
    out=["1.000 gösterim başına yorum ve yeniden paylaşım"]
    if s.get("tag_trial_start") and now-s["tag_trial_start"]>=14*DAY:out.append("Etiket deneyi bitti • Standart yayın düzeni etkin.")
    for arm in ("2","10"):
        r=stats.get("etiket "+arm)
        if r:out.append(("2" if arm=="2" else "10–15")+f" etiket • {r['n']} yayın • {r['views']} gösterim • {r['rate']}")
    for k in sorted((k for k in stats if k.startswith("konu ") and stats[k]["n"]>=3),key=lambda k:-stats[k]["rate"])[:4]:
        r=stats[k]
        out.append(k[5:]+f" • {r['n']} yayın • {r['rate']}"+(f" • {r['follows']} takip" if r["follows"] is not None else ""))
    if not any(r["follows"] is not None for r in stats.values()):out.append("Takip kazanımı ölçülemedi.")
    if s.get("buzz"):out.append("Son saatte öne çıkanlar • "+", ".join(s["buzz"]))
    return out

def question_hour(s,base):
    rows=[(r["rate"],h) for h in range(base,base+3) if (r:=s.get("audience",{}).get("saat "+str(h))) and r["n"]>=4 and r["views"]>=300]
    if len(rows)<2 or max(rows)[0]<=1.2*min(rows)[0]:return base
    return max(rows)[1]

def buzz(items,now):
    from newsroom import canonical
    seen=defaultdict(set);owners=defaultdict(set);matches={}
    for i in items:
        title=i["title"].lower()
        if not 0<=now-i["stamp"]<=3600 or not i.get("owner") or i.get("wire") or not i.get("url"):continue
        key=next((k for k,p in {"Hürmüz":"hürmüz|hormuz","Fed":r"\bfed\b|fomc","BIST":"bist|borsa istanbul","TCMB":"tcmb|merkez bankası faiz","Bitcoin":r"bitcoin|\bbtc\b","Altın":"ons altın|gold price","Enflasyon":r"tüfe|\bcpi\b","Petrol":"brent|petrol|crude oil"}.items() if re.search(p,title)),None)
        if not key:continue
        matches[i.get("id")]=key
        identity=(canonical(i["url"]),re.sub(r"\W","",title))
        if any(v in seen[key] for v in identity):continue
        seen[key].update(identity);owners[key].add(i["owner"])
    return {k:len(v) for k,v in owners.items() if len(v)>=3},matches

QUIZ=[
("Bir hisse %20 düşerse eski fiyatına dönmek için yüzde kaç artış gerekir?","%20","%25","%30","B","100 TL’den 80 TL’ye düşen hissenin 20 TL kazanması gerekir. 20 / 80 = %25."),
("Yıllık enflasyon %4, beklenti %4,3 ve önceki %3,8. Beklentiye göre sonuç nasıl?","Yüksek","Aynı","Düşük","C","Önceki değerin üzerinde olsa da tahminin 0,3 yüzde puan altında."),
("Faiz %40’tan %39,5’e geriledi. İndirim kaç baz puan?","50","5","500","A","Bir yüzde puan 100 baz puandır. Yarım puanlık indirim 50 baz puan eder."),
("Bir hisse %3, BIST 100 %1 yükseldi. Getiri farkı kaç yüzde puan?","1","2","3","B","Aynı dönem için iki yüzde değişimin farkı 3 − 1 = 2 yüzde puandır."),
("Bir varlık önce %10 yükselip sonra %10 düşüyor. Başlangıca göre sonuç ne?","%1 kayıp","Değişmez","%1 kazanç","A","100 TL önce 110 TL olur. Sonra 11 TL azalır ve 99 TL kalır."),
("Dolar/TL sabitken ons altın %2 artıyor. Prim değişmezse gram altın yaklaşık nasıl değişir?","%2 düşer","Sabit kalır","%2 artar","C","Kur ve prim sabitken ons fiyatındaki değişim aynı oranda gram fiyatına yansır.")]
def quiz(now):
    dt=local(now)
    if dt.weekday()!=5:return
    n=(dt.toordinal()//7)%len(QUIZ)
    q,a,b,c,_,_=QUIZ[n]
    return f"discussion-quiz-{dt.date()}-{n}",f"Haftanın yatırımcı testi\n{q}\nA) {a}   B) {b}   C) {c}\nSizce hangisi?","yorum"

def picture(label,title,detail,now,path):
    from impact_card import Image,ImageDraw,font,typeset
    colors={"SEKTÖR KIYASI":("#102C36","#56E3B5"),"ANALİZ MASASI NE DEMİŞTİ?":("#151C3D","#B5AEFF"),"HAFTANIN TESTİ":("#342048","#FFBF77")}
    bg,accent=colors.get(label,("#0C223A","#82D8FF"))
    im=Image.new("RGB",(1440,940),bg);d=ImageDraw.Draw(im)
    d.text((70,52),"ANALİZ MASASI   /   "+local(now).strftime("%d.%m.%Y    %H:%M TSİ"),font=font(28,"bold"),fill=accent)
    d.line((70,115,1370,115),fill=accent,width=3)
    d.text((70,156),label,font=font(42,"bold"),fill=accent)
    typeset(d,title,(70,234,1370,575),63,29,"bold","#FFFFFF",True)
    d.rounded_rectangle((66,610,1374,875),radius=30,fill="#F1F4F7")
    typeset(d,detail,(107,628,1333,855),42,23,"regular","#0F263C",True)
    im.save(path)

def question_image(s,save,key,body,now):
    from publisher import image_asset
    if not key.startswith(("discussion-quiz-","discussion-poll-")):return ""
    parts=body.split("\n")
    if len(parts)<2:return ""
    title=parts[1] if key.startswith("discussion-quiz-") else parts[0]
    detail="  ".join(parts[2:] if key.startswith("discussion-quiz-") else parts[1:])
    picture("HAFTANIN TESTİ" if key.startswith("discussion-quiz-") else "SÖZ SİZDE",title,detail,now,"discussion.png")
    return image_asset(s,save,"discussion.png",key,now)

def long_windows(s,now,fetch):
    from desk import FX,CRYPTO,realized
    left=3
    for e in s.get("events",[]):
        if e.get("kind")!="haber" or not e.get("link") or e.get("exclude_reuse") or realized(e) or not 14400<=now-e["time"]<=30*3600:continue
        start=int(e["time"]//60+1)*60
        for p in e.get("products",[]):
            asset=p["asset"]
            sign={"yükseliş":1,"düşüş":-1}.get(p.get("direction"))
            if not sign or asset not in FX and asset not in CRYPTO:continue
            hist=e.setdefault("windows",{}).setdefault(asset,{})
            for minutes in (1440,240,60):
                target=start+minutes*60
                if str(minutes) in hist or not 60<=now-target<=21600:continue
                key=asset+str(minutes)
                if now<e.get("long_retry",{}).get(key,0):continue
                if left<=0:return
                e.setdefault("long_retry",{})[key]=now+3600
                left-=1
                try:
                    first=next((r for r in hist.values() if r["start"]==start+60),None)
                    if first:a,provider=first["first"],first["provider"]
                    else:
                        prices,provider=fetch(asset,start)
                        a=prices[start]
                    prices,src=fetch(asset,target-3600)
                    b=prices[target]
                    if src!=provider or not all(type(v) in (float,int) and math.isfinite(v) and v>0 for v in (a,b)):continue
                    delta=round(100*(b/a-1),4)
                    if abs(delta)>30:continue
                    hist[str(minutes)]=dict(first=a,last=b,change=delta,hit=delta*sign>0,provider=src,start=start+60,end=target+60)
                except (LookupError,ValueError,TypeError,AttributeError,OSError):continue

def review(s,now):
    for e in s.get("events",[]):
        if not e.get("link") or e.get("exclude_reuse") or not DAY<=now-e["time"]<=2*DAY:continue
        key="review-"+str(e.get("post_id"))
        if key in s.get("seen",{}):continue
        for p in e.get("products",[]):
            k=p["asset"];hist=e.get("windows",{}).get(k,{})
            if not hist.get("1440") or hist["1440"]["hit"] is None:continue
            last=hist["1440"]
            outcome="yatay kaldı" if not last["change"] else "yönle uyumlu" if last["hit"] else "ters yönde"
            changes="   •   ".join(f"{n//60} sa {hist[str(n)]['change']:+.2f}%" for n in (60,240,1440) if str(n) in hist).replace(".",",")
            title=k+" için "+p["direction"]+" senaryosu"
            detail=changes+"  /  24 saatlik sonuç "+outcome+". "+last["provider"]+" • İlk tam dakika kapanışından itibaren."
            body="Analiz Masası ne demişti?\n"+title+"\n"+changes+"\n24 saat • "+outcome
            return key,"ANALİZ MASASI NE DEMİŞTİ?",body,title+"\n"+p["reason"],detail,e["link"]

def answer(s,now):
    for key,t in s.get("seen",{}).items():
        if not key.startswith("discussion-quiz-") or not 7200<=now-t<2*DAY or "answer-"+key in s["seen"]:continue
        q,a,b,c,correct,why=QUIZ[int(key.split("-")[-1])]
        url=next((e["link"] for e in s["events"] if e.get("quiz_key")==key and e.get("link")),"")
        return "answer-"+key,"HAFTANIN TESTİ","Yatırımcı testi • Doğru cevap "+correct+"\n"+why,q,correct+") "+[a,b,c][ord(correct)-65]+" • "+why,url

def publish(s,save,now,budget):
    from strategy import reserve
    from engagement import room
    from publisher import submit,channel,image_asset
    from topics import tagged
    if room(s,now,budget)<=reserve(s,now) or now-max(s.get("last_submit",0),s.get("last_sent",0))<1800:return False
    item=answer(s,now)
    if not item and 11<=local(now).hour<22 and not any(k.startswith("review-") and local(t).date()==local(now).date() for k,t in s.get("seen",{}).items()):item=review(s,now)
    if not item:return False
    key,label,body,title,detail,url=item
    text=tagged(body,url=url)
    if not text:return False
    try:
        picture(label,title,detail,now,"follow.png")
        images=image_asset(s,save,"follow.png",key,now)
    except Exception as err:
        print("Takip kartı",type(err).__name__)
        return False
    if not images:return False
    record=dict(kind="özet",series=label,headline=title,title=title,url=url,time=now,source="Analiz Masası",category="macro",cta="yok",products=[],image=True,evidence=[url] if url else [])
    return submit(s,save,key,(text+" "+url).strip(),images,channel(s,save),record)

SECTORS=[("Havacılık","THYAO PGSUS"),("Bankacılık","AKBNK ISCTR GARAN YKBNK VAKBN HALKB"),("Otomotiv","FROTO TOASO"),("Perakende","MGROS BIMAS SOKM"),("Telekom","TCELL TTKOM"),("Holding","KCHOL SAHOL"),("Demir çelik","EREGL KRDMD")]
def peers(q):
    best=None
    for sector,codes in SECTORS:
        for a in codes.split():
            for b in codes.split():
                if a==b or a not in q or b not in q:continue
                x,y=q[a],q[b]
                if x["t"]!=y["t"] or x["t"]!=q["BIST 100"]["t"]:continue
                gap=x["day"]-y["day"]
                if gap>=1 and (best is None or gap>best[0]):best=(gap,sector,x,y)
    return best

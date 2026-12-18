"""Daily editions use confirmed evidence and the existing Buffer submission ledger."""
from datetime import datetime, timedelta
from decimal import Decimal
from hashlib import sha256
import re

from engagement import ISTANBUL, room, today_questions
from quality import within_x_limit


def number(value):
    m=re.fullmatch(r"\s*%?\s*(-?\d+(?:[.,]\d+)?)\s*%?\s*",str(value))
    return Decimal(m[1].replace(",",".")) if m else None


def analysis(event):
    facts=dict(event.get("facts") or [])
    for left,right in (("Karar","Önceki"),("Gerçekleşen","Beklenti"),("Aylık TÜFE","Beklenti"),("Aylık değişim","Beklenti")):
        a,b=facts.get(left),facts.get(right)
        if not a or not b or "%" not in a or "%" not in b: continue
        av,bv=number(a),number(b)
        if av is None or bv is None: continue
        gap=av-bv
        if gap==0:
            detail="İki oran eşit."
        else:
            magnitude=format(abs(gap)*100,"f").rstrip("0").rstrip(".") if "." in format(abs(gap)*100,"f") else format(abs(gap)*100,"f")
            detail=f"Aradaki fark {magnitude.replace('.',',')} baz puan. {left} daha "+("yüksek." if gap>0 else "düşük.")
        return f"{left} {a} · {right} {b}\n{detail}"


def edition(state,now,budget):
    local=datetime.fromtimestamp(now,ISTANBUL)
    day=local.date()
    seen=state.get("seen",{})
    if room(state,now,budget)<=max(0,2-len(today_questions(state,now))): return
    if now-max(state.get("last_sent",0),state.get("last_submit",0))<1800: return
    stories=[e for e in state.get("events",[]) if not e.get("exclude_reuse") and not e.get("deleted") and e.get("kind") in ("haber","analiz","update") and e.get("evidence")
             and e.get("link") and e.get("url","").startswith("https://") and 0<=now-e["time"]<36*3600]
    def eligible(kind):
        return "edition-"+str(day)+"-"+kind not in seen
    def make(kind,body,url,refs):
        if within_x_limit(body,url):
            return ("edition-"+str(day)+"-"+kind,body+" "+url,kind,refs)
    if 7<=local.hour<12 and eligible("sabah"):
        labels=(("consumer price","ABD TÜFE","ABD tahvilleri"),("employment situation","ABD istihdam raporu","Ons altın"),
                ("producer price","ABD üretici fiyatları","Dolar endeksi"),("job openings","ABD açık iş sayısı","ABD tahvilleri"))
        agenda=[]
        for entry in state.get("calendar",[]):
            dt=datetime.fromtimestamp(entry["stamp"],ISTANBUL)
            if dt.date()!=day or entry["stamp"]<=now: continue
            for pattern,title,asset in labels:
                if pattern in entry["name"].lower():
                    agenda.append(f"{dt:%H.%M} TSİ · {title} / {asset}")
                    break
        if agenda:
            url="https://www.bls.gov/schedule/"
            return make("sabah","Sabah ajandası\n"+"\n".join(dict.fromkeys(agenda[:3]))+"\nVeri sonrası ilk tepki izlenecek.",url,[url])
        yesterday=[e for e in stories if datetime.fromtimestamp(e["time"],ISTANBUL).date()==day-timedelta(days=1) and e.get("products")]
        if yesterday:
            e=yesterday[-1]; p=e["products"][0]
            result=make("sabah","Sabah izleme listesi\nDünden: "+e["headline"]+"\nBugünün odağı: "+p["asset"]+". "+p["reason"],e["url"],[e["link"]])
            if result: return result
    today=[e for e in stories if datetime.fromtimestamp(e["time"],ISTANBUL).date()==day]
    if 11<=local.hour<23:
        count=sum(k.startswith("edition-"+str(day)+"-analiz-") for k in seen)
        if count>=2: return
        for e in reversed(today):
            key="analiz-"+sha256(e["url"].encode()).hexdigest()[:12]
            if not eligible(key) or now-e["time"]<3600: continue
            detail=analysis(e)
            if detail:
                result=make(key,"Veri karşılaştırması\n"+e["headline"]+"\n"+detail,e["url"],[e["link"]])
                if result: return result

        for i,new in enumerate(today):
            if now-new["time"]<3600: continue
            for old in today[:i]:
                if old["url"]==new["url"] or old.get("story_key") and old["story_key"]==new.get("story_key"): continue
                for a in old.get("products",[]):
                    b=next((p for p in new.get("products",[]) if p["asset"]==a["asset"]),None)
                    if not b or a["reason"]==b["reason"]: continue
                    key="analiz-"+sha256((old["url"]+new["url"]+a["asset"]).encode()).hexdigest()[:12]
                    if not eligible(key): continue
                    lead=a["asset"]+" için iki gelişmenin etkisi"
                    t1=old["headline"]+" · "+a["direction"]
                    t2=new["headline"]+" · "+b["direction"]
                    if within_x_limit(lead+"\n"+t1+" "+"x"*23+"\n"+t2,new["url"]):
                        body=lead+"\n"+t1+" "+old["url"]+"\n"+t2+" "+new["url"]
                        return ("edition-"+str(day)+"-"+key,body,key,[old["link"],new["link"]])


def publish_edition(s,save,entry,now):
    from publisher import submit,channel
    ident,body,kind,refs=entry
    from macro_feed import holding
    if kind.startswith("ders-") or holding(s,now): return False
    record=dict(title=body.split("\n")[0],headline=body.split("\n")[0],url="",time=now,
                source="Analiz Masası",kind="eğitim" if kind.startswith("ornek-") else "tepki" if kind.startswith("tepki-") else "veri analizi" if kind.startswith("analiz-") else "özet",
                series=kind,category="macro",cta="yok",products=[],image=False,tags=[],evidence=refs)
    assets=""
    if kind.startswith("ornek-"):
        from example_card import example
        from publisher import image_asset
        from reaction_card import reaction_card
        found=example(s,now)
        if not found or found[0]!=entry: return False
        try:
            reaction_card(found[1],"example.png",found[2],example=True)
            assets=image_asset(s,save,"example.png",ident,now)
        except Exception as err:
            print("Örnek kartı hazırlanamadı",type(err).__name__)
            return False
        if not assets: return False
        record["image"]=True
    if kind.startswith("tepki-"):
        event=next((e for e in s.get("events",[]) if "tepki-"+str(e.get("post_id"))==kind),None)
        if event:
            from publisher import image_asset
            from reaction_card import reaction_card
            asset=body.split(" • ")[0]
            try:
                path="reaction.png"
                reaction_card(event,path,asset)
                assets=image_asset(s,save,path,ident,now)
            except Exception as err:
                print("Tepki kartı hazırlanamadı",type(err).__name__)
            record["image"]=bool(assets)
    from topics import tagged
    import re
    original=body
    body=tagged(body)
    if not body: return False
    if not assets:
        from growth import picture
        from publisher import image_asset
        lines=[v.strip() for v in re.sub(r"https?://\S+","",original).splitlines() if v.strip()]
        if len(lines)<2:return False
        title=lines[0]
        detail="  •  ".join(lines[1:])
        if title=="Veri karşılaştırması" and len(lines)>=3:
            title=lines[1]
            detail="  •  ".join(lines[2:])
            event=next((e for e in s.get("events",[]) if e.get("link") in refs and e.get("headline")==title),None)
            if event and event.get("products"):
                p=event["products"][0]
                if p.get("reason") and p.get("asset"):
                    detail+="   /   "+p["asset"]+" • "+p["reason"]
        try:
            picture("VERİ ANALİZİ" if kind.startswith("analiz-") else "PİYASA NOTU",title,detail,now,"edition.png")
            assets=image_asset(s,save,"edition.png",ident,now)
        except Exception as exc:
            print("Yayın kartı",type(exc).__name__)
            return False
    if not assets:return False
    record["image"]=True
    record["tags"]=re.findall(r"#\w+",body)
    return submit(s,save,ident,body,assets,channel(s,save),record)

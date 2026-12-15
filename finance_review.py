"""Independent language and source checks for public financial copy."""
import re
from post_format import FormatError

# The original X post was removed by the owner. Retain submission history for quotas.
REMOVED={"2132607457482445174"}
OPINION=re.compile(r"\b(?:adopts? opinions? on (?:the )?appointment|no objections? to (?:the )?proposed candidates|recommendations? on the appointment)",re.I)

def retired(state):
    ids=REMOVED|set(map(str,state.get("removed_x_ids",[])))
    excluded=set()
    for e in state.get("events",[]):
        link=e.get("link","")
        if any("/status/"+key in link for key in ids) or e.get("deleted"):
            excluded.add(link)
            e["deleted"]=True
            state.setdefault("removed_events",{})[link]=dict(story=e.get("story_key"),post=e.get("post_id"),
                evidence=e.get("evidence",[]) if e.get("kind")=="haber" else [])
    blocked=state.get("removed_events",{})
    state["events"]=[e for e in state.get("events",[]) if e.get("link") not in blocked and not any(v in blocked for v in e.get("evidence",[]))]
    # A published opinion was incorrectly rendered as a final appointment.
    for e in state["events"]:
        if OPINION.search(e.get("title","")) and re.search("atama.*onay",e.get("headline",""),re.I):
            e["exclude_reuse"]=True
            e["original_headline"]=e["headline"]
            e["headline"]="ECB, atama önerilerine ilişkin görüşünü açıkladı"
    return excluded

def blocked(s,text,record):
    for link,r in s.get("removed_events",{}).items():
        if link and (link in text or link in record.get("evidence",[])): return True
        if r.get("story") and r["story"]==record.get("story_key"): return True
        if set(r.get("evidence",[])).intersection(record.get("evidence",[])): return True
    return any("/status/"+k in text for k in REMOVED)

def revise(i,d):
    if OPINION.search(i["title"]) and re.search(r"\bECB\b|European Central Bank",i["title"],re.I):
        d=dict(d,headline="ECB, atama önerilerine ilişkin görüşünü açıkladı",
            text="ECB, başkan ve iki yönetim kurulu üyesi için önerilen adaylara ilişkin görüşünü açıkladı." if re.search(r"two Executive Board members",i["title"],re.I) else "ECB, önerilen atamalara ilişkin görüş bildirdi.",
            question="ECB adaylarının hangi para politikası açıklamalarını izliyorsunuz?",
            products=[dict(asset="EURUSD",direction="belirsiz",quote=i["title"],
                reason="Avro üzerindeki etki, adayların faiz politikasına ilişkin mesajlarına bağlı.")],
            category="centralbank",facts=[],stars=2)
    return d

def review(i,x):
    title=i["title"]
    summary=i.get("summary","")
    headline=x.get("headline","")
    text=headline+" "+x.get("text","")
    visible=text+" "+str(x.get("facts",[]))+" "+" ".join(p.get("reason","") for p in x.get("products",[]))
    from public_copy import clean
    if not clean(visible+" "+x.get("question","")):
        raise FormatError("Yayın dili kontrolü")
    if OPINION.search(title+" "+summary[:300]) and re.search(r"onayla|atandı|göreve geldi|göreve başladı|kesinleşti",visible,re.I):
        raise FormatError("Atama görüşü kesin karar gibi yazılmış")
    if re.search(r"\b(?:forecast|expects?|expected|projection|may|could|proposal|proposed|öngör|tahmin|beklenti|bekleniyor)\b",title,re.I) and re.search(r"\b(?:karar verdi|indirdi|artırdı|onayladı|kesinleşti|yürürlüğe girdi)\b",headline,re.I) and not re.search(r"decided|approved|raised|lowered|announced|karar verdi|indirdi|artırdı|onayladı",title,re.I):
        raise FormatError("Beklenti kesin karar gibi yazılmış")
    if re.search(r"yüzde\s*\d+|%\s*\d+",headline,re.I) and re.search(r"\d+\s*(?:basis points?|baz puan)",title,re.I) and not re.search(r"%|percent|yüzde",title+" "+summary,re.I):
        raise FormatError("Baz puan yüzde olarak aktarılmış")
    if re.search(r"\b(?:rate cut|cuts? rates|lowered the target range|faiz indirimi)\b",title,re.I) and re.search(r"faiz\w*[^.]{0,30}artırdı",headline,re.I):
        raise FormatError("Faiz yönü kaynakla uyuşmuyor")
    if re.search(r"\b(?:rate hike|raises? rates|raised the target range|faiz artışı)\b",title,re.I) and re.search(r"faiz\w*[^.]{0,30}indirdi",headline,re.I):
        raise FormatError("Faiz yönü kaynakla uyuşmuyor")
    for p in x.get("products",[]):
        asset=p.get("asset","")
        reason=p.get("reason","")
        if asset=="EURUSD" and p.get("direction")=="yükseliş" and re.search("avro zayıflayabilir|dolar güçlenebilir",reason,re.I):
            raise FormatError("Parite gerekçesi ve yönü tutarsız")
        if asset=="EURUSD" and p.get("direction")=="düşüş" and re.search("avro güçlenebilir|dolar zayıflayabilir",reason,re.I):
            raise FormatError("Parite gerekçesi ve yönü tutarsız")

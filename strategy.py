"""Publication priorities, source and editor recovery, end-of-day accountability."""
import re
from collections import defaultdict
from datetime import timedelta
from desk import local,DAY
from event_desk import topic

CRISIS=re.compile(r"\b(?:war breaks out|ceasefire|sanctions imposed|imposes sanctions|military strike|invades|missile attack|ateşkes|yaptırım|ambargo|savaş ilan|füze saldırı|boğazı kapat|askeri operasyon|hava saldırısı)",re.I)
def urgent(i):
    t=i["title"]
    from market_events import oil
    if oil((t+" "+i.get("summary",""))[:395]): return True
    return bool(CRISIS.search(t) and not re.search(r"\?|ihtimal|bekleniyor|senaryo|olabilir|söylenti|rumou?r|could|might",t,re.I))

def reserve(s,now):
    from engagement import today_questions
    base=max(0,2-len(today_questions(s,now)))
    today=local(now).date()
    families={topic({"title":x["name"]}) for x in s.get("calendar",[]) if now<x["stamp"]<=now+21600 and local(x["stamp"]).date()==today}
    return base+min(2,len(families-{""}))

def learn(s,now):
    groups=defaultdict(list)
    for e in s.get("events",[]):
        if not DAY<=now-e["time"]<=45*DAY: continue
        m=e.get("metrics") or {}
        views=m.get("impressions",0)
        vals=[m.get("replies",m.get("comments")),m.get("likes"),m.get("reposts",m.get("retweets"))]
        if not views or not any(v is not None for v in vals): continue
        title=e.get("headline","")
        for k in ["saat "+str(local(e["time"]).hour),"başlık "+("kısa" if len(title)<=65 else "uzun"),
                  "görsel "+(e.get("category","genel") if e.get("image") else "metin"),
                  "soru "+("seçenekli" if "A)" in title else "açık") if e.get("kind")=="soru" else "tür "+e.get("kind","")]:
            groups[k].append((views,sum(v or 0 for v in vals)))
    stats={}
    for k,rows in groups.items():
        views=sum(x for x,y in rows)
        if len(rows)>=5 and views>=1000:
            stats[k]=dict(posts=len(rows),views=views,rate=round(100*sum(y for x,y in rows)/views,3))
    s["performance"]=stats
    return stats

def defer_optional(s,now,budget):
    from engagement import room
    if room(s,now,budget)<=reserve(s,now): return True
    slot=local(now)
    rates={int(k[5:]):v["rate"] for k,v in s.get("performance",{}).items() if k.startswith("saat ")}
    here=rates.get(slot.hour)
    if here is None or slot.minute<25: return False
    return rates.get(slot.hour+1,0)>here*1.25 and not s.get("recovery")

def track(s,items,now):
    from newsroom import evidence_ok
    learn(s,now)
    ledger=s["priority_log"]={k:v for k,v in s.get("priority_log",{}).items() if now-v["stamp"]<8*DAY}
    for i in items:
        crisis=urgent(i)
        if not crisis and not topic(i): continue
        if not crisis and not i.get("primary") and not re.search(r"açıklandı|kararını açıkladı|artırdı|indirdi|sabit tuttu|released|raises rates|cuts rates",i["title"],re.I): continue
        if i["id"] in ledger: continue
        refs=[dict(id=i["id"],quote=i["title"])]
        if not i.get("primary"):
            if not i.get("owner") or i.get("wire") or "wire" not in i: continue
            for j in items:
                if i["id"]==j["id"] or "wire" not in j or not j.get("owner") or (crisis and not urgent(j)): continue
                if not crisis and topic(j)!=topic(i): continue
                candidate=refs+[dict(id=j["id"],quote=j["title"])]
                if evidence_ok(i,[i,j],candidate):
                    refs=candidate
                    break
        ids=[r["id"] for r in refs]
        if any(k in ledger for k in ids): continue
        ledger[i["id"]]=dict(stamp=i["stamp"],title=i["title"][:150],ids=ids,
            checked=bool(i.get("primary") or len(refs)>1),kind="jeopolitik" if crisis else topic(i))

def review(s,now,notify):
    from critical_watch import LINK
    done={v for e in s.get("events",[]) if LINK.fullmatch(e.get("link","")) for v in e.get("evidence",[])}
    rows=s.get("priority_log",{})
    for key,r in rows.items():
        r["status"]="yayımlandı" if done.intersection(r["ids"]) else ("inceleme gerekli" if r["checked"] else "teyit bekliyor")
    dt=local(now)
    day=str(dt.date()-timedelta(days=1))
    log=s.setdefault("day_reviews",{})
    if day in log: return
    pending=[r["title"] for r in rows.values() if str(local(r["stamp"]).date())==day and r["status"]=="inceleme gerekli"]
    scheduled=[v["name"] for v in s.get("release_ledger",{}).values() if str(local(v["stamp"]).date())==day and v.get("status")!="yayımlandı"]
    missing=list(dict.fromkeys(scheduled+pending))
    log[day]=dict(missing=missing[:25],count=len(missing))
    s["day_reviews"]=dict(sorted(log.items())[-14:])
    if missing:
        notify("Gün sonu yayın kontrolü • "+day+"\nYayın kaydı bulunmayan adaylar\n"+"\n".join(missing[:5]))

def run_editor(s,label,factory,now):
    health=s.setdefault("editor_health",{})
    row=health.setdefault(label,{})
    if row.get("after",0)>now: return
    try:
        yield from factory()
    except Exception:
        n=row.get("failures",0)+1
        row.update(failures=n,after=now+min(7200,900*2**min(n-2,3)) if n>=2 else 0)
        raise
    row.update(failures=0,after=0)

def report(s,table):
    sections=[table("Piyasa radarı · veri durumu",[(k,v["status"]+(" · "+local(v["end"]).strftime("%H:%M") if v.get("end") else "")) for k,v in s.get("market_feeds",{}).items()]),
      table("Gündem · son kritik adaylar",[(r["title"],r.get("status","izleniyor")) for r in sorted(s.get("priority_log",{}).values(),key=lambda r:-r["stamp"])[:25]]),
      table("Gün sonu · yayın kaydı bulunamayanlar",[(k,str(v["count"])+" • "+", ".join(v["missing"][:4])) for k,v in sorted(s.get("day_reviews",{}).items(),reverse=True)]),
      table("Etkileşim / gösterim · 45 gün",[(k,str(v["rate"])+"% · "+str(v["posts"])+" yayın") for k,v in s.get("performance",{}).items()] or [("En az 5 yayın ve 1.000 gösterim","Veri bekleniyor")]),
      table("Editör · ardışık hata / tekrar deneme",[(k,str(v.get("failures",0))+" / "+(local(v["after"]).strftime("%H:%M") if v.get("after") else "hazır")) for k,v in s.get("editor_health",{}).items()])]
    return sections

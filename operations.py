import hashlib
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from newsroom import DAY
from quality import canonical


def revision(item,events):
    old=next((e for e in reversed(events) if canonical(e["url"])==canonical(item["url"]) and e.get("link")),None)
    if not old or not re.search(r"\b(düzeltme|corrigendum|correction|corrected|revize edildi)\b",item["title"],re.I):
        return False
    digest=hashlib.sha256((item["title"]+" "+item["summary"]).encode()).hexdigest()
    if item["stamp"]<=old["time"] or old.get("revision")==digest:
        return False
    item.update(id=digest,revision=digest,prior=old["link"])
    return True


def daily_budget(s,now):
    calls=[t for t in s.get("calls",[]) if now-t<30*DAY]
    accepted=[t for t in s.get("submissions",[]) if now-t<30*DAY]
    if len(calls)<15:
        return 15
    remaining=max(1,30-(now-min(calls))/DAY)
    cost=max(2,len(calls)/max(1,len(accepted)))
    return min(15,max(0,int((850-len(calls))/remaining/cost)))


def alerts(s,notify,save,now):
    quotas=(("Buffer","calls",1000,30*DAY,(70,80,85,95,100)),
            ("Cloudinary","uploads",40,30*DAY,(70,85,95,100)))
    for name,key,cap,window,levels in quotas:
        used=sum(now-t<window for t in s.get(key,[]))
        level=max((n for n in levels if used*100>=n*cap),default=0)
        previous=s.setdefault("alert_levels",{}).get(key,0)
        if level!=previous and (not level or notify(f"Analiz Masası • {name} kota uyarısı: {used}/{cap}, %{level} eşiği.")):
            s["alert_levels"][key]=level
            save(s)
    p=s.get("pending")
    if p and now-p["started"]>1800 and now-s.get("pending_alert",0)>21600:
        if notify("Analiz Masası • Buffer teslimatı henüz doğrulanamadı. Aynı haber tekrar gönderilmeyecek."):
            s["pending_alert"]=now
            save(s)


def calendar_entries(raw,now):
    unfolded=re.sub(r"\r?\n[ \t]","",raw)
    upcoming=[]
    for event in unfolded.split("BEGIN:VEVENT")[1:]:
        block=event.split("END:VEVENT",1)[0]
        title=re.search(r"(?m)^SUMMARY:(.+)$",block)
        start=re.search(r"(?m)^DTSTART(?:;TZID=([^:\r\n]+))?:(\d{8}T\d{6})(Z?)\s*$",block)
        if not start or not title:
            continue
        zone=timezone.utc if start[3] else ZoneInfo("America/New_York")
        if start[1] and start[1] not in ("America/New_York","US/Eastern","Eastern Standard Time"):
            continue
        stamp=datetime.strptime(start[2],"%Y%m%dT%H%M%S").replace(tzinfo=zone).timestamp()
        if now-21600<=stamp<now+7*DAY:
            upcoming.append({"name":title[1].strip()[:120],"stamp":stamp})
    return sorted(upcoming,key=lambda e:e["stamp"])


def update_calendar(s,now):
    import requests
    if now<s.get("calendar_after",0):
        return
    s["calendar_after"]=now+DAY
    try:
        for host in ("www.bls.gov","blsmon1.bls.gov"):
            try:
                r=requests.get("https://"+host+"/schedule/news_release/bls.ics",timeout=6)
                r.raise_for_status()
                if "BEGIN:VCALENDAR" in r.text:
                    break
            except requests.RequestException:
                continue
        else:
            raise ValueError("calendar")
        s["calendar"]=calendar_entries(r.text,now)
        s["calendar_status"]="ok"
    except (requests.RequestException,ValueError):
        s["calendar_status"]="erişilemedi"
        s["calendar_after"]=now+3600


def count(s,key,amount,now):
    day=str(datetime.fromtimestamp(now,ZoneInfo("Europe/Istanbul")).date())
    stats=s.setdefault("daily_counts",{})
    row=stats.setdefault(day,{})
    row[key]=row.get(key,0)+amount
    if len(stats)>95:
        del stats[min(stats)]

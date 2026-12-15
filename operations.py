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
            ("Cloudinary","uploads",max(1,s.get("media_meter",{}).get("limit",40)),30*DAY,(70,85,95,100)))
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


def update_bls_calendar(s,now):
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

def weekly_entries(rows,now):
    rules=[
        ("USD",r"ppi m/m","Producer Price Index"),
        ("USD",r"(?:core )?cpi (?:m/m|y/y)","Consumer Price Index"),
        ("USD",r"non-farm employment change","Employment Situation"),
        ("USD",r"federal funds rate|fomc statement","FOMC statement"),
        ("USD",r"(?:core )?pce price index (?:m/m|y/y)","Personal Consumption Expenditures"),
        ("USD",r"(?:advance|prelim|final) gdp q/q","Gross Domestic Product"),
        ("EUR",r"main refinancing rate|monetary policy statement","ECB policy decision"),
        ("GBP",r"official bank rate","Bank of England policy decision")]
    entries={}
    for row in rows:
        if not isinstance(row,dict): continue
        for currency,pattern,name in rules:
            if row.get("country")!=currency or not re.fullmatch(pattern,str(row.get("title","")).strip(),re.I):
                continue
            try:
                date=datetime.fromisoformat(row["date"])
                if date.tzinfo is None: continue
                stamp=date.timestamp()
            except (ValueError,KeyError,TypeError): continue
            if now-21600<=stamp<now+7*DAY:
                entries[name,stamp]={"name":name,"stamp":stamp}
    return list(entries.values())


def update_calendar(s,now):
    import requests
    if "calendar_cache" not in s:
        s["calendar_cache"]={"BLS":s.get("calendar",[])}
    cache=s["calendar_cache"]
    if now>=s.get("calendar_after",0):
        update_bls_calendar(s,now)
        if s.get("calendar_status")=="ok":
            cache["BLS"]=s["calendar"]
        s["bls_calendar_status"]=s.get("calendar_status")
    if now>=s.get("weekly_after",0):
        try:
            response=requests.get("https://nfs.faireconomy.media/ff_calendar_thisweek.json",timeout=8)
            response.raise_for_status()
            rows=response.json()
            if not isinstance(rows,list) or not rows: raise ValueError("empty calendar")
            cache["Fair Economy"]=weekly_entries(rows,now)
            s["weekly_status"]="ok"
            s["weekly_after"]=now+4*3600
        except (requests.RequestException,ValueError):
            s["weekly_status"]="erişilemedi"
            s["weekly_after"]=now+3600
    from tcmb_watch import calendar as tcmb_calendar
    tcmb_calendar(s,now)
    from event_desk import topic
    merged={}
    # Official BLS December release table and Fed meeting calendar. Rolling feeds supersede these slots.
    from zoneinfo import ZoneInfo
    from release_monitor import DECEMBER
    cache["Confirmed dates"]=[dict(name=name,stamp=datetime(2026,12,d,h,m,tzinfo=ZoneInfo("America/New_York")).timestamp()) for name,d,h,m in DECEMBER]
    for source in ("Confirmed dates","Fair Economy","BLS","TCMB"):
        for entry in cache.get(source,[]):
            t=entry["stamp"]
            if now-21600<=t<now+7*DAY:
                family=topic({"title":entry["name"]}) or entry["name"]
                merged[family,datetime.fromtimestamp(t,timezone.utc).date()]=entry
    s["calendar"]=sorted(merged.values(),key=lambda x:x["stamp"])
    s["calendar_status"]="ok" if merged else "güncel kayıt yok"

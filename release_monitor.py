"""RSS-independent checks for dated official releases; times in New York."""
import hashlib
import html
import re
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

from newsroom import canonical, fresh
from event_desk import CPI, topic

JOBS = re.compile(r"(?:Total )?nonfarm payroll employment (?:rose|increased|fell|declined|decreased|changed little|was essentially unchanged)", re.I)
SERIES = {"cpi": ("cpi", "Consumer Price Index", CPI),
          "payroll": ("empsit", "Employment Situation", JOBS),
          "fed": ("", "FOMC statement", re.compile(r"(?:the )?Committee decided to", re.I))}


def expected(calendar, now):
    return {topic({"title":e["name"]}) for e in calendar if 0 <= now-e["stamp"] <= 21600}


def check(state, items, now, get=None):
    get = get or requests.get
    day = datetime.fromtimestamp(now, ZoneInfo("America/New_York"))
    if day.weekday() >= 5:
        return []
    due = expected(state.get("calendar", []), now)
    monitors = state.setdefault("release_monitor", {})
    from tcmb_watch import check as tcmb_check
    found = tcmb_check(state,items,now,get)
    for key, (slug, title, pattern) in SERIES.items():
        at = day.replace(hour=14 if key=="fed" else 8, minute=0 if key=="fed" else 30,second=0,microsecond=0).timestamp()
        if not fresh(at, now):
            continue
        date = day.strftime("%Y-%m-%d")
        prior = monitors.get(key, {})
        if any(e.get("story_key")==key+":"+date and e.get("link") for e in state.get("events",[])):
            monitors[key] = {"date":date,"status":"yayımlandı"}
            continue
        if prior.get("date")==date and now<prior.get("retry",0):
            continue
        url = ("https://www.federalreserve.gov/newsevents/pressreleases/monetary"+day.strftime("%Y%m%d")+"a.htm" if key=="fed" else
               "https://www.bls.gov/news.release/archives/"+slug+"_"+day.strftime("%m%d%Y")+".htm")
        if any(i["url"]==url and i.get("primary") and pattern.search(i["summary"]) for i in items):
            continue
        urls=[url]
        if slug:
            urls.extend(["https://www.bls.gov/news.release/"+slug+".nr0.htm",
                         "https://blsmon1.bls.gov/news.release/archives/"+slug+"_"+day.strftime("%m%d%Y")+".htm"])
        status="güncel bülten bulunamadı"
        for link in urls:
            try:
                response=get(link,timeout=5,allow_redirects=False)
                if response.status_code!=200:
                    status="HTTP "+str(response.status_code)
                    continue
                plain=" ".join(html.unescape(re.sub(r"<[^>]+>"," ",response.text)).split())
                match=pattern.search(plain)
                # Rolling URL can still serve last month's data; require today's embargo date.
                if ".nr0.htm" in link and not re.search(r"\b"+day.strftime("%B")+r"\s+0?"+str(day.day)+r",?\s+"+str(day.year)+r"\b",plain[:max(0,match.start())] if match else "",re.I):
                    continue
                if not match:
                    continue
                source="BLS" if slug else "Federal Reserve"
                found.append(dict(id=hashlib.sha256(canonical(url).encode()).hexdigest(),source=source,owner=source,
                                  primary=True,wire="",url=link,stamp=at,title=title+" – "+date,
                                  summary=plain[match.start():match.start()+1200],enriched=True))
                status="resmî bülten bulundu"
                break
            except requests.RequestException:
                status="bağlantı hatası"
        monitors[key]={"date":date,"status":status,"retry":now+(900 if key in due or any(topic(i)==key for i in items) else 1800)}
    return found


"""Calendar-bound fallback using seasonally adjusted BLS monthly levels."""
from datetime import datetime, timezone, timedelta
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
import requests
from critical_watch import LINK
from event_desk import topic, release_id, make

SERIES={"ppi":("WPSFD4","ÜFE"),"cpi":("CUSR0000SA0","TÜFE"),"payroll":("CES0000000001","tarım dışı istihdamı")}
MONTHS="ocak şubat mart nisan mayıs haziran temmuz ağustos eylül ekim kasım aralık".split()
BASE="https://api.bls.gov/publicAPI/v1/timeseries/data/"

def pending(s,now):
    slots={k:(r.get("family",k.split(":")[0]),r["stamp"]) for k,r in s.get("release_ledger",{}).items()}
    for r in s.get("calendar",[]):
        family=topic({"title":r["name"]})
        if family:
            slots[release_id(family,r["stamp"])]=(family,r["stamp"])
    done={e.get("story_key") for e in s.get("events",[]) if LINK.fullmatch(e.get("link") or "")}
    for k,(family,t) in slots.items():
        if -1800<=now-t<=21600 and k not in done and not LINK.fullmatch(s.get("release_ledger",{}).get(k,{}).get("link") or ""):
            yield k,family,t

def holding(s,now):
    return any(pending(s,now))

def parse(data,family,t):
    code,label=SERIES[family]
    series,=data["Results"]["series"]
    if data["status"]!="REQUEST_SUCCEEDED" or series["seriesID"]!=code:
        raise ValueError("series")
    month=datetime.fromtimestamp(t,timezone.utc).date().replace(day=1)-timedelta(days=1)
    previous=month.replace(day=1)-timedelta(days=1)
    def level(d):
        value,=[Decimal(str(r["value"])) for r in series["data"] if r["year"]==str(d.year) and r["period"]==f"M{d.month:02}"]
        if not value.is_finite() or value<=0: raise ValueError("level")
        return value
    a,b=level(previous),level(month)
    jobs=family=="payroll"
    delta=b-a if jobs else ((b-a)*100/a).quantize(Decimal("0.1"),rounding=ROUND_HALF_UP)
    action="arttı" if delta>0 else "azaldı" if delta<0 else "değişmedi"
    amount=(str(abs(delta))+" bin kişi" if jobs else "%"+str(abs(delta))).replace(".",",")
    title=f"ABD {label} {MONTHS[month.month-1]} ayında aylık "+(amount+" " if delta else "")+action+"."
    return dict(id="bls-"+release_id(family,t),source="BLS",owner="BLS",wire="",primary=True,
                title=title,url=BASE+code,stamp=t,first_seen=t,priority=100,enriched=True,
                summary=f"BLS {code} mevsimsellikten arındırılmış seriden hesaplanan aylık fark {amount}. {previous:%Y-%m} {a}, {month:%Y-%m} {b}.",
                bls_family=family,amount=amount,sign=int(delta>0)-int(delta<0))

def drafts(items):
    for i in items:
        k=i.get("bls_family")
        if k not in SERIES: continue
        reason="Üretici fiyatlarının tüketiciye yansıması Fed faiz beklentilerini değiştirebilir."
        x=make(i,i["title"],"ABD tahvil getirisi",reason,i["title"],k,"macro",3,
               [("Aylık değişim",("-" if i["sign"]<0 else "+" if i["sign"] else "")+i["amount"])])
        x["products"][0]["direction"]="belirsiz"
        yield "BLS veri masası",x

def fetch(s,now):
    cache=s["bls_checks"]={k:v for k,v in s.get("bls_checks",{}).items() if now-v["stamp"]<=21600}
    out=[]
    for key,k,t in pending(s,now):
        if k not in SERIES or now<t: continue
        c=cache.setdefault(key,dict(stamp=t,tries=0))
        if not c.get("item") and c["tries"]<6 and now>=c.get("retry",0):
            c["retry"]=now+[900,1800,3600,3600,5400,5400][c["tries"]]
            c["tries"]+=1
            try:
                res=requests.get(BASE+SERIES[k][0],timeout=8)
                res.raise_for_status()
                c["item"]=parse(res.json(),k,t)
                c["status"]="ok"
            except (requests.RequestException,KeyError,TypeError,ValueError,InvalidOperation) as exc:
                c["status"]=type(exc).__name__
        if c.get("item"):
            c["item"].setdefault("retrieved",now)
            out.append(dict(c["item"],first_seen=c["item"]["retrieved"]))
    return out

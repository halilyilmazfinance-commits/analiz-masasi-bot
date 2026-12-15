"""Local ranking, measured outcomes and quota-neutral supervision."""
from collections import Counter, defaultdict
from datetime import datetime, date
from zoneinfo import ZoneInfo
from math import isfinite
import os, re
import requests

TR=ZoneInfo("Europe/Istanbul")
DAY=86400
def local(t):
    return datetime.fromtimestamp(t,TR)

def realized(e):
    return e.get("observed_move") or e.get("series") in ("Piyasa açılış ve kapanışları","Piyasa hareketi")

def lessons(state):
    by_asset=defaultdict(list)
    for e in state.get("events",[]):
        if realized(e): continue
        for asset,row in e.get("observed",{}).items():
            if row.get("hit") is not None:
                by_asset[asset].append(row["hit"])
    return by_asset

def rank(state,items,now):
    from event_desk import topic
    from turkey_policy import important
    from editorial_assurance import comparison
    from strategy import urgent
    for i in items:
        breaking=bool(topic(i) or important(i) or urgent(i))
        i["priority"]=int(50*breaking+20*bool(i.get("primary"))+15*bool(comparison(i))
                          +max(0,15-max(0,now-i["stamp"])//300))
    return sorted(items,key=lambda i:(i["priority"],i["stamp"]),reverse=True)

def ordered(stream,items,state):
    # Keep remote generation lazy. Only compare local candidates with one another.
    results=lessons(state)
    def score(pair):
        _,d=pair
        if not isinstance(d,dict) or not isinstance(d.get("id"),str):
            return -1
        penalty=0
        for p in (d["products"] if isinstance(d.get("products"),list) else []):
            history=results.get(str(p.get("asset"))) if isinstance(p,dict) else None
            if history and len(history)>=12 and sum(history)/len(history)<.4:
                penalty=5
        stats=state.get("performance",{})
        category=stats.get("görsel "+str(d.get("category","")))
        title=stats.get("başlık "+("kısa" if len(str(d.get("headline","")))<=65 else "uzun"))
        bonus=0
        for row,prefix in ((category,"görsel "),(title,"başlık ")):
            rates=[v["rate"] for k,v in stats.items() if k.startswith(prefix)]
            if row and rates and row["rate"]>sum(rates)/len(rates): bonus+=2
        return items.get(d["id"],{}).get("priority",0)-penalty+bonus
    return sorted(stream,key=score,reverse=True)

def choose(pool,state,now,default):
    stats=defaultdict(list)
    def words(body):
        return set(re.findall(r"\w{4,}",body.lower()))-{"hangi","nasıl","daha","için","sizi","neden"}
    for e in state.get("events",[]):
        if e.get("kind")!="soru" or now-e["time"]>60*DAY:
            continue
        m=e.get("metrics",{})
        v=m.get("impressions")
        r=m.get("replies",m.get("comments"))
        if v and r is not None:
            for w in words(e.get("question","")):
                stats[w].append((v,r))
    def rating(pair):
        scores=[]
        for w in words(pair[1]):
            rows=stats[w]
            views=sum(v for v,r in rows)
            if len(rows)>=3 and views>=500:
                scores.append((sum(r for v,r in rows)+1)/(views+500))
        return max(scores,default=0)
    return max([default]+pool,key=rating)

FX={"EURTRY":"EURTRY=X","S&P 500":"^GSPC","Dow Jones":"^DJI","BIST 100":"XU100.IS","EURUSD":"EURUSD=X","GBPUSD":"GBPUSD=X","USDTRY":"TRY=X","USDJPY":"JPY=X","DXY":"DX-Y.NYB"}
CRYPTO={"BTCUSD":"BTC-USD","ETHUSD":"ETH-USD","Bitcoin":"BTC-USD","Ethereum":"ETH-USD"}
def candles(asset,start):
    if asset in CRYPTO:
        url="https://api.exchange.coinbase.com/products/"+CRYPTO[asset]+"/candles"
        resp=requests.get(url,params=dict(start=start,end=start+3660,granularity=60),timeout=(5,15))
        resp.raise_for_status()
        return {int(r[0]):r[4] for r in resp.json()},"Coinbase"
    symbol=FX[asset]
    resp=requests.get("https://query1.finance.yahoo.com/v8/finance/chart/"+symbol,
        headers={"User-Agent":"Mozilla/5.0"},params=dict(period1=start,period2=start+3660,interval="1m"),timeout=(5,15))
    resp.raise_for_status()
    r=resp.json()["chart"]["result"][0]
    if r["meta"]["symbol"]!=symbol:
        raise ValueError("symbol")
    return dict(zip(r["timestamp"],r["indicators"]["quote"][0]["close"])),"Yahoo Finance"

def measure(state,now,fetch=candles):
    remaining=2
    for e in reversed(state.get("events",[])):
        if e.get("kind")!="haber" or not e.get("link") or not 960<=now-e["time"]<=10800:
            continue
        # First full minute after confirmation, then its close and the close 30 min later.
        start=int(e["time"]//60+1)*60
        due=[n for n in (15,30,60) if now>=start+60*(n+1)]
        for p in e.get("products",[]):
            asset=p["asset"]
            if asset not in FX and asset not in CRYPTO:
                continue
            hist=e.setdefault("windows",{}).setdefault(asset,{})
            missing=[n for n in due if str(n) not in hist]
            if not missing or not remaining or now<e.get("retry_price",{}).get(asset,0):
                continue
            remaining-=1
            e.setdefault("retry_price",{})[asset]=now+840
            try:
                prices,provider=fetch(asset,start)
                a=float(prices[start])
                if not isfinite(a) or a<=0: continue
            except (requests.RequestException,ValueError,TypeError,KeyError,IndexError,AttributeError):
                continue
            sign={"yükseliş":1,"düşüş":-1}.get(p["direction"])
            if realized(e): sign=None
            for n in missing:
                try: b=float(prices[start+n*60])
                except (ValueError,KeyError,TypeError): continue
                if b<=0 or not isfinite(b): continue
                change=round((b/a-1)*100,4)
                if abs(change)>30: continue
                hist[str(n)]=dict(start=start+60,end=start+60*(n+1),first=a,last=b,
                    provider=provider,change=change,hit=change*sign>0 if sign else None)
                if n==30: e.setdefault("observed",{})[asset]=hist["30"]

LESSONS=[
"Ekonomi okulu • Enflasyon\nAylık TÜFE bir önceki ayla, yıllık TÜFE geçen yılın aynı ayıyla karşılaştırılır. Yıllık oran düşerken fiyatlar aylık bazda artabilir. İki oranı okurken karşılaştırma dönemine bakın.",
"Ekonomi okulu • Beklenti farkı\nBir verinin önceki aya göre artması, piyasa beklentisini aştığı anlamına gelmez. Önce aynı dönem için açıklanan değerle tahmini, ardından önceki verinin revizyonunu karşılaştırın.",
"Ekonomi okulu • Baz puan\nFaiz %4,00’ten %4,25’e çıkarsa artış 25 baz puandır. Bu, 0,25 yüzde puanına karşılık gelir. Karar metninde faiz seviyesiyle değişimin büyüklüğünü ayrı okuyun.",
"Ekonomi okulu • Parite\nEUR/USD bir avronun kaç ABD doları ettiğini gösterir. Paritenin yükselmesi avronun dolara karşı değer kazandığını gösterir. Hareketin hangi para biriminden kaynaklandığını anlamak için diğer paritelere de bakın."
]
def extra(s,now,budget,education=False):
    from engagement import room,today_questions
    from quality import within_x_limit
    if s.get("pending") or room(s,now,budget)<=max(0,2-len(today_questions(s,now))) or now-max(s.get("last_submit",0),s.get("last_sent",0))<2700:
        return
    events=s.get("events",[])
    if education:
        if not s.get("recovery") or not any(v.get("status")=="ok" and v.get("checked",0)>=now-900 for v in s.get("sources",{}).values()):
            return
        if not 11<=local(now).hour<21 or any(now-e["time"]<(DAY if e.get("kind")=="eğitim" else 14400) for e in events if e.get("kind") in ("haber","eğitim")):
            return
        used={e.get("series") for e in events if now-e["time"]<7*DAY}
        for i,body in enumerate(LESSONS):
            key="ders-"+str(i)
            if key not in used and len(body)<=250:
                return key+"-"+str(local(now).date()),body,key,[]
        return
    for e in reversed(events):
        if e.get("exclude_reuse") or not e.get("observed") or now-e["time"]>4500 or not e.get("link"):
            continue
        key="tepki-"+str(e["post_id"])
        if key in s.get("seen",{}):
            continue
        for asset,row in e["observed"].items():
            if abs(row["change"])<(.10 if asset=="BIST 100" else .15) or local(row["start"]).date()!=local(now).date():
                continue
            pct=("%+.2f"%row["change"]).replace(".",",")
            body=f'{asset} • Yayın sonrası 30 dakika\n{local(row["start"]):%H:%M}–{local(row["end"]):%H:%M} TSİ aralığında değişim {pct[0]}%{pct[1:]}.\nKaynak {row["provider"]}.'
            if within_x_limit(body,e["link"]):
                return key,body+"\n"+e["link"],key,[e["link"]]

def supervise(s,now,notify):
    raw_count=os.getenv("X_FOLLOWER_COUNT","")
    if raw_count.isdecimal():
        samples=s.setdefault("followers_history",[])
        if not samples or samples[-1]["count"]!=int(raw_count):
            samples.append(dict(time=now,count=int(raw_count)))
            del samples[:-90]
    previous=s.get("scan_clock",{}).get("started",now)
    s["scan_times"]=[t for t in s.get("scan_times",[]) if now-t<8*DAY]+[now]
    news=max((e["time"] for e in s.get("events",[]) if e.get("kind")=="haber"),default=s.setdefault("monitor_since",now))
    gap=now-news
    issues={}
    if now-previous>=1800:
        issues["clock"]=f"Tarama {int((now-previous)/60)} dakika sonra yeniden başladı."
    if gap>=7200:
        causes=s.get("last_news_scan",{}).get("reasons") or ["Teyitli haber bekleniyor"]
        issues["quiet4" if gap>=14400 else "quiet2"]=f"{int(gap/3600)} saattir haber yok. "+", ".join(causes[:4])
    for service in ("BACKUP","BUFFER","GEMINI","CLOUDINARY"):
        raw=os.getenv(service+"_EXPIRES_ON") or ("2027-03-13" if service=="BACKUP" else "")
        if raw:
            try:
                days=(date.fromisoformat(raw)-local(now).date()).days
            except ValueError:
                issues[service]=service+" için tarih biçimi hatalı."
                continue
            if days<=30:
                issues[service]=f"{service} için kayıtlı son geçerlilik tarihi {raw}. Yenilemeyi kontrol edin."
    s["diagnostics"]=list(issues.values())
    attempts=s.setdefault("diagnostic_attempts",{})
    due=[k for k in issues if now-attempts.get(k,0)>=(DAY if k.isupper() else 21600)]
    if due:
        attempts.update({k:now for k in due})
        notify("Analiz Masası • Sistem takibi\n"+"\n".join(issues[k] for k in due))
    return gap>=7200

def recover(s,sources,now):
    # Do not count retired feed endpoints as active sources.
    s.get("sources",{}).pop("ECB konuşmaları",None)
    reserves=[
        ("Diken Ekonomi","diken.com.tr","https://www.diken.com.tr/kategori/ekonomi/feed/","Diken"),
        ("CNBC-e","cnbce.com","https://www.cnbce.com/rss","CNBC-e"),
        ("FXStreet","fxstreet.com","https://www.fxstreet.com/rss/news","FXStreet"),
        ("Investing Global","investing.com","https://www.investing.com/rss/news_14.rss","Investing.com Türkiye"),
        ("ECB yayınları","ecb.europa.eu","https://www.ecb.europa.eu/rss/pub.html","ECB")]
    backup_names={r[0] for r in reserves}|{"Fed para politikası","ECB istatistikleri","Fed bankacılık","BIS konuşmaları","ECB blog"}
    # Feeds from the same institution retain a shared owner for evidence checks.
    if s.get("recovery") or any(v.get("failures",0)>=3 for k,v in s.get("sources",{}).items() if k not in backup_names):
        sources.extend(dict(name=n,host=h,url=u,owner=o,primary=False) for n,h,u,o in reserves)
        sources.extend([
            dict(name="Fed bankacılık",host="federalreserve.gov",url="https://www.federalreserve.gov/feeds/press_bcreg.xml",owner="Federal Reserve",primary=True),
            dict(name="BIS konuşmaları",host="bis.org",url="https://www.bis.org/doclist/cbspeeches.rss",owner="BIS",primary=False),
            dict(name="ECB blog",host="ecb.europa.eu",url="https://www.ecb.europa.eu/rss/blog.html",owner="ECB",primary=False),
            dict(name="Fed para politikası",host="federalreserve.gov",url="https://www.federalreserve.gov/feeds/press_monetary.xml",owner="Federal Reserve",primary=True),
            dict(name="ECB istatistikleri",host="ecb.europa.eu",url="https://www.ecb.europa.eu/rss/statpress.html",owner="ECB",primary=True)])
    else:
        for name in backup_names:
            s.get("sources",{}).pop(name,None)
    return sources

def dashboard(s,now):
    from html import escape
    day=local(now).date()
    events=s.get("events",[])
    today=[e for e in events if local(e["time"]).date()==day]
    counts=s.get("daily_counts",{}).get(str(day),{})
    def table(title,rows):
        return "<section><h2>"+escape(title)+"</h2><table>"+"".join(
            "<tr><td>"+escape(str(k))+"</td><td>"+escape(str(v))+"</td></tr>" for k,v in rows)+"</table></section>"
    def recent(k,span):
        return sum(0<=now-t<span for t in s.get(k,[]))
    parts=[table("Yayın ve kullanım",[
        ("Bugün doğrulanan X yayınları",len(today)),("Bugünkü haberler",sum(e.get("kind")=="haber" for e in today)),
        ("Bugün kaydedilen taramalar",sum(local(t).date()==day for t in s.get("scan_times",[]))),
        ("Buffer çağrıları · 30 gün",recent("calls",30*DAY)),("Gemini · son 24 saat kayıtları",recent("gemini",DAY)),
        ("Son tarama aralığı (sn)",s.get("scan_clock",{}).get("gap_seconds") or "—"),
        ("Uyarılar"," · ".join(s.get("diagnostics",[])) or "—")]),table("Tarama ve eleme · bugün",counts.items())]
    editors=Counter(e.get("editor") for e in events if e.get("editor"))
    parts.append(table("Editör · yayın sayısı / son tarama",[(k,str(editors[k])+" / "+s.get("local_editor_status",{}).get(k,{}).get("status","—")) for k in sorted(set(editors)|set(s.get("local_editor_status",{})))]))
    hist=lessons(s)
    eligible=Counter(p["asset"] for e in events if e.get("kind")=="haber" and not realized(e) and now-e["time"]>=1980 for p in e.get("products",[]) if p["direction"]!="belirsiz")
    parts.append(table("30 dk · uyum / ölçülen / toplam",[(a,f"{sum(hist[a])} / {len(hist[a])} / {n}") for a,n in eligible.items()]))
    rows=[]
    for week in (0,1):
        metrics=[e["metrics"] for e in events if week*7*DAY<=now-e["time"]<(week+1)*7*DAY and e.get("metrics")]
        for key in ("impressions","replies","likes"):
            vals=[m.get(key,m.get("comments") if key=="replies" else None) for m in metrics]
            rows.append((("Bu hafta " if not week else "Önceki hafta ")+dict(impressions="gösterim",replies="yanıt",likes="beğeni")[key],sum(v for v in vals if v is not None) if any(v is not None for v in vals) else "Veri yok"))
    samples=s.get("followers_history",[])
    rows.append(("Takipçi değişimi",samples[-1]["count"]-samples[0]["count"] if len(samples)>1 else "Ölçüm yok"))
    parts.append(table("Son iki 7 günlük dönem",rows))
    parts.append(table("Kaynak · durum / ardışık hata",[(k,str(v.get("status"))+" / "+str(v.get("failures",0))) for k,v in s.get("sources",{}).items()]))
    parts.append(table("Yayın denetimi",[(e.get("headline","")[:65],e.get("delivery_check","Ölçülmedi")) for e in today[::-1]]))
    parts.append(table("Fiyat değişimi · 15 / 30 / 60 dakika",[(a+" · "+local(e["time"]).strftime("%d.%m %H:%M")," / ".join(("%+.2f%%"%h[n]["change"]) if n in h else "—" for n in ("15","30","60"))) for e in reversed(events) for a,h in e.get("windows",{}).items()][:40]))
    parts.append(table("Makale taraması",s.get("article_scan",{}).items()))
    from strategy import report
    parts.extend(report(s,table))
    return '<style>.desk{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(345px,100%),1fr));gap:20px}.desk section{background:#192b40;border-radius:16px;padding:18px;max-height:420px;overflow:auto}.desk h2{color:#92ded1;font-size:18px}.desk td:last-child{text-align:right;color:#f7d18e}</style><h1>Analiz Masası · Yayın paneli</h1><div class="desk">'+"".join(parts)+"</div>"

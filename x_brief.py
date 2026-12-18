"""X-only timed editions. No shared credentials, state or triggers."""
import math,re,time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import requests
from radar import clock,EQUITIES
from calendar_terms import TERMS
from impact_card import Image,ImageDraw,ImageOps,font,typeset
from quality import x_weight
from topics import tagged

INDEX="BIST 100"
CORE={"WTI vadeli":"CL=F","XAUUSD":"XAU","XAGUSD":"XAG","EURTRY":"EURTRY=X",
      "USDTRY":"TRY=X","EURUSD":"EURUSD=X","BTCUSD":"BTC-USD","Brent vadeli":"BZ=F",
      "GBPUSD":"GBPUSD=X","DXY":"DX-Y.NYB"}
STOCKS={INDEX:"XU100.IS",**{c:c+".IS" for c in EQUITIES}}
AREAS={"US":"ABD","TR":"TR","EU":"Euro","DE":"DE","GB":"UK"}
def num(n,d=2):
    return f"{n:,.{d}f}".translate(str.maketrans(",.",".,"))
def pct(n):
    return ("+" if n>0 else "−" if n<0 else "")+"%"+num(abs(n))
def valid(v): return type(v) in (float,int) and math.isfinite(v) and v>0
def stamp(v):
    dt=datetime.fromisoformat(v.replace("Z","+00:00"))
    if not dt.tzinfo: raise ValueError("time zone")
    return dt.timestamp()
def get(url):
    r=requests.get(url,headers={"User-Agent":"Mozilla/5.0"},timeout=(3,6))
    r.raise_for_status()
    return r.json()
def quote(k,symbol,now):
    if k in ("XAUUSD","XAGUSD"):
        a=get("https://api.gold-api.com/price/"+symbol)
        t=stamp(a["updatedAt"])
        if a["symbol"]==symbol and a.get("currency","USD")=="USD" and valid(a["price"]) and 0<=now-t<=600:
            return dict(name=k,v=a["price"],t=t,day=None,pts=[])
        return
    a=get("https://query1.finance.yahoo.com/v8/finance/chart/"+symbol+"?interval=5m&range=1d")["chart"]["result"][0]
    meta=a["meta"]
    if meta["symbol"]!=symbol or (k in STOCKS and meta.get("currency")!="TRY"): return
    prev=meta["chartPreviousClose"]
    if not valid(prev): return
    pts=[(t+300,p) for t,p in zip(a["timestamp"],a["indicators"]["quote"][0]["close"])
         if valid(p) and t+300<=now and clock(t).date()==clock(now).date()]
    if not pts: return
    t,v=pts[-1]
    if now-t>(1500 if k in STOCKS or k=="WTI vadeli" else 600): return
    day=(v/prev-1)*100
    if abs(day)> (11 if k in STOCKS else 35): return
    return dict(name=k,v=v,t=t,prev=prev,day=day,pts=pts)

def agenda(data,now):
    rows=set()
    for e in data:
        if not isinstance(e,dict):continue
        level={"high":3,"medium":2,"3":3,"2":2}.get(str(e.get("importance")))
        region=AREAS.get(e.get("countryCode"))
        if not level or not region or e.get("timeMode")!="exact" or e.get("type")=="holiday": continue
        try:t=stamp(e["time"])
        except (ValueError,TypeError,AttributeError,KeyError):continue
        name=e.get("name")
        if not isinstance(name,str) or not name.strip() or clock(t).date()!=clock(now).date() or t<=now: continue
        for k in sorted(TERMS,key=len,reverse=True):
            name=name.replace(k,TERMS[k])
        for k,v in [('YoY','yıllık'),('MoM','aylık'),('QoQ','çeyreklik'),('Speech','konuşması')]:
            name=re.sub(k,v,name,flags=re.I)
        rows.add((int(t),region,' '.join(name.split()),level))
    best={}
    for t,reg,name,n in rows: best[t,reg,name]=max(best.get((t,reg,name),0),n)
    return sorted([(t,r,k,n) for (t,r,k),n in best.items()])
def collect(mapping,now):
    def read(pair):
        try:return quote(*pair,now)
        except (requests.RequestException,KeyError,TypeError,IndexError,ValueError,AttributeError,OverflowError):return
    with ThreadPoolExecutor(5) as pool:
        return {r["name"]:r for r in pool.map(read,mapping.items()) if r}

def analyse(q):
    idx=q.get(INDEX)
    if not idx or len(idx['pts'])<4: return
    shares=[v for k,v in q.items() if k in EQUITIES and v.get("day") is not None and v["t"]==idx["t"]]
    shares.sort(key=lambda r:-abs(r["day"]-idx["day"]))
    move=idx["day"]
    last=[v for t,v in idx["pts"]]
    height=max(last)-min(last)
    pos=(last[-1]-min(last))/height if height else .5
    trend="üst" if pos>.7 else "alt" if pos<.3 else "orta"
    line=f"Endeks, seans içi beş dakikalık kapanış aralığının {trend} bölümünde."
    if len(shares)>=5:
        rising=sum(v["day"]>0 for v in shares)
        line+=f" İzlenen {len(shares)} hisseden {rising} tanesi artıda."
        if move>0 and rising*2<len(shares): line+=" Yükseliş bu hisselerin çoğuna yayılmadı."
        elif move<0 and rising*2>len(shares):line+=" Endeksteki kayıp örneklemin çoğuna yansımadı."
    line+=" "+("Üst banda yakın kalıcılık için alımların yayılması önemli." if pos>.7 else "Alt bantta satışlar sürerse toparlanma zorlaşabilir." if pos<.3 else "Bandın dışındaki kapanışların hacimle desteklenmesi yön için belirleyici olabilir.")
    picks=[s for s in shares if abs(s["day"])>=1.5 and abs(s["day"]-move)>=1 and len(s["pts"])>=3 and s["pts"][-2][0]==s["t"]-300 and
           (s["pts"][-2][1]/s["prev"]-1)*100*s["day"]>0 and abs(s["pts"][-2][1]/s["prev"]-1)>=.01]
    return line,picks[:2],min(last),max(last)

def morning_note(q):
    if "EURTRY" in q and "USDTRY" in q and "EURUSD" in q:
        eur,usd,par=[q[k]["day"] for k in ("EURTRY","USDTRY","EURUSD")]
        if eur*usd>0 and abs(usd)>abs(par) and abs(usd)>.05:
            return "EUR/TRY ile USD/TRY aynı yönde. Dolar/TL hareketinin EUR/USD değişiminden büyük olması, lira tarafının daha baskın olabileceğine işaret ediyor."
    if "WTI vadeli" in q and "Brent vadeli" in q:
        a,b=q["WTI vadeli"]["day"],q["Brent vadeli"]["day"]
        if a*b>0 and min(abs(a),abs(b))>.1:
            return ("İki petrol kontratı da yükseliyor. Arz sıkışıklığı stok düşüşüyle teyit edilirse alımlar güçlenebilir." if a>0 else "İki petrol kontratı da geriliyor. Stok artışı talep kaygısını güçlendirirse satış baskısı sürebilir.")
    return "ABD tahvil getirileri ve dolar birlikte yükselirse değerli metaller baskı görebilir. Getirilerin gerilemesi bu baskıyı hafifletebilir." if "XAUUSD" in q or "XAGUSD" in q else "Günün yönünü değerlendirirken açıklanan verinin beklentiden farkı ve tahvil piyasasının ilk tepkisi birlikte izlenmeli."

def card(q,events,now,index,note,picks,path):
    ink="#091A2D"; gold="#EDC47C"; white="#FFF9ED"; pale="#C2D6E8"
    im=Image.new("RGB",(1440,1800),ink)
    photo=ImageOps.fit(Image.open("istanbul-finans.png").convert("RGB"),(1440,335))
    mask=Image.new("L",(1440,1));mask.putdata([int(245-195*(i/1440)**1.65) for i in range(1440)])
    photo.paste(Image.new("RGB",photo.size,ink),(0,0),mask.resize(photo.size))
    im.paste(photo,(0,0));d=ImageDraw.Draw(im)
    def line(x,y,t,n=30,c=white,style="bold",anchor="lt"):
        d.text((x,y),t,font=font(n,style),fill=c,anchor=anchor)
    def box(s,b,n=32,c=white):typeset(d,s,b,n,19,"regular",c,True)
    def tone(n):return "#68E0BF" if n>0 else "#FF9B91" if n<0 else pale
    line(60,50,"ANALİZ MASASI    /    "+clock(now).strftime("%d.%m.%Y    %H:%M TSİ"),30,gold)
    line(56,123,"BIST 100" if index else "Sabah Bülteni",82,white,"display")
    line(61,254,"İSTANBUL   •   SEANS ANALİZİ" if index else "KÜRESEL PİYASALAR   /   TÜRKİYE",29)
    d.rectangle((0,333,1440,338),fill=gold)
    if index:
        row=q[INDEX];data=[v for _,v in row["pts"]];lo,hi=min(data),max(data)
        line(60,393,num(row["v"])+" puan",55)
        line(1380,395,pct(row["day"]),53,tone(row["day"]),anchor="rt")
        line(60,476,"Önceki kapanış  "+num(row["prev"])+"     •     5 dk. kapanışlar    "+clock(row["pts"][0][0]).strftime("%H:%M")+" – "+clock(row["t"]).strftime("%H:%M TSİ"),29,pale)
        for j in range(5):
            d.line((68,575+75*j,1155,575+75*j),fill="#2B435B",width=2)
            line(1380,575+75*j,num(hi-(hi-lo)*j/4),26,pale,anchor="rm")
        pts=[(68+1085*j/(len(data)-1),875-300*(v-lo)/max(.001,hi-lo)) for j,v in enumerate(data)]
        d.line(pts,fill=tone(row["day"]),width=7)
        line(60,950,"ENDEKSTEN AYRIŞAN HİSSELER" if picks else "SEANS ARALIĞI",30,gold)
        for j,s in enumerate(picks):
            y=1020+j*115
            d.rounded_rectangle((58,y,1382,y+95),18,fill="#17334D")
            line(90,y+28,s["name"],35)
            line(362,y+30,num(s["v"])+" TL",32)
            line(736,y+30,pct(s["day"]),32,tone(s["day"]))
            gap=s["day"]-row["day"]
            line(1352,y+30,("+" if gap>0 else "")+num(gap)+" puan fark",31,tone(gap),anchor="rt")
        if not picks:line(60,1055,num(lo)+"   –   "+num(hi)+" puan",52)
        else:line(60,1275,"Fark, hisse getirisi ile BIST 100 getirisi arasındaki yüzde puan farkıdır.",26,pale,"regular")
    else:
        for j,(k,r) in enumerate(q.items()):
            x=55+(j%2)*676;y=369+(j//2)*117
            d.rounded_rectangle((x,y,x+651,y+103),16,fill="#17334D")
            line(x+19,y+16,k,28,gold);line(x+19,y+61,clock(r["t"]).strftime("%H:%M"),24,pale)
            line(x+226,y+37,num(r["v"],4 if k in ("EURUSD","GBPUSD","EURTRY","USDTRY") else 2),34)
            if r["day"] is None:line(x+625,y+39,"USD/ons",23,pale,anchor="rt")
            else:line(x+625,y+39,pct(r["day"]),27,tone(r["day"]),anchor="rt")
        line(60,983 if q else 440,"VERİ İÇİN HAZIR MISINIZ?    /    TSİ" if events else "SABAHIN ODAĞI",29,gold)
        selected=sorted(sorted(events,key=lambda e:-e[3])[:6])
        for j,(t,r,n,stars) in enumerate(selected):
            y=1048+54*j if q else 530+110*j
            line(60,y,clock(t).strftime("%H:%M")+"   "+r,27)
            line(277,y,"★"*stars,26,gold)
            box(n,(406,y-9,1383,y+36),29)
        if not selected:
            box(note,(60,1045,1375,1280),42)
            note="Yüzde değişimler önceki kapanışa göredir. Farklı piyasaların son işlem saatleri değişebildiğinden fiyatların yanındaki TSİ saatlerini dikkate alın."
        if len(events)>6:line(1380,983,f"{len(events)} olaydan öne çıkanlar",24,pale,anchor="rt")
    d.rounded_rectangle((54,1390,1386,1675),24,fill="#F2ECDC")
    line(91,1425,"PİYASA OKUMASI" if index or events else "FİYAT NOTU",27,"#926323")
    box(note,(91,1470,1345,1655),36,ink)
    line(58,1722,"Yahoo Finance  •  Gecikmeli veriler  •  TSİ" if index else "Yahoo Finance  /  Gold API  /  Biquote    •    TSİ    •    Veriler gecikmeli olabilir",25,pale,"regular")
    im.save(path)

def scheduled(s,save,now,budget,ready_at=None):
    from engagement import room,today_questions
    from publisher import image_asset,channel,submit
    from macro_feed import holding
    publish_at=max(now,ready_at or now)
    dt=clock(publish_at)
    minute=dt.hour*60+dt.minute
    index=750<=minute<840 or 960<=minute<1070
    if not index and not 600<=minute<720:return False
    if index and dt.weekday()>=5:return False
    key=("x-bist-" if index else "x-am-")+str(dt.date())
    if key in s.get("seen",{}) or holding(s,now) or room(s,now,budget,morning=not index)<=max(0,2-len(today_questions(s,now))):return False
    if publish_at-max(s.get("last_sent",0),s.get("last_submit",0))<900:return False
    check=s.setdefault("edition_checks",{})["bist" if index else "morning"]=dict(time=now,status="veri bekleniyor")
    events=[];picks=[]
    if index:
        q=collect(STOCKS,now)
        result=analyse(q)
        if not result:return False
        note,picks,lo,hi=result
        from growth import peers
        pair=peers(q)
        if pair:
            gap,sector,a,b=pair
            picks=[a,b]
            note=sector+" • "+a["name"]+", "+b["name"]+" hissesinden "+num(gap)+" yüzde puan daha iyi performans gösterdi. "+note
        row=q[INDEX]
        title="BIST 100 • "+clock(row["t"]).strftime("%H.%M TSİ")
        body=title+"\n"+num(row["v"])+" puan "+pct(row["day"])+"\n"
        if picks:body+=" | ".join(p["name"]+" "+pct(p["day"]) for p in picks)+"\n"
        body+=(sector+" • Getiri farkı "+num(gap)+" yüzde puan." if pair else note.split(". ")[0].rstrip(".")+".")
        url="https://finance.yahoo.com/quote/XU100.IS/"
    else:
        try:events=agenda(get("https://biquote.io/api/calendar?countries=US,DE,EU,TR,GB"),now)
        except (requests.RequestException,ValueError,TypeError):pass
        q=collect(CORE,now) if dt.weekday()<5 else {}
        events=[e for e in events if e[0]>publish_at]
        if len(q)<3 and not events and dt.weekday()<5:return False
        if not q and not events:
            btc=collect({"BTCUSD":"BTC-USD"},now)
            if not btc:return False
            q=btc
        title="Sabah Bülteni • "+dt.strftime("%H.%M TSİ")
        note=morning_note(q)
        body=title+"\n"+" | ".join(k+" "+num(r["v"],4 if k.endswith("TRY") else 2) for k,r in list(q.items())[:4])
        if events:
            t,r,n,_=max(events,key=lambda v:v[3])
            if len(n)<=43:body+="\n"+clock(t).strftime("%H.%M")+" "+r+" • "+n
        url="https://finance.yahoo.com/markets/" if q else "https://biquote.io/"
    check.update(prices=len(q),events=len(events),status="kart")
    text=tagged(body,url=url) or tagged(body.split("\n")[0]+"\n"+body.split("\n")[1],url=url)
    if not text:return False
    path="x-edition.png"
    card(q,events,publish_at,index,note,picks,path)
    assets=image_asset(s,save,path,key,now)
    if not assets:return False
    record=dict(title=title,headline=title,url=url,time=now,source="Yahoo Finance" if index else "Piyasa bülteni",kind="özet",series=key,category="macro",cta="yok",products=[],image=True,tags=[],evidence=[url],interval=900)
    from bulletin_clock import pause
    pause(ready_at)
    check["status"]="Buffer"
    return submit(s,save,key,text+" "+url,assets,channel(s,save),record)

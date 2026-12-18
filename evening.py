"""Analiz Masası • independent evening edition."""
from concurrent.futures import ThreadPoolExecutor
import requests
from x_brief import CORE,clock,valid,num,pct,get,Image,ImageDraw,ImageOps,font,typeset,tagged
from public_copy import clean

FOCUS={
 "BIST 100":("XU100.IS","Banka ve sanayi hisselerinin birlikte yükselmesi alımları destekler.","Bankalara yayılan satışlar toparlanmayı zorlaştırabilir."),
 "Nasdaq 100":("^NDX","ABD tahvil getirileri düşerse teknoloji hisseleri destek bulabilir.","Tahvil getirilerindeki artış yüksek değerlemeli şirketleri baskılayabilir."),
 "DAX 40":("^GDAXI","Güçlü siparişler sanayi hisselerindeki yükselişi destekleyebilir.","Enerji maliyetlerinin artması sanayi şirketlerinin marjlarını daraltabilir."),
 "WTI vadeli":("CL=F","Stok düşüşü veya sevkiyat kesintisi arz kaygısını artırabilir.","Stok artışı ve zayıf talep petrol fiyatlarında baskı yaratabilir."),
 "Bitcoin":("BTC-USD","Spot hacmin artması yükselişin kalıcılığını destekleyebilir.","Kaldıraçlı pozisyonların tasfiyesi satışları hızlandırabilir.")}
OTHERS={"Altın vadeli":"GC=F","Gümüş vadeli":"SI=F","ABD 10Y":"^TNX",
        **{k:CORE[k] for k in ("Brent vadeli","EURUSD","GBPUSD","DXY","USDTRY","EURTRY")}}
SYMBOLS={**{k:v[0] for k,v in FOCUS.items()},**OTHERS}

def price(k,now):
    sym=SYMBOLS[k]
    for host in ("query1","query2"):
        try:
            data=get(f"https://{host}.finance.yahoo.com/v8/finance/chart/{sym}?interval=5m&range=1d")
            m=data["chart"]["result"][0]["meta"]
            t,v,prev=m["regularMarketTime"],m["regularMarketPrice"],m["chartPreviousClose"]
            age=18000 if k in ("BIST 100","DAX 40") else 2100
            if m["symbol"]!=sym or not all(map(valid,(t,v,prev))) or not 0<=now-t<=age or clock(t).date()!=clock(now).date():continue
            move=(v/prev-1)*100
            if abs(move)>35:continue
            return (v,prev,move,t)
        except (KeyError,IndexError,ValueError,TypeError,requests.RequestException):continue

def collect(now):
    keys=list(SYMBOLS) if clock(now).weekday()<5 else ["Bitcoin"]
    with ThreadPoolExecutor(5) as pool:
        return {k:r for k,r in zip(keys,pool.map(lambda k:price(k,now),keys)) if r}

def reading(k,row):
    v,prev,ch,t=row
    if abs(ch)<.1:return "Önceki kapanışa yakın. "+FOCUS[k][1]
    level=num(prev)
    return "Önceki kapanış "+level+"  •  "+FOCUS[k][1 if ch>0 else 2]

def remember(s,items,now):
    from event_desk import official,card_facts,release_id
    from macro_feed import drafts
    from market_events import drafts as pairs
    from editorial_assurance import audit,enrich
    from finance_review import blocked
    day=clock(now).date()
    cache=s["evening_archive"]={k:v for k,v in s.get("evening_archive",{}).items() if clock(v["time"]).date()==day}
    lookup={i["id"]:i for i in items if clock(i["stamp"]).date()==day and i["stamp"]<=now}
    rows=list(lookup.values())
    for d in [official(i) for i in rows if i.get("primary")]+[v for _,v in drafts(rows)]+list(pairs(rows,now)):
        if not d:continue
        i=lookup[d["id"]]
        try:
            d=audit(i,enrich(i,d))
            if blocked(s,d["headline"],dict(evidence=[r["id"] for r in d["evidence"]])):continue
            key=release_id(d["story_key"],i["stamp"])
            if cache.get(key,{}).get("time",0)>=i["stamp"]:continue
            cache[key]=dict(time=i["stamp"],link=i["url"],kind="haber",headline=d["headline"],story_key=key,
                            stars=d["stars"],products=d["products"],facts=card_facts(i,d))
        except (ValueError,KeyError,TypeError,IndexError):continue

def stories(s,now):
    unique={}
    for e in list(s.get("evening_archive",{}).values())+s.get("events",[]):
        if e.get("kind")!="haber" or not e.get("link") or not e.get("headline") or not e.get("products"):continue
        if e["time"]>now or clock(e["time"]).date()!=clock(now).date():continue
        p=e["products"][0]
        facts=" • ".join(str(a)+" "+str(b) for a,b in (e.get("facts") or [])[:3])
        detail=(facts+"  /  " if facts else "")+p["asset"]+" • "+p["reason"]
        if clean(detail+e["headline"]):unique[e.get("story_key") or e["headline"]]=(e.get("stars",0),e["time"],e["headline"],detail,e["link"])
    return list({v[2]:v for v in sorted(unique.values(),reverse=True)}.values())

def render(q,rows,now,path):
    ink="#08192B";gold="#EEC782";pale="#BBCFE0";white="#FAF8F1"
    height=2400+max(0,min(len(rows),12)-3)*170
    if len(q)<3:height=1300+min(len(rows),12)*170
    bottom=height-125
    im=Image.new("RGB",(1600,height),ink)
    banner=ImageOps.fit(Image.open("istanbul-finans.png").convert("RGB"),(1600,270))
    im.paste(Image.blend(banner,Image.new("RGB",banner.size,ink),.69))
    d=ImageDraw.Draw(im)
    def line(x,y,txt,n,c=white,style="bold",anchor="lt"):
        d.text((x,y),txt,font=font(n,style),fill=c,anchor=anchor)
    def box(t,b,n=32,c=white):typeset(d,t,b,n,18,"regular",c,True)
    def tone(m):return "#65E1BE" if m>0 else "#FF9995" if m<0 else pale
    line(62,49,"ANALİZ MASASI   /   "+clock(now).strftime("%d.%m.%Y     %H:%M TSİ"),32,gold)
    line(58,120,"Akşam Bülteni",86,white,"display")
    d.rectangle((0,265,1600,270),fill=gold)
    y=312
    line(60,y,"PİYASALAR   /   SON FİYAT VE OLASI ETKİLER",32,gold)
    y+=65
    for k in FOCUS:
        if k not in q:continue
        v,prev,ch,t=q[k]
        d.rounded_rectangle((52,y,1548,y+159),20,fill="#142F49")
        line(80,y+26,k,36)
        line(80,y+95,clock(t).strftime("%H:%M TSİ"),26,pale)
        line(404,y+26,num(v),36)
        line(404,y+92,pct(ch),32,tone(ch))
        box(reading(k,q[k]),(718,y+10,1516,y+152),31)
        y+=174
    extra=[k for k in OTHERS if k in q]
    if extra:
        line(60,y+18,"DÖVİZ, EMTİA VE TAHVİL",30,gold)
        y+=78
        for i,k in enumerate(extra):
            x=55+500*(i%3);z=y+114*(i//3)
            v,prev,ch,t=q[k]
            d.rounded_rectangle((x,z,x+487,z+103),15,fill="#112941")
            line(x+18,z+13,k+"   "+clock(t).strftime("%H:%M"),25,pale)
            line(x+18,z+53,("%" if k=="ABD 10Y" else "")+num(v,4 if k.endswith(("USD","TRY")) else 2),30)
            label=f"{(v-prev)*100:+.1f} bp".replace(".",",") if k=="ABD 10Y" else pct(ch)
            line(x+464,z+55,label,27,tone(ch),anchor="rt")
        y+=114*((len(extra)+2)//3)
    y+=18
    line(60,y,"GÜNÜN GELİŞMELERİ VE ETKİLERİ" if rows else "İZLENECEK SEVİYELER",31,gold)
    y+=56
    notes=[(r[2],r[3]) for r in rows] or [(k,"Önceki kapanış "+num(q[k][1])+" • Son fiyat "+num(q[k][0])) for k in FOCUS if k in q]
    notes=notes[:min(12,(bottom-y)//142)]
    h=(bottom-y)//len(notes)
    for title,detail in notes:
        d.line((60,y,1540,y),fill="#36516B",width=2)
        typeset(d,title,(60,y+4,1540,y+int(.43*h)),33,18,"bold",white,True)
        box(detail,(60,y+int(.43*h),1540,y+h-4),29,pale)
        y+=h
    line(60,bottom+30,"Yahoo Finance  •  Önceki kapanışa göre değişim  •  TSİ  •  Fiyatlar gecikmeli olabilir",27,gold)
    line(60,bottom+75,"ABD seansı tamamlanmadan alınan değerler gün içidir. Vadeli emtia fiyatları USD cinsindendir.",24,pale,"regular")
    im.save(path)

def run(s,save,now,budget,ready_at=None):
    from engagement import room,today_questions
    from publisher import submit,image_asset,channel
    from macro_feed import holding
    publish_at=max(now,ready_at or now)
    dt=clock(publish_at);minute=dt.hour*60+dt.minute
    key="edition-"+str(dt.date())+"-aksam"
    if not 1230<=minute<1380 or key in s.get("seen",{}):return False
    if holding(s,now) or room(s,now,budget,evening=True)<=max(0,2-len(today_questions(s,now))):return False
    if publish_at-max(s.get("last_submit",0),s.get("last_sent",0))<900:return False
    q=collect(now);rows=stories(s,now)
    check=s.setdefault("edition_checks",{})["evening"]=dict(time=now,prices=list(q),stories=len(rows))
    main=[k for k in FOCUS if k in q]
    if not main or (dt.weekday()<5 and len(main)<(3)):return False
    title="Akşam Bülteni • "+dt.strftime("%H.%M TSİ")
    body=title+"\n"+" · ".join(k+" "+pct(q[k][2]) for k in main)
    text=tagged(body+"\n"+rows[0][2]) if rows else ""
    text=text or tagged(body)
    if not text or not clean(text):return False
    path="evening.png"
    render(q,rows,publish_at,path)
    assets=image_asset(s,save,path,key,now)
    if not assets:return False
    record=dict(title=title,headline=title,url="",source="Analiz Masası",kind="özet",time=now,series="aksam",category="macro",cta="yok",products=[],image=True,tags=[],evidence=[r[4] for r in rows[:12]],interval=900)
    from bulletin_clock import pause
    pause(ready_at)
    check["status"]="hazır"
    return submit(s,save,key,text,assets,channel(s,save),record)

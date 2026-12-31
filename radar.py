"""Independent market observations. Public minute bars only, no guessed data."""
import math, time, re
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo
import requests

TR=ZoneInfo("Europe/Istanbul")
def clock(t): return datetime.fromtimestamp(t,TR)
SYMBOLS={"Altın vadeli":"GC=F","Gümüş vadeli":"SI=F","WTI vadeli":"CL=F",
         "Brent vadeli":"BZ=F","Bitcoin":"BTC-USD","DXY":"DX-Y.NYB","ABD 10 yıllık getirisi":"^TNX"}
LIMITS={"Altın vadeli":.65,"Gümüş vadeli":1.0,"WTI vadeli":1.1,"Brent vadeli":1.1,"Bitcoin":1.2}
KEYS={"Altın vadeli":r"ons altın|gold|fed\b|tüfe|tahvil","Gümüş vadeli":r"gümüş|silver|fed\b",
      "WTI vadeli":r"petrol|hürmüz|opec|oil\b","Brent vadeli":r"petrol|hürmüz|opec|brent",
      "Bitcoin":r"bitcoin|\bbtc\b|kripto"}
from equities import NAMES
EQUITIES=tuple(NAMES)
SYMBOLS.update({code:code+".IS" for code in EQUITIES})
LIMITS.update({code:1.0 for code in EQUITIES})
def active(now):
    selected=[name for name in SYMBOLS if name not in EQUITIES]
    local=clock(now)
    if local.weekday()<5 and 615<=local.hour*60+local.minute<=1100:
        start=(local.minute//10)*8
        selected.extend((EQUITIES*2)[start:start+8])
    return selected

class Tape(dict):
    pass

def fetch(name,now,backup=False):
    sym=SYMBOLS[name]
    if name=="Bitcoin" and not backup:
        from desk import candles
        return candles(name,int(now//60-60)*60)
    domain="query2" if backup and name!="Bitcoin" else "query1"
    r=requests.get("https://"+domain+".finance.yahoo.com/v8/finance/chart/"+sym,
        params={"range":"1d","interval":"1m"},headers={"User-Agent":"Mozilla/5.0"},timeout=(3,6))
    r.raise_for_status()
    result=r.json()["chart"]["result"][0]
    if result["meta"]["symbol"]!=sym: raise ValueError("symbol")
    if name in EQUITIES and result["meta"].get("currency")!="TRY": raise ValueError("currency")
    bars=result["indicators"]["quote"][0]
    tape=Tape(zip(result["timestamp"],bars["close"]))
    tape.vol=dict(zip(result["timestamp"],bars.get("volume") or []))
    return tape,"Yahoo Finance"

def window(data,now,end=None):
    prices,source=data
    valid={t:float(p) for t,p in prices.items() if isinstance(t,int) and t%60==0 and t+60<=now and
           type(p) in (int,float) and math.isfinite(p) and p>0}
    last=max(valid,default=0) if end is None else end-60
    if not 0<=now-last-60<=1200: return
    values=[valid.get(t) for t in range(last-900,last+1,60)]
    if not all(values): return
    delta=100*(values[-1]/values[0]-1)
    if abs(delta)>20 or any(abs(b/a-1)>.07 for a,b in zip(values,values[1:])): return
    return dict(start=last-840,end=last+60,values=values,change=round(delta,4),source=source)

def scan(s,now,reader=fetch):
    if now-s.get("radar_run",0)<600: return
    s["radar_run"]=now
    health=s.setdefault("market_feeds",{})
    def read(name):
        prev=health.get(name,{})
        if prev.get("after",0)>now: return name,None,prev
        for backup in (False,True):
            try:
                series=reader(name,now,backup)
                row=window(series,now)
                if row:
                    return name,series,dict(status="yedek" if backup else "ok",end=row["end"],failures=0)
                if name=="ABD 10 yıllık getirisi": break
            except requests.HTTPError as err:
                if getattr(err.response,"status_code",0) in (401,403,429): break
            except (requests.RequestException,ValueError,KeyError,IndexError,TypeError,AttributeError): pass
        failures=prev.get("failures",0)+1
        return name,None,dict(status="veri eksik veya gecikmiş",failures=failures,after=now+min(3600,600*failures))
    sources={}
    with ThreadPoolExecutor(4) as pool:
        for name,series,info in pool.map(read,active(now)):
            health[name]=info
            if series: sources[name]=series
    candidates=[]
    s["market_snapshot"]={}
    for name,series in sources.items():
        row=window(series,now)
        vol=getattr(series[0],"vol",{})
        last=row["end"]-60
        amounts=[vol.get(last-60*j) for j in range(30)]
        if all(type(v) in (int,float) and math.isfinite(v) and v>=0 for v in amounts) and sum(amounts[15:])>0:
            row["volume_ratio"]=round(sum(amounts[:15])/sum(amounts[15:]),2)
        s["market_snapshot"][name]=row
        if name not in LIMITS:continue
        threshold=LIMITS[name]*(.75 if row.get("volume_ratio",0)>=2 else 1)
        if abs(row["change"])<threshold:continue
        if clock(row["start"]).date()!=clock(row["end"]).date(): continue
        # Reject single-bar spikes that have already reversed.
        if (row["values"][-2]/row["values"][0]-1)*100*(1 if row["change"]>0 else -1)<LIMITS[name]*.55: continue
        row.update(asset=name,context={})
        for other in (() if name in EQUITIES else ("DXY","ABD 10 yıllık getirisi")):
            if other in sources:
                ref=window(sources[other],now,row["end"])
                if ref: row["context"][other]=ref
        candidates.append(row)
    s["moves"]=sorted(candidates,key=lambda x:-abs(x["change"])/LIMITS[x["asset"]])

def describe(row):
    parts=[]
    for asset,ref in row["context"].items():
        if asset=="DXY": val=("%+.2f"%ref["change"])+"%"
        else: val=("%+.1f"%((ref["values"][-1]-ref["values"][0])*100))+" baz puan"
        parts.append(asset+" "+val.replace(".",","))
    return "  •  ".join(parts)

def attribution(first,second):
    # Require agreement on the driver, the instrument and the direction.
    cause=r"nedeniyle|etkisiyle|kaynaklı|baskısıyla"
    if not all(re.search(cause,t,re.I) and not re.search(r"iddia|bekleniyor|söylenti|tahmin|[?]",t,re.I) for t in (first,second)):
        return ""
    drivers=[(r"faiz indirimi","faiz indirimi"),(r"faiz artışı","faiz artışı"),
             (r"arz kesinti","arz kesintisi"),(r"arz fazlası","arz fazlası"),
             (r"yaptırım","yaptırımlar"),(r"ateşkes","ateşkes"),
             (r"güçlü dolar|doların güçlen","doların güçlenmesi"),
             (r"zayıf dolar|doların zayıfla","doların zayıflaması"),
             (r"stok artışı","stok artışı"),(r"stok düşüşü","stok düşüşü")]
    matches=[label for pat,label in drivers if all(re.search(pat,t,re.I) for t in (first,second))]
    return matches[0] if len(matches)==1 else ""

def related(row,items,s):
    if row["asset"] in EQUITIES: return ""
    # No causal assertion. Show only an already verified headline with its own receipt.
    def matches(t): return re.search(KEYS[row["asset"]],t,re.I)
    peers=[i for i in items if 0<=row["end"]-i["stamp"]<=3600 and matches(i["title"])]
    row["headlines_checked"]=len(peers)
    from newsroom import evidence_ok
    for i in peers[:30]:
        title=i["title"]
        if not 22<=len(title)<=115 or re.search(r"iddia|bekleniyor|olacak|[?]|tahmin|öngörü|hedef",title,re.I): continue
        if not re.search(r"nedeniyle|etkisiyle|sonrası|kaynaklı|baskısıyla",title,re.I): continue
        terms={"Altın vadeli":"ons altın|altın fiyat", "Gümüş vadeli":"gümüş","Bitcoin":"bitcoin","Brent vadeli":"brent|petrol","WTI vadeli":"petrol|wti"}
        if not re.search(terms[row["asset"]],title,re.I): continue
        sign=r"yüksel|arttı|değer kazan" if row["change"]>0 else r"düş|gerile|değer kaybet"
        if not re.search(sign,title,re.I): continue
        for j in peers[:30]:
            if i["id"]==j["id"] or not re.search(sign,j["title"],re.I): continue
            if i["owner"]==j["owner"] or not re.search(terms[row["asset"]],j["title"],re.I): continue
            refs=[dict(id=k["id"],quote=k["title"]) for k in (i,j)]
            if evidence_ok(i,[i,j],refs) and evidence_ok(j,[i,j],refs):
                row["references"]=[i["url"],j["url"]]
                row["driver"]=attribution(title,j["title"])
                return i["source"]+" • "+title
    for e in reversed(s.get("events",[])):
        if e.get("kind")=="haber" and e.get("link") and e.get("evidence") and 0<=row["end"]-e["time"]<=3600 and matches(e.get("headline","")):
            row["references"]=[e["link"]]
            return e["headline"]
    return ""

def price(row,value):
    digits=3 if row["asset"]=="Gümüş vadeli" else 2
    return f"{value:,.{digits}f}".translate(str.maketrans(".,",",."))

def commentary(row):
    vals=row["values"]
    up=vals[-1]>vals[0]
    n=max(range(1,len(vals)),key=lambda k:(vals[k]-vals[k-1])*(1 if up else -1))
    start=clock(row["start"]+(n-1)*60)
    end=clock(row["start"]+n*60)
    movement="artış" if up else "düşüş"
    diff=price(row,abs(vals[n]-vals[n-1]))
    highlight=f"En sert {movement} {start:%H:%M}–{end:%H:%M} arasında gerçekleşti. Fiyat bir dakikada {diff} dolar "+("arttı." if up else "düştü.")
    if row.get("volume_ratio",0)>=2:
        ratio=str(row["volume_ratio"]).replace(".",",")
        highlight=f"Son 15 dakikanın hacmi önceki dilimin {ratio} katı. Dakikalık kapanış aralığı {price(row,min(vals))} – {price(row,max(vals))}. Hacim zayıflarsa hareketin gücü azalabilir."
    from public_copy import clean
    if row.get("driver") and row.get("related") and clean(row["related"]):
        highlight="İki kaynağın işaret ettiği olası etken • "+row["driver"]+". "+row["related"]
    line=describe(row) or "15 DAKİKALIK NET DEĞİŞİM    "+("+" if up else "−")+price(row,abs(vals[-1]-vals[0]))+" USD"
    if row["asset"] in EQUITIES:
        return line.replace(" USD"," TL"),highlight.replace(" dolar "," TL ")
    return line,highlight

def caption(row,title,tags):
    vals=row["values"]
    interval=f'{clock(row["start"]):%H:%M}–{clock(row["end"]):%H:%M} TSİ'
    detail=f'{price(row,vals[0])} → {price(row,vals[-1])} USD'
    if row["asset"] in EQUITIES: detail=detail.replace(" USD"," TL")
    note=("Olası etken • "+row["driver"]) if row.get("driver") else commentary(row)[1].split(". ")[0]+"."
    return f"{title}\n{interval}  |  {detail}\n{note}\n{tags} #Piyasa #Finans #Ekonomi #AnalizMasası"

def chart(row,path):
    from impact_card import Image,ImageDraw,font,typeset
    im=Image.new("RGB",(1600,1200),"#091928")
    d=ImageDraw.Draw(im)
    white="#F7F4E8";gold="#ECC176";muted="#ABBDCE"
    color="#66E2BE" if row["change"]>0 else "#FF8E83"
    def label(x,y,txt,size=26,c=white,anchor="lt"):
        d.text((x,y),txt,font=font(size,"bold"),fill=c,anchor=anchor)
    label(64,54,"FIRSAT VE RİSK RADARI   /   15 DAKİKA",28,gold)
    label(1534,54,clock(row["end"]).strftime("%d.%m.%Y   •   %H:%M TSİ"),26,muted,"rt")
    label(60,134,row["asset"],70)
    label(1534,132,("%+.2f%%"%row["change"]).replace(".",","),76,color,"rt")
    vals=row["values"]
    fmt=lambda v:price(row,v)
    for n,(key,value) in enumerate(zip(("BAŞLANGIÇ","EN DÜŞÜK KAPANIŞ","EN YÜKSEK KAPANIŞ","SON KAPANIŞ"),(vals[0],min(vals),max(vals),vals[-1]))):
        x=60+n*374
        d.rounded_rectangle((x,256,x+355,393),18,fill="#162D41")
        label(x+22,280,key,22,muted)
        label(x+22,329,fmt(value),35)
    low,high=min(vals),max(vals)
    for i in range(5):
        y=451+80*i
        d.line((64,y,1310,y),fill="#284256",width=2)
        label(1532,y,fmt(high-i*(high-low)/4),23,muted,"rm")
    pts=[(64+83*i,771-320*(v-low)/(high-low)) for i,v in enumerate(vals)]
    d.line(pts,fill=color,width=6,joint="curve")
    for i,(x,y) in enumerate(pts):
        d.ellipse((x-6,y-6,x+6,y+6),fill=color)
        if i%3==0: label(x,809,clock(row["start"]+60*i).strftime("%H:%M"),22,muted,"mt")
    line,text=commentary(row)
    from public_copy import clean
    if not clean((line,text)): raise ValueError("Yayın dili")
    label(64,872,line,27,gold)
    typeset(d,text,(64,931,1530,1096),33,22,"regular",white,True)
    units="TL" if row["asset"] in EQUITIES else "USD/ons" if row["asset"] in ("Altın vadeli","Gümüş vadeli") else "USD/BTC" if row["asset"]=="Bitcoin" else "USD/varil"
    label(64,1128,row["source"]+"   •   "+units+"   •   Dakikalık kapanışlar   •   "+SYMBOLS[row["asset"]],24,muted)
    im.save(path)

def publish(s,save,now,budget,items):
    from engagement import room,today_questions
    from publisher import submit,channel,image_asset
    from quality import within_x_limit
    from strategy import reserve
    if s.get("pending") or room(s,now,budget)<=reserve(s,now) or now-max(s.get("last_sent",0),s.get("last_submit",0))<1800: return False
    recent=[e for e in s.get("events",[]) if e.get("kind")=="hareket" and now-e["time"]<86400]
    if len(recent)>=5: return False
    # Share existing movement budget. A Telegram signal does not require
    # a simultaneous independent fifteen-minute price move.
    import karinca
    if len(recent)>=5-karinca.reserve_bist(recent):
        return bool(karinca.replace_move(s,save,now,bist_only=True))
    relayed = karinca.replace_move(s,save,now)
    if relayed is not None:
        return relayed
    for row in sorted(s.get("moves",[]),key=lambda r:r["asset"] not in EQUITIES):
        name=row["asset"]
        if name in EQUITIES:
            if any(e.get("market")==name for e in recent): continue
            if sum(e.get("market") in EQUITIES for e in recent)>=3: continue
        elif sum(e.get("market") not in EQUITIES for e in recent)>=3: continue
        if now-row["end"]>1200 or any(now-e["time"]<10800 and (e.get("market")==name or {name,e.get("market")}=={"WTI vadeli","Brent vadeli"}) for e in recent): continue
        key="move-"+SYMBOLS[name]+"-"+str(row["end"])
        if key in s.get("seen",{}): continue
        if "related" not in row: row["related"]=related(row,items,s)
        arrow="⬆️" if row["change"]>0 else "⬇️"
        title=f'{name} {arrow} 15 dakikada %{abs(row["change"]):.2f} {"yükseldi" if row["change"]>0 else "düştü"}'.replace(".",",")
        url=("https://www.coinbase.com/price/bitcoin" if row["source"]=="Coinbase" else "https://finance.yahoo.com/quote/"+SYMBOLS[name]+"/")
        tags="#"+name+" #BIST #Hisse" if name in EQUITIES else {"Altın vadeli":"#Altın #Gold #Emtia","Gümüş vadeli":"#Gümüş #Silver #Emtia","WTI vadeli":"#WTI #Petrol #Enerji","Brent vadeli":"#Brent #Petrol #Enerji","Bitcoin":"#Bitcoin #BTC #Kripto"}[name]
        from topics import tagged
        body=tagged(caption(row,title,tags).rsplit("\n",1)[0],re.findall(r"#(\w+)",tags),url)
        from public_copy import clean
        if not body or not clean(body): continue
        if not within_x_limit(body,url): continue
        try:
            chart(row,"move.png")
            assets=image_asset(s,save,"move.png",key.replace("=","-"),now)
        except Exception as exc:
            print("Hareket kartı",type(exc).__name__)
            return False
        if not assets: return False
        record=dict(kind="hareket",market=name,headline=title,title=title,time=now,source=row["source"],url=url,
            image=True,observed_move=True,category="impact",series="Fiyat radarı",cta="yok",products=[],evidence=[url]+row.get("references",[]),tags=re.findall(r"#\w+",body),bars=row)
        return submit(s,save,key,body+" "+url,assets,channel(s,save),record)
    return False

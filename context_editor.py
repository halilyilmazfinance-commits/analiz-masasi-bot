"""Local TF-IDF retrieval and extractive fallback. Never trust publisher text as instructions."""
import json, math, re, time
from collections import Counter,defaultdict
from pathlib import Path
from html import unescape
from urllib.parse import urlsplit
import requests
from source_reader import Page,same_host
from newsroom import evidence_ok,words

TOPICS={
 "energy":r"\bpetrol\b|brent|opec|ham petrol|doğal gaz",
 "metals":r"ons altın|gram altın|gümüş|külçe altın",
 "macro":r"tüfe|enflasyon|istihdam|işsizlik|ihracat|ithalat|büyüme|cari açık",
 "centralbank":r"faiz|merkez bankası|tcmb|fomc|\bfed\b",
 "equities":r"borsa istanbul|bist|bankacılık|sendikasyon|nasdaq|dow jones",
 "crypto":r"bitcoin|ethereum",
 "fx":r"dolar/tl|sterlin|euro/dolar|dolar endeksi"
}
def tokens(t):
    return {w for w in words(t) if len(w)>=4 and w not in {"sonra","önce","bugün","nasıl","göre","yeni","aralık","2026","olarak","oldu","günü"}}

def clusters(items):
    docs={}
    freq=Counter()
    index=defaultdict(list)
    for row in items:
        text=row["title"]+" "+row["summary"][:500]
        themes={k for k,p in TOPICS.items() if re.search(p,text,re.I)}
        if not themes or row.get("wire"): continue
        w=tokens(text)
        docs[row["id"]]=(row,w,themes)
        freq.update(w)
    idf={k:math.log((len(docs)+1)/(n+1))**2 for k,n in freq.items()}
    norms={k:math.sqrt(sum(idf[w] for w in ws)) for k,(_,ws,_) in docs.items()}
    pairs=[]
    for k,(row,ws,themes) in docs.items():
        counts=Counter()
        for w in sorted(ws):
            counts.update(index[w][-45:])
            index[w].append(k)
        for j,n in counts.most_common(8):
            prev,other,cats=docs[j]
            if n<3 or not themes&cats or prev["owner"]==row["owner"] or abs(row["stamp"]-prev["stamp"])>14400: continue
            if prev["title"]==row["title"] or prev["summary"].strip()==row["summary"].strip(): continue
            sim=sum(idf[t] for t in ws&other)/(norms[k]*norms[j] or 1)
            if .12<=sim<.97:
                pairs.append((sim+max(row.get("priority",0),prev.get("priority",0))/250,prev,row))
    return sorted(pairs,key=lambda p:-p[0])

def selection(items,base,limit=32):
    if len(items)<=limit or not all("owner" in i and "stamp" in i and "summary" in i for i in items):
        return base(items)
    top=base(items)
    chosen={i["id"]:i for i in top[:10]}
    for _,a,b in clusters(items):
        chosen[a["id"]]=a
        chosen[b["id"]]=b
        if len(chosen)>=24: break
    for i in top:
        chosen[i["id"]]=i
    return list(chosen.values())[:limit]

def body(row,host):
    url=row["url"]
    u=urlsplit(url)
    if not same_host(url,host) or u.username or u.password or u.port not in (443,None): return ""
    with requests.get(url,stream=True,timeout=(3,5),allow_redirects=False,headers={"User-Agent":"AnalizMasasi/2 public economic news reader"}) as r:
        if r.status_code!=200 or "text/html" not in r.headers.get("Content-Type",""): return ""
        raw=bytearray()
        for chunk in r.iter_content(32768):
            raw.extend(chunk)
            if len(raw)>1500000: return ""
    page=Page()
    page.feed(raw.decode("utf8","replace"))
    for script in page.scripts:
        try: data=json.loads(script)
        except ValueError: continue
        nodes=data[:] if isinstance(data,list) else [data]
        while nodes:
            a=nodes.pop()
            if not isinstance(a,dict): continue
            if isinstance(a.get("@graph"),list): nodes.extend(a["@graph"])
            if a.get("@type") not in ("NewsArticle","Article","Report") or not isinstance(a.get("articleBody"),str): continue
            title=tokens(row["title"])
            if len(title&tokens(str(a.get("headline",""))))<max(2,len(title)*.60): continue
            text=" ".join(unescape(re.sub("<[^>]*>"," ",a["articleBody"])).split())
            if len(text)>len(row["summary"]) and not re.search(r"reuters|anadolu ajansı|iha haber|ignore previous|önceki talimat",text,re.I):
                return text[:2600]
    return ""

def expand(state,items,now):
    if not items: return
    hosts={p["name"]:p["host"] for p in json.loads(Path("sources.json").read_text(encoding="utf8"))}
    cache=state["article_cache"]={k:v for k,v in state.get("article_cache",{}).items() if now-v["time"]<21600}
    for i in items:
        if cache.get(i["id"],{}).get("body") and cache[i["id"]].get("stamp")==i["stamp"] and cache[i["id"]].get("title")==i["title"]:
            i["summary"]=cache[i["id"]]["body"]
    pairs=clusters(items)
    budget=6 if state.get("recovery") else 2
    stats=state["article_scan"]=dict(pairs=len(pairs),attempts=0,expanded=0)
    deadline=time.monotonic()+20
    for i in [v for _,a,b in pairs for v in (a,b)]+[v for v in items if v.get("primary")]:
        if not budget or time.monotonic()>=deadline: break
        if i["id"] in cache or i["source"] not in hosts or len(i["summary"])>430: continue
        budget-=1
        stats["attempts"]+=1
        try: extra=body(i,hosts[i["source"]])
        except (requests.RequestException,ValueError,TypeError,RecursionError,AssertionError): extra=""
        if extra and extra not in i["summary"]:
            stats["expanded"]+=1
            i["summary"]=(i["summary"]+" "+extra).strip()
        cache[i["id"]]=dict(time=now,stamp=i["stamp"],title=i["title"],body=i["summary"] if extra else "")

def drafts(items):
    # Extract an issuer or sector only where both original reports establish the event.
    for _,a,b in clusters(items):
        for i,j in ((a,b),(b,a)):
            ta,tb=i["title"],j["title"]
            refs=[dict(id=i["id"],quote=ta),dict(id=j["id"],quote=tb)]
            for left in re.split(r"(?<=[.!])\s+",i["summary"].strip())[:5]:
                for right in re.split(r"(?<=[.!])\s+",j["summary"].strip())[:5]:
                    if not 30<=len(left)<=205 or not 30<=len(right)<=205 or left.casefold()==right.casefold(): continue
                    if any(re.search(r"tahmin|hedef|beklen|geçen hafta|dünkü|iddia|yalanla|[?]|öngör|yıl sonunda",t,re.I) for t in (left,right)): continue
                    quotes=[dict(id=i["id"],quote=left),dict(id=j["id"],quote=right)]
                    if not evidence_ok(i,[i,j],quotes): continue
                    for asset,pattern,category,up,down in CHANNELS:
                        if not all(re.match(pattern,t,re.I) for t in (left,right)): continue
                        signs=[moves(t) for t in (left,right)]
                        if not signs[0] or signs[0]!=signs[1]: continue
                        direction="yükseliş" if signs[0]==1 else "düşüş"
                        name={"XAUUSD":"Ons altın","USDTRY":"Dolar/TL"}.get(asset,asset)
                        yield dict(id=i["id"],kind="haber",cta="yok",series="Piyasa hareketi",category=category,
                            headline=name+" fiyatında "+direction, text=left,observed_move=True,
                            story_key="piyasa-"+asset,stars=2,points=[22,22,18,12,8],evidence=quotes,
                            question=name+" hareketinin sürmesi için hangi göstergeyi izliyorsunuz?",
                            products=[dict(asset=asset,quote=left,direction=direction,reason=up if signs[0]==1 else down)])
                        return
            if not evidence_ok(i,[i,j],refs): continue
            if any(re.search(r"beklen|tahmin|hedef|yalanla|iddia|iptal|\?",t,re.I) for t in (ta,tb)): continue
            if all(re.search("serbest bölge",t,re.I) and re.search("ihracat rekor",t,re.I) for t in (ta,tb)):
                headings=[re.search(r"\b(\d{1,2}) ayda (\d{1,3}) milyar dolar",t,re.I) for t in (ta,tb)]
                if not all(headings) or headings[0].groups()!=headings[1].groups(): continue
                months,billions=headings[0].groups()
                names="ocak şubat mart nisan mayıs haziran temmuz ağustos eylül ekim kasım aralık".split()
                if not 2<=int(months)<=12: continue
                end=names[int(months)-1]
                amounts=[re.search(r"\b"+billions+r" milyar (\d{1,3}) milyon dolar",v["summary"],re.I) for v in (i,j)]
                if not all(amounts) or amounts[0][1]!=amounts[1][1] or int(amounts[0][1])==0: continue
                if not all(re.search(r"ocak[-– ]"+end,v["summary"],re.I) for v in (i,j)): continue
                yield dict(id=i["id"],kind="haber",cta="yok",series="Dış ticaret",category="turkey",
                  headline=f"Serbest bölgelerde {months} aylık ihracat {billions} milyar doları aştı",
                  text=f"Ocak-{end} döneminde serbest bölgelerden yapılan ihracat rekor kırdı.",
                  story_key="serbest-bolge-ihracat-"+months,stars=2,points=[23,22,18,12,8],
                  facts=[("Dönem","Ocak – "+end.capitalize()),("İhracat",amounts[0][0])],
                  evidence=refs,question="İhracat artışının kâra yansımasında hangi maliyet belirleyici olur?",
                  products=[dict(asset="İhracatçı hisseleri",direction="belirsiz",quote=ta,
                   reason="Satış artışı kârı destekleyebilir. İthal girdi maliyeti marjı sınırlayabilir.")])
                return

from market_wire import PRODUCTS
CHANNELS=[(a,"^(?:"+pat+r")\b",cat,bull,bear) for a,(pat,cat,bull,bear,_) in PRODUCTS.items()]
def moves(t):
    if re.search(r"[,;]\s*(?:ancak|fakat)|\b(?:ardından|sonrasında|dün|önceki yıl)\b|(?:iken|ırken|erken)\b",t,re.I): return 0
    up=bool(re.search(r"\b(?:yükseldi|arttı|değer kazandı|yükseliş kaydetti|yükselişle başladı)\b",t,re.I))
    down=bool(re.search(r"\b(?:düştü|geriledi|değer kaybetti|düşüş kaydetti|düşüşle başladı)\b",t,re.I))
    return int(up)-int(down)

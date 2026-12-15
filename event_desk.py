"""Track fresh source reports and extract comparable facts from actual releases."""
import re
from collections import defaultdict
from datetime import datetime, timezone
from newsroom import evidence_ok
from offline import official_draft, MONTHS
from quality import words

TOPICS = (
    ("ppi",r"producer price index|abd.{0,55}(?:\büfe\b|üretici fiyat|üretici enflasyon)"),
    ("cpi", r"consumer price index|abd.{0,60}(?:tüfe|tüketici fiyat|enflasyon)"),
    ("fed", r"\bfed\b|federal reserve|fomc|target range"),
    ("ecb", r"\becb\b|avrupa merkez bankası|european central bank"),
    ("boe", r"bank of england|ingiltere merkez bankası"),
    ("pce", r"personal consumption expenditures|kişisel tüketim harcamaları|\bpce\b"),
    ("gdp", r"gross domestic product|abd.{0,35}(?:büyüme|gsyh)"),
    ("tcmb", r"\btcmb\b|para politikası kurulu"),
    ("payroll", r"employment situation|nonfarm payroll|tarım dışı istihdam"),
)
CPI = re.compile(r"(?:The )?Consumer Price Index for All Urban Consumers \(CPI-U\) (rose|increased|fell|decreased|declined) (\d+(?:\.\d+)?) percent (?:on a seasonally adjusted basis )?in ([A-Za-z]+)",re.I)
TCMB = re.compile(r"(?:politika faizi olan )?bir hafta vadeli repo ihale (?:faiz oran[ıi](?:n[ıi]n?)?|oran[ıi](?:n[ıi]n?)?)\s+yüzde\s+([\d.,]+)(?:[’']?(?:ten|tan|den|dan)\s+yüzde\s+([\d.,]+)[’']?(?:e|a|ye|ya)\s+(indirilmesine|yükseltilmesine)|(?:\s+(?:düzeyinde|seviyesinde)|[’\']?(?:da|de|ta|te))\s+sabit tutulmasına)",re.I)
CANADA = re.compile(r"Kanada Merkez Bankası[’']ndan üst üste ikinci faiz (?:artışı|artırımı)[.!]?$",re.I)
LOAN = re.compile(r"(?P<company>Garanti BBVA|Akbank|İş Bankası|Yapı Kredi|VakıfBank|Halkbank).{0,80}sendikasyon kredisi (?:sağladı|aldı)[.!]?$",re.I)


def topic(item):
    from turkey_policy import important
    if important(item): return "turkey-policy"
    title = item["title"]
    for key, pattern in TOPICS:
        if re.search(pattern,title,re.I):
            return key
    return ""


def persist_queue(state, items, now):
    first = {r["id"]:r.get("first_seen",now) for r in state.get("queue",[])}
    for item in items:
        item["first_seen"] = first.get(item["id"],now)
    state["queue"] = items


def make(item, headline, asset, reason, quote, key, category, stars, facts=()):
    direction="belirsiz"
    if key in ("cpi","payroll"):
        asset="ABD tahvil getirisi"
        rising=bool(re.search(r"arttı|yükseldi",headline,re.I))
        direction="yükseliş" if rising else "düşüş"
        if key=="cpi":
            reason=("Enflasyon beklentiyi aşarsa sıkı politika beklentisi kısa vadeli getirileri yükseltebilir." if rising else
                    "Enflasyon beklenenden düşük kalırsa faiz indirimi beklentisi kısa vadeli getirileri düşürebilir.")
        else:
            reason=("İstihdam artışı beklentiyi aşarsa faiz indirimleri ötelenebilir; kısa vadeli getiriler yükselebilir." if rising else
                    "Beklenenden zayıf istihdam faiz indirimi beklentisini artırıp kısa vadeli getirileri düşürebilir.")
    if key=="cpi":
        direction="belirsiz"
        reason="Kısa vadeli getirilerin yönü, verinin Fed faiz beklentisini nasıl değiştirdiğine bağlı."
    return dict(id=item["id"], headline=headline, text=headline, kind="haber", cta="yok",
                series="Veriyi Yorumluyor", category=category, stars=stars,
                points=[29,23,19,12,9] if stars==3 else [25,22,17,12,8],
                products=[dict(asset=asset,direction=direction,reason=reason,quote=quote)],
                question=f"{asset} için hangi göstergeyi izliyorsunuz?",
                evidence=[dict(id=item["id"],quote=quote)], story_key=key, facts=list(facts))


def official(item):
    if not item["primary"]:
        return
    source = item["source"]
    data = item["title"]+" "+item["summary"]
    if source=="BLS":
        from release_monitor import PPI
        m=PPI.search(data)
        if m and m[3].lower() in MONTHS:
            action="arttı" if m[1].lower() in ("rose","increased","advanced","edged up") else "geriledi"
            title=f"ABD ÜFE {MONTHS[m[3].lower()]} ayında aylık %{m[2]} {action}."
            return make(item,title,"ABD tahvil getirisi","Faiz beklentisinin yönü, üretici fiyatlarındaki değişimin beklentiden ne kadar saptığına bağlı.",m[0],"ppi","macro",3,[("Aylık ÜFE","%"+m[2])])
        m=CPI.search(data)
        if m and m[3].lower() in MONTHS:
            month=MONTHS[m[3].lower()]
            action="arttı" if m[1].lower() in ("rose","increased") else "azaldı"
            return make(item,f"ABD TÜFE {month} ayında yüzde {m[2]} {action}.","ABD tahvilleri",
                        "Tahvil getirilerinin tepkisi enflasyon beklentisine bağlı.",m[0],"cpi","macro",3,[("Aylık değişim",m[2]+"%")])
    if source=="TCMB":
        m=TCMB.search(data)
        if m:
            rate=m[2] or m[1]
            action="korudu" if not m[2] else ("indirdi" if m[3].lower().startswith("ind") else "yükseltti")
            title=f"TCMB politika faizini yüzde {rate} seviyesinde tuttu." if not m[2] else f"TCMB politika faizini yüzde {m[1]} seviyesinden yüzde {rate} seviyesine {action}."
            return make(item,title,"USDTRY","Kur tepkisi kararın ne kadar fiyatlandığına bağlı.",m[0],"tcmb","centralbank",3,[("Önceki","%"+m[1]),("Karar","%"+rate)])
    if source in ("Federal Reserve","BLS"):
        x=official_draft([item])
        if x:
            key="fed" if source=="Federal Reserve" else "payroll"
            q=x["evidence"][0]["quote"]
            x.update(story_key=key,facts=[])
            if key=="payroll":
                m=re.search(r"\bby ([\d,]+) in ",q,re.I)
                if m:
                    x["facts"]=[("İstihdam değişimi",m[1])]
                    x["headline"]=x["text"]=x["headline"].replace(" ayında "," ayında "+m[1]+" kişi ")
            elif (m:=re.search(r"\b(?:at|to)\s+(\d+(?:[- ]\d/\d|\.\d+)?)\s+to\s+(\d+(?:[- ]\d/\d|\.\d+)?)\s+percent",q,re.I)):
                x["facts"]=[("Hedef faiz aralığı",m[1]+" – "+m[2]+"%")]
            if key=="payroll":
                model=make(item,x["headline"],"ABD tahvil getirisi","",q,key,"macro",3)
                x.update(products=model["products"],question=model["question"])
            if key=="fed" and re.search(r"decided to (raise|lower|reduce|cut) the target range",q,re.I):
                hike=bool(re.search(r"decided to raise",q,re.I))
                x["products"]=[dict(asset="DXY",direction="yükseliş" if hike else "düşüş",quote=q,
                    reason="Artış beklentiyi aşarsa faiz farkı doları destekleyebilir." if hike else "İndirim beklentiyi aşarsa faiz farkı doların aleyhine dönebilir."),
                    dict(asset="XAUUSD",direction="düşüş" if hike else "yükseliş",quote=q,
                    reason="Reel getiriler yükselirse faiz ödemeyen altın baskılanabilir." if hike else "Reel getiriler düşerse altın tutmanın fırsat maliyeti azalabilir.")]
                x["question"]="Kararın etkisini DXY üzerinden mi, ons altın üzerinden mi izlersiniz?"
            return x


def releases(items, reasons):
    groups=defaultdict(list)
    for row in items:
        x=official(row)
        if x:
            yield x
        title=row["title"].strip()
        if CANADA.fullmatch(title):
            key="boc:second-rise"
            x=make(row,"Kanada Merkez Bankası üst üste ikinci kez faiz artırdı.","Kanada doları",
                   "Artış sürprizse daha yüksek faiz Kanada dolarına talebi artırabilir.",title,key,"centralbank",3)
            x["products"][0]["direction"]="yükseliş"
        elif (m:=LOAN.fullmatch(title)) and not re.search(r"iddia|beklen|tahmin|[?]",title,re.I):
            company=m["company"]
            key="loan:"+company.casefold()
            x=make(row,company+" sendikasyon kredisi sağladı.",company+" hissesi",
                   "Kredi dış finansmana erişimi destekler. Hissede yön, borçlanma maliyetinin net faiz marjına etkisine bağlı.",title,key,"equities",2)
            x["question"]=company+" için fonlama maliyetinde hangi göstergeyi izliyorsunuz?"
        else:
            continue
        groups[key].append((row,x))
    for rows in groups.values():
        for row,x in rows:
            refs=[y["evidence"][0] for _,y in rows]
            if evidence_ok(row,items,refs):
                x["evidence"]=refs
                yield x
                break
        else:
            reasons.add("İkinci bağımsız kaynak bekleniyor")


def grouped_shortlist(items, limit=32):
    from market_selection import shortlist
    ranked=shortlist(items,len(items))
    tokens={r["id"]:{w for w in words(r["title"]) if len(w)>=4} for r in ranked}
    chosen={}
    for row in ranked:
        if row["id"] in chosen:
            continue
        chosen[row["id"]]=row
        if len(chosen)>=limit: break
        a=tokens[row["id"]]
        peers=[]
        for other in ranked:
            if other["id"] in chosen or other.get("owner")==row.get("owner"):
                continue
            b=tokens[other["id"]]
            shared=len(a & b)
            if shared>=3 and shared/min(len(a),len(b))>=.45:
                peers.append((shared/len(a|b),other))
        if peers:
            peer=max(peers,key=lambda pair:pair[0])[1]
            chosen[peer["id"]]=peer
        if len(chosen)>=limit: break
    return list(chosen.values())


def release_id(key, stamp):
    return key+":"+datetime.fromtimestamp(stamp,timezone.utc).strftime("%Y-%m-%d")


def card_facts(item, draft):
    fields=list(draft.get("facts") or [])
    data=item["title"]+" "+item["summary"]
    if len(fields)<3:
        # Only figures explicitly labelled in source text enter the comparison.
        for label, pattern in (
            ("Gerçekleşen",r"\bgerçekleşen\s*[:=]\s*(%?\s*[\d.,]+\s*(?:%|baz puan|bin kişi))"),
            ("Önceki",r"\bönceki(?: değer| faiz)?\s*[:=]\s*(%[\d.,]+|[\d.,]+\s*%)"),
            ("Beklenti",r"\bbeklenti\s*[:=]\s*(%[\d.,]+|[\d.,]+\s*%)")):
            m=re.search(pattern,data,re.I)
            if m and label not in {name for name,_ in fields} and (item["primary"] or sum(m[0] in ref.get("quote","") for ref in draft.get("evidence",[]))>=2): fields.append((label,m[1]))
    if not fields and draft.get("category")=="equities":
        q=draft["products"][0]["quote"]
        m=re.search(r"\b\d+(?:[.,]\d+)?\s+(?:milyon|milyar)\s+(?:dolar|avro|lira|TL)\b",q,re.I)
        if m and (item["primary"] or sum(m[0] in ref.get("quote","") for ref in draft.get("evidence",[]))>=2): fields.append(("Haberdeki tutar",m[0]))
        if not fields and draft.get("story_key","") and draft["story_key"].startswith("loan:"): fields.append(("Finansman işlemi","Sendikasyon kredisi"))
    return fields[:3]


def enrich_release(row):
    """Read the current official release when the feed only provides its headline."""
    from urllib.parse import urlsplit
    import requests
    import html
    config={
        "Federal Reserve":("federalreserve.gov",r"/newsevents/pressreleases/monetary\d{8}a\.htm$",r"the Committee decided to"),
        "BLS":("bls.gov",r"/news\.release/(?:archives/)?(?:cpi|empsit)(?:_\d+)?\.(?:nr0\.htm|htm)$",r"(?:The Consumer Price Index for All Urban Consumers|(?:Total )?nonfarm payroll employment (?:rose|increased|decreased|declined|fell))"),
        "TCMB":("tcmb.gov.tr",r"/",r"(?:politika faizi olan )?bir hafta vadeli repo ihale"),
    }
    if row.get("source") not in config or not row["primary"]: return
    host,path,start=config[row["source"]]
    parsed=urlsplit(row["url"])
    if parsed.scheme!="https" or parsed.hostname not in (host,"www."+host) or not re.search(path,parsed.path,re.I): return
    if row["source"]=="TCMB" and not re.search("faiz|para politikası",row["title"],re.I): return
    if re.search(start,row["summary"],re.I): return
    try:
        response=requests.get(row["url"],timeout=7,allow_redirects=False)
        if response.status_code!=200: return
        plain=" ".join(html.unescape(re.sub(r"<[^>]+>"," ",response.text)).split())
        match=re.search(start,plain,re.I)
        if match: row["summary"]=plain[match.start():match.start()+1200]
    except requests.RequestException:
        pass

REACTION=re.compile(r"(?P<event>Fed faiz kararı|TCMB faiz kararı|ABD TÜFE verisi|ABD tarım dışı istihdam verisi)"
                    r"(?:nın|nin)? (?:sonrası|sonrasında|ardından)\s+(?P<asset>ons altın|dolar/TL|ABD tahvilleri|EURUSD)"
                    r"\s+yüzde\s+(?P<value>\d+(?:[.,]\d+)?)\s+(?P<move>yükseldi|geriledi|düştü|arttı)[.!]?$",re.I)


def followups(items, events):
    keys={"fed faiz kararı":"fed","tcmb faiz kararı":"tcmb","abd tüfe verisi":"cpi","abd tarım dışı istihdam verisi":"payroll"}
    assets={"ons altın":("XAUUSD","Altının tepkisinin sürmesi reel faizlere bağlı."),
            "dolar/tl":("USDTRY","Kur tepkisinin sürmesi faiz beklentisine bağlı."),
            "abd tahvilleri":("ABD tahvilleri","Tahvil tepkisinin sürmesi getiri beklentisine bağlı."),
            "eurusd":("EURUSD","Euro tepkisinin sürmesi faiz beklentisine bağlı.")}
    groups=defaultdict(list)
    for row in items:
        m=next((REACTION.fullmatch(sentence.strip()) for sentence in [row["title"]]+re.split(r"(?<=[.!?])\s+",row["summary"]) if REACTION.fullmatch(sentence.strip())),None)
        if not m: continue
        event=keys[m["event"].lower()]
        initial=next((e for e in reversed(events) if (e.get("story_key") or "").startswith(event+":")
                      and not e.get("followup") and 0<=row["stamp"]-e["time"]<=21600),None)
        if not initial: continue
        groups[(initial["story_key"],m["asset"].lower(),m["value"],m["move"].lower())].append((row,m))
    for (key,asset,value,move),rows in groups.items():
        refs=[dict(id=r["id"],quote=m[0]) for r,m in rows]
        for row,m in rows:
            if evidence_ok(row,items,refs):
                symbol,reason=assets[asset]
                x=make(row,m[0],symbol,reason,m[0],key+":reaction:"+symbol,"impact",2,[("Gözlenen hareket",value+"%")])
                x["products"][0]["direction"]="yükseliş" if move in ("yükseldi","arttı") else "düşüş"
                x.update(followup=True,evidence=refs)
                yield x
                break


# Secondary-source fallback requires the same instrument, reference month,
# reporting basis, unit, movement and figure in independently written reports.
US_MONTH=r"(ocak|şubat|mart|nisan|mayıs|haziran|temmuz|ağustos|eylül|ekim|kasım|aralık)"
def prices(label):
    return re.compile(r"ABD(?:[’']de|\s+).*?(?:"+label+r")\)?\s*,?\s*"+US_MONTH+
                      r"[’']?(?:ta|te|da|de| ayında)?\s+aylık(?: bazda)?\s+(?:yüzde\s+|%\s*)(\d+(?:[.,]\d+)?)\s+"
                      r"(arttı|artarken|yükseldi|yükselirken|azaldı|azalırken|düştü|düşerken|geriledi|gerileyerek|gerilerken)\b",re.I)
US_CPI=prices(r"TÜFE|tüketici fiyatları(?: endeksi)?|enflasyon")
US_PPI=prices(r"\bÜFE\b|üretici fiyatları(?: endeksi)?")
US_JOBS=re.compile(r"ABD(?:[’']de|\s+).*?tarım dışı istihdam\s*,?\s*"
                   +US_MONTH+r"(?:ta|te|da|de| ayında)?\s+(\d+(?:[.,]\d+)?)\s+(bin(?: kişi)?|kişi)\s+(arttı|yükseldi|azaldı|düştü)\b",re.I)
def secondary_releases(items,reasons):
    groups=defaultdict(list)
    for row in items:
        for sentence in re.split(r"(?<=[.!?])\s+",row["title"]+". "+row["summary"]):
            if re.search(r"çekirdek|iddia|[?]",sentence,re.I):
                continue
            for pattern,key in ((US_PPI,"ppi"),(US_CPI,"cpi"),(US_JOBS,"payroll")):
                match=pattern.search(sentence)
                if not match or len(match[0])>360 or re.search(r"beklen|tahmin|öngör",sentence[:match.end()],re.I): continue
                month,value=match[1].capitalize(),match[2]
                up=match.groups()[-1].lower() in ("arttı","yükseldi","artarken","yükselirken")
                unit="%" if key in ("cpi","ppi") else match[3].lower().split()[0]
                groups[key,month,value,unit,up].append((row,match[0]))
                break
    signatures=defaultdict(set)
    for key,month,value,unit,up in groups:
        signatures[key,month].add((value.replace(",","."),unit,up))
    for (key,month,value,unit,up),pairs in groups.items():
        if len(signatures[key,month])>1:
            reasons.add("Kaynak rakamları uyuşmuyor")
            continue
        refs=[dict(id=r["id"],quote=q) for r,q in pairs]
        for row,quote in pairs:
            if not evidence_ok(row,items,refs): continue
            action="arttı" if up else "azaldı"
            if key=="ppi":
                title=f"ABD ÜFE {month} ayında aylık yüzde {value} {action}."
                fact=("Aylık ÜFE",("+" if up else "-")+"%"+value)
            elif key=="cpi":
                title=f"ABD TÜFE {month} ayında aylık yüzde {value} {action}."
                fact=("Aylık TÜFE",("+" if up else "-")+"%"+value)
            else:
                title=f"ABD tarım dışı istihdamı {month} ayında {value} {unit} {action}."
                fact=("İstihdam değişimi",value+" "+unit)
            x=make(row,title,"ABD tahvil getirisi" if key=="ppi" else "ABD tahvilleri","Tahvil getirilerinin tepkisi beklenti farkına bağlı.",quote,key,"macro",3,[fact])
            x["evidence"]=refs
            yield x
            break
        else:
            reasons.add("İkinci bağımsız kaynak bekleniyor")

def growth_releases(items,reasons):
    """Build a local GDP desk from comparable Turkish releases, with original quotes."""
    pattern=re.compile(r"ABD ekonomisi[,]?\s+(?:yılın\s+)?(ilk|birinci|ikinci|üçüncü|dördüncü|son)\s+çeyre(?:kte|ğinde)\s+(yıllıklandırılmış(?: bazda)?\s+)?yüzde\s+(\d+(?:[.,]\d+)?)\s+(büyüdü|daraldı)\b",re.I)
    groups=defaultdict(list)
    for row in items:
        for sentence in re.split(r"(?<=[.!?])\s+",row["title"]+". "+row["summary"]):
            m=pattern.search(sentence)
            if m and not re.search(r"tahmin|öngör|bekleniyor|[?]",sentence,re.I):
                groups[m[1].lower(),bool(m[2]),m[3].replace(",","."),m[4].lower()].append((row,m[0]))
                break
    for signature,rows in groups.items():
        if any(key[:2]==signature[:2] and key!=signature for key in groups):
            reasons.add("Kaynak rakamları uyuşmuyor")
            continue
        refs=[dict(id=row["id"],quote=q) for row,q in rows]
        for row,q in rows:
            if not evidence_ok(row,items,refs): continue
            x=make(row,q,"ABD tahvil getirisi","Büyümenin faiz beklentisini değiştirmesi, verinin beklentiden sapmasına bağlı.",q,"gdp","macro",3)
            x["evidence"]=refs
            yield x
            break

import re
from equities import NAMES,EVENTS
from quality import x_weight

SETS=[
 (r"yatırımcı testi","FinansalOkuryazarlık YatırımcıTesti Yatırım Finans Ekonomi PiyasaAnalizi"),
 (r"akşam bülteni","AkşamBülteni Piyasalar Ekonomi Finans PiyasaAnalizi KüreselPiyasalar Yatırım GününÖzeti Borsa Piyasa"),
 (r"nasdaq 100","Nasdaq100 Nasdaq Teknoloji"),
 (r"dax 40","DAX40 Almanya Avrupa"),
 (r"hürmüz|hormuz","Hürmüz Petrol Brent WTI Enerji HamPetrol Tanker Navlun Emtia Jeopolitik"),
 (r"sabah bülteni","SabahBülteni Piyasalar Ekonomi Finans Gündem KüreselPiyasalar PiyasaAnalizi VeriTakvimi Yatırım Borsa"),

 (r"\bbist\s*100\b","BIST100 BIST Borsa Piyasa Hisse HisseSenedi Borsaİstanbul"),
 (r"\btcmb\b","TCMB Faiz TL MerkezBankası ParaPolitikası"),
 (r"\beth\b|ethereum","ETH Ethereum Kripto KriptoPara Blockchain"),
 (r"kaldıraç|işlem|risk yönetimi|zarar durdur","Trading Trader RiskYönetimi İşlem Yatırımcı"),
 (r"istihdam|tarım dışı","İstihdam İşGücü İşsizlik MakroEkonomi Veri"),
 (r"nasdaq|s&p 500|dow jones","ABD WallStreet Borsa Hisse Endeks"),

 (r"\b(?:gram altın|altında (?:yükseliş|düşüş))","Altın Gümüş Kuyumcu GramAltın"),
 (r"\beuro\b|eurusd|eurtry","Euro Döviz EUR Forex"),
 (r"\b(?:dxy|dolar endeksi)\b","DXY Dolar USD Döviz"),
 (r"\b(?:brent|wti)\b","Petrol Enerji"),
 (r"ihalede|ihalesinde","İhale ŞirketHaberleri"),
 (r"borsa istanbul|\bbist|hisse|temettü|bedelsiz|bedelli","BIST Borsa Piyasa Hisse HisseSenedi Borsaİstanbul PayPiyasası BorsaGündem BISTHaber"),
 (r"\b(?:altın(?:ın|a|ı)?|gold|xauusd)\b","Altın Gümüş Kuyumcu XAUUSD OnsAltın Gold Emtia DeğerliMetaller Forex Foreks"),
 (r"gümüş|silver|xagusd","Gümüş Silver XAGUSD Emtia DeğerliMetaller Forex Foreks"),
 (r"döviz|forex|dolar|eurusd|usdjpy|gbpusd|usdtry|dxy","Forex Foreks Döviz Kur Parite FX"),
 (r"brent|wti|petrol|ham petrol","Petrol Oil Enerji Emtia HamPetrol EnerjiPiyasası"),
 (r"bitcoin|\bbtc\b","Bitcoin BTC Kripto KriptoPara Blockchain DijitalVarlık"),
 (r"abd üfe|abd tüfe|enflasyon|tahvil|\bfed\b|faiz","Faiz ParaPolitikası MakroEkonomi EkonomikVeri"),
 (r"abd üfe|üretici fiyat","ÜFE ÜreticiFiyatları Enflasyon"),
 (r"abd tüfe|tüketici fiyat","TÜFE Enflasyon"),
 (r"\bfed\b|fomc|federal reserve","Fed Faiz ABD FOMC Dolar Tahvil ParaPolitikası MerkezBankası"),
 (r"abd tahvil","ABD Tahvil Getiri"),
 (r"\btcmb\b|merkez bankası","MerkezBankası ParaPolitikası Faiz")]
def pool(context,base=()):
    tags=list(base)
    for code in NAMES:
        if re.search(r"\b"+code+r"\b",context,re.I):
            tags.extend([code,"BIST","Hisse","Borsa","HisseSenedi","Borsaİstanbul","PayPiyasası"])
    for _,headline,_,extra in EVENTS:
        if headline in context: tags.extend(extra.split())
    for pattern,extra in SETS:
        if re.search(pattern,context,re.I): tags.extend(extra.split())
    tags.extend("Piyasa Finans Ekonomi Yatırım Piyasalar Analiz FinansHaber PiyasaAnalizi EkonomiHaber FinansalPiyasalar".split())
    seen=set()
    for t in tags:
        key=t.casefold()
        if key not in seen and re.fullmatch(r"\w+",t):
            seen.add(key)
            yield t


URL=re.compile(r"https?://\S+")
TAG=re.compile(r"(?<!\w)#(\w+)")
def hashtags(text):
    return TAG.findall(URL.sub("",text))

def candidates(context,base):
    # Keep the most specific terms from each subject, including mixed polls.
    groups=[]
    codes=[k for k in NAMES if re.search(r"\b"+k+r"\b",context,re.I)]
    if codes:
        groups.append(codes+["BIST","Borsa","Piyasa","Hisse","HisseSenedi","Borsaİstanbul","PayPiyasası"])
    for pat,terms in SETS:
        if re.search(pat,context,re.I):
            groups.append(terms.split())
    lead=codes+[t for g in groups for t in g[:2]]
    for code in ("XAUUSD","XAGUSD","USDTRY","EURTRY","EURUSD","GBPUSD","USDJPY","WTI","Brent","Nasdaq","TCMB","Fed"):
        if re.search(r"\b"+code+r"\b",context,re.I): lead.insert(0,code)
    if "Altın" in lead: lead.append("Kuyumcu")
    if codes or "BIST" in lead: lead+=["BIST","Borsa","Piyasa","Hisse","HisseSenedi"]
    lead.extend(base)
    return list(pool(context,lead))

def tagged(body,base=(),url=""):
    clean=URL.sub("",body)
    clean=TAG.sub("",clean).strip()
    # Keep links attached to the corresponding story.
    raw=re.sub(r"https?://\S+|(?<!\w)#\w+",lambda m:m[0] if m[0].startswith("http") else "",body)
    raw="\n".join(line.strip() for line in raw.splitlines() if line.strip())
    tags=candidates(clean,base)
    if not raw or not clean: return ""
    variants=[raw]
    shorter=raw
    for phrase in ["Gelişmeleri takip edin.","Genel sorular için DM.","Yanıta harfini yaz.","Seçimini ne belirledi?","Veri sonrası ilk tepki izlenecek."]:
        shorter=shorter.replace(phrase,"")
    shorter=shorter.replace("Sabah izleme listesi","Sabah").replace("Bugünün odağı: ","").replace("Dünden: ","")
    shorter=re.sub(r" +"," ",shorter).strip()
    if shorter!=raw: variants.append(shorter)
    if "Sabah izleme listesi" in raw: variants.reverse()
    for core in variants:
        room=280-x_weight(core)-(24 if url else 0)
        picked=[]
        for j,t in enumerate(tags):
            cost=x_weight("#"+t)+1
            need=max(0,9-len(picked))
            rest=sorted(x_weight("#"+s)+1 for s in tags[j+1:])
            if cost<=room and len(rest)>=need and cost+sum(rest[:need])<=room:
                picked.append(t)
                room-=cost
            if len(picked)==15: break
        if len(picked)>=10:
            return core+"\n"+" ".join("#"+t for t in picked)
    return ""

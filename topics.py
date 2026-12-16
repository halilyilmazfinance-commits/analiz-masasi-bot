import re
from equities import NAMES,EVENTS
from quality import within_x_limit

SETS=[
 (r"ihalede|ihalesinde","İhale ŞirketHaberleri"),
 (r"borsa istanbul|\bbist|hisse|temettü|bedelsiz|bedelli","BIST Borsa Hisse HisseSenedi Borsaİstanbul PayPiyasası BorsaGündem BISTHaber"),
 (r"altın|gold|xauusd","Altın XAUUSD OnsAltın Gold Emtia DeğerliMetaller Forex Foreks"),
 (r"gümüş|silver|xagusd","Gümüş Silver XAGUSD Emtia DeğerliMetaller Forex Foreks"),
 (r"döviz|forex|dolar|eurusd|usdjpy|gbpusd|usdtry|dxy","Forex Foreks Döviz Kur Parite FX"),
 (r"brent|wti|petrol|ham petrol","Petrol Oil Enerji Emtia HamPetrol EnerjiPiyasası"),
 (r"bitcoin|\bbtc\b","Bitcoin BTC Kripto KriptoPara Blockchain DijitalVarlık"),
 (r"abd üfe|abd tüfe|enflasyon|tahvil|\bfed\b|faiz","Faiz ParaPolitikası MakroEkonomi EkonomikVeri"),
 (r"abd üfe|üretici fiyat","ÜFE ÜreticiFiyatları Enflasyon"),
 (r"abd tüfe|tüketici fiyat","TÜFE Enflasyon"),
 (r"\bfed\b|abd tahvil","Fed ABD Tahvil Getiri"),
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

def tagged(body,base=(),url=""):
    existing=re.findall(r"#(\w+)",body)
    n=len(existing)
    for t in pool(re.sub(r"https?://\S+","",body),base):
        if n>=15: break
        if t in existing: continue
        test=body+("\n" if n==len(existing) else " ")+"#"+t
        if within_x_limit(test,url or "https://x.com"):
            body=test
            n+=1
    return body

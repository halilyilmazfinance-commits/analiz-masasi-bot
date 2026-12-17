import re,unicodedata
from urllib.parse import urlsplit,urlunsplit
def canonical(url):
    p=urlsplit(url)
    from urllib.parse import parse_qsl,urlencode
    query=sorted((k,v) for k,v in parse_qsl(p.query) if not k.lower().startswith("utm_") and k not in ("fbclid","gclid"))
    return urlunsplit((p.scheme,p.netloc.lower(),p.path.rstrip("/"),urlencode(query),""))
def words(t):
    return set(re.findall(r"\w+",unicodedata.normalize("NFKC",t).casefold()))
def duplicate(title,url,events):
    a=words(title)
    for e in events:
        if canonical(url)==canonical(e["url"]): return True
        b=words(e["title"])
        if len(a|b)>=5 and len(a&b)/len(a|b)>=0.8: return True
    return False
def validate(item,x):
    if not isinstance(x.get("text"),str) or not 4<=len(x["text"])<=230 or re.search(r"https?://|garantili kazanç",x["text"],re.I): return False
    if not isinstance(x.get("headline"),str) or not x["headline"].strip(): return False
    evidence=item["title"]+" "+item["summary"]
    # Reject numeric claims absent from the supplied primary source.
    def nums(t): return {n.replace(",",".") for n in re.findall(r"(?<!\w)\d+(?:[.,]\d+)?",t)}
    if not nums(" ".join(str(x.get(k,"")) for k in ("headline","text","impact","fact","reference"))).issubset(nums(evidence)): return False
    return True
def hashtag_policy(text,category,ident,preferred=()):
    tags={"metals":["Altın","Gümüş"],"energy":["Petrol","Enerji"],"crypto":["Kripto","Bitcoin"],"centralbank":["MerkezBankası","Faiz"],"turkey":["TürkiyeEkonomisi","Ekonomi"],"macro":["Ekonomi","Piyasalar"],"equities":["Borsa","Finans"]}
    text=re.sub(r"(?<!\w)#[\w]+","",text).strip()
    text=re.sub(r" +"," ",text)
    pool=list(dict.fromkeys(["AnalizMasası"]+tags.get(category,["Ekonomi"])+["Finans","Piyasalar","Ekonomi","EkonomiHaberleri","PiyasaGündemi","FinansHaberleri"]))
    rank={tag.lstrip("#"):i for i,tag in enumerate(preferred)}
    pool=sorted(pool,key=lambda t:-1 if t=="AnalizMasası" else rank.get(t,len(rank)))
    n=int(ident[:2],16)%100
    limit=8 if n<40 else 6 if n<65 else 4 if n<85 else 2 if n<95 else 0
    for tag in dict.fromkeys(pool[:limit]):
        if sum(1 if ord(c)<0x1100 else 2 for c in text+" #"+tag)<=230: text+=" #"+tag
    return text


def x_weight(text):
    # Conservative for emoji sequences: may over-count a joined sequence but never split one.
    body=unicodedata.normalize("NFC",text)
    def weight(c):
        cp=ord(c)
        return 1 if cp<=0x10ff or 0x2000<=cp<=0x200d or 0x2010<=cp<=0x201f or 0x2032<=cp<=0x2037 else 2
    return sum(map(weight,re.sub(r"https?://\S+", "x"*23, body)))

def within_x_limit(text,url):
    return url.startswith("https://") and x_weight(text)+24<=280

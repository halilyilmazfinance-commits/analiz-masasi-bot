"""Deterministic publication contract. All text and image variants share these checks."""
import re
import unicodedata
from quality import within_x_limit

# An asset may be discussed only when the evidence identifies it or a recognized transmission channel.
# Each rule lists source anchors, a second set of anchors for the rationale, and relevant tag candidates.
RULES={
 "İhracatçı hisseleri":("ihracat rekor|ihracat art","marj|maliyet|satış|kâr","İhracat DışTicaret Sanayi HisseSenedi Türkiye"),
 "XAUUSD":("altın|gold|bullion|real yield|reel faiz","altın|ons|getiri|faiz|dolar|talep","Altın OnsAltın XAUUSD DeğerliMetaller Emtia"),
 "XAGUSD":("gümüş|silver","gümüş|sanayi|talep|arz","Gümüş XAGUSD DeğerliMetaller Emtia"),
 "EURUSD":("euro area|eurozone|key ecb interest rates|ecb|avrupa merkez bankası|euro/dolar|eurusd|avro bölgesi","avro|euro|faiz|dolar|getiri|politika","EURUSD Euro Döviz Forex"),
 "GBPUSD":("ingiltere merkez bankası|bank of england|bank rate|sterlin|pound sterling|gbpusd","sterlin|faiz|getiri|dolar","GBPUSD Sterlin Döviz Forex"),
 "USDJPY":("bank of japan|boj|japon yeni|usd.?jpy","yen|faiz|japon|getiri","USDJPY JaponYeni Döviz Forex"),
 "USDTRY":("cari işlemler|cumhurbaşkanı|erdoğan|hazine ve maliye bakanı|mehmet şimşek|tcmb başkanı|merkez bankası başkanı|fatih karahan|bir hafta vadeli repo ihale|tcmb|türk lirası|lira kuru|dolar/tl|usdtry|asgari ücret tespit komisyonu","lira|dolar|kur|faiz","USDTRY DolarTL TürkLirası Döviz"),
 "EURTRY":("euro/tl|avro/tl|eurtry|türk lirası","lira|euro|avro|kur","EURTRY EuroTL TürkLirası Döviz"),
 "Gram altın":("gram altın|türkiye.*altın","ons|altın|kur","GramAltın Altın TürkLirası Emtia"),
 "WTI":("crude oil|petrol|oil invent|oil suppl|opec|wti","stok|petrol|arz|talep|üretim","WTI Petrol HamPetrol Enerji Emtia"),
 "Brent":("crude oil|petrol|brent|opec|oil suppl","stok|petrol|arz|talep|üretim","Brent Petrol HamPetrol Enerji Emtia"),
 "LPG":(r"\bLPG\b","talep|arz|ithalat|stok","LPG Enerji Otogaz Emtia Türkiye"),
 "Petrol ürünleri":("petrol ve petrol ürünleri","petrol|talep|arz|ithalat|stok","Petrol Enerji Emtia Türkiye"),
 "Doğal gaz":("doğal gaz|doğalgaz|natural gas|lng","gaz|stok|arz|talep","DoğalGaz Enerji Emtia LNG"),
 "Bitcoin":("bitcoin|btc","bitcoin|fon|arz|talep|likidite","Bitcoin BTC Kripto DijitalVarlıklar"),
 "Ethereum":("ethereum|ether\\b","ethereum|ağ|fon|talep|arz","Ethereum ETH Kripto DijitalVarlıklar"),
 "Kanada doları":("kanada merkez bankası|bank of canada","kanada|faiz|kur","KanadaDoları CAD Kanada Faiz Döviz"),
 "DXY":("federal reserve|fomc|dollar index|dolar endeksi|u.s. inflation|abd enflasyon","dolar|faiz|getiri|fed","DXY DolarEndeksi Dolar Döviz"),
 "ABD tahvilleri":("federal reserve|fomc|target range|treasury yield|abd tahvil|u.s. inflation|nonfarm payroll|consumer price index|tarım dışı istihdam|abd.{0,30}(?:tüfe|tüketici fiyatları|enflasyon)|fed faiz","faiz|getiri|vade|tahvil|enflasyon","ABDTahvilleri Tahvil Faiz SabitGetiri"),
 "Nasdaq":("nasdaq|semiconductor|yarı iletken|teknoloji hisseleri","teknoloji|çip|kâr|gelir|maliyet","Nasdaq Teknoloji Borsa HisseSenedi"),
 "S&P 500":("s&p 500|sp500|abd borsaları|us equities","kâr|faiz|değerleme|hisse","SP500 ABDBorsaları Borsa HisseSenedi"),
 "Dow Jones":("dow jones|dow industrial","sanayi|faiz|hisse|kâr","DowJones ABDBorsaları Borsa HisseSenedi"),
 "BIST 100":("bist|borsa istanbul|bist 100|yabancı yatırımcı.{0,95}(?:hisse|borsaya)","hisse|kâr|faiz|borsa","BIST100 Borsaİstanbul HisseSenedi Borsa"),
 "Yatırım fonları":("yatırım fon|investment fund|etf","fon|portföy|giriş|çıkış","YatırımFonları Fon Portföy SermayePiyasaları"),
 "Maden hisseleri":("kritik ham madde|critical mineral|critical raw material|madencilik|maden şirket","proje|tedarik|maden|finansman|maliyet|arz","Madencilik MadenHisseleri KritikMineraller Emtia Sanayi"),
 "Bakır":("bakır|copper","bakır|talep|arz|üretim","Bakır SanayiMetalleri Emtia Sanayi"),
 "Banka hisseleri":("bankacılık|banka hisseleri|bank earnings|bank profits|sendikasyon kredisi","marj|kredi|faiz|kâr|sermaye","Bankacılık BankaHisseleri HisseSenedi Finans"),
}
for issuer in ("Garanti BBVA","Akbank","İş Bankası","Yapı Kredi","VakıfBank","Halkbank"):
    RULES[issuer+" hissesi"]=(re.escape(issuer)+r".*sendikasyon kredisi","kredi|finansman|fonlama|marj", "Bankacılık Sendikasyon Kredi Finansman Borsa")

signal, channel, tags = RULES["ABD tahvilleri"]
RULES["ABD tahvil getirisi"]=(signal+"|producer price index|abd.{0,40}(?:üfe|üretici fiyat)|abd ekonomisi.{0,100}(?:büyüdü|daraldı)",channel,tags)
DISPLAY={"XAUUSD":"Ons altın","XAGUSD":"Ons gümüş","DXY":"DXY"}
EXTRA=(("tedarik|supply chain","TedarikZinciri"),("avrupa birliği|avrupa komisyonu|\\bab\\b|european commission","AvrupaBirliği"),
       ("faiz|interest rate|policy rate","Faiz"),("üretim|production","Üretim"),("enflasyon|inflation","Enflasyon"),
       ("istihdam|employment|payroll","İstihdam"),("yatırım|investment","Yatırım"),("ihracat|export","İhracat"),
       ("enerji|energy","Enerji"),("petrol|crude","Petrol"))
DIRECTIONS={"yükseliş":"⬆️","düşüş":"⬇️","belirsiz":"↔️"}
UNSAFE=re.compile(r"garanti(?:li)? (?:kazanç|getiri|kâr)|kesin(?:likle)? (?:yüksel|düş|art|azal)|mutlaka (?:al|sat)|\b(?:kaçırma|risksiz|uçacak|çakılacak)\b",re.I)
ABSOLUTE=re.compile(r"\b(?:yükselecek|düşecek|kazanacak|kesindir|artacaktır|azalacaktır|alınmalı|satılmalı|yükselecektir|düşecektir)\b",re.I)
GENERIC={"hangi","nasıl","neden","sizce","siz","haber","varlık","piyasa","bekliyor","etkiler","gelişme","izlersiniz","düşünüyorsunuz","genel","fiyat","veri","sonra"}

class FormatError(ValueError):
    pass


def clean(value,limit):
    if not isinstance(value,str) or not 1<=len(value.strip())<=limit or re.search(r"[\n\r#]|https?://|@\w",value):
        raise FormatError("Alan eksik, uzun veya dış bağlantı içeriyor")
    value=unicodedata.normalize("NFC"," ".join(value.split()))
    if UNSAFE.search(value): raise FormatError("Kesin yön veya getiri vaadi")
    return value


def roots(text):
    return {t[:5] for t in re.findall(r"[^\W\d_]{3,}",text.lower()) if t not in GENERIC}


from equities import NAMES,anchor
from topics import pool as topic_pool
for code in NAMES:
    RULES[code]=(anchor(code),"hisse|pay|talep|gelir|kâr",code+" BIST Borsa Hisse HisseSenedi Borsaİstanbul")

def build(item,x,preferred=()):
    if x.get("stars") not in (2,3) or type(x.get("stars")) is not int:
        raise FormatError("Önem yıldızı eksik")
    headline=clean(x.get("headline"),115)
    question=clean(x.get("question"),95)
    data=item["title"]+" "+item["summary"]
    impacts=x.get("products")
    if not isinstance(impacts,list) or not 1<=len(impacts)<=3:
        raise FormatError("Bir ila üç ilgili ürün gerekli")
    tags=["AnalizMasası"]
    used=set()
    reasons=[]
    numbers=lambda t:{n.replace(",",".") for n in re.findall(r"\d+(?:[.,]\d+)?",t)}
    for row in impacts:
        if not isinstance(row,dict): raise FormatError("Ürün alanı geçersiz")
        asset=row.get("asset")
        direction=row.get("direction")
        if not isinstance(asset,str) or not isinstance(direction,str) or asset not in RULES or asset in used or direction not in DIRECTIONS:
            raise FormatError("Ürün veya yön geçersiz")
        signal,channel,pool=RULES[asset]
        # Explicit macro transmission channels, not automatic direction assignments.
        macro=r"federal reserve|\bfed\b|fomc|nonfarm payroll|consumer price index|u\.s\. inflation|abd.{0,35}(?:tüfe|enflasyon|istihdam|faiz|tüketici fiyatları)|tarım dışı istihdam|treasury yield"
        if asset in ("XAUUSD","DXY","EURUSD","GBPUSD","USDJPY","ABD tahvilleri","Nasdaq","S&P 500","Bitcoin"):
            signal += "|"+macro
        if asset in ("Bitcoin","Nasdaq","S&P 500"):
            channel += "|faiz|likidite|getiri|risk|dolar"
        if asset in ("EURUSD","GBPUSD","USDJPY"):
            channel += "|fed|dolar|faiz|getiri"
        quote=clean(row.get("quote"),400)
        reason=clean(row.get("reason"),130)
        if quote not in " ".join(data.split()) or not re.search(signal,quote,re.I):
            raise FormatError("Ürün ile haber arasında kaynak kanıtı yok")
        if len(reason.split())<4 or not re.search(channel,reason,re.I) or ABSOLUTE.search(reason):
            raise FormatError("Ekonomik gerekçe eksik veya kesin yön içeriyor")
        if not re.search(r"bilir|abilir|ebilir|bağlı|belirsiz|sınırlı|belirleyici|koşul|olası|netleşme",reason,re.I):
            raise FormatError("Gerekçe koşullu olmalı")
        if not numbers(reason).issubset(numbers(data)):
            raise FormatError("Gerekçede kaynaksız rakam")
        used.add(asset)
        up=re.search(r"destekleyebilir|güçlenebilir|yükselebilir|artabilir|değer kazanabilir|yukarı",reason,re.I)
        down=re.search(r"baskılayabilir|zayıflayabilir|düşebilir|azalabilir|değer kaybedebilir|aşağı|baskı altında",reason,re.I)
        if direction=="yükseliş" and down and not up or direction=="düşüş" and up and not down:
            # Only reject when the directional verb explicitly names the affected asset,
            # rather than an intermediate variable such as falling yields.
            if re.search(re.escape(asset)+r"\s+(?:fiyatı\s+)?(?:düşebilir|zayıflayabilir|yükselebilir|güçlenebilir)",reason,re.I):
                raise FormatError("Ürün yönü ile gerekçe çelişiyor")
        phase="Gerçekleşen • " if x.get("observed_move") or x.get("series")=="Piyasa açılış ve kapanışları" else ""
        reasons.append(f"{phase}{DISPLAY.get(asset,asset)} {DIRECTIONS[direction]}  {reason.rstrip('.')}.")
        tags.extend(pool.split())
    if not question.endswith("?") or question.count("?")!=1 or len(question.split())<4 or not roots(question)&roots(data+" "+" ".join(used)):
        raise FormatError("Soru güncel olay veya ürüne özgü olmalı")
    if ABSOLUTE.search(question) or not numbers(headline+" "+question).issubset(numbers(data)):
        raise FormatError("Başlık veya soruda doğrulanmamış iddia")
    tags.extend(tag for pattern,tag in EXTRA if re.search(pattern,data,re.I))
    tags=list(topic_pool(headline+" "+" ".join(used),tags))
    tags=list(dict.fromkeys(tags))
    priority={t.lstrip("#"):n for n,t in enumerate(preferred) if t.lstrip("#") in tags[:7]}
    tags=tags[:2]+sorted(tags[2:],key=lambda t:priority.get(t,len(priority)))
    prefix="★"*x["stars"]+" "+headline
    short="\n".join(DISPLAY.get(r["asset"],r["asset"])+" "+DIRECTIONS[r["direction"]] for r in impacts)
    actions=x.get("cta","yorum")
    invitation={"dm":"Genel sorular için DM.","takip":"Gelişmeleri takip edin."}.get(actions)
    def fit(lines):
        for count in range(min(15,len(tags)),0,-1):
            for call in ([invitation,None] if invitation else [None]):
                parts=[prefix,lines]+([question] if lines==short+" • Gerekçe görselde." else [])+([call] if call else [])+[" ".join("#"+t for t in tags[:count])]
                body="\n".join(parts)
                if within_x_limit(body,item["url"]): return (body,count,call)
        return None
    full=fit("\n".join(reasons))
    if len(impacts)>1:
        grouped=fit(short+"\n"+impacts[0]["reason"].rstrip(".")+". Ayrıntılar görselde.")
        if grouped and (not full or full[1]<min(10,grouped[1])):
            full=grouped
    compact=fit(short+" • Gerekçe görselde.")
    if not full and not compact: raise FormatError("Zorunlu alanlar X sınırına sığmıyor")
    return full,compact

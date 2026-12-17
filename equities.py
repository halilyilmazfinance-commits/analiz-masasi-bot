"""Match the same corporate action in independent Turkish headlines."""
import re
from collections import defaultdict

NAMES=dict(THYAO="Türk Hava Yolları|THY",PGSUS="Pegasus",ASELS="Aselsan",TUPRS="Tüpraş",
 EREGL="Ereğli Demir Çelik|Erdemir",KCHOL="Koç Holding",SAHOL="Sabancı Holding",
 SISE="Şişecam",AKBNK="Akbank",ISCTR="İş Bankası",GARAN="Garanti BBVA",YKBNK="Yapı Kredi",
 BIMAS="BİM",MGROS="Migros",FROTO="Ford Otosan",TOASO="Tofaş",TCELL="Turkcell",
 TTKOM="Türk Telekom",ENKAI="Enka İnşaat",ASTOR="Astor Enerji",KUVVA="Kuvva Gıda",
 SASA="Sasa Polyester",TAVHL="TAV Havalimanları",EKGYO="Emlak Konut GYO",PETKM="Petkim",
 KRDMD="Kardemir D",KOZAL="Koza Altın",ARCLK="Arçelik",EUPWR="Europower Enerji",GESAN="Girişim Elektrik",ALARK="Alarko Holding",ENJSA="Enerjisa Enerji",OYAKC="Oyak Çimento",DOAS="Doğuş Otomotiv",SOKM="Şok Marketler",AEFES="Anadolu Efes",CCOLA="Coca-Cola İçecek",AKSEN="Aksa Enerji",BRSAN="Borusan Boru",EKOS="Ekos Teknoloji",VAKBN="VakıfBank",HALKB="Halkbank")
def anchor(code):
    return r"\b(?:"+code+"|"+NAMES[code]+r")\b"
EVENTS=[
 (r"bedelsiz sermaye artır[ıi]m.{0,32}onay(?:landı| çıktı| verdi| geldi)\b","Bedelsiz sermaye artırımına onay","Hisse fiyatı pay sayısına göre düzeltilir. Kalıcı değer artışı kârlılığa bağlı.","Bedelsiz SermayeArtırımı"),
 (r"bedelli sermaye artır[ıi]m.{0,32}onay(?:landı| çıktı| verdi| geldi)\b","Bedelli sermaye artırımına onay","Hisse üzerindeki etki, yeni kaynağın kullanımına ve pay sulanmasına bağlı.","Bedelli SermayeArtırımı"),
 (r"(?:temettü|kâr payı) (?:kararı aldı|ödeyecek|dağıtacak|dağıtımına karar verdi)\b","Temettü kararı","Hisse için temettünün sürdürülebilirliği nakit akışına bağlı.","Temettü KârPayı"),
 (r"(?:pay|hisse) geri alım programı(?:nı)? başlat(?:tı|ıldı)","Pay geri alım programı başladı","Geri alımlar talebi destekleyebilir. Etki, alım hacmine bağlı.","GeriAlım PayGeriAlımı"),
 (r"yeni (?:bir )?(?:iş |satış |ihracat )?sözleşme(?:si)? imzaladı","Yeni sözleşme imzalandı","Yeni sipariş geliri artırabilir. Hisseye etkisi kâr marjına bağlı.","Sözleşme Sipariş"),
 (r"ihale(?:de|sinde) (?:birinci oldu|en iyi teklifi verdi)\b","İhalede en iyi teklifi verdi","Hisseye etkisi sözleşmeye bağlı. En iyi teklif henüz kesin gelir anlamına gelmez.","İhale ŞirketHaberleri")]

def identify(title):
    if re.search(r"\?|iddia|beklen|başvur|(?<!en iyi )teklif|öner|iptal|redd|onaylanmad|planlı|hedef|ödemeyecek|dağıtmayacak|öncesi|öneri|onayına",title,re.I): return
    codes=[k for k in NAMES if re.search(anchor(k),title,re.I)]
    matches=[j for j,e in enumerate(EVENTS) if re.search(e[0],title,re.I)]
    if len(codes)==len(matches)==1: return codes[0],matches[0]

def drafts(items):
    from event_desk import make
    from newsroom import canonical
    groups=defaultdict(list)
    for i in items:
        pair=identify(i["title"])
        if pair and not i.get("wire") and i.get("owner"):
            groups[pair].append(i)
    for (code,j),rows in groups.items():
        for a in rows:
            peers=[b for b in rows if b["owner"]!=a["owner"] and canonical(b["url"])!=canonical(a["url"]) and
                   abs(b["stamp"]-a["stamp"])<=10800 and b["title"].casefold()!=a["title"].casefold()]
            if not peers: continue
            if j==4 and not re.search(r"\d",a["title"]): continue
            nums=lambda i:set(re.findall(r"\d+(?:[.,]\d+)*",i["title"]))
            if j==4 and not all(nums(b)==nums(a) for b in peers): continue
            if j==5:
                amount=lambda i:re.search(r"\b(\d+(?:[.,]\d+)?) milyon TL",i["title"],re.I)
                if not amount(a): continue
                peers=[b for b in peers if amount(b) and amount(a)[1]==amount(b)[1]]
                if not peers: continue
            if any(nums(a) and nums(b) and nums(a)!=nums(b) for b in peers): continue
            _,headline,reason,tags=EVENTS[j]
            if j==5:headline="İhalede en iyi teklif "+amount(a)[0]
            x=make(a,code+" • "+headline,code,reason,a["title"].lstrip("#"),"bist-"+code+"-"+str(j),"macro",2)
            x["series"]="Borsa İstanbul"
            x["evidence"]=[dict(id=i["id"],quote=i["title"]) for i in (a,peers[0])]
            yield x
            break

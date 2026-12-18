"""Source-independent discussion posts for Analiz Masası."""
from datetime import datetime
from zoneinfo import ZoneInfo

DAY = 86400
ISTANBUL = ZoneInfo("Europe/Istanbul")
TOPICS = {
    "altin": ("Ons altın", "dolar endeksi", "ABD tahvil getirileri"),
    "gumus": ("Gümüş", "sanayi talebi", "altın/gümüş oranı"),
    "euro": ("EUR/USD", "Fed açıklamaları", "ECB açıklamaları"),
    "petrol": ("WTI petrol", "stok verileri", "üretim kararları"),
    "btc": ("Bitcoin", "spot piyasa hacmi", "vadeli piyasa verileri"),
    "bist": ("BIST 100", "sektör endeksleri", "işlem hacmi"),
}
QUESTIONS = (
    "{topic} için iki ekranınız var: {a} ve {b}. Birini kapatmanız gerekse hangisini açık tutarsınız, neden?",
    "{topic} işleminiz kâra geçti, hedefe henüz varmadı. İlk hamleniz ne olur? Kendi kuralınızı tek cümlede anlatın.",
    "{topic} için doğru yönü bulup yine de zarar ettiğiniz oldu mu? Bugün aynı grafikte neyi farklı yapardınız?",
    "{topic} grafiğini açtığınızda sizi işlemden vazgeçiren ilk işaret ne? Bir örnek bırakın.",
    "{topic} için eski işlem defterinize tek bir sütun ekleseniz neyi kaydederdiniz? Neden?",
    "{topic} hakkında fikrinizi en son hangi veri değiştirdi? Önce ne düşünüyordunuz?",
    "{topic} sert hareket ettiğinde ilk beş dakikada ne yaparsınız? Beklerim diyenler, neyi görmeyi beklersiniz?",
    "{topic} tarafında öğrendiğiniz en pahalı ders neydi? Yeni başlayan birine tek cümleyle anlatın.",
)
EXPERIENCE = (
    "Tek bir altın işleminde elde ettiğiniz en yüksek kâr neydi? Tutar, yüzde veya aralık yazabilirsiniz. Sonucu en çok hangi kararınız etkiledi?",
    "Kaldıraçlı işlemlerde tek işlemde gördüğünüz en büyük kâr neydi? Planladığınız yerde mi kapattınız, erken mi çıktınız?",
    "En iyi altın işleminizi hatırlayın. Kârı taşımanızı sağlayan neydi: hedef, takip eden stop, yoksa başka bir kural mı?",
    "Tek işlemde en yüksek yüzde getiriniz hangi üründeydi? Bugün aynı işlemi aynı büyüklükte açar mıydınız?",
)
POLLS = (
    ("Fed beklentileri değişse ilk hangi piyasaya bakarsınız?", ("Ons altın","ABD tahvilleri","EUR/USD","Bitcoin")),
    ("Petrol stokları beklentiden farklı gelse ilk hangi tepkiyi izlersiniz?", ("WTI","Brent","Enerji hisseleri","Kanada doları")),
    ("Altın ve dolar birlikte yükselse ilk hangi veriye bakarsınız?", ("Reel faiz","Tahvil getirisi","Fon akışı","Risk göstergeleri")),
    ("Bir işlemi kapatırken kararınızda en ağır basan ne?", ("Hedef fiyat","Zaman sınırı","Yeni veri","Stop kuralı")),
    ("Bir sonraki analizde hangisini yan yana görelim?", ("Altın ve reel faiz","Petrol ve stoklar","Euro ve faiz farkı","Bitcoin ve hacim")),
)


def today_questions(state, now):
    day = datetime.fromtimestamp(now, ISTANBUL).date()
    return [t for k,t in state.get("seen",{}).items() if k.startswith("discussion-")
            and datetime.fromtimestamp(t, ISTANBUL).date()==day]


def evening_slot(state,now):
    dt=datetime.fromtimestamp(now,ISTANBUL)
    return int(dt.hour*60+dt.minute<1380 and "edition-"+str(dt.date())+"-aksam" not in state.get("seen",{}))

def edition_slots(state,now):
    dt=datetime.fromtimestamp(now,ISTANBUL)
    return evening_slot(state,now)+int(dt.hour<12 and "x-am-"+str(dt.date()) not in state.get("seen",{}))

def room(state, now, budget, evening=False, morning=False):
    day = datetime.fromtimestamp(now, ISTANBUL).date()
    recent = [t for t in state.get("submissions",[]) if now-t<30*DAY]
    today = sum(datetime.fromtimestamp(t, ISTANBUL).date()==day for t in recent)
    calls=state.get("calls",[])
    if state.get("pending") or now<state.get("blocked_until",0) or now<state.get("calls_after",0):
        return 0
    if any(sum(now-t<span for t in calls)+5>cap for span,cap in ((900,150),(DAY,600),(30*DAY,850))):
        return 0
    return max(0,min(12-today,budget-today,360-len(recent))-(0 if evening else evening_slot(state,now) if morning else edition_slots(state,now)))


def candidate(state, now, daily_budget):
    local=datetime.fromtimestamp(now, ISTANBUL)
    used=state.get("seen",{})
    today=today_questions(state,now)
    from growth import question_hour,quiz
    if len(today)>=2 or local.hour<question_hour(state,18 if today else 10) or not room(state,now,daily_budget):
        return
    if now-max(state.get("last_sent",0),state.get("last_submit",0))<900 or (today and now-max(today)<6*3600):
        return
    if not today and quiz(now):return quiz(now)
    # The dated slot counts older discussion posts during migration, too.
    weekly=local.isocalendar()[:2]
    experiences=sum(k.startswith("discussion-exp-") and datetime.fromtimestamp(t,ISTANBUL).isocalendar()[:2]==weekly
                    for k,t in used.items())
    if today and local.weekday() in (1,5) and experiences<2:
        options=[("exp-"+str(i),body) for i,body in enumerate(EXPERIENCE)]
    elif today and local.weekday() in (0,2,4,6):
        options=[("poll-"+str(i),q+"\n"+"  ·  ".join(chr(65+j)+") "+v for j,v in enumerate(values))
                  +"\nYanıta harfini yaz. Seçimini ne belirledi?") for i,(q,values) in enumerate(POLLS)]
        headlines=[e for e in state.get("events",[]) if e.get("kind")=="haber" and now-e["time"]<12*3600 and e.get("link")]
        if headlines:
            e=headlines[-1]
            title=e.get("headline") or e["title"]
            products=list(dict.fromkeys(p["asset"] for p in e.get("products",[]) if p.get("asset")))
            if 2<=len(products)<=3:
                choices=products+["Etki sınırlı"]
                body=title+"\nSizce en belirgin etki nerede görülür?\n"+"  ·  ".join(chr(65+j)+") "+v for j,v in enumerate(choices))+"\nYanıta harfini yaz."
                if len(body)<=240 and "discussion-poll-event-"+str(e.get("post_id")) not in used:
                    return "discussion-poll-event-"+str(e.get("post_id")),body,"yorum"
    else:
        options=[("open-"+key+"-"+str(i),q.format(topic=topic,a=a,b=b)) for key,(topic,a,b) in TOPICS.items() for i,q in enumerate(QUESTIONS)]
    performance=state.get("performance",{})
    poll=performance.get("soru seçenekli")
    opened=performance.get("soru açık")
    if today and local.weekday()==3 and poll and opened and poll["rate"]>opened["rate"]*1.2:
        options=[("poll-"+str(i),q+"\n"+"  ·  ".join(chr(65+j)+") "+v for j,v in enumerate(values))+"\nSeçiminizi hangi veri belirledi?") for i,(q,values) in enumerate(POLLS)]
    options.sort(key=lambda opt:used.get("discussion-"+opt[0],0))
    oldest=used.get("discussion-"+options[0][0],0)
    pool=[opt for opt in options if used.get("discussion-"+opt[0],0)==oldest]
    from desk import choose
    key,body=choose(pool,state,now,pool[(local.toordinal()+len(today))%len(pool)])
    recent=[e for e in state.get("events",[]) if e.get("kind")=="haber" and e.get("link") and 0<=now-e["time"]<10800 and len(e.get("products",[]))==1]
    if recent and not today:
        e=recent[-1]
        ident="open-event-"+str(e.get("post_id"))
        asset=e["products"][0]["asset"]
        prompts=[f"{asset} ilk tepkisini geri verirse fikrinizi değiştirir misiniz? Neyi izlersiniz?",
                 f"{asset} için bu haber fiyatlandı mı, etkisini henüz görmedik mi? Neden?",
                 f"{asset} için sizce haber mi daha önemli, piyasanın verdiği tepki mi?",
                 f"{asset} bugün ters yönde hareket etse ilk hangi veriye bakarsınız?"]
        question=e.get("headline","")+"\n"+prompts[local.toordinal()%len(prompts)]
        if e.get("headline") and len(question)<=225 and "discussion-"+ident not in used:
            key,body=ident,question
    return "discussion-"+key,body,"yorum"

def publish_candidate(state, save, choice, now):
    from publisher import channel, submit
    event, body, cta = choice
    record = dict(title=body, headline=body, url="", source="Analiz Masası", time=now,
                  kind="soru", cta=cta, series="Piyasa sohbeti", category="topluluk",
                  image=False, question=body, products=[], tags=[], evidence=[], interval=2700)
    from topics import tagged
    import re
    original=body
    body=tagged(body)
    if not body: return False
    record["tags"]=re.findall(r"#\w+",body)
    from growth import question_image
    try:assets=question_image(state,save,event,original,now)
    except Exception:assets=""
    if not assets:return False
    record["image"]=True
    if event.startswith("discussion-quiz-"):record["quiz_key"]=event
    return submit(state,save,event,body,assets,channel(state,save),record)

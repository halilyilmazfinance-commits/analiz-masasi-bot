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
    "{topic} takibinde önce hangisine bakıyorsunuz: {a} veya {b}? Tercihinizin sebebi ne?",
    "{topic} için bir grafik okuma rehberi hazırlasak hangi başlığı örneklerle açalım: {a} veya {b}?",
    "{topic} grafiğinde fiyat hareketini incelerken hangi zaman diliminden başlıyorsunuz? Neden?",
    "{topic} üzerine bir analiz okurken sizi en çok hangi eksik bilgi düşündürüyor?",
    "{topic} için takip listenize tek bir gösterge ekleyebilseydiniz hangisini seçerdiniz? Nasıl kullanırdınız?",
    "{topic} hakkında en sık karıştırıldığını düşündüğünüz kavram hangisi? Sonraki eğitim için önerinizi yazın.",
)

def candidate(state, now, daily_budget):
    local = datetime.fromtimestamp(now, ISTANBUL)
    if not 9 <= local.hour < 22 or state.get("pending") or now < state.get("blocked_until", 0):
        return
    submissions = [t for t in state.get("submissions", []) if now-t < 30*DAY]
    today = sum(datetime.fromtimestamp(t, ISTANBUL).date() == local.date() for t in submissions)
    calls = state.get("calls", [])
    # Leave room for channel discovery, submission and confirmation.
    if any(sum(now-t < span for t in calls)+5 > cap
           for span, cap in ((900,150), (DAY,600), (30*DAY,850))):
        return
    budget = min(daily_budget, 15, 360-len(submissions)+today)
    allowance = min(2, budget//4)
    if not allowance or today >= budget-1 or now-max(state.get("last_sent",0),state.get("last_submit",0)) < 2700:
        return
    used = {k:t for k,t in state.get("seen",{}).items() if k.startswith("discussion-")}
    if sum(datetime.fromtimestamp(t, ISTANBUL).date() == local.date() for t in used.values()) >= allowance:
        return
    if used and now-max(used.values()) < 6*3600:
        return
    choices = []
    for idx, template in enumerate(QUESTIONS):
        for key, (topic, a, b) in TOPICS.items():
            event = f"discussion-{key}-{idx}"
            if event not in used or now-used[event] >= 14*DAY:
                choices.append((used.get(event,0), event, template.format(topic=topic,a=a,b=b)))
    if choices:
        # Stable across retries. Rotate topics and prompts as the sequence advances.
        oldest = min(row[0] for row in choices)
        pool = [row for row in choices if row[0] == oldest]
        _, event, body = pool[local.toordinal() % len(pool)]
        follow = event.endswith(("-1","-5"))
        if follow:
            body += " Yeni eğitim başlıkları için Analiz Masası’nı takip edebilirsiniz."
        return event, body, "takip" if follow else "yorum"

def publish_candidate(state, save, choice, now):
    from publisher import channel, submit
    event, body, cta = choice
    record = dict(title=body, headline=body, url="", source="Analiz Masası", time=now,
                  kind="soru", cta=cta, series="Piyasa sohbeti", category="topluluk",
                  image=False, question=body, products=[], tags=[], evidence=[], interval=2700)
    return submit(state,save,event,body,"",channel(state,save),record)

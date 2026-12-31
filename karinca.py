"""Read-only Karınca relay. Only consume an existing optional movement slot."""
import json
import re
from datetime import datetime
from decimal import Decimal
from urllib.parse import urlsplit

SOURCE = "Karincaislem"
LIVE = True
WARNING = "Yatırım tavsiyesi değildir."
PRICE = r"(?:[0-9]{1,3}(?:\.[0-9]{3})*|[0-9]+)(?:,[0-9]+)?"
HEAD = r"[^\w\s]+\s+([A-Z0-9._-]{1,18})\s*\|\s*(BUY|SELL)\s*([⬆⬇])️?"
CLOSE = re.compile(HEAD + rf"\s+✅ TP oldu · ({PRICE})\s+" + re.escape(WARNING))
OPEN = re.compile(HEAD + rf"\s+⏳ Vade: ([^\n]{{1,52}})\s+🎯 Giriş: ({PRICE})\s+🟢 TP: ({PRICE})\s+🔴 SL: ({PRICE})\s+🏆 İşlem Kalitesi: (100|[1-9]?[0-9])/100\s*⭐{{0,3}}\s+(?:📊 Teknik Analiz|📰 Haber Özeti[\s\S]+?🔗 Haber Kaynağı: https?://\S+)\s+🔻 Destek: ({PRICE})\s+🔺 Direnç: ({PRICE})\s+" + re.escape(WARNING))


def parse(body):
    body = body.strip()
    delayed = re.match(r"Gecikmeli analiz • Veri (\d\d:\d\d:\d\d) TSİ • (\d+) dk gecikme\s+",body)
    delayed_tp = body.startswith("Gecikmeli BIST analizi • Giriş sonrası teyit\n")
    if delayed:
        body = body[delayed.end():]
        note = "Giriş yayın sonrası teyit edilir. TP/SL takibi gecikmelidir."
        if note not in body:
            return
        body = body.replace(note,"",1)
    if delayed_tp:
        body = body.split("\n",1)[1]
    if (delayed or delayed_tp) and not body.startswith("🇹🇷"):
        return
    if body.startswith("🇹🇷"):
        body = re.sub(r"(?m)^(?:SimpleFX referansı • [\d.,]+ lot × [\d.,]+ pay|Pay bazlı örnek • [\d.,]+ adet) • Brüt ±[\d.,]+ USD[ \t]*$", "", body)
    # V7.1.1 places the delay on the symbol line.
    inline = re.match(r"^(🇹🇷[^\n]+) · ([0-9]{1,4}) dk gecikmeli[ \t]*\n",body)
    if inline:
        if delayed or delayed_tp:
            return
        body = inline[1]+"\n"+body[inline.end():]
        delayed = inline
    match = CLOSE.fullmatch(body) or OPEN.fullmatch(body)
    if not match:
        return
    symbol, side, arrow, *values = match.groups()
    if (side == "BUY") != (arrow == "⬆"):
        return
    if len(values) == 1:
        return dict(symbol=symbol, side=side, tp=values[0], closed=True, delayed=delayed_tp)
    term, entry, tp, sl, score, support, resistance = values
    bist = body.startswith("🇹🇷")
    if not bist and int(score) <= 80:
        return
    if not re.fullmatch(r"[\w\s().,–/+:-]+", term):
        return
    a, b, c = [Decimal(v.replace(".", "").replace(",", ".")) for v in (sl,entry,tp)]
    if min(a,b,c)<=0 or not (a<b<c if side=="BUY" else c<b<a):
        return
    return dict(symbol=symbol, side=side, tp=tp, closed=False, term=term,
                entry=entry, sl=sl, nasdaq=body.startswith("🇺🇸") and symbol!="NASDAQ", delayed=bool(delayed), delay=delayed[2] if delayed else "", bist=bist, score=score, support=support, resistance=resistance)


def read_page(html, source):
    from bs4 import BeautifulSoup
    page = BeautifulSoup(html, "html.parser")
    for node in page.select(".tgme_widget_message[data-post]"):
        ident = node["data-post"]
        if not re.fullmatch(re.escape(source)+r"/[1-9]\d*", ident, re.I):
            continue
        if node.select_one(".tgme_widget_message_forwarded_from"):
            continue
        reply = node.select_one("a.tgme_widget_message_reply")
        if reply:
            reply.extract()
        body = node.select_one(".tgme_widget_message_text")
        date = node.select_one("time[datetime]")
        if not body or not date:
            continue
        for br in body.select("br"):
            br.replace_with("\n")
        for emoji in body.select("img[alt]"):
            emoji.replace_with(emoji["alt"])
        row = parse(body.get_text().replace("\xa0"," "))
        if not row:
            continue
        pic = node.select_one(".tgme_widget_message_photo_wrap")
        if row["closed"]:
            parent = re.fullmatch("https://t[.]me/"+re.escape(source)+r"/(\d+)",reply.get("href","") if reply else "",re.I)
            if not parent:
                continue
            row["parent"] = int(parent[1])
        else:
            image = re.search(r"""url\(['"]?(https://[^'")\s]+)""",pic.get("style","") if pic else "")
            if not image or reply or not re.fullmatch(r"cdn[0-9]*[.]cdn-telegram[.]org|cdn[0-9]*[.]telesco[.]pe",urlsplit(image[1]).netloc):
                continue
            row["image"] = image[1]
        row.update(mid=int(ident.split("/")[-1]), stamp=datetime.fromisoformat(date["datetime"]).timestamp())
        yield row


def choose(rows, events, now, source):
    used = {e["relay_id"]:e for e in events if e.get("relay_source")==source and "relay_id" in e}
    closed = {r["parent"] for r in rows if r["closed"]}
    def priority(row):
        return (row.get("bist",False),row["closed"],int(row.get("score",0)),row["mid"])
    for r in sorted(rows,key=priority,reverse=True):
        if r["mid"] in used or not 0 <= now-r["stamp"] <= (86400 if r["closed"] else 900):
            continue
        if r["closed"]:
            old = used.get(r["parent"])
            if not old or old.get("relay_parent") or not old.get("link") or old["time"]>=r["stamp"]:
                continue
            if any(e.get("relay_parent")==r["parent"] for e in used.values()):
                continue
            if any(old.get(k)!=r[k] for k in ("symbol","side","tp")):
                continue
            image = next((x["image"] for x in rows if not x["closed"] and x["mid"]==r["parent"]),old["relay_image"])
            return dict(r, image=image, original=old["link"])
        if r["mid"] not in closed:
            return r


def caption(r):
    title = f"{r['symbol']} | {r['side']} " + ("⬆️" if r["side"]=="BUY" else "⬇️")
    if r["closed"]:
        prefix = "Gecikmeli BIST • " if r.get("delayed") else ""
        return f"{prefix}{title}\n✅ TP oldu · {r['tp']}\nİlk sinyal {r['original']}\n{WARNING}"
    if r.get("bist"):
        title = "BIST · " + title
    if r.get("delayed"):
        return (f"{title} · {r['delay']} dk gecikmeli\n"
                f"Giriş {r['entry']} · TP {r['tp']} · SL {r['sl']}\n"
                f"Giriş koşullu · Takip gecikmeli · {r['score']}/100\n{WARNING}")
    return (f"{title}\nGiriş {r['entry']} · TP {r['tp']} · SL {r['sl']}\n"
            f"{r['term']} · {r['score']}/100\n{WARNING}")



def message(number):
    import requests
    from bs4 import BeautifulSoup
    url = f"https://t.me/Karincaislem/{number}?embed=1&mode=tme"
    response = requests.get(url, timeout=4, allow_redirects=False)
    if response.status_code != 200:
        raise ValueError("Telegram unavailable")
    html = response.content.decode("utf8")
    page = BeautifulSoup(html,"html.parser")
    node = page.select_one(".tgme_widget_message[data-post]")
    if not node or node["data-post"].lower()!=f"karincaislem/{number}":
        if page.select_one(".tgme_widget_message_error"):
            return False,None
        raise ValueError("Telegram format")
    author = node.select_one("a.tgme_widget_message_author_name[href]")
    if not author or author["href"].casefold() != "https://t.me/islemKarincasi_bot".casefold():
        return True,None
    rows = list(read_page(str(node),"Karincaislem"))
    return True, next((r for r in rows if r["mid"]==number),None)


def note(s,now,reason,mid=None):
    event={"time":int(now),"reason":reason,"message":mid}
    s["karinca_log"]=(s.get("karinca_log",[])+[event])[-30:]
    print("Karınca",mid or "-",reason)


def group_rows(s,now):
    # Only keep parsed signals and replies from the verified bot.
    import time
    start = time.monotonic()
    if 0 <= now-s.get("karinca_checked",-1000)<60:
        return [r for r in s.get("karinca_queue",[]) if now-r["stamp"]<=(86400 if r["closed"] else 900)]
    for prior in s.get("karinca_queue",[]):
        if not prior["closed"] and now-prior["stamp"]>900 and not any(
                e.get("relay_id")==prior["mid"] for e in s.get("events",[])):
            note(s,now,"Süre doldu (%d sn)" % (now-prior["stamp"]),prior["mid"])
    cursor = max(26,int(s.get("karinca_cursor",26)))
    found = {r["mid"]:r for r in s.get("karinca_queue",[])
             if 0<=now-r["stamp"]<=(86400 if r["closed"] else 900)}
    gaps = 0
    verified = []
    for number in range(cursor+1,cursor+13):
        if time.monotonic()-start>10:
            note(s,now,"Telegram taraması zaman aşımı")
            return []
        exists,row = message(number)
        if not exists:
            gaps += 1
            if gaps>=3:
                break
            continue
        gaps = 0
        s["karinca_cursor"] = number
        if row:
            found[number]=row
            verified.append(number)
        s["karinca_queue"]=list(found.values())[-60:]
    if gaps:
        s["karinca_checked"]=now
        s["karinca_verified"]=verified
        s["karinca_queue"]=list(found.values())[-60:]
    print("Karınca son mesaj",s.get("karinca_cursor",26),"aday",len(found))
    if not gaps:
        note(s,now,"Telegram taraması sürüyor, sonraki turda devam")
    return list(found.values()) if gaps else []


def public_rows(source):
    import requests
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{4,31}",source):
        return
    from urllib.parse import urljoin
    from bs4 import BeautifulSoup
    url = "https://t.me/s/"+source
    for attempt in range(3):
        response = requests.get(url, timeout=5, allow_redirects=False)
        if response.status_code not in (301,302,303,307,308):
            break
        target = urljoin(url,response.headers.get("Location",""))
        dest = urlsplit(target)
        if (dest.scheme!="https" or dest.netloc!="t.me" or
            dest.path.rstrip("/").lower() not in ("/"+source.lower(),"/s/"+source.lower()) or target==url):
            print("Karınca yönlendirme doğrulanamadı")
            return
        url = target
    if response.status_code != 200:
        print("Karınca Telegram HTTP",response.status_code)
        return
    html = response.content.decode("utf8")
    rows = list(read_page(html,source))
    if not rows:
        page = BeautifulSoup(html,"html.parser")
        extra = page.select_one(".tgme_page_extra")
        desc = extra.get_text(" ",strip=True).lower() if extra else ""
        kind = "grup" if "member" in desc else "kanal" if "subscriber" in desc else "belirsiz"
        print("Karınca kaynak türü",kind,"mesaj sayısı",len(page.select(".tgme_widget_message[data-post]")))
    return rows


def prepare(s, now, source, bist_only=False):
    rows = group_rows(s,now) if source=="Karincaislem" else public_rows(source)
    if not rows:
        return
    events = s.get("events",[])
    entries = [e for e in events if e.get("relay_source")==source and not e.get("relay_parent") and now-e["time"]<86400]
    closed = {r["parent"] for r in rows if r["closed"]}
    for r in rows:
        if not r["closed"] and r["mid"] in closed:
            note(s,now,"Hedefe zaten ulaşılmış",r["mid"])
    rows = [r for r in rows if r["closed"] or r["mid"] not in closed]
    if bist_only:
        rows = [r for r in rows if r.get("bist") and not r["closed"]]
    # A third non-BIST signal is never allowed.
    non_bist = sum(not e.get("bist") for e in entries)
    rows = [r for r in rows if r["closed"] or
            (len(entries)<3 and (r.get("bist") or non_bist<2))]
    rows = [r for r in rows if f"karinca-{source}-{r['mid']}" not in s.get("seen",{})]
    row = choose(rows,events,now,source)
    if not row:
        return
    if source=="Karincaislem":
        # A fresh verified embed already includes the original CDN URL.
        if not row["closed"] and s.get("karinca_checked")==now and row["mid"] in s.get("karinca_verified",[]):
            original=row
        else:
            _,original=message(row.get("parent",row["mid"]))
        if not original or original["closed"] or any(original[k]!=row[k] for k in ("symbol","side","tp")):
            note(s,now,"İlk ileti doğrulanamadı",row["mid"])
            return
        if not row["closed"] and any(original[k]!=row[k] for k in ("entry","sl","score","term","delayed","bist")):
            note(s,now,"İlk ileti değişti",row["mid"])
            return
        row["image"]=original["image"]
        row["bist"]=original.get("bist",False)
        row["nasdaq"]=original.get("nasdaq",False)
        if row["closed"] and original.get("delayed"):
            row["delayed"]=True
    key = f"karinca-{source}-{row['mid']}"
    if key in s.get("seen",{}):
        return
    url = f"https://t.me/{source}/{row['mid']}"
    body = caption(row)
    title = body.splitlines()[0]
    record = dict(kind="hareket", market=row["symbol"], headline=title, title=title,
                  time=now, source="Karınca İşlem Radarı", url=url, image=True,
                  category="impact", series="İşlem Radarı", cta="yok", products=[],
                  evidence=[url], relay_source=source, relay_id=row["mid"],
                  bist=row.get("bist",False), nasdaq=row.get("nasdaq",False), score=row.get("score"), relay_parent=row.get("parent"), relay_image=row["image"],
                  symbol=row["symbol"], side=row["side"], tp=row["tp"])
    return key,body,record


def first_bist(s,save,now,budget):
    """Use the first eligible scan, before routine news or engagement."""
    if not LIVE or not s.get("sources") or s.get("pending"):
        if s.get("pending"):
            note(s,now,"Bekleyen X gönderisi")
        return False
    from engagement import room
    from macro_feed import holding
    if room(s,now,budget)<1:
        note(s,now,"Yayın bütçesi veya Buffer bekleme süresi")
        return False
    if holding(s,now):
        note(s,now,"Kritik veri bekleniyor")
        return False
    recent = [e for e in s.get("events",[]) if e.get("kind")=="hareket" and now-e["time"]<86400]
    if len(recent)>=5 or sum(e.get("relay_source")==SOURCE and not e.get("relay_parent") for e in recent)>=3:
        note(s,now,"24 saatlik hareket veya işlem limiti")
        return False
    result = replace_move(s,save,now,bist_only=True)
    return bool(result or s.get("pending"))


def reserve_bist(recent):
    return int(not any(e.get("relay_source")==SOURCE and e.get("bist") and not e.get("relay_parent") for e in recent))


def replace_move(s,save,now,bist_only=False):
    if not SOURCE or not LIVE or s.get("pending"):
        return None
    recent = [e for e in s.get("events",[]) if e.get("relay_source")==SOURCE and now-e["time"]<86400]
    if len(recent)>=5:
        return None
    try:
        draft = prepare(s,now,SOURCE,bist_only)
        if not draft:
            return None
        key,body,record = draft
        if not record["relay_parent"] and sum(not e.get("relay_parent") for e in recent)>=3:
            return None
        from trade_tags import format_trade
        from public_copy import clean
        body = format_trade(body,record)
        if not body or not clean(body):
            note(s,now,"Etiket veya metin kontrolü",record["relay_id"])
            return None
        image = record["relay_image"]
        if not re.fullmatch(r"https://cdn[0-9]*[.](?:cdn-telegram[.]org|telesco[.]pe)/[^\s]+",image):
            note(s,now,"Görsel adresi reddedildi",record["relay_id"])
            return None
        assets = ",assets:[{image:{url:"+json.dumps(image)+"}}]"
    except Exception as exc:
        note(s,now,"Telegram okuma hatası "+type(exc).__name__)
        return None
    from publisher import submit,channel
    try:
        counters={k:s.get(k,0) for k in ("image_blocks","copy_blocks","hashtag_blocks")}
        sent=submit(s,save,key,body,assets,channel(s,save),record)
        reason="Buffer kabul etti" if sent else next((k for k,v in counters.items() if s.get(k,0)>v),"Yayın kontrolü durdurdu")
        note(s,now,reason,record["relay_id"])
        return sent
    except Exception as exc:
        note(s,now,"Buffer gönderim hatası "+type(exc).__name__,record["relay_id"])
        return False


if __name__ == "__main__":
    import sys
    import time
    if len(sys.argv)!=2:
        raise SystemExit("python karinca.py <herkese_acik_kanal_adi>")
    draft = prepare({}, time.time(), sys.argv[1])
    if draft:
        from trade_tags import format_trade
        print(format_trade(draft[1],draft[2]), draft[2]["relay_image"], sep="\n")
    else:
        print("Uygun yeni sinyal bulunamadı.")

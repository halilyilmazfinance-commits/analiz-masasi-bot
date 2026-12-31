"""Read-only Karınca relay. Only consume an existing optional movement slot."""
import json
import re
from datetime import datetime
from decimal import Decimal
from urllib.parse import urlsplit

SOURCE = ""
LIVE = False
WARNING = "Yatırım tavsiyesi değildir."
PRICE = r"(?:[0-9]{1,3}(?:\.[0-9]{3})*|[0-9]+)(?:,[0-9]+)?"
HEAD = r"[^\w\s]+\s+([A-Z0-9._-]{1,18})\s*\|\s*(BUY|SELL)\s*([⬆⬇])️?"
CLOSE = re.compile(HEAD + rf"\s+✅ TP oldu · ({PRICE})\s+" + re.escape(WARNING))
OPEN = re.compile(HEAD + rf"\s+⏳ Vade: ([^\n]{{1,52}})\s+🎯 Giriş: ({PRICE})\s+🟢 TP: ({PRICE})\s+🔴 SL: ({PRICE})\s+🏆 İşlem Kalitesi: (100|[789]\d)/100\s+⭐{{1,3}}\s+(?:📊 Teknik Analiz|📰 Haber Özeti[\s\S]+?🔗 Haber Kaynağı: https?://\S+)\s+🔻 Destek: ({PRICE})\s+🔺 Direnç: ({PRICE})\s+" + re.escape(WARNING))


def parse(body):
    body = body.strip()
    match = CLOSE.fullmatch(body) or OPEN.fullmatch(body)
    if not match:
        return
    symbol, side, arrow, *values = match.groups()
    if (side == "BUY") != (arrow == "⬆"):
        return
    if len(values) == 1:
        return dict(symbol=symbol, side=side, tp=values[0], closed=True)
    term, entry, tp, sl, score, support, resistance = values
    if not re.fullmatch(r"[\w\s().,–/+:-]+", term):
        return
    a, b, c = [Decimal(v.replace(".", "").replace(",", ".")) for v in (sl,entry,tp)]
    if min(a,b,c)<=0 or not (a<b<c if side=="BUY" else c<b<a):
        return
    return dict(symbol=symbol, side=side, tp=tp, closed=False, term=term,
                entry=entry, sl=sl, score=score, support=support, resistance=resistance)


def read_page(html, source):
    from bs4 import BeautifulSoup
    page = BeautifulSoup(html, "html.parser")
    for node in page.select(".tgme_widget_message[data-post]"):
        ident = node["data-post"]
        if not re.fullmatch(re.escape(source)+r"/[1-9]\d*", ident, re.I):
            continue
        if node.select_one(".tgme_widget_message_forwarded_from"):
            continue
        body = node.select_one(".tgme_widget_message_text")
        date = node.select_one("time[datetime]")
        if not body or not date:
            continue
        for br in body.select("br"):
            br.replace_with("\n")
        row = parse(body.get_text())
        if not row:
            continue
        reply = node.select_one("a.tgme_widget_message_reply")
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
    for r in sorted(rows,key=lambda r:(r["closed"],r["mid"]),reverse=True):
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
            return dict(r, image=old["relay_image"], original=old["link"])
        if r["mid"] not in closed:
            return r


def caption(r):
    title = f"{r['symbol']} | {r['side']} " + ("⬆️" if r["side"]=="BUY" else "⬇️")
    if r["closed"]:
        return f"{title}\n✅ TP oldu · {r['tp']}\nİlk sinyal {r['original']}\n{WARNING}"
    return (f"{title}\nGiriş {r['entry']} · TP {r['tp']} · SL {r['sl']}\n"
            f"{r['term']} · {r['score']}/100\n{WARNING}")



def prepare(s, now, source):
    import requests
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{4,31}",source):
        return
    response = requests.get("https://t.me/s/"+source, timeout=5, allow_redirects=False)
    if response.status_code != 200:
        return
    rows = list(read_page(response.content.decode("utf8"),source))
    row = choose(rows,s.get("events",[]),now,source)
    if not row:
        return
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
                  relay_parent=row.get("parent"), relay_image=row["image"],
                  symbol=row["symbol"], side=row["side"], tp=row["tp"])
    return key,body,record


def replace_move(s,save,now):
    if not SOURCE or not LIVE or s.get("pending"):
        return None
    recent = [e for e in s.get("events",[]) if e.get("relay_source")==SOURCE and now-e["time"]<86400]
    if len(recent)>=5:
        return None
    try:
        draft = prepare(s,now,SOURCE)
        if not draft:
            return None
        key,body,record = draft
        if not record["relay_parent"] and sum(not e.get("relay_parent") for e in recent)>=3:
            return None
        from topics import tagged
        from public_copy import clean
        if not tagged(body) or not clean(body):
            return None
        image = record["relay_image"]
        if not re.fullmatch(r"https://cdn[0-9]*[.](?:cdn-telegram[.]org|telesco[.]pe)/[^\s]+",image):
            return None
        assets = ",assets:[{image:{url:"+json.dumps(image)+"}}]"
    except Exception as exc:
        print("Karınca kaynağı okunamadı",type(exc).__name__)
        return None
    from publisher import submit,channel
    try:
        return submit(s,save,key,body,assets,channel(s,save),record)
    except Exception as exc:
        print("Karınca yayını durdu",type(exc).__name__)
        return False


if __name__ == "__main__":
    import sys
    import time
    if len(sys.argv)!=2:
        raise SystemExit("python karinca.py <herkese_acik_kanal_adi>")
    draft = prepare({}, time.time(), sys.argv[1])
    if draft:
        from topics import tagged
        print(tagged(draft[1]), draft[2]["relay_image"], sep="\n")
    else:
        print("Uygun yeni sinyal bulunamadı.")

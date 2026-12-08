import calendar
import hashlib
import re
import time
from collections import Counter
from datetime import datetime
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from quality import canonical, words

DAY = 86400
MIX = {"haber": .55, "analiz": .15, "soru": .10, "eğitim": .10, "topluluk": .10}
CAPS = (30, 25, 20, 15, 10)
WIRE = re.compile(r"\b(Reuters|Associated Press|Anadolu Ajansı|AFP|AA|DHA|İHA)\b", re.I)


def fresh(stamp, now):
    return isinstance(stamp, (int, float)) and 0 <= now - stamp <= 21600


def parse_entry(entry, source, now):
    dt = entry.get("published_parsed") or entry.get("updated_parsed")
    if not dt:
        return
    stamp = calendar.timegm(dt)
    url = entry.get("link", "")
    host = (urlsplit(url).hostname or "").lower()
    trusted = host == source["host"] or host.endswith("." + source["host"])
    if not (url.startswith("https://") and trusted and fresh(stamp, now)):
        return
    title = entry.get("title", "").strip()[:400]
    if not title:
        return
    summary = re.sub("<[^>]+>", " ", entry.get("summary", ""))[:1200]
    ident = hashlib.sha256(canonical(url).encode()).hexdigest()
    wire = WIRE.search(title + " " + summary)
    return dict(id=ident, source=source["name"], owner=source["owner"],
                wire=wire[0].casefold() if wire else "", primary=source["primary"],
                title=title, url=url, summary=summary, stamp=stamp)


def evidence_ok(item, items, evidence):
    index = {i["id"]: i for i in items}
    accepted = []
    for ref in evidence if isinstance(evidence, list) else []:
        if not isinstance(ref, dict):
            continue
        row = index.get(ref.get("id"))
        quote = ref.get("quote")
        if row and isinstance(quote, str) and len(quote.split()) >= 3 and quote in (row["title"]+" "+row["summary"]):
            accepted.append((row, quote))
    first = next((quote for row, quote in accepted if row["id"] == item["id"]), None)
    if not first:
        return False
    if item["primary"]:
        return True
    anchors = {w for w in words(first) if len(w) >= 4}
    nums = lambda t: set(re.findall(r"\d+(?:[.,]\d+)?", t))
    for row, quote in accepted:
        if row["owner"] == item["owner"] or canonical(row["url"]) == canonical(item["url"]):
            continue
        if words(row["title"]) == words(item["title"]) or row["wire"] or item["wire"]:
            continue
        if abs(row["stamp"] - item["stamp"]) > 14400 or nums(first) != nums(quote):
            continue
        direction = lambda t: {label for label,pat in (("up",r"art[ııt]|yüksel|increas|rais"),("down",r"düş|azal|indir|decreas|lower|reduc"),("flat",r"sabit|korudu|unchanged|maintain")) if re.search(pat,t,re.I)}
        if direction(first) != direction(quote):
            continue
        if len(anchors & words(quote)) >= 3:
            return True
    return False


def score_of(x):
    parts = x.get("points")
    if not isinstance(parts, list) or len(parts) != len(CAPS):
        return 0
    if any(type(v) is not int or not 0 <= v <= cap for v, cap in zip(parts, CAPS)):
        return 0
    return sum(parts)


def plan(events, now, weights=None):
    history = [e for e in events if now-e["time"] < 30*DAY]
    counts = Counter(e.get("kind") for e in history)
    weights = weights or MIX
    kind = max(weights, key=lambda k: weights[k]*(len(history)+1)-counts[k])
    day = lambda t: datetime.fromtimestamp(t, ZoneInfo("Europe/Istanbul")).date()
    today = [e for e in history if day(now) == day(e["time"])]
    cta = "yok"
    if kind == "topluluk" and sum(e.get("cta")=="dm" for e in today)<2:
        cta = "dm"
    elif kind == "soru" or sum(e.get("cta")=="yorum" for e in history)<len(history)*.25:
        cta = "yorum"
    elif sum(e.get("cta")=="takip" for e in history)<len(history)*.15:
        cta = "takip"
    return kind, cta


def reserve(s, save, key, limits, now=None):
    now = time.time() if now is None else now
    rows = [t for t in s.get(key, []) if now-t < max(w for w,_ in limits)]
    if now < s.get(key+"_after", 0) or any(sum(now-t < w for t in rows) >= cap for w,cap in limits):
        return False
    s[key] = rows+[now]
    save(s)
    return True


def cooldown(response, fallback=3600):
    value = response.headers.get("Retry-After", "")
    try:
        return time.time()+max(60, int(value))
    except ValueError:
        try:
            return max(time.time()+60, parsedate_to_datetime(value).timestamp())
        except (ValueError, TypeError, OverflowError):
            return time.time()+fallback

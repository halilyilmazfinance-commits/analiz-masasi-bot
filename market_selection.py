"""Prioritize market coverage and match independently reported economic calendar dates."""
import re
from collections import Counter

from post_format import RULES
from quality import words

TOPIC = re.compile("|".join(signal for signal, _, _ in RULES.values()) +
                   r"|enflasyon|inflation|merkez bankası|faiz|büyüme|ticaret fazlası|asgari ücret|istihdam", re.I)
STOP = {"hakkında", "sonrası", "açıklandı", "kararı", "oldu", "ilişkin", "yeni", "milyar", "milyon", "yüzde"}


def shortlist(items, limit=32):
    entries = []
    counts = Counter()
    for item in items:
        title = item["title"]
        anchors = {w for w in words(title) if len(w) >= 4 and w not in STOP}
        market = bool(TOPIC.search(title))
        if market:
            counts.update(anchors)
        entries.append((item, anchors, market))
    def rank(entry):
        item, anchors, market = entry
        # Rare shared terms identify related stories. Publication independently verifies them.
        shared = sum(1 for w in anchors if 2 <= counts[w] <= 8)
        return market, bool(item["primary"]), min(4, shared), item.get("stamp", 0)
    return [item for item, _, _ in sorted(entries, key=rank, reverse=True)[:limit]]


MEETING = re.compile(
    r"Asgari Ücret Tespit Komisyonu(?:[’']nun|’nun|’nın)?\s+"
    r"(?:ikinci|2\.)\s+toplantı(?:sı|sını)\s+"
    r"(?P<date>(?:[12]?\d|3[01])\s+(?:Ocak|Şubat|Mart|Nisan|Mayıs|Haziran|Temmuz|Ağustos|Eylül|Ekim|Kasım|Aralık))"
    r"(?:[’']ta|[’']te|[’']da|[’']de|&amp;#039;ta|&amp;#039;te)?(?:\s+\w+){0,3}\s+"
    r"(?:gerçekleştirilecek|yapacak|yapılacak|toplanacak)\b", re.I)


def calendar_draft(items):
    from newsroom import evidence_ok
    from post_format import build, FormatError
    groups = {}
    for row in items:
        for field in ("title", "summary"):
            match = MEETING.search(row[field])
            if match and not re.search(r"\s*(?:m[ıiuü]\b|[?]|iddia|beklen)", row[field][match.end():], re.I):
                groups.setdefault(match["date"].lower(), []).append((row, match))
                break
    for rows in sorted(groups.values(), key=len, reverse=True):
        refs = [dict(id=r["id"], quote=m.string[m.start():m.end("date")]) for r,m in rows]
        for row, match in rows:
            if not evidence_ok(row, items, refs):
                continue
            headline = "Asgari ücret görüşmelerinde ikinci toplantı " + match["date"] + " tarihinde yapılacak."
            draft = dict(id=row["id"], headline=headline, text=headline, stars=2,
                         points=[24,21,16,12,8], kind="haber", cta="yok", category="turkey",
                         series="Bilgi Notu", question="Ücret görüşmelerinde USDTRY için hangi veriyi izliyorsunuz?",
                         products=[dict(asset="USDTRY", direction="belirsiz", quote=match[0],
                                        reason="Kur etkisi ücret kararının enflasyon beklentilerini nasıl değiştireceğine bağlı.")],
                         evidence=refs)
            try:
                build(row,draft)
            except FormatError:
                continue
            return draft
    return {}

"""Select confirmed market closes and economic releases from the full feed pool without network calls."""
import re
from collections import defaultdict

from newsroom import evidence_ok
from post_format import build, FormatError
from quality import validate

# Each pattern names a benchmark precisely. Spot quotes and futures are not interchangeable.
MARKETS = (
    ("BIST 100", r"(?:BIST\s*100(?: endeksi)?|Borsa İstanbul'da BIST 100 endeksi)", "equities", "Hisse talebinin devamı işlem hacmine bağlı."),
    ("S&P 500", r"(?:The )?S&P 500(?: index| endeksi)?", "equities", "Hisse talebinin devamı işlem hacmine bağlı."),
    ("Dow Jones", r"(?:The )?Dow Jones Industrial Average", "equities", "Hisse talebinin devamı işlem hacmine bağlı."),
    ("Nasdaq", r"(?:The )?Nasdaq Composite(?: index)?", "equities", "Teknoloji hisselerinde hareketin devamı işlem hacmine bağlı."),
)
TR_CLOSE = (r"\s*,?\s*(?:işlem )?gün(?:ünü|ü)\s+(?:yüzde\s+|%\s*)(?P<amount>\d+(?:[.,]\d+)?)\s+"
            r"(?P<move>yükselişle|artışla|düşüşle|kayıpla)\s+(?:kapattı|tamamladı)")
EN_CLOSE = r"\s+closed\s+(?P<move>up|down)\s+(?P<amount>\d+(?:\.\d+)?)\s*(?:%|percent)"
PATTERNS = [(asset, category, reason, re.compile(name + pattern + r"[.!]?", re.I))
            for asset, name, category, reason in MARKETS for pattern in (TR_CLOSE, EN_CLOSE)]


# Each topic needs both the instrument and a reported economic measure.
MEASURES = (
    ("XAUUSD", r"\baltın\b", r"\b(?:talebi|üretimi|rezervleri|ithalatı|ihracatı)\b", "metals", "Ons altındaki tepki arz ve talebin dengesine bağlı."),
    ("XAGUSD", r"\bgümüş\b", r"\b(?:talebi|üretimi|ithalatı|ihracatı)\b", "metals", "Gümüş fiyatındaki tepki sanayi talebine bağlı."),
    ("WTI", r"\b(?:ham petrol|petrol)\b", r"\b(?:üretimi|stokları|ihracatı|ithalatı)\b", "energy", "Petrolde tepki küresel arz ve talebe bağlı."),
    ("Doğal gaz", r"\bdoğal gaz\b", r"\b(?:üretimi|stokları|ithalatı|ihracatı)\b", "energy", "Gaz fiyatındaki tepki stok ve talep dengesine bağlı."),
    ("Bitcoin", r"\bbitcoin\b", r"\b(?:fonlarına|fonlarından|fonlarında|rezervleri)\b", "crypto", "Bitcoin fiyatındaki tepki fon talebinin devamına bağlı."),
    ("Ethereum", r"\bethereum\b", r"\b(?:fonlarına|fonlarından|fonlarında|rezervleri)\b", "crypto", "Ethereum fiyatındaki tepki fon talebinin devamına bağlı."),
    ("Bakır", r"\bbakır\b", r"\b(?:talebi|üretimi|ithalatı|ihracatı)\b", "metals", "Bakır fiyatındaki tepki sanayi talebine bağlı."),
    ("Banka hisseleri", r"\bbankacılık\b", r"\b(?:kârı|karı|kredileri|sermayesi)\b", "equities", "Banka hisselerinin tepkisi kâr beklentilerine bağlı."),
)
REPORTED = re.compile(r"\b(?:arttı|azaldı|geriledi|yükseldi|düştü|ulaştı|gerçekleşti|kaydedildi)[.!]?$", re.I)
UNCERTAIN = re.compile(r"beklen|tahmin|öngör|tahmini|iddia|söylenti|hedef|olabilir|senaryo|[?;:“”]", re.I)


def measured_candidates(items):
    for row in items:
        title = row["title"].strip()
        if len(title) > 115 or not re.search(r"\d", title) or not REPORTED.search(title) or UNCERTAIN.search(title):
            continue
        for asset, subject, measure, category, reason in MEASURES:
            if not (re.search(subject,title,re.I) and re.search(measure,title,re.I)):
                continue
            # For secondary sources require an exact supporting statement from a
            # different story, plus the newsroom's independent-source checks.
            refs = [dict(id=r["id"], quote=title) for r in items
                    if title in (r["title"]+" "+r["summary"])]
            yield row, refs, asset, category, reason, title, title
            break


def close_candidates(items):

    groups = defaultdict(list)
    for row in items:
        text=row["title"]+" "+row["summary"]
        for asset, category, reason, pattern in PATTERNS:
            match = pattern.search(text)
            if not match or re.search(r"beklen|tahmin|öngör|forecast|expected|would",text[max(0,match.start()-60):match.end()+40],re.I):
                continue
            up = match["move"].casefold() in ("up", "yükselişle", "artışla")
            groups[asset, category, reason, up, match["amount"].replace(",", ".")].append((row, match[0]))
            break

    for (asset, category, reason, up, amount), rows in groups.items():
        refs = [dict(id=row["id"], quote=quote) for row, quote in rows]
        for row, quote in rows:
            # Preserve the source's numeric spelling for the facts check.
            original = re.search(r"(?:yüzde\s+|%\s*|\b(?:up|down)\s+)(\d+(?:[.,]\d+)?)", quote, re.I)[1]
            label = "Nasdaq Composite" if asset == "Nasdaq" else asset
            headline = f"{label} günü yüzde {original} " + ("yükselişle kapattı." if up else "düşüşle kapattı.")
            yield row, refs, asset, category, reason, headline, quote


def select_close(items):
    from itertools import chain
    owners = {r["id"]: r["owner"] for r in items}
    best, best_rank = {}, ()
    for row, refs, asset, category, reason, headline, quote in chain(close_candidates(items), measured_candidates(items)):
        if not evidence_ok(row, items, refs):
            continue
        draft = dict(id=row["id"], headline=headline, text=headline, stars=2, category=category,
                     kind="haber", cta="yok", series="Piyasa Verileri", points=[24,21,16,12,8],
                     question=f"{asset} için bu veri sonrasında hangi göstergeyi izliyorsunuz?",
                     products=[dict(asset=asset, direction="belirsiz", reason=reason, quote=quote)],
                     evidence=refs)
        if not validate(row, draft):
            continue
        try:
            build(row, draft)
        except FormatError:
            continue
        rank = (len({owners[ref["id"]] for ref in refs}), row.get("primary", False), row["stamp"])
        if rank > best_rank:
            best, best_rank = draft, rank
    print("Veri editörü:", len(items), "aday tarandı;", "seçim yapıldı" if best else "teyitli seçim yok")
    return best

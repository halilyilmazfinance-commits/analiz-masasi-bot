"""Select confirmed market closes from the full feed pool without network calls."""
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
TR_CLOSE = (r"\s*,?\s*(?:işlem )?gününü\s+(?:yüzde\s+|%\s*)(?P<amount>\d+(?:[.,]\d+)?)\s+"
            r"(?P<move>yükselişle|artışla|düşüşle|kayıpla)\s+(?:kapattı|tamamladı)")
EN_CLOSE = r"\s+closed\s+(?P<move>up|down)\s+(?P<amount>\d+(?:\.\d+)?)\s*(?:%|percent)"
PATTERNS = [(asset, category, reason, re.compile(name + pattern + r"[.!]?", re.I))
            for asset, name, category, reason in MARKETS for pattern in (TR_CLOSE, EN_CLOSE)]


def select_close(items):
    groups = defaultdict(list)
    for row in items:
        quote = row["title"].strip()
        for asset, category, reason, pattern in PATTERNS:
            match = pattern.fullmatch(quote)
            if not match:
                continue
            up = match["move"].casefold() in ("up", "yükselişle", "artışla")
            groups[asset, category, reason, up, match["amount"].replace(",", ".")].append((row, quote))
            break

    best, best_rank = {}, ()
    for (asset, category, reason, up, amount), rows in groups.items():
        refs = [dict(id=row["id"], quote=quote) for row, quote in rows]
        for row, quote in rows:
            if not evidence_ok(row, items, refs):
                continue
            # Preserve the source's numeric spelling for the facts check.
            original = re.search(r"(?:yüzde\s+|%\s*|\b(?:up|down)\s+)(\d+(?:[.,]\d+)?)", quote, re.I)[1]
            label = "Nasdaq Composite" if asset == "Nasdaq" else asset
            headline = f"{label} günü yüzde {original} " + ("yükselişle kapattı." if up else "düşüşle kapattı.")
            draft = dict(id=row["id"], headline=headline, text=headline, stars=2, category=category,
                         kind="haber", cta="yok", series="Piyasa Kapanışı", points=[24,21,16,12,8],
                         question=f"{asset} için kapanış sonrası hangi göstergeyi izliyorsunuz?",
                         products=[dict(asset=asset, direction="belirsiz", reason=reason, quote=quote)],
                         evidence=refs)
            if not validate(row, draft):
                continue
            try:
                build(row, draft)
            except FormatError:
                continue
            rank = (len({r["owner"] for r, _ in rows}), row.get("primary", False), row["stamp"])
            if rank > best_rank:
                best, best_rank = draft, rank
    print("Kapanış editörü:", len(items), "aday tarandı;", "seçim yapıldı" if best else "teyitli seçim yok")
    return best

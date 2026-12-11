"""No-billing fallback for a narrow set of identifiable central-bank decisions."""
import re

DECISIONS = (
    (r"(?:decided to |voted to )?(?:maintain|hold|keep)(?:s)? (?:the |its )?(?:target range|bank rate|policy (?:interest )?rate|key ecb interest rates)", "faiz kararında mevcut seviyeyi korudu"),
    (r"(?:decided to |voted to )?(?:raise|increase)(?:s)? (?:the |its )?(?:target range|bank rate|policy (?:interest )?rate|key ecb interest rates)", "politika faizini yükseltti"),
    (r"(?:decided to |voted to )?(?:lower|reduce|cut)(?:s)? (?:the |its )?(?:target range|bank rate|policy (?:interest )?rate|key ecb interest rates)", "politika faizini düşürdü"),
)
BANKS = {"Federal Reserve":"Fed","ECB":"Avrupa Merkez Bankası","BoC":"Kanada Merkez Bankası","Bank of England":"İngiltere Merkez Bankası"}


MONTHS = dict(zip("january february march april may june july august september october november december".split(),
                  "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split()))


def official_draft(items):
    for i in items:
        if i["source"] == "BLS" and i["primary"]:
            match = re.match(
                r"\s*(?:Total )?nonfarm payroll employment (increased|rose|decreased|declined|fell) by ([\d,]+) in ([A-Za-z]+)\b",
                i["summary"], re.I)
            if match and match[3].lower() in MONTHS:
                rising = match[1].lower() in ("increased", "rose")
                headline = f"ABD’de tarım dışı istihdam {MONTHS[match[3].lower()]} ayında " + ("arttı." if rising else "azaldı.")
                return dict(id=i["id"], headline=headline, text=headline,
                            points=[28,22,17,11,8], stars=3, category="macro", kind="haber",
                            cta="yok", series="Veriyi Yorumluyor", question="ABD tahvilleri için hangi vadeyi izliyorsunuz?",
                            products=[dict(asset="ABD tahvilleri", direction="belirsiz",
                                           reason="Tahvil getirilerinin tepkisi beklenti farkına bağlı.", quote=match[0].strip())],
                            evidence=[dict(id=i["id"],quote=match[0].strip())])
        bank=BANKS.get(i["source"])
        if not bank or not i["primary"]:
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", i["title"]+" "+i["summary"]):
            if not re.search(r"(?:Committee decided to|Council decided to|voted to|Bank of Canada (?:maintains|increases|reduces|lowers)|Bank Rate (?:maintained|reduced))",sentence,re.I):
                continue
            if re.search(r"\b(if|may|could|expected|previously|last month|forecast|would|minority)\b",sentence,re.I):
                continue
            for pattern,verb in DECISIONS:
                if re.search(pattern,sentence,re.I):
                    text=bank+" "+verb+"."
                    return dict(id=i["id"],headline=text,text=text,points=[29,24,20,12,8],stars=3,
                                category="centralbank",kind="haber",cta="yok",series="Veriyi Yorumluyor",
                                question={"Federal Reserve":"Fed kararı sonrası ABD tahvillerinde hangi vadeyi izliyorsunuz?",
                                          "ECB":"ECB kararı sonrası EURUSD için hangi göstergeyi izliyorsunuz?",
                                          "Bank of England":"Faiz kararı sonrası GBPUSD için hangi göstergeyi izliyorsunuz?"}.get(i["source"],bank+" kararından sonra hangi faiz göstergesini izlersiniz?"),
                                products=[dict(asset={"Federal Reserve":"ABD tahvilleri","ECB":"EURUSD","Bank of England":"GBPUSD"}.get(i["source"],""),
                                    direction="belirsiz",reason="Faiz etkisi, kararın önceden ne ölçüde fiyatlandığına bağlı.",quote=sentence.strip())],
                                evidence=[{"id":i["id"],"quote":sentence}])
    return {}

# Complete statements only. Matching groups describe the same reported decision
# across outlets without treating previews or conditional headlines as releases.
RATE = re.compile(
    r"^(TCMB|Fed|ECB|Avrupa Merkez Bankası|İngiltere Merkez Bankası)[,:]?\s+"
    r"(?:politika faizini|faiz oranını|faizi)\s+"
    r"(?:(\d+(?:[.,]\d+)?)\s+baz puan\s+)?"
    r"(sabit tuttu|indirdi|artırdı|yükseltti|düşürdü)[.!]?$", re.I)
MARKETS = {
    "tcmb": ("USDTRY", "Kur tepkisi önceki faiz beklentisine bağlı.", "USDTRY için hangi vadeyi izliyorsunuz?"),
    "fed": ("ABD tahvilleri", "Tahvil getirileri beklenti farkına bağlı.", "ABD tahvilleri için hangi vadeyi izliyorsunuz?"),
    "ecb": ("EURUSD", "Euro tepkisi önceki faiz beklentisine bağlı.", "EURUSD için hangi göstergeyi izliyorsunuz?"),
    "i̇ngiltere merkez bankası": ("GBPUSD", "Sterlin tepkisi önceki faiz beklentisine bağlı.", "GBPUSD için hangi göstergeyi izliyorsunuz?"),
}


STOCKS = re.compile(
    r"^ABD(?:'de|’de| ham)?\s*(?:ticari )?(ham petrol|doğal gaz) stokları\s+"
    r"(\d+(?:[.,]\d+)?)\s+(?:(milyon|milyar|bin)\s+)?(varil|fit küp|metreküp)\s+"
    r"(arttı|azaldı|düştü|yükseldi)[.!]?$", re.I)


def local_drafts(items):
    from newsroom import evidence_ok, score_of
    from post_format import build, FormatError
    from quality import validate
    groups = {}
    candidates = []
    for item in items:
        draft = official_draft([item])
        if draft:
            candidates.append((item, draft))
        title = item["title"].strip()
        stock = STOCKS.fullmatch(title)
        if stock:
            resource, value, scale, unit, movement = stock.groups()
            oil = resource.casefold() == "ham petrol"
            if oil == (unit.casefold() == "varil"):
                asset = "WTI" if oil else "Doğal gaz"
                movement = "arttı" if movement.casefold() in ("arttı","yükseldi") else "azaldı"
                key = ("stocks",asset,value,scale,unit,movement)
                groups.setdefault(key, []).append(dict(id=item["id"],quote=title))
                candidates.append((item, dict(id=item["id"], headline=title, text=title,
                    points=[25,21,16,11,8], stars=2, category="energy", kind="haber",
                    cta="yok", series="Veriyi Yorumluyor",
                    question=f"{asset} için hangi stok göstergesini izliyorsunuz?",
                    products=[dict(asset=asset,direction="belirsiz",
                        reason="Stok etkisi beklenti farkına bağlı.",quote=title)],evidence=groups[key])))
        match = RATE.fullmatch(title)
        if not match:
            continue
        bank, size, action = match.groups()
        bank = bank.casefold()
        bank = "ecb" if bank == "avrupa merkez bankası" else bank
        asset, reason, question = MARKETS.get(bank, (None, None, None))
        if not asset:
            continue
        action = {"yükseltti":"artırdı","düşürdü":"indirdi"}.get(action.casefold(),action.casefold())
        key = (bank, size, action)
        groups.setdefault(key, []).append(dict(id=item["id"],quote=title))
        candidates.append((item, dict(id=item["id"], headline=title, text=title,
            points=[28,23,17,12,8], stars=3, category="centralbank", kind="haber",
            cta="yok", series="Veriyi Yorumluyor", question=question,
            products=[dict(asset=asset,direction="belirsiz",reason=reason,quote=title)],
            evidence=groups[key])))
    print("Yerel editör:",len(items),"güncel aday,",len({i["source"] for i in items}),"aday sağlayan kaynak")
    for item, draft in sorted(candidates, key=lambda pair:(score_of(pair[1]),pair[0].get("stamp",0)), reverse=True):
        if not validate(item,draft) or not evidence_ok(item,items,draft["evidence"]):
            continue
        try:
            build(item,draft)
        except FormatError:
            continue
        yield draft


def local_item(items):
    return next(local_drafts(items), {})


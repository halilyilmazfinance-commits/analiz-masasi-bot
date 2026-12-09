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


def local_item(items):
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
                                question=bank+" kararından sonra hangi faiz göstergesini izlersiniz?",
                                products=[dict(asset={"Federal Reserve":"ABD tahvilleri","ECB":"EURUSD","Bank of England":"GBPUSD"}.get(i["source"],""),
                                    direction="belirsiz",reason="Faiz etkisi, kararın önceden ne ölçüde fiyatlandığına bağlı.",quote=sentence.strip())],
                                evidence=[{"id":i["id"],"quote":sentence}])
    return {}

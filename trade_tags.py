"""Local X tags for Karınca signals and their verified TP announcements."""
import re
from equities import NAMES
from quality import x_weight
from topics import TAG

TR = dict(THYAO="TürkHavaYolları", BIMAS="BİMMarket", ASELS="Aselsan",
          EREGL="Erdemir", KRDMD="Kardemir", TCELL="Turkcell", TTKOM="TürkTelekom",
          EKGYO="EmlakKonut", HEKTS="Hektaş", KONTR="Kontrolmatik", TTRAK="TürkTraktör",
          TSKB="TürkiyeSınaiKalkınmaBankası", TKFEN="Tekfen", AEFES="AnadoluEfes",
          ULKER="ÜlkerBisküvi", MAVI="MaviGiyim", MPARK="MLPSağlık", TAVHL="TAVHavalimanları",
          ANSGR="AnadoluSigorta", ANHYT="AnadoluHayat", TURSG="TürkiyeSigorta",
          AGHOL="AnadoluGrubu", AGESA="AgeSAHayat", BIZIM="BizimToptan", BRYAT="BorusanYatırım",
          CIMSA="Çimsa", CANTE="ÇanTermik", CWENE="CWEnerji", DOHOL="DoğanHolding",
          ENERY="Enerya", ENKAI="Enkaİnşaat", EFOR="EforYatırım", GUBRF="GübreFabrikaları",
          GSRAY="Galatasaray", FENER="Fenerbahçe", BJKAS="Beşiktaş", KCAER="KocaerÇelik",
          KARSN="Karsan", KORDS="Kordsa", KLRHO="KilerHolding", KONYA="KonyaÇimento",
          KTLEV="Katılımevim", LMKDC="LimakÇimento", LOGO="LogoYazılım", OTKAR="Otokar",
          OYAKC="OyakÇimento", PASEU="PasifikEurasia", PENTA="PentaTeknoloji",
          REEDR="Reeder", SMRTG="SmartGüneş", TABGD="TABGıda", TMSN="Tümosan",
          TRGYO="TorunlarGYO", TUKAS="Tukaş", VESTL="Vestel", VESBE="VestelBeyazEşya",
          ZOREN="ZorluEnerji", ISGYO="İşGYO")
US = dict(AAPL="Apple", MSFT="Microsoft", NVDA="Nvidia", AMZN="Amazon", TSLA="Tesla",
          AMD="AdvancedMicroDevices", META="MetaPlatforms", GOOGL="Alphabet Google",
          GOOG="Alphabet Google", NFLX="Netflix", AVGO="Broadcom", COST="Costco",
          QCOM="Qualcomm", PLTR="Palantir", INTC="Intel", MU="Micron", SBUX="Starbucks",
          CSCO="Cisco", ADBE="Adobe", AMAT="AppliedMaterials", PEP="PepsiCo", TMUS="TMobile",
          AMGN="Amgen", TXN="TexasInstruments", GILD="Gilead", BKNG="BookingHoldings",
          INTU="Intuit", ASML="ASMLHolding", ISRG="IntuitiveSurgical", ARM="ArmHoldings",
          LRCX="LamResearch", PANW="PaloAltoNetworks", CRWD="CrowdStrike", ADI="AnalogDevices",
          KLAC="KLA", APP="AppLovin", SHOP="Shopify", COIN="Coinbase", MSTR="Strategy",
          VRTX="Vertex", WMT="Walmart", CMCSA="Comcast", MRVL="Marvell")
COINS = dict(BTC="Bitcoin", ETH="Ethereum", SOL="Solana", BNB="BNBCoin", DOGE="Dogecoin",
             ADA="Cardano", TRX="Tron", AVAX="Avalanche", LINK="Chainlink", XLM="Stellar",
             BCH="BitcoinCash", LTC="Litecoin", DOT="Polkadot", TON="Toncoin", HBAR="Hedera",
             XMR="Monero", SHIB="ShibaInu", ZEC="Zcash", UNI="Uniswap", XRP="XRPLedger",
             SUI="SuiNetwork", NEAR="NearProtocol", BGB="BitgetToken", ETC="EthereumClassic")
PRODUCTS = dict(XAUUSD="OnsAltın Altın Foreks Emtia Gold Forex DeğerliMetaller",
                XAGUSD="OnsGümüş Gümüş Foreks Emtia Silver Forex DeğerliMetaller",
                XPDUSD="Paladyum Foreks Emtia Palladium", XPTUSD="Platin Foreks Emtia Platinum",
                WTI="HamPetrol Petrol Foreks Emtia Enerji WTIPetrol",
                BRENT="BrentPetrol Petrol Foreks Emtia Enerji",
                NATGAS="DoğalGaz Foreks Emtia Enerji NaturalGas",
                COCOA="Kakao Foreks Emtia Tarım", COFFEE="Kahve Foreks Emtia Tarım",
                COPPER="Bakır Foreks Emtia Metal", NASDAQ="Nasdaq100 Endeks ABD ABDBorsası",
                DAX="DAX40 Almanya Endeks AvrupaBorsaları", SP500="SPX Endeks ABD ABDBorsası")
FX = dict(EUR="Euro", USD="Dolar", GBP="Sterlin", JPY="Yen", CHF="İsviçreFrangı",
          AUD="AvustralyaDoları", NZD="YeniZelandaDoları", CAD="KanadaDoları",
          TRY="TürkLirası", ZAR="GüneyAfrikaRandı")


def product_tags(record):
    symbol = record["symbol"].upper()
    code = re.sub("[^A-Z0-9]", "", symbol)
    if record.get("bist"):
        name = TR.get(code, NAMES.get(code,"").split("|")[0].replace(" ",""))
        return [code] + name.split() + "BIST BIST100 Hisse Borsaİstanbul HisseSenedi XU100 Borsa".split()
    if symbol.endswith("-USD") or code in ("BTCUSD","ETHUSD"):
        coin = code[:-3]
        return [coin, COINS.get(coin,coin), code, "Kripto","KriptoPara","Crypto","Dolar"]
    if code in PRODUCTS:
        return [code] + PRODUCTS[code].split()
    if record.get("nasdaq") or code in US:
        return [code] + US.get(code,"").split() + "Nasdaq ABDHisseleri Hisse ABD HisseSenedi ABDBorsası".split()
    if len(code)==6 and code[:3] in FX and code[3:] in FX:
        left,right = FX[code[:3]], FX[code[3:]]
        return [code,left+right,"Foreks","Forex","Parite",left,right,"Döviz"]
    return [code]


TRADE_NOTICE = "İşlem robotu önerisidir. Yatırım tavsiyesi değildir."


def format_trade(body,record):
    core = TAG.sub("",body).strip()
    core = core.removesuffix(TRADE_NOTICE).rstrip().removesuffix("Yatırım tavsiyesi değildir.").rstrip()
    if not core or record.get("side") not in ("BUY","SELL"):
        return ""
    products = product_tags(record)
    labels = products[:4] + [record["side"],"Alış" if record["side"]=="BUY" else "Satış"]
    if record.get("relay_parent"):
        labels += ["TP","HedefeUlaştı"]
    else:
        labels += ["İşlemRadarı","İşlemSinyali"]
    labels += products[4:]
    labels += "TeknikAnaliz PiyasaAnalizi Piyasalar Finans Analiz Piyasa Ekonomi RiskYönetimi".split()
    labels += "Grafik Trend Veri Fiyat Takip".split()
    suffix = "\n\n"+TRADE_NOTICE
    available = 280-x_weight(core+suffix)
    options = []
    seen = set()
    for word in labels:
        if word.casefold() not in seen and re.fullmatch(r"\w+",word):
            seen.add(word.casefold())
            options.append("#"+word)
    tags = []
    for i,tag in enumerate(options):
        cost = x_weight(tag)+1
        need = max(0,9-len(tags))
        rest = sorted(x_weight(t)+1 for t in options[i+1:])
        if len(rest)>=need and cost+sum(rest[:need])<=available:
            tags.append(tag)
            available -= cost
        if len(tags)==15:
            break
    return core+"\n"+" ".join(tags)+suffix if len(tags)>=10 else ""

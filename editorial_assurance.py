"""Cross-check publication fields and track scheduled coverage without API calls."""
import re
from decimal import Decimal
from datetime import datetime
from zoneinfo import ZoneInfo
from html import escape
from pathlib import Path

def comparison(item):
    data=item["title"]+" "+item["summary"]
    # Match a single labelled series so annual/core values cannot leak into monthly data.
    pattern=r"(?P<series>(?:çekirdek\s+)?(?:TÜFE|tüketici fiyat endeksi)\s+(?:aylık|yıllık))\s*[:\-]\s*(?:açıklanan|gerçekleşen)\s*%?\s*(?P<actual>-?\d+(?:[.,]\d+)?)\s*%?\s*[–—\-]\s*beklenti\s*%?\s*(?P<forecast>-?\d+(?:[.,]\d+)?)\s*%?\s*[–—\-]\s*önceki\s*%?\s*(?P<previous>-?\d+(?:[.,]\d+)?)"
    matches=list(re.finditer(pattern,data,re.I))
    rows=[dict(m.groupdict(),quote=m[0]) for m in matches]
    english=r"\b(?P<core>core )?CPI\s*\(?(?P<period>m/m|y/y|mom|yoy)\)?\s*:\s*actual\s*:?\s*(?P<actual>[+-]?\d+(?:\.\d+)?)%\s*[,|;–-]\s*(?:forecast|consensus)\s*:?\s*(?P<forecast>[+-]?\d+(?:\.\d+)?)%\s*[,|;–-]\s*previous\s*:?\s*(?P<previous>[+-]?\d+(?:\.\d+)?)%"
    for m in re.finditer(english,data,re.I):
        series=("çekirdek " if m["core"] else "")+"TÜFE "+("aylık" if m["period"].lower().startswith("m") else "yıllık")
        rows.append(dict(series=series,actual=m["actual"],previous=m["previous"],forecast=m["forecast"],quote=m[0]))
    # Keep other series separate from CPI. Only attach numbers labelled in a single quote.
    other=r"\b(?P<series>işsizlik oranı|politika faizi|GSYH yıllık|GSYH çeyreklik|ÜFE aylık|ÜFE yıllık)\s*:\s*(?:gerçekleşen|açıklanan)\s*%(?P<actual>-?\d+(?:[.,]\d+)?)\s*[–—-]\s*beklenti\s*%(?P<forecast>-?\d+(?:[.,]\d+)?)\s*[–—-]\s*önceki\s*%(?P<previous>-?\d+(?:[.,]\d+)?)"
    rows.extend(dict(m.groupdict(),quote=m[0]) for m in re.finditer(other,data,re.I))
    return rows

def audit(item,draft):
    from post_format import FormatError, build
    from quality import validate
    if not validate(item,draft):
        raise FormatError("İkinci denetim: kaynak rakamları veya metin geçersiz")
    data=item["title"]+" "+item["summary"]
    numbers=lambda t:{n.replace(",",".") for n in re.findall(r"-?\d+(?:[.,]\d+)?",t)}
    for label,value in draft.get("facts",[]):
        if not numbers(str(value).replace("−","-")).issubset(numbers(data)):
            raise FormatError("İkinci denetim: görselde kaynaksız rakam")
    build(item,draft)
    from finance_review import review
    review(item,draft)
    return draft

def enrich(item,draft):
    data=item["title"]+" "+item["summary"]
    x=dict(draft)
    rows=comparison(item)
    if not rows:
        return x
    x["comparisons"]=rows
    # Headline CPI monthly surprise, with a conservative result if core contradicts it.
    if len(rows)==1 and not re.search(r"TÜFE|tüketici fiyat endeksi",rows[0]["series"],re.I) and rows[0]["series"].lower() in data.lower() and rows[0]["series"].lower() in x.get("headline","").lower():
        r=rows[0]
        x["facts"]=[("Gerçekleşen","%"+r["actual"]),("Beklenti","%"+r["forecast"]),("Önceki","%"+r["previous"])]
    main=next((r for r in rows if re.search(r"TÜFE|tüketici fiyat endeksi",r["series"],re.I) and "aylık" in r["series"].lower() and "çekirdek" not in r["series"].lower()),None)
    if not main or not str(x.get("story_key","")).startswith("cpi"):
        return x
    delta=lambda r:Decimal(r["actual"].replace(",","."))-Decimal(r["forecast"].replace(",","."))
    if any(r["series"].lower()==main["series"].lower() and delta(r)!=delta(main) for r in rows):
        from post_format import FormatError
        raise FormatError("Aynı dönem için çelişkili veri")
    difference=delta(main)
    conflict=any(delta(r)*difference<0 for r in rows if "çekirdek" in r["series"].lower())
    direction="belirsiz" if not difference or conflict else ("yükseliş" if difference>0 else "düşüş")
    reason=("Manşet ve çekirdek veriler çelişiyor. Faiz beklentisinin yönü belirsiz." if conflict else
            "Veri beklentiyle uyumlu. Getirilerin yönü Fed’in faiz politikasına bağlı." if not difference else
            "Beklentiyi aşan enflasyon faiz indirimi beklentisini azaltıp getirileri yükseltebilir." if difference>0 else
            "Beklentinin altında enflasyon faiz indirimi beklentisini artırıp getirileri düşürebilir.")
    quote=next((p["quote"] for p in x["products"] if p.get("quote") in data),item["title"])
    x["products"]=[dict(asset="ABD tahvil getirisi",direction=direction,reason=reason,quote=quote)]
    if direction!="belirsiz" and re.search(r"ABD.{0,35}(TÜFE|enflasyon|tüketici fiyatları)|consumer price index|U\.S\. inflation",quote,re.I):
        x["products"].extend([
            dict(asset="DXY",direction=direction,quote=quote,reason="ABD faiz farkı açılırsa dolar güçlenebilir." if difference>0 else "ABD faiz farkı daralırsa dolar zayıflayabilir."),
            dict(asset="XAUUSD",direction="düşüş" if difference>0 else "yükseliş",quote=quote,reason="Reel getiri artışı altını baskılayabilir." if difference>0 else "Reel getiri düşüşü altını destekleyebilir.")])
    x["facts"]=[("Gerçekleşen","%"+main["actual"]),("Beklenti","%"+main["forecast"]),("Önceki","%"+main["previous"])]
    return x

def update(state,now):
    from critical_watch import update as track
    track(state,now)


def write_reports(state,now):
    update(state,now)
    from story_trace import write_report
    write_report(state)
    tz=ZoneInfo("Europe/Istanbul")
    recent=[v for v in state.get("release_ledger",{}).values() if now-7*86400<=v["stamp"]<=now]
    published=[v for v in recent if v["status"]=="yayımlandı"]
    missed=[v for v in recent if now-v["stamp"]>21600 and v["status"]!="yayımlandı"]
    delays=[v["delay"] for v in published if v["delay"] is not None]
    posts=[e for e in state.get("events",[]) if now-7*86400<=e["time"]<=now]
    replies=[(e,(e.get("metrics") or {}).get("comments",(e.get("metrics") or {}).get("replies"))) for e in posts]
    measured=[(e,v) for e,v in replies if isinstance(v,(int,float))]
    lines=["# Haftalık yayın performansı","",f"Takip edilen kritik olay: {len(recent)}",
           f"Yayımlanan kritik olay: {len(published)}",f"Altı saat içinde yayımlanmayan: {len(missed)}",
           "Ortalama gecikme: "+(str(round(sum(delays)/len(delays)))+" saniye" if delays else "henüz ölçülmedi"),
           f"Toplam gönderi: {len(posts)}","",
           "## Yanıt ölçümleri",""]
    lines += [f"- {e.get('headline',e['title'])}: {v} yanıt" for e,v in sorted(measured,key=lambda p:p[1],reverse=True)[:5]] or ["Yanıt ölçümü henüz mevcut değil."]
    lines+=["","## Kaynaklar",""]+[f"- {name}: {s['status']}, güncel aday {s.get('eligible',0)}" for name,s in state.get("sources",{}).items()]
    Path("weekly-report.md").write_text("\n".join(lines),encoding="utf8")
    rows=[]
    for v in sorted(state.get("release_ledger",{}).values(),key=lambda x:x["stamp"],reverse=True):
        cells=[datetime.fromtimestamp(v["stamp"],tz).strftime("%d.%m %H:%M"),v["name"],v["status"],v.get("reason",""),str(v["delay"])+" sn" if v.get("delay") is not None else ""]
        rows.append("<tr>"+"".join("<td>"+escape(c)+"</td>" for c in cells)+"</tr>")
    html='<html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Kritik veri takibi</title><style>body{font:16px system-ui;background:#101c2b;color:#eee;padding:24px}table{border-collapse:collapse;width:100%}td,th{padding:14px;text-align:left;border-bottom:1px solid #435365}main{overflow:auto}h1{color:#e7c47c}</style><h1>Kritik veri takibi</h1><p>Güncelleme '+datetime.fromtimestamp(now,tz).strftime("%d.%m.%Y %H:%M TSİ")+'</p><main><table><tr><th>Saat</th><th>Açıklama</th><th>Durum</th><th>Bekleme nedeni</th><th>Gecikme</th></tr>'+''.join(rows)+'</table></main></html>'
    from desk import dashboard
    html=html.replace("<h1>",dashboard(state,now)+"<h1>",1)
    Path("coverage.html").write_text(html,encoding="utf8")

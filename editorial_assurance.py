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
    return [dict(m.groupdict(),quote=m[0]) for m in matches]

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
    return draft

def enrich(item,draft):
    data=item["title"]+" "+item["summary"]
    x=dict(draft)
    rows=comparison(item)
    if not rows:
        return x
    x["comparisons"]=rows
    # Headline CPI monthly surprise, with a conservative result if core contradicts it.
    main=next((r for r in rows if "aylık" in r["series"].lower() and "çekirdek" not in r["series"].lower()),None)
    if not main or not str(x.get("story_key","")).startswith("cpi"):
        return x
    delta=lambda r:Decimal(r["actual"].replace(",","."))-Decimal(r["forecast"].replace(",","."))
    difference=delta(main)
    conflict=any(delta(r)*difference<0 for r in rows if "çekirdek" in r["series"].lower())
    direction="belirsiz" if not difference or conflict else ("yükseliş" if difference>0 else "düşüş")
    reason=("Manşet ve çekirdek veriler çelişiyor. Faiz beklentisinin yönü belirsiz." if conflict else
            "Veri beklentiyle uyumlu. Getirilerin yönü Fed’in faiz politikasına bağlı." if not difference else
            "Beklentiyi aşan enflasyon faiz indirimi beklentisini azaltıp getirileri yükseltebilir." if difference>0 else
            "Beklentinin altında enflasyon faiz indirimi beklentisini artırıp getirileri düşürebilir.")
    quote=next((p["quote"] for p in x["products"] if p.get("quote") in data),item["title"])
    x["products"]=[dict(asset="ABD tahvil getirisi",direction=direction,reason=reason,quote=quote)]
    x["facts"]=[("Gerçekleşen","%"+main["actual"]),("Beklenti","%"+main["forecast"]),("Önceki","%"+main["previous"])]
    return x

def update(state,now):
    from event_desk import topic,release_id
    ledger=state.setdefault("release_ledger",{})
    pending=state.get("pending") or {}
    for entry in state.get("calendar",[]):
        family=topic({"title":entry["name"]})
        if not family: continue
        key=release_id(family,entry["stamp"])
        event=next((e for e in state.get("events",[]) if e.get("story_key")==key and e.get("link")),None)
        candidates=[i for i in state.get("queue",[]) if topic(i)==family and entry["stamp"]<=i["stamp"]<=entry["stamp"]+21600]
        waiting=(pending.get("record") or {}).get("story_key")==key
        previous=ledger.get(key,{})
        status=("yayımlandı" if event else "doğrulandı, teslimat bekleniyor" if waiting else
                "veri adayı geldi" if candidates else "bekleniyor" if now<entry["stamp"]+1800 else "gecikti")
        ledger[key]=dict(previous,name=entry["name"],stamp=entry["stamp"],status=status,
                         reason="" if event else ", ".join(state.get("last_news_scan",{}).get("reasons",[])),
                         link=event.get("link","") if event else "",
                         delay=round(event["time"]-entry["stamp"]) if event else None)
    state["release_ledger"]={k:v for k,v in ledger.items() if now-v["stamp"]<90*86400}

def write_reports(state,now):
    update(state,now)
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
    Path("coverage.html").write_text(html,encoding="utf8")

import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from newsroom import DAY, MIX


def collect_metrics(s,save,now):
    from publisher import gql
    c=s.get("channel")
    if not c or not s.get("events") or now<s.get("metrics_after",0):
        return
    s["metrics_after"]=now+DAY
    save(s)
    if sum(now-t<30*DAY for t in s.get("calls",[]))>=700:
        return
    query="{posts(first:50,input:{organizationId:"+json.dumps(c["org"])+",filter:{status:[sent],channelIds:["+json.dumps(c["id"])+"]}}){edges{node{id text assets{__typename} metrics{type value unit} metricsUpdatedAt}}}}"
    try:
        rows=gql(s,save,query)["posts"]["edges"]
        indexed={e.get("post_id"):e for e in s["events"] if e.get("post_id")}
        for row in rows:
            node=row["node"]
            event=indexed.get(node["id"])
            if event is not None:
                from verification import verify
                verify(event,node)
            if event is None or not node.get("metricsUpdatedAt"):
                continue
            values={m["type"].lower():m["value"] for m in node.get("metrics") or [] if type(m.get("value")) in (float,int) and m["value"]>=0}
            if values:
                if event.get("tag_arm") and DAY<=now-event["time"]<3*DAY and values.get("impressions"):
                    event.setdefault("trial_metrics",values)
                event.update(metrics=values,metrics_at=node["metricsUpdatedAt"])
        s["metric_status"]="ok"
    except Exception:
        s["metric_status"]="erişilemedi"
    save(s)


def optimize(events,now):
    totals=defaultdict(list)
    for e in events:
        if not DAY<=now-e["time"]<=30*DAY or e.get("kind") not in MIX:
            continue
        m=e.get("metrics",{})
        views=m.get("impressions")
        replies=m.get("comments",m.get("replies"))
        if views and replies is not None:
            totals[e["kind"]].append((replies,views))
    eligible={k:sum(a for a,b in vs)/sum(b for a,b in vs) for k,vs in totals.items() if len(vs)>=5 and sum(b for a,b in vs)>=1000}
    weights=dict(MIX)
    if len(eligible)>=2:
        best=max(eligible,key=eligible.get)
        worst=min(eligible,key=eligible.get)
        if best!=worst and eligible[best]>eligible[worst]*1.1:
            weights[best]+=.02
            weights[worst]-=.02
    return weights


def report(s,save,notify,now):
    tz=ZoneInfo("Europe/Istanbul")
    dt=datetime.fromtimestamp(now,tz)
    target=dt.date() if (dt.hour,dt.minute)>=(23,55) else dt.date()-timedelta(days=1)
    if s.get("last_report")==str(target):
        return
    end=datetime.combine(target+timedelta(days=1),datetime.min.time(),tz).timestamp()
    rows=s.get("events",[])
    period=lambda days,offset=0:[e for e in rows if end-(days+offset)*DAY<=e["time"]<end-offset*DAY and e.get("link")]
    daily=period(1)
    calls=sum(now-t<30*DAY for t in s.get("calls",[]))
    lines=[f"Analiz Masası • {target} TSİ",f"X bağlantısı doğrulanan yayın: {len(daily)}",
           f"Türler: {dict(Counter(e.get('kind') for e in daily))}",f"Bekleyen Buffer gönderisi: {int(bool(s.get('pending')))}",
           f"Buffer: {calls}/850 + 150 yedek • Cloudinary: {sum(now-t<30*DAY for t in s.get('uploads',[]))}/40",
           f"Gemini: {sum(now-t<DAY for t in s.get('gemini',[]))} istek denemesi (son 24 saat) • Sağlayıcı kalan kotası bilinmiyor • Son durum: {s.get('editor_status','kayıt yok')}",
           f"Kaynak hataları: {', '.join(k for k,v in s.get('sources',{}).items() if v['status']!='ok') or 'kayıt yok'}",
           f"Gerçek metrikli yayın: {sum(bool(e.get('metrics')) for e in daily)}/{len(daily)}"]
    from growth import report as audience_report
    lines.extend(audience_report(s,now))
    news=[e for e in daily if e.get("kind") in ("haber","analiz","update")]
    delays=[max(0,e["time"]-e["confirmed_at"])/60 for e in news if e.get("confirmed_at")]
    lines.append(f"Haber / diğer yayınlar: {len(news)} / {len(daily)-len(news)}")
    if delays: lines.append(f"Teyit kaynaklarının görülmesinden X yayınına: ortalama {sum(delays)/len(delays):.1f} dk ({len(delays)} haber)")
    week_rows=period(7)
    lines.append(f"7 günlük ortalama: {len(week_rows)/7:.1f} yayın/gün (bugünkü plan: 3 haber, 2 özet, 2 analiz, 2 soru).")
    lines.append(f"Bağımsız soru: {sum(e.get('series')=='Piyasa sohbeti' for e in daily)}/2")
    stats=s.get("daily_counts",{}).get(str(target))
    if stats:
        lines.append("Tarama gözlemleri • "+", ".join(f"{k}: {v}" for k,v in stats.items()))
    day_calls=sum(end-DAY<=t<end for t in s.get("calls",[]))
    times=sorted(e["time"] for e in daily)
    gap=(times[-1]-times[0])/(60*(len(times)-1)) if len(times)>1 else None
    lines.extend([f"Yıldızlar: {dict(Counter(e.get('stars','eski kayıt') for e in daily))} • Görselli: {sum(bool(e.get('image')) for e in daily)}",
                  f"Ortalama yayın aralığı: {round(gap,1) if gap is not None else 'yetersiz veri'} dk",
                  f"Bugünkü Buffer çağrısı: {day_calls} • Normal kalan: {max(0,850-calls)} • Yedek kalan: {min(150,max(0,1000-calls))}",
                  f"Günlük çağrı/yayın: {round(day_calls/len(daily),2) if daily else 'veri yok'} • Kota yenilenme tarihi: servisçe bildirilmedi",
                  "Standart GitHub çalıştırıcısı • Servis planları ücretsiz"])
    measured=[e for e in daily if e.get("metrics",{}).get("impressions",0)>0]
    if measured:
        top=max(measured,key=lambda e:e["metrics"]["impressions"])
        lines.append("En yüksek ölçülen gösterim: "+top["link"])
    if target.weekday()==6:
        week=period(7)
        lines.extend([f"Haftalık • Yayın: {len(week)} | önceki hafta: {len(period(7,7))} | 30 gün: {len(period(30))}",
                      "Yorum/gösterim verisine göre içerik hedefleri: "+str(optimize(rows,now))])
        for field in ("category","series","interval","image","tags","cta"):
            groups=defaultdict(list)
            for event in week:
                for key in (event.get(field,[]) if field=="tags" else [event.get(field)]):
                    if key is not None:
                        groups[str(key)].append(event)
            for key,group in sorted(groups.items(),key=lambda pair:-len(pair[1]))[:4]:
                metrics=[e["metrics"] for e in group if e.get("metrics")]
                impressions=[m["impressions"] for m in metrics if "impressions" in m]
                lines.append(f"{field} {key}: {len(group)} yayın, gösterim {sum(impressions) if impressions else 'veri yok'} ({len(impressions)} ölçüm)")
    lines.append("Takipçi, profil ve gelen DM dönüşümü: doğrulanmış hesap verisi yok.")
    metrics=[e["metrics"] for e in daily if e.get("metrics")]
    for key in sorted(set().union(*(m.keys() for m in metrics))):
        values=[m[key] for m in metrics if key in m]
        if key in ("impressions","comments","reactions","likes","reposts","shares","clicks","views"):
            lines.append(f"{key}: {sum(values)} ({len(values)} ölçüm)")
    for event in s.get("calendar",[])[:3]:
        lines.append("Takvim • "+datetime.fromtimestamp(event["stamp"],tz).strftime("%d.%m %H:%M")+" TSİ • "+event["name"])
    body="\n".join(lines)
    reports=s.setdefault("reports",{})
    reports[str(target)]=body
    s["reports"]={k:reports[k] for k in sorted(reports)[-90:]}
    import os
    if path:=os.getenv("GITHUB_STEP_SUMMARY"):
        with open(path,"a",encoding="utf8") as output: output.write(body+"\n")
    if now<s.get("report_retry",0) and not (s.get("admin_binding") and not s.get("last_report")): return
    s["report_retry"]=now+3600
    if notify(body):
        s["last_report"]=str(target)
        save(s)


def observed_preferences(events,now):
    """Compare like posts with mature, measured impressions and replies."""
    groups=defaultdict(lambda:defaultdict(list))
    for e in events:
        if not DAY<=now-e["time"]<=30*DAY:
            continue
        m=e.get("metrics",{})
        views=m.get("impressions")
        replies=m.get("comments",m.get("replies"))
        if not views or replies is None: continue
        for field in ("series","tags","interval","image","cta","category"):
            keys=e.get(field,[]) if field=="tags" else [e.get(field)]
            for key in keys:
                if key is not None:
                    groups[field][key].append((replies,views))
    preferences={}
    for field,values in groups.items():
        eligible={k:sum(a for a,b in v)/sum(b for a,b in v) for k,v in values.items()
                  if len(v)>=5 and sum(b for a,b in v)>=1000}
        if len(eligible)>1 and max(eligible.values())>min(eligible.values()):
            preferences[field]=sorted(eligible,key=eligible.get,reverse=True)
    return preferences

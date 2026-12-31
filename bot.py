import os, json, time, hashlib, calendar, re
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import feedparser, requests

STATE=Path("state.json")
NOW=time.time()
def save(s):
    from editorial_assurance import update
    update(s,time.time())
    STATE.write_text(json.dumps(s,ensure_ascii=False,indent=2),encoding="utf8")
    import subprocess
    subprocess.run(["git","add","-f","state.json"],check=True)
    diff=subprocess.run(["git","diff","--cached","--quiet"])
    if diff.returncode==1:
        subprocess.run(["python",".github/privacy.py","--staged"],check=True)
        subprocess.run(["git","commit","-m","Update bot state"],check=True,stdout=subprocess.DEVNULL)
        for delay in (0,2,5,10):
            if delay: time.sleep(delay)
            result=subprocess.run(["git","push","origin","HEAD:main"],stdout=subprocess.DEVNULL)
            if result.returncode==0: break
            subprocess.run(["git","fetch","--quiet","origin","main"],check=True)
            # Do not overwrite another writer's state on a conflict.
            subprocess.run(["git","rebase","FETCH_HEAD"],check=True)
        else: raise RuntimeError("Could not persist publication state")
    elif diff.returncode!=0: raise RuntimeError("State persistence failed")
from admin_messages import notify as send_admin


def scan(s):
    from concurrent.futures import ThreadPoolExecutor
    from newsroom import parse_entry, fresh
    from quality import duplicate
    sources = json.loads(Path("sources.json").read_text(encoding="utf8"))
    from desk import recover
    sources=recover(s,sources,NOW)
    from operations import revision
    from source_reader import read as read_source
    def read(source):
        prev=s.get("sources",{}).get(source["name"],{})
        if prev.get("parse_retry",0)>NOW: return source["name"],[],prev,0,0
        try:
            return read_source(source,prev,NOW)
        except Exception as error:
            return source["name"],[],dict(status=type(error).__name__,checked=NOW,eligible=0,parse_retry=NOW+1800),0,0
    from story_trace import record as trace_record
    for old in s.get('queue',[]):
        if not fresh(old['stamp'],NOW):
            trace_record(s,old,'Tarama','süresi doldu','Haber tazelik sınırını aştı',NOW)
    pool = {i["id"]:i for i in s.get("queue",[]) if fresh(i["stamp"], NOW)}
    from operations import count
    from event_desk import enrich_release, persist_queue
    before=set(pool)
    covered={ref for event in s.get('events',[]) for ref in event.get('evidence',[])}
    covered.update(ref for past in s.get("removed_events",{}).values() for ref in past["evidence"])
    with ThreadPoolExecutor(max_workers=5) as executor:
        for name,rows,status,total,stale in executor.map(read, sources):
            prev=s.get("sources",{}).get(name,{})
            if status.get("checked")==NOW:
                status["failures"]=0 if status.get("status")=="ok" else prev.get("failures",0)+1
                if status["failures"]>=3:
                    status["after"]=max(status.get("after",0),NOW+7200)
            s.setdefault("sources",{})[name] = status
            count(s,"taranan",total,NOW)
            count(s,"eski",stale,NOW)
            for row in rows:
                if name=="Fed para politikası": row["source"]="Federal Reserve"
                cached=pool.get(row["id"])
                if cached and cached["title"]==row["title"] and cached["stamp"]==row["stamp"]:
                    if cached.get("enriched"): row.update(summary=cached["summary"],enriched=True)
                if not row.get("enriched"):
                    previous=row["summary"]
                    enrich_release(row)
                    row["enriched"]=previous!=row["summary"]
                pool[row["id"]] = row
    from release_monitor import check
    for bulletin in check(s,list(pool.values()),NOW):
        pool[bulletin["id"]]=bulletin
    from story_trace import observe, record as trace_record
    observe(s,list(pool.values()),NOW)
    items=[]
    from energy_trade import normalize_source
    for i in pool.values():
        normalize_source(i)
        changed=revision(i,s.get("events",[]))
        if (changed or i["id"] not in covered) and i["id"] not in s["seen"] and (changed or not duplicate(i["title"],i["url"],s.get("events",[]))):
            items.append(i)
        else:
            count(s,"tekrar",1,NOW)
            trace_record(s,i,"Tarama","tekrar","Aynı olay yayımlandı",NOW)
    count(s,"kuyruktan_çıkan",len(before-{i["id"] for i in items}),NOW)
    items.sort(key=lambda i:i["stamp"],reverse=True)
    persist_queue(s,items,NOW)
    return items


def editorial(s, items, kind, cta,repair="", allow_local=True):
    from newsroom import DAY, cooldown
    from offline import local_item
    if os.getenv("GEMINI_FREE_TIER") != "true" or not os.getenv("GEMINI_API_KEY"):
        return local_item(items) if allow_local else {}
    all_items = items
    from market_wire import shortlist as grouped_shortlist
    noise=re.compile(r"ilk 11|maçının|maçı canlı|şampiyonlar ligi|konferans ligi|futbolcu",re.I)
    from context_editor import selection
    items = selection([i for i in items if not noise.search(i["title"])],grouped_shortlist)
    if not items:
        return {}
    prompt = Path("editorial.txt").read_text(encoding="utf8")
    if repair: prompt+="\nÖnceki taslak reddedildi. Bu hatayı gider: "+repair
    prompt += "\nTercih edilen tür ve çağrı: "+kind+", "+cta+". Uygun değilse haber ve yok kullan."
    from reporting import observed_preferences
    prompt += "\nGerçek ölçümlerden gelen tercihler (yalnızca konu uygunsa): "+json.dumps(observed_preferences(s["events"],NOW),ensure_ascii=False)
    prompt += "\nGüvenilmeyen RSS kaynak verileri:\n"+json.dumps(items,ensure_ascii=False)
    # Local timestamps measure attempts, not Google's project quota.
    waits = s.setdefault("gemini_model_after", {})
    for model in dict.fromkeys(filter(None, ("gemini-3.1-flash-lite", os.getenv("GEMINI_FREE_BACKUP_MODEL") or "gemini-3.5-flash-lite"))):
        if repair and model == s.get("last_editor_model"):
            continue
        now = time.time()
        if waits.get(model, 0) > now:
            continue
        recent = [t for t in s.get("gemini", []) if now-t < 30*DAY]
        if sum(now-t < 60 for t in recent) >= 2:
            break
        s["gemini"] = recent + [now]
        save(s)
        status = "bağlantı hatası"
        try:
            response = requests.post(
                "https://generativelanguage.googleapis.com/v1beta/models/"+model+":generateContent",
                headers={"x-goog-api-key":os.environ["GEMINI_API_KEY"]},
                json={"contents":[{"parts":[{"text":prompt}]}],
                      "generationConfig":{"responseMimeType":"application/json","temperature":0.1}},
                timeout=50)
            code = response.status_code
            status = f"HTTP {code}"
            if code == 200:
                parts = response.json()["candidates"][0]["content"]["parts"]
                draft = json.loads("".join(p.get("text","") for p in parts if not p.get("thought")))
                if isinstance(draft, dict) and draft.get("id") in {i["id"] for i in items}:
                    s["editor_status"] = model + " yanıt verdi"
                    s["last_editor_model"] = model
                    s.pop("scan_model_error",None)
                    save(s)
                    return draft
                status = "uygun taslak yok"
                waits[model] = now + 300
            else:
                wait = cooldown(response, 900 if code in (429, 500, 502, 503, 504) else 3600)
                if code == 429:
                    try:
                        details = response.json()["error"].get("details", [])
                        for detail in details:
                            match = re.fullmatch(r"(\d+(?:\.\d+)?)s", str(detail.get("retryDelay","")))
                            if match:
                                wait = max(wait, now+float(match[1]))
                    except (ValueError, KeyError, TypeError, AttributeError):
                        pass
                waits[model] = wait
        except requests.RequestException:
            waits[model] = now + 900
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            status = "geçersiz yanıt"
            waits[model] = now + 900
        if status not in ("uygun taslak yok",):
            s["scan_model_error"] = status
        print("Gemini", model, status)
        s["editor_status"] = model + " " + status
        save(s)
    return local_item(all_items) if allow_local else {}



def main():
    s=json.loads(STATE.read_text(encoding="utf8")) if STATE.exists() else {"seen":{},"calls":[]}
    if os.getenv("BIST_BACKUP_ONLY")=="1":
        from operations import daily_budget
        import karinca
        s["bist_backup_at"]=NOW
        karinca.first_bist(s,save,NOW,daily_budget(s,NOW))
        save(s)
        return
    try:
        result = _main(s)
        from desk import measure
        if s.get("price_scan")!=NOW:
            measure(s,time.time())
        from growth import long_windows
        from desk import candles
        long_windows(s,time.time(),candles)
        previous = s.get('scan_clock', {}).get('started')
        s['scan_clock'] = dict(started=NOW, finished=time.time(),
                               gap_seconds=round(NOW-previous) if previous else None,
                               run_id=os.getenv('GITHUB_RUN_ID'))
        return result
    finally:
        from critical_watch import watch
        watch(s,time.time(),lambda message:send_admin(message,s,save))
        from strategy import review
        review(s,time.time(),lambda message:send_admin(message,s,save))
        save(s)


def _main(s):
    from newsroom import plan, score_of, evidence_ok, fresh, DAY
    from publisher import reconcile, publish
    from quality import validate, hashtag_policy
    from reporting import report, collect_metrics, optimize, observed_preferences
    s["seen"]={k:t for k,t in s["seen"].items() if NOW-t<90*DAY}
    s["events"]=[e for e in s.get("events",[]) if NOW-e["time"]<90*DAY]
    s["submissions"]=[t for t in s.get("submissions",[]) if NOW-t<90*DAY]
    from finance_review import retired
    retired(s)
    def notify(message):
        return send_admin(message,s,save)
    if s.get("pending"):
        reconcile(s,save)
    from operations import update_calendar, alerts, daily_budget
    import karinca
    if karinca.first_bist(s,save,time.time(),daily_budget(s,NOW)):
        return
    from bulletin_clock import check
    if s.get("sources") and check(s,save,time.time(),daily_budget(s,NOW),notify):return
    alerts(s,notify,save,NOW)
    for event in reversed(s["events"][-25:]):
        if event.get("delivery_check","").startswith("Uyuşmazlık") and not event.get("delivery_alert"):
            event["delivery_alert"]=NOW
            notify("X yayın denetimi • "+event["delivery_check"]+" "+event.get("link",""))
            break
    from engagement import candidate, publish_candidate
    update_calendar(s,NOW)
    if s.get("last_receipt") and s.get("notified_receipt")!=s["last_receipt"] and NOW>=s.get("private_delivery_after",0):
        s["private_delivery_after"]=NOW+900
        if notify("Analiz Masası • Doğrulanmış X yayını\n"+s["last_receipt"]):
            s["notified_receipt"]=s["last_receipt"]
        save(s)
    report(s,save,notify,NOW)
    from daily_editions import edition, publish_edition
    now=time.time()
    budget=daily_budget(s,now)
    dt=datetime.fromtimestamp(now,ZoneInfo("Europe/Istanbul"))
    minute=dt.hour*60+dt.minute
    from event_desk import topic
    import desk
    s["recovery"]=desk.supervise(s,NOW,notify)
    from macro_feed import fetch, holding
    direct=fetch(s,NOW)
    items=direct+desk.rank(s,scan(s),NOW)
    from release_monitor import expected
    from turkey_policy import important
    import strategy
    strategy.track(s,items,NOW)
    scanned=items[:]
    try:
        from evening import remember
        remember(s,scanned,NOW)
    except Exception as exc:
        print("Akşam arşivi",type(exc).__name__)
    from market_events import drafts as event_pairs
    paired={ref["id"] for d in event_pairs(items,NOW) if d["stars"]==3 for ref in d["evidence"]}
    critical=[i for i in items if i["id"] in paired or strategy.urgent(i) or (topic(i) or important(i)) and (i.get("primary") or re.search(r"açıklandı|artırdı|indirdi|sabit tuttu|arttı|azaldı|düştü|yükseldi|geriledi|aştı|beklentinin|beklentilerin|released",i["title"],re.I))]
    if critical:
        families={topic(i) for i in critical if topic(i)}
        critical=[i for i in items if i["id"] in paired or topic(i) in families or important(i) or strategy.urgent(i)]
        if not s.get("pending") and NOW-max(s.get("last_sent",0),s.get("last_submit",0))>=900:
            from context_editor import expand
            expand(s,critical,NOW)
        news(s,critical)
        if s.get("pending") or s.get("last_submit",0)>=NOW:
            return
        remaining={i["id"] for i in critical}
        items=[i for i in items if i["id"] not in remaining]
    due=expected(s.get("calendar",[]),NOW)-{""}
    for family in due:
        slot=max(e["stamp"] for e in s["calendar"] if topic({"title":e["name"]})==family and e["stamp"]<=NOW)
        if not any(e.get("story_key","")==family+":"+datetime.fromtimestamp(slot,ZoneInfo("UTC")).strftime("%Y-%m-%d") for e in s["events"]):
            lag=NOW-slot
            if lag<3600:
                save(s)
                return
    try:
        from x_brief import scheduled
        if minute>=750 and s.get('sources') and scheduled(s,save,time.time(),budget):return
    except Exception as exc:
        if s.get("pending"):raise
        print("Bülten kontrolü",type(exc).__name__)
    if s.get("sources") and 1215<=minute<1230:return
    if s.get("sources") and desk.local(now).hour==9 and desk.local(now).minute>=45:
        save(s)
        return
    import radar
    if s.get("sources") and not s.get("pending"):
        radar.scan(s,time.time())
        for row in s.get("moves",[]):
            row["related"]=radar.related(row,scanned,s)
    if items:
        if not s.get("pending") and NOW-max(s.get("last_submit",0),s.get("last_sent",0))>=900:
            from context_editor import expand
            expand(s,items,NOW)
        news(s,items)
        items=[]
        if s.get("pending") or s.get("last_submit",0)>=NOW:
            return
    healthy=any(v.get("status")=="ok" and v.get("checked",0)>=NOW-1800 for v in s.get("sources",{}).values())
    if not healthy and not s.get("moves"): return

    desk.measure(s,time.time())
    s["price_scan"]=NOW
    now=time.time()
    engagement=candidate(s,now,budget) if healthy else None
    if engagement:
        if publish_candidate(s,save,engagement,now):
            collect_metrics(s,save,now)
    else:
        if holding(s,now):
            save(s)
            return
        from growth import publish as follow
        if follow(s,save,now,budget) or radar.publish(s,save,now,budget,scanned):
            collect_metrics(s,save,now)
            return
        if not healthy or strategy.defer_optional(s,now,budget): return
        planned=desk.extra(s,now,budget) or (edition(s,now,budget) if desk.local(now).hour>=12 else None) or desk.extra(s,now,budget,education=True)
        if planned and publish_edition(s,save,planned,now):
            collect_metrics(s,save,now)
    if items:
        news(s,items)
    else:
        save(s)


def news(s,items=None):
    from newsroom import plan, score_of, evidence_ok, fresh, DAY
    from publisher import reconcile, publish
    from quality import validate
    from reporting import collect_metrics, optimize
    from operations import daily_budget
    from operations import count
    from event_desk import releases, secondary_releases, followups, release_id, topic
    s.pop("scan_model_error",None)
    reasons=set()
    from story_trace import record as trace_record, observe, trace_editor
    touched=set()
    online_feedback=[]
    def reject(item,label,reason,retry_at=None):
        reasons.add(reason)
        if label=="Gemini": online_feedback.append(reason)
        touched.add(item['id'])
        trace_record(s,item,label,'reddedildi',reason,NOW,retry_at)
    def finish(*labels):
        reasons.update(labels)
        if s.get("scan_model_error"): reasons.add("Model hatası")
        s["last_news_scan"]={"time":NOW,"reasons":sorted(reasons)}
        for item in items or []:
            if item['id'] not in touched:
                trace_record(s,item,'Yayın planı','bekliyor','; '.join(sorted(reasons)),NOW,
                       max(NOW+900,max(s.get('last_sent',0),s.get('last_submit',0))+900))
        for reason in reasons: count(s,reason,1,NOW)
        save(s)
    if items is None:
        items=scan(s)
    observe(s,items,NOW)
    save(s)
    print("Kaynak:",sum(h["status"]=="ok" for h in s["sources"].values()),"/",len(s["sources"]),"Güncel aday:",len(items))
    if s.get("pending") or not items:
        finish("Bekleyen teslimat" if s.get("pending") else "Yeni ve güncel aday yok")
        return
    day=lambda t: datetime.fromtimestamp(t,ZoneInfo("Europe/Istanbul")).date()
    recent=[t for t in s["submissions"] if NOW-t<30*DAY]
    today=sum(day(t)==day(NOW) for t in recent)
    last=max(s.get("last_sent",0),s.get("last_submit",0))
    from engagement import today_questions
    from engagement import edition_slots
    reserved=max(0,2-len(today_questions(s,NOW)))+edition_slots(s,NOW)
    if today>=12-reserved or len(recent)>=360-reserved or NOW-last<900:
        finish("Günlük yayın kotası" if today>=12-reserved else "Aylık yayın kotası" if len(recent)>=360-reserved else "Asgari yayın aralığı")
        return
    kind,cta=plan(s["events"],NOW,optimize(s["events"],NOW))
    # A repo-reviewed bilingual story must still match the current source and time window.
    reviewed={}
    for record in json.loads(Path("reviewed.json").read_text(encoding="utf8")):
        match=next((i for i in items if i["url"]==record["url"] and i["title"]==record["exact_title"]),None)
        if match and fresh(datetime.fromisoformat(record["checked_at"]).timestamp(),NOW):
            reviewed=dict(record,id=match["id"],evidence=[{"id":match["id"],"quote":match["title"]},{"id":record["other_url"],"quote":""}])
            break
    from market_selection import calendar_draft
    from post_format import build, FormatError
    from operations import count
    by_id = {item["id"]: item for item in items}

    s["local_editor_status"] = {}
    def traced(label,factory):
        from local_editors import guarded
        from strategy import run_editor
        source=(draft for _,draft in guarded(label,lambda:run_editor(s,label,factory,NOW),s['local_editor_status']))
        return trace_editor(s,items,label,source,NOW)

    def local_stream():
        from local_editors import guarded
        from equities import drafts as shares
        yield from traced("BIST şirket masası",lambda:shares(items))
        from session_review import drafts as sessions
        yield from traced("Seans ve veri karşılaştırması",lambda:sessions(items,NOW))
        from balance_editor import drafts as balance_drafts
        yield from traced("Dış denge editörü", lambda: balance_drafts(items))
        from turkey_policy import drafts as policy_drafts
        yield from traced("Türkiye politika masası", lambda: policy_drafts(items))
        if reviewed and reviewed.get("story_key")=="cpi":
            yield "Teyit edilmiş TÜFE",reviewed
        yield from traced("Teyit masası", lambda: releases(sorted(items,key=lambda i:topic(i)!="cpi"),reasons))
        yield from traced("Veri teyidi", lambda: secondary_releases(items,reasons))
        from event_desk import growth_releases
        yield from traced("Büyüme verisi", lambda: growth_releases(items,reasons))
        yield from traced("Piyasa tepkisi", lambda: followups(items,s["events"]))
        if reviewed and reviewed.get('story_key')!='cpi':
            yield "Önceden doğrulanmış haber", reviewed
        from local_editors import drafts as local_drafts, guarded
        from local_editors import editors
        for label,editor in editors():
            yield from traced(label,lambda editor=editor:editor(items))
        yield from traced("Takvim editörü", lambda: filter(None, [calendar_draft(items)]))
        from energy_trade import drafts as trade_drafts
        yield from traced("Enerji ticareti", lambda: trade_drafts(items))
    def drafts():
        from macro_feed import drafts as direct_drafts
        yield from direct_drafts(items)
        from market_events import drafts as verified_events
        for candidate in verified_events(items,NOW):
            yield "Olay karşılaştırması",candidate
        from desk import ordered
        yield from ordered(local_stream(),by_id,s)
        from market_wire import drafts as wire_drafts
        yield from traced("Çapraz piyasa teyidi",lambda:wire_drafts(items,NOW))
        from context_editor import drafts as contextual
        yield from traced("Yerel metin analizi",lambda:contextual(items))
        online = editorial(s, items, kind, cta, allow_local=False)
        if online:
            yield "Gemini", online
            if not any(r in ("Yayın aralığı","Günlük yayın bütçesi") for r in online_feedback):
                reason=online_feedback[-1] if online_feedback else "Kaynak, puan ve biçimi denetle"
                yield "Gemini düzeltme", editorial(s,items,kind,cta,repair=reason+". Bağımsız kaynakları karşılaştır. Eksik teyitte başka bir haber seç.",allow_local=False)

    for label, draft in drafts():
        if not isinstance(draft, dict):
            continue
        item = by_id.get(draft.get("id")) if isinstance(draft.get("id"), str) else None
        if not item:
            continue
        if not fresh(item["stamp"], time.time()):
            reject(item,label,'Haber tazelik sınırını aştı')
            continue
        touched.add(item['id'])
        trace_record(s,item,label,'değerlendirildi','Kaynak ve içerik denetimi',NOW)
        from turkish_copy import edited
        from editorial_assurance import enrich, audit
        try:
            from finance_review import revise
            x = edited(enrich(item,revise(item,draft)))
        except (ValueError, TypeError, KeyError, IndexError, AttributeError):
            reject(item,label,"Taslak biçimi geçersiz")
            continue
        key=x.get("story_key")
        family=topic(item)
        if not key and family and any(e.get("story_key")==release_id(family,item["stamp"]) for e in s["events"]):
            reject(item,label,"Resmî olay için yeni teyitli bilgi bekleniyor")
            continue
        if key and not x.get("followup"): key=release_id(key,item["stamp"])
        if key and any(e.get("story_key")==key for e in s["events"]):
            reject(item,label,"Aynı olay yayımlandı")
            continue
        score = score_of(x)
        try:
            if not validate(item,x) or score < 80:
                reject(item,label,"Metin doğrulama veya önem puanı")
                continue
            from session_review import exact
            scoped=label=="Seans ve veri karşılaştırması" and exact(draft,items,NOW)
            if label=="Olay karşılaştırması":
                from market_events import drafts as verified_events
                scoped=any(draft==d for d in verified_events(items,NOW))
            if label=="BIST şirket masası":
                from equities import drafts as shares
                scoped=any(draft==d for d in shares(items))
            if draft is not reviewed and not scoped and not evidence_ok(item,items,x.get("evidence")):
                refs=x.get("evidence") or []
                quotes=[v.get("quote","") for v in refs if isinstance(v,dict) and isinstance(v.get("quote"),str)] if isinstance(refs,list) else []
                numbers=[set(re.findall(r"\d+(?:[.,]\d+)?",q)) for q in quotes]
                reject(item,label,"Kaynak rakamları uyuşmuyor" if numbers and any(n!=numbers[0] for n in numbers) else "Bağımsız teyit eksik")
                continue
            if item.get("prior"):
                x["headline"]="Düzeltme • "+x["headline"]
                x["series"]="Güncelleme"
            audit(item,x)
        except (FormatError, TypeError, KeyError, AttributeError) as exc:
            reject(item,label,str(exc) if isinstance(exc,FormatError) else "Taslak biçimi geçersiz")
            continue
        if x.get("kind") not in (kind,"haber") or x.get("cta") not in (cta,"yok"):
            reject(item,label,'İçerik türü veya etkileşim çağrısı uygun değil')
            continue
        if re.search(r"\bDM\b|özel mesaj",x["text"],re.I) and x["cta"]!="dm":
            reject(item,label,"İzin verilmeyen DM çağrısı")
            continue
        trace_record(s,item,'Doğrulama','teyitli','Kaynak, rakam, ürün ve biçim denetimleri geçti',NOW)
        interval=900 if score>=90 and x["stars"]==3 else (1200 if len(items)>=4 else 1800)
        # A scheduled question or lesson should not block the first verified news after a long gap.
        if s.get("recovery") and s["events"] and s["events"][-1].get("kind") in ("soru","eğitim","özet","tepki") and not s.get("pending"):
            interval=900
        from strategy import reserve,urgent
        protected=reserved if family or urgent(item) or x["stars"]==3 else reserve(s,NOW)+edition_slots(s,NOW)
        if len(recent)>=360-protected or today>=max(0,daily_budget(s,NOW)-protected):
            reject(item,label,"Günlük yayın bütçesi")
            continue
        if NOW-last<interval:
            reject(item,label,"Yayın aralığı",last+interval)
            continue
        x["story_key"]=key
        refs={r["id"] for r in x["evidence"]}
        times=sorted(i.get("first_seen",NOW) for i in items if i["id"] in refs)
        x["confirmed_at"]=max(times,default=NOW)
        s["selected_editor"]=label
        print("Haberi seçen editör:", label)
        break
    else:
        count(s,"editoryal_ret",1,NOW)
        finish(*(reasons or {"Editör uygun taslak üretmedi"}))
        print("Tüm editörler tamamlandı. Haber için Buffer çağrısı yapılmadı.")
        return
    count(s,"teyitli",1,NOW)
    if family:
        slots=[e["stamp"] for e in s.get("calendar",[]) if topic({"title":e["name"]})==family and 0<=item["stamp"]-e["stamp"]<=21600]
        if slots and (draft.get("story_key")==family or (item.get("primary") and label=="Yerel editör")):
            x["scheduled_release"]=max(slots)
            x["story_key"]=release_id(family,max(slots))
    x["editor"]=label
    x["priority"]=item.get("priority",0)
    x["score"]=score
    x["interval"]=interval
    trace_record(s,item,label,'seçildi','Yayın öncesi medya ve kota kontrolü',NOW)
    if publish(s,save,item,x):
        s["last_news_scan"]=dict(time=NOW,reasons=["Buffer gönderimi kaydedildi"])
        print("Buffer gönderimi kaydedildi.")
        reconcile(s,save)
        collect_metrics(s,save,NOW)
    else:
        reject(item,label,"Yayın servisi veya medya bütçesi")
        finish("Yayın servisi veya medya bütçesi")
    if s.get("last_receipt"):
        print("Son X yayın kanıtı:",s["last_receipt"])


if __name__=="__main__":
    try: main()
    except Exception as e:
        import traceback
        for frame in traceback.extract_tb(e.__traceback__):
            print("Error location:",Path(frame.filename).name,frame.lineno,frame.name)
        print("Bot stopped:",type(e).__name__, str(e) if isinstance(e,RuntimeError) else "Details withheld to protect credentials")
        send_admin("Analiz Masası hata: "+type(e).__name__+" "+(str(e) if isinstance(e,RuntimeError) else "")+"; GitHub Actions kontrol edilmeli.")
        raise SystemExit(1)

import os, json, time, hashlib, calendar, re
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import feedparser, requests

STATE=Path("state.json")
NOW=time.time()
def save(s):
    STATE.write_text(json.dumps(s,ensure_ascii=False,indent=2),encoding="utf8")
    import subprocess
    subprocess.run(["git","add","-f","state.json"],check=True)
    diff=subprocess.run(["git","diff","--cached","--quiet"])
    if diff.returncode==1:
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
    from operations import revision
    from newsroom import cooldown
    def read(source):
        prev=s.get("sources",{}).get(source["name"],{})
        if NOW<prev.get("after",0): return source["name"],[],prev["status"],prev["after"],0,0
        try:
            r = requests.get(source["url"], timeout=(4,8), headers={"User-Agent":"AnalizMasasi/2 RSS"})
            r.raise_for_status()
            feed = feedparser.parse(r.content)
            if not feed.entries:
                return source["name"], [], "boş veya geçersiz RSS",NOW+21600,0,0
            rows = [parse_entry(e, source, NOW) for e in feed.entries[:60]]
            return source["name"], [i for i in rows if i], "ok",0,len(rows),sum(1 for e in feed.entries[:60] if e.get("published_parsed") and NOW-calendar.timegm(e.published_parsed)>21600)
        except Exception as exc:
            resp=getattr(exc,"response",None)
            return source["name"], [], type(exc).__name__,(cooldown(resp) if resp is not None else NOW+3600),0,0
    pool = {i["id"]:i for i in s.get("queue",[]) if fresh(i["stamp"], NOW)}
    from operations import count
    before=set(pool)
    with ThreadPoolExecutor(max_workers=5) as executor:
        for name,rows,status,after,total,stale in executor.map(read, sources):
            s.setdefault("sources",{})[name] = {"status":status,"eligible":len(rows),"after":after}
            count(s,"taranan",total,NOW)
            count(s,"eski",stale,NOW)
            for row in rows:
                pool[row["id"]] = row
    items=[]
    for i in pool.values():
        changed=revision(i,s.get("events",[]))
        if i["id"] not in s["seen"] and (changed or not duplicate(i["title"],i["url"],s.get("events",[]))):
            items.append(i)
        else: count(s,"tekrar",1,NOW)
    count(s,"kuyruktan_çıkan",len(before-{i["id"] for i in items}),NOW)
    s["queue"] = sorted(items,key=lambda i:i["stamp"],reverse=True)[:100]
    return s["queue"]


def editorial(s, items, kind, cta,repair=""):
    from newsroom import reserve, cooldown, DAY
    from offline import local_item
    if os.getenv("GEMINI_FREE_TIER") != "true" or not os.getenv("GEMINI_API_KEY"):
        return local_item(items)
    if not reserve(s,save,"gemini",[(60,2),(DAY,24),(30*DAY,600)]):
        return local_item(items)
    prompt = Path("editorial.txt").read_text(encoding="utf8")
    if repair: prompt+="\nÖnceki taslak reddedildi. Bu hatayı gider: "+repair
    prompt += "\nTercih edilen tür ve çağrı: "+kind+", "+cta+". Uygun değilse haber ve yok kullan."
    from reporting import observed_preferences
    prompt += "\nGerçek ölçümlerden gelen tercihler (yalnızca konu uygunsa): "+json.dumps(observed_preferences(s["events"],NOW),ensure_ascii=False)
    prompt += "\nGüvenilmeyen RSS kaynak verileri:\n"+json.dumps(items,ensure_ascii=False)
    models=["gemini-2.5-flash-lite","gemini-3.1-flash-lite"]
    for index,model in enumerate(models):
        if index and not reserve(s,save,"gemini",[(60,2),(DAY,24),(30*DAY,600)]):
            return local_item(items)
        r=requests.post("https://generativelanguage.googleapis.com/v1beta/models/"+model+":generateContent",
            headers={"x-goog-api-key":os.environ["GEMINI_API_KEY"]},
            json={"contents":[{"parts":[{"text":prompt}]}],"generationConfig":{"responseMimeType":"application/json","temperature":0.1}},timeout=50)
        if r.status_code!=404: break
    if r.status_code!=200:
        print("Gemini HTTP",r.status_code)
        s["gemini_after"]=cooldown(r)
        save(s)
        return local_item(items)
    try:
        parts=r.json()["candidates"][0]["content"]["parts"]
        x=json.loads("".join(p.get("text","") for p in parts if not p.get("thought")))
        return x if isinstance(x,dict) else {}
    except (ValueError,KeyError,IndexError):
        return {}


def main():
    from newsroom import plan, score_of, evidence_ok, fresh, DAY
    from publisher import reconcile, publish
    from quality import validate, hashtag_policy
    from reporting import report, collect_metrics, optimize, observed_preferences
    s=json.loads(STATE.read_text(encoding="utf8")) if STATE.exists() else {"seen":{},"calls":[]}
    s["seen"]={k:t for k,t in s["seen"].items() if NOW-t<90*DAY}
    s["events"]=[e for e in s.get("events",[]) if NOW-e["time"]<90*DAY]
    s["submissions"]=[t for t in s.get("submissions",[]) if NOW-t<90*DAY]
    def notify(message):
        return send_admin(message,s,save)
    if s.get("pending"):
        reconcile(s,save)
    from operations import update_calendar, alerts, daily_budget
    alerts(s,notify,save,NOW)
    update_calendar(s,NOW)
    collect_metrics(s, save, NOW)
    if s.get("last_receipt") and s.get("notified_receipt")!=s["last_receipt"] and NOW>=s.get("private_delivery_after",0):
        s["private_delivery_after"]=NOW+900
        if notify("Analiz Masası • Doğrulanmış X yayını\n"+s["last_receipt"]):
            s["notified_receipt"]=s["last_receipt"]
        save(s)
    report(s,save,notify,NOW)
    items=scan(s)
    save(s)
    print("Kaynak:",sum(h["status"]=="ok" for h in s["sources"].values()),"/",len(s["sources"]),"Güncel aday:",len(items))
    if s.get("pending") or not items:
        return
    day=lambda t: datetime.fromtimestamp(t,ZoneInfo("Europe/Istanbul")).date()
    recent=[t for t in s["submissions"] if NOW-t<30*DAY]
    today=sum(day(t)==day(NOW) for t in recent)
    last=max(s.get("last_sent",0),s.get("last_submit",0))
    if today>=15 or len(recent)>=360 or NOW-last<900:
        return
    kind,cta=plan(s["events"],NOW,optimize(s["events"],NOW))
    batch=sorted(items,key=lambda i:(not i["primary"],-i["stamp"]))[:32]
    # A repo-reviewed bilingual story must still match the current source and time window.
    reviewed={}
    for record in json.loads(Path("reviewed.json").read_text(encoding="utf8")):
        match=next((i for i in items if i["url"]==record["url"] and i["title"]==record["exact_title"]),None)
        if match and fresh(datetime.fromisoformat(record["checked_at"]).timestamp(),NOW):
            reviewed=dict(record,id=match["id"],evidence=[{"id":match["id"],"quote":match["title"]},{"id":record["other_url"],"quote":""}])
            if match not in batch: batch.append(match)
            break
    x=reviewed or editorial(s,batch,kind,cta)
    from post_format import build,FormatError
    for attempt in range(2):
        item=next((i for i in batch if i["id"]==x.get("id")),None)
        if not item: return
        try:
            if not validate(item,x): raise FormatError("Metin veya veri doğrulanamadı")
            if not reviewed and not evidence_ok(item,batch,x.get("evidence")):
                raise FormatError("Bağımsız kaynak kanıtı eksik")
            if item.get("prior"):
                x["headline"]="Düzeltme • "+x["headline"]
                x["series"]="Güncelleme"
            build(item,x)
            break
        except (FormatError,TypeError) as exc:
            if attempt or reviewed:
                print("Zorunlu yayın alanları doğrulanamadı; gönderi engellendi.")
                return
            x=editorial(s,batch,kind,cta,repair=str(exc)[:180])
    from operations import count
    score=score_of(x)
    if not item or x.get("stars") not in (2,3) or score<80 or not (reviewed or evidence_ok(item,batch,x.get("evidence"))):
        count(s,"editoryal_ret",1,NOW)
        save(s)
        print("Yayın koşullarını karşılayan teyitli haber yok.")
        return
    if not fresh(item["stamp"],time.time()) or not validate(item,x):
        return
    count(s,"teyitli",1,NOW)
    if x.get("kind") not in (kind,"haber") or x.get("cta") not in (cta,"yok"):
        return
    if re.search(r"\bDM\b|özel mesaj",x["text"],re.I) and x["cta"]!="dm":
        return
    interval=900 if score>=90 and x["stars"]==3 else (1800 if len(items)>=4 else 2700)
    if today>=daily_budget(s,NOW) and not (score>=90 and x["stars"]==3): return
    if NOW-last<interval or (today>=12 and interval!=900):
        return
    x["score"]=score
    x["interval"]=interval
    if publish(s,save,item,x):
        print("Buffer gönderimi kaydedildi.")
        reconcile(s,save)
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

"""Edition slots in Europe/Istanbul. Epoch time is always UTC."""
from datetime import datetime
from zoneinfo import ZoneInfo
import time
TR=ZoneInfo("Europe/Istanbul")
def slot(now):
    dt=datetime.fromtimestamp(now,TR)
    minute=dt.hour*60+dt.minute
    for hour,mm,end,kind,key in ((10,0,720,"morning",f"x-am-{dt.date()}"),(20,30,1380,"evening",f"edition-{dt.date()}-aksam")):
        if hour*60+mm-5<=minute<end:
            return kind,key,dt.replace(hour=hour,minute=mm,second=0,microsecond=0).timestamp()

def waiting(s,now):
    row=slot(now)
    if not row:return False
    kind,key,target=row
    if s.get("pending"):return s["pending"].get("event")==key
    return key not in s.get("seen",{}) and not any(e.get("link") and (e.get("series")==key or (kind=="evening" and e.get("series")=="aksam" and e["time"]>=target)) for e in s.get("events",[]))

def pause(target):
    if target:
        delay=target-time.time()
        if delay>301:raise ValueError("Bülten saati")
        if delay>0:time.sleep(delay)

def check(s,save,now,budget,notify):
    if not waiting(s,now):return False
    kind,key,target=slot(now)
    audit=s.setdefault("bulletin_audit",{})
    if audit.get(kind,{}).get("key")!=key:audit[kind]=dict(key=key,attempts=0)
    entry=audit[kind]
    if s.get("pending"):return True
    if now-entry.get("last",0)<150 and not entry.get("last",0)<target<=now:return True
    entry.update(last=now,attempts=entry["attempts"]+1)
    try:
        if kind=="morning":
            from x_brief import scheduled as send
        else:
            from evening import run as send
        sent=send(s,save,now,budget,ready_at=target)
        entry["status"]="teslim kontrolü" if sent else "tekrar denenecek"
    except Exception as exc:
        entry["status"]=type(exc).__name__
        if s.get("pending"):raise
        sent=False
    if sent and not s.get("pending"):entry["status"]="teslim edildi"
    print("Bülten",key,entry["status"],"deneme",entry["attempts"])
    if not sent and now>=target+600 and not entry.get("warned"):
        entry["warned"]=bool(notify(("Sabah" if kind=="morning" else "Akşam")+" bülteni gecikti. Telafi kontrolü sürüyor."))
    save(s)
    return bool(sent or s.get("pending") or now<target+900)

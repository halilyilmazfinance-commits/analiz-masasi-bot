from datetime import datetime,timedelta
from zoneinfo import ZoneInfo

def report(s,save,notify,now):
    tz=ZoneInfo("Europe/Istanbul")
    dt=datetime.fromtimestamp(now,tz)
    day=dt.date()
    if dt.hour!=0: return
    yesterday=day-timedelta(days=1)
    key=str(yesterday)
    if s.get("last_report")==key: return
    dates=[datetime.fromtimestamp(t,tz).date() for t in s.get("submissions",[])]
    daily=dates.count(yesterday)
    weekly=sum(yesterday-timedelta(days=6)<=d<=yesterday for d in dates)
    calls=sum(now-t<2592000 for t in s.get("calls",[]))
    msg=f"Analiz Masası | {key}\nBuffer kabul edilen gönderi: {daily}\n30 günlük yerel API sayacı: {calls}/850\nBekleyen gönderi: {bool(s.get('pending'))}"
    if day.weekday()==0: msg+=f"\nSon 7 gün kabul edilen gönderi: {weekly}"
    msg+="\nX erişim, takipçi ve etkileşim verileri doğrulanmadı."
    s["last_report"]=key
    save(s)
    notify(msg)

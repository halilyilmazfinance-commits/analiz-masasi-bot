"""One documented weekly example, never a recovery post."""
from desk import local
from quality import within_x_limit
from macro_feed import holding, LINK
from public_copy import clean

def example(s,now):
    events=s.get("events",[])
    if local(now).weekday()!=6 or not 14<=local(now).hour<17 or holding(s,now):
        return
    if any(e.get("kind")=="eğitim" and now-e["time"]<7*86400 for e in events):
        return
    for e in reversed(events):
        if e.get("kind")!="haber" or e.get("exclude_reuse") or not LINK.fullmatch(e.get("link") or ""):
            continue
        if not e.get("headline") or not e.get("source") or not e.get("post_id"): continue
        for asset,r in (e.get("observed") or {}).items():
            try:
                a,b=r["first"],r["last"]
                if not (0<a and 0<b and r["start"]>=e["time"] and r["end"]-r["start"]==1800 and 0<=now-r["end"]<6*86400): continue
                if not r["provider"] or not clean(" ".join([asset,e["headline"],e["source"],r["provider"]])): continue
                pct=round((b/a-1)*100,4)
                if pct!=r["change"] or not .15<=abs(pct)<=30: continue
                num=lambda n:f"{n:.5f}".rstrip("0").rstrip(".").replace(".",",")
                body=(f"{asset} | Yüzde değişim nasıl hesaplanır?\n"
                      f"{local(r['start']):%d.%m.%Y %H:%M}–{local(r['end']):%H:%M} TSİ arasında fiyat {num(a)} seviyesinden {num(b)} seviyesine geldi.\n"
                      f"({num(b)} / {num(a)} − 1) × 100 ≈ {('+' if pct>0 else '−')}%{num(round(abs(pct),2))}")
                key="ornek-"+str(e["post_id"])
                if within_x_limit(body,e["link"]) and key not in s.get("seen",{}):
                    return (key,body+"\n"+e["link"],key,[e["link"]]),e,asset
            except (KeyError,ValueError,TypeError,OverflowError):
                continue

def select(s,now):
    found=example(s,now)
    if found: return found[0]

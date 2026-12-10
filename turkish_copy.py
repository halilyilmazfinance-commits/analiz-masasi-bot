"""Apply the same Turkish house style before publication and card layout."""
import re
import unicodedata

def edit(text):
    text=unicodedata.normalize("NFC",text)
    text=re.sub(r"\b[Ff][Ee][Dd](?:['’](?:in|ın|nin))?\s+faiz\s+patika(?:sına|sina)\b","Fed’in faiz politikasına",text,flags=re.I)
    text=re.sub(r"\bfaiz patikası\b","faiz politikası",text,flags=re.I)
    return re.sub(r"%(-?\d+)\.(\d+)\b",r"%\1,\2",text)

def edited(draft):
    result=dict(draft)
    for key in ("headline","text","question","impact","fact","reference"):
        if isinstance(result.get(key),str):
            result[key]=edit(result[key])
    result["products"]=[dict(p,reason=edit(p["reason"])) if isinstance(p,dict) and isinstance(p.get("reason"),str) else p for p in (result.get("products") or [])]
    return result

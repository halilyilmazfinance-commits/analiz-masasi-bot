"""Prioritize material Turkish economic policy statements with source evidence."""
import re
from newsroom import evidence_ok
from event_desk import make

SPEAKER=re.compile(r"cumhurbaşkanı|erdoğan|hazine ve maliye bakanı|mehmet şimşek|tcmb başkanı|merkez bankası başkanı|fatih karahan",re.I)
POLICY=re.compile(r"politika faizi|faiz indir|faiz artır|enflasyon hedef|enflasyon tahmin|sıkı para|parasal sıkı|rezerv|vergi|bütçe|mali disiplin|kredi büyüme|kur korumalı",re.I)

def important(item):
    return bool(SPEAKER.search(item["title"]+" "+item.get("summary","")) and POLICY.search(item["title"]))

def drafts(items):
    for row in items:
        if not important(row): continue
        data=row["title"]+" "+row["summary"]
        sentences=[s.strip() for s in re.split(r"(?<=[.!?])\s+",data) if SPEAKER.search(s) and POLICY.search(s) and len(s)<=400]
        for quote in sentences:
            refs=[dict(id=row["id"],quote=quote)]
            for peer in items:
                if peer["owner"]==row["owner"]: continue
                for sentence in re.split(r"(?<=[.!?])\s+",peer["title"]+" "+peer["summary"]):
                    if SPEAKER.search(sentence) and POLICY.search(sentence) and len(sentence)<=400:
                        refs.append(dict(id=peer["id"],quote=sentence.strip()))
            if not evidence_ok(row,items,refs): continue
            if len(row["title"])>115: continue
            reason="Politikanın uygulanması ve enflasyon beklentilerindeki değişim kurun yönünde belirleyici."
            x=make(row,row["title"],"USDTRY",reason,quote,"","turkey",3)
            x["evidence"]=refs
            x["question"]="Açıklamanın USDTRY üzerindeki etkisini hangi veriden izlersiniz?"
            x.pop("story_key",None)
            yield x
            break

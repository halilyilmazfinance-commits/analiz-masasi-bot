import os,json,time,re,unicodedata,hashlib
import requests
from graphics import render
from newsroom import DAY, reserve, cooldown, fresh
from datetime import datetime

def gql(s,save,q):
    now=time.time()
    s["calls"]=[x for x in s.get("calls",[]) if now-x<2592000]
    limit=1000 if s.get("pending") and (q.startswith("{post") or s["pending"].get("critical")) else 850
    if now<s.get("blocked_until",0) or not reserve(s,save,"calls",[(900,150),(DAY,600),(30*DAY,limit)]):
        raise RuntimeError("Buffer budget or cooldown active")
    if q.startswith("mutation"):
        s["pending"]["phase"]="transmitting"
        save(s)
    r=requests.post("https://api.buffer.com",headers={"Authorization":"Bearer "+os.environ["BUFFER_API_KEY"]},json={"query":q},timeout=30)
    if r.status_code==429:
        s["blocked_until"]=cooldown(r,86400)
        save(s)
    if r.status_code!=200: raise RuntimeError("Buffer HTTP "+str(r.status_code))
    data=r.json()
    if data.get("errors"): raise RuntimeError("Buffer GraphQL error")
    return data["data"]

def normalize(v):
    return re.sub(r"[^a-z0-9]","",unicodedata.normalize("NFKD",v.lower().replace("ı","i")).encode("ascii","ignore").decode())

def channel(s,save):
    target=os.getenv("X_HANDLE","Analizmasasi1").strip().lstrip("@").casefold() or "analizmasasi1"
    if s.get("channel",{}).get("handle","").casefold()==target: return s["channel"]
    orgs=gql(s,save,"{account{organizations{id}}}")["account"]["organizations"]
    matches=[]
    for org in orgs:
        rows=gql(s,save,"{channels(input:{organizationId:"+json.dumps(org["id"])+"}){id name displayName externalLink service isDisconnected isLocked}}")["channels"]
        for c in rows:
            from urllib.parse import urlsplit
            profile=urlsplit(c.get("externalLink") or "")
            profile_handle=profile.path.strip("/").casefold() if profile.hostname in ("twitter.com","www.twitter.com","x.com","www.x.com") else ""
            exact=target in (c["name"].lstrip("@").casefold(),profile_handle)
            if c["service"].lower() in ("twitter","x") and exact and not (c["isLocked"] or c["isDisconnected"]):
                matches.append({"id":c["id"],"org":org["id"],"handle":target})
    if len(matches)!=1: raise RuntimeError("Analiz Masası X channel not uniquely identified")
    s["channel"]=matches[0]
    save(s)
    return matches[0]

def image_asset(s,save,path,ident,now):
    if os.getenv("CLOUDINARY_FREE_TIER")!="true": return ""
    assets=""
    cloud=os.environ["CLOUDINARY_CLOUD_NAME"]
    key=os.environ["CLOUDINARY_API_KEY"]
    secret=os.environ["CLOUDINARY_API_SECRET"]
    ts=str(int(now))
    pid="analiz-masasi/"+ident
    sig=hashlib.sha1(("public_id="+pid+"&timestamp="+ts+secret).encode()).hexdigest()
    from media_budget import upload_limit
    limit=upload_limit(s,now)
    if not limit or not reserve(s,save,"uploads",[(30*DAY,limit)]):
        raise ValueError("Media budget")
    with open(path,"rb") as f:
        r=requests.post("https://api.cloudinary.com/v1_1/"+cloud+"/image/upload",data={"public_id":pid,"timestamp":ts,"api_key":key,"signature":sig},files={"file":f},timeout=35)
    if r.status_code==429:
        s["uploads_after"]=cooldown(r)
        save(s)
    if r.ok:
        url=r.json().get("secure_url","")
        if url.startswith("https://"): assets=",assets:[{image:{url:"+json.dumps(url)+"}}]"
    return assets


def publish(s,save,item,x):
    now=time.time()
    if s.get("pending"): return False
    critical=x["stars"]==3 and x["score"]>=90
    limit=950 if critical else 850
    if now<s.get("blocked_until",0) or len([t for t in s.get("calls",[]) if now-t<30*DAY])+3>limit: return False
    from post_format import build
    from impact_card import render_card
    from reporting import observed_preferences
    from editorial_assurance import audit
    audit(item,x)
    full,compact=build(item,x,observed_preferences(s.get("events",[]),now).get("tags",[]))
    # A tweet must carry the rationale even when the media preview is collapsed.
    # Retain the highest-priority impacts that fit, then render that same edition.
    while not full and len(x["products"])>1:
        x=dict(x,products=x["products"][:-1])
        try:
            full,compact=build(item,x,observed_preferences(s.get("events",[]),now).get("tags",[]))
        except ValueError:
            return False
    if not full:
        return False
    from topics import tagged,hashtags
    ready=tagged(full[0],hashtags(full[0]),item["url"])
    if not ready: return False
    full=(ready,len(hashtags(ready)),full[2])
    assets=""
    try:
        if os.getenv("CLOUDINARY_FREE_TIER")!="true":
            raise ValueError("Text edition")
        path=render_card(item,x)
        assets=image_asset(s,save,path,item["id"],now)
    except Exception: print("Görsel yüklenemedi, yayın durduruldu")
    available=[v for v in (full,compact) if v] if assets else []
    if not available:
        print("Ürün gerekçesi için görsel gerekli; yükleme doğrulanmadı.")
        return False
    chosen=full if full else compact
    body,_,invitation=chosen
    if not invitation and x["cta"] in ("dm","takip"): x["cta"]="yorum"
    c=channel(s,save)
    text=body+" "+item["url"]
    if not fresh(item["stamp"],time.time()): return False
    record=dict(title=item["title"],url=item["url"],source=item["source"],time=now,
                kind=x["kind"],cta=x["cta"],series=x.get("series",""),category=x.get("category","macro"),
                stars=x["stars"],headline=x["headline"],products=x["products"],question=x["question"],format_version=3,tags=re.findall(r"#\w+",text),score=x["score"],interval=x["interval"],image=bool(assets),
                evidence=[ref["id"] for ref in x["evidence"]])
    from event_desk import card_facts
    record["facts"]=card_facts(item,x)
    record.update(observed_move=bool(x.get("observed_move") or x.get("series")=="Piyasa açılış ve kapanışları"))
    record.update(editor=x.get("editor",""),priority=x.get("priority"),comparisons=x.get("comparisons",[]))
    record.update(story_key=x.get("story_key"),confirmed_at=x.get("confirmed_at"),followup=bool(x.get("followup")))
    if x.get("scheduled_release"):
        record["scheduled_release"]=x["scheduled_release"]
    if item.get("prior"):
        record.update(prior=item["prior"],revision=item["revision"])
    return submit(s,save,item["id"],text,assets,c,record,critical)

def submit(s,save,event_id,text,assets,c,record,critical=False):
    now=time.time()
    from public_copy import clean
    from finance_review import blocked
    from macro_feed import holding
    if not assets or not assets.strip() or not record.get("image"):
        s["image_blocks"]=s.get("image_blocks",0)+1
        return False
    if record.get("kind")=="eğitim" and (not assets or not record.get("image") or not record.get("series","").startswith("ornek-")):
        return False
    if record.get("kind") not in ("haber","soru") and holding(s,now):
        return False
    if not clean(text) or blocked(s,text,record):
        s["copy_blocks"]=s.get("copy_blocks",0)+1
        return False
    from topics import tagged,hashtags
    from quality import x_weight
    from post_format import RULES
    approved=set()
    for product in record.get("products",[]):
        rule=RULES.get(product.get("asset"))
        if rule: approved.update(rule[2].split())
    if record.get("relay_source") and record.get("relay_id"):
        from trade_tags import format_trade
        text=format_trade(text,record)
    else:
        text=tagged(text,[t for t in hashtags(text) if t in approved])
    final=hashtags(text)
    if not 10<=len(final)<=15 or len(set(t.casefold() for t in final))!=len(final) or x_weight(text)>280 or not clean(text):
        s["hashtag_blocks"]=s.get("hashtag_blocks",0)+1
        return False
    record["tags"]=["#"+tag for tag in final]
    # Persist intent BEFORE mutation. Never automatically retry an uncertain submission.
    record["submitted_text"]=text
    s["pending"]={"event":event_id,"started":now,"text":text,"record":record,"critical":critical,"phase":"prepared"}
    save(s)
    query="mutation{createPost(input:{text:"+json.dumps(text,ensure_ascii=False)+",channelId:"+json.dumps(c["id"])+",schedulingType:automatic,mode:shareNow"+assets+"}){... on PostActionSuccess{post{id status sentAt externalLink text assets{__typename}}} ... on MutationError{message}}}"
    result=gql(s,save,query)["createPost"]
    if not result.get("post"):
        s["pending"]=None
        save(s)
        from operations import count
        count(s,"buffer_ret",1,now)
        save(s)
        raise RuntimeError("Buffer rejected post")
    from story_trace import record as trace
    if event_id in s.get('story_decisions',{}):
        trace(s,s['story_decisions'][event_id],'Buffer','gönderildi','X yayın bağlantısı bekleniyor',now)
    s["pending"]["post_id"]=result["post"]["id"]
    s["seen"][event_id]=now
    s["last_submit"]=now
    s.setdefault("submissions",[]).append(now)
    confirm(s,result["post"],save)
    save(s)
    return True


def confirm(s,post,save):
    if str(post.get("status")).lower()!="sent":
        return False
    link=post.get("externalLink") or ""
    if not re.fullmatch(r"https://(?:www\.)?(?:x|twitter)\.com/(?:i/(?:web/)?|[\w]+/)status/\d+(?:\?.*)?",link):
        return False
    stamp=datetime.fromisoformat(post["sentAt"].replace("Z","+00:00")).timestamp()
    pending=s["pending"]
    record=pending.get("record",{})
    if record:
        from verification import verify
        verify(record,post)
        if record.get("scheduled_release"):
            record["release_to_x_seconds"]=round(stamp-record["scheduled_release"])
        s.setdefault("events",[]).append(dict(record,time=stamp,post_id=post["id"],link=link))
    s.setdefault("seen",{})[pending["event"]]=stamp
    if not pending.get("post_id"):
        s.setdefault("submissions",[]).append(pending["started"])
    from story_trace import record as trace
    if pending['event'] in s.get('story_decisions',{}):
        trace(s,s['story_decisions'][pending['event']],'X','yayımlandı',link,stamp)
    s.update(last_sent=stamp,last_receipt=link,pending=None)
    save(s)
    print("X yayın bağlantısı:",link)
    return True


def reconcile(s,save):
    p=s.get("pending")
    if not p:
        return True
    now=time.time()
    # Run 48069831480 failed inside the pre-request
    # reservation push. Its exact dispatch never reached requests.post.
    proven_unsent=(p.get("event")=="5707fb4cf522b947f102380207802b88c3dbaa84290d8cbd9cb8519422e618e3" and p.get("started")==1796736292.249195)
    if not p.get("post_id") and (p.get("phase")=="prepared" or proven_unsent):
        s["pending"]=None
        save(s)
        return True
    if now<p.get("check_after",0) or now<s.get("blocked_until",0):
        return False
    p["check_after"]=now+(3600 if now-p["started"]>3600 else 900)
    save(s)
    c=channel(s,save)
    fields="id status sentAt externalLink text assets{__typename}"
    if p.get("post_id"):
        node=gql(s,save,"{post(input:{id:"+json.dumps(p["post_id"])+"}){"+fields+"}}")["post"]
        if node and node.get("status")=="failed":
            from bulletin_clock import slot
            active=slot(now)
            if active and active[1]==p["event"]:
                s["seen"].pop(p["event"],None)
                s["pending"]=None
                save(s)
                return True
            s["seen"][p["event"]]=now
            s["pending"]=None
            save(s)
            raise RuntimeError("Buffer reported failed delivery")
        return bool(node and confirm(s,node,save))
    q="{posts(first:50,input:{organizationId:"+json.dumps(c["org"])+",filter:{channelIds:["+json.dumps(c["id"])+"]}}){edges{node{"+fields+"}}}}"
    rows=[e["node"] for e in gql(s,save,q)["posts"]["edges"] if e["node"].get("text")==p.get("text")]
    return len(rows)==1 and confirm(s,rows[0],save)

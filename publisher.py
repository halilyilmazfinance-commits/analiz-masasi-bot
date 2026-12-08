import os,json,time,re,unicodedata,hashlib
import requests
from graphics import render

def gql(s,save,q):
    now=time.time()
    s["calls"]=[x for x in s.get("calls",[]) if now-x<2592000]
    limit=1000 if q.startswith("{posts") and s.get("pending") else 850
    if len(s["calls"])>=limit: raise RuntimeError("Buffer budget exhausted")
    if now<s.get("blocked_until",0): raise RuntimeError("Buffer rate limited")
    s["calls"].append(now)
    save(s)
    r=requests.post("https://api.buffer.com",headers={"Authorization":"Bearer "+os.environ["BUFFER_API_KEY"]},json={"query":q},timeout=30)
    if r.status_code==429:
        s["blocked_until"]=now+86400
        save(s)
    if r.status_code!=200: raise RuntimeError("Buffer HTTP "+str(r.status_code))
    data=r.json()
    if data.get("errors"): raise RuntimeError("Buffer GraphQL error")
    return data["data"]

def normalize(v):
    return re.sub(r"[^a-z0-9]","",unicodedata.normalize("NFKD",v.lower().replace("ı","i")).encode("ascii","ignore").decode())

def channel(s,save):
    if s.get("channel"): return s["channel"]
    orgs=gql(s,save,"{account{organizations{id}}}")["account"]["organizations"]
    matches=[]
    for org in orgs:
        rows=gql(s,save,"{channels(input:{organizationId:"+json.dumps(org["id"])+"}){id name service}}")["channels"]
        for c in rows:
            if c["service"].lower() in ("twitter","x") and normalize(c["name"])=="analizmasasi":
                matches.append({"id":c["id"],"org":org["id"]})
    if len(matches)!=1: raise RuntimeError("Analiz Masası X channel not uniquely identified")
    s["channel"]=matches[0]
    save(s)
    return matches[0]

def publish(s,save,item,x):
    now=time.time()
    if s.get("pending"): return False
    if len([t for t in s.get("calls",[]) if now-t<2592000])>=850: return False
    c=channel(s,save)
    text=str(x["text"]).strip()+" "+item["url"]
    assets=""
    try:
        path=render(str(x["headline"]),item["source"],int(x["score"]),category=x.get("category","macro"))
        cloud=os.environ["CLOUDINARY_CLOUD_NAME"]
        key=os.environ["CLOUDINARY_API_KEY"]
        secret=os.environ["CLOUDINARY_API_SECRET"]
        ts=str(int(now))
        pid="analiz-masasi/"+item["id"]
        sig=hashlib.sha1(("public_id="+pid+"&timestamp="+ts+secret).encode()).hexdigest()
        with open(path,"rb") as f:
            r=requests.post("https://api.cloudinary.com/v1_1/"+cloud+"/image/upload",data={"public_id":pid,"timestamp":ts,"api_key":key,"signature":sig},files={"file":f},timeout=35)
        if r.ok:
            url=r.json().get("secure_url","")
            if url.startswith("https://"): assets=",assets:[{image:{url:"+json.dumps(url)+"}}]"
    except Exception: print("Media unavailable; text fallback")
    # Persist intent BEFORE mutation. Never automatically retry an uncertain submission.
    s["pending"]={"event":item["id"],"started":now}
    save(s)
    query="mutation{createPost(input:{text:"+json.dumps(text,ensure_ascii=False)+",channelId:"+json.dumps(c["id"])+",schedulingType:automatic,mode:shareNow"+assets+"}){... on PostActionSuccess{post{id status}} ... on MutationError{message}}}"
    result=gql(s,save,query)["createPost"]
    if not result.get("post"): raise RuntimeError("Buffer refused publication; locked")
    s["pending"]["post_id"]=result["post"]["id"]
    s["seen"][item["id"]]=now
    s["last_submit"]=now
    s.setdefault("submissions",[]).append(now)
    if str(result["post"].get("status","")).lower()=="sent":
        s["pending"]=None
        s["last_sent"]=now
    save(s)
    return True

def reconcile(s,save):
    p=s.get("pending")
    if not p: return True
    if not p.get("post_id"): return False
    c=channel(s,save)
    q="{posts(first:20,input:{organizationId:"+json.dumps(c["org"])+",filter:{status:[sent],channelIds:["+json.dumps(c["id"])+"]}}){edges{node{id}}}}"
    rows=gql(s,save,q)["posts"]["edges"]
    if any(row["node"]["id"]==p["post_id"] for row in rows):
        s["pending"]=None
        s["last_sent"]=time.time()
        save(s)
        return True
    return False

"""Read publisher feeds or dated articles from configured official newsrooms."""
import calendar
import hashlib
import json
import re
from datetime import datetime
from zoneinfo import ZoneInfo
from html.parser import HTMLParser
from urllib.parse import urljoin,urlsplit

import feedparser
import requests

from newsroom import cooldown, parse_entry


def same_host(url,host):
    p=urlsplit(url)
    return p.scheme=="https" and (p.hostname==host or (p.hostname or "").endswith("."+host))


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links=[]
        self.meta={}
        self.scripts=[]
        self.ld=False

    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="a" and a.get("href"): self.links.append(a["href"])
        if tag=="meta" and a.get("content"):
            self.meta[a.get("property") or a.get("name")]=a["content"]
        if tag=="script":
            self.ld=a.get("type")=="application/ld+json"
            if self.ld: self.scripts.append("")

    def handle_data(self,data):
        if self.ld: self.scripts[-1]+=data

    def handle_endtag(self,tag):
        if tag=="script": self.ld=False


def article(html,url):
    page=Page()
    page.feed(html)
    title=page.meta.get("og:title")
    date=page.meta.get("article:published_time")
    summary=page.meta.get("og:description","")
    for raw in page.scripts:
        try: data=json.loads(raw)
        except ValueError: continue
        stack=data[:] if isinstance(data,list) else [data]
        while stack:
            node=stack.pop()
            if not isinstance(node,dict): continue
            stack.extend(node.get("@graph",[]) if isinstance(node.get("@graph"),list) else [])
            if node.get("@type") not in ("Article","NewsArticle","BlogPosting","Report"): continue
            title=title or node.get("headline")
            date=date or node.get("datePublished")
    if not isinstance(date,str) or "T" not in date or not isinstance(title,str): return None
    try: dt=datetime.fromisoformat(date.replace("Z","+00:00"))
    except ValueError: return None
    if dt.utcoffset() is None: return None
    return dict(title=title,summary=summary,link=url,published_parsed=dt.utctimetuple())


MONTHS={"oca":1,"şub":2,"mar":3,"nis":4,"may":5,"haz":6,"tem":7,"ağu":8,"eyl":9,"eki":10,"kas":11,"ara":12}


def normalize_entry(entry,url,source):
    e=dict(entry)
    raw_link=e.get("link") or e.get("id") or ""
    link=urljoin(url,raw_link) if raw_link else ""
    if link.startswith("http://"): link="https://"+link[7:]
    e["link"]=link
    raw=e.get("published") or e.get("updated") or ""
    if not re.search(r"\d{1,2}:\d{2}",raw):
        e.pop("published_parsed",None)
        e.pop("updated_parsed",None)
    elif source["name"]=="TCMB":
        m=re.search(r"(\d{1,2})\s+([^\W\d_]+)\s+(\d{4})\s+(\d\d):(\d\d):(\d\d)",raw)
        if m and m[2][:3].lower() in MONTHS:
            try:
                dt=datetime(int(m[3]),MONTHS[m[2][:3].lower()],int(m[1]),int(m[4]),int(m[5]),int(m[6]),tzinfo=ZoneInfo("Europe/Istanbul"))
                e["published_parsed"]=dt.utctimetuple()
            except ValueError: pass
    return e


def read(source,prev,now):
    name=source["name"]
    fingerprint=hashlib.sha256(("v2:"+json.dumps(source,sort_keys=True)).encode()).hexdigest()[:16]
    if prev.get("fingerprint")==fingerprint and now<prev.get("after",0):
        return name,[],prev,0,0
    def fetch(url):
        r=requests.get(url,timeout=(5,15),headers={"User-Agent":"AnalizMasasi/2 public economic news reader"})
        r.raise_for_status()
        if not same_host(r.url,source["host"]): raise ValueError("Beklenmeyen yayıncı alan adı")
        return r
    try:
        resp=fetch(source["url"])
        if source.get("list_pattern"):
            page=Page()
            page.feed(resp.text)
            urls=dict.fromkeys(urljoin(resp.url,href).split("#")[0] for href in page.links)
            selected=[u for u in urls if same_host(u,source["host"]) and re.search(source["list_pattern"],urlsplit(u).path,re.I)]
            entries=[]
            for url in selected[:4]:
                r=fetch(url)
                entry=article(r.text,r.url)
                if entry: entries.append(entry)
        else:
            entries=[normalize_entry(e,resp.url,source) for e in feedparser.parse(resp.content).entries[:60]]
        valid=[e for e in entries if same_host(e.get("link",""),source["host"]) and e.get("title") and (e.get("published_parsed") or e.get("updated_parsed"))]
        if not valid:
            sample=entries[0] if entries else {}
            print("Kaynak tanısı:",name,"kayıt",len(entries),"tarih",str(sample.get("published") or sample.get("updated") or "")[:40],"bağlantı",str(sample.get("link",""))[:130])
            raise ValueError("Tarihli yayıncı kaydı yok")
        dated=[e for e in valid if not source.get("filter") or re.search(source["filter"],e["title"]+" "+e.get("link","")+" "+str(e.get("summary",""))[:280],re.I)]
        rows=[parse_entry(e,source,now) for e in dated]
        rows=[r for r in rows if r]
        latest=max(calendar.timegm(e.get("published_parsed") or e["updated_parsed"]) for e in valid)
        status=dict(status="ok",after=now+1800 if source.get("list_pattern") else 0,eligible=len(rows),dated=len(valid),latest=latest)
        stale=sum(now-calendar.timegm(e.get("published_parsed") or e["updated_parsed"])>21600 for e in dated)
        total=len(dated)
    except (ValueError,requests.RequestException) as exc:
        response=getattr(exc,"response",None)
        reason="HTTP "+str(response.status_code) if response is not None else (str(exc) if isinstance(exc,ValueError) else type(exc).__name__)
        status=dict(status=reason,eligible=0,after=cooldown(response) if response is not None else now+3600)
        rows,total,stale=[],0,0
    status.update(fingerprint=fingerprint,checked=now)
    return name,rows,status,total,stale
